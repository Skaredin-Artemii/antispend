from datetime import date, timedelta
from uuid import UUID

from app.models import Category, Transaction, User


async def test_category_budget_amount_scope_and_insight(auth_client, db):
    user_id = UUID((await auth_client.get("/api/v1/me")).json()["id"])
    other = User(email="other@example.com")
    db.add(other)
    await db.flush()
    category = Category(name="Еда", slug="food")
    private = Category(name="Чужая", slug="private", user_id=other.id)
    db.add_all([category, private])
    await db.flush()
    today = date.today()
    db.add_all([
        Transaction(user_id=user_id, category_id=category.id, amount=125, spent_on=today),
        Transaction(user_id=user_id, category_id=category.id, amount=500, spent_on=today.replace(day=1) - timedelta(days=1)),
        Transaction(user_id=other.id, category_id=category.id, amount=200, spent_on=today),
    ])
    await db.commit()
    root = "/api/v1/me/category-budgets"
    assert (await auth_client.put(f"{root}/{private.id}", json={"amount": 100})).status_code == 404
    assert (await auth_client.put(f"{root}/{category.id}", json={"amount": 0})).status_code == 422
    response = await auth_client.put(f"{root}/{category.id}", json={"amount": 100})
    assert response.status_code == 200
    assert response.json()["spent"] == 125
    assert len((await auth_client.get(root)).json()) == 1
    insights = (await auth_client.get("/api/v1/me/insights")).json()
    assert any(item["type"] == "category_budget_over" for item in insights)
    assert (await auth_client.delete(f"{root}/{category.id}")).status_code == 204
    assert (await auth_client.get(root)).json() == []
