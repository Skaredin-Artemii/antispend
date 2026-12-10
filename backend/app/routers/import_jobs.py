import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models import ImportJob, User
from app.schemas import ImportJobOut
from app.services.import_parser import detect_mapping, parse_csv, parse_xlsx

router = APIRouter(prefix="/me/import", tags=["import"])

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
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

    # Убираем все прошлые необработанные импорты этого пользователя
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