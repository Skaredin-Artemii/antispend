from datetime import datetime
from unittest.mock import AsyncMock
from urllib.parse import urlsplit
from uuid import UUID
from zoneinfo import ZoneInfo

from app.config import settings
from app.models import Transaction
from app.routers import cron
from app.services import email


async def test_cron_sends_once_and_can_unsubscribe(auth_client, db, monkeypatch):
    fake_smtp = AsyncMock()
    monkeypatch.setattr(email.aiosmtplib, "send", fake_smtp)
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(settings, "SMTP_FROM", "reminders@example.com")
    monkeypatch.setattr(settings, "REMINDER_CRON_SECRET", "test-cron")
    monkeypatch.setattr(cron, "reminder_now", lambda: datetime(2025, 1, 10, 21, tzinfo=ZoneInfo("Europe/Moscow")))
    assert (await auth_client.put("/api/v1/me/reminders", json={"enabled": True, "hour": 20})).status_code == 200
    path = "/api/v1/cron/send-reminders"
    assert (await auth_client.post(path)).status_code == 404
    headers = {"X-Cron-Secret": "test-cron"}
    assert (await auth_client.post(path, headers=headers)).json() == {"sent": 1}
    assert (await auth_client.post(path, headers=headers)).json() == {"sent": 0}
    assert fake_smtp.await_count == 1

    message = fake_smtp.call_args.args[0]
    link = next(line.split(" ", 1)[1] for line in message.get_body(
        preferencelist=("plain",)
    ).get_content().splitlines() if line.startswith("Отписаться:"))
    url = urlsplit(link)
    response = await auth_client.get(f"{url.path}?{url.query}")
    assert response.status_code == 303
    assert (await auth_client.get("/api/v1/me/reminders")).json()["enabled"] is False


async def test_no_reminder_when_user_already_spent(auth_client, db, monkeypatch):
    now = datetime(2025, 1, 10, 21, tzinfo=ZoneInfo("Europe/Moscow"))
    monkeypatch.setattr(cron, "reminder_now", lambda: now)
    monkeypatch.setattr(settings, "REMINDER_CRON_SECRET", "test-cron")
    sender = AsyncMock()
    monkeypatch.setattr(cron, "send_email", sender)
    user_id = UUID((await auth_client.get("/api/v1/me")).json()["id"])
    db.add(Transaction(user_id=user_id, spent_on=now.date(), amount=20))
    await db.commit()
    await auth_client.put("/api/v1/me/reminders", json={"enabled": True, "hour": 20})
    result = await auth_client.post("/api/v1/cron/send-reminders", headers={"X-Cron-Secret": "test-cron"})
    assert result.json() == {"sent": 0}
    sender.assert_not_called()


async def test_push_registration_and_delivery(auth_client, db, monkeypatch):
    sender = AsyncMock(return_value="sent")
    monkeypatch.setattr(cron, "send_push", sender)
    monkeypatch.setattr(settings, "REMINDER_CRON_SECRET", "test-cron")
    monkeypatch.setattr(cron, "reminder_now", lambda: datetime(2025, 1, 10, 21, tzinfo=ZoneInfo("Europe/Moscow")))
    endpoint = "https://fcm.googleapis.com/fcm/send/test"
    body = {"endpoint": endpoint, "keys": {"p256dh": "A" * 87, "auth": "B" * 22}}
    path = "/api/v1/me/push/subscribe"
    assert (await auth_client.post(path, json={**body, "endpoint": "https://example.com/push"})).status_code == 400
    assert (await auth_client.post(path, json=body)).status_code == 204
    await auth_client.put("/api/v1/me/reminders", json={"enabled": True, "hour": 20})
    result = await auth_client.post("/api/v1/cron/send-reminders", headers={"X-Cron-Secret": "test-cron"})
    assert result.json() == {"sent": 1}
    sender.assert_awaited_once()
    assert sender.call_args.args[0]["endpoint"] == endpoint
    assert (await auth_client.request("DELETE", path, json={"endpoint": endpoint})).status_code == 204
