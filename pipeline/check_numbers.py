#!/usr/bin/env python3
"""Recount every number in NUMBERS.md and stop if one has moved.

    python3 pipeline/check_numbers.py

Run from ped-map. Each number is counted one way only, from one file.
EXPECTED holds the published figures. If a count differs, the script lists
it and exits with an error. Do not edit EXPECTED to make the check pass:
a changed number needs a dated entry in the NUMBERS.md change log first.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

MAP = Path(__file__).resolve().parent.parent
TOP = MAP.parent
EXT = MAP / "data" / "lists" / "extracted"

EXPECTED = {
    "N1 job numbers in payments, FY 2023-26": 4581,
    "N2 road jobs": 2133,
    "N2a road only": 654,
    "N2b mixed road package": 1479,
    "N3 road jobs with a document list": 1001,
    "N3x road jobs with no document list": 1132,
    "N4 road jobs with a document found, any source": 1171,
    "N4x road jobs with no document found": 962,
    "N5 road jobs with an official work order": 989,
    "N5a distinct official work orders on road jobs": 1591,
    "N6 road jobs linked to a KPPP tender": 468,
    "N7 road tenders awarded 1 Apr - 29 Oct 2026": 214,
    "N7a of which time allowed read": 175,
    "N8a road jobs with a Work Order letter read (WO-7)": 1005,
    "N8b road jobs with an Agreement read (WO-6)": 984,
    "N8c road jobs with a Completion Certificate read": 848,
    "N8d road jobs with a Road History sheet read": 791,
    "N8e road jobs with an estimate or sanction read (WO-1, WO-2)": 569,
}
READ = {"N8a road jobs with a Work Order letter read (WO-7)": "04_work_order_wo7.csv",
        "N8b road jobs with an Agreement read (WO-6)": "05_agreement_wo6.csv",
        "N8c road jobs with a Completion Certificate read": "02_completion_certificate.csv",
        "N8d road jobs with a Road History sheet read": "01_road_history.csv",
        "N8e road jobs with an estimate or sanction read (WO-1, WO-2)": "03_sanction.csv"}


def count() -> dict[str, int]:
    c = {}
    cat = pd.read_csv(TOP / "out" / "road_job_list" / "job_categories_v1.csv", dtype=str)
    c["N1 job numbers in payments, FY 2023-26"] = cat.job_number.nunique()

    r = pd.read_csv(MAP / "data" / "lists" / "road_job_list_v1.csv", dtype=str)
    road = r[r.status.isin(["Road", "Mixed road package"])]
    jobs = set(road.job_number)
    c["N2 road jobs"] = len(jobs)
    c["N2a road only"] = int((road.status == "Road").sum())
    c["N2b mixed road package"] = int((road.status == "Mixed road package").sum())

    jc = set(pd.read_parquet(TOP / "data" / "job_codes.parquet", columns=["WO"]).WO.astype(str).str.strip())
    c["N3 road jobs with a document list"] = len(jobs & jc)
    c["N3x road jobs with no document list"] = len(jobs - jc)

    read = set()
    for f in sorted(EXT.glob("0*.csv")):
        d = pd.read_csv(f, dtype=str, usecols=["job_number", "read_status"])
        read |= set(d[d.read_status == "read"].job_number)
    found = (jobs & jc) | (jobs & read)
    c["N4 road jobs with a document found, any source"] = len(found)
    c["N4x road jobs with no document found"] = len(jobs - found)

    w = pd.read_csv(TOP / "out" / "wo_register" / "work_order_register.csv", dtype=str)
    w = w[w.job.isin(jobs) & (w.work_order_number.fillna("").str.strip() != "")]
    c["N5 road jobs with an official work order"] = w.job.nunique()
    c["N5a distinct official work orders on road jobs"] = w.work_order_number.nunique()

    k = pd.read_csv(EXT / "04_work_order_wo7.csv", dtype=str, usecols=["job_number", "tender_number"])
    c["N6 road jobs linked to a KPPP tender"] = k.dropna().job_number.nunique()

    sys.path.insert(0, str(MAP / "pipeline" / "nit_period_awarded"))
    from run_awarded import ISSUER, sectors, topics
    t = pd.read_parquet(TOP / "data" / "tenders_2026-10-29.parquet")
    aw = pd.to_datetime(t.awardedDate, utc=True, errors="coerce")
    t = t[(aw >= pd.Timestamp("2026-04-01", tz="UTC")) & t.department.str.contains(ISSUER, case=False, na=False)
          & t.category.eq("WORKS")].drop_duplicates("tenderNumber")
    t = t[[("road" in sectors(topics(x.topicsJson), f"{x.title or ''} {x.description or ''}")) for x in t.itertuples()]]
    per = {p["tender_number"] for p in json.loads((MAP / "pipeline" / "nit_period_awarded" / "tender_periods.json").read_text())}
    c["N7 road tenders awarded 1 Apr - 29 Oct 2026"] = len(t)
    c["N7a of which time allowed read"] = int(t.tenderNumber.isin(per).sum())

    for k, f in READ.items():
        d = pd.read_csv(EXT / f, dtype=str, usecols=["job_number", "read_status"])
        c[k] = d[(d.read_status == "read") & d.job_number.isin(jobs)].job_number.nunique()
    return c


def main():
    got = count()
    bad = [(k, v, got[k]) for k, v in EXPECTED.items() if got[k] != v]
    for k in EXPECTED:
        print(f"{'OK  ' if got[k] == EXPECTED[k] else 'MOVED'} {k}: {got[k]:,}" + ("" if got[k] == EXPECTED[k] else f" (published {EXPECTED[k]:,})"))
    # Parts must add up to their whole.
    assert got["N2a road only"] + got["N2b mixed road package"] == got["N2 road jobs"]
    assert got["N3 road jobs with a document list"] + got["N3x road jobs with no document list"] == got["N2 road jobs"]
    assert got["N4 road jobs with a document found, any source"] + got["N4x road jobs with no document found"] == got["N2 road jobs"]
    if bad:
        sys.exit(f"{len(bad)} number(s) moved. Do not quote them until NUMBERS.md is updated with a dated reason.")


if __name__ == "__main__":
    main()
