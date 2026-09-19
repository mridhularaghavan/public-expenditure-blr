#!/usr/bin/env python3
"""
Build a road-centric dataset from work-centric extractions.

    python3 build_roads.py

Reads  pipeline/testset/<job>.json  (one file per PDF, one or more sheets each)
Writes ped-map/data/roads.json

THE POINT
---------
A citizen stands on a road and asks what has been done here. The answer is a
road, not a work order. This script turns N works into M roads, and hangs the
works off the roads.

Two things make that possible, both established on the pilot set:

  1. BBMP's own road key. `Segment_No` reads `103/S-W0316/S12667`; section 3
     of the same sheet prints `Street ID: W0316`. Where both are readable and
     agree, that is the road key, and it is not a guess.

  2. Geometry, for everything else. A work is NOT on one road. Job
     128-20-000078 carries one street id but its segments sit in two
     different places. BBMP records the primary street only. Grouping the
     segments by position recovers the rest.

So road membership is decided PER SEGMENT, never per work.

CLUSTERING, AND THE TWO TRAPS IN IT
-----------------------------------
Trap 1: chaining. Naive union-find joins A to C because both are near B, even
when A and C are 400 m apart. On the pilot set that produced a single 1,048 m
"road" that was really several.

Trap 2: judging by midpoints. That only merges segments which OVERLAP. It
never joins two stretches laid end to end, which is how a long road is
actually recorded.

Both are fixed by testing a segment against the cluster's AXIS: how far
sideways it sits, and how far past the cluster's existing extent. Sideways
distance does not grow as a road gets longer, so a cluster cannot crawl.

Every road-to-segment link carries a `method` and a `confidence`, per the
standing rule that a derived link is never shown as a fact.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _path(var: str, default: Path) -> Path:
    """Same run-path override the read steps use, so a scale run cannot
    overwrite the pilot's roads.json that the live map reads."""
    import os
    v = os.environ.get(var)
    return Path(v).expanduser().resolve() if v else default


TESTSET = _path("RH_EXTRACTED", ROOT / "pipeline" / "testset")
OUT = _path("ROADS_OUT", ROOT / "data" / "roads.json")

# A road is a line, not a blob. Judging membership by distance between
# midpoints only merges segments that OVERLAP; it never joins two stretches
# laid end to end along the same road, which is how a long road is actually
# recorded. So membership is judged against the cluster's AXIS instead:
#
#   perpendicular offset  how far sideways the segment sits from the axis.
#                         This is what separates a road from the road beside
#                         it, and it does not grow as the road gets longer.
#   along-axis gap        how far past the cluster's existing extent it sits.
#                         This keeps two unconnected stretches of the same
#                         straight line apart unless they actually meet.
#   bearing               stops a cross street being folded into the road it
#                         crosses.
PERP_MAX_M = 25.0
GAP_MAX_M = 60.0
BEARING_MAX_DEG = 30.0

TODAY = date.today().isoformat()

# Landmark words too common to identify a road.
STOP = {
    "dead", "end", "cross", "road", "main", "to", "the", "of", "and", "st",
    "starting", "left", "right", "near", "opp", "side", "lhs", "rhs", "from",
    "1st", "2nd", "3rd", "4th", "5th", "6th", "7th", "8th", "9th", "10th",
    "11th", "12th", "13th", "14th", "15th", "roads", "layout", "nagara",
}

R_EARTH = 6_371_000.0


# ---------------------------------------------------------------- geometry

def haversine(p, q) -> float:
    """p and q are (lng, lat)."""
    (x1, y1), (x2, y2) = p, q
    dlat, dlng = math.radians(y2 - y1), math.radians(x2 - x1)
    a = (math.sin(dlat / 2) ** 2
         + math.cos(math.radians(y1)) * math.cos(math.radians(y2))
         * math.sin(dlng / 2) ** 2)
    return 2 * R_EARTH * math.asin(math.sqrt(a))


