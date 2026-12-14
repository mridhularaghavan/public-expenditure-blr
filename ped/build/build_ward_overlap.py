#!/usr/bin/env python3
"""
Build data/ward_overlap.json: how each OLD ward splits across the 369 GBA wards.

    python3 ped/build/build_ward_overlap.py

INPUTS (outside the repo, data/wards_raw/):
    datameet_BBMP_oldWards_198.geojson      198 wards (2010)   WARD_NO, WARD_NAME
    datameet_BBMP_243.geojson               243 wards (2022)   KGISWardNo, KGISWardName
    opencity_BBMP_225_wards_2023.geojson    225 wards (2023)   id, name_en
    opencity_GBA_369_wards.geojson          369 wards (2025)   Corporation, ward_id, ward_name

METHOD
* No GIS library. A 25 m grid is laid over the city in a local metric frame
  (longitude scaled by cos 13°). Each grid point is given the ward that
  contains it on each map (even-odd ray casting, so holes count). Shares are
  counted points. At 25 m a 0.7 km² ward holds ~1,100 points, so a share is
  good to about 1 percentage point.
* A part under 2% of the old ward is a sliver from boundary mismatch. It is
  dropped, and the rest are NOT rescaled: the shares can add to under 100.
* "outside_369" is the share of the old ward that no 369 ward covers.

RULES (agreed 31 Oct 2026)
* Old -> 369 is by area overlap, never by ward name.
* A work recorded in an old ward that splits is shown on every overlapping
  369 ward, with the share. Its money counts towards a ward's totals only
  when that ward holds more than half of the old ward (build_site.py
  MAJORITY_PCT, 10 Nov 2026). Otherwise it is listed as a package value.
* The share is of AREA. It says nothing about where along the ward the work was.
"""
from __future__ import annotations
import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402
# Moved to ped/build/ on 14 Dec 2026. Put the repo folder on the path, so
# `from ped import ...` and sibling imports work when run as a script.
_sys.path[:0] = [p for p in (str(_Path(__file__).resolve().parents[2]), str(_Path(__file__).resolve().parent)) if p not in _sys.path]

import json
import math
from datetime import date
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[2]
from ped import config  # noqa: E402

RAW = config.DATA_DIR / "data" / "wards_raw"
OUT = HERE / "data" / "ward_overlap.json"

STEP_M = 25
SLIVER_PCT = 2.0
KX = math.cos(math.radians(13.0)) * 111_320     # metres per degree of longitude
KY = 110_574                                    # metres per degree of latitude

OLD = [
    ("198", "datameet_BBMP_oldWards_198.geojson", "WARD_NO", "WARD_NAME",
     "198 wards (2010), DataMeet Municipal_Spatial_Data"),
    ("243", "datameet_BBMP_243.geojson", "KGISWardNo", "KGISWardName",
     "243 wards (2022 delimitation), DataMeet, from KSRSAC KGIS"),
    ("225", "opencity_BBMP_225_wards_2023.geojson", "id", "name_en",
     "225 wards (BBMP Final Wards Map 2023), OpenCity, fetched 31 Oct 2026"),
]
NEW = ("369", "opencity_GBA_369_wards.geojson",
       "GBA 2025 wards (369, five corporations), OpenCity")


def rings(geom):
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    for poly in polys:
        for ring in poly:
            a = np.asarray(ring, dtype=float)[:, :2]
            yield np.column_stack([a[:, 0] * KX, a[:, 1] * KY])


def load(fname):
    return json.loads((RAW / fname).read_text())["features"]


