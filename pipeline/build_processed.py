#!/usr/bin/env python3
"""Build data/processed/: one CSV per entity, the whole city (369 wards, 28 ACs).

Widened from the 5-AC handover script (handover_5ac_2026-11-16/_scripts/,
16 Nov 2026). Same rows and rules; only the AC filter is gone.
Reads what the public site shows (data/site/) plus payments_live for bills.
No network. Run from ped-map after a site rebuild:

    python3 pipeline/build_processed.py

Every file gets a review_status column. A file over 10 MB is split into
<name>_part01.csv, _part02.csv ... (repo rule: no file over 10 MB, no LFS).
"""
import csv, glob, json, math, re, sys
from collections import defaultdict
from pathlib import Path
import pandas as pd

PM = Path(__file__).resolve().parents[1]           # ped-map
sys.path.append(str(Path(__file__).resolve().parents[1]))  # repo, for ped.config
from ped import allocation, config, crosswalk  # noqa: E402
from ped.rules import length_ok  # noqa: E402
from ped.wards import ward_key, ward_key_from_overlap  # noqa: E402
ROOT = config.DATA_DIR                              # outside the repo (payments_live); see ped/config.py
SITE = PM / "data/site"
OUT = PM / "data/processed"
OUT.mkdir(exist_ok=True)
for old in OUT.glob("*.csv"):
    old.unlink()

ACS = None   # filled from the ward map: every AC
PRIVATE_SLOTS = {"WO-11", "WO-12", "WO-13"}
NEAR_M = 300.0
MAX_BYTES = 10 * 1024 * 1024

# review_status: one plain value per row
SOURCE = "source record"            # copied from a BBMP or KPPP table, not read by AI
MAP = "public map"                  # from a published ward map
DERIVED = "derived by rule"         # worked out from other rows by a fixed rule
def review_of(ai, auto, human):
    if human: return "human reviewed"
    if ai: return "AI read, rule checked" if auto else "AI read, not checked"
    return "source record, rule checked" if auto else SOURCE

def w(name, rows, cols, status=None):
    """status: a fixed review_status for every row, or None if rows carry it."""
    if "review_status" not in cols:
        cols = cols + ["review_status"]
    if status:
        for r in rows:
            r.setdefault("review_status", status)
    def lines():
        for r in rows:
            yield {c: ("" if r.get(c) is None else r.get(c)) for c in cols}
    stem = name[:-4]
    part, size, f, wr, paths = 0, MAX_BYTES, None, None, []
    for row in lines():
        if size >= MAX_BYTES * 0.95:
            if f: f.close()
            part += 1
            p = OUT / f"{stem}_part{part:02d}.csv"
            f = open(p, "w", newline="", encoding="utf-8"); paths.append(p)
            wr = csv.DictWriter(f, fieldnames=cols, extrasaction="raise"); wr.writeheader()
        wr.writerow(row)
        size = f.tell()
    if f: f.close()
    if part == 1:
        paths[0].rename(OUT / name); paths = [OUT / name]
    elif part == 0:
        with open(OUT / name, "w", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=cols).writeheader()
        paths = [OUT / name]
    print(f"{name}: {len(rows)} rows in {len(paths)} file(s)")

def yn(b):
    return "" if b is None else ("yes" if b else "no")

# ------------------------------------------------------------- geometry
def to_xy(lon, lat):
    return (lon * 111320 * math.cos(math.radians(13.0)), lat * 110540)

def in_ring(x, y, ring):
    inside = False
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i]; x2, y2 = ring[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside

def seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = 0 if dx == dy == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)

class Shape:
    def __init__(self, mpoly):
        self.polys = [[[to_xy(*p) for p in ring] for ring in poly] for poly in mpoly]
        xs = [p[0] for poly in self.polys for ring in poly for p in ring]
        ys = [p[1] for poly in self.polys for ring in poly for p in ring]
        self.bb = (min(xs), min(ys), max(xs), max(ys))
    def dist(self, lon, lat, margin=5000):
        """0 inside, else metres to the edge (approx.). 9e9 if beyond margin of the box."""
        x, y = to_xy(lon, lat)
        bx0, by0, bx1, by1 = self.bb
        if x < bx0 - margin or x > bx1 + margin or y < by0 - margin or y > by1 + margin:
            return 9e9
        for poly in self.polys:
            hits = sum(in_ring(x, y, r) for r in poly)
            if hits % 2 == 1:
                return 0.0
        return min(seg_dist(x, y, *r[i], *r[(i + 1) % len(r)])
                   for poly in self.polys for r in poly for i in range(len(r)))

