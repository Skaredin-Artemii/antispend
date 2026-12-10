from datetime import date, datetime
from io import BytesIO
from pathlib import Path

import openpyxl
import pytest

from app.services.import_parser import detect_mapping, parse_amount, parse_csv, parse_date, parse_xlsx

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.mark.parametrize(
    "value, expected",
    [
        ("2025-01-10T12:15:00", date(2025, 1, 10)),
        ("10.01.2025 12:15", date(2025, 1, 10)),
        ("10 января 2025", date(2025, 1, 10)),
        ("10 янв 25", date(2025, 1, 10)),
        ("10/01/2025", date(2025, 1, 10)),
        ("32.01.2025", None),
        ("10 foo 2025", None),
        ("", None),
    ],
)
def test_parse_date(value, expected):
    assert parse_date(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("−1 234,56 ₽", 1234.56),
        ("1,234.56", 1234.56),
        ("1.234,56", 1234.56),
        ("+4\u2009000", 4000),
        ("(3\u00a0500,12)", 3500.12),
        ("1.2.3", None),
        ("9" * 400, None),
        ("$", None),
        ("", None),
        (None, None),
    ],
)
def test_parse_amount(value, expected):
    assert parse_amount(value) == expected


@pytest.mark.parametrize(
    "filename, merchant, amount",
    [
        ("01_utf8_bom.csv", "Кофе", 45.50),
        ("02_cp1251.csv", "Пятёрочка", 70),
        ("03_tabs.csv", "Taxi", 80),
        ("04_preamble.csv", "Кафе", 100),
        ("05_debit_credit.csv", "Кофе", 110),
        ("06_amounts.csv", "Кафе", 1234.56),
        ("07_quoted_newline.csv", "Кофе\nзал 2", 555),
    ],
)
def test_parse_csv(filename, merchant, amount):
    columns, rows = parse_csv((FIXTURES / filename).read_bytes())
    mapping = detect_mapping(columns)
    assert rows[0][mapping["merchant"]] == merchant
    assert parse_amount(rows[0][mapping["amount"] or mapping["debit"]]) == amount


def test_csv_empty_and_missing_cells():
    assert parse_csv(b"") == ([], [])
    assert parse_csv(b"\nDate;Amount;Note\n2025-01-10;42\n;;\n")[1] == [
        {"Date": "2025-01-10", "Amount": "42", "Note": ""}
    ]


@pytest.mark.parametrize("with_rows", [True, False])
def test_parse_xlsx(with_rows):
    workbook = openpyxl.Workbook()
    if with_rows:
        workbook.active.append(["Date", "Amount", "Amount", None, "Note"])
        workbook.active.append([datetime(2025, 1, 10), 25.5])
        workbook.active.append([None] * 5)
    stream = BytesIO()
    workbook.save(stream)
    columns, rows = parse_xlsx(stream.getvalue())
    if with_rows:
        assert columns == ["Date", "Amount", "Amount_1", "col_3", "Note"]
        assert rows[0] == dict(zip(columns, ["2025-01-10", "25.5", "", "", ""]))
    else:
        assert columns == rows == []


@pytest.mark.parametrize(
    "columns, expected",
    [
        (["Операция", "Дата", "Сумма", "Расход", "Приход", "Примечание"],
         {"date": "Дата", "amount": "Сумма", "debit": "Расход", "credit": "Приход",
          "merchant": None, "note": "Примечание"}),
        (["a", "b"], dict.fromkeys(["date", "amount", "debit", "credit", "merchant", "note"])),
    ],
)
def test_detect_mapping(columns, expected):
    assert detect_mapping(columns) == expected
