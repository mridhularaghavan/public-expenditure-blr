#!/usr/bin/env python3
"""One month of bills for the site -> <month>/site_bills.json (main Mac only).

    python3 pipeline/bills_month/site_bills.py 2026-12

Reads sorted.json and jobs.json (kit.py sort). Same rules as November 2026
(pipeline/pay_oct_nov26/site_bills_nov.py):
- Works on the site: this month's bills. New works in the six sectors: every bill
  paid to the end of the month; earlier ones come from Vonter's copy.
- One row per bill, on its first payment date. Held bills are not written.
- BBMP's page prints no ward number, budget head or category. They come from
  Vonter's copy of the same bill, else from the job's earlier bills when those all
  say the same. Ward number: the job number's first part, and only where that ward
  map has the ward; its name from the same map. Otherwise the field stays blank.
  `filled_from` says what was filled from earlier bills.
- Vonter's phone and email columns are never read; WO-11/12/13 never written.
"""
import calendar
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
COLS = ["work_bill_id", "job_number", "work_description", "contractor_name", "gross_amount", "net_amount",
        "deduction_amount", "rtgs_date", "rtgs_number", "bill_type", "budget_head", "category", "approver_name",
        "approval_date", "ward_scheme", "ward_number", "ward_name", "work_order_date", "files",
        "common_br_number", "common_br_date"]
SAME = ["budget_head", "category"]


def day(v):
    return None if v is None or pd.isna(v) or not str(v).strip() else str(v)[:10]


def val(v):
    return None if v is None or pd.isna(v) or not str(v).strip() else v


def papers(files):
    keep = [{"name": f["name"].strip(), "type": f.get("type")} for f in files or []
            if (f.get("name") or "").strip() and "-".join(f["name"].strip().split("-")[:2]) not in PRIVATE_SLOTS
            and not private_doc(f["name"].strip())]
    return json.dumps(keep, ensure_ascii=False) if keep else None


def main(month):
    d = HERE / month
    end = f"{month}-{calendar.monthrange(int(month[:4]), int(month[5:]))[1]:02d}"
    sorted_rows = json.loads((d / "sorted.json").read_text())
    listed = json.loads((d / "bill_files.json").read_text())
    v = pd.read_parquet(VONTER, columns=COLS)
    v["id"], v["day"] = v.work_bill_id.astype(str), v.rtgs_date.map(day)
    by_id = v.drop_duplicates("id").set_index("id")
    names = {k: g.ward_name.dropna().mode().iloc[0] for k, g in
             v.assign(s=v.ward_scheme.astype(str), n=pd.to_numeric(v.ward_number, errors="coerce"))
             .dropna(subset=["n", "ward_name"]).groupby(["s", "n"])}
    take = [r for r in sorted_rows if r["group"] in ("site work", "new work") and r["sector"] in SITE_SECTORS]
    new = {r["job_number"] for r in take if r["group"] == "new work"}
    have = {r["bill_id"] for r in take}
    one = {}
    for j, g in v[v.job_number.isin({r["job_number"] for r in take})].groupby("job_number"):
        one[j] = {c: (x[0] if len(x := g[c].dropna().astype(str).str.strip().replace("", pd.NA).dropna().unique()) == 1
                      else None) for c in SAME}

    def ward(job, scheme):
        try:
            n = float(job.lstrip("o").split("-")[0])
        except ValueError:
            return None, None
        return (str(n), names[(scheme, n)]) if (scheme, n) in names else (None, None)

    rows = []
    for r in take:
        b = by_id.loc[r["bill_id"]] if r["bill_id"] in by_id.index else None
        g = (lambda c: val(b[c])) if b is not None else (lambda c: None)
        n, name = (str(b.ward_number), b.ward_name) if b is not None and g("ward_number") is not None \
            else ward(r["job_number"], r["ward_scheme"])
        fill = {c: g(c) or one.get(r["job_number"], {}).get(c) for c in SAME}
        rows.append({
            "job_number": r["job_number"], "work_description": r["name_of_work"], "contractor_name": r["contractor"],
            "gross_amount": r["gross_rs"], "net_amount": r["nett_rs"], "deduction_amount": r["deduction_rs"],
            "rtgs_date": r["rtgs_date"], "rtgs_number": r["rtgs_number"], "bill_type": g("bill_type"),
            **fill, "approver_name": g("approver_name"), "approval_date": day(g("approval_date")),
            "work_order_date": day(g("work_order_date")), "ward_scheme": r["ward_scheme"] or None,
            "ward_number": n, "ward_name": name, "zone": None,
            "files": papers(json.loads(b["files"] or "[]") if b is not None and b["files"] else listed.get(r["bill_id"])),
            "filled_from": ",".join(c for c in SAME if fill[c] and not g(c)) or None,
            "source": r.get("from") or f"IFMS citizen page, {month}", "bill_id": r["bill_id"],
            "new_work": r["job_number"] in new, "br_number": r["br_number"], "br_date": r["br_date"]})
    early = v[v.job_number.isin(new) & v.day.notna() & (v.day <= end) & ~v.id.isin(have)].drop_duplicates("id")
    for b in early.itertuples(index=False):
        rows.append({
            "job_number": b.job_number, "work_description": b.work_description, "contractor_name": b.contractor_name,
            "gross_amount": int(b.gross_amount), "net_amount": int(b.net_amount),
            "deduction_amount": int(b.deduction_amount), "rtgs_date": b.day, "rtgs_number": b.rtgs_number,
            "bill_type": val(b.bill_type), "budget_head": val(b.budget_head), "category": val(b.category),
            "approver_name": val(b.approver_name), "approval_date": day(b.approval_date),
            "work_order_date": day(b.work_order_date), "ward_scheme": str(b.ward_scheme),
            "ward_number": str(b.ward_number), "ward_name": b.ward_name, "zone": None,
            "files": papers(json.loads(b.files or "[]")), "filled_from": None,
            "source": "IFMS bills (Vonter's copy, 5 Dec 2026), earlier bill of a new work", "bill_id": b.id,
            "new_work": True, "br_number": b.common_br_number, "br_date": day(b.common_br_date)})

    assert len({x["bill_id"] for x in rows}) == len(rows), "a bill is listed twice"
    rep = bills.check({"_source": f"bills for the site, {month}", "_pulled": day(max(x["rtgs_date"] for x in rows)),
                       "_range": [min(x["rtgs_date"] for x in rows), end],
                       "rows": [{"bill_id": x["bill_id"], "job_number": x["job_number"],
                                 "name_of_work": x["work_description"], "contractor": x["contractor_name"],
                                 "br_number": x["br_number"], "br_date": x["br_date"], "rtgs_number": x["rtgs_number"],
                                 "rtgs_date": x["rtgs_date"], "gross_rs": x["gross_amount"],
                                 "deduction_rs": x["deduction_amount"], "nett_rs": x["net_amount"]} for x in rows]})
    print(rep.summary())
    require(rep)
    (d / "site_bills.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    t = pd.DataFrame(rows)
    for flag, g in t.groupby("new_work"):
        print(f"{'new works' if flag else 'site works'}: {len(g)} bills on {g.job_number.nunique()} jobs, "
              f"Rs {g.gross_amount.sum():,}")
    print(f"earlier bills of new works: {len(early)}, Rs {int(early.gross_amount.sum()):,}")
    for c in ("ward_scheme", "ward_number", "budget_head", "category", "files"):
        print(f"  {c:12} on {t[c].notna().sum()} of {len(t)}")


if __name__ == "__main__":
    main(sys.argv[1])