def haversine(a, b):  # (lat, lon)
    R = 6371000
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))

def centroid(mpoly):
    A = cx = cy = 0.0
    for poly in mpoly:
        ring = poly[0]
        for i in range(len(ring) - 1):
            x0, y0 = ring[i]; x1, y1 = ring[i + 1]
            c = x0 * y1 - x1 * y0
            A += c; cx += (x0 + x1) * c; cy += (y0 + y1) * c
    A /= 2
    return round(cy / (6 * A), 6), round(cx / (6 * A), 6)

def wkt(geom):
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    def ring(r): return "(" + ", ".join(f"{p[0]} {p[1]}" for p in r) + ")"
    return "MULTIPOLYGON(" + ", ".join("(" + ", ".join(ring(r) for r in poly) + ")" for poly in polys) + ")"

# ------------------------------------------------------------- wards
gj = json.load(open(ROOT / "data/wards_raw/opencity_GBA_369_wards.geojson"))
site_wards = {x["key"]: x for x in json.load(open(SITE / "wards.json"))["wards"]}
wards, shapes, ac_shapes_parts = {}, {}, defaultdict(list)
ACS = sorted({f["properties"]["ac_no"] for f in gj["features"]}, key=int)
for f in gj["features"]:
    p = f["properties"]
    key = ward_key(p["Corporation"], p["ward_id"])
    sw = site_wards[key]
    mp = f["geometry"]["coordinates"] if f["geometry"]["type"] == "MultiPolygon" else [f["geometry"]["coordinates"]]
    lat, lon = centroid(mp)
    wards[key] = {
        "ward_key": key, "corporation": p["Corporation"], "ward_no": int(p["ward_id"]),
        "ward_name": sw["name"], "ward_name_kn": sw.get("name_kn"),
        "ac_no": p["ac_no"], "ac_name": p["ac"], "zone": p.get("zone_name"),
        "area_km2": sw.get("area_km2"),
        "centroid_lat": lat, "centroid_lon": lon,
        "_wkt": wkt(f["geometry"]), "_ac_kn": p.get("ac_kn"),
    }
    shapes[key] = Shape(mp)
    ac_shapes_parts[p["ac_no"]].append(key)
assert len(wards) == 369, len(wards)
ward_ac = {k: v["ac_no"] for k, v in wards.items()}

# 01 ACs
acs = []
for a in ACS:
    ks = ac_shapes_parts[a]
    v = wards[ks[0]]
    acs.append({"ac_no": a, "ac_name": v["ac_name"], "ac_name_kn": v["_ac_kn"],
                "corporation": " | ".join(sorted({wards[k]["corporation"] for k in ks})),   # 5 ACs span two corporations
                "wards": len(ks),
                "area_km2": round(sum(wards[k]["area_km2"] for k in ks), 2),
                "ward_keys": " | ".join(sorted(ks, key=lambda k: wards[k]["ward_no"]))})
w("01_acs.csv", acs, ["ac_no", "ac_name", "ac_name_kn", "corporation", "wards", "area_km2", "ward_keys"], MAP)

wcols = ["ward_key", "corporation", "ward_no", "ward_name", "ward_name_kn", "ac_no", "ac_name",
         "zone", "area_km2", "centroid_lat", "centroid_lon"]
ward_rows = sorted(wards.values(), key=lambda r: (r["ac_no"], r["ward_no"]))
w("02_wards.csv", ward_rows, wcols, MAP)
w("03_ward_boundaries.csv", [{"ward_key": r["ward_key"], "boundary_wkt": r["_wkt"]} for r in ward_rows],
  ["ward_key", "boundary_wkt"], MAP)

