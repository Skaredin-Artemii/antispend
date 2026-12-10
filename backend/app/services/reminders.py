from datetime import datetime
from zoneinfo import ZoneInfo

from app.config import settings


def reminder_now() -> datetime:
    return datetime.now(ZoneInfo(settings.REMINDER_TIMEZONE))
