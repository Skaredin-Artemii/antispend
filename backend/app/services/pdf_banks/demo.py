from app.services.import_parser import parse_amount, parse_date

BANK_MARKER = "ANTISPEND DEMO BANK"
HEADER = ("Date", "Debit", "Credit", "Merchant")


def parse_rows(pages: list[str], max_rows: int) -> list[dict[str, str]]:
    rows = []
    reading = False
    for page in pages:
        for line in page.splitlines():
            cells = tuple(part.strip() for part in line.split("|", 3))
            if cells == HEADER:
                reading = True
                continue
            if len(cells) != len(HEADER) or not reading or parse_date(cells[0]) is None:
                continue
            if parse_amount(cells[1]) is None and parse_amount(cells[2]) is None:
                continue
            if len(rows) >= max_rows:
                raise ValueError(f"В PDF больше {max_rows} операций")
            rows.append(dict(zip(HEADER, cells)))
    return rows