# 04 old ward overlap
ov = json.load(open(PM / "data/ward_overlap.json"))
ovkey = {ward_key_from_overlap(k): k for k in ov["new_wards"]}
rows04 = []
for scheme, ws in ov["old_wards"].items():
    for n, row in ws.items():
        for part in row["parts"]:
            k = ward_key_from_overlap(part["new"])
            if k in wards:
                rows04.append({"old_scheme": scheme, "old_ward_no": n, "old_ward_name": row["ward_name"],
                               "ward_key": k, "pct_of_old_ward": part["pct_of_old"],
                               "pct_of_new_ward": part["pct_of_new"],
                               "old_ward_outside_city_pct": row.get("outside_369_pct")})
rows04.sort(key=lambda r: (r["ward_key"], r["old_scheme"], -r["pct_of_new_ward"]))
w("04_old_ward_overlap.csv", rows04, ["old_scheme", "old_ward_no", "old_ward_name", "ward_key",
                                      "pct_of_old_ward", "pct_of_new_ward", "old_ward_outside_city_pct"], DERIVED)

# ------------------------------------------------------------- works

def work_file(key):
    if "~" in key:
        j, s = key.split("~")
        return SITE / "work" / f"{j}_{s}.json"
    return SITE / "work" / f"{key}.json"

# Every work the site has a page for, including works no ward page lists
# (their old ward lies outside the 369-ward map, or they have no ward).
works = {}
for fp in sorted((SITE / "work").glob("*.json")):
    key = fp.stem.replace("_", "~")
    works[key] = json.load(open(fp))
print("works:", len(works))

# Where each work's money lands, by ward (ped/allocation.py, 11 Dec 2026). A ward lists a work
# when the work gives it rupees; "primary" = the ward holds more than half of the old ward.
CW = crosswalk.load()
AROWS = allocation.allocate(works.values(), CW)
AWW = allocation.work_ward(AROWS)
listed = defaultdict(list)  # work_key -> [(ward_key, % of old ward, primary)]
for ward_, keys_ in allocation.listed(AROWS, {k: w.get("paid_rs") or 0 for k, w in works.items()}).items():
    for k in keys_:
        d = AWW[(k, ward_)]
        listed[k].append((ward_, d["hist_overlap_pct"], d["overlap_band"] != "secondary"))

def ev(wk, t):
    return [e for e in wk["events"] if e["type"] == t]

