#!/usr/bin/env python3
"""November 2026 bills for the site, and every bill of the new works -> site_bills_nov26.json.

    python3 pipeline/pay_oct_nov26/site_bills_nov.py        (main Mac only)

Decided 17 Dec 2026 (Mridhula): bills to 30 Nov 2026 on the site, for works
already there AND the new works paid in November (pipeline/pay_nov26_new/,
job year 2022-23 onward, the site's six sectors; older job numbers stay out).

Source: Vonter's copy of the IFMS bills (blr-municipal-accounts, 5 Dec 2026),
one row per bill, dated by its FIRST payment. Checked against our own
day-by-day pull (pull.py): every bill in both agrees on amount and job; ours
missed 28 November bills, and lists a bill again on the date of each later
part-payment. Using one row per bill counts a part-paid bill once.

Rules
- Works already on the site: bills first paid 1-30 Nov 2026. Earlier bills are
  already counted (payments_live to 31 Jul, site_bills_aug_oct26.json Aug-Oct).
- New works: every bill first paid on or before 30 Nov 2026. None of these
  jobs is in payments_live.
- Each bill carries its own ward map (ward_scheme), so a job number used by
  two works is split by the build, not held out as on 25 Nov.
- Held out: a bill on a site work whose ward map differs from every site work
  with that job number. It is another work that shares the number.
- Unpaid bills (no payment date) are left out, as payments_live does.
- Only the columns the site reads are copied. Contractor phone and email are
  never read. PAN / GST / licence file names (WO-11/12/13) are dropped.
- The rows pass the bills schema (ped/schemas/bills.py) before they are saved.
"""
import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))
from ped import config  # noqa: E402
from ped.privacy import PRIVATE_SLOTS, private_doc  # noqa: E402
from ped.schemas import bills, require  # noqa: E402
from ped.sectors import SITE_SECTORS  # noqa: E402

VONTER = config.DATA_DIR / "data/vonter_payments_2026-12-05.parquet"
NEW_JOBS = REPO / "pipeline/pay_nov26_new/jobs.json"
OUT = HERE / "site_bills_nov26.json"
HELD = HERE / "site_bills_nov26_held.json"
NOV = ("2026-11-01", "2026-11-30")
COLS = ["work_bill_id", "job_number", "work_description", "contractor_name", "gross_amount",
        "net_amount", "deduction_amount", "rtgs_date", "rtgs_number", "bill_type", "budget_head",
        "category", "approver_name", "approval_date", "ward_scheme", "ward_number", "ward_name",
        "work_order_date", "files", "common_br_number", "common_br_date"]


def day(v):
    return None if v is None or pd.isna(v) or not str(v).strip() else str(v)[:10]


def files_of(raw):
    keep = []
    for f in json.loads(raw or "[]"):
        n = (f.get("name") or "").strip()
        slot = "-".join(n.split("-")[:2])
        if n and slot not in PRIVATE_SLOTS and not private_doc(n):
            keep.append({"name": n, "type": f.get("type")})
    return json.dumps(keep, ensure_ascii=False) if keep else None


def main():
    works = pd.read_csv(REPO / "data/processed/05_works.csv", dtype=str)
    site_maps = works.groupby("job_number").old_ward_scheme.agg(lambda x: set(x.dropna()))
    new = {j["job_number"] for j in json.loads(NEW_JOBS.read_text())["jobs"]
           if j["in_scope"] and j["sector"] in SITE_SECTORS}
    v = pd.read_parquet(VONTER, columns=COLS)
    v["rtgs_date"] = v.rtgs_date.map(day)
    v = v[v.rtgs_date.notna() & (v.rtgs_date <= NOV[1])]
    on_site = v.job_number.isin(site_maps.index) & (v.rtgs_date >= NOV[0])
    v = v[on_site | v.job_number.isin(new)]

    rows, held = [], []
    for r in v.itertuples(index=False):
        sch = str(r.ward_scheme)
        if r.job_number in site_maps.index and site_maps[r.job_number] and sch not in site_maps[r.job_number]:
            held.append({"bill_id": str(r.work_bill_id), "job_number": r.job_number, "ward_scheme": sch,
                         "gross_rs": int(r.gross_amount), "rtgs_date": r.rtgs_date,
                         "reason": f"another work shares the job number: bill prints ward map {sch}, "
                                   f"the site's work is on {', '.join(sorted(site_maps[r.job_number]))}"})
            continue
        rows.append({
            "job_number": r.job_number, "work_description": r.work_description,
            "contractor_name": r.contractor_name, "gross_amount": int(r.gross_amount),
            "net_amount": int(r.net_amount), "deduction_amount": int(r.deduction_amount),
            "rtgs_date": r.rtgs_date, "rtgs_number": r.rtgs_number, "bill_type": r.bill_type,
            "budget_head": r.budget_head, "category": r.category, "approver_name": r.approver_name,
            "approval_date": day(r.approval_date), "work_order_date": day(r.work_order_date),
            "ward_scheme": sch, "ward_number": str(r.ward_number), "ward_name": r.ward_name, "zone": None,
            "files": files_of(r.files),
            "source": "IFMS bills (Vonter's copy, 5 Dec 2026), first paid to 30 Nov 2026",
            "bill_id": str(r.work_bill_id), "new_work": r.job_number in new,
            "br_number": r.common_br_number, "br_date": day(r.common_br_date)})

    # the bills schema, on the same fields a pull carries
    pull = {"_source": "Vonter payments 2026-12-05", "_pulled": "2026-12-05",
            "_range": [min(x["rtgs_date"] for x in rows), NOV[1]],
            "rows": [{"bill_id": x["bill_id"], "job_number": x["job_number"],
                      "name_of_work": x["work_description"], "contractor": x["contractor_name"],
                      "br_number": x["br_number"], "br_date": x["br_date"],
                      "rtgs_number": x["rtgs_number"], "rtgs_date": x["rtgs_date"],
                      "gross_rs": x["gross_amount"], "deduction_rs": x["deduction_amount"],
                      "nett_rs": x["net_amount"]} for x in rows]}
    rep = bills.check(pull)
    print(rep.summary())
    require(rep)

    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    HELD.write_text(json.dumps(held, ensure_ascii=False, indent=1))
    d = pd.DataFrame(rows)
    for flag, g in d.groupby("new_work"):
        print(f"{'new works' if flag else 'site works, November'}: {len(g)} bills on "
              f"{g.job_number.nunique()} jobs, Rs {g.gross_amount.sum() / 1e7:,.1f} cr")
    print(f"held {len(held)} bills, Rs {sum(h['gross_rs'] for h in held) / 1e7:,.1f} cr")


if __name__ == "__main__":
    main()
