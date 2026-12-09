from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models import User
from app.schemas import OnboardingCompleteOut, UserOut
from app.services.entitlements import current_features

router = APIRouter(prefix="/me", tags=["me"])


@router.get("", response_model=UserOut)
async def get_me(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    feats = await current_features(db, user)
    return UserOut(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        features=sorted(feats),
        onboarding_completed_at=user.onboarding_completed_at,
    )


@router.post("/onboarding/complete", response_model=OnboardingCompleteOut)
async def complete_onboarding(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    if user.onboarding_completed_at is None:
        user.onboarding_completed_at = datetime.now(tz=timezone.utc)
        await db.commit()
    return OnboardingCompleteOut(ok=True, completed_at=user.onboarding_completed_at)