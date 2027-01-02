#!/usr/bin/env python3
"""Other Mac: read one month's papers, all six sectors.

    python3 pipeline/bills_month/run_papers.py 2026-12 run      download, read, delete; resumable
    python3 pipeline/bills_month/run_papers.py 2026-12 report   counts and cost
    python3 pipeline/bills_month/run_papers.py 2026-12 export   state.json -> extracted.csv

LIMIT=40 does a short test. ONLY=WO-9 runs one slot.
Reuse, not a copy: roads, parks and lakes read as in pipeline/pay_nov26_new/run_new.py;
drains, streetlights and water with the prompts of pipeline/sectors_next/.
"""
import json
import sys
from pathlib import Path

MONTH, CMD = sys.argv[1], sys.argv[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pay_nov26_new"))
sys.path.insert(0, str(HERE.parent / "sectors_next"))
import run_new as rn  # noqa: E402
import run_sectors_next as sn  # noqa: E402

ra, bg, DIR = rn.ra, rn.bg, HERE / MONTH
bg.RAW, bg.PNG = HERE.parent / "bills_month_raw", HERE.parent / "bills_month_png"   # git-ignored
bg.STATE, bg.TARGETS, ra.OUT = DIR / "state.json", DIR / "targets.json", DIR / "extracted.csv"
ra.SECTOR.clear()
ra.SECTOR.update({t["job"]: t["sector"] for t in json.loads(bg.TARGETS.read_text())})
_ask = bg.ask


def ask(pages, slot):
    if ra.SECTOR.get(getattr(ra._here, "job", None)) in sn.CATEGORIES:
        return sn.ask(pages, slot)
    return _ask(pages, slot)


bg.ask = ask

if __name__ == "__main__":
    {"run": bg.cmd_run, "report": bg.cmd_report, "export": ra.cmd_export}[CMD]()
