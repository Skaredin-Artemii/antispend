from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_db
from app.models import MagicToken, User
from app.schemas import ConsumeRequest, MagicLinkRequest, MagicLinkResponse, TokenResponse
from app.security import create_access_token, hash_magic_token, new_magic_token
from app.services import entitlements
from app.services.analytics import log_event

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/magic-link/request", response_model=MagicLinkResponse)
async def request_magic_link(payload: MagicLinkRequest, db: AsyncSession = Depends(get_db)):
    raw, digest = new_magic_token()
    expires = datetime.now(tz=timezone.utc) + timedelta(minutes=settings.MAGIC_LINK_TTL_MINUTES)
    db.add(MagicToken(token_hash=digest, email=payload.email.lower(), expires_at=expires))
    await db.commit()

    # TODO: отправка email. В dev возвращаем токен в ответе.
    dev_token = raw if settings.APP_ENV == "dev" else None
    return MagicLinkResponse(ok=True, dev_token=dev_token)


@router.post("/magic-link/consume", response_model=TokenResponse)
async def consume_magic_link(payload: ConsumeRequest, db: AsyncSession = Depends(get_db)):
    digest = hash_magic_token(payload.token)
    mt = await db.get(MagicToken, digest)
    if not mt:
        raise HTTPException(400, "invalid token")
    if mt.used_at is not None:
        raise HTTPException(400, "already used")
    if mt.expires_at < datetime.now(tz=timezone.utc):
        raise HTTPException(400, "expired")

    user = (await db.execute(select(User).where(User.email == mt.email))).scalar_one_or_none()
    if user is None:
        user = User(email=mt.email)
        db.add(user)
        await db.commit()
        await db.refresh(user)
        await entitlements.grant_premium_forever(db, user)
        await log_event(db, user.id, "user_registered", {"source": "magic_link"})

    mt.used_at = datetime.now(tz=timezone.utc)
    await db.commit()

    token = create_access_token(str(user.id))
    return TokenResponse(access_token=token)