#!/usr/bin/env python3
"""Trace a ward's figures back to the source bills, end to end.

    python3 pipeline/crosswalk/demo_trace.py central-4 east-35      (from ped-map, main Mac)

For every work a ward lists, and every paid bill of that work:
  source bill (payments_live.parquet + Aug-Oct 2026 bills, deduplicated by
  ped/rules.py) -> old ward printed on the bill -> crosswalk weight
  (ped/crosswalk.py) -> rupees placed in this ward (ped/allocation.py).
Checks that the source bills add to the work's paid amount on the site, and
that the placed rupees add to the ward total.

Writes out/allocation_v1/trace_<ward>.csv (one row per bill) and prints the checks.
Reads source files outside the repo (PED_DATA_DIR); changes nothing.
"""
from __future__ import annotations

import csv
import glob
import json
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ped import allocation as al, config, crosswalk as xw  # noqa: E402
from ped.rules import dedupe_bills, iso_text, rupee_col  # noqa: E402

REPO = config.REPO
PAYMENTS = config.DATA_DIR / "data/payments_live.parquet"
AUG_OCT = REPO / "pipeline/pay_aug_oct26/site_bills_aug_oct26.json"
OUT = REPO / "out" / "allocation_v1"


def source_bills(jobs):
    cols = ["job_number", "gross_amount", "rtgs_date", "rtgs_number", "bill_type",
            "ward_scheme", "ward_number", "ward_name"]
    pay = pd.read_parquet(PAYMENTS, columns=cols)
    pay["from_file"] = PAYMENTS.name
    if AUG_OCT.exists():
        extra = pd.DataFrame(json.loads(AUG_OCT.read_text()))
        extra = extra[[c for c in cols if c in extra.columns]]
        extra["from_file"] = AUG_OCT.name
        pay = pd.concat([pay, extra], ignore_index=True)
    pay = pay[pay.job_number.isin(jobs)].copy()
    pay["gross"] = rupee_col(pay.gross_amount)
    pay["paid_on"] = pay.rtgs_date.map(iso_text)
    return dedupe_bills(pay)


def main(wards):
    works = {w["key"]: w for w in (json.loads(Path(f).read_text())
                                   for f in sorted(glob.glob(str(REPO / "data/site/work/*.json"))))}
    cw = xw.load()
    rows = al.allocate(works.values(), cw)
    ww = al.work_ward(rows)
    lst = al.listed(rows, {k: w["paid_rs"] for k, w in works.items()})
    summ = al.summarise(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    for ward in wards:
        keys = lst[ward]
        bills = source_bills({works[k]["job"] for k in keys})
        by_alloc = defaultdict(int)
        for r in rows:
            if r["bucket"] == al.WARD and r["ward_key"] == ward:
                by_alloc[(r["work_key"], r["fy"])] += r["allocated_rs"]
        out, bad = [], []
        for k in keys:
            w = works[k]
            ow = w["old_ward"]
            b = bills[bills.job_number == w["job"]]
            if "~" in k:   # twin work: only the bills printed with its own ward map
                b = b[b.ward_scheme.astype(str) == k.split("~")[1]]
            b = b[b.paid_on.notna()]
            src = int(b.gross.sum())
            if src != w["paid_rs"]:
                bad.append((k, src, w["paid_rs"]))
            d = ww[(k, ward)]
            fy_total = defaultdict(int)
            for x in b.itertuples():
                fy_total[al.fy(x.paid_on)] += int(x.gross)
            for x in b.sort_values("paid_on").itertuples():
                fy = al.fy(x.paid_on)
                out.append(dict(
                    ward_key=ward, work_key=k, job=w["job"], sector=w["sector"], title=w["title"][:120],
                    bill_rtgs_number=x.rtgs_number, bill_paid_on=x.paid_on, bill_type=x.bill_type,
                    bill_gross_rs=int(x.gross), source_file=x.from_file,
                    ward_map_on_bill=x.ward_scheme, old_ward_no_on_bill=x.ward_number, old_ward_name_on_bill=x.ward_name,
                    hist_ward_id=d["hist_ward_id"], allocation_weight=round(d["allocation_weight"], 9),
                    overlap_band=d["overlap_band"], fy=fy, work_paid_rs_in_fy=fy_total[fy],
                    ward_share_rs_in_fy=by_alloc[(k, fy)], work_paid_rs_total=w["paid_rs"],
                    ward_share_rs_total=d["allocated_rs"]))
        with (OUT / f"trace_{ward}.csv").open("w", newline="") as fh:
            wr = csv.DictWriter(fh, fieldnames=list(out[0]), lineterminator="\n")
            wr.writeheader()
            wr.writerows(out)
        total = sum(summ["ward"][ward].values())
        listed_sum = sum(ww[(k, ward)]["allocated_rs"] for k in keys)
        maps = sorted({(r["ward_map_on_bill"], r["old_ward_no_on_bill"]) for r in out}, key=str)
        print(f"{ward}: {len(keys)} works, {len(out)} source bills, "
              f"source bills = site paid for {len(keys) - len(bad)} of {len(keys)} works; "
              f"ward total {total} = sum of listed shares {listed_sum}: {total == listed_sum}; "
              f"ward map/number on bills: {maps}")
        for k, s_, p in bad:
            print(f"   MISMATCH {k}: source {s_} vs site {p}")


if __name__ == "__main__":
    main(sys.argv[1:] or ["central-4", "east-35"])
