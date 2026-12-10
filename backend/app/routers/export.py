import csv
import io
from datetime import date

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models import Category, Transaction, User
from app.services.analytics import log_event

router = APIRouter(prefix="/me/export", tags=["export"])

HEADERS = ["Дата", "Сумма", "Валюта", "Категория", "Мерчант", "Заметка", "Источник"]


async def _fetch_rows(db: AsyncSession, user_id, period: str):
    q = (
        select(Transaction, Category.name)
        .outerjoin(Category, Category.id == Transaction.category_id)
        .where(Transaction.user_id == user_id)
        .order_by(Transaction.spent_on.desc(), Transaction.created_at.desc())
    )
    if period == "month":
        today = date.today()
        start = today.replace(day=1)
        q = q.where(Transaction.spent_on >= start)
    elif period == "year":
        today = date.today()
        start = today.replace(month=1, day=1)
        q = q.where(Transaction.spent_on >= start)

    result = await db.execute(q)
    rows = []
    for tx, cat_name in result.all():
        rows.append(
            {
                "date": tx.spent_on.isoformat(),
                "amount": float(tx.amount),
                "currency": tx.currency,
                "category": cat_name or "",
                "merchant": tx.merchant or "",
                "note": tx.note or "",
                "source": tx.source,
            }
        )
    return rows


@router.get("/csv")
async def export_csv(
    period: str = Query("all", pattern="^(all|month|year)$"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = await _fetch_rows(db, user.id, period)

    buf = io.StringIO()
    buf.write("\ufeff")  # BOM, чтобы Excel открыл UTF-8 корректно
    writer = csv.writer(buf, delimiter=";")
    writer.writerow(HEADERS)
    for r in rows:
        writer.writerow(
            [
                r["date"],
                r["amount"],
                r["currency"],
                r["category"],
                r["merchant"],
                r["note"],
                r["source"],
            ]
        )
    buf.seek(0)

    await log_event(
        db, user.id, "export_clicked", {"format": "csv", "period": period, "rows": len(rows)}
    )

    filename = f"antispend_{period}_{date.today().isoformat()}.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/xlsx")
async def export_xlsx(
    period: str = Query("all", pattern="^(all|month|year)$"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = await _fetch_rows(db, user.id, period)

    wb = Workbook()
    ws = wb.active
    ws.title = "Траты"
    ws.append(HEADERS)
    for r in rows:
        ws.append(
            [
                r["date"],
                r["amount"],
                r["currency"],
                r["category"],
                r["merchant"],
                r["note"],
                r["source"],
            ]
        )
    ws.column_dimensions["A"].width = 12
    ws.column_dimensions["B"].width = 12
    ws.column_dimensions["D"].width = 18
    ws.column_dimensions["E"].width = 20
    ws.column_dimensions["F"].width = 24

    stream = io.BytesIO()
    wb.save(stream)
    stream.seek(0)

    await log_event(
        db, user.id, "export_clicked", {"format": "xlsx", "period": period, "rows": len(rows)}
    )

    filename = f"antispend_{period}_{date.today().isoformat()}.xlsx"
    return StreamingResponse(
        stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )