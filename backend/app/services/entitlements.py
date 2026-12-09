from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Entitlement, Plan, User

FREE_FEATURES = {"transactions.basic", "categories.default", "budget.month"}
PREMIUM_FEATURES = FREE_FEATURES | {
    "goals.unlimited",
    "insights.extended",
    "export.csv",
    "export.xlsx",
    "export.pdf",
    "import.csv",
    "import.xlsx",
    "history.unlimited",
    "ai.explain",
    "categories.custom",
    "reminders",
    "themes",
}

PLAN_DEFS = [
    ("free", "Free", sorted(FREE_FEATURES)),
    ("premium", "Premium", sorted(PREMIUM_FEATURES)),
]


async def ensure_plans(db: AsyncSession) -> None:
    existing = {p.code for p in (await db.execute(select(Plan))).scalars()}
    for code, name, features in PLAN_DEFS:
        if code not in existing:
            db.add(Plan(code=code, name=name, features={"items": features}))
    await db.commit()


async def grant_premium_forever(db: AsyncSession, user: User, source: str = "launch_bonus") -> None:
    """Временно: всем выдаём premium бессрочно. Монетизацию включаем позже."""
    db.add(Entitlement(user_id=user.id, plan_code="premium", source=source, expires_at=None))
    await db.commit()


async def current_features(db: AsyncSession, user: User) -> set[str]:
    now = datetime.now(tz=timezone.utc)
    rows = (
        await db.execute(
            select(Plan)
            .join(Entitlement, Entitlement.plan_code == Plan.code)
            .where(Entitlement.user_id == user.id)
            .where((Entitlement.expires_at.is_(None)) | (Entitlement.expires_at > now))
        )
    ).scalars().all()

    if not rows:
        return set(FREE_FEATURES)

    features: set[str] = set()
    for plan in rows:
        features |= set(plan.features.get("items", []))
    return features