from io import BytesIO

import pdfplumber

from app.services.pdf_banks import demo

MAX_PDF_SIZE = 5 * 1024 * 1024
MAX_PDF_PAGES = 60
MAX_PDF_ROWS = 5000


def parse_pdf_statement(content: bytes) -> tuple[list[str], list[dict[str, str]]]:
    if not content.startswith(b"%PDF-") or len(content) > MAX_PDF_SIZE:
        raise ValueError("Укажите PDF размером до 5 МБ")
    try:
        with pdfplumber.open(BytesIO(content)) as document:
            if len(document.pages) > MAX_PDF_PAGES:
                raise ValueError("В PDF слишком много страниц")
            pages = [page.extract_text() or "" for page in document.pages]
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Не удалось прочитать PDF") from exc

    if not pages or not pages[0].startswith(demo.BANK_MARKER + "\n"):
        raise ValueError("Формат этой выписки пока не поддерживается")
    rows = demo.parse_rows(pages, MAX_PDF_ROWS)
    if not rows:
        raise ValueError("В выписке нет операций")
    return list(demo.HEADER), rows
