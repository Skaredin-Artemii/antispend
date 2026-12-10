from calendar import monthrange
from datetime import date
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Category, CategoryBudget, Transaction
from app.schemas import CategoryBudgetOut


async def monthly_category_budgets(
    db: AsyncSession, user_id: UUID, today: date, category_id: UUID | None = None,
) -> list[CategoryBudgetOut]:
    start = today.replace(day=1)
    end = today.replace(day=monthrange(today.year, today.month)[1])
    spent = func.coalesce(func.sum(Transaction.amount), 0).label("spent")
    query = (
        select(CategoryBudget.category_id, Category.name, CategoryBudget.amount, CategoryBudget.period, spent)
        .join(Category, CategoryBudget.category_id == Category.id)
        .outerjoin(Transaction, and_(
            Transaction.user_id == user_id,
            Transaction.category_id == CategoryBudget.category_id,
            Transaction.spent_on.between(start, end),
        ))
        .where(
            CategoryBudget.user_id == user_id,
            CategoryBudget.period == "month",
            or_(Category.user_id.is_(None), Category.user_id == user_id),
        )
        .group_by(CategoryBudget.id, Category.name)
        .order_by((spent / func.nullif(CategoryBudget.amount, 0)).desc(), Category.name, CategoryBudget.id)
    )
    if category_id is not None:
        query = query.where(CategoryBudget.category_id == category_id)
    rows = (await db.execute(query)).all()
    return [
        CategoryBudgetOut(
            category_id=row.category_id, category_name=row.name, amount=float(row.amount),
            period=row.period, spent=float(row.spent),
        )
        for row in rows
    ]
