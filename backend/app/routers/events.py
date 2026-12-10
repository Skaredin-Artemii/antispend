from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models import User
from app.schemas import TrackEventRequest
from app.services.analytics import log_event

router = APIRouter(tags=["analytics"])


@router.post("/events", status_code=204)
async def track_event(
    payload: TrackEventRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    props = payload.props.model_dump(exclude_none=True)
    await log_event(db, user.id, f"client:{payload.event}", props)
