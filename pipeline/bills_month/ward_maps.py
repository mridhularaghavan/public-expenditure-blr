#!/usr/bin/env python3
"""Which old ward map each bill is on, from BBMP's own ward filter.

    python3 pipeline/bills_month/ward_maps.py 2026-12     -> 2026-12/ward_maps.json

The bills grid does not print the ward map, but the page can filter by ward, and
its ward list keeps the maps apart (read 2 Jan 2027):
    2001-2225 = "001 Kempegowda"   the 225 map
    1001-1243 = "o187 Adugodi"     the 243 map
    1-198     = "oo193 Arakere"    the 198 map
    300 up    = "000 Common", departments: special
One request per day and map; days with no bills are skipped. Resumable.
"""
import json
import sys
import time
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pay_aug_oct26"))
import build_targets as bt  # noqa: E402


def scheme_of(name: str) -> str:
    if name.startswith("oo"):
        return "198"
    if name.startswith("o"):
        return "243"
    return "225" if 1 <= int(name.split()[0]) <= 225 else "special"


def main(month):
    d = HERE / month
    out_f = d / "ward_maps.json"
    wards = bt.get({"pAction": "LoadCombo", "pTableName": "vssmasters.vss20toward"})
    ids = {}
    for w in wards:
        ids.setdefault(scheme_of(w["rname"]), []).append(str(w["rid"]))
    print({k: len(v) for k, v in ids.items()}, flush=True)
    have = bt.load(out_f, {})
    days = sorted({r["rtgs_date"] for r in json.loads((d / "payments.json").read_text())["rows"]
                   if r["rtgs_date"][:7] == month})
    for day in days:
        a = date.fromisoformat(day).strftime("%d-%b-%Y")
        for sch, w in ids.items():
            k = f"{day} {sch}"
            if k in have:
                continue
            got = bt.get({"pAction": "LoadPaymentGridData", "pDateFrom": a, "pDateTo": a, "pBudgetHeadID": -1,
                          "pWardIDs": ",".join(w), "pDDOID": -1, "pDDOIDs": ""})
            have[k] = [str(r["id"]) for r in got if str(r.get("id")) != "-1"]
            bt.save(out_f, have)
            time.sleep(1)
        print(day, {s: len(have[f"{day} {s}"]) for s in ids}, flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
