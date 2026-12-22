#!/usr/bin/env python3
"""Priority 1 bodies: read the tender papers of every works tender since 1 Nov 2025.

    python3 pipeline/tender_papers_p1/run_p1.py targets   main Mac only (needs the parquet)
    python3 pipeline/tender_papers_p1/run_p1.py pilot     3 tenders per body
    python3 pipeline/tender_papers_p1/run_p1.py run       full; resumable
    python3 pipeline/tender_papers_p1/run_p1.py report    counts, by body

Same reader as pipeline/nit_period_awarded/run_awarded.py (time allowed to
finish, defect liability period; text search, no model). What differs is the
tender list: 8 bodies, all statuses, all sectors, published since START.
Tenders already read by the two awarded runs are copied, not read again.
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "nit_period_awarded"))
import run_awarded as ra  # noqa: E402  (also applies its reader fixes to nit)

nit = ra.nit
nit.HERE = HERE
nit.STATE = HERE / "state.json"
nit.TARGETS = HERE / "targets.json"
nit.RAW = HERE.parent / "tender_papers_p1_raw"   # ignored by git

FILE_DATE = "2026-12-16"
START = "2025-11-01"   # the corporations' first tenders are in Nov 2025
BODIES = {   # name in the tender list -> short name
    "Bengaluru Central City Corporation": "Central",
    "Bengaluru East City Corporation": "East",
    "Bengaluru North City Corporation": "North",
    "Bengaluru South City Corporation": "South",
    "Bengaluru West City Corporation": "West",
    "Greater Bengaluru Authority": "GBA",
    "Bengaluru Solid Waste Management Limited": "BSWML",
    "Bengaluru Smart Infrastructure Limited": "B-SMILE",
}
DONE = ("ok", "no_period_found")

_one = nit.one


def one(t: dict) -> dict:
    """A failed download is not "no period found": leave it to be tried again."""
    r = _one(t)
    if r["read"] == "no_period_found" and any(
            f["http"] not in (200, 404) for f in r["files_tried"]):
        r["read"] = "retry"
    return r


nit.one = one


def cmd_targets():
    import pandas as pd
    from ped.schemas import require, tenders
    d = pd.read_parquet(nit.ROOT / f"data/tenders_{FILE_DATE}.parquet")
    print("tenders schema:", require(tenders.check(d, FILE_DATE)).summary())
    missing = set(BODIES) - set(d.department)
    if missing:
        sys.exit(f"not in the tender list: {missing}")
    pub = pd.to_datetime(d.publishedDate, utc=True)
    t = d[d.department.isin(BODIES) & d.category.eq("WORKS")
          & (pub >= pd.Timestamp(START, tz="Asia/Kolkata"))]
    rows = []
    for x in t.drop_duplicates("tenderNumber").itertuples():
        files = [f for f in json.loads(x.documentsJson or "[]") if f.get("uuid")]
        files = [f for f in files
                 if "corrigendum" not in f"{f.get('documentType')} {f.get('fileName')}".lower()]
        files.sort(key=nit.rank)
        rows.append(dict(tender_number=x.tenderNumber, nit_id=int(x.nitId), title=x.title,
                         department=x.department, body=BODIES[x.department], status=x.status,
                         published=str(x.publishedDate)[:10],
                         awarded=str(x.awardedDate)[:10] if pd.notna(x.awardedDate) else None,
                         files=[dict(uuid=f["uuid"], name=f.get("fileName"),
                                     type=f.get("documentType")) for f in files]))
    rows.sort(key=lambda r: (r["published"], r["tender_number"]))   # oldest first
    nit.TARGETS.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    state = nit.load(nit.STATE, {})
    want = {r["tender_number"] for r in rows}
    for folder in ("nit_period_awarded_dec26", "nit_period_awarded"):
        for k, v in json.loads((HERE.parent / folder / "state.json").read_text()).items():
            if k in want and k not in state and v.get("read") in DONE:
                state[k] = v
    nit.save(state)
    summary()


def cmd_pilot():
    """The first 3 unread tenders of each body."""
    rows, state = nit.load(nit.TARGETS, []), nit.load(nit.STATE, {})
    pick = defaultdict(list)
    for r in rows:
        if state.get(r["tender_number"], {}).get("read") not in DONE and len(pick[r["body"]]) < 3:
            pick[r["body"]].append(r)
    chosen = [r for v in pick.values() for r in v]
    load = nit.load
    nit.load = lambda p, default: chosen if p == nit.TARGETS else load(p, default)
    try:
        nit.cmd_run()
    finally:
        nit.load = load
    summary()


def summary():
    rows, state = nit.load(nit.TARGETS, []), nit.load(nit.STATE, {})
    print(f"\n{'body':9}{'tenders':>9}{'files':>8}{'read':>7}{'to do':>7}  results")
    for b in list(BODIES.values()) + ["All"]:
        rs = [r for r in rows if b in ("All", r["body"])]
        c = Counter(state[r["tender_number"]]["read"] for r in rs if r["tender_number"] in state)
        done = sum(c[k] for k in DONE)
        print(f"{b:9}{len(rs):9}{sum(len(r['files']) for r in rs):8}{done:7}{len(rs) - done:7}  {dict(c)}")


def cmd_run():
    nit.cmd_run()
    summary()


def cmd_report():
    nit.cmd_report()
    summary()


if __name__ == "__main__":
    {"targets": cmd_targets, "pilot": cmd_pilot, "run": cmd_run,
     "report": cmd_report}[sys.argv[1]]()
