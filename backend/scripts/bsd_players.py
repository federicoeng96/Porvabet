#!/usr/bin/env python3
"""Downloads player data from Bzzoiro Sports Data and writes a report about it.

Run by `Dati-Giocatori.cmd`. It needs BSD_API_KEY in backend/.env, stays within the free
daily limit and can be stopped and started again at any time. The site does not use this data.

Usage:
    python scripts/bsd_players.py            # download, then report
    python scripts/bsd_players.py --report   # report only
"""

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.bsd.client import BsdClient, BsdStop, DailyLimit
from app.bsd.download import Download
from app.bsd.report import build_report
from app.config import settings
from app.db.session import SessionLocal

REPORT = Path(__file__).resolve().parents[2] / "rapporto_bsd.txt"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", action="store_true")
    only_report = parser.parse_args().report
    key = settings.bsd_api_key.get_secret_value() if settings.bsd_api_key else ""
    outcome, failed = "", False
    with SessionLocal() as db:
        if not only_report:
            try:
                Download(db, BsdClient(key), datetime.now(UTC)).run()
                outcome = "Tutto scaricato."
            except DailyLimit:
                outcome = "Richieste gratuite di oggi finite: riavvia domani, riparte da qui."
            except BsdStop as stop:
                outcome, failed = f"FERMO: {stop}", True
            except KeyboardInterrupt:
                outcome = "Interrotto: la prossima volta riparte da qui."
            db.rollback()
        report = build_report(db, datetime.now(UTC))
    REPORT.write_text(report, encoding="utf-8")
    print(f"\n{report}\n{outcome}")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
