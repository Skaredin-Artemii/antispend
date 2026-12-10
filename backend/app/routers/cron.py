import logging
from secrets import compare_digest
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_db
from app.models import PushSubscription, ReminderSetting, Transaction, User
from app.security import create_unsubscribe_token
from app.services.analytics import log_event
from app.services.email import send_email
from app.services.push import send_push
from app.services.reminders import reminder_now

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/cron", tags=["cron"])


@router.post("/send-reminders")
async def send_reminders(
    x_cron_secret: str = Header(default=""),
    db: AsyncSession = Depends(get_db),
):
    if not settings.REMINDER_CRON_SECRET or not compare_digest(
        x_cron_secret.encode(), settings.REMINDER_CRON_SECRET.encode()
    ):
        raise HTTPException(404)

    now = reminder_now()
    today = now.date()
    eligible = (
        ReminderSetting.enabled.is_(True),
        ReminderSetting.hour <= now.hour,
        or_(ReminderSetting.last_sent_on.is_(None), ReminderSetting.last_sent_on < today),
        ~exists().where(Transaction.user_id == ReminderSetting.user_id, Transaction.spent_on == today),
    )
    user_ids = (await db.scalars(select(ReminderSetting.user_id).where(*eligible))).all()
    sent = 0
    for user_id in user_ids:
        row = (await db.execute(
            select(ReminderSetting, User.email)
            .join(User, User.id == ReminderSetting.user_id)
            .where(ReminderSetting.user_id == user_id, User.is_active.is_(True), *eligible)
            .with_for_update(of=ReminderSetting, skip_locked=True)
        )).one_or_none()
        if row is None:
            continue
        setting, address = row
        channels = await _deliver(db, user_id, address)
        if channels:
            setting.last_sent_on = today
            sent += 1
        await db.commit()
        if channels:
            await log_event(db, user_id, "reminder_sent", {"channels": channels})

    return {"sent": sent}


async def _deliver(db: AsyncSession, user_id, address: str) -> list[str]:
    app_url = settings.APP_BASE_URL.rstrip("/")
    unsubscribe_query = urlencode({"token": create_unsubscribe_token(str(user_id))})
    unsubscribe_url = f"{settings.API_BASE_URL.rstrip('/')}/api/v1/auth/unsubscribe?{unsubscribe_query}"
    title = "Запиши сегодняшние траты"
    body = "Сегодня в AntiSpend ещё нет расходов."
    channels: list[str] = []
    try:
        if await send_email(address, title, "reminder.html", {
            "app_url": app_url,
            "unsubscribe_url": unsubscribe_url,
            "text": f"{body}\n{app_url}\nОтписаться: {unsubscribe_url}",
        }):
            channels.append("email")
    except Exception as exc:
        logger.warning("Reminder email delivery failed (%s)", type(exc).__name__)

    subscriptions = (await db.scalars(
        select(PushSubscription).where(PushSubscription.user_id == user_id)
    )).all()
    for subscription in subscriptions:
        try:
            status = await send_push({"endpoint": subscription.endpoint, "keys": {
                "p256dh": subscription.keys_p256dh,
                "auth": subscription.keys_auth,
            }}, title, body, "/")
        except Exception as exc:
            logger.warning("Reminder push delivery failed (%s)", type(exc).__name__)
            continue
        if status == "expired":
            await db.delete(subscription)
        elif status == "sent" and "push" not in channels:
            channels.append("push")
    return channels