def midpoint(seg):
    a, b = seg["a"], seg["b"]
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)


def bearing(seg) -> float:
    """Undirected, 0-180. A road and the same road driven backwards match."""
    a, b = seg["a"], seg["b"]
    return math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])) % 180.0


def bearing_gap(p: float, q: float) -> float:
    d = abs(p - q) % 180.0
    return min(d, 180.0 - d)


def mean_bearing(bearings) -> float:
    """Circular mean on a 180-degree circle; a plain average is wrong near 0."""
    s = sum(math.sin(math.radians(2 * b)) for b in bearings)
    c = sum(math.cos(math.radians(2 * b)) for b in bearings)
    return (math.degrees(math.atan2(s, c)) / 2) % 180.0


# ---------------------------------------------------------------- loading

def tokens(*texts) -> set:
    out = set()
    for t in texts:
        t = re.sub(r"[^a-z0-9 ]", " ", (t or "").lower())
        out |= {w for w in t.split() if len(w) > 3 and w not in STOP}
    return out


def as_lnglat(pair):
    """Extraction writes [lat, lng]. The map wants [lng, lat]. Convert once,
    here, and reject anything outside Bengaluru rather than plotting it."""
    try:
        lat, lng = float(pair[0]), float(pair[1])
    except Exception:
        return None
    if not (12.3 <= lat <= 13.6 and 77.2 <= lng <= 77.9):
        # Some sheets print the pair the other way round.
        if 12.3 <= lng <= 13.6 and 77.2 <= lat <= 77.9:
            lat, lng = lng, lat
        else:
            return None
    return [lng, lat]


def load_sheets() -> list[dict]:
    sheets = []
    for f in sorted(TESTSET.glob("*.json")):
        doc = json.loads(f.read_text())
        for i, s in enumerate(doc.get("sheets") or []):
            if not s.get("is_road_history_sheet"):
                continue
            s["_file"] = doc.get("file")
            s["_sheet_index"] = i
            s["_job"] = s.get("job_no") or doc.get("job_from_filename")
            sheets.append(s)
    return sheets


def load_segments(sheets) -> list[dict]:
    segs = []
    for sh in sheets:
        for raw in (sh.get("segments") or []):
            a = as_lnglat(raw.get("start") or [])
            b = as_lnglat(raw.get("end") or [])
            if not a or not b:
                continue
            seg = {
                "job": sh["_job"],
                "sheet": sh,
                "n": raw.get("n"),
                "a": a, "b": b,
                "len": raw.get("length_m"),
                "frm": raw.get("from_landmark"),
                "to": raw.get("to_landmark"),
                # The sheet has a tick-box column and a free-text column.
                # "Others" is the tick box saying look at the text instead.
                "work": (raw.get("other_work")
                         if str(raw.get("work_type") or "").strip().lower()
                         in ("others", "other", "")
                         else raw.get("work_type")),
            }
            seg["mid"] = midpoint(seg)
            seg["bear"] = bearing(seg)
            seg["tok"] = tokens(seg["frm"], seg["to"])
            # Independent check: the straight line between the two recorded
            # points against the length printed on the same row. Roads curve,
            # so the ratio should be at or below 1.
            if seg["len"]:
                seg["ratio"] = round(haversine(a, b) / float(seg["len"]), 3)
                seg["len_ok"] = 0.30 <= seg["ratio"] <= 1.20
            else:
                seg["ratio"], seg["len_ok"] = None, None
            segs.append(seg)
    return segs


# ---------------------------------------------------------------- clustering

def local_xy(point, origin):
    """Metres east and north of `origin`. Bengaluru is small enough that a
    flat approximation is exact to well under a metre over a few hundred."""
    lng, lat = point
    olng, olat = origin
    return ((lng - olng) * 111_320.0 * math.cos(math.radians(olat)),
            (lat - olat) * 110_540.0)


