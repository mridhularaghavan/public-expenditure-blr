"""Build the "Coming up" map layer: city road tenders with no contractor yet.

Input : data/tenders_2026-10-29.parquet              (tendersir file, 29 Oct 2026)
        data/wards_raw/opencity_GBA_369_wards.geojson (2025 wards, 5 corporations)
Output: ped-map/data/upcoming_tenders.json

Cut-off: Friday 23 Oct 2026, end of day IST.
- Only tenders published on or before the cut-off, in the 6 months before it.
- "Coming up" = latest call PUBLISHED, UNDER_EVALUATION or NO_BIDS_RECEIVED.
  A tender awarded AFTER the cut-off was still waiting on 23 Oct, so it
  counts too. EVALUATION_COMPLETED is left out: KPPP rarely records the
  award, so we cannot say.
- Other statuses are as the file says on 29 Oct. There is no older copy.

Same issuer, road and call-folding rules as build_unawarded_tenders.py.

Placing a tender on the map. A tender has no coordinates. It is placed at
the centre of a 2025 ward, found in this order:
1. corporation_ward_number_and_name (high): the issuing corporation and a
   ward number printed in the title give a ward on the 369 map, and that
   ward's name is printed in the title too.
2. corporation_ward_name (medium): no number agrees, but the name of a ward
   of the same corporation is printed in the title.
A number with no agreeing name is NOT placed: titles often print the old
BBMP ward number. Unplaced tenders are kept, with the reason.
A marker means "in this ward", never a road or a point.
"""
import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "tenders_2026-10-29.parquet"
WARDS = ROOT / "data" / "wards_raw" / "opencity_GBA_369_wards.geojson"
OUT = ROOT / "ped-map" / "data" / "upcoming_tenders.json"

CUTOFF = pd.Timestamp("2026-10-23 23:59:59", tz="Asia/Kolkata").tz_convert("UTC")
FILE_DATE = "2026-10-29"
WINDOW_START = CUTOFF - pd.DateOffset(months=6)

ISSUER = r"Bruhat Bengaluru Mahanagara Palike|City Corporation|Greater Bengaluru"
ROAD_TOPICS = {"Road", "Footpath"}
NOT_ROAD_TOPICS = {"Building", "School & Education", "Toilet", "Park & Garden",
                   "Health & Medical"}
OPEN_STATUS = {"PUBLISHED", "UNDER_EVALUATION", "NO_BIDS_RECEIVED"}
STATUS_TEXT = {
    "PUBLISHED": "Open for bids",
    "UNDER_EVALUATION": "Bids in, no contractor chosen yet",
    "NO_BIDS_RECEIVED": "Nobody bid",
}
WARD_NO_RE = re.compile(r"ward\s*(?:no)?\s*[.:\-]*\s*(\d{1,3})", re.I)
CORP_RE = re.compile(r"Bengaluru (\w+) City Corporation")


def topics(s):
    try:
        return set(json.loads(s)) if isinstance(s, str) and s else set()
    except ValueError:
        return set()


def fold(s):
    """Letters only, final vowel dropped per word: 'Varthuru' == 'Varthur'."""
    words = re.findall(r"[a-z]+", str(s).lower())
    return " " + " ".join(re.sub(r"[aeiou]$", "", w.replace("nagara", "nagar"))
                          for w in words) + " "


def skeleton(s):
    """Consonants only, no spaces, 'ward' dropped: 'Deepanjali Nagara Ward'
    and 'Deepanjalinagar' both give 'dpnjlngr'. Loose, so used only to
    confirm a ward whose number already agrees."""
    s = re.sub(r"\bward\b", " ", str(s).lower())
    return re.sub(r"[^a-z]|[aeiouy]", "", s)


def centre(geom):
    """Area-weighted centroid of the largest outer ring. Good enough for a
    marker that only says which ward."""
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    best, best_a = None, 0
    for poly in polys:
        ring = poly[0]
        a = cx = cy = 0.0
        for (x0, y0), (x1, y1) in zip(ring, ring[1:]):
            k = x0 * y1 - x1 * y0
            a += k
            cx += (x0 + x1) * k
            cy += (y0 + y1) * k
        if abs(a) > best_a:
            best_a, best = abs(a), (cx / (3 * a), cy / (3 * a))
    return round(best[1], 5), round(best[0], 5)


def load_wards():
    wards = {}
    for f in json.load(open(WARDS))["features"]:
        p = f["properties"]
        name = p["ward_name"].split(" - ", 1)[-1].strip()
        lat, lng = centre(f["geometry"])
        wards[(p["Corporation"], int(p["ward_id"]))] = {
            "corporation": p["Corporation"], "ward_no": int(p["ward_id"]),
            "ward_name": name, "assembly": p["ac"], "lat": lat, "lng": lng,
            "key": fold(name), "skel": skeleton(name)}
    return wards


