import csv
import io
import re
from datetime import date, datetime
from typing import Any

import openpyxl


def _to_str(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, datetime):
        return val.date().isoformat()
    if isinstance(val, date):
        return val.isoformat()
    return str(val).strip()


def parse_csv(content: bytes) -> tuple[list[str], list[dict[str, str]]]:
    text: str | None = None
    for enc in ("utf-8-sig", "utf-8", "cp1251", "windows-1251"):
        try:
            text = content.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise ValueError("Не удалось определить кодировку файла")

    sample = text[:8192]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        delimiter = dialect.delimiter
    except csv.Error:
        delimiter = ";" if sample.count(";") > sample.count(",") else ","

    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    rows = list(reader)
    if not rows:
        return [], []

    headers = [_to_str(h) or f"col_{i}" for i, h in enumerate(rows[0])]
    data: list[dict[str, str]] = []
    for raw in rows[1:]:
        if not raw or not any(raw):
            continue
        row: dict[str, str] = {}
        for i, h in enumerate(headers):
            row[h] = _to_str(raw[i]) if i < len(raw) else ""
        data.append(row)
    return headers, data


def parse_xlsx(content: bytes) -> tuple[list[str], list[dict[str, str]]]:
    wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    try:
        ws = wb.active
        rows_iter = ws.iter_rows(values_only=True)
        try:
            header_row = next(rows_iter)
        except StopIteration:
            return [], []

        headers = [_to_str(h) or f"col_{i}" for i, h in enumerate(header_row)]

        data: list[dict[str, str]] = []
        for raw in rows_iter:
            if not raw or not any(v is not None for v in raw):
                continue
            row: dict[str, str] = {}
            for i, h in enumerate(headers):
                row[h] = _to_str(raw[i]) if i < len(raw) else ""
            data.append(row)
        return headers, data
    finally:
        wb.close()


def detect_mapping(columns: list[str]) -> dict[str, str | None]:
    patterns = {
        "date": re.compile(r"дата|date|время|time|операц", re.I),
        "amount": re.compile(r"сумм|amount|расход|debit|списан|итог", re.I),
        "merchant": re.compile(r"описан|merchant|назнач|контрагент|получат|категор", re.I),
        "note": re.compile(r"примеч|note|коммент", re.I),
    }
    result: dict[str, str | None] = {k: None for k in patterns}
    for field, pat in patterns.items():
        for col in columns:
            if pat.search(col):
                result[field] = col
                break
    return result

DATE_FORMATS = [
    "%Y-%m-%d",
    "%d.%m.%Y",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%Y/%m/%d",
    "%d.%m.%y",
    "%d/%m/%y",
]


def parse_date(value: str) -> date | None:
    s = (value or "").strip()
    if not s:
        return None
    # Иногда в дате есть время: "2025-01-15 14:30:00"
    s_short = s.split(" ")[0].split("T")[0]
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(s_short, fmt).date()
        except ValueError:
            continue
    return None


def parse_amount(value: str) -> float | None:
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    # Убираем всё, что не цифра, минус, точка, запятая
    s = re.sub(r"[^\d\-.,]", "", s)
    if not s:
        return None
    # Если и точка, и запятая — считаем, что запятая — разделитель тысяч
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            # 1.234,56 → 1234.56
            s = s.replace(".", "").replace(",", ".")
        else:
            # 1,234.56 → 1234.56
            s = s.replace(",", "")
    else:
        s = s.replace(",", ".")
    try:
        return abs(float(s))
    except ValueError:
        return None