rows05, rows06, rows07, rows10, rows11 = [], [], [], [], []
for key, wk in sorted(works.items()):
    own_acs = sorted({ward_ac[k] for k, s, m in listed[key] if m})
    t = wk.get("tender") or {}
    started = bool(ev(wk, "work_order") or ev(wk, "agreement") or ev(wk, "start"))
    chain = {
        "has_tender_link": bool(t.get("number") or t.get("tender")),
        "has_start_record": started,
        "has_paid_bill": bool(ev(wk, "bill")),
        "has_completion_date": bool(wk.get("finish")),
        "has_dlp_end_date": bool(wk.get("dlp_to")),
    }
    ow = wk.get("old_ward") or {}
    rows05.append({
        "work_key": key, "job_number": wk["job"], "sector": wk["sector"],   # "category" dropped 19 Nov 2026: older list, unverified, can disagree with sector
        "title": wk["title"], "status": wk["status"], "contractor": wk.get("contractor"),
        "contractor_name_cut_in_source": yn(wk.get("contractor_cut")),
        "paid_rs": wk.get("paid_rs"), "bills_paid": wk.get("bills"), "bills_unpaid": wk.get("unpaid_bills"),
        "completion_date": wk.get("finish"), "dlp_end_date": wk.get("dlp_to"), "dlp_source": wk.get("dlp_source"),
        "repair_period": wk.get("repair_period"), "time_allowed": wk.get("time_allowed"),
        "tender_number": t.get("number") or t.get("tender"), "tender_link_method": t.get("method"),
        "tender_link_confidence": t.get("confidence"), "tender_kppp_url": t.get("url") or t.get("kppp"),
        "old_ward_scheme": ow.get("scheme"),
        "old_ward_no": str(ow.get("number") or "").replace(".0", "") or None,
        "old_ward_name": ow.get("name"), "old_zone": ow.get("zone"),
        "lake_name": wk.get("lake"),
        "owned_by_ac": " | ".join(own_acs) or None,
        "location_level": None,  # filled after segments
        **{k: yn(v) for k, v in chain.items()},
        "has_full_story": yn(all(chain.values())),
        "missing_notes": " | ".join(f"{m['what']}: {m['why']}" for m in wk.get("missing") or []) or None,
        "key_warning": wk.get("key_warning"),
    })
    for ward_, pct_, prim_ in sorted(listed[key]):
        d = AWW[(key, ward_)]
        rows06.append({"work_key": key, "ward_key": ward_, "ac_no": ward_ac[ward_],
                       "hist_ward_id": d["hist_ward_id"],
                       "pct_of_old_ward_in_this_ward": round(pct_, 3), "overlap_band": d["overlap_band"],
                       "primary_ward_attribution": yn(prim_),
                       "attributed_rs": d["allocated_rs"], "paid_rs_full": wk.get("paid_rs")})
    for e in wk["events"]:
        s, r = e.get("source") or {}, e.get("review") or {}
        rows07.append({"work_key": key, "event": e["type"], "date": e.get("date"), "label": e.get("label"),
                       "value_rs": e.get("value"), "note": e.get("note"),
                       "source_slot": s.get("slot"), "source_document": s.get("document"),
                       "source_file": s.get("file"), "source_url": s.get("url"),
                       "method": e.get("method"), "confidence": e.get("confidence"),
                       "ai_extracted": yn(r.get("ai_extracted")), "auto_checked": yn(r.get("auto_checked")),
                       "auto_check": r.get("check"), "human_reviewed": yn(r.get("human_reviewed")),
                       "reviewed_by": r.get("by"), "reviewed_on": r.get("on"),
                       "review_status": review_of(r.get("ai_extracted"), r.get("auto_checked"), r.get("human_reviewed"))})
    for d in wk.get("documents") or []:
        if d.get("slot") in PRIVATE_SLOTS:
            continue
        # A PAN/GST/licence file can sit under another slot; its file name
        # still carries the private slot ("WB-RH--38410343-WO-12--...GST").
        if re.search(r"-WO-1[123]--", d.get("file") or ""):
            continue
        rows10.append({"work_key": key, "slot": d.get("slot"), "document_type": d.get("type"),
                       "file_name": d.get("file"), "url": d.get("url"),
                       "looks_empty": yn(d.get("looks_empty"))})
    for b in wk.get("budget_heads") or []:
        rows11.append({"work_key": key, "kind": "budget_head", "code": b.get("code"),
                       "name_official": b.get("official"), "name_plain": b.get("plain"),
                       "nagarothana_scheme": yn(b.get("nagarothana")), "review_status": SOURCE})
    prev = {}
    for o in wk.get("origin") or []:
        if not o.get("source"):          # second label from the same paper (e.g. Minister, then MLA)
            o = {**prev, "label": o.get("label")}
        prev = o
        s = o.get("source") or {}
        rows11.append({"work_key": key, "kind": "who_asked", "who_asked": o.get("label"),
                       "reference": o.get("reference"), "reason": o.get("reason"),
                       "source_slot": s.get("slot"), "source_document": s.get("document"),
                       "source_file": s.get("file"), "source_url": s.get("url"),
                       "review_status": "AI read, not checked"})

# ------------------------------------------------------------- road segments (09)
osm = json.load(open(PM / "data/osm_segment_streets.json"))
jobs_to_keys = defaultdict(list)
for key in works:
    jobs_to_keys[works[key]["job"]].append(key)
work_shapes = {key: [shapes[wd["ward"]] for wd in (works[key].get("wards") or []) if wd["ward"] in shapes]
               for key in works}
# work wards outside the 5 ACs: load their shapes too, for the "near the work's wards" check
all_shapes = {}
for f in gj["features"]:
    p = f["properties"]
    mp = f["geometry"]["coordinates"] if f["geometry"]["type"] == "MultiPolygon" else [f["geometry"]["coordinates"]]
    all_shapes[ward_key(p["Corporation"], p["ward_id"])] = mp
shape_cache = dict(shapes)
def shape_of(k):
    if k not in shape_cache:
        shape_cache[k] = Shape(all_shapes[k])
    return shape_cache[k]
ac_of_key = defaultdict(list)
for k, a in ward_ac.items():
    ac_of_key[a].append(k)

