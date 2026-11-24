#!/usr/bin/env python3
"""Phase B (other Mac): read the 1,935 files in targets.json. Phase C: export CSV.

    python3 pipeline/pay_aug_oct26/run_aug_oct26.py run      download, read, delete; resumable
    python3 pipeline/pay_aug_oct26/run_aug_oct26.py report   counts and cost
    python3 pipeline/pay_aug_oct26/run_aug_oct26.py export   state.json -> extracted_aug_oct26.csv

Run from the ped-map folder. Needs GEMINI_API_KEY (or pipeline/.env.docs).
LIMIT=40 does a short test. ONLY=WO-9 runs one slot.

Reuses, unmodified: pipeline/bills_gap/run_bills_gap.py (download, 404 check,
SHA-256 de-dup, delete after read; WO-7, WO-6, WB-CC, WB-RH prompts) and
pipeline/wo9_scan/run_wo9.py (WO-9 prompt and its retry) for road files;
pipeline/parks_lakes/run_parks_lakes.py (same prompts plus asset_name, and
WO-2) for park and lake files. Only the paths, the slot list and the prompt
dispatch are set here. Sectors: Roads, Parks, Lakes only (demo, 24 Nov 2026).
"""
import csv
import json
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent                # ped-map/pipeline/pay_aug_oct26
PIPE = HERE.parent
sys.path.insert(0, str(PIPE / "bills_gap"))
sys.path.insert(0, str(PIPE / "wo9_scan"))
sys.path.insert(0, str(PIPE / "parks_lakes"))
import run_bills_gap as bg     # noqa: E402
import run_wo9 as w9           # noqa: E402
import run_parks_lakes as pl   # noqa: E402

bg.RAW, bg.PNG = PIPE / "pay_aug_oct26_raw", PIPE / "pay_aug_oct26_png"   # git-ignored
bg.STATE = HERE / "state.json"
bg.TARGETS = HERE / "targets.json"
bg.SLOTS = ("WO-7", "WO-6", "WO-9", "WB-CC", "WB-RH", "WO-2")
bg.STATE.parent.mkdir(exist_ok=True)

# Sector is per job. Files are keyed "<job>__<hash>", so the job finds the sector.
SECTOR = {t["job"]: t.get("sector") for t in json.loads(bg.TARGETS.read_text())}
PARK_LAKE = {"Parks, trees and landscaping", "Lakes and water bodies"}
_ask, _render, _here = bg.ask, bg.render, threading.local()


def render(src, key, slot):
    _here.job = key.split("__")[0]
    return _render(src, key, slot)


def ask(pages, slot):
    if SECTOR.get(getattr(_here, "job", None)) in PARK_LAKE:
        return pl.ask(pages, slot)
    return w9.ask(pages, slot) if slot == "WO-9" else _ask(pages, slot)


bg.render, bg.ask = render, ask

OUT = HERE / "extracted_aug_oct26.csv"


def cmd_export():
    """One row per target file. Target columns first, then every field the
    model returned. Road History sheets stay as JSON in `sheets`."""
    state = bg.load(bg.STATE, {})
    targets = json.loads(bg.TARGETS.read_text())
    rows, fields = [], []
    base = ["job", "bill_id", "sector", "slot", "file_type", "filename", "url", "job_status",
            "job_source", "job_confidence", "key_warning", "name_of_work",
            "download", "read", "duplicate_of", "pages_total", "pages_read"]
    for t in targets:
        s = state.get(bg.ec.key_of(t), {})
        r = {k: t.get(k, s.get(k)) for k in base}
        for k in ("download", "read", "duplicate_of", "pages_total", "pages_read"):
            r[k] = s.get(k)
        r["read"] = r["read"] or "not_run"
        for k, v in (s.get("doc") or {}).items():
            col = "doc_" + k
            if col not in fields:
                fields.append(col)
            r[col] = json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v
        rows.append(r)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=base + fields)
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} rows -> {OUT}")


if __name__ == "__main__":
    {"run": bg.cmd_run, "report": bg.cmd_report, "export": cmd_export}[sys.argv[1]]()
