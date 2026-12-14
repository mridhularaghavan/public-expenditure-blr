#!/usr/bin/env python3
"""
Build data/ward_works.json: paid road works that have no line on the map,
placed at the centre of their ward.

    python3 ped/build/build_ward_works.py

INPUTS (outside the repo):
    data/payments_live.parquet               bills: job, ward, ward scheme, amounts
    data/lists/road_job_list_v1.csv  frozen road-job list; Road + Mixed
    data/wards_raw/<scheme file>             ward boundaries, one file per scheme
    ped-map/data/roads.json                  jobs that already have a line

RULES
* A job with any drawn segment is on the map already. It is left out here.
* ward_number means nothing without ward_scheme. Each scheme reads its own
  boundary file. A scheme with no file is counted as unplaced, never guessed.
* The point is a ward centre, not the road. method and confidence say so.
* "special" is a department (CE Road Infra, CE Project ...), not a ward.
  It has no place on a map. Counted as unplaced.
* Before use, every ward number's name in the bills is checked against the
  name in the boundary file. A scheme whose names disagree is not placed.
"""
from __future__ import annotations
import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402
# Moved to ped/build/ on 14 Dec 2026. Put the repo folder on the path, so
# `from ped import ...` and sibling imports work when run as a script.
_sys.path[:0] = [p for p in (str(_Path(__file__).resolve().parents[2]), str(_Path(__file__).resolve().parent)) if p not in _sys.path]

import difflib
import json
import math
import re
from datetime import date
from pathlib import Path

import pandas as pd

from review_gate import held_jobs

HERE = Path(__file__).resolve().parents[2]
from ped import config  # noqa: E402

ROOT = config.DATA_DIR
PAYMENTS = ROOT / "data" / "payments_live.parquet"
ROAD_JOBS = HERE / "data" / "lists" / "road_job_list_v1.csv"   # frozen; Road + Mixed = 2,133
ROAD_STATUSES = {"Road", "Mixed road package"}
ROADS = HERE / "data" / "roads.json"
OUT = HERE / "data" / "ward_works.json"

# scheme -> (file, ward-number field, ward-name field, what it is)
SCHEMES = {
    "198": (ROOT / "data/wards_raw/datameet_BBMP_oldWards_198.geojson",
            "WARD_NO", "WARD_NAME", "198 wards (2010), DataMeet Municipal_Spatial_Data"),
    "243": (ROOT / "data/wards_raw/datameet_BBMP_243.geojson",
            "KGISWardNo", "KGISWardName", "243 wards (2022 delimitation), DataMeet, from KSRSAC KGIS"),
    "225": (ROOT / "data/wards_raw/bbmp_225_wards_2023.geojson",
            None, None, "225 wards (2023 delimitation), OpenCity"),
}
NAME_AGREE_MIN = 0.95   # share of ward numbers whose names must agree

# A scheme with no boundary file of its own can still be placed by ward NAME,
# on another scheme's map: the 2023 delimitation kept most 2022 names, and the
# 2025 GBA wards kept many again. A name places the locality, not the ward's
# edges, so these carry a weaker method. Tried in order.
NAME_MAPS = [
    ("243", ROOT / "data/wards_raw/datameet_BBMP_243.geojson", "KGISWardName"),
    ("369", ROOT / "data/wards_raw/opencity_GBA_369_wards.geojson", "ward_name"),
]
NAME_MATCH_MIN = 0.85    # difflib ratio on normalised names
NAME_MAPS_MAX_APART_M = 3000  # both maps know the name but put it this far apart: ambiguous, skip
FY = {"23": "2022-23", "24": "2023-24", "25": "2024-25", "26": "2025-26"}


def norm(s) -> str:
    # "25 - Vinayaka Layout" (369 map) and "Vinayaka Layout Ward" read the same.
    s = re.sub(r"^\s*\d+\s*-\s*", "", str(s))
    return re.sub(r"[^a-z]", "", s.lower().replace("ward", ""))


