import uuid
from contextlib import suppress

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog


async def log_event(
    db: AsyncSession,
    user_id: uuid.UUID | None,
    action: str,
    payload: dict | None = None,
) -> None:
    """Пишет событие в audit_log. Не падает, если что-то пошло не так —
    аналитика не должна ломать основной флоу."""
    try:
        entry = AuditLog(user_id=user_id, action=action, payload=payload or {})
        db.add(entry)
        await db.commit()
    except Exception:
        with suppress(Exception):
            await db.rollback()
