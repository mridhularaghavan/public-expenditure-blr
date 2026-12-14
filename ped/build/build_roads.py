#!/usr/bin/env python3
"""
Build a road-centric dataset from work-centric extractions.

    python3 ped/build/build_roads.py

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
import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402
# Moved to ped/build/ on 14 Dec 2026. Put the repo folder on the path, so
# `from ped import ...` and sibling imports work when run as a script.
_sys.path[:0] = [p for p in (str(_Path(__file__).resolve().parents[2]), str(_Path(__file__).resolve().parent)) if p not in _sys.path]

import json
import math
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from ped.rules import length_ok
from review_gate import held_jobs

ROOT = Path(__file__).resolve().parents[2]


def _path(var: str, default: Path) -> Path:
    """Same run-path override the read steps use, so a scale run cannot
    overwrite the pilot's roads.json that the live map reads."""
    import os
    v = os.environ.get(var)
    return Path(v).expanduser().resolve() if v else default


TESTSET = _path("RH_EXTRACTED", ROOT / "pipeline" / "rh_extracted_current")

# The site covers works whose job number carries FY 2022-23 to 2025-26
# ("115-23-000014": 23 = FY 2022-23). Older sheets were read during the
# pilots and stay in the extracts, but are not published. A job number with
# no readable year is not published either: its year cannot be shown.
PUBLISH_FY_CODES = {"23", "24", "25", "26"}
JOB_FY = re.compile(r"-(\d\d)-\d+$")
OUT = _path("ROADS_OUT", ROOT / "data" / "roads.json")
CONTRACTS = ROOT / "data" / "contracts.json"
WORK_ORDERS = ROOT / "data" / "work_orders.json"

# The frozen road-job list (v1, 28 Oct 2026). A Road History sheet exists for
# any work on a road segment, drains included, so a line on the map is not
# proof of road work. Each work carries its v1 status and, when it is not road
# work, a short tag the road page shows. v1 is never edited here; where the
# sheet's own work-type tick box says road, that is flagged for a hand check.
ROAD_LIST = _path("ROAD_LIST", ROOT / "data" / "lists" / "road_job_list_v1.csv")
ROAD_STATUSES = {"Road", "Mixed road package"}
SHEET_SAYS_ROAD = re.compile(r"asphalt|concre|concroto|white.?top|resurfac|^road$", re.I)
JOB_OK = re.compile(r"^\d{3}-\d{2}-\d{6}$")
NOT_ROAD_KIND = [  # first match on the bills' description wins
    (re.compile(r"name\s*board", re.I), "street name boards"),
    (re.compile(r"cctv|camera", re.I), "CCTV cameras"),
    (re.compile(r"park|playground|lake", re.I), "park or lake"),
    (re.compile(r"building|clinic|school|hall", re.I), "buildings"),
]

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

# Stretches that run along the same OpenStreetMap street, in the same ward,
# are pieces of one road. Which street each segment runs along is worked out
# by osm_match.py and stored here. Without the file, no stretch is joined.
OSM_STREETS = ROOT / "data" / "osm_segment_streets.json"
OSM_ROAD_MIN = 0.60   # share of a stretch's drawn length on that one street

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


def sheet_signature(sheet) -> tuple | None:
    """What a sheet RECORDS, as a comparable key — job plus every segment row.

    Returns None when there is nothing to compare, so a sheet with no usable
    segments is never collapsed into another one.

    Coordinates come off a scan, so two reads of the same row can disagree in
    the last digits (…759302 against …759032). Round to 6 decimal places,
    about 11 cm, so a transposed digit does not defeat the match while two
    genuinely different segments still differ.
    """
    rows = []
    for g in sheet.get("segments") or []:
        pts = []
        for end in (g.get("start"), g.get("end")):
            try:
                pts.append(tuple(round(float(v), 6) for v in (end or [])))
            except (TypeError, ValueError):
                pts.append(())
        rows.append((g.get("n"), g.get("length_m"), pts[0], pts[1]))
    if not any(r[2] and r[3] for r in rows):
        return None
    return (sheet["_job"], tuple(rows))


