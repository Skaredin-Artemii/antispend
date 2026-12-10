from uuid import UUID

from app.models import Category, Goal, User
from app.security import create_unsubscribe_token


async def test_user_scope_for_goals_and_transactions(auth_client, db):
    user = User(email="owner@example.com")
    db.add(user)
    await db.flush()
    goal = Goal(user_id=user.id, title="Private", target_amount=100)
    category = Category(user_id=user.id, slug="private", name="Private")
    db.add_all([goal, category])
    await db.commit()
    assert (await auth_client.delete(f"/api/v1/me/goals/{goal.id}")).status_code == 404
    assert (await auth_client.post(f"/api/v1/me/goals/{goal.id}/contribute", json={"amount": 10})).status_code == 404
    response = await auth_client.post("/api/v1/transactions", json={
        "amount": 10, "spent_on": "2025-01-02", "category_id": str(category.id),
    })
    assert response.status_code == 400


async def test_health_headers_metrics_and_login_rate_limit(client):
    health = await client.get("/health")
    assert health.headers["Content-Security-Policy"].startswith("default-src 'none'")
    await client.get("/openapi.json")
    assert "http_request_duration_seconds" in (await client.get("/metrics")).text
    for _ in range(5):
        response = await client.post("/api/v1/auth/magic-link/request", json={"email": "rate@example.com"})
        assert response.status_code == 200
    assert (await client.post(
        "/api/v1/auth/magic-link/request", json={"email": "rate@example.com"}
    )).status_code == 429


async def test_unsubscribe_jwt_cannot_access_profile(auth_client, client):
    profile = (await auth_client.get("/api/v1/me")).json()
    token = create_unsubscribe_token(str(UUID(profile["id"])))
    assert (await client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})).status_code == 401
    assert (await auth_client.get("/api/v1/auth/unsubscribe", params={
        "token": auth_client.headers["Authorization"].split()[1],
    })).status_code == 400
