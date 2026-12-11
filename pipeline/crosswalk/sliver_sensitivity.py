"""Narrow-overlap sensitivity (11 Dec 2026), on crosswalk xw-v1: the test behind xw-v2's 10 m rule.

    python3 pipeline/crosswalk/sliver_sensitivity.py width     # 5, 10, 15 m mean width
    python3 pipeline/crosswalk/sliver_sensitivity.py pct       # 0.1, 0.5, 1, 2, 5% of the old ward

Same allocation code (ped/allocation.py); only the crosswalk weights change. Same allocation code; only the crosswalk weights change.
A piece under the cut-off gets weight 0. Its weight goes to the
old ward's other in-city pieces, in proportion to their size. OUTSIDE_369 is unchanged.
Writes out/sliver_sensitivity/ (not tracked)."""
import copy, csv, json, statistics as st, sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ped import allocation as al, crosswalk as xw
import numpy as np, pyproj, shapely
from shapely import STRtree

MODE = sys.argv[1] if len(sys.argv) > 1 else "width"
OUT = Path("out/sliver_sensitivity"); OUT.mkdir(parents=True, exist_ok=True)
CUTS = [0.0, 5.0, 10.0, 15.0] if MODE == "width" else [0.0, 0.1, 0.5, 1.0, 2.0, 5.0]
DEMO = {"central-4": "Sampangirama Nagar", "east-35": "Garudachar Palya"}
base = xw.load("xw-v1")
works = [json.loads(f.read_text()) for f in sorted(Path("data/site/work").glob("*.json"))]
paid = {w["key"]: int(w.get("paid_rs") or 0) for w in works}

# Piece width: mean width of the shared area = 2 x area / perimeter (a thin strip's width).
tr = pyproj.Transformer.from_crs("EPSG:4326", xw.CRS, always_xy=True)
proj = lambda g: shapely.transform(g, lambda xy: np.column_stack(tr.transform(xy[:, 0], xy[:, 1])))
cur = {}
for p, g, _ in xw._shapes(xw.CURRENT["file"], proj):
    from ped.wards import ward_key
    cur[ward_key(p["Corporation"], p["ward_id"])] = g
width = {}
for scheme, spec in xw.HIST.items():
    for p, g, _ in xw._shapes(spec["file"], proj):
        hid = f"{scheme}-{xw.hist_no(p[spec['no']])}"
        for r in base.get(hid, []):
            k = r["current_ward_id"]
            if k == xw.OUTSIDE: continue
            i = g.intersection(cur[k])
            width[(hid, k)] = 2 * i.area / i.length if i.length else 0

def variant(cut):
    v = copy.deepcopy(base); dropped = []
    for hid, rows in v.items():
        inside = [r for r in rows if r["current_ward_id"] != xw.OUTSIDE]
        keep = [r for r in inside if cut == 0 or (width[(hid, r["current_ward_id"])] if MODE == "width" else r["hist_overlap_pct"]) >= cut] or [max(inside, key=lambda r: r["allocation_weight"])]
        drop = [r for r in inside if r not in keep]
        if not drop: continue
        tot = sum(r["allocation_weight"] for r in inside); kt = sum(r["allocation_weight"] for r in keep)
        for r in keep: r["allocation_weight"] *= tot / kt
        for r in drop: dropped.append((hid, r)); r["allocation_weight"] = 0.0
    return v, dropped

res, wardtab = [], defaultdict(dict)
for cut in CUTS:
    cw, dropped = variant(cut)
    rows = al.allocate(works, cw); S = al.summarise(rows)
    wt = {k: sum(v.values()) for k, v in S["ward"].items()}
    lst = al.listed(rows, paid); n = {k: len(v) for k, v in lst.items()}
    for k in cur: wardtab[k][cut] = (wt.get(k, 0), n.get(k, 0))
    res.append(dict(cut=cut, S=S, wt=wt, n=n, dropped=dropped))

b = res[0]; allw = sorted(cur)
summary = []
for r in res[1:]:
    d = {k: r["wt"].get(k, 0) - b["wt"].get(k, 0) for k in allw}
    pct = {k: 100 * d[k] / b["wt"][k] for k in allw if b["wt"].get(k)}
    dropped = r["dropped"]
    narrow = [x for x in dropped if x[1]["hist_overlap_pct"] >= 1]
    lens = [r["n"].get(k, 0) for k in allw]
    summary.append(dict(
        cut=r["cut"], mode=MODE, pieces_zeroed=len(dropped),
        of_which_1pct_or_more=len(narrow), max_pct_dropped=round(max((x[1]["hist_overlap_pct"] for x in dropped), default=0), 2),
        area_zeroed_km2=round(sum(x[1]["intersection_area_m2"] for x in dropped) / 1e6, 3),
        rs_moved_cr=round(sum(abs(x) for x in d.values()) / 2 / 1e7, 2),
        wards_changed=sum(1 for x in d.values() if x),
        wards_change_over_1pct=sum(1 for x in pct.values() if abs(x) > 1),
        wards_change_over_5pct=sum(1 for x in pct.values() if abs(x) > 5),
        wards_change_over_10pct=sum(1 for x in pct.values() if abs(x) > 10),
        biggest_change=max(pct, key=lambda k: abs(pct[k])), biggest_change_pct=round(max(pct.values(), key=abs), 1),
        wards_at_zero=sum(1 for k in allw if not r["wt"].get(k)),
        listings=sum(lens), median_listed=st.median(lens), max_listed=max(lens),
        ward_total_rs=r["S"]["buckets"]["ward"], unchanged_total=r["S"]["total_rs"] == b["S"]["total_rs"],
        **{f"{k}_rs": r["wt"].get(k, 0) for k in DEMO}, **{f"{k}_listed": r["n"].get(k, 0) for k in DEMO}))
base_row = dict(cut_pct="current (xw-v1)", listings=sum(b["n"].get(k, 0) for k in allw),
                median_listed=st.median([b["n"].get(k, 0) for k in allw]), max_listed=max(b["n"].get(k, 0) for k in allw),
                ward_total_rs=b["S"]["buckets"]["ward"], wards_at_zero=sum(1 for k in allw if not b["wt"].get(k)),
                **{f"{k}_rs": b["wt"].get(k, 0) for k in DEMO}, **{f"{k}_listed": b["n"].get(k, 0) for k in DEMO})
json.dump(dict(base=base_row, cuts=summary), open(OUT / f"{MODE}_summary.json", "w"), indent=1)
with open(OUT / f"{MODE}_wards_by_cutoff.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["ward_key"] + [f"{h}_{c}" for c in CUTS for h in ("rs", "listed")])
    for k in allw: w.writerow([k] + [x for c in CUTS for x in wardtab[k][c]])
with open(OUT / f"{MODE}_pieces.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["hist_ward_id", "current_ward_id", "hist_overlap_pct", "intersection_m2", "mean_width_m"])
    for hid, rows in base.items():
        for r in rows:
            if r["current_ward_id"] != xw.OUTSIDE:
                w.writerow([hid, r["current_ward_id"], round(r["hist_overlap_pct"], 4), round(r["intersection_area_m2"]), round(width[(hid, r["current_ward_id"])], 1)])
print(json.dumps(base_row)); [print(json.dumps(s)) for s in summary]
