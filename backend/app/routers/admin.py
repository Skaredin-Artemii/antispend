from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_admin_user
from app.models import AuditLog, Category, Transaction, User

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/me")
async def admin_me(_admin: User = Depends(get_admin_user)):
    return {"is_admin": True}


@router.get("/analytics/summary")
async def analytics_summary(
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(get_admin_user),
):
    now = datetime.now(tz=timezone.utc)

    async def _active_since(delta: timedelta) -> int:
        val = (
            await db.execute(
                select(func.count(func.distinct(AuditLog.user_id)))
                .where(AuditLog.created_at >= now - delta)
                .where(AuditLog.user_id.isnot(None))
            )
        ).scalar() or 0
        return int(val)

    total_users = (await db.execute(select(func.count(User.id)))).scalar() or 0
    total_tx = (await db.execute(select(func.count(Transaction.id)))).scalar() or 0

    registrations_7d = (
        await db.execute(
            select(func.count(User.id)).where(User.created_at >= now - timedelta(days=7))
        )
    ).scalar() or 0

    activated = (
        await db.execute(
            text(
                """
                SELECT COUNT(*) FROM (
                    SELECT user_id FROM transactions
                    GROUP BY user_id HAVING COUNT(*) >= 3
                ) t
                """
            )
        )
    ).scalar() or 0

    retention: dict[str, float] = {}
    for days, key in [(1, "d1"), (7, "d7"), (30, "d30")]:
        row = (
            await db.execute(
                text(
                    f"""
                    WITH cohort AS (
                        SELECT id, created_at FROM users
                        WHERE created_at <= NOW() - INTERVAL '30 days'
                          AND created_at >= NOW() - INTERVAL '90 days'
                    ),
                    returned AS (
                        SELECT DISTINCT c.id FROM cohort c
                        JOIN audit_log a ON a.user_id = c.id
                        WHERE a.created_at >= c.created_at + INTERVAL '{days} days'
                    )
                    SELECT
                      (SELECT COUNT(*) FROM cohort) AS total,
                      (SELECT COUNT(*) FROM returned) AS returned
                    """
                )
            )
        ).first()
        if row and row.total > 0:
            retention[key] = round(row.returned / row.total * 100, 1)
        else:
            retention[key] = 0.0

    events_7d = (
        await db.execute(
            select(AuditLog.action, func.count(AuditLog.id))
            .where(AuditLog.created_at >= now - timedelta(days=7))
            .group_by(AuditLog.action)
            .order_by(func.count(AuditLog.id).desc())
        )
    ).all()

    activation_rate = round(activated / total_users * 100, 1) if total_users else 0.0

    async def funnel(
        steps: list[tuple[str, str, int | None]],
    ) -> list[dict[str, str | int]]:
        counts = []
        for label, action, step in steps:
            query = select(func.count(func.distinct(AuditLog.user_id))).where(
                AuditLog.action == action, AuditLog.created_at >= now - timedelta(days=7)
            )
            if step is not None:
                query = query.where(AuditLog.payload["step"].as_integer() == step)
            counts.append({"step": label, "users": int(await db.scalar(query) or 0)})
        return counts

    onboarding_funnel = await funnel([
        ("Шаг 1", "client:onboarding_step_viewed", 1),
        ("Шаг 2", "client:onboarding_step_viewed", 2),
        ("Шаг 3", "client:onboarding_step_viewed", 3),
        ("Завершили", "onboarding_completed", None),
    ])
    import_funnel = await funnel([
        ("Начали загрузку", "client:import_upload_started", None),
        ("Получили превью", "import_ready", None),
        ("Применили импорт", "tx_imported", None),
    ])

    month_start = now.date().replace(day=1)
    amount = func.sum(Transaction.amount).label("amount")
    transactions_this_month = Transaction.spent_on.between(month_start, now.date())
    categories = await db.execute(
        select(Category.id, Category.name, amount, func.count().label("transactions"))
        .select_from(Transaction)
        .outerjoin(Category, Transaction.category_id == Category.id)
        .where(transactions_this_month)
        .group_by(Category.id, Category.name)
        .order_by(amount.desc(), Category.name)
    )
    merchant = func.btrim(Transaction.merchant).label("name")
    merchants = await db.execute(
        select(merchant, amount, func.count().label("transactions"))
        .where(transactions_this_month, merchant != "")
        .group_by(merchant)
        .order_by(amount.desc(), merchant)
        .limit(10)
    )
    recent_imports = await db.execute(
        select(
            func.coalesce(func.sum(AuditLog.payload["imported"].as_integer()), 0),
            func.coalesce(func.sum(AuditLog.payload["auto"].as_integer()), 0),
        ).where(AuditLog.action == "tx_imported", AuditLog.created_at >= now - timedelta(days=7))
    )
    imported, auto_categorized = recent_imports.one()

    return {
        "as_of": now.isoformat(),
        "users": {
            "total": int(total_users),
            "new_7d": int(registrations_7d),
            "activated": int(activated),
            "activation_rate_pct": activation_rate,
        },
        "activity": {
            "dau": await _active_since(timedelta(days=1)),
            "wau": await _active_since(timedelta(days=7)),
            "mau": await _active_since(timedelta(days=30)),
        },
        "transactions": {
            "total": int(total_tx),
            "avg_per_user": round(total_tx / total_users, 1) if total_users else 0,
        },
        "retention": retention,
        "onboarding_funnel": onboarding_funnel,
        "import_funnel": import_funnel,
        "categories_distribution": [
            {"id": str(row.id) if row.id else None, "name": row.name or "Без категории",
             "amount": float(row.amount), "transactions": row.transactions}
            for row in categories
        ],
        "top_merchants": [
            {"name": row.name, "amount": float(row.amount), "transactions": row.transactions}
            for row in merchants
        ],
        "auto_categorized": {
            "imported_7d": imported,
            "categorized_7d": auto_categorized,
            "rate_pct": round(auto_categorized / imported * 100, 1) if imported else None,
        },
        "events_last_7d": {row[0]: int(row[1]) for row in events_7d},
    }