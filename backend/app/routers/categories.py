import re
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models import Category, User
from app.schemas import CategoryCreate, CategoryOut
from app.services.analytics import log_event

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[CategoryOut])
async def list_categories(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    rows = (
        await db.execute(
            select(Category)
            .where(or_(Category.user_id.is_(None), Category.user_id == user.id))
            .order_by(Category.is_default.desc(), Category.name)
        )
    ).scalars().all()
    return [CategoryOut.model_validate(r, from_attributes=True) for r in rows]


@router.post("", response_model=CategoryOut, status_code=201)
async def create_category(
    payload: CategoryCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    slug_base = re.sub(r"[^a-z0-9]+", "-", payload.name.lower()).strip("-") or "custom"
    slug = f"{slug_base}-{uuid.uuid4().hex[:6]}"
    cat = Category(
        user_id=user.id,
        slug=slug,
        name=payload.name,
        icon=payload.icon,
        color=payload.color,
        is_default=False,
    )
    db.add(cat)
    await db.commit()
    await db.refresh(cat)
    return CategoryOut.model_validate(cat, from_attributes=True)