#!/usr/bin/env python3
"""Other Mac: read the papers in targets.json (November bills, site works only).

    python3 pipeline/pay_oct_nov26/run_nov26.py run      download, read, delete; resumable
    python3 pipeline/pay_oct_nov26/run_nov26.py report   counts and cost
    python3 pipeline/pay_oct_nov26/run_nov26.py export   state.json -> extracted_nov26.csv

LIMIT=40 does a short test. ONLY=WO-9 runs one slot.
Reuse, not a copy: everything (download, 404 check, SHA-256 de-dup, delete
after read, the road and park/lake prompts) comes from
pipeline/pay_aug_oct26/run_aug_oct26.py. Only the paths differ.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pay_aug_oct26"))
import run_aug_oct26 as ra  # noqa: E402

bg = ra.bg
bg.RAW, bg.PNG = HERE.parent / "pay_oct_nov26_raw", HERE.parent / "pay_oct_nov26_png"   # git-ignored
bg.STATE = HERE / "state.json"
bg.TARGETS = HERE / "targets.json"
ra.OUT = HERE / "extracted_nov26.csv"
ra.SECTOR.clear()
ra.SECTOR.update({t["job"]: t.get("sector") for t in json.loads(bg.TARGETS.read_text())})

if __name__ == "__main__":
    {"run": bg.cmd_run, "report": bg.cmd_report, "export": ra.cmd_export}[sys.argv[1]]()
