#!/usr/bin/env python3
"""Awarded tenders in one Tendersir copy: time allowed and repair period, from their papers.

    python3 pipeline/awarded_tenders/run.py 2027-01-02 targets   main Mac only
    python3 pipeline/awarded_tenders/run.py 2027-01-02 run       download, read, delete; resumable
    python3 pipeline/awarded_tenders/run.py 2027-01-02 again     only the ones with no time found
    python3 pipeline/awarded_tenders/run.py 2027-01-02 report    counts

Takes the date of the copy, so no dates are typed in. Same tenders as
pipeline/nit_period_awarded_dec26/ (select() is imported): works awarded since
1 Apr 2026 by BBMP, the corporations or GBA, on roads, parks or lakes.

Kept from the December run: only readings from a tender's own contract data.
Every other one is read again, because the old search often took another
work's row (found 2 Jan 2027; ped/tender_period.py).
"""
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "nit_period_awarded_dec26"))
import run_awarded_dec26 as dec  # noqa: E402

DATE, CMD = sys.argv[1], sys.argv[2]
OLD_FILE, OLD_STATE = "2026-12-16", HERE.parent / "nit_period_awarded_dec26/state.json"
nit, DIR = dec.nit, HERE / DATE
nit.HERE, nit.STATE, nit.TARGETS = DIR, DIR / "state.json", DIR / "targets.json"
nit.RAW = HERE.parent / "awarded_tenders_raw"        # ignored by git


_one = nit.one


def one(t):
    """A failed download is not "no period found": leave it to be tried again."""
    r = _one(t)
    if r["read"] == "no_period_found" and any(f["http"] not in (200, 404) for f in r["files_tried"]):
        r["read"] = "retry"
    return r


nit.one = one


def cmd_targets():
    import pandas as pd
    from ped.schemas import require, tenders
    new, old = (pd.read_parquet(nit.ROOT / f"data/tenders_{d}.parquet") for d in (DATE, OLD_FILE))
    print("tenders schema:", require(tenders.check(new, DATE, old)).summary())
    t = dec.select(new, old)
    rows = []
    for x in t[t.sectors.map(bool)].drop_duplicates("tenderNumber").itertuples():
        files = [f for f in json.loads(x.documentsJson or "[]") if f.get("uuid")]
        files = [f for f in files if "corrigendum" not in f"{f.get('documentType')} {f.get('fileName')}".lower()]
        files.sort(key=nit.rank)
        rows.append(dict(tender_number=x.tenderNumber, nit_id=int(x.nitId), title=x.title,
                         department=x.department, sectors=x.sectors,
                         group="carried" if x.group == "carried" else "new",
                         published=str(x.publishedDate)[:10], awarded=str(x.awarded)[:10],
                         files=[dict(uuid=f["uuid"], name=f.get("fileName"), type=f.get("documentType"))
                                for f in files]))
    rows.sort(key=lambda r: r["tender_number"])
    nit.TARGETS.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    state, before = nit.load(nit.STATE, {}), json.loads(OLD_STATE.read_text())
    for r in rows:
        k, was = r["tender_number"], before.get(r["tender_number"]) or {}
        if k not in state and ((was.get("period") or {}).get("snippet") or "").startswith("[contract data]"):
            state[k] = dict(was, period=dict(was["period"], how="contract data"))
    nit.save(state)
    print(f"{len(rows)} tenders {dict(Counter(r['group'] for r in rows))}; kept from December {len(state)}; "
          f"to read {len(rows) - len(state)}, {sum(len(r['files']) for r in rows if r['tender_number'] not in state)} files")


def cmd_again():
    """Read the blanks again, after the search in ped/tender_period.py has learnt new wording."""
    state = nit.load(nit.STATE, {})
    nit.save({k: v for k, v in state.items() if v["read"] == "ok"})
    nit.cmd_run()


if __name__ == "__main__":
    {"targets": cmd_targets, "run": nit.cmd_run, "again": cmd_again, "report": nit.cmd_report}[CMD]()