rows09, seen_seg = [], set()
for fpath in sorted(glob.glob(str(PM / "pipeline/rh_extracted_current/*.json"))):
    d = json.load(open(fpath))
    stem = d.get("job_from_filename") or Path(fpath).stem
    job = stem.split("__")[0]
    if job not in jobs_to_keys:
        continue
    for si, sh in enumerate(d.get("sheets") or [], 1):
        if not sh.get("is_road_history_sheet"):
            continue
        for sg in sh.get("segments") or []:
            a, b = sg.get("start"), sg.get("end")
            if not (a and b and len(a) == 2 and len(b) == 2 and all(isinstance(v, (int, float)) for v in a + b)):
                continue
            sig = (job, round(a[0], 6), round(a[1], 6), round(b[0], 6), round(b[1], 6))
            if sig in seen_seg:
                continue
            seen_seg.add(sig)
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            measured = haversine(a, b)
            printed = sg.get("length_m")
            ratio = round(measured / printed, 2) if printed else None
            in_city = all(12.7 < p[0] < 13.3 and 77.3 < p[1] < 77.9 for p in (a, b))
            # which twin work owns this stretch: the one whose 2025 wards lie near it
            cands = jobs_to_keys[job]
            near = {}
            for key in cands:
                ks = [wd["ward"] for wd in (works[key].get("wards") or [])]
                near[key] = min([shape_of(k).dist(mid[1], mid[0]) for k in ks] or [9e9]) <= NEAR_M if in_city else False
            owners = [k for k in cands if near[k]] or cands
            key = owners[0]
            near_ac = ward_hit = None
            if in_city:
                # Same answers as the 5-AC script, faster for 369 wards: a point
                # inside a ward is 0 m from that ward's AC; only points outside
                # every ward need edge distances, and only within NEAR_M.
                d = {k: s.dist(mid[1], mid[0], margin=NEAR_M) for k, s in shapes.items()}
                inside = [k for k, v in d.items() if v == 0]
                ward_hit = inside[0] if inside else None
                best = min(d, key=d.get)
                near_ac = ward_ac[best] if d[best] <= NEAR_M else None
            okey = f"{job}|{sg.get('n')}|{a[1]:.7f},{a[0]:.7f}|{b[1]:.7f},{b[0]:.7f}"
            hit = osm["segments"].get(okey)
            street = osm["streets"].get(hit["street"], {}) if hit else {}
            # Decide on 3 decimals, as build_roads.py does; the CSV shows 2.
            len_ok = length_ok(round(measured / printed, 3) if printed else None)
            rows09.append({
                "work_key": key, "job_number": job, "source_read": stem, "sheet_no": si,
                "segment_no_in_sheet": sg.get("n"),
                "sheet_street_id": sh.get("street_id"), "sheet_segment_no": sh.get("segment_no"),
                "sheet_street_name": sh.get("street_name"), "sheet_ward_no": sh.get("ward_no"),
                "sheet_ward_name": sh.get("ward_name"), "sheet_landmark": sh.get("significant_landmark"),
                "from_landmark": sg.get("from_landmark"), "to_landmark": sg.get("to_landmark"),
                "work_type": sg.get("work_type"), "other_work": sg.get("other_work"),
                "start_lat": a[0], "start_lon": a[1], "end_lat": b[0], "end_lon": b[1],
                "printed_length_m": printed, "measured_length_m": round(measured, 1),
                "length_ratio": ratio,
                "check_length_ok": yn(len_ok),
                "check_in_bengaluru": yn(in_city),
                "check_near_work_wards": yn(near[key]),
                "twin_job_number_resolved": yn(len(cands) > 1 and len(owners) == 1) if len(cands) > 1 else None,
                "ward_key_at_midpoint": ward_hit,
                "ac_no_within_300m": near_ac,
                "osm_street_name": street.get("osm_name"), "osm_highway": street.get("highway"),
                "osm_share_on_street": hit.get("share") if hit else None,
                "check_on_osm_street": yn(bool(hit)) if in_city else "no",
                "draw_on_map": yn(bool(len_ok) and in_city and near[key]),
                "review_status": {True: "AI read, rule checked", False: "AI read, failed rule check"}.get(len_ok, "AI read, not checked"),
            })

draw_keys = {r["work_key"] for r in rows09 if r["draw_on_map"] == "yes"}
for r in rows05:
    r["location_level"] = "segment" if r["work_key"] in draw_keys else "ward"