def place(title, issuer, wards):
    """Return (ward keys, method, confidence, reason if unplaced)."""
    m = CORP_RE.search(issuer or "")
    if not m:
        return [], None, None, "issuer is not a 2025 city corporation"
    corp, hay, skel = m.group(1), fold(title), skeleton(title)
    nums = {int(n) for n in WARD_NO_RE.findall(title)}
    by_num = [k for n in nums if (k := (corp, n)) in wards
              and len(wards[k]["skel"]) >= 3 and wards[k]["skel"] in skel]
    if by_num:
        return by_num, "corporation_ward_number_and_name", "high", None
    by_name = [k for k, w in wards.items()
               if k[0] == corp and len(w["key"].strip()) >= 5 and w["key"] in hay]
    if by_name:
        return by_name, "corporation_ward_name", "medium", None
    if nums:
        return [], None, None, "ward number printed, but its name is not: may be an old number"
    return [], None, None, "no ward printed"


def main():
    t = pd.read_parquet(SRC)
    t = t[t.department.str.contains(ISSUER, case=False, na=False)].copy()
    t["published"] = pd.to_datetime(t.publishedDate, utc=True, errors="coerce")
    t["awarded"] = pd.to_datetime(t.awardedDate, utc=True, errors="coerce")
    t = t[t.published <= CUTOFF]

    t["base_tender"] = t.tenderNumber.str.replace(r"/CALL-?\d+$", "", regex=True)
    t["call_no"] = (t.tenderNumber.str.extract(r"/CALL-?(\d+)$")[0]
                    .fillna(1).astype(int))
    t = t.sort_values(["base_tender", "call_no", "published"])
    latest = t.groupby("base_tender").tail(1).copy()
    latest["num_calls"] = t.groupby("base_tender").size().reindex(
        latest.base_tender).values

    tp = latest.topicsJson.map(topics)
    is_road = (latest.category.eq("WORKS")
               & tp.map(lambda s: bool(s & ROAD_TOPICS))
               & ~tp.map(lambda s: bool(s & NOT_ROAD_TOPICS)))
    awarded_after = latest.status.eq("AWARDED") & (latest.awarded > CUTOFF)
    keep = (is_road
            & (latest.status.isin(OPEN_STATUS) | awarded_after)
            & (latest.published >= WINDOW_START))
    r = latest[keep].copy()
    # As of the cut-off, a tender awarded later was still under evaluation.
    r["status_cutoff"] = r.status.where(~awarded_after.reindex(r.index),
                                        "UNDER_EVALUATION")

    wards = load_wards()
    tenders, in_ward, unplaced = [], {}, {}
    for _, x in r.sort_values("published", ascending=False).iterrows():
        title = (x.title or "").strip()
        keys, method, conf, why = place(title, x.department, wards)
        amount = x.value if pd.notna(x.value) else x.estimatedValue
        closing = pd.to_datetime(x.closingDate, utc=True, errors="coerce")
        i = len(tenders)
        tenders.append({
            "status": x.status_cutoff,
            "status_plain": STATUS_TEXT[x.status_cutoff],
            "status_today": x.status,
            "value_rs": int(round(amount)) if pd.notna(amount) else None,
            "published": x.published.tz_convert("Asia/Kolkata").strftime("%Y-%m-%d"),
            "closing": (closing.tz_convert("Asia/Kolkata").strftime("%Y-%m-%d")
                        if pd.notna(closing) else None),
            "num_calls": int(x.num_calls),
            "issuer": x.department,
            "division": x.location,
            "tender_number": x.tenderNumber,
            "title": title,
            "link": "https://tendersir.bengawalk.com/tender/" + x.slug,
            "place_method": method,
            "place_confidence": conf,
            "unplaced_reason": why,
        })
        for k in keys:
            in_ward.setdefault(k, []).append(i)
        if why:
            unplaced[why] = unplaced.get(why, 0) + 1

    out_wards = []
    for k, ids in sorted(in_ward.items()):
        w = wards[k]
        out_wards.append({
            "corporation": w["corporation"], "ward_no": w["ward_no"],
            "ward_name": w["ward_name"], "assembly": w["assembly"],
            "lat": w["lat"], "lng": w["lng"], "tenders": ids,
            "value_rs": sum(tenders[i]["value_rs"] or 0 for i in ids)})

    placed = sum(1 for x in tenders if x["place_method"])
    out = {
        "generated": pd.Timestamp.now(tz="Asia/Kolkata").strftime("%Y-%m-%d"),
        "cutoff": "2026-10-23",
        "file_date": FILE_DATE,
        "window_months": 6,
        "source": "tendersir (KPPP), https://tender-sir.data.vonter.in/tenders/tenders.parquet",
        "ward_map": "OpenCity, GBA 369 wards (2025)",
        "caveat": ("A marker shows the ward the tender names, not the road. "
                   "Tenders carry no coordinates."),
        "counts": {
            "tenders": len(tenders),
            "placed": placed,
            "placed_high": sum(1 for x in tenders if x["place_confidence"] == "high"),
            "placed_medium": sum(1 for x in tenders if x["place_confidence"] == "medium"),
            "wards": len(out_wards),
            "value_rs": sum(x["value_rs"] or 0 for x in tenders),
            "unplaced": unplaced,
        },
        "wards": out_wards,
        "tenders": tenders,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))

    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1e6:.2f} MB)")
    print(json.dumps(out["counts"], indent=1))


if __name__ == "__main__":
    main()
