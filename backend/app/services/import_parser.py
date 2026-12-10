import csv
import io
import re
from datetime import date, datetime
from typing import Any

import openpyxl

ENCODINGS = ["utf-8-sig", "utf-8", "cp1251", "windows-1251", "koi8-r", "mac_cyrillic"]

RU_MONTHS = {
    "янв": 1, "января": 1,
    "фев": 2, "февраля": 2,
    "мар": 3, "марта": 3,
    "апр": 4, "апреля": 4,
    "май": 5, "мая": 5,
    "июн": 6, "июня": 6,
    "июл": 7, "июля": 7,
    "авг": 8, "августа": 8,
    "сен": 9, "сент": 9, "сентября": 9,
    "окт": 10, "октября": 10,
    "ноя": 11, "нояб": 11, "ноября": 11,
    "дек": 12, "декабря": 12,
}

DATE_FORMATS = [
    "%Y-%m-%d",
    "%d.%m.%Y",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%Y/%m/%d",
    "%d.%m.%y",
    "%d/%m/%y",
    "%Y.%m.%d",
]


def _to_str(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, datetime):
        return val.date().isoformat()
    if isinstance(val, date):
        return val.isoformat()
    s = str(val)
    # Убираем BOM и невидимые символы
    s = s.replace("\ufeff", "").replace("\u200b", "").strip()
    return s


def _clean_headers(raw_headers: list[Any]) -> list[str]:
    headers: list[str] = []
    for i, h in enumerate(raw_headers):
        name = _to_str(h)
        if not name:
            name = f"col_{i}"
        headers.append(name)
    # Убираем дубли (добавляем суффикс)
    seen: dict[str, int] = {}
    result: list[str] = []
    for h in headers:
        if h in seen:
            seen[h] += 1
            result.append(f"{h}_{seen[h]}")
        else:
            seen[h] = 0
            result.append(h)
    return result


def _is_probably_header(row: list[Any]) -> bool:
    """Заголовок — строка с >=2 непустыми разными по смыслу ячейками."""
    non_empty = [c for c in row if _to_str(c)]
    if len(non_empty) < 2:
        return False
    # Все ячейки — числа? Значит, это не заголовок
    numeric = 0
    for c in non_empty:
        try:
            float(_to_str(c).replace(",", ".").replace(" ", ""))
            numeric += 1
        except ValueError:
            pass
    return numeric < len(non_empty) / 2


def _find_header_row(rows: list[list[Any]]) -> int | None:
    for i in range(min(len(rows), 20)):  # смотрим первые 20 строк
        if _is_probably_header(rows[i]):
            return i
    return None


def parse_csv(content: bytes) -> tuple[list[str], list[dict[str, str]]]:
    text: str | None = None
    for enc in ENCODINGS:
        try:
            text = content.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise ValueError("Не удалось определить кодировку файла")

    sample = text[:16384]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        delimiter = dialect.delimiter
    except csv.Error:
        counts = {
            ";": sample.count(";"),
            ",": sample.count(","),
            "\t": sample.count("\t"),
            "|": sample.count("|"),
        }
        delimiter = max(counts, key=counts.get) if max(counts.values()) > 0 else ";"

    all_rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    if not all_rows:
        return [], []

    header_idx = _find_header_row(all_rows)
    if header_idx is None:
        header_idx = 0

    headers = _clean_headers(all_rows[header_idx])
    data: list[dict[str, str]] = []
    for raw in all_rows[header_idx + 1:]:
        if not raw or not any(_to_str(c) for c in raw):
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
        all_rows = [list(r) for r in ws.iter_rows(values_only=True)]
        if not all_rows:
            return [], []

        header_idx = _find_header_row(all_rows)
        if header_idx is None:
            header_idx = 0

        headers = _clean_headers(all_rows[header_idx])
        data: list[dict[str, str]] = []
        for raw in all_rows[header_idx + 1:]:
            if not raw or not any(v is not None and _to_str(v) for v in raw):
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
        "amount": re.compile(r"сумм|amount|расход|debit|списан|итог|оборот", re.I),
        "merchant": re.compile(r"описан|merchant|назнач|контрагент|получат|категор|детали", re.I),
        "note": re.compile(r"примеч|note|коммент", re.I),
    }
    result: dict[str, str | None] = {k: None for k in patterns}
    for field, pat in patterns.items():
        for col in columns:
            if pat.search(col):
                result[field] = col
                break
    return result


def _normalize_ru_date(value: str) -> str:
    """'15 янв 2025' → '15.01.2025', '15 января 2025' → '15.01.2025'."""
    s = value.strip().lower()
    m = re.match(r"^(\d{1,2})\s+([а-яё]+)\s+(\d{2,4})$", s)
    if m:
        day = m.group(1)
        month_name = m.group(2)
        year = m.group(3)
        month = RU_MONTHS.get(month_name)
        if month:
            return f"{int(day):02d}.{month:02d}.{year}"
    return value


def parse_date(value: str) -> date | None:
    s = (value or "").strip()
    if not s:
        return None
    # Убираем BOM, невидимые, время
    s = s.replace("\ufeff", "").strip()
    s = s.split(" ")[0] if " " in s and not re.match(r"^\d{1,2}\s+[а-яё]", s.lower()) else s
    s = s.split("T")[0]
    # Пробуем русский формат
    s_normalized = _normalize_ru_date(s)
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(s_normalized, fmt).date()
        except ValueError:
            continue
    return None


def parse_amount(value: str) -> float | None:
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    # Убираем неразрывные пробелы и прочие разделители тысяч
    s = s.replace("\u00a0", " ").replace("\u202f", " ").replace("\u2009", " ")
    # Убираем всё, что не цифра, минус, точка, запятая, пробел
    s = re.sub(r"[^\d\-., ]", "", s).strip()
    if not s:
        return None
    # Убираем пробелы внутри числа (разделители тысяч)
    s = s.replace(" ", "")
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