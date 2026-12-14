#!/usr/bin/env python3
"""
Which OpenStreetMap street does each Road History segment run along?

    python3 ped/build/osm_match.py out/osm_check/osm_streets.json

Reads  the same Road History extracts build_roads.py reads, and an Overpass
       download of Bengaluru's streets (89 MB, not in the repo; the query is
       in FINDINGS-2026-10-28-osm-position-check.md and below).
Writes data/osm_segment_streets.json, small and committed, so build_roads.py
       can join stretches without the download.

WHY
---
build_roads.py groups segments by position. That finds stretches, not roads:
6,663 "roads" for 847 works. When several stretches run along the same OSM
street in the same ward, they are pieces of one road, and build_roads.py
joins them.

THE TEST (from the 28 Oct position check)
-----------------------------------------
Walk the segment in 10 m steps. A step counts when an OSM street piece within
10 m runs the same way (within 20 degrees). "Near a street" alone proves
nothing in Bengaluru: points moved 60 m at random are still near one 76% of
the time. "Runs along" fails 88% of moved segments.

A segment is matched when 80% of its steps count AND one street holds 60% of
them. Otherwise it is left unmatched and keeps its geometry-only grouping.

WHAT AN OSM "STREET" IS HERE
----------------------------
OSM cuts one road into many ways. Ways with the same name that touch end to
end are one street. An unnamed way is a street on its own. The OSM name is
used only to join; it never becomes the road's name on the site (BBMP names
matched OSM 1 time in 21 on the pilot).

Overpass query (BBMP box, footways and paths left out):
  [out:json][timeout:500];way["highway"]["highway"!~"footway|cycleway|path|
  steps|pedestrian|bridleway|corridor|elevator|platform|proposed|construction"]
  (12.834,77.464,13.143,77.815);out tags geom;
"""
from __future__ import annotations
import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402
# Moved to ped/build/ on 14 Dec 2026. Put the repo folder on the path, so
# `from ped import ...` and sibling imports work when run as a script.
_sys.path[:0] = [p for p in (str(_Path(__file__).resolve().parents[2]), str(_Path(__file__).resolve().parent)) if p not in _sys.path]

import json
import math
import re
import sys
from collections import Counter, defaultdict

import build_roads as br

OUT = br.ROOT / "data" / "osm_segment_streets.json"
LAT0 = 12.98
KX, KY = 111_320 * math.cos(math.radians(LAT0)), 110_540
CELL = 25.0          # metres
STEP_M = 10.0
TOL_M = 10.0
ANG_DEG = 20.0
FOLLOW_MIN = 0.80    # share of steps that run along some street
STREET_MIN = 0.60    # share of steps on the single winning street


def xy(lng, lat):
    return lng * KX, lat * KY


def norm_name(t: dict) -> str:
    n = (t.get("name:en") or t.get("name") or "").lower()
    return re.sub(r"[^a-z0-9]+", " ", n).strip()


def seg_key(s) -> str:
    """Stable key for a segment: job, row number, both ends to 7 places."""
    r = lambda p: f"{p[0]:.7f},{p[1]:.7f}"
    return f"{s['job']}|{s['n']}|{r(s['a'])}|{r(s['b'])}"


def load_streets(path):
    osm = json.load(open(path))
    ways = [e for e in osm["elements"] if e.get("geometry")]

    # Join same-name ways that share an end point into one street.
    parent = {}

    def find(x):
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    ends = defaultdict(list)
    for w in ways:
        nm = norm_name(w.get("tags", {}))
        if not nm:
            continue
        for p in (w["geometry"][0], w["geometry"][-1]):
            ends[(nm, round(p["lon"], 7), round(p["lat"], 7))].append(w["id"])
    for ids in ends.values():
        for other in ids[1:]:
            parent[find(ids[0])] = find(other)

    street_of, names, kinds = {}, {}, {}
    for w in ways:
        t = w.get("tags", {})
        nm = norm_name(t)
        sid = f"n{find(w['id'])}" if nm else f"w{w['id']}"
        street_of[w["id"]] = sid
        names.setdefault(sid, t.get("name:en") or t.get("name") or "")
        kinds.setdefault(sid, t.get("highway", ""))

    pieces, grid = [], defaultdict(list)
    for w in ways:
        pts = [xy(p["lon"], p["lat"]) for p in w["geometry"]]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            i = len(pieces)
            pieces.append((ax, ay, bx, by, street_of[w["id"]]))
            for cx in range(int(min(ax, bx) // CELL), int(max(ax, bx) // CELL) + 1):
                for cy in range(int(min(ay, by) // CELL), int(max(ay, by) // CELL) + 1):
                    grid[(cx, cy)].append(i)
    stamp = osm.get("osm3s", {}).get("timestamp_osm_base")
    return pieces, grid, names, kinds, stamp


def dist(px, py, p):
    ax, ay, bx, by = p[:4]
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def angle(t1, p):
    t2 = math.atan2(p[3] - p[1], p[2] - p[0])
    d = abs(t1 - t2) % math.pi
    return math.degrees(min(d, math.pi - d))


def match(seg, pieces, grid):
    """(street id or None, share of steps along any street, share on the winner)."""
    ax, ay = xy(*seg["a"])
    bx, by = xy(*seg["b"])
    L = math.hypot(bx - ax, by - ay)
    t1 = math.atan2(by - ay, bx - ax)
    n = max(2, int(L // STEP_M) + 1)
    votes = Counter()
    for i in range(n):
        f = i / (n - 1)
        px, py = ax + f * (bx - ax), ay + f * (by - ay)
        cx, cy = int(px // CELL), int(py // CELL)
        best, bs = TOL_M, None
        # Nearest piece that runs the same way, not nearest piece: at a
        # junction the nearest is often the cross street.
        for i2 in (cx - 1, cx, cx + 1):
            for j2 in (cy - 1, cy, cy + 1):
                for k in grid.get((i2, j2), ()):
                    p = pieces[k]
                    d = dist(px, py, p)
                    if d <= best and angle(t1, p) <= ANG_DEG:
                        best, bs = d, p[4]
        if bs:
            votes[bs] += 1
    along = sum(votes.values()) / n
    if not votes:
        return None, 0.0, 0.0
    sid, k = votes.most_common(1)[0]
    return sid, round(along, 2), round(k / n, 2)


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    pieces, grid, names, kinds, stamp = load_streets(sys.argv[1])
    sheets, _ = br.load_sheets()
    segs = br.load_segments(sheets)
    out, tally = {}, Counter()
    for s in segs:
        if s["len_ok"] is False:          # never drawn, so never joined
            tally["not_drawn"] += 1
            continue
        sid, along, share = match(s, pieces, grid)
        if sid and along >= FOLLOW_MIN and share >= STREET_MIN:
            out[seg_key(s)] = {"street": sid, "along": along, "share": share}
            tally["matched"] += 1
        else:
            tally["unmatched"] += 1
    used = {v["street"] for v in out.values()}
    payload = {
        "osm_timestamp": stamp,
        "rule": f"{int(FOLLOW_MIN * 100)}% of {int(STEP_M)} m steps within "
                f"{int(TOL_M)} m of a street running the same way (±{int(ANG_DEG)}°), "
                f"{int(STREET_MIN * 100)}% on one street",
        "streets": {sid: {"osm_name": names[sid], "highway": kinds[sid]} for sid in sorted(used)},
        "segments": out,
    }
    OUT.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False))
    print(dict(tally), f"{len(used)} OSM streets ->", OUT)


if __name__ == "__main__":
    main()
