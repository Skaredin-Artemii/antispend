import logging
from urllib.parse import urlencode
from uuid import UUID

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_db
from app.rate_limit import limiter
from app.models import MagicToken, ReminderSetting, User
from app.schemas import ConsumeRequest, MagicLinkRequest, MagicLinkResponse, TokenResponse
from app.security import create_access_token, decode_unsubscribe_token, hash_magic_token, new_magic_token
from app.services import entitlements
from app.services.analytics import log_event
from app.services.email import send_email

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/magic-link/request", response_model=MagicLinkResponse)
@limiter.limit("5/minute")
async def request_magic_link(request: Request, payload: MagicLinkRequest, db: AsyncSession = Depends(get_db)):
    if settings.APP_ENV != "dev" and not settings.SMTP_HOST:
        raise HTTPException(503, "Отправка ссылок пока недоступна")
    raw, digest = new_magic_token()
    expires = datetime.now(tz=timezone.utc) + timedelta(minutes=settings.MAGIC_LINK_TTL_MINUTES)
    db.add(MagicToken(token_hash=digest, email=payload.email.lower(), expires_at=expires))
    await db.commit()

    if settings.SMTP_HOST:
        query = urlencode({"token": raw})
        login_url = f"{settings.APP_BASE_URL.rstrip('/')}/login?{query}"
        try:
            await send_email(payload.email, "Вход в AntiSpend", "magic_link.html", {
                "login_url": login_url, "text": f"Войти в AntiSpend: {login_url}",
            })
        except Exception as exc:
            logger.warning("Magic link delivery failed (%s)", type(exc).__name__)
            if settings.APP_ENV != "dev":
                raise HTTPException(503, "Не удалось отправить ссылку") from exc
    dev_token = raw if settings.APP_ENV == "dev" else None
    return MagicLinkResponse(ok=True, dev_token=dev_token)


@router.post("/magic-link/consume", response_model=TokenResponse)
async def consume_magic_link(payload: ConsumeRequest, db: AsyncSession = Depends(get_db)):
    digest = hash_magic_token(payload.token)
    mt = await db.scalar(select(MagicToken).where(MagicToken.token_hash == digest).with_for_update())
    if not mt:
        raise HTTPException(400, "invalid token")
    if mt.used_at is not None:
        raise HTTPException(400, "already used")
    if mt.expires_at < datetime.now(tz=timezone.utc):
        raise HTTPException(400, "expired")

    user = await db.scalar(select(User).where(User.email == mt.email))
    created = False
    if user is None:
        user = await db.scalar(
            insert(User).values(email=mt.email)
            .on_conflict_do_nothing(index_elements=[User.email]).returning(User)
        )
        created = user is not None
        if created:
            await entitlements.grant_premium_forever(db, user)
        else:
            user = await db.scalar(select(User).where(User.email == mt.email))
    if user is None or not user.is_active:
        raise HTTPException(401, "user not found")

    mt.used_at = datetime.now(tz=timezone.utc)
    await db.commit()
    if created:
        await log_event(db, user.id, "user_registered", {"source": "magic_link"})

    token = create_access_token(str(user.id))
    return TokenResponse(access_token=token)

@router.get("/unsubscribe")
async def unsubscribe(token: str, db: AsyncSession = Depends(get_db)):
    subject = decode_unsubscribe_token(token)
    if not subject:
        raise HTTPException(400, "Ссылка недействительна")
    try:
        user_id = UUID(subject)
    except ValueError:
        raise HTTPException(400, "Ссылка недействительна") from None
    await db.execute(
        update(ReminderSetting).where(ReminderSetting.user_id == user_id).values(enabled=False)
    )
    await db.commit()
    return RedirectResponse(f"{settings.APP_BASE_URL.rstrip('/')}/unsubscribed", status_code=303)
