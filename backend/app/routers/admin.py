from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_admin_user
from app.models import AuditLog, Transaction, User

router = APIRouter(prefix="/admin", tags=["admin"])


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
        "events_last_7d": {row[0]: int(row[1]) for row in events_7d},
    }