def better_read(a, b) -> bool:
    """True when sheet `a` is the better of two reads of the same sheet.

    The corrected extraction carries a `road` block: one street id, taken from
    Segment_No and section 3 together. The older one carries `street_id` as
    the page-1 header list, which is every street in the ward and is not
    identity. Prefer the corrected read; fall back to whichever filled more
    fields, then to the file name so a rebuild picks the same copy twice.
    """
    def rank(s):
        return (bool(s.get("road")),
                isinstance(s.get("street_id"), str),
                sum(1 for v in s.values() if v not in (None, "", [], {})),
                s.get("_src") or "")
    return rank(a) > rank(b)


def load_sheets() -> tuple[list[dict], list[tuple[dict, dict]]]:
    """Read every extraction, then drop the sheets that are the same sheet.

    Two extraction runs can read one PDF under different file names.
    pilot-P070.json and govind-155-23-000003.json are one sheet of job
    155-23-000003, read twice. Left in, that sheet's segments are placed on
    the road twice: the road's length doubles, and its landmarks get two votes
    in the road's name. Deduplicate by what the sheet says, never by its file
    name, and keep the better read of the two.

    A PDF holding several DIFFERENT sheets is not a duplicate. Their segment
    rows differ, so their signatures differ, and both survive.
    """
    sheets = []
    for f in sorted(TESTSET.glob("*.json")):
        doc = json.loads(f.read_text())
        for i, s in enumerate(doc.get("sheets") or []):
            if not s.get("is_road_history_sheet"):
                continue
            s["_file"] = doc.get("file")
            s["_src"] = f.name
            s["_sheet_index"] = i
            # The model sometimes reads a cut-short job number ("123-23").
            # Fall back to the file's own job when the sheet's is not whole.
            job = s.get("job_no") or ""
            if not re.fullmatch(r"o?\d{3}-\d{2}-\d{6}", job):
                job = (doc.get("job_from_filename") or "").split("__")[0] or job
            s["_job"] = job or None
            sheets.append(s)

    kept: list[dict] = []
    at: dict[tuple, int] = {}
    dupes: list[tuple[dict, dict]] = []
    for s in sheets:
        sig = sheet_signature(s)
        if sig is None:
            kept.append(s)
            continue
        i = at.get(sig)
        if i is None:
            at[sig] = len(kept)
            kept.append(s)
        elif better_read(s, kept[i]):
            dupes.append((kept[i], s))
            kept[i] = s
        else:
            dupes.append((s, kept[i]))
    return kept, dupes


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
                seg["len_ok"] = length_ok(seg["ratio"])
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


# The from/to columns are filled loosely. Some rows hold a chainage, some
# hold the word for where the road stops, some hold a compass direction.
# None of these tells a citizen which road they are standing on, so none may
# ever become a road's name.
GENERIC_LANDMARK = {
    "dead end", "deadend", "dead  end", "road dead end", "end of road",
    "end of the road", "road end", "end", "start", "starting", "st", "begin",
    "beginning", "main road", "mainroad", "cross road", "crossroad", "road",
    "cross", "main", "junction", "corner", "point", "left", "right", "lhs",
    "rhs", "left side", "right side", "both side", "both sides", "na", "n/a",
    "nil", "none", "null", "same", "ward boundary", "boundary",
    "east", "west", "north", "south", "intermediate", "mian", "maim",
}
CHAINAGE = re.compile(r"\bch\s*\.?\s*\d", re.I)
# "W0131", "I0161", "RIA01", "S12667". A street id is an id, never a name —
# the whole point of naming a road is to stop showing one of these.
STREET_ID_LIKE = re.compile(r"^[a-z]{0,3}[-/]?\d{2,6}$", re.I)
# "Road dead edn". The cells are typed by hand, so the generic words arrive
# misspelt. Match on the letters that survive, not on the exact string.
DEAD_END = re.compile(r"^(road\s*)?dead\s*(end|edn|and)$", re.I)
# "Near Madappa Layout" is not a name. It is a position, and the name is what
# follows it. Strip the position word and keep the landmark.
POSITION = re.compile(
    r"^(near(by)?|opp\.?|opposite|towards?|from|behind|beside|next\s+to|"
    r"in\s+front\s+of|back\s*side\s+of|infront\s+of|at|"
    r"dead\s*(end|edn)\s+(of\s+)?)\s*", re.I)
ROAD_WORD = re.compile(
    r"\b(road|roads|rd|raod|main|mains|cross|crs|street|marg|circle|"
    r"avenue|ave|link)\b", re.I)
