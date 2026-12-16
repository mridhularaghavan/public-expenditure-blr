#!/usr/bin/env python3
"""Aug-Oct 2026 bills for works ALREADY on the public site -> site_bills_aug_oct26.json.

    python3 pipeline/pay_aug_oct26/site_bills.py        (from ped-map; main Mac only)

Decided 24 Nov 2026 (Mridhula): existing works only. New jobs wait for a v2 list.

Reads  data/processed/05_works.csv            works on the site (job number, ward map)
       pipeline/pay_aug_oct26/payments_aug_oct26.json   bills 1 Aug - 31 Oct 2026 (IFMS citizen page)
       pipeline/pay_aug_oct26/bill_files.json  file list per bill (roads, parks, lakes only)
       ../data/payments_live.parquet           earlier bills, to 31 Jul 2026
Writes pipeline/pay_aug_oct26/site_bills_aug_oct26.json   rows shaped like payments_live
       pipeline/pay_aug_oct26/site_bills_held.json        bills held out, with the reason

Rules
- A bill is kept only when its job number is on the site.
- Held out: the job number is two works on the site (two ward maps). The
  citizen page prints no ward map, so the bill cannot be given to either work.
- Held out: the site keys the work by ward map and the job's earlier bills
  print more than one map. The build would drop these silently.
- The citizen page prints no ward, ward map, zone, budget head, payment
  category or bill type. Each is taken from the job's earlier bills ONLY when
  all of them print the same value. Otherwise it stays blank. `filled_from`
  lists the fields filled this way.
- bill_type is never filled. The site shows "Bill paid (bill)".
- Held out (16 Dec 2026, Mridhula): a later part-payment of a bill already
  counted. BBMP pays some bills in parts (75%, then the rest later). The
  citizen page lists the bill again on the later date at its full amount, but
  payments_live already counts the full bill on its first payment date.
  Found with Vonter's payments copy, which keeps one row per bill
  (`work_bill_id`, same as `bill_id` here) dated by its first payment.
  12 bills, Rs 8.80 cr, on 11 works had been counted twice.
"""
import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
MAP = HERE.parents[1]
import sys  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[2]))  # repo, for ped.config
from ped import config  # noqa: E402
ROOT = config.DATA_DIR  # outside the repo; see ped/config.py
OUT = HERE / "site_bills_aug_oct26.json"
HELD = HERE / "site_bills_held.json"
# Vonter's copy of the same IFMS bills, refreshed 5 Dec 2026 (outside the repo).
VONTER = ROOT / "data/vonter_payments_2026-12-05.parquet"
FIRST_PAID_BEFORE = "2026-08-01"   # start of this pull
INHERIT = ["ward_scheme", "ward_number", "ward_name", "zone", "budget_head", "category"]


def main():
    works = pd.read_csv(MAP / "data/processed/05_works.csv", dtype=str)
    n_works = works.groupby("job_number").size()
    by_map = set(works[works.work_key.str.contains("~", na=False)].job_number)
    pays = json.loads((HERE / "payments_aug_oct26.json").read_text())["rows"]
    files = json.loads((HERE / "bill_files.json").read_text())
    old = pd.read_parquet(ROOT / "data/payments_live.parquet", columns=["job_number"] + INHERIT)
    old["job_number"] = old.job_number.astype(str).str.strip()
    one = {}
    for j, g in old[old.job_number.isin(set(n_works.index))].groupby("job_number"):
        one[j] = {c: (vals[0] if len(vals := g[c].dropna().astype(str).str.strip().replace("", pd.NA)
                                     .dropna().unique()) == 1 else None) for c in INHERIT}
    v = pd.read_parquet(VONTER, columns=["work_bill_id", "rtgs_date"])
    first_paid = dict(zip(v.work_bill_id.astype(str), v.rtgs_date.astype(str).str[:10]))
    rows, held = [], []
    for p in pays:
        j = p["job_number"]
        if j not in n_works.index:
            continue
        fp = first_paid.get(p["bill_id"])
        if fp and fp < FIRST_PAID_BEFORE:
            held.append({**p, "reason": f"later part-payment of a bill already counted (first paid {fp})"})
            continue
        if n_works[j] > 1:
            held.append({**p, "reason": "job number is two works on the site; the bill prints no ward map"})
            continue
        got = one.get(j, {})
        if j in by_map and not got.get("ward_scheme"):
            held.append({**p, "reason": "the site keys this work by ward map; earlier bills print more than one map"})
            continue
        fl = files.get(p["bill_id"])
        rows.append({
            "job_number": j, "work_description": p["name_of_work"], "contractor_name": p["contractor"],
            "gross_amount": p["gross_rs"], "net_amount": p["nett_rs"], "deduction_amount": p["deduction_rs"],
            "rtgs_date": p["rtgs_date"], "rtgs_number": p["rtgs_number"],
            "bill_type": None, "approver_name": None, "approval_date": None, "work_order_date": None,
            **{c: got.get(c) for c in INHERIT},
            "files": json.dumps([{"name": f["name"]} for f in fl if f.get("name")], ensure_ascii=False) if fl else None,
            "filled_from": ",".join(c for c in INHERIT if got.get(c)) or None,
            "source": "IFMS citizen page, bills 1 Aug - 31 Oct 2026",
            "bill_id": p["bill_id"],
        })
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    HELD.write_text(json.dumps(held, ensure_ascii=False, indent=1))
    d = pd.DataFrame(rows)
    print(f"kept {len(d)} bills on {d.job_number.nunique()} works, Rs {d.gross_amount.sum() / 1e7:,.1f} cr")
    print(f"held {len(held)} bills on {len({h['job_number'] for h in held})} job numbers, "
          f"Rs {sum(h['gross_rs'] for h in held) / 1e7:,.1f} cr")
    for c in INHERIT:
        print(f"  {c:12} filled on {d[c].notna().sum()} of {len(d)}")
    print(f"  files listed on {d.files.notna().sum()} of {len(d)}")


if __name__ == "__main__":
    main()
