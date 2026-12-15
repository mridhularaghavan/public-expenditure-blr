#!/usr/bin/env python3
"""Five core documents for the parks and lakes works whose papers were never read.

    python3 pipeline/parks_lakes_bills/run_parks_lakes_bills.py targets   main Mac only; rebuilds targets.json
    python3 pipeline/parks_lakes_bills/run_parks_lakes_bills.py run       download, read, delete; resumable
    python3 pipeline/parks_lakes_bills/run_parks_lakes_bills.py report    counts and cost

Why: pipeline/parks_lakes/ took its file lists from job_codes only. 210 of the
536 parks and lakes works on the live site (16 Dec 2026) are not in that run;
most are not in job_codes at all. Their papers are listed in the bills file
(payments_live, column `files`), the same gap found for road jobs on 17 Nov
(pipeline/bills_gap/).

Reuse, not a copy: reading, prompts, download, resume and report all come from
pipeline/parks_lakes/run_parks_lakes.py. Only the file list and where results
are written differ (state.json and targets.json in this folder).

Works = jobs on the live site (web/work/*.json) with sector parks or lakes,
not already in pipeline/parks_lakes/targets.json. A job number can be two
works, so bill rows are kept only when their ward scheme matches the site
work's old ward scheme.
"""
import glob
import json
import sys
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "parks_lakes"))
import run_parks_lakes as rp  # noqa: E402

rp.STATE = HERE / "state.json"
rp.TARGETS = HERE / "targets.json"
rp.RAW, rp.PNG = HERE.parent / "parks_lakes_bills_raw", HERE.parent / "parks_lakes_bills_png"
CATEGORY = {"parks": "Parks, trees and landscaping", "lakes": "Lakes and water bodies"}


def gap_works():
    """{job: (category, ward_scheme)} for site parks/lakes works the first run did not cover."""
    done = {t["job"] for t in json.loads((HERE.parent / "parks_lakes/targets.json").read_text())}
    out = {}
    for f in glob.glob(str(REPO / "web/work/*.json")):
        d = json.loads(Path(f).read_text())
        if d.get("sector") in CATEGORY and d["job"] not in done:
            scheme = str((d.get("ow") or [None, None, ""])[2] or "")
            out[d["job"]] = (CATEGORY[d["sector"]], scheme)
    return out


def cmd_targets():
    import pandas as pd
    gap = gap_works()
    p = pd.read_parquet(rp.ROOT / "data/payments_live.parquet", columns=["job_number", "ward_scheme", "files"])
    p = p[p.job_number.isin(gap)]
    rows, seen, skipped = [], set(), 0
    for job, scheme, files in zip(p.job_number, p.ward_scheme, p.files):
        want = gap[job][1]
        if want and str(scheme or "").split(".")[0] != want.split(".")[0]:
            skipped += 1                       # same job number, another work
            continue
        try:
            lst = json.loads(files) if files else []
        except json.JSONDecodeError:
            continue
        for d in lst:
            fn = (d.get("name") or "").strip()
            slot = rp.slot_of(fn)
            if not slot or rp.EMPTY.search(fn) or (job, fn) in seen:
                continue
            seen.add((job, fn))
            rows.append(dict(job=job, category=gap[job][0], slot=slot, filename=fn,
                             url="https://accounts.bbmp.gov.in/vssIFMS/Files1/" + quote(fn)))
    rows.sort(key=lambda t: (rp.SLOTS.index(t["slot"]), t["job"], t["filename"]))
    rp.TARGETS.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    print(f"works not read: {len(gap)}  (bill rows of another work skipped: {skipped})")
    print(f"works with at least one file: {len({t['job'] for t in rows})}")
    for k in CATEGORY.values():
        for s in rp.SLOTS:
            ts = [t for t in rows if t["slot"] == s and t["category"] == k]
            print(f"{k[:5]}  {s:6} {len({t['job'] for t in ts}):4} works {len(ts):5} files")
    print(len(rows), "files ->", rp.TARGETS)


if __name__ == "__main__":
    {"targets": cmd_targets, "run": rp.cmd_run, "report": rp.cmd_report}[sys.argv[1]]()
