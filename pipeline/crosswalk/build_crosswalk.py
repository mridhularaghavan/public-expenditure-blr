#!/usr/bin/env python3
"""Build the canonical ward crosswalk (historical 198/225/243 -> 369 wards).

    python3 pipeline/crosswalk/build_crosswalk.py          (from ped-map)

Needs shapely and pyproj (requirements.txt). The rule is in ped/crosswalk.py.

Reads  data/boundaries/*.geojson                 (never written)
Writes data/crosswalk/ward_crosswalk_<v>.csv     one row per (historical ward, 369 ward) + OUTSIDE_369
       data/crosswalk/ward_crosswalk_<v>.json    same rows, plus sources and file hashes
       data/crosswalk/repairs_<v>.csv            geometry repairs and artefacts
       data/crosswalk/coverage_<v>.csv           share of each 369 ward no historical ward covers
       data/crosswalk/grid_vs_polygon_<v>.csv    this method vs the 25 m grid (data/ward_overlap.json)

Run twice: the outputs are byte-identical (no dates, sorted rows).
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ped import config, crosswalk as xw  # noqa: E402


def fmt(v):
    if isinstance(v, float):
        return f"{v:.12g}"
    return v


def write_csv(path: Path, rows, fields):
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: fmt(r.get(k, "")) for k in fields})


def grid_compare(rows):
    """Per (historical ward, 369 ward): polygon share vs the old 25 m grid share."""
    old = json.loads((config.REPO / "data" / "ward_overlap.json").read_text())
    from ped.wards import ward_key_from_overlap
    grid = {}
    for scheme, ws in old["old_wards"].items():
        for n, w in ws.items():
            for p in w["parts"]:
                grid[(f"{scheme}-{n}", ward_key_from_overlap(p["new"]))] = p["pct_of_old"]
    out = []
    for r in rows:
        if r["current_ward_id"] == xw.OUTSIDE:
            continue
        g = grid.get((r["hist_ward_id"], r["current_ward_id"]))
        out.append(dict(hist_ward_id=r["hist_ward_id"], current_ward_id=r["current_ward_id"],
                        polygon_pct=r["hist_overlap_pct"], grid_pct=g if g is not None else "",
                        grid_dropped=g is None,
                        diff_pct_points=(r["hist_overlap_pct"] - g) if g is not None else ""))
    return out


def main():
    rows, repairs, coverage, sources = xw.build()
    rows.sort(key=lambda r: (r["hist_boundary_version"], int(r["hist_ward_no"]),
                             r["current_ward_id"] == xw.OUTSIDE, -r["allocation_weight"], r["current_ward_id"]))
    repairs.sort(key=lambda r: (r["boundary_version"], r["ward_id"], r["kind"], r["reason"]))
    coverage.sort(key=lambda r: (r["current_ward_id"], r["hist_boundary_version"]))
    out = xw.OUT_DIR
    out.mkdir(parents=True, exist_ok=True)
    v = xw.VERSION
    write_csv(out / f"ward_crosswalk_{v}.csv", rows, xw.FIELDS)
    import pyproj
    import shapely
    (out / f"ward_crosswalk_{v}.json").write_text(json.dumps(dict(
        mapping_version=v, crs=xw.CRS, method="polygon intersection (shapely), repaired with make_valid",
        artefact_rule=dict(max_m2=xw.ARTEFACT_M2, max_share=xw.ARTEFACT_SHARE),
        narrow_rule=dict(min_mean_width_m=xw.MIN_WIDTH_M, mean_width="2 x area / perimeter",
                         redistribution="pro rata to the old ward's other in-city pieces"),
        bands=dict(full_containment=f">= {xw.FULL}", near_complete=f">= {xw.NEAR}",
                   majority="> 0.5", secondary="<= 0.5"),
        software=dict(shapely=shapely.__version__, pyproj=pyproj.__version__),
        sources=sources,
        rows=[{k: r[k] for k in xw.FIELDS} for r in rows]), ensure_ascii=False, indent=1) + "\n")
    write_csv(out / f"repairs_{v}.csv", repairs,
              ["boundary_version", "ward_id", "kind", "reason", "area_before_m2", "area_after_m2"])
    write_csv(out / f"coverage_{v}.csv", coverage,
              ["current_ward_id", "hist_boundary_version", "current_area_m2", "not_covered_m2", "not_covered_pct"])
    gc = grid_compare(rows)
    write_csv(out / f"grid_vs_polygon_{v}.csv", gc,
              ["hist_ward_id", "current_ward_id", "polygon_pct", "grid_pct", "grid_dropped", "diff_pct_points"])
    n_hist = len({r["hist_ward_id"] for r in rows})
    print(f"{v}: {len(rows)} rows, {n_hist} historical wards, {len(repairs)} repairs/artefacts -> {out}")


if __name__ == "__main__":
    main()
