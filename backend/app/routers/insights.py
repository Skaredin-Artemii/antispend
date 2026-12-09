from calendar import monthrange
from datetime import date, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models import Budget, Category, Transaction, User
from app.schemas import InsightOut, StreakOut

router = APIRouter(prefix="/me/insights", tags=["insights"])


def _month_bounds(d: date) -> tuple[date, date]:
    start = d.replace(day=1)
    end = d.replace(day=monthrange(d.year, d.month)[1])
    return start, end


async def _sum_range(db: AsyncSession, user_id, start: date, end: date) -> float:
    val = (
        await db.execute(
            select(func.coalesce(func.sum(Transaction.amount), 0))
            .where(Transaction.user_id == user_id)
            .where(Transaction.spent_on >= start)
            .where(Transaction.spent_on <= end)
        )
    ).scalar() or 0
    return float(val)


@router.get("", response_model=list[InsightOut])
async def get_insights(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    insights: list[InsightOut] = []
    today = date.today()
    cur_start, cur_end = _month_bounds(today)
    prev_last = cur_start - timedelta(days=1)
    prev_start, prev_end = _month_bounds(prev_last)

    # --- бюджет текущего месяца ---
    budget = (
        await db.execute(
            select(Budget).where(Budget.user_id == user.id, Budget.period == "month")
        )
    ).scalar_one_or_none()

    cur_total = await _sum_range(db, user.id, cur_start, cur_end)

    # --- топ-категория ---
    top_row = (
        await db.execute(
            select(
                Category.id,
                Category.name,
                Category.color,
                func.sum(Transaction.amount).label("total"),
            )
            .join(Transaction, Transaction.category_id == Category.id)
            .where(Transaction.user_id == user.id)
            .where(Transaction.spent_on >= cur_start)
            .where(Transaction.spent_on <= cur_end)
            .group_by(Category.id, Category.name, Category.color)
            .order_by(func.sum(Transaction.amount).desc())
            .limit(1)
        )
    ).first()

    if top_row and cur_total > 0:
        amount = float(top_row.total)
        share = int(round(amount / cur_total * 100))
        insights.append(
            InsightOut(
                id="top_category",
                type="top_category",
                title=f"Топ-категория: {top_row.name}",
                description=f"{int(amount)} ₽ — {share}% всех трат за месяц",
                severity="info",
                meta={"category_id": str(top_row.id), "amount": amount, "share": share},
            )
        )

    # --- прогноз по бюджету ---
    if budget and float(budget.amount) > 0:
        budget_amount = float(budget.amount)
        days_left = max((cur_end - today).days + 1, 0)
        days_passed = max((today - cur_start).days + 1, 1)
        daily_avg = cur_total / days_passed
        remaining = budget_amount - cur_total

        if remaining < 0:
            insights.append(
                InsightOut(
                    id="budget_over",
                    type="budget_forecast",
                    title="Бюджет превышен",
                    description=f"Перерасход {int(-remaining)} ₽. Стоит притормозить траты до конца месяца.",
                    severity="danger",
                    meta={"over": -remaining},
                )
            )
        elif days_left > 0:
            forecast = cur_total + daily_avg * days_left
            if forecast > budget_amount * 1.05:
                insights.append(
                    InsightOut(
                        id="budget_forecast",
                        type="budget_forecast",
                        title="Траты опережают план",
                        description=f"При текущем темпе к концу месяца уйдёшь в минус на {int(forecast - budget_amount)} ₽.",
                        severity="warning",
                        meta={"forecast": forecast},
                    )
                )
            elif forecast < budget_amount * 0.8:
                insights.append(
                    InsightOut(
                        id="budget_good",
                        type="budget_forecast",
                        title="Траты под контролем",
                        description=f"При текущем темпе останется ~{int(budget_amount - forecast)} ₽.",
                        severity="success",
                        meta={"remain": budget_amount - forecast},
                    )
                )

    # --- темп vs прошлый месяц ---
    prev_total = await _sum_range(db, user.id, prev_start, prev_end)
    if prev_total > 0 and cur_total > 0:
        prev_days = monthrange(prev_last.year, prev_last.month)[1]
        days_comparable = min(today.day, prev_days)
        prev_comparable = await _sum_range(
            db, user.id, prev_start, prev_start + timedelta(days=days_comparable - 1)
        )
        if prev_comparable > 0:
            diff_pct = int(round((cur_total - prev_comparable) / prev_comparable * 100))
            if abs(diff_pct) >= 20:
                sign = "+" if diff_pct > 0 else ""
                insights.append(
                    InsightOut(
                        id="pace",
                        type="pace",
                        title=f"Темп трат {sign}{diff_pct}% к прошлому месяцу",
                        description=(
                            f"Сейчас {int(cur_total)} ₽ за {today.day} дн., "
                            f"тогда было {int(prev_comparable)} ₽."
                        ),
                        severity="warning" if diff_pct > 20 else "success",
                        meta={"diff_pct": diff_pct},
                    )
                )

    return insights

@router.get("/streak", response_model=StreakOut)
async def get_streak(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    rows = (
        await db.execute(
            select(Transaction.spent_on)
            .where(Transaction.user_id == user.id)
            .distinct()
            .order_by(Transaction.spent_on.desc())
        )
    ).scalars().all()

    if not rows:
        return StreakOut(days=0, last_date=None)

    today = date.today()
    last = rows[0]

    # Если последняя трата была не сегодня и не вчера — streak = 0
    if (today - last).days > 1:
        return StreakOut(days=0, last_date=last)

    streak = 1
    expected = last - timedelta(days=1)
    for d in rows[1:]:
        if d == expected:
            streak += 1
            expected -= timedelta(days=1)
        else:
            break

    return StreakOut(days=streak, last_date=last)