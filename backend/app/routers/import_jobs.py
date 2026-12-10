import asyncio
import logging
import uuid
from datetime import date as date_type
from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_db
from app.deps import get_current_user
from app.models import Category, ImportJob, Transaction, User
from app.schemas import (
    ImportCommitRequest,
    ImportCommitResult,
    ImportJobOut,
)
from app.services.ai_categorizer import categorize_unknown_merchants
from app.services.analytics import log_event
from app.services.categorizer import detect_category_slug
from app.services.import_parser import (
    detect_mapping,
    parse_amount,
    parse_csv,
    parse_date,
    parse_xlsx,
)

from app.services.pdf_parser import MAX_PDF_SIZE
from app.services.pdf_storage import delete_object, enqueue_pdf, object_key, upload_object, verify_pdf

router = APIRouter(prefix="/me/import", tags=["import"])

logger = logging.getLogger(__name__)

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
        error=job.error.removeprefix("public:") if job.error and job.error.startswith("public:")
        else "Не удалось применить импорт" if job.error else None,
    )


@router.post("/upload", response_model=ImportJobOut, status_code=201)
async def upload(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    content = await file.read(MAX_FILE_SIZE + 1)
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
    except Exception as exc:
        raise HTTPException(400, "Не удалось прочитать файл") from exc

    if not columns:
        raise HTTPException(400, "Не найдены заголовки колонок")
    if len(rows) == 0:
        raise HTTPException(400, "Нет строк с данными")
    if len(rows) > MAX_ROWS:
        raise HTTPException(400, f"Больше {MAX_ROWS} строк — разделите файл на части")

    await db.execute(
        delete(ImportJob).where(
            ImportJob.user_id == user.id,
            ImportJob.status.in_(("ready", "error")),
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
    await log_event(db, user.id, "import_ready", {"format": "csv" if ext == "csv" else "xlsx"})
    return _to_out(job)


@router.post("/pdf", response_model=ImportJobOut, status_code=202)
async def upload_pdf(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not settings.PDF_ENABLED:
        raise HTTPException(503, "Импорт PDF пока недоступен")
    content = await file.read(MAX_PDF_SIZE + 1)
    if not content:
        raise HTTPException(400, "Пустой файл")
    if len(content) > MAX_PDF_SIZE:
        raise HTTPException(413, "Файл больше 5 МБ")
    try:
        await asyncio.to_thread(verify_pdf, content)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(503, "Антивирус временно недоступен") from exc

    job = ImportJob(
        user_id=user.id, status="parsing", original_filename=(file.filename or "import.pdf")[:255],
        mime="application/pdf", rows_total=0, columns=[], rows_parsed=[],
    )
    db.add(job)
    await db.commit()
    key = object_key(job.id)
    try:
        await asyncio.to_thread(upload_object, key, content)
        await enqueue_pdf(job.id, key)
    except Exception as exc:
        logger.warning("PDF upload failed (%s)", type(exc).__name__)
        await db.execute(delete(ImportJob).where(ImportJob.id == job.id, ImportJob.user_id == user.id))
        await db.commit()
        try:
            await asyncio.to_thread(delete_object, key)
        except Exception as cleanup_error:
            logger.warning("PDF cleanup deferred (%s)", type(cleanup_error).__name__)
        raise HTTPException(503, "Не удалось поставить PDF в очередь") from exc
    return _to_out(job)


@router.get("/{job_id}", response_model=ImportJobOut)
async def get_job(
    job_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    job = await _get_job(db, job_id, user.id)
    return _to_out(job)


@router.delete("/{job_id}", status_code=204)
async def delete_job(
    job_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    job = await _get_job(db, job_id, user.id)
    key = object_key(job.id) if job.mime == "application/pdf" and job.status == "parsing" else None
    await db.delete(job)
    await db.commit()
    if key is not None:
        try:
            await asyncio.to_thread(delete_object, key)
        except Exception as exc:
            logger.warning("PDF cleanup deferred (%s)", type(exc).__name__)


async def _get_job(
    db: AsyncSession, job_id: uuid.UUID, user_id: uuid.UUID, *, lock: bool = False
) -> ImportJob:
    query = select(ImportJob).where(ImportJob.id == job_id, ImportJob.user_id == user_id)
    if lock:
        query = query.with_for_update()
    job = await db.scalar(query)
    if job is None:
        raise HTTPException(404, "Импорт не найден")
    return job


@router.post("/{job_id}/commit", response_model=ImportCommitResult)
async def commit_job(
    job_id: uuid.UUID,
    payload: ImportCommitRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    user_id = user.id
    # Serializing commits for a user also prevents duplicates across separate jobs.
    user = await db.scalar(
        select(User).where(User.id == user_id).with_for_update().execution_options(populate_existing=True)
    )
    if user is None:
        raise HTTPException(404, "Пользователь не найден")
    job = await _get_job(db, job_id, user_id, lock=True)
    if job.status != "ready":
        detail = "Импорт уже был применён" if job.status == "committed" else "Импорт не готов"
        raise HTTPException(400, detail)

    mapping = payload.mapping
    for name in mapping.model_dump().values():
        if name and name not in job.columns:
            raise HTTPException(400, f"Колонка '{name}' не найдена в файле")

    if payload.default_category_id is not None:
        category = await db.scalar(
            select(Category.id).where(
                Category.id == payload.default_category_id,
                or_(Category.user_id.is_(None), Category.user_id == user_id),
            )
        )
        if category is None:
            raise HTTPException(400, "Категория не найдена")

    try:
        result = await _import_rows(db, job, payload, user)
        job.status = "committed"
        await db.commit()
    except Exception as exc:
        await db.rollback()
        failed_job = await _get_job(db, job_id, user_id, lock=True)
        if failed_job.status == "ready":
            failed_job.status = "error"
            failed_job.error = str(exc)[:500]
            await db.commit()
        logger.error("Import job %s failed (%s)", job_id, type(exc).__name__)
        await log_event(db, user_id, "import_commit_failed", {"job_id": str(job_id)})
        raise HTTPException(500, "Не удалось применить импорт") from exc

    await log_event(
        db, user_id, "tx_imported",
        {"imported": result.imported, "skipped": result.skipped, "auto": result.auto_categorized},
    )
    return result


async def _import_rows(
    db: AsyncSession, job: ImportJob, payload: ImportCommitRequest, user: User
) -> ImportCommitResult:
    system_categories = await db.execute(
        select(Category.slug, Category.id).where(Category.user_id.is_(None))
    )
    category_by_slug = dict(system_categories.all())
    existing_rows = await db.execute(
        select(Transaction.spent_on, Transaction.amount, Transaction.merchant).where(
            Transaction.user_id == user.id
        )
    )
    keys: set[tuple[date_type, Decimal, str]] = {
        (row.spent_on, row.amount, (row.merchant or "").strip().lower())
        for row in existing_rows
    }
    mapping = payload.mapping
    expense_column = mapping.amount or mapping.debit or ""
    today = date_type.today()
    errors: list[str] = []
    transactions: list[Transaction] = []
    auto_categorized = 0
    unknown: dict[str, str] = {}

    for line, row in enumerate(job.rows_parsed, start=2):
        raw_date = row.get(mapping.date, "")
        spent_on = parse_date(raw_date)
        raw_amount = row.get(expense_column, "")
        parsed_amount = parse_amount(raw_amount)
        amount = (
            Decimal(str(parsed_amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if parsed_amount is not None and 0 <= parsed_amount < 10**12
            else None
        )
        error = None
        if not spent_on:
            error = f"не удалось разобрать дату '{raw_date}'"
        elif spent_on > today:
            error = "дата в будущем"
        elif not mapping.amount and not amount and mapping.credit and parse_amount(
            row.get(mapping.credit, "")
        ):
            continue
        elif amount is None or not 0 < amount < 10**12:
            error = f"не удалось разобрать сумму '{raw_amount}'"
        if error is not None:
            if len(errors) < 5:
                errors.append(f"Строка {line}: {error}")
            continue

        assert spent_on is not None and amount is not None
        merchant = row.get(mapping.merchant or "", "").strip()[:120] or None
        note = row.get(mapping.note or "", "").strip() or None
        key = (spent_on, amount, (merchant or "").lower())
        if key in keys:
            continue
        keys.add(key)

        category_id = payload.default_category_id
        if category_id is None and payload.auto_categorize:
            slug = detect_category_slug(merchant, note)
            category_id = category_by_slug.get(slug) if slug else None
            if category_id is not None:
                auto_categorized += 1
            elif merchant and slug is None:
                unknown.setdefault(merchant.casefold(), merchant)
        transactions.append(Transaction(
            user_id=user.id,
            category_id=category_id,
            amount=amount,
            currency="RUB",
            spent_on=spent_on,
            merchant=merchant,
            note=note,
            source="import",
        ))

    inferred = await categorize_unknown_merchants(user, unknown, today)
    for transaction in transactions:
        if transaction.category_id is not None or not transaction.merchant:
            continue
        slug = inferred.get(transaction.merchant.casefold())
        if slug and slug in category_by_slug:
            transaction.category_id = category_by_slug[slug]
            auto_categorized += 1

    db.add_all(transactions)
    return ImportCommitResult(
        imported=len(transactions),
        skipped=len(job.rows_parsed) - len(transactions),
        errors=errors,
        auto_categorized=auto_categorized,
    )