def metres(a, b) -> float:
    k = math.cos(math.radians((a[0] + b[0]) / 2))
    return math.hypot((a[0] - b[0]) * 110_540, (a[1] - b[1]) * 111_320 * k)


def load_name_maps():
    """{map: {normalised name: [(name, point), ...]}}. A name listed twice in
    one map (two corporations both have a "Hosahalli") is ambiguous there."""
    out = {}
    for label, path, kname in NAME_MAPS:
        if not path.exists():
            continue
        m = {}
        for f in json.loads(path.read_text())["features"]:
            n = f["properties"][kname]
            m.setdefault(norm(n), []).append((re.sub(r"^\s*\d+\s*-\s*", "", n), ward_point(f["geometry"])))
        out[label] = m
    return out


def by_name(name, maps):
    """(point, map label, matched name) or (None, reason, None)."""
    hits = {}
    for label, m in maps.items():
        k = difflib.get_close_matches(norm(name), list(m), 1, NAME_MATCH_MIN)
        if k and len(m[k[0]]) == 1:
            hits[label] = m[k[0]][0]
    if not hits:
        return None, "ward name not found on any ward map", None
    pts = [p for _, p in hits.values()]
    if len(pts) > 1 and metres(pts[0], pts[1]) > NAME_MAPS_MAX_APART_M:
        return None, "ward name points to places far apart on two maps", None
    label = next(iter(hits))
    return hits[label][1], label, hits[label][0]


def rings(geom) -> list[list[list[float]]]:
    """Outer rings of a Polygon or MultiPolygon, as [lng, lat] lists."""
    if geom["type"] == "Polygon":
        return [geom["coordinates"][0]]
    return [p[0] for p in geom["coordinates"]]


def inside(pt, ring) -> bool:
    x, y = pt
    hit = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def area_centroid(ring):
    a = cx = cy = 0.0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        f = x1 * y2 - x2 * y1
        a += f; cx += (x1 + x2) * f; cy += (y1 + y2) * f
    if abs(a) < 1e-12:
        return None, 0.0
    return (cx / (3 * a), cy / (3 * a)), abs(a) / 2


def ward_point(geom) -> list[float]:
    """A point that is always INSIDE the ward: the area centroid of its
    largest piece, or, when a crescent-shaped ward puts that outside, the
    middle of the widest inside stretch on the centroid's latitude."""
    best = max(rings(geom), key=lambda r: area_centroid(r)[1])
    c, _ = area_centroid(best)
    if c and inside(c, best):
        return [round(c[1], 6), round(c[0], 6)]
    y = c[1] if c else sum(p[1] for p in best) / len(best)
    xs = sorted(x1 + (y - y1) * (x2 - x1) / (y2 - y1)
                for (x1, y1), (x2, y2) in zip(best, best[1:] + best[:1])
                if (y1 > y) != (y2 > y))
    spans = [(xs[i], xs[i + 1]) for i in range(0, len(xs) - 1, 2)]
    a, b = max(spans, key=lambda s: s[1] - s[0])
    return [round(y, 6), round((a + b) / 2, 6)]


def load_scheme(scheme: str):
    path, kno, kname, _ = SCHEMES[scheme]
    if not path.exists():
        return None
    out = {}
    for f in json.loads(path.read_text())["features"]:
        p = f["properties"]
        out[int(float(p[kno]))] = dict(name=p[kname], point=ward_point(f["geometry"]))
    return out


