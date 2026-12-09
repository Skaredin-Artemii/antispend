from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Category

DEFAULT_CATEGORIES = [
    ("food", "Еда", "utensils", "#E8A13A"),
    ("groceries", "Продукты", "basket", "#2F6B4F"),
    ("transport", "Транспорт", "bus", "#3E6B8E"),
    ("study", "Учёба", "book", "#6B4F8E"),
    ("entertainment", "Развлечения", "sparkles", "#B4543E"),
    ("health", "Здоровье", "heart", "#8E4F6B"),
    ("subscriptions", "Подписки", "repeat", "#4F6B8E"),
    ("other", "Прочее", "circle", "#6B6862"),
]


async def ensure_defaults(db: AsyncSession) -> None:
    existing = {
        row.slug
        for row in (
            await db.execute(select(Category).where(Category.user_id.is_(None)))
        ).scalars()
    }
    for slug, name, icon, color in DEFAULT_CATEGORIES:
        if slug not in existing:
            db.add(
                Category(
                    user_id=None,
                    slug=slug,
                    name=name,
                    icon=icon,
                    color=color,
                    is_default=True,
                )
            )
    await db.commit()