# ------------------------------------------------------------- bills (08)
pay = pd.read_parquet(ROOT / "data/payments_live.parquet", columns=[
    "job_number", "ward_scheme", "ward_number", "ward_name", "zone", "bill_type", "contractor_name",
    "gross_amount", "net_amount", "deduction_amount", "rtgs_number", "rtgs_date", "budget_head",
    "work_order_date", "work_description"])
# Aug-Oct 2026 bills for works already on the site, as build_site.py adds them.
AUG_OCT = PM / "pipeline/pay_aug_oct26/site_bills_aug_oct26.json"
if AUG_OCT.exists():
    extra = pd.DataFrame(json.loads(AUG_OCT.read_text()))
    pay = pd.concat([pay, extra[[c for c in pay.columns if c in extra.columns]]], ignore_index=True)
jobs = set(jobs_to_keys)
pay = pay[pay.job_number.isin(jobs)].copy()
for c in ["gross_amount", "net_amount", "deduction_amount"]:
    pay[c] = pd.to_numeric(pay[c], errors="coerce").fillna(0).round().astype("int64")
pay["paid_on"] = pd.to_datetime(pay.rtgs_date, errors="coerce").dt.strftime("%Y-%m-%d")
pay = pay.drop_duplicates(["job_number", "bill_type", "gross_amount", "paid_on", "rtgs_number"])
pay = pay.astype(object).where(pay.notna(), None)   # blank, never the text "nan"
rows08 = []
for r in pay.sort_values(["job_number", "paid_on"]).to_dict("records"):
    for key in jobs_to_keys[r["job_number"]]:
        if "~" in key and str(r["ward_scheme"]) != key.split("~")[1]:
            continue
        paid = isinstance(r["paid_on"], str)
        rows08.append({"work_key": key, "job_number": r["job_number"], "bill_type": r["bill_type"],
                       "payee": r["contractor_name"], "gross_rs": r["gross_amount"], "net_rs": r["net_amount"],
                       "deductions_rs": r["deduction_amount"], "paid": yn(paid),
                       "rtgs_date": r["paid_on"] if paid else None, "rtgs_number": r["rtgs_number"] or None,
                       "budget_head": r["budget_head"], "ward_scheme_on_bill": r["ward_scheme"],
                       "ward_no_on_bill": None if r["ward_number"] is None else str(r["ward_number"]).replace(".0", ""),
                       "ward_name_on_bill": r["ward_name"], "zone_on_bill": r["zone"],
                       "work_order_date_ifms": r["work_order_date"],
                       "work_description_on_bill": r["work_description"]})

# ------------------------------------------------------------- upcoming tenders (12)
coming = json.load(open(SITE / "coming.json"))
CORP_OF_AC = {"central", "east", "north", "south", "west"}   # all five; the 5-AC build had no West AC
rows12 = []
for corp, ts in coming["corporations"].items():
    for t in ts:
        rv = t.get("review") or {}
        base = {"tender_number": t["tender"], "title": t["title"], "sectors": " | ".join(t.get("sectors") or []),
                "issuer": t.get("issuer"), "issuer_corporation": corp, "published_date": t.get("published"),
                "awarded_date": t.get("awarded"), "contractor": t.get("contractor"), "value_rs": t.get("value_rs"),
                "completion_days": t.get("completion_days"), "completion_text": t.get("completion_text"),
                "completion_source": t.get("completion_source"), "dlp_days": t.get("dlp_days"),
                "start_date": t.get("start"), "kppp_url": t.get("kppp"),
                "tender_files_read": yn(t.get("files_read")),
                "ai_extracted": yn(rv.get("ai_extracted")), "auto_checked": yn(rv.get("auto_checked")),
                "human_reviewed": yn(rv.get("human_reviewed")),
                "review_status": review_of(rv.get("ai_extracted"), rv.get("auto_checked"), rv.get("human_reviewed"))}
        tw = [x for x in (t.get("wards") or []) if x["key"] in wards]
        if tw:
            for x in tw:
                rows12.append({**base, "place_level": "ward", "ward_key": x["key"], "ac_no": ward_ac[x["key"]],
                               "ward_share_pct": x.get("share"), "placement_method": t.get("ward_method"),
                               "placement_confidence": t.get("ward_confidence")})
        else:   # no ward placed: one corporation row (bbmp included), so every site tender appears once
            rows12.append({**base, "place_level": "corporation", "ward_key": None, "ac_no": None,
                           "ward_share_pct": None, "placement_method": None,
                           "placement_confidence": None, "why_not_placed": t.get("ward_why")})

