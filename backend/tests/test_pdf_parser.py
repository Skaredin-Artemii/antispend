from io import BytesIO

import pytest
from reportlab.pdfgen import canvas

from app.config import settings
from app.routers import import_jobs
from app.services.pdf_parser import parse_pdf_statement


def statement(bank="ANTISPEND DEMO BANK") -> bytes:
    stream = BytesIO()
    doc = canvas.Canvas(stream)
    doc.setFont("Helvetica-Bold", 17)
    doc.drawString(54, 780, bank)
    doc.setFont("Courier", 11)
    doc.drawString(54, 744, "Date | Debit | Credit | Merchant")
    doc.drawString(54, 723, "2025-01-02 | 120.50 | | Cafe")
    doc.drawString(54, 702, "2025-01-03 | | 300 | Scholarship")
    doc.showPage()
    doc.save()
    return stream.getvalue()


def test_pdf_template_and_unknown_bank():
    columns, rows = parse_pdf_statement(statement())
    assert columns == ["Date", "Debit", "Credit", "Merchant"]
    assert rows[0] == {"Date": "2025-01-02", "Debit": "120.50", "Credit": "", "Merchant": "Cafe"}
    assert rows[1]["Credit"] == "300"
    with pytest.raises(ValueError, match="не поддерживается"):
        parse_pdf_statement(statement("OTHER BANK"))
    with pytest.raises(ValueError, match="до 5 МБ"):
        parse_pdf_statement(b"not a pdf")


async def test_pdf_api_lifecycle(auth_client, db, monkeypatch):
    from uuid import UUID

    from app.models import ImportJob

    monkeypatch.setattr(settings, "PDF_ENABLED", True)
    queued = []
    objects = {}

    def upload(key, data):
        objects[key] = data

    async def enqueue(job, key):
        queued.append((job, key))

    monkeypatch.setattr(import_jobs, "verify_pdf", lambda content: None)
    monkeypatch.setattr(import_jobs, "upload_object", upload)
    monkeypatch.setattr(import_jobs, "enqueue_pdf", enqueue)
    response = await auth_client.post("/api/v1/me/import/pdf", files={
        "file": ("sample.pdf", statement(), "application/pdf"),
    })
    assert response.status_code == 202
    identifier = UUID(response.json()["id"])
    path = f"/api/v1/me/import/{identifier}"
    assert (await auth_client.get(path)).json()["status"] == "parsing"
    assert queued[0][0] == identifier
    columns, rows = parse_pdf_statement(objects.pop(queued[0][1]))
    job = await db.get(ImportJob, identifier)
    job.status, job.columns, job.rows_parsed, job.rows_total = "ready", columns, rows, len(rows)
    await db.commit()
    assert (await auth_client.get(path)).json()["rows_total"] == 2
    commit = await auth_client.post(f"{path}/commit", json={
        "mapping": {"date": "Date", "debit": "Debit", "credit": "Credit", "merchant": "Merchant"},
    })
    assert commit.status_code == 200
    assert commit.json()["imported"] == 1
