"""Development email adapter: logs messages and writes them to ./dev_outbox instead of sending."""
import logging
from datetime import datetime
from pathlib import Path

log = logging.getLogger("email")
OUTBOX = Path("dev_outbox")


def send_email(to: str, subject: str, body: str) -> None:
    try:
        OUTBOX.mkdir(exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        (OUTBOX / f"{stamp}.txt").write_text(f"To: {to}\nSubject: {subject}\n\n{body}\n", encoding="utf-8")
    except OSError as exc:
        log.warning("Could not write dev outbox: %s", exc)
    log.info("DEV EMAIL to=%s subject=%s\n%s", to, subject, body)
