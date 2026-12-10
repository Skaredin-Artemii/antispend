from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models import Category, Transaction, User
from app.schemas import (
    OnboardingCompleteOut,
    UserOut,
    UserStatsOut,
    UserUpdate,
)
from app.services.analytics import log_event
from app.services.entitlements import current_features

router = APIRouter(prefix="/me", tags=["me"])


async def _to_user_out(db: AsyncSession, user: User) -> UserOut:
    feats = await current_features(db, user)
    return UserOut(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        features=sorted(feats),
        ai_enabled=user.ai_enabled,
        onboarding_completed_at=user.onboarding_completed_at,
    )


@router.get("", response_model=UserOut)
async def get_me(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await _to_user_out(db, user)


@router.patch("", response_model=UserOut)
async def update_me(
    payload: UserUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if payload.display_name is not None:
        name = payload.display_name.strip()
        user.display_name = name or None
    if payload.ai_enabled is not None:
        user.ai_enabled = payload.ai_enabled
    await db.commit()
    await db.refresh(user)
    return await _to_user_out(db, user)


@router.delete("", status_code=204)
async def delete_me(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    await db.delete(user)
    await db.commit()


@router.get("/stats", response_model=UserStatsOut)
async def get_stats(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    count = (
        await db.execute(
            select(func.count(Transaction.id)).where(Transaction.user_id == user.id)
        )
    ).scalar() or 0

    avg = (
        await db.execute(
            select(func.coalesce(func.avg(Transaction.amount), 0)).where(
                Transaction.user_id == user.id
            )
        )
    ).scalar() or 0

    top = (
        await db.execute(
            select(
                Category.name, func.sum(Transaction.amount).label("total")
            )
            .join(Transaction, Transaction.category_id == Category.id)
            .where(Transaction.user_id == user.id)
            .group_by(Category.name)
            .order_by(func.sum(Transaction.amount).desc())
            .limit(1)
        )
    ).first()

    return UserStatsOut(
        member_since=user.created_at,
        transactions_count=int(count),
        avg_check=float(avg),
        top_category_name=top.name if top else None,
        top_category_amount=float(top.total) if top else None,
    )


@router.post("/onboarding/complete", response_model=OnboardingCompleteOut)
async def complete_onboarding(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    if user.onboarding_completed_at is None:
        user.onboarding_completed_at = datetime.now(tz=timezone.utc)
        await db.commit()
        await log_event(db, user.id, "onboarding_completed")
    return OnboardingCompleteOut(ok=True, completed_at=user.onboarding_completed_at)