def axis_fit(cluster_) -> None:
    """Recompute the cluster's axis and its extent along that axis."""
    ms = cluster_["members"]
    n = len(ms)
    origin = (sum(m["mid"][0] for m in ms) / n, sum(m["mid"][1] for m in ms) / n)
    theta = math.radians(mean_bearing([m["bear"] for m in ms]))
    # Unit vector along the road. Bearing is measured from north, clockwise.
    ux, uy = math.sin(theta), math.cos(theta)
    along = []
    for m in ms:
        for p in (m["a"], m["b"]):
            x, y = local_xy(p, origin)
            along.append(x * ux + y * uy)
    cluster_.update(origin=origin, ux=ux, uy=uy,
                    lo=min(along), hi=max(along),
                    bearing=math.degrees(theta) % 180.0)


def axis_offsets(cluster_, seg) -> tuple[float, float]:
    """(max perpendicular offset, gap beyond the cluster's extent) in metres."""
    perp, along = [], []
    for p in (seg["a"], seg["b"], seg["mid"]):
        x, y = local_xy(p, cluster_["origin"])
        along.append(x * cluster_["ux"] + y * cluster_["uy"])
        perp.append(abs(-x * cluster_["uy"] + y * cluster_["ux"]))
    lo, hi = min(along), max(along)
    gap = max(cluster_["lo"] - hi, lo - cluster_["hi"], 0.0)
    return max(perp), gap


def cluster(segs: list[dict]) -> list[list[dict]]:
    """Greedy, axis-anchored, longest segment first.

    Longest-first matters: a cluster seeded by a 250 m stretch has a
    trustworthy bearing, while one seeded by a 12 m stub does not.
    """
    clusters: list[dict] = []
    for seg in sorted(segs, key=lambda s: -(s.get("len") or 0)):
        best, best_score = None, None
        for c in clusters:
            if bearing_gap(seg["bear"], c["bearing"]) > BEARING_MAX_DEG:
                continue
            perp, gap = axis_offsets(c, seg)
            if perp > PERP_MAX_M or gap > GAP_MAX_M:
                continue
            score = (perp, gap)
            if best_score is None or score < best_score:
                best, best_score = c, score
        if best is None:
            c = {"members": [seg]}
            axis_fit(c)
            clusters.append(c)
            continue
        best["members"].append(seg)
        axis_fit(best)
    return [c["members"] for c in clusters]


# ---------------------------------------------------------------- naming

# The sheet's street-name cell sometimes holds the ward's street ID list
# instead of a name — "W1797,W1180,W1797,...". That is an identifier, not
# something a citizen can read, so it is never used as a road name.
ID_TOKEN = re.compile(r"^W?\d{3,5}$", re.I)


def is_id_list(value: str) -> bool:
    parts = [t.strip() for t in re.split(r"[,/;]+", value) if t.strip()]
    return bool(parts) and sum(bool(ID_TOKEN.match(t)) for t in parts) > len(parts) / 2


def scope_of(roads) -> str:
    """One line describing what is in this build, read off the build itself.

    Count wards by NUMBER and zones case-insensitively. The sheets spell the
    same place several ways - ward 150 appears as Bellandur, Bellanduru and
    Bollanduru, and a zone appears as both EAST and East - so counting the
    strings inflates the figure. This line ends up quoted in a sentence on the
    site, so it has to be right.
    """
    wards = {r["ward_no"] for r in roads if r.get("ward_no") is not None}
    if not wards:
        wards = {r["ward_name"] for r in roads if r.get("ward_name")}
    zones = {str(r["zone"]).strip().lower() for r in roads if r.get("zone")}
    if not wards:
        return "BBMP road works"
    if len(wards) == 1:
        one = next((r["ward_name"] for r in roads if r.get("ward_name")), None)
        return f"{one} ward" if one else "one ward"
    if len(zones) == 1:
        z = next(r["zone"] for r in roads if r.get("zone"))
        return f"{len(wards)} wards in {z}"
    return f"{len(wards)} wards across {len(zones)} zones"


