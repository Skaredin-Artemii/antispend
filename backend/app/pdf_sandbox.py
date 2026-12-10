import json
import re
import subprocess
import sys
import time
from pathlib import Path

from app.services.pdf_parser import parse_pdf_statement

SPOOL = Path("/pdf-spool")
TOKEN = re.compile(r"[0-9a-f]{32}")


def parse_file(source: Path) -> dict:
    try:
        columns, rows = parse_pdf_statement(source.read_bytes())
        return {"columns": columns, "rows": rows}
    except ValueError as exc:
        return {"error": str(exc)}


def run() -> None:
    while True:
        for source in SPOOL.glob("*.pdf"):
            if not TOKEN.fullmatch(source.stem):
                continue
            try:
                subprocess.run(
                    [sys.executable, "-m", "app.pdf_sandbox", source.stem],
                    check=True, timeout=20,
                )
            except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
                if source.exists():
                    publish(source, {"error": "Не удалось разобрать PDF за отведённое время"})
            finally:
                source.unlink(missing_ok=True)
        time.sleep(0.25)


def publish(source: Path, result: dict) -> None:
    temporary = source.with_suffix(".tmp-json")
    temporary.write_text(json.dumps(result), encoding="utf-8")
    temporary.replace(source.with_suffix(".json"))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        run()
    elif len(sys.argv) == 2 and TOKEN.fullmatch(sys.argv[1]):
        source = SPOOL / f"{sys.argv[1]}.pdf"
        publish(source, parse_file(source))
