from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models import Budget, User
from app.schemas import BudgetOut, BudgetUpsert
from app.services.analytics import log_event

router = APIRouter(prefix="/me/budget", tags=["budget"])


@router.get("", response_model=BudgetOut | None)
async def get_budget(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    budget = (
        await db.execute(
            select(Budget).where(Budget.user_id == user.id, Budget.period == "month")
        )
    ).scalar_one_or_none()
    if budget is None:
        return None
    return BudgetOut.model_validate(budget, from_attributes=True)


@router.put("", response_model=BudgetOut)
async def upsert_budget(
    payload: BudgetUpsert,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    budget = (
        await db.execute(
            select(Budget).where(
                Budget.user_id == user.id, Budget.period == payload.period
            )
        )
    ).scalar_one_or_none()

    if budget is None:
        budget = Budget(
            user_id=user.id,
            period=payload.period,
            amount=payload.amount,
            currency=payload.currency,
        )
        db.add(budget)
    else:
        budget.amount = payload.amount
        budget.currency = payload.currency

    await db.commit()
    await db.refresh(budget)
    return BudgetOut.model_validate(budget, from_attributes=True)