def name_cluster(members, primary_sheets) -> tuple[str, str]:
    """A road needs a name a person can say. W0316 is not one.

    The sheet's "Street Name" describes the sheet's PRIMARY road, so it may
    only be used for the cluster that is that sheet's primary. Everywhere
    else the segments' own landmarks are the better evidence.
    """
    names = Counter()
    for m in members:
        if id(m["sheet"]) not in primary_sheets:
            continue
        sn = (m["sheet"].get("street_name") or "").strip()
        if sn and sn.lower() not in ("null", "none") and not is_id_list(sn):
            names[sn] += 1
    if names:
        return names.most_common(1)[0][0], "sheet_street_name"

    phrases = Counter()
    for m in members:
        for t in (m["frm"], m["to"]):
            t = (t or "").strip()
            if len(t) > 6 and tokens(t):
                phrases[t] += 1
    if phrases:
        return phrases.most_common(1)[0][0], "most_common_landmark"

    lm = Counter()
    for m in members:
        v = (m["sheet"].get("significant_landmark") or "").strip()
        if v:
            lm[v] += 1
    if lm:
        return lm.most_common(1)[0][0], "sheet_landmark"
    return "Unnamed stretch", "none"


def road_identity(members, primary_sheets) -> dict:
    """Decide the road key for a cluster, and say how it was decided.

    A sheet prints ONE street id, and it describes that sheet's primary road.
    17 of the 19 pilot works touch more than one road, so pushing that id onto
    every segment of the work labels secondary stretches with the wrong
    street. Only a sheet whose primary cluster THIS is may name it.
    """
    keys = Counter()
    conf = Counter()
    seen = set()
    for m in members:
        sheet = m["sheet"]
        if id(sheet) not in primary_sheets or id(sheet) in seen:
            continue
        seen.add(id(sheet))
        r = sheet.get("road") or {}
        k = r.get("road_key")
        if k:
            keys[k] += 1
            conf[r.get("road_key_confidence")] += 1

    if not keys:
        # A real case, not a failure: this is a secondary stretch of some
        # work, and BBMP never recorded a street id for it.
        return {"road_key": None, "method": "geometry",
                "confidence": "medium",
                "note": "secondary stretch — no sheet names this road"}

    top, _ = keys.most_common(1)[0]
    if len(keys) == 1:
        return {"road_key": top,
                "method": ("bbmp_street_id" if conf.get("high")
                           else "bbmp_street_id_unconfirmed"),
                "confidence": "high" if conf.get("high") else "medium",
                "note": ""}
    # Two sheets each call this their primary road and name it differently.
    # That is a genuine conflict in the source. Say so; do not pick silently.
    return {"road_key": top, "method": "conflicting_street_ids",
            "confidence": "low",
            "note": "two works name this stretch differently: "
                    + ", ".join(f"{k}x{v}" for k, v in keys.most_common())}


# ---------------------------------------------------------------- rollup

def to_int(v):
    try:
        return int(float(v))
    except Exception:
        return None


def dlp_status(sheet) -> str:
    to = sheet.get("dlp_to")
    if not to:
        return "UNKNOWN"
    return "ACTIVE" if str(to) >= TODAY else "EXPIRED"


