#!/usr/bin/env python3
"""Awarded tenders from the 16 Dec 2026 Tendersir copy: how long the contractor gets.

    python3 pipeline/nit_period_awarded_dec26/run_awarded_dec26.py targets
    LIMIT=10 python3 pipeline/nit_period_awarded_dec26/run_awarded_dec26.py run   small test
    python3 pipeline/nit_period_awarded_dec26/run_awarded_dec26.py run       full; resumable
    python3 pipeline/nit_period_awarded_dec26/run_awarded_dec26.py report

Same filters and same reader as pipeline/nit_period_awarded/run_awarded.py
(issuer, category WORKS, road / park / lake sectors; text search of KPPP tender
files, no model). Only the tender list differs:

  Source : data/tenders_2026-12-16.parquet (Tendersir copy as of 15 Dec 2026)
  Which  : awarded since the financial year began, 1 Apr 2026 (IST), to the
           file date. Was "the 6 months to the file date" (run_awarded.py) until
           16 Dec 2026, when Mridhula chose the financial year.
           group "carried"     - already awarded in the 1 Nov copy; its reading is
                                 copied from pipeline/nit_period_awarded/state.json
           group "new"         - awarded on or after 1 Nov 2026 (IST)
           group "late_posted" - award dated before 1 Nov, but posted after the
                                 1 Nov copy was taken

The site's Upcoming list reads this folder since 16 Dec 2026 (Mridhula's yes).
pipeline/nit_period_awarded/ is left as it was: NUMBERS.md N7a counts from it.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "nit_period_awarded"))
import run_awarded as ra  # noqa: E402  (also applies its reader fixes to nit)

nit = ra.nit
nit.HERE = HERE
nit.STATE = HERE / "state.json"
nit.TARGETS = HERE / "targets.json"
nit.RAW = HERE.parent / "nit_period_awarded_dec26_raw"   # ignored by git

NEW_FILE = "2026-12-16"
OLD_FILE = "2026-11-01"
CUTOFF = "2026-11-01"
FY_START = "2026-04-01"   # Upcoming = awarded since the financial year began (Mridhula, 16 Dec 2026)


def select(new, old):
    """Rows of `new` awarded since FY_START, with group and sectors."""
    import pandas as pd
    aw = pd.to_datetime(new.awardedDate, utc=True, errors="coerce")
    had = set(old.tenderNumber[old.awardedDate.notna()])
    t = new[(aw >= pd.Timestamp(FY_START, tz="Asia/Kolkata"))
            & new.department.str.contains(ra.ISSUER, case=False, na=False)
            & new.category.eq("WORKS")].copy()
    t["awarded"] = aw[t.index]
    t["group"] = "late_posted"
    t.loc[t.awarded >= pd.Timestamp(CUTOFF, tz="Asia/Kolkata"), "group"] = "new"
    t.loc[t.tenderNumber.isin(had), "group"] = "carried"
    t["sectors"] = [ra.sectors(ra.topics(x.topicsJson), f"{x.title or ''} {x.description or ''}")
                    for x in t.itertuples()]
    return t


def cmd_targets():
    import pandas as pd
    from collections import Counter
    from ped.schemas import require, tenders
    new = pd.read_parquet(nit.ROOT / f"data/tenders_{NEW_FILE}.parquet")
    old = pd.read_parquet(nit.ROOT / f"data/tenders_{OLD_FILE}.parquet")
    print("tenders schema:", require(tenders.check(new, NEW_FILE, old)).summary())
    t = select(new, old)
    print(f"WORKS by BBMP / corporations / GBA, awarded {FY_START} to {NEW_FILE}: "
          f"{len(t)} {dict(Counter(t.group))}")
    rows = []
    for x in t[t.sectors.map(bool)].drop_duplicates("tenderNumber").itertuples():
        files = [f for f in json.loads(x.documentsJson or "[]") if f.get("uuid")]
        files = [f for f in files if "corrigendum" not in f"{f.get('documentType')} {f.get('fileName')}".lower()]
        files.sort(key=nit.rank)
        rows.append(dict(tender_number=x.tenderNumber, nit_id=int(x.nitId), title=x.title,
                         department=x.department, sectors=x.sectors, group=x.group,
                         published=str(x.publishedDate)[:10], awarded=str(x.awarded)[:10],
                         files=[dict(uuid=f["uuid"], name=f.get("fileName"),
                                     type=f.get("documentType")) for f in files]))
    rows.sort(key=lambda r: r["tender_number"])
    nit.TARGETS.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    # carried tenders keep the reading made from the 1 Nov list
    state = nit.load(nit.STATE, {})
    prev = json.loads((HERE.parent / "nit_period_awarded/state.json").read_text())
    copied = 0
    for r in rows:
        if r["group"] == "carried" and r["tender_number"] not in state and r["tender_number"] in prev:
            state[r["tender_number"]] = prev[r["tender_number"]]
            copied += 1
    nit.save(state)
    print(f"readings copied from pipeline/nit_period_awarded: {copied}")
    print(f"road / park / lake: {len(rows)} tenders {dict(Counter(r['group'] for r in rows))}, "
          f"{sum(len(r['files']) for r in rows)} files -> {nit.TARGETS}")


if __name__ == "__main__":
    {"targets": cmd_targets, "run": nit.cmd_run, "report": nit.cmd_report}[sys.argv[1]]()
