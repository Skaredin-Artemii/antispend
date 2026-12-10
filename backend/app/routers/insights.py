from calendar import monthrange
from datetime import date, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models import Budget, Category, Transaction, User
from app.schemas import InsightOut, StreakOut
from app.services.analytics import log_event
from app.services.category_budgets import monthly_category_budgets

router = APIRouter(prefix="/me/insights", tags=["insights"])

MONTHS_RU = [
    "января", "февраля", "марта", "апреля", "мая", "июня",
    "июля", "августа", "сентября", "октября", "ноября", "декабря",
]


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


async def _sum_range_by_cat(
    db: AsyncSession, user_id, category_id, start: date, end: date
) -> float:
    val = (
        await db.execute(
            select(func.coalesce(func.sum(Transaction.amount), 0))
            .where(Transaction.user_id == user_id)
            .where(Transaction.category_id == category_id)
            .where(Transaction.spent_on >= start)
            .where(Transaction.spent_on <= end)
        )
    ).scalar() or 0
    return float(val)


async def _count_range(db: AsyncSession, user_id, start: date, end: date) -> int:
    val = (
        await db.execute(
            select(func.count(Transaction.id))
            .where(Transaction.user_id == user_id)
            .where(Transaction.spent_on >= start)
            .where(Transaction.spent_on <= end)
        )
    ).scalar() or 0
    return int(val)


