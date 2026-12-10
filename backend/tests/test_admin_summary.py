from datetime import date

from app.config import settings
from app.models import Transaction
from app.services.analytics import log_event


async def test_admin_summary_and_events(auth_client, db, monkeypatch):
    assert (await auth_client.get("/api/v1/admin/me")).status_code == 404
    assert (await auth_client.get("/api/v1/admin/analytics/summary")).status_code == 404
    profile = (await auth_client.get("/api/v1/me")).json()
    monkeypatch.setattr(settings, "ADMIN_EMAILS", profile["email"])
    assert (await auth_client.get("/api/v1/admin/me")).json() == {"is_admin": True}

    for index in (1, 1, 2):
        response = await auth_client.post("/api/v1/events", json={
            "event": "onboarding_step_viewed", "props": {"step": index},
        })
        assert response.status_code == 204

    from uuid import UUID
    user_id = UUID(profile["id"])
    db.add(Transaction(user_id=user_id, spent_on=date.today(), amount=120, merchant="Кофе"))
    await db.commit()
    await log_event(db, user_id, "tx_imported", {"imported": 1, "auto": 0})
    response = await auth_client.get("/api/v1/admin/analytics/summary")
    assert response.status_code == 200
    summary = response.json()
    assert [step["users"] for step in summary["onboarding_funnel"]] == [1, 1, 0, 0]
    assert summary["categories_distribution"][0]["amount"] == 120
    assert summary["top_merchants"][0]["name"] == "Кофе"
    assert summary["auto_categorized"]["rate_pct"] == 0
