from uuid import UUID

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Entitlement
from app.services.entitlements import PREMIUM_FEATURES


async def test_signup_grants_premium_forever(auth_client: AsyncClient, db: AsyncSession) -> None:
    response = await auth_client.get("/api/v1/me")

    assert response.status_code == 200
    profile = response.json()
    assert set(profile["features"]) == PREMIUM_FEATURES

    result = await db.execute(
        select(Entitlement).where(Entitlement.user_id == UUID(profile["id"]))
    )
    entitlement = result.scalar_one()
    assert entitlement.plan_code == "premium"
    assert entitlement.expires_at is None