@router.get("", response_model=list[InsightOut])
async def get_insights(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    await log_event(db, user.id, "insights_viewed")

    insights: list[InsightOut] = []
    today = date.today()
    cur_start, cur_end = _month_bounds(today)
    prev_last = cur_start - timedelta(days=1)
    prev_start, prev_end = _month_bounds(prev_last)

    budget = (
        await db.execute(
            select(Budget).where(Budget.user_id == user.id, Budget.period == "month")
        )
    ).scalar_one_or_none()

    cur_total = await _sum_range(db, user.id, cur_start, cur_end)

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

    prev_days = monthrange(prev_last.year, prev_last.month)[1]
    days_comparable = min(today.day, prev_days)
    cur_cutoff = cur_start + timedelta(days=days_comparable - 1)
    prev_cutoff = prev_start + timedelta(days=days_comparable - 1)

    prev_comparable = await _sum_range(db, user.id, prev_start, prev_cutoff)
    if prev_comparable > 0 and cur_total > 0:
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

    cur_by_cat = (
        await db.execute(
            select(
                Category.id, Category.name, func.sum(Transaction.amount).label("total")
            )
            .join(Transaction, Transaction.category_id == Category.id)
            .where(Transaction.user_id == user.id)
            .where(Transaction.spent_on >= cur_start)
            .where(Transaction.spent_on <= cur_cutoff)
            .group_by(Category.id, Category.name)
        )
    ).all()
    prev_by_cat = (
        await db.execute(
            select(
                Category.id, Category.name, func.sum(Transaction.amount).label("total")
            )
            .join(Transaction, Transaction.category_id == Category.id)
            .where(Transaction.user_id == user.id)
            .where(Transaction.spent_on >= prev_start)
            .where(Transaction.spent_on <= prev_cutoff)
            .group_by(Category.id, Category.name)
        )
    ).all()

    prev_map = {row.id: float(row.total) for row in prev_by_cat}
    biggest_spike = None
    for row in cur_by_cat:
        cur_val = float(row.total)
        prev_val = prev_map.get(row.id, 0)
        if prev_val > 0 and cur_val > prev_val * 1.3:
            pct = int((cur_val - prev_val) / prev_val * 100)
            if biggest_spike is None or pct > biggest_spike["pct"]:
                biggest_spike = {
                    "name": row.name,
                    "cur": cur_val,
                    "prev": prev_val,
                    "pct": pct,
                }

    if biggest_spike:
        insights.append(
            InsightOut(
                id="category_spike",
                type="category_spike",
                title=f"Категория «{biggest_spike['name']}» выросла на {biggest_spike['pct']}%",
                description=(
                    f"Сейчас {int(biggest_spike['cur'])} ₽, "
                    f"за тот же период прошлого месяца — {int(biggest_spike['prev'])} ₽."
                ),
                severity="warning",
                meta={
                    "category": biggest_spike["name"],
                    "pct": biggest_spike["pct"],
                },
            )
        )

    top_day = (
        await db.execute(
            select(
                Transaction.spent_on, func.sum(Transaction.amount).label("total")
            )
            .where(Transaction.user_id == user.id)
            .where(Transaction.spent_on >= cur_start)
            .where(Transaction.spent_on <= cur_end)
            .group_by(Transaction.spent_on)
            .order_by(func.sum(Transaction.amount).desc())
            .limit(1)
        )
    ).first()

    if top_day and cur_total > 0:
        day_sum = float(top_day.total)
        if day_sum >= cur_total * 0.15:
            d = top_day.spent_on
            date_label = f"{d.day} {MONTHS_RU[d.month - 1]}"
            insights.append(
                InsightOut(
                    id="most_expensive_day",
                    type="most_expensive_day",
                    title=f"Самый дорогой день — {date_label}",
                    description=f"Потрачено {int(day_sum)} ₽ — {int(day_sum / cur_total * 100)}% месяца.",
                    severity="info",
                    meta={"date": d.isoformat(), "amount": day_sum},
                )
            )

    subs_cat = (
        await db.execute(
            select(Category)
            .where(Category.slug == "subscriptions")
            .where(Category.user_id.is_(None))
        )
    ).scalar_one_or_none()

    if subs_cat is not None:
        prev_subs = await _sum_range_by_cat(
            db, user.id, subs_cat.id, prev_start, prev_cutoff
        )
        cur_subs = await _sum_range_by_cat(
            db, user.id, subs_cat.id, cur_start, cur_cutoff
        )
        if prev_subs > 0 and cur_subs == 0:
            insights.append(
                InsightOut(
                    id="forgotten_subs",
                    type="forgotten_subs",
                    title="Подписки в этом месяце не списывались",
                    description=(
                        f"В прошлом месяце подписки на {int(prev_subs)} ₽, "
                        "в этом — пока 0. Может, что-то забыл отменить?"
                    ),
                    severity="info",
                    meta={"prev_subs": prev_subs},
                )
            )

    count_cur = await _count_range(db, user.id, cur_start, cur_cutoff)
    count_prev = await _count_range(db, user.id, prev_start, prev_cutoff)
    if count_cur >= 3 and count_prev >= 3:
        cur_avg = cur_total / count_cur
        prev_avg = prev_comparable / count_prev
        if prev_avg > 0:
            diff_pct = int(round((cur_avg - prev_avg) / prev_avg * 100))
            if abs(diff_pct) >= 20:
                sign = "+" if diff_pct > 0 else ""
                insights.append(
                    InsightOut(
                        id="avg_check",
                        type="avg_check",
                        title=f"Средний чек {sign}{diff_pct}%",
                        description=(
                            f"Сейчас {int(cur_avg)} ₽ за трату, "
                            f"в прошлом месяце — {int(prev_avg)} ₽."
                        ),
                        severity="warning" if diff_pct > 20 else "success",
                        meta={"diff_pct": diff_pct},
                    )
                )

    for category_budget in await monthly_category_budgets(db, user.id, today):
        if category_budget.spent <= category_budget.amount:
            continue
        over = round(category_budget.spent - category_budget.amount, 2)
        insights.append(InsightOut(
            id=f"category_budget_over:{category_budget.category_id}",
            type="category_budget_over",
            title=f"Лимит превышен: {category_budget.category_name}",
            description=f"Перерасход по категории — {over:g} ₽.",
            severity="danger",
            meta={"category_id": str(category_budget.category_id), "over": over},
        ))

    ORDER = {"danger": 0, "warning": 1, "info": 2, "success": 3}
    insights.sort(key=lambda i: ORDER.get(i.severity, 4))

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