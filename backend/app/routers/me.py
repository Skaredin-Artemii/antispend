from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models import User
from app.schemas import UserOut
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
    )