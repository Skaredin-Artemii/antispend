from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models import Category, CategoryBudget, User
from app.schemas import CategoryBudgetOut, CategoryBudgetUpsert
from app.services.category_budgets import monthly_category_budgets

router = APIRouter(prefix="/me/category-budgets", tags=["category budgets"])


@router.get("", response_model=list[CategoryBudgetOut])
async def list_budgets(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await monthly_category_budgets(db, user.id, date.today())


@router.put("/{category_id}", response_model=CategoryBudgetOut)
async def set_budget(
    category_id: UUID, payload: CategoryBudgetUpsert,
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    category = await db.scalar(select(Category.id).where(
        Category.id == category_id, or_(Category.user_id.is_(None), Category.user_id == user.id)
    ))
    if category is None:
        raise HTTPException(404, "Категория не найдена")
    stmt = insert(CategoryBudget).values(
        user_id=user.id, category_id=category_id, period=payload.period, amount=payload.amount,
    )
    await db.execute(stmt.on_conflict_do_update(
        constraint="uq_category_budget_period", set_={"amount": stmt.excluded.amount},
    ))
    results = await monthly_category_budgets(db, user.id, date.today(), category_id)
    await db.commit()
    return results[0]


@router.delete("/{category_id}", status_code=204)
async def remove_budget(
    category_id: UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    await db.execute(delete(CategoryBudget).where(
        CategoryBudget.user_id == user.id,
        CategoryBudget.category_id == category_id,
        CategoryBudget.period == "month",
    ))
    await db.commit()
