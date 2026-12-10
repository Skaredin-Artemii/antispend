from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models import Transaction, User
from app.schemas import TransactionCreate, TransactionListOut, TransactionOut
from app.services.analytics import log_event

router = APIRouter(prefix="/transactions", tags=["transactions"])


@router.get("", response_model=TransactionListOut)
async def list_tx(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    from_date: date | None = Query(None),
    to_date: date | None = Query(None),
    category_id: str | None = Query(None),
    q: str | None = Query(None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    base = select(Transaction).where(Transaction.user_id == user.id)

    if from_date:
        base = base.where(Transaction.spent_on >= from_date)
    if to_date:
        base = base.where(Transaction.spent_on <= to_date)
    if category_id:
        base = base.where(Transaction.category_id == category_id)
    if q:
        like = f"%{q.strip().lower()}%"
        base = base.where(
            or_(
                func.lower(Transaction.merchant).like(like),
                func.lower(Transaction.note).like(like),
            )
        )

    total = (
        await db.execute(select(func.count()).select_from(base.subquery()))
    ).scalar() or 0

    rows = (
        await db.execute(
            base.order_by(Transaction.spent_on.desc(), Transaction.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
    ).scalars().all()

    return TransactionListOut(
        items=[TransactionOut.model_validate(r, from_attributes=True) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=TransactionOut, status_code=201)
async def create_tx(
    payload: TransactionCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    tx = Transaction(user_id=user.id, **payload.model_dump())
    db.add(tx)
    await db.commit()
    await db.refresh(tx)
    await log_event(
        db, user.id, "tx_added",
        {"amount": float(tx.amount), "source": "manual"},
    )
    return TransactionOut.model_validate(tx, from_attributes=True)