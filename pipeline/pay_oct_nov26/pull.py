#!/usr/bin/env python3
"""Bills paid 1 Oct - 30 Nov 2026 from the IFMS citizen page, checked by the schema.

    python3 pipeline/pay_oct_nov26/pull.py pull      fetch, check, save payments_oct_nov26.json
    python3 pipeline/pay_oct_nov26/pull.py compare   October: new pull vs the 16 Nov pull

Agreed with Mridhula, 16 Dec 2026: pull only what is new, plus October again
as an overlap, to catch bills posted late. Overlap bills are matched to the
16 Nov pull; nothing here feeds the site.

Reuse: fetching and row parsing come from pipeline/pay_aug_oct26/build_targets.py
(same source, same fields; the contractor's phone is never kept). Every pull
must pass ped/schemas/bills.py: a stop means nothing is saved.
"""
import json
import sys
import time
from datetime import date, timedelta
from collections import Counter
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pay_aug_oct26"))
sys.path.insert(0, str(HERE.parents[1]))
import build_targets as bt  # noqa: E402
from ped.schemas import bills, require  # noqa: E402

RANGE = ("2026-10-01", "2026-11-30")
# One day per request: on 16 Dec 2026 a month (and a week) timed out or returned
# a database error; a single day answered. Days already fetched are kept in
# days.json, so a stopped pull resumes.
DAYS = HERE / "days.json"
OUT = HERE / "payments_oct_nov26.json"
OLD = HERE.parent / "pay_aug_oct26" / "payments_aug_oct26.json"


def cmd_pull():
    got = json.loads(DAYS.read_text()) if DAYS.exists() else {}
    d0, d1 = date.fromisoformat(RANGE[0]), date.fromisoformat(RANGE[1])
    day = d0
    while day <= d1:
        k = day.isoformat()
        if k not in got:
            a = day.strftime("%d-%b-%Y")
            for i in range(3):
                d = bt.get({"pAction": "LoadPaymentGridData", "pDateFrom": a, "pDateTo": a, "pBudgetHeadID": -1,
                            "pWardIDs": "", "pDDOID": -1, "pDDOIDs": ""})
                if isinstance(d, list):
                    break
                print(f"  {k}: server said {str(d)[:80]}; retry", flush=True)
                time.sleep(30)
            else:
                sys.exit(f"{k}: no answer after 3 tries; run again later")
            got[k] = [bt.parse_row(r) for r in d if str(r.get("id")) != "-1"]   # grid padding rows
            bt.save(DAYS, got)
            print(f"{k}: {len(got[k])} bills", flush=True)
            time.sleep(2)
        day += timedelta(days=1)
    rows = [r for k in sorted(got) for r in got[k]]
    seen, out = set(), []
    for r in rows:                                    # a month edge can repeat a row
        k = (r["bill_id"], r["rtgs_number"], r["rtgs_date"], r["gross_rs"])
        if k not in seen:
            seen.add(k)
            out.append(r)
    pull = {"_source": "https://accounts.bbmp.gov.in/vssWB/ LoadPaymentGridData, by RTGS date",
            "_pulled": datetime.now().isoformat(timespec="seconds"), "_range": list(RANGE), "rows": out}
    rep = bills.check(pull)
    print(rep.summary())
    require(rep)                                      # any stop: raise, save nothing
    bt.save(OUT, pull)
    print(f"saved {len(out)} bills -> {OUT.name}")


def key5(r):
    """Today's five-detail rule (ped/rules.py BILL_KEY), on this file's field names."""
    return (r["job_number"], r["gross_rs"], r["rtgs_date"], r["rtgs_number"], r["br_number"])


def cmd_compare():
    new = json.loads(OUT.read_text())["rows"]
    old = [r for r in json.loads(OLD.read_text())["rows"] if r["rtgs_date"] >= RANGE[0]]
    new_oct = [r for r in new if r["rtgs_date"] <= "2026-10-31"]
    nov = [r for r in new if r["rtgs_date"] > "2026-10-31"]
    ok5, oid = {key5(r) for r in old}, {r["bill_id"] for r in old}
    nk5, nid = {key5(r) for r in new_oct}, {r["bill_id"] for r in new_oct}
    late = [r for r in new_oct if key5(r) not in ok5]
    gone = [r for r in old if key5(r) not in nk5]
    print(f"October in 16 Nov pull: {len(old)} bills, Rs {sum(r['gross_rs'] for r in old):,}")
    print(f"October in new pull:    {len(new_oct)} bills, Rs {sum(r['gross_rs'] for r in new_oct):,}")
    print(f"  same bill (5 details): {len(new_oct) - len(late)}")
    print(f"  new in October (late-posted): {len(late)}, Rs {sum(r['gross_rs'] for r in late):,}"
          f"  (of these, bill id already held: {sum(r['bill_id'] in oid for r in late)})")
    print(f"  in 16 Nov pull, missing now: {len(gone)}  (bill id still present: {sum(r['bill_id'] in nid for r in gone)})")
    print(f"November: {len(nov)} bills, Rs {sum(r['gross_rs'] for r in nov):,}, "
          f"{len({r['job_number'] for r in nov})} job numbers")
    wk = Counter()
    for r in new_oct:
        d = int(r["rtgs_date"][8:])
        wk["1-7 Oct" if d <= 7 else "8-31 Oct"] += 1
    print("October by week (new pull):", dict(wk))


if __name__ == "__main__":
    {"pull": cmd_pull, "compare": cmd_compare}[sys.argv[1]]()