# ------------------------------------------------------------- coverage (13)
segs_by_work = defaultdict(list)
for r in rows09:
    segs_by_work[r["work_key"]].append(r)
SECTORS = ["roads", "drains", "streetlights", "water", "parks", "lakes"]
rows13 = []
for ac in ACS:
    for sc in SECTORS + ["all"]:
        ws = [r for r in rows05 if (sc == "all" or r["sector"] == sc)]
        listed_ac = [r for r in ws if any(ward_ac[k] == ac for k, _, _ in listed[r["work_key"]])]
        owned = [r for r in listed_ac if r["owned_by_ac"] and ac in r["owned_by_ac"].split(" | ")]
        rows13.append({
            "ac_no": ac, "sector": sc, "works_listed_in_ac": len(listed_ac), "works_owned_by_ac": len(owned),
            "attributed_rs_in_ac": sum(AWW[(r["work_key"], k)]["allocated_rs"] for r in listed_ac
                                       for k, _, _ in listed[r["work_key"]] if ward_ac[k] == ac),
            "owned_with_map_line": sum(r["location_level"] == "segment" for r in owned),
            "owned_with_tender_link": sum(r["has_tender_link"] == "yes" for r in owned),
            "owned_with_completion_date": sum(r["has_completion_date"] == "yes" for r in owned),
            "owned_with_dlp_end": sum(r["has_dlp_end_date"] == "yes" for r in owned),
            "owned_with_full_story": sum(r["has_full_story"] == "yes" for r in owned),
            "upcoming_tenders_distinct": len({t["tender_number"] for t in rows12 if t["ac_no"] == ac and
                                              (sc == "all" or sc.rstrip("s") in t["sectors"] or sc in t["sectors"])}),
            "upcoming_tender_ward_placements": sum(1 for t in rows12 if t["ac_no"] == ac and
                                                   (sc == "all" or sc.rstrip("s") in t["sectors"] or sc in t["sectors"])),
            "status": "internal working figure, not in NUMBERS.md",
        })

# ------------------------------------------------------------- write
c05 = list(rows05[0].keys())
w("05_works.csv", rows05, c05, DERIVED)
w("06_work_wards.csv", sorted(rows06, key=lambda r: (r["work_key"], r["ward_key"])),
  ["work_key", "ward_key", "ac_no", "hist_ward_id", "pct_of_old_ward_in_this_ward", "overlap_band",
   "primary_ward_attribution", "attributed_rs", "paid_rs_full"], DERIVED)
w("07_work_timeline.csv", rows07, list(rows07[0].keys()))
w("08_bills.csv", rows08, list(rows08[0].keys()), SOURCE)
w("09_road_segments.csv", rows09, list(rows09[0].keys()))
w("10_documents.csv", rows10, list(rows10[0].keys()), SOURCE)
w("11_funding_and_origin.csv", rows11, ["work_key", "kind", "code", "name_official", "name_plain",
                                        "nagarothana_scheme", "who_asked", "reference", "reason", "source_slot",
                                        "source_document", "source_file", "source_url", "review_status"])
c12 = list(rows12[0].keys())
for extra in ["why_not_placed"]:
    if extra not in c12:
        c12.append(extra)
w("12_upcoming_tenders.csv", rows12, c12)
w("13_coverage.csv", rows13, list(rows13[0].keys()), DERIVED)
# 15-18: where each rupee lands (ped/allocation.py, crosswalk ped/crosswalk.py), 11 Dec 2026
for name, n in allocation.export(works.values(), CW, OUT,
                                 {k: v["ward_name"] for k, v in wards.items()}).items():
    print(f"{name}: {n} rows")
json.dump({"tenders_meta": {k: coming[k] for k in ["as_of", "checked_to", "window", "ward_method"]},
           "osm": {"timestamp": osm.get("osm_timestamp"), "rule": osm.get("rule")}},
          open(OUT / "_build_meta.json", "w"), indent=1)
print("ACs:", len(ACS), "wards:", len(wards))