ORDINAL = re.compile(r"\b\d+\s*(st|nd|rd|th)\b", re.I)


def landmark_candidates(text: str) -> list[str]:
    """Turn one from/to cell into the road names it may contain.

    A cell often holds the whole stretch — "Shubha Enclave 1st main to Dead
    end" — so split on "to" and judge each side on its own. Anything left
    that is a chainage, a generic word, or too short to say aloud is dropped,
    not kept as a weak candidate.
    """
    out = []
    for part in re.split(r"\s+to\s+", (text or "").strip(), flags=re.I):
        part = re.sub(r"\s+", " ", part).strip(" ,.-–—")
        part = POSITION.sub("", part).strip(" ,.-–—")
        if not part or len(part) < 4:
            continue
        if CHAINAGE.search(part) or part.lower() in GENERIC_LANDMARK:
            continue
        if DEAD_END.match(part) or STREET_ID_LIKE.match(part):
            continue
        if not re.search(r"[a-z]", part, re.I):
            continue
        out.append(part)
    return out


def landmark_score(text: str) -> int:
    """How much this phrase looks like the name of a road, not of a place.

    A road word alone is not enough: "Main road" names nothing. What sets a
    road apart is a proper name — "Teachers layout", "Pooja Garden" — and
    after that a number. So the ladder is:

        4  a road word AND a proper name   "Vinayaka layout Main road"
        3  a road word AND a number only   "1st main road"
        2  a proper name, no road word     "Likhith Condiments"
        1  a road word, nothing else       "Cross road left side"
        0  neither

    A named shop beats a bare "Main road" on purpose. It is not the road's
    name, but it does tell a citizen where they are standing, and the bare
    one tells them nothing.
    """
    has_road = bool(ROAD_WORD.search(text))
    named = bool(tokens(text))
    numbered = bool(ORDINAL.search(text))
    if has_road and named:
        return 4
    if has_road and numbered:
        return 3
    if named:
        return 2
    if has_road:
        return 1
    return 0


def rank_landmarks(members) -> list[tuple[str, int, int]]:
    """Every candidate on this road as (display text, score, votes).

    Case is not meaning: "SUBBANNA GARDEN" and "Subbanna garden" are one
    landmark written twice, and counting them apart was manufacturing ties.
    Fold case to count, then show the copy that is not shouting.
    """
    votes: Counter = Counter()
    forms: dict[str, Counter] = defaultdict(Counter)
    for m in members:
        for cell in (m["frm"], m["to"]):
            for cand in landmark_candidates(cell):
                key = cand.casefold()
                votes[key] += 1
                forms[key][cand] += 1

    # "Main road from hosa road" is the tail of "Owners Court Main road from
    # hosa road". They are one road written short and long, and counting them
    # apart let the short, less useful form win on votes. Fold the short one
    # into the long one — but only when there is exactly one longer phrase
    # containing it. Where two contain it, it is the part they share, which
    # is usually the locality, and it stands on its own.
    for short in sorted(votes, key=len):
        holders = [k for k in votes
                   if k != short and len(k) > len(short) and short in k]
        if len(holders) == 1 and votes[short]:
            # Take the votes, not the spelling: the whole point is to show
            # the fuller phrase, so the short form must not win the display.
            votes[holders[0]] += votes[short]
            votes[short] = 0
    votes = Counter({k: v for k, v in votes.items() if v})

    ranked = []
    for key, n in votes.items():
        # Prefer a mixed-case spelling over an all-caps one, then the most
        # common spelling, then alphabetical, so a rebuild is reproducible.
        display = sorted(forms[key].items(),
                         key=lambda kv: (kv[0].isupper(), -kv[1], kv[0]))[0][0]
        ranked.append((display, landmark_score(display), n))
    ranked.sort(key=lambda r: (-r[1], -r[2], r[0].casefold()))
    return ranked


