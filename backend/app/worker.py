import asyncio
import json
import logging
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from arq import cron
from arq.connections import RedisSettings
from pydantic import BaseModel, Field
from sqlalchemy import select, update

from app.config import settings
from app.db import SessionLocal
from app.models import ImportJob
from app.pdf_sandbox import SPOOL
from app.services.analytics import log_event
from app.services.pdf_parser import MAX_PDF_ROWS
from app.services.pdf_storage import (
    QUEUE_NAME, delete_object, download_object, object_key, purge_expired_objects, serialize_job,
)

logger = logging.getLogger(__name__)


class ParseResult(BaseModel):
    columns: list[str] = Field(default_factory=list, max_length=20)
    rows: list[dict[str, str]] = Field(default_factory=list, max_length=MAX_PDF_ROWS)
    error: str | None = Field(default=None, max_length=300)


async def parse_in_sandbox(content: bytes) -> ParseResult:
    path = SPOOL / uuid4().hex
    source = path.with_suffix(".pdf")
    result = path.with_suffix(".json")
    temporary = path.with_suffix(".tmp-pdf")
    try:
        temporary.write_bytes(content)
        temporary.chmod(0o644)
        temporary.replace(source)
        async with asyncio.timeout(30):
            while not result.exists():
                await asyncio.sleep(0.25)
        with result.open("rb") as stream:
            return ParseResult.model_validate_json(stream.read(4 * 1024 * 1024 + 1))
    finally:
        for candidate in (source, temporary, result):
            candidate.unlink(missing_ok=True)


async def parse_pdf(_ctx, job_id: str, s3_key: str) -> None:
    identifier = UUID(job_id)
    if object_key(identifier) != s3_key:
        raise ValueError("Invalid statement key")
    async with SessionLocal() as db:
        target = await db.scalar(select(ImportJob.id).where(
            ImportJob.id == identifier, ImportJob.status == "parsing",
        ))
    if target is None:
        await _delete(s3_key)
        return
    try:
        payload = await asyncio.to_thread(download_object, s3_key)
        parsed = await parse_in_sandbox(payload)
        if not parsed.error and (not parsed.columns or not parsed.rows):
            parsed = ParseResult(error="В выписке нет операций")
    except Exception as exc:
        logger.warning("PDF job %s failed (%s)", job_id, type(exc).__name__)
        parsed = ParseResult(error="Не удалось обработать PDF")

    async with SessionLocal() as db:
        job = await db.scalar(select(ImportJob).where(
            ImportJob.id == identifier, ImportJob.status == "parsing",
        ).with_for_update())
        if job is not None:
            owner = job.user_id
            job.status = "error" if parsed.error else "ready"
            job.error = f"public:{parsed.error}" if parsed.error else None
            job.columns = parsed.columns
            job.rows_parsed = parsed.rows
            job.rows_total = len(parsed.rows)
            await db.commit()
            if not parsed.error:
                await log_event(db, owner, "import_ready", {"format": "pdf"})
    await _delete(s3_key)


async def _delete(key: str) -> None:
    try:
        await asyncio.to_thread(delete_object, key)
    except Exception as exc:
        logger.warning("PDF object cleanup failed (%s)", type(exc).__name__)


async def expire_pdf_uploads(_ctx) -> None:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    await asyncio.to_thread(purge_expired_objects, cutoff)
    async with SessionLocal() as db:
        await db.execute(update(ImportJob).where(
            ImportJob.mime == "application/pdf", ImportJob.status == "parsing",
            ImportJob.created_at <= cutoff,
        ).values(status="error", error="public:Истекло время обработки PDF"))
        await db.commit()

    for item in SPOOL.iterdir():
        if item.is_file() and item.stat().st_mtime < cutoff.timestamp():
            item.unlink(missing_ok=True)


class WorkerSettings:
    functions = [parse_pdf]
    cron_jobs = [cron(expire_pdf_uploads, minute=0)]
    redis_settings = RedisSettings.from_dsn(settings.REDIS_URL)
    queue_name = QUEUE_NAME
    job_serializer = staticmethod(serialize_job)
    job_deserializer = staticmethod(json.loads)
    keep_result = 0
    max_jobs = 1
    max_tries = 2
    job_timeout = 60