def build_work(job: str, members: list[dict]) -> dict:
    sh = members[0]["sheet"]
    return {
        "job_number": job,
        "work_name": sh.get("work_name"),
        "work_order_no": sh.get("work_order_no"),
        "work_order_date": sh.get("work_order_date"),
        "sanctioned": to_int(sh.get("sanctioned_amount")),
        "sanctioned_year": sh.get("sanctioned_year"),
        "contractor": sh.get("contractor_name"),
        "contractor_reg_no": sh.get("contractor_reg_no"),
        "extension_days": sh.get("extension_days"),
        "dlp_from": sh.get("dlp_from"),
        "dlp_to": sh.get("dlp_to"),
        "dlp_status": dlp_status(sh),
        "ward_no": sh.get("ward_no"),
        "ward_name": sh.get("ward_name"),
        "zone": sh.get("zone"),
        "primary_street_id": (sh.get("road") or {}).get("road_key"),
        "source_file": sh.get("_file"),
        "segments_here": [
            {"n": m["n"], "len": m["len"], "a": m["a"], "b": m["b"],
             "frm": m["frm"], "to": m["to"], "work": m["work"],
             "length_check": m["len_ok"], "length_ratio": m["ratio"]}
            for m in sorted(members, key=lambda x: (x["n"] is None, x["n"]))
        ],
        "work_types": sorted({m["work"] for m in members if m["work"]}),
    }


def primary_clusters(clusters: list[list[dict]]) -> set:
    """For each sheet, the cluster holding most of its mapped length.

    That cluster is the road the sheet's printed street id actually names.
    Returns a set of (id(sheet), index of its primary cluster) pairs, stored
    as id(sheet) keyed by cluster index for cheap lookup.
    """
    best: dict[int, tuple[float, int]] = {}
    for ci, members in enumerate(clusters):
        per_sheet: dict[int, float] = defaultdict(float)
        for m in members:
            per_sheet[id(m["sheet"])] += (m.get("len") or 0) or 1
        for sid, length in per_sheet.items():
            if sid not in best or length > best[sid][0]:
                best[sid] = (length, ci)
    out = defaultdict(set)
    for sid, (_, ci) in best.items():
        out[ci].add(sid)
    return out


def build_road(idx: int, members: list[dict], primary_sheets: set,
               used_ids: set) -> dict:
    ident = road_identity(members, primary_sheets)
    name, name_method = name_cluster(members, primary_sheets)

    # A street id names one road. If two clusters claim the same id, only the
    # first keeps it; the rest are distinct stretches that must not collide.
    road_id = ident["road_key"] or f"GEO-{idx:04d}"
    if road_id in used_ids:
        road_id = f"{road_id}-{idx:04d}"
        ident = dict(ident, note=(ident["note"] + "; " if ident["note"] else "")
                     + f"street id {ident['road_key']} already used by another "
                       f"stretch — this one kept separate")
    used_ids.add(road_id)

    by_job = defaultdict(list)
    for m in members:
        by_job[m["job"]].append(m)
    works = [build_work(j, ms) for j, ms in by_job.items()]
    works.sort(key=lambda w: (w.get("work_order_date") or "9999", w["job_number"]))

    sheets = [m["sheet"] for m in members]
    ward = Counter((s.get("ward_no"), s.get("ward_name")) for s in sheets)
    (ward_no, ward_name), _ = ward.most_common(1)[0]
    zone = Counter(s.get("zone") for s in sheets if s.get("zone"))

    # Sanctioned amounts are per WORK, and a work may span several roads.
    # Attributing the whole amount to this road would overstate it, so it is
    # reported as the works' total with that caveat carried in the field name.
    amounts = [w["sanctioned"] for w in works if w["sanctioned"]]
    dates = [w["work_order_date"] for w in works if w.get("work_order_date")]
    active = [w for w in works if w["dlp_status"] == "ACTIVE"]

    return {
        "road_id": road_id,
        "name": name,
        "name_method": name_method,
        "identity": ident,
        "ward_no": ward_no,
        "ward_name": ward_name,
        "zone": zone.most_common(1)[0][0] if zone else None,
        # A segment whose two points disagree with its own printed length has
        # at least one bad coordinate, so the line between them is not where
        # the work was. It is counted and its length is kept — the page still
        # says a road of that length was worked on — but it is never drawn.
        "geometry": [{"a": m["a"], "b": m["b"], "job": m["job"], "n": m["n"]}
                     for m in members if m["len_ok"] is not False],
        "segments_not_drawn": sum(1 for m in members if m["len_ok"] is False),
        "n_segments": len(members),
        "length_m": round(sum(m["len"] or 0 for m in members), 1),
        "works": works,
        "summary": {
            "n_works": len(works),
            "sanctioned_total_of_works": sum(amounts) if amounts else None,
            "sanctioned_note": "Total sanctioned for the works that touch this "
                               "road. A work can span several roads, so this is "
                               "not this road's spend alone.",
            "first_work_date": min(dates) if dates else None,
            "last_work_date": max(dates) if dates else None,
            "contractors": sorted({w["contractor"] for w in works
                                   if w.get("contractor")}),
            "work_types": sorted({t for w in works for t in w["work_types"]}),
            "dlp_status": ("ACTIVE" if active else
                           "EXPIRED" if any(w["dlp_status"] == "EXPIRED"
                                            for w in works) else "UNKNOWN"),
            "dlp_active_until": max((w["dlp_to"] for w in active),
                                    default=None),
        },
    }