def name_cluster(members, primary_sheets) -> tuple[str, str, str, list[str]]:
    """A road needs a name a person can say. W0316 is not one.

    Returns the name, how it was chosen, how much to trust it, and the names
    it beat where it did not really beat them.

    The sheet's "Street Name" describes the sheet's PRIMARY road, so it may
    only be used for the cluster that is that sheet's primary. Everywhere
    else the segments' own landmarks are the evidence — but a landmark names
    a POINT, not a road, so it is ranked on how road-like it is before it is
    counted. Where the top two cannot be separated, that is reported as a tie
    rather than settled by whichever was read first.
    """
    names = Counter()
    for m in members:
        if id(m["sheet"]) not in primary_sheets:
            continue
        sn = (m["sheet"].get("street_name") or "").strip()
        if sn and sn.lower() not in ("null", "none") and not is_id_list(sn):
            names[sn] += 1
    if names:
        return names.most_common(1)[0][0], "sheet_street_name", "high", []

    ranked = rank_landmarks(members)
    if ranked:
        top = ranked[0]
        tied = [r[0] for r in ranked if (r[1], r[2]) == (top[1], top[2])]
        if len(tied) > 1:
            return top[0], "landmark_tied", "low", tied[1:]
        return top[0], "landmark", "medium", []

    lm = Counter()
    for m in members:
        v = (m["sheet"].get("significant_landmark") or "").strip()
        if v:
            lm[v] += 1
    if lm:
        return lm.most_common(1)[0][0], "sheet_landmark", "low", []
    return "Unnamed stretch", "none", "none", []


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


# ---------------------------------------------------------------- OSM join

def osm_join(clusters: list[list[dict]]) -> tuple[list[list[dict]], dict, dict]:
    """Join stretches that run along the same OSM street in the same ward.

    Returns the new clusters, a join record per joined cluster index, and
    counts. A stretch joins only when most of its drawn length sits on one
    street. A group is left apart when two of its stretches carry different
    BBMP street ids: the source says they are different roads, and the source
    wins over OSM.
    """
    if not OSM_STREETS.exists():
        return clusters, {}, {"osm_file": "missing — no stretch joined"}
    osm = json.loads(OSM_STREETS.read_text())
    from osm_match import seg_key            # same key the matcher wrote
    primary = primary_clusters(clusters)

    groups: dict[tuple, list[int]] = defaultdict(list)
    for ci, members in enumerate(clusters):
        drawn = [m for m in members if m["len_ok"] is not False]
        if not drawn:
            continue
        on = Counter()
        for m in drawn:
            hit = osm["segments"].get(seg_key(m))
            if hit:
                on[hit["street"]] += m.get("len") or haversine(m["a"], m["b"])
        if not on:
            continue
        street, length = on.most_common(1)[0]
        total = sum((m.get("len") or haversine(m["a"], m["b"])) for m in drawn)
        if length < OSM_ROAD_MIN * total:
            continue
        ward = Counter(m["sheet"].get("ward_no") for m in members).most_common(1)[0][0]
        groups[(street, ward)].append(ci)

    joined_into: dict[int, int] = {}
    records: dict[int, dict] = {}
    kept_apart = 0
    for (street, ward), cis in groups.items():
        if len(cis) < 2:
            continue
        ids = {road_identity(clusters[ci], primary.get(ci, set()))["road_key"]
               for ci in cis} - {None}
        if len(ids) > 1:
            kept_apart += 1
            continue
        head = cis[0]
        for ci in cis[1:]:
            joined_into[ci] = head
        info = osm["streets"].get(street, {})
        records[head] = {"method": "osm_street", "confidence": "medium",
                         "stretches": len(cis),
                         "osm_street": street, "osm_name": info.get("osm_name") or None,
                         "osm_timestamp": osm.get("osm_timestamp"),
                         "note": f"{len(cis)} stretches run along the same OSM street "
                                 f"in this ward. OSM joins them; it does not name them."}

    out, new_index = [], {}
    for ci, members in enumerate(clusters):
        if ci in joined_into:
            continue
        new_index[ci] = len(out)
        out.append(list(members))
    for ci, head in joined_into.items():
        out[new_index[head]].extend(clusters[ci])
    rec = {new_index[h]: r for h, r in records.items()}
    counts = {"osm_timestamp": osm.get("osm_timestamp"),
              "stretches_before": len(clusters),
              "stretches_joined": len(joined_into) + len(records),
              "roads_made_by_joining": len(records),
              "groups_kept_apart_conflicting_street_ids": kept_apart}
    return out, rec, counts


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


