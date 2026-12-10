from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_db
from app.deps import get_current_user
from app.models import PushSubscription, User
from app.schemas import PushEndpoint, PushSubscriptionIn
from app.services.push import is_push_endpoint

router = APIRouter(prefix="/me/push", tags=["push"])


@router.get("/public-key")
async def public_key(_user: User = Depends(get_current_user)):
    if not all((settings.VAPID_PUBLIC_KEY, settings.VAPID_PRIVATE_KEY, settings.VAPID_SUBJECT)):
        raise HTTPException(503, "Push-уведомления не настроены")
    return {"public_key": settings.VAPID_PUBLIC_KEY}


@router.post("/subscribe", status_code=204)
async def subscribe(
    payload: PushSubscriptionIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not is_push_endpoint(payload.endpoint):
        raise HTTPException(400, "Неподдерживаемый сервис push")
    stmt = insert(PushSubscription).values(
        user_id=user.id,
        endpoint=payload.endpoint,
        keys_p256dh=payload.keys.p256dh,
        keys_auth=payload.keys.auth,
    )
    await db.execute(stmt.on_conflict_do_update(
        constraint="uq_push_subscription_user_endpoint",
        set_={"keys_p256dh": stmt.excluded.keys_p256dh, "keys_auth": stmt.excluded.keys_auth},
    ))
    await db.commit()


@router.delete("/subscribe", status_code=204)
async def unsubscribe(
    payload: PushEndpoint,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await db.execute(delete(PushSubscription).where(
        PushSubscription.user_id == user.id,
        PushSubscription.endpoint == payload.endpoint,
    ))
    await db.commit()
