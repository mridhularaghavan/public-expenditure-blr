#!/usr/bin/env python3
"""Other Mac: read the papers in targets.json (new works paid in November 2026).

    python3 pipeline/pay_nov26_new/run_new.py run      download, read, delete; resumable
    python3 pipeline/pay_nov26_new/run_new.py report   counts and cost
    python3 pipeline/pay_nov26_new/run_new.py export   state.json -> extracted_new.csv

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
bg.RAW, bg.PNG = HERE.parent / "pay_nov26_new_raw", HERE.parent / "pay_nov26_new_png"   # git-ignored
bg.STATE = HERE / "state.json"
bg.TARGETS = HERE / "targets.json"
ra.OUT = HERE / "extracted_new.csv"
ra.SECTOR.clear()
ra.SECTOR.update({t["job"]: t.get("sector") for t in json.loads(bg.TARGETS.read_text())})

# Road papers other than WO-9 and Road History had no RECITATION fallback: 4 road
# agreements (WO-6) came back blank 3 times (finish reason RECITATION, 17 Dec 2026).
# Same fallback as the park/lake and WO-9 readers: retry asking for summaries.
_road_ask = ra._ask


def _ask_with_fallback(pages, slot):
    if slot == "WB-RH":
        return _road_ask(pages, slot)
    summary = (lambda p: p.replace('"work_name": "string or null"', ra.pl.SUMMARY_WORK_NAME)
               + ra.pl.SUMMARY_NOTE, "text_is_summary")
    return ra.pl.gemini.ask_json(pages, bg.PROMPTS[slot], client=bg.ec.client, max_tokens=4000,
                                 timeout_ms=180_000, on_recitation=summary)


ra._ask = _ask_with_fallback

if __name__ == "__main__":
    {"run": bg.cmd_run, "report": bg.cmd_report, "export": ra.cmd_export}[sys.argv[1]]()
