import uuid
from datetime import date as date_type

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models import Category, ImportJob, Transaction, User
from app.schemas import (
    ImportCommitRequest,
    ImportCommitResult,
    ImportJobOut,
)
from app.services.analytics import log_event
from app.services.categorizer import detect_category_slug
from app.services.import_parser import (
    detect_mapping,
    parse_amount,
    parse_csv,
    parse_date,
    parse_xlsx,
)

router = APIRouter(prefix="/me/import", tags=["import"])

MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_ROWS = 5000


def _to_out(job: ImportJob) -> ImportJobOut:
    return ImportJobOut(
        id=job.id,
        status=job.status,
        original_filename=job.original_filename,
        mime=job.mime,
        rows_total=job.rows_total,
        columns=job.columns,
        rows_preview=job.rows_parsed[:5],
        auto_mapping=detect_mapping(job.columns),
        error=job.error,
    )


@router.post("/upload", response_model=ImportJobOut, status_code=201)
async def upload(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    content = await file.read()
    if len(content) == 0:
        raise HTTPException(400, "Пустой файл")
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(413, "Файл больше 10 МБ")

    filename = (file.filename or "import").strip() or "import"
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    try:
        if ext == "csv":
            columns, rows = parse_csv(content)
            mime = "text/csv"
        elif ext in ("xlsx", "xlsm"):
            columns, rows = parse_xlsx(content)
            mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        else:
            raise HTTPException(400, "Поддерживаются только .csv и .xlsx")
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(400, f"Не удалось прочитать файл: {e}")

    if not columns:
        raise HTTPException(400, "Не найдены заголовки колонок")
    if len(rows) == 0:
        raise HTTPException(400, "Нет строк с данными")
    if len(rows) > MAX_ROWS:
        raise HTTPException(400, f"Больше {MAX_ROWS} строк — разделите файл на части")

    await db.execute(
        delete(ImportJob).where(
            ImportJob.user_id == user.id, ImportJob.status != "committed"
        )
    )

    job = ImportJob(
        user_id=user.id,
        status="ready",
        original_filename=filename[:255],
        mime=mime,
        rows_total=len(rows),
        columns=columns,
        rows_parsed=rows,
        error=None,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)
    return _to_out(job)


@router.get("/{job_id}", response_model=ImportJobOut)
async def get_job(
    job_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    job = await db.get(ImportJob, job_id)
    if job is None or job.user_id != user.id:
        raise HTTPException(404, "Импорт не найден")
    return _to_out(job)


@router.delete("/{job_id}", status_code=204)
async def delete_job(
    job_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    job = await db.get(ImportJob, job_id)
    if job is None or job.user_id != user.id:
        raise HTTPException(404, "Импорт не найден")
    await db.delete(job)
    await db.commit()


@router.post("/{job_id}/commit", response_model=ImportCommitResult)
async def commit_job(
    job_id: uuid.UUID,
    payload: ImportCommitRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    job = await db.get(ImportJob, job_id)
    if job is None or job.user_id != user.id:
        raise HTTPException(404, "Импорт не найден")
    if job.status == "committed":
        raise HTTPException(400, "Импорт уже был применён")

    mapping = payload.mapping
    if mapping.date not in job.columns:
        raise HTTPException(400, f"Колонка даты '{mapping.date}' не найдена в файле")
    if mapping.amount not in job.columns:
        raise HTTPException(400, f"Колонка суммы '{mapping.amount}' не найдена в файле")

    if payload.default_category_id is not None:
        cat = await db.get(Category, payload.default_category_id)
        if cat is None or (cat.user_id is not None and cat.user_id != user.id):
            raise HTTPException(400, "Категория не найдена")

    system_cats = (
        await db.execute(select(Category).where(Category.user_id.is_(None)))
    ).scalars().all()
    category_by_slug: dict[str, uuid.UUID] = {c.slug: c.id for c in system_cats}
    auto_categorized_count = 0

    errors: list[str] = []
    to_insert: list[Transaction] = []

    existing_rows = (
        await db.execute(
            select(Transaction.spent_on, Transaction.amount, Transaction.merchant).where(
                Transaction.user_id == user.id
            )
        )
    ).all()
    existing_keys: set[tuple[date_type, float, str]] = {
        (row.spent_on, round(float(row.amount), 2), (row.merchant or "").strip().lower())
        for row in existing_rows
    }

    seen_in_file: set[tuple[date_type, float, str]] = set()
    skipped = 0

    for i, row in enumerate(job.rows_parsed, start=2):
        try:
            raw_date = row.get(mapping.date, "")
            raw_amount = row.get(mapping.amount, "")

            parsed_date = parse_date(raw_date)
            if parsed_date is None:
                skipped += 1
                if len(errors) < 5:
                    errors.append(f"Строка {i}: не удалось разобрать дату '{raw_date}'")
                continue

            parsed_amount = parse_amount(raw_amount)
            if parsed_amount is None or parsed_amount <= 0:
                skipped += 1
                if len(errors) < 5:
                    errors.append(f"Строка {i}: не удалось разобрать сумму '{raw_amount}'")
                continue

            merchant = None
            if mapping.merchant:
                m = (row.get(mapping.merchant) or "").strip()
                merchant = m[:120] or None

            note = None
            if mapping.note:
                n = (row.get(mapping.note) or "").strip()
                note = n or None

            if payload.default_category_id is None:
                slug = detect_category_slug(merchant, note)
                if slug:
                    cat_id = category_by_slug.get(slug)
                    if cat_id is not None:
                        category_id_for_row = cat_id
                        auto_categorized_count += 1
                    else:
                        category_id_for_row = None
                else:
                    category_id_for_row = None
            else:
                category_id_for_row = payload.default_category_id

            key = (
                parsed_date,
                round(parsed_amount, 2),
                (merchant or "").strip().lower(),
            )
            if key in existing_keys or key in seen_in_file:
                skipped += 1
                continue
            seen_in_file.add(key)

            to_insert.append(
                Transaction(
                    user_id=user.id,
                    category_id=category_id_for_row,
                    amount=parsed_amount,
                    currency="RUB",
                    spent_on=parsed_date,
                    merchant=merchant,
                    note=note,
                    source="import",
                )
            )
        except Exception as e:
            skipped += 1
            if len(errors) < 5:
                errors.append(f"Строка {i}: {e}")

    if to_insert:
        db.add_all(to_insert)

    job.status = "committed"
    await db.commit()

    await log_event(
        db, user.id, "tx_imported",
        {"imported": len(to_insert), "skipped": skipped, "auto": auto_categorized_count},
    )

    return ImportCommitResult(
        imported=len(to_insert),
        skipped=skipped,
        errors=errors,
        auto_categorized=auto_categorized_count,
    )