def main() -> None:
    rl = pd.read_csv(ROAD_JOBS)
    road = set(rl[rl.status.isin(ROAD_STATUSES)].job_number)
    # Held back on the review page. Dropping them here matters: a held job is
    # also missing from roads.json, so it would otherwise reappear as "no line".
    held = held_jobs()
    road -= set(held)
    drawn = {g["job"] for r in json.loads(ROADS.read_text())["roads"] for g in r["geometry"]}
    p = pd.read_parquet(PAYMENTS).drop_duplicates("id")
    p = p[p.job_number.isin(road - drawn)].copy()
    p["paid"] = pd.to_datetime(p.rtgs_date, errors="coerce")

    jobs = p.sort_values("paid").groupby("job_number").agg(
        title=("work_description", "first"), contractor=("contractor_name", "last"),
        ward_scheme=("ward_scheme", "last"), ward_number=("ward_number", "last"),
        ward_name=("ward_name", "last"), zone=("zone", "last"),
        gross=("gross_amount", "sum"), bills=("id", "size"), last_paid=("paid", "max"))

    wards, unplaced, checks = {}, {}, {}
    name_maps = load_name_maps()
    for scheme, sj in jobs.groupby("ward_scheme", dropna=False):
        scheme = str(scheme)
        bounds = load_scheme(scheme) if scheme in SCHEMES else None
        if bounds is not None:
            pairs = sj[["ward_number", "ward_name"]].drop_duplicates()
            ok = sum(difflib.SequenceMatcher(None, norm(bounds.get(int(n), {}).get("name")),
                                             norm(m)).ratio() >= 0.6 for n, m in pairs.values)
            checks[scheme] = dict(ward_numbers=len(pairs), names_agree=ok, source=SCHEMES[scheme][3])
            if ok < NAME_AGREE_MIN * len(pairs):
                bounds = None
        why = ("department, not a ward" if scheme == "special"
               else "no ward scheme" if scheme in ("nan", "None")
               else "no boundary file for this scheme yet" if bounds is None else None)
        named = bounds is None and why == "no boundary file for this scheme yet"
        for job, j in sj.iterrows():
            b = bounds.get(int(j.ward_number)) if bounds and pd.notna(j.ward_number) else None
            reason = why or "ward number not in the boundary file"
            if b is None and named and pd.notna(j.ward_name):
                pt, src, matched = by_name(j.ward_name, name_maps)
                if pt is None:
                    reason = src
                else:
                    b = dict(name=j.ward_name, point=pt, method="ward_name_match",
                             note=f"No {scheme}-ward map. Placed by the ward's name, "
                                  f"“{matched}”, on the {src}-ward map. "
                                  "The work's road is not known.")
            if b is None:
                u = unplaced.setdefault(reason, {"works": 0, "gross": 0})
                u["works"] += 1; u["gross"] += int(round(j.gross))
                continue
            key = f"{scheme}-{int(j.ward_number)}"
            w = wards.setdefault(key, dict(
                ward_scheme=scheme, ward_no=int(j.ward_number), ward_name=b["name"],
                point=b["point"], method=b.get("method", "ward_centre"), confidence="ward_only",
                note=b.get("note", "Placed at the centre of the ward. The work's road is not known."),
                works=[]))
            w["works"].append(dict(
                job_number=job, fy=FY.get(job.split("-")[1]),
                title=re.sub(r"\s+", " ", str(j.title or "")).strip(),
                # Bills prefix the name with BBMP's vendor code: "005236 KARTHIK ELECTRICALS".
                contractor=re.sub(r"^\d+\s+", "", str(j.contractor)).strip() or None
                if pd.notna(j.contractor) else None,
                gross=int(round(j.gross)), bills=int(j.bills),
                last_paid=j.last_paid.date().isoformat() if pd.notna(j.last_paid) else None))

    for w in wards.values():
        w["works"].sort(key=lambda x: -x["gross"])
        w["gross"] = sum(x["gross"] for x in w["works"])
    placed = sum(len(w["works"]) for w in wards.values())
    doc = dict(
        generated=date.today().isoformat(),
        scope="Paid road jobs, FY 2022-23 to 2025-26, with no line on the map",
        caveat="A ward marker shows where the ward is, not where the work was done.",
        counts=dict(works_without_a_line=len(jobs), placed_at_ward=placed, wards=len(wards),
                    unplaced=unplaced, name_checks=checks,
                    held_back_by_review=len(set(held) & set(rl.job_number))),
        wards=sorted(wards.values(), key=lambda w: (w["ward_scheme"], w["ward_no"])))
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
    print(json.dumps(doc["counts"], indent=1))
    print(f"wrote {OUT} ({OUT.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
