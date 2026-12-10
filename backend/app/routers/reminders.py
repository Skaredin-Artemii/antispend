from datetime import date, datetime

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models import ReminderSetting, Transaction, User
from app.schemas import ReminderDueOut, ReminderSettingsOut, ReminderSettingsUpsert
from app.services.analytics import log_event

router = APIRouter(prefix="/me/reminders", tags=["reminders"])


async def _get_setting(db: AsyncSession, user_id):
    return (
        await db.execute(select(ReminderSetting).where(ReminderSetting.user_id == user_id))
    ).scalar_one_or_none()


@router.get("", response_model=ReminderSettingsOut)
async def get_settings(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    setting = await _get_setting(db, user.id)
    if setting is None:
        return ReminderSettingsOut(enabled=False, hour=20)
    return ReminderSettingsOut.model_validate(setting, from_attributes=True)


@router.put("", response_model=ReminderSettingsOut)
async def upsert_settings(
    payload: ReminderSettingsUpsert,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    setting = await _get_setting(db, user.id)
    if setting is None:
        setting = ReminderSetting(user_id=user.id, enabled=payload.enabled, hour=payload.hour)
        db.add(setting)
    else:
        setting.enabled = payload.enabled
        setting.hour = payload.hour
    await db.commit()
    await db.refresh(setting)
    return ReminderSettingsOut.model_validate(setting, from_attributes=True)


@router.get("/due", response_model=ReminderDueOut)
async def get_due(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    setting = await _get_setting(db, user.id)
    if setting is None or not setting.enabled:
        return ReminderDueOut(due=False, reason="disabled")

    now = datetime.now()
    if now.hour < setting.hour:
        return ReminderDueOut(due=False, reason="too_early")

    today = date.today()
    today_count = (
        await db.execute(
            select(func.count(Transaction.id))
            .where(Transaction.user_id == user.id)
            .where(Transaction.spent_on == today)
        )
    ).scalar() or 0

    if today_count > 0:
        return ReminderDueOut(due=False, reason="already_today")

    return ReminderDueOut(due=True, reason=None)