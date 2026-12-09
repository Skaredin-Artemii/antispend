import asyncio

from app.db import SessionLocal
from app.services.categories import ensure_defaults
from app.services.entitlements import ensure_plans


async def main() -> None:
    async with SessionLocal() as db:
        await ensure_plans(db)
        await ensure_defaults(db)
    print("seed ok")


if __name__ == "__main__":
    asyncio.run(main())