def label(features, gx, gy):
    """Grid of feature indexes (-1 = none). Even-odd rule over all rings."""
    lab = np.full(gx.shape, -1, dtype=np.int32)
    x0, y0 = gx[0, 0], gy[0, 0]
    for i, f in enumerate(features):
        rs = list(rings(f["geometry"]))
        allp = np.vstack(rs)
        c0 = max(int((allp[:, 0].min() - x0) // STEP_M), 0)
        c1 = min(int((allp[:, 0].max() - x0) // STEP_M) + 2, gx.shape[1])
        r0 = max(int((allp[:, 1].min() - y0) // STEP_M), 0)
        r1 = min(int((allp[:, 1].max() - y0) // STEP_M) + 2, gx.shape[0])
        px, py = gx[r0:r1, c0:c1], gy[r0:r1, c0:c1]
        inside = np.zeros(px.shape, dtype=bool)
        for r in rs:
            xa, ya = r[:-1, 0], r[:-1, 1]
            xb, yb = r[1:, 0], r[1:, 1]
            for k in range(len(xa)):
                if ya[k] == yb[k]:
                    continue
                cross = (ya[k] > py) != (yb[k] > py)
                if not cross.any():
                    continue
                xi = xa[k] + (py - ya[k]) * (xb[k] - xa[k]) / (yb[k] - ya[k])
                inside ^= cross & (px < xi)
        sub = lab[r0:r1, c0:c1]
        sub[inside] = i
    return lab


def main():
    new = load(NEW[1])
    olds = {s: load(f) for s, f, *_ in OLD}
    pts = np.vstack([np.vstack(list(rings(f["geometry"])))
                     for fs in [new, *olds.values()] for f in fs])
    xs = np.arange(pts[:, 0].min(), pts[:, 0].max() + STEP_M, STEP_M)
    ys = np.arange(pts[:, 1].min(), pts[:, 1].max() + STEP_M, STEP_M)
    gx, gy = np.meshgrid(xs, ys)
    cell_km2 = STEP_M * STEP_M / 1e6
    print(f"grid {gx.shape[1]} x {gx.shape[0]} at {STEP_M} m", flush=True)

    lab_new = label(new, gx, gy)
    newp = [f["properties"] for f in new]
    new_cells = np.bincount(lab_new[lab_new >= 0], minlength=len(new))
    new_key = [f"{p['Corporation']}|{p['ward_id']}" for p in newp]

    out = dict(generated=str(date.today()), method="grid_overlap",
               grid_m=STEP_M, sliver_pct=SLIVER_PCT,
               caveat="Shares are of ward AREA, not of where a work was done.",
               sources={s: d for s, _, _, _, d in OLD} | {"369": NEW[2]},
               new_wards={k: dict(corporation=p["Corporation"], ward_id=int(p["ward_id"]),
                                  ward_name=p["ward_name"], ward_name_kn=p.get("ward_name_kn"),
                                  area_km2=round(new_cells[i] * cell_km2, 2))
                          for i, (k, p) in enumerate(zip(new_key, newp))},
               old_wards={})
    for scheme, fname, kno, kname, _ in OLD:
        feats = olds[scheme]
        lab_old = label(feats, gx, gy)
        both = (lab_old >= 0)
        pair = lab_old[both].astype(np.int64) * (len(new) + 1) + (lab_new[both] + 1)
        ids, counts = np.unique(pair, return_counts=True)
        per = {}
        for pid, c in zip(ids, counts):
            per.setdefault(int(pid // (len(new) + 1)), []).append((int(pid % (len(new) + 1)) - 1, int(c)))
        rows = {}
        for i, f in enumerate(feats):
            p = f["properties"]
            parts = per.get(i, [])
            tot = sum(c for _, c in parts)
            if not tot:
                continue
            keep = []
            for j, c in sorted(parts, key=lambda t: -t[1]):
                pct = 100 * c / tot
                if j < 0 or pct < SLIVER_PCT:
                    continue
                keep.append(dict(new=new_key[j], ward_name=newp[j]["ward_name"],
                                 pct_of_old=round(pct, 1),
                                 pct_of_new=round(100 * c / new_cells[j], 1)))
            outside = sum(c for j, c in parts if j < 0)
            rows[str(int(float(p[kno])))] = dict(
                ward_name=p[kname], area_km2=round(tot * cell_km2, 2),
                outside_369_pct=round(100 * outside / tot, 1),
                single=len(keep) == 1 and keep[0]["pct_of_old"] >= 90,
                parts=keep)
        out["old_wards"][scheme] = dict(sorted(rows.items(), key=lambda kv: int(kv[0])))
        single = sum(r["single"] for r in rows.values())
        print(f"{scheme}: {len(rows)} wards, {single} sit >=90% in one 369 ward", flush=True)

    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(f"-> {OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
