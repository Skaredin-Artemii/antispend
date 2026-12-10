from sqlalchemy import select

from app.models import AuditLog, Transaction
from app.routers import import_jobs
from app.services.categories import ensure_defaults


async def upload(client, csv):
    response = await client.post("/api/v1/me/import/upload", files={"file": ("sample.csv", csv)})
    assert response.status_code == 201
    return response.json()


async def test_commit_deduplicates_and_skips_bad_and_credit_rows(auth_client, db):
    await ensure_defaults(db)
    job = await upload(auth_client, """Date;Debit;Credit;Merchant
2025-01-10;120;;Кофе
2025-01-10;120;;Кофе
2025-01-11;;100;Стипендия
bad;300;;Кафе
2099-01-09;400;;Кафе
2025-01-09;oops;;Кафе
""".encode())
    body = {"mapping": {"date": "Date", "debit": "Debit", "credit": "Credit", "merchant": "Merchant"}}
    path = f"/api/v1/me/import/{job['id']}/commit"
    response = await auth_client.post(path, json=body)
    assert response.status_code == 200
    data = response.json()
    assert (data["imported"], data["skipped"], data["auto_categorized"]) == (1, 5, 1)
    assert len(data["errors"]) == 3
    assert "будущем" in data["errors"][1]
    assert (await auth_client.post(path, json=body)).status_code == 400
    assert (await db.scalar(select(Transaction))).category_id is not None

    second = await upload(auth_client, "Date;Amount;Debit;Merchant\n2025-01-10;120;999;Кофе".encode())
    response = await auth_client.post(f"/api/v1/me/import/{second['id']}/commit", json={
        "mapping": {"date": "Date", "amount": "Amount", "debit": "Debit", "merchant": "Merchant"},
    })
    assert response.json()["imported"] == 0


async def test_failed_commit_is_resettable(auth_client, db, monkeypatch):
    job = await upload(auth_client, b"Date;Amount\n2025-01-10;123")
    path = f"/api/v1/me/import/{job['id']}"

    async def fail(*args):
        raise RuntimeError("failure")

    monkeypatch.setattr(import_jobs, "_import_rows", fail)
    response = await auth_client.post(f"{path}/commit", json={
        "mapping": {"date": "Date", "amount": "Amount"},
    })
    assert response.status_code == 500
    assert (await auth_client.get(path)).json()["status"] == "error"
    assert await db.scalar(select(AuditLog).where(AuditLog.action == "import_commit_failed"))
    assert (await auth_client.delete(path)).status_code == 204


async def test_commit_deduplicates_amounts_at_storage_precision(auth_client):
    body = {"mapping": {"date": "Date", "amount": "Amount", "merchant": "Merchant"}}
    for incoming, expected in (("1.005", 1), ("1.01", 0)):
        job = await upload(auth_client, f"Date;Amount;Merchant\n2025-01-10;{incoming};Cafe".encode())
        response = await auth_client.post(f"/api/v1/me/import/{job['id']}/commit", json=body)
        assert response.status_code == 200
        assert response.json()["imported"] == expected