# ---------------------------------------------------------------- main

def main() -> None:
    if not TESTSET.exists():
        raise SystemExit(f"no extractions at {TESTSET} — "
                         f"run pilot/extract_testset.py first")
    sheets = load_sheets()
    segs = load_segments(sheets)
    clusters = sorted(cluster(segs),
                      key=lambda c: -len({s["job"] for s in c}))
    primary = primary_clusters(clusters)
    used_ids: set = set()
    roads = [build_road(i, m, primary.get(i, set()), used_ids)
             for i, m in enumerate(clusters)]

    dropped = sum(len(s.get("segments") or []) for s in sheets) - len(segs)
    bad_len = [s for s in segs if s["len_ok"] is False]
    multi = [r for r in roads if r["summary"]["n_works"] > 1]
    spanning = Counter()
    for r in roads:
        for w in r["works"]:
            spanning[w["job_number"]] += 1

    payload = {
        "generated": TODAY,
        "scope": scope_of(roads),
        "params": {"perp_max_m": PERP_MAX_M, "gap_max_m": GAP_MAX_M,
                   "bearing_max_deg": BEARING_MAX_DEG},
        "counts": {
            "sheets": len(sheets),
            # Works that actually landed on a road. The sheet count is higher:
            # a sheet whose segments all failed the coordinate check places no
            # work anywhere, and must not be counted as if it did.
            "works": len({w["job_number"] for r in roads for w in r["works"]}),
            "works_with_a_sheet": len({s["_job"] for s in sheets}),
            "segments_used": len(segs),
            "segments_dropped_bad_coords": dropped,
            "segments_failing_length_check": len(bad_len),
            "roads": len(roads),
            "roads_with_more_than_one_work": len(multi),
            "works_spanning_more_than_one_road":
                sum(1 for v in spanning.values() if v > 1),
        },
        "roads": roads,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=1))

    c = payload["counts"]
    print(f"sheets {c['sheets']}  works {c['works']}  segments {c['segments_used']}"
          f"  (dropped {c['segments_dropped_bad_coords']})")
    print(f"-> {c['roads']} roads, {c['roads_with_more_than_one_work']} with a history")
    print(f"   {c['works_spanning_more_than_one_road']} works span more than one road")
    if bad_len:
        print(f"   {len(bad_len)} segments fail the length check — kept, flagged")
    print(f"\nwrote {OUT}")
    print("\nroads carrying more than one work:")
    for r in multi:
        s = r["summary"]
        print(f"  {r['road_id']:<9} {r['name'][:34]:<34} "
              f"{s['n_works']} works  {r['length_m']:>6.0f} m  "
              f"{s['first_work_date']} -> {s['last_work_date']}  "
              f"[{r['identity']['method']}/{r['identity']['confidence']}]")


if __name__ == "__main__":
    main()