def _load_tenders() -> dict:
    """Tender per job. contracts.json first; work_orders.json (WO-7 letters,
    WO-4 text, name matches) only where contracts.json has none. Low confidence
    work-order tenders are kept out: a printed indent that KPPP does not hold
    is not a tender we can show."""
    out = {}
    if WORK_ORDERS.exists():
        rank = {"high": 0, "medium": 1}
        for job, v in json.loads(WORK_ORDERS.read_text())["jobs"].items():
            ts = [t for t in v.get("tenders") or [] if t.get("confidence") in rank]
            if ts:
                t = min(ts, key=lambda t: rank[t["confidence"]])
                out[job] = {"indent": t.get("indent"), "tender_number": t.get("tender_number"),
                            "title": t.get("title"), "published": t.get("published"),
                            "estimated_value": t.get("estimated_value"), "status": t.get("status"),
                            "method": "work_orders.json: " + ", ".join(t.get("methods") or []),
                            "confidence": t["confidence"], "source": "work_orders"}
    if CONTRACTS.exists():
        for job, c in json.loads(CONTRACTS.read_text())["contracts"].items():
            if c.get("tender"):
                out[job] = {**c["tender"], "source": "contracts"}
    return out


TENDERS = _load_tenders()


def _load_road_list() -> dict:
    if not ROAD_LIST.exists():
        print(f"   no road-job list at {ROAD_LIST}: works carry no road_list status")
        return {}
    import csv
    with ROAD_LIST.open(newline="") as f:
        return {r["job_number"]: r for r in csv.DictReader(f)}


ROAD_LIST_ROWS = _load_road_list()


def road_list_of(job: str, work_types: list) -> dict | None:
    """The work's v1 status and the tag the page shows when it is not road work."""
    if not ROAD_LIST_ROWS:
        return None
    row = ROAD_LIST_ROWS.get(job)
    status = row["status"] if row else "Not on the list"
    tag = None
    if status == "Non-road":
        cats = (row.get("reason") or "").split(";")[0]
        if "drain" in cats or "water_waste" in cats:
            tag = "Drain work along this road"
        else:
            desc = row.get("descriptions") or ""
            kind = next((k for rx, k in NOT_ROAD_KIND if rx.search(desc)), None)
            tag = "Not road work" + (f": {kind}" if kind else "")
    elif status == "Unclear":
        tag = "Work type not clear from the bills"
    elif status == "Not on the list":
        tag = "No paid bill found for 2022–26"
    return {
        "status": status,
        "tag": tag,
        "method": "road_job_list_v1",
        # The sheet's tick box says road work, but v1 does not. Not overridden.
        "sheet_says_road": status not in ROAD_STATUSES
                           and any(SHEET_SAYS_ROAD.search(str(t).strip()) for t in work_types),
        # Read off the sheet as e.g. "o048-23-000005" or "078-23-0000".
        "job_number_ok": bool(JOB_OK.match(job)),
    }


