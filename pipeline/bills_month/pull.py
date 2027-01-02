#!/usr/bin/env python3
"""One month of bills from the IFMS citizen page, with the month before again.

    python3 pipeline/bills_month/pull.py 2026-12 [last-day]      -> 2026-12/payments.json

The pull itself (one day per request, resumable, schema check before saving) is
pipeline/pay_oct_nov26/pull.py, imported, not copied. Only dates and paths differ.
The month before is pulled again to catch bills posted late.
"""
import calendar
import sys
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pay_oct_nov26"))
import pull as p  # noqa: E402

month = sys.argv[1]
y, m = map(int, month.split("-"))
first = date(y, m, 1)
before = (first - timedelta(days=1)).replace(day=1)
last = sys.argv[2] if len(sys.argv) > 2 else date(y, m, calendar.monthrange(y, m)[1]).isoformat()
folder = HERE / month
folder.mkdir(exist_ok=True)
p.RANGE, p.DAYS, p.OUT = (before.isoformat(), last), folder / "days.json", folder / "payments.json"
p.cmd_pull()
