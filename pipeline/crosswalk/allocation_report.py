#!/usr/bin/env python3
"""Gate report: proportional allocation vs today's >50% rule, per ward.

    python3 pipeline/crosswalk/allocation_report.py        (from ped-map)

Reads  data/site/work/*.json, data/site/ward/*.json (today's build), data/crosswalk/
Writes out/allocation_v1/  (not tracked; a report, not site data)
       band_breakdown.csv   369 wards: before (counted today) and after, by overlap band
       list_length.csv      369 wards: works listed on the live site today vs after
       demo_<ward>.csv      contributing old wards, weights, rupees, per demo ward
       summary.json         city reconciliation, recovery of the spread bucket, list stats
Changes nothing on the site.
"""
from __future__ import annotations

import csv
import glob
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ped import allocation as al, config, crosswalk as xw  # noqa: E402

SITE = config.REPO / "data" / "site"
OUT = config.REPO / "out" / "allocation_v1"
DEMO = ("central-4", "east-35", "west-71", "north-5", "north-4")
LIST_PCT = 10   # the live site's 5 Dec listing rule, for the "today" column only


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    works = {w["key"]: w for w in (json.loads(Path(f).read_text()) for f in sorted(glob.glob(str(SITE / "work" / "*.json"))))}
    cw = xw.load()
    rows = al.allocate(works.values(), cw)
    s = al.summarise(rows)
    ww = al.work_ward(rows)
    lst = al.listed(rows, {k: w["paid_rs"] for k, w in works.items()})

    # today: per ward, counted total and listed works (live site: majority, or share >= 10)
    wards = {}
    for f in sorted(glob.glob(str(SITE / "ward" / "*.json"))):
        d = json.loads(Path(f).read_text())
        counted = sum(x["paid_rs"] for x in d["works"] if x["majority"])
        live_list = [x for x in d["works"] if x["majority"] or x["share"] >= LIST_PCT]
        wards[d["key"]] = dict(name=d["name"], corp=d["corp"], before_rs=counted,
                               before_listed=len(live_list), before_all_linked=len(d["works"]))

    # before buckets per work
    def before_bucket(w):
        if not w["wards"]:
            return "city_wide_or_none"
        return "counted" if any(x["pct"] > 50 for x in w["wards"]) else "spread"
    rec = defaultdict(lambda: defaultdict(int))
    for r in rows:
        rec[before_bucket(works[r["work_key"]])][r["bucket"] + ("" if r["bucket"] != "ward" else ":" + r["overlap_band"])] += r["allocated_rs"]

    bands = xw.BANDS
    bb = []
    for k, info in sorted(wards.items()):
        by = s["ward"].get(k, {})
        after = sum(by.values())
        bb.append(dict(ward_key=k, ward_name=info["name"], corporation=info["corp"],
                       before_counted_rs=info["before_rs"], after_total_rs=after,
                       change_rs=after - info["before_rs"],
                       **{f"{b}_rs": by.get(b, 0) for b in bands},
                       **{f"{b}_pct": round(100 * by.get(b, 0) / after, 1) if after else 0 for b in bands}))
    write(OUT / "band_breakdown.csv", bb)

    ll = []
    for k, info in sorted(wards.items()):
        items = [ww[(wk, k)] for wk in lst.get(k, [])]
        ll.append(dict(ward_key=k, ward_name=info["name"], listed_today=info["before_listed"],
                       listed_after=len(items),
                       after_under_5pct=sum(1 for d in items if d["hist_overlap_pct"] < 5),
                       after_under_10pct=sum(1 for d in items if d["hist_overlap_pct"] < 10)))
    write(OUT / "list_length.csv", ll)

    for k in DEMO:
        drows = []
        for (wk, ward), d in sorted(ww.items(), key=lambda t: -t[1]["allocated_rs"]):
            if ward != k:
                continue
            w = works[wk]
            drows.append(dict(work_key=wk, sector=w["sector"], title=w["title"][:90],
                              hist_ward_id=d["hist_ward_id"], hist_ward_name=w["old_ward"]["name"],
                              overlap_pct=round(d["hist_overlap_pct"], 3), overlap_band=d["overlap_band"],
                              paid_rs=w["paid_rs"], attributed_rs=d["allocated_rs"],
                              counted_today=any(x["ward"] == k and x["pct"] > 50 for x in w["wards"])))
        write(OUT / f"demo_{k}.csv", drows)
        # contributing old wards, from the crosswalk
        crow = [dict(hist_ward_id=r["hist_ward_id"], hist_ward_name=r["hist_ward_name"],
                     boundary_version=r["hist_boundary_version"], hist_overlap_pct=round(r["hist_overlap_pct"], 3),
                     current_overlap_pct=round(r["current_overlap_pct"], 3), overlap_band=r["overlap_band"],
                     allocation_weight=round(r["allocation_weight"], 6))
                for rs in cw.values() for r in rs if r["current_ward_id"] == k]
        crow.sort(key=lambda r: (r["boundary_version"], -r["current_overlap_pct"]))
        write(OUT / f"demo_{k}_hist_wards.csv", crow)

    la = [r["listed_after"] for r in ll]
    lb = [r["listed_today"] for r in ll]

    def stats(v):
        q = statistics.quantiles(v, n=10)
        return dict(min=min(v), median=statistics.median(v), p90=q[8], max=max(v), total=sum(v))
    summary = dict(
        total_rs=s["total_rs"], buckets=s["buckets"], distinct_works=s["distinct_works"], all_works=s["all_works"],
        ward_by_band={b: s["band"].get(b, {}).get("ward", 0) for b in bands},
        unallocated_by_reason={k: v.get("unallocated", 0) for k, v in s["reason"].items() if "unallocated" in v},
        before_to_after={k: dict(v) for k, v in rec.items()},
        listed_today=stats(lb), listed_after=stats(la),
        rows_after=sum(la), rows_under_5pct=sum(r["after_under_5pct"] for r in ll),
        rows_under_10pct=sum(r["after_under_10pct"] for r in ll),
        wards_after_zero=sum(1 for r in bb if r["after_total_rs"] == 0),
        wards_before_zero=sum(1 for r in bb if r["before_counted_rs"] == 0),
        by_fy={k: dict(v) for k, v in s["fy"].items()},
        by_sector={k: dict(v) for k, v in s["sector"].items()})
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps({k: summary[k] for k in ("buckets", "ward_by_band", "listed_today", "listed_after",
                                              "rows_under_5pct", "rows_under_10pct", "wards_after_zero",
                                              "wards_before_zero")}, indent=1))


def write(path, rows):
    if not rows:
        path.write_text("")
        return
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