def build_work(job: str, members: list[dict]) -> dict:
    sh = members[0]["sheet"]
    work_types = sorted({m["work"] for m in members if m["work"]})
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
        "tender": TENDERS.get(job),
        "source_file": sh.get("_file"),
        "segments_here": [
            {"n": m["n"], "len": m["len"], "a": m["a"], "b": m["b"],
             "frm": m["frm"], "to": m["to"], "work": m["work"],
             "length_check": m["len_ok"], "length_ratio": m["ratio"]}
            for m in sorted(members, key=lambda x: (x["n"] is None, x["n"]))
        ],
        "work_types": work_types,
        "road_list": road_list_of(job, work_types),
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
               used_ids: set, join: dict | None = None) -> dict:
    ident = road_identity(members, primary_sheets)
    name, name_method, name_conf, name_alts = name_cluster(
        members, primary_sheets)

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
        # How much to trust the name, and — where the name was a coin toss
        # between landmarks that cannot be separated — what it was tossed
        # against. A guess is never shown as a fact.
        "name_confidence": name_conf,
        "name_alternatives": name_alts,
        "identity": ident,
        # Set when several stretches were joined into this road because they
        # run along one OSM street. Absent means the road is one stretch.
        "join": join,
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
    sheets, dupes = load_sheets()
    in_fy = lambda s: (m := JOB_FY.search(str(s["_job"] or ""))) and m.group(1) in PUBLISH_FY_CODES
    out_of_scope = [s for s in sheets if not in_fy(s)]
    sheets = [s for s in sheets if in_fy(s)]
    # Jobs marked "Has an issue" on the review page are not published.
    # Dropped before clustering, so road names and totals never see them.
    held = held_jobs()
    held_sheets = [s for s in sheets if s["_job"] in held]
    sheets = [s for s in sheets if s["_job"] not in held]
    segs = load_segments(sheets)
    clusters, joins, join_counts = osm_join(cluster(segs))
    order = sorted(range(len(clusters)), key=lambda i: -len({s["job"] for s in clusters[i]}))
    joins = {order.index(i): r for i, r in joins.items()}
    clusters = [clusters[i] for i in order]
    primary = primary_clusters(clusters)
    used_ids: set = set()
    roads = [build_road(i, m, primary.get(i, set()), used_ids, joins.get(i))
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
            # Sheets read twice under two file names, and dropped. Not a
            # data loss: the better read of each pair is kept.
            "sheets_dropped_as_duplicates": len(dupes),
            # Read, kept in the extracts, but outside FY 2022-23 to 2025-26.
            "sheets_outside_fy_scope": len(out_of_scope),
            "works_outside_fy_scope": len({s["_job"] for s in out_of_scope}),
            # Marked "Has an issue" on the internal review page. Held back.
            "works_held_back_by_review": len({s["_job"] for s in held_sheets}),
            # Works that actually landed on a road. The sheet count is higher:
            # a sheet whose segments all failed the coordinate check places no
            # work anywhere, and must not be counted as if it did.
            "works": len({w["job_number"] for r in roads for w in r["works"]}),
            "works_with_a_sheet": len({s["_job"] for s in sheets}),
            # Works by their status on the frozen road-job list (v1). Only
            # Road and Mixed are road work; the rest are drawn but tagged.
            "works_by_road_list": dict(Counter(
                (w.get("road_list") or {}).get("status", "unknown")
                for w in {w["job_number"]: w for r in roads for w in r["works"]}.values())),
            "works_sheet_says_road_list_does_not": len({
                w["job_number"] for r in roads for w in r["works"]
                if (w.get("road_list") or {}).get("sheet_says_road")}),
            "segments_used": len(segs),
            "segments_dropped_bad_coords": dropped,
            "segments_failing_length_check": len(bad_len),
            "roads": len(roads),
            "roads_with_more_than_one_work": len(multi),
            "works_spanning_more_than_one_road":
                sum(1 for v in spanning.values() if v > 1),
        },
        "osm_join": join_counts,
        "roads": roads,
    }
    # Refuse to shrink the map. The Road History extracts are not the same on
    # every machine; a rebuild where fewer sheets live silently drops works.
    # On 20 Oct a rebuild on the second machine would have cut 883 works to 124.
    # Set ROADS_ALLOW_SHRINK=1 when a drop is intended.
    if OUT.exists() and not os.environ.get("ROADS_ALLOW_SHRINK"):
        try:
            before = json.loads(OUT.read_text())["counts"]["works"]
        except (ValueError, KeyError, TypeError):
            before = 0
        after = payload["counts"]["works"]
        if before and after < 0.9 * before:
            sys.exit(f"refusing to write {OUT}: works would fall from {before} "
                     f"to {after}. Are the Road History extracts on this machine "
                     f"complete? Set ROADS_ALLOW_SHRINK=1 to write anyway.")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    # Compact: at 552 works the indented file passes the 10 MB per-file limit.
    OUT.write_text(json.dumps(payload, separators=(",", ":")))

    c = payload["counts"]
    print(f"sheets {c['sheets']}  works {c['works']}  segments {c['segments_used']}"
          f"  (dropped {c['segments_dropped_bad_coords']})")
    if dupes:
        print(f"   {len(dupes)} sheets were the same sheet read twice — dropped:")
        for drop, keep in dupes:
            print(f"     {drop.get('_src')} (job {drop.get('_job')}) "
                  f"-> kept {keep.get('_src')}")
    print(f"-> {c['roads']} roads, {c['roads_with_more_than_one_work']} with a history")
    print(f"   {c['works_spanning_more_than_one_road']} works span more than one road")
    print(f"   OSM join: {join_counts}")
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
