"""Build the tender list for road card v4: what is coming, what was awarded.

Input : data/tenders_2026-10-29.parquet  (tendersir file, 29 Oct 2026)
        ped-map/data/roads.json           (ward names on the map)
Output: ped-map/data/ward_tenders.json

Cut-off: Friday 23 Oct 2026, end of day IST.
- Only tenders published on or before the cut-off.
- "Awarded" = latest call AWARDED with an award date on or before the
  cut-off, in the 12 months before it.
- "Coming up" = latest call PUBLISHED, UNDER_EVALUATION or NO_BIDS_RECEIVED,
  published in the 6 months before the cut-off. A tender awarded AFTER the
  cut-off was still waiting on 23 Oct, so it counts here too.
- EVALUATION_COMPLETED is left out of both: KPPP rarely records the award,
  so we cannot say which side it is on.
- Other statuses are as the file says on 29 Oct. There is no older copy.

Same issuer, road and call-folding rules as build_unawarded_tenders.py.

Tenders and roads do not share a ward scheme: tenders print the 2025 city
corporation wards, roads carry the Road History ward. So a ward NUMBER never
joins them. A road is linked to a tender only when the road's ward NAME is
printed in the tender's title or place list. Method and confidence go on
every link; the card says "in an area named X", never "on this road".
"""
import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "tenders_2026-10-29.parquet"
ROADS = ROOT / "ped-map" / "data" / "roads.json"
OUT = ROOT / "ped-map" / "data" / "ward_tenders.json"

CUTOFF = pd.Timestamp("2026-10-23 23:59:59", tz="Asia/Kolkata").tz_convert("UTC")
FILE_DATE = "2026-10-29"
UPCOMING_FROM = CUTOFF - pd.DateOffset(months=6)
AWARDED_FROM = CUTOFF - pd.DateOffset(months=12)

ISSUER = r"Bruhat Bengaluru Mahanagara Palike|City Corporation|Greater Bengaluru"
ROAD_TOPICS = {"Road", "Footpath"}
NOT_ROAD_TOPICS = {"Building", "School & Education", "Toilet", "Park & Garden",
                   "Health & Medical"}
OPEN_STATUS = {"PUBLISHED", "UNDER_EVALUATION", "NO_BIDS_RECEIVED"}
STATUS_TEXT = {
    "PUBLISHED": "Open for bids",
    "UNDER_EVALUATION": "Bids in, no contractor chosen yet",
    "NO_BIDS_RECEIVED": "Nobody bid",
    "AWARDED": "Contractor chosen",
}
# Words too common in titles to name a place on their own.
STOP_NAMES = {"ward", "temple", "main", "road", "nagar", "layout"}


def topics(s):
    try:
        return set(json.loads(s)) if isinstance(s, str) and s else set()
    except ValueError:
        return set()


def places(s):
    try:
        return json.loads(s) if isinstance(s, str) and s else []
    except ValueError:
        return []


def key(name):
    """'Bellanduru' and 'Bellandur', 'Bharathi Nagara' and 'Bharathinagar'
    are the same place. Lower-case, letters only, drop a final vowel and
    the word 'ward'."""
    s = re.sub(r"\bward\b", " ", str(name).lower())
    s = re.sub(r"[^a-z]+", "", s)
    s = re.sub(r"nagara", "nagar", s)
    return re.sub(r"[aeiou]$", "", s)


def text_key(s):
    """The same folding over a whole title, word by word, so a name can be
    found as a run of whole words."""
    words = re.findall(r"[a-z]+", str(s).lower())
    return " " + " ".join(re.sub(r"[aeiou]$", "", w.replace("nagara", "nagar"))
                          for w in words) + " "


def name_pattern(name):
    """Ward name as whole words, folded like text_key."""
    words = re.findall(r"[a-z]+", re.sub(r"\bward\b", " ", name.lower()))
    words = [re.sub(r"[aeiou]$", "", w.replace("nagara", "nagar")) for w in words]
    return " " + " ".join(words) + " " if words else None


def winner(s):
    try:
        b = json.loads(s) if isinstance(s, str) and s else []
    except ValueError:
        return None
    return b[0].strip() if len(b) == 1 else None


def ist_date(col):
    d = pd.to_datetime(col, utc=True, errors="coerce").dt.tz_convert("Asia/Kolkata")
    return d.dt.strftime("%Y-%m-%d").where(d.notna(), None)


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
    latest = latest[is_road]

    awarded_by_cutoff = (latest.status.eq("AWARDED")
                         & (latest.awarded <= CUTOFF))
    awarded_after = latest.status.eq("AWARDED") & (latest.awarded > CUTOFF)
    upcoming = ((latest.status.isin(OPEN_STATUS) | awarded_after)
                & (latest.published >= UPCOMING_FROM))
    done = awarded_by_cutoff & (latest.awarded >= AWARDED_FROM)
    r = latest[upcoming | done].copy()
    r["kind"] = upcoming.reindex(r.index).map({True: "upcoming", False: "awarded"})
    # As of the cut-off, a tender awarded later was still under evaluation.
    r["status_cutoff"] = r.status.where(~awarded_after.reindex(r.index),
                                        "UNDER_EVALUATION")

    # Ward names on the map, folded. One name can sit under several numbers.
    roads = json.load(open(ROADS))["roads"]
    wards = sorted({(x["ward_no"], x["ward_name"]) for x in roads if x["ward_name"]},
                   key=lambda w: (str(w[1]), str(w[0])))
    pats = {}
    for no, nm in wards:
        p = name_pattern(nm)
        if p and p.strip() not in STOP_NAMES and len(p.strip()) >= 4:
            pats.setdefault(p, []).append(f"{no}|{nm}")

    tenders, by_ward = [], {}
    for _, x in r.iterrows():
        title = (x.title or "").strip()
        hay_title = text_key(title)
        hay_place = text_key(" ; ".join(places(x.placesJson)))
        hits = []
        for p, wks in pats.items():
            where = ("title" if p in hay_title
                     else "place_list" if p in hay_place else None)
            if where:
                hits.append((p.strip(), where, wks))
        amount = x.value if pd.notna(x.value) else x.estimatedValue
        i = len(tenders)
        tenders.append({
            "kind": x.kind,
            "status": x.status_cutoff,
            "status_plain": STATUS_TEXT[x.status_cutoff],
            "status_today": x.status,
            "value_rs": int(round(amount)) if pd.notna(amount) else None,
            "published": x.published.tz_convert("Asia/Kolkata").strftime("%Y-%m-%d"),
            "closing": ist_date(pd.Series([x.closingDate])).iloc[0],
            "awarded": (x.awarded.tz_convert("Asia/Kolkata").strftime("%Y-%m-%d")
                        if pd.notna(x.awarded) else None),
            # Only the winner is in the bidder list for awarded tenders.
            "winner": winner(x.biddersJson) if x.status == "AWARDED" else None,
            "num_calls": int(x.num_calls),
            "issuer": x.department,
            "division": x.location,
            "tender_number": x.tenderNumber,
            "title": title,
            "link": "https://tendersir.bengawalk.com/tender/" + x.slug,
            "areas": [{"name_found": h[0], "found_in": h[1]} for h in hits],
        })
        for name, where, wks in hits:
            for wk in wks:
                by_ward.setdefault(wk, []).append(i)

    out = {
        "generated": pd.Timestamp.now(tz="Asia/Kolkata").strftime("%Y-%m-%d"),
        "cutoff": "2026-10-23",
        "file_date": FILE_DATE,
        "source": "tendersir (KPPP), https://tender-sir.data.vonter.in/tenders/tenders.parquet",
        "link_method": "ward_name_in_tender_text",
        "link_confidence": "low",
        "link_note": ("Tenders print the 2025 city corporation wards; roads carry "
                      "the Road History ward. Linked only where the road's ward "
                      "name is printed in the tender. An area, not a road."),
        "counts": {
            "upcoming": int((r.kind == "upcoming").sum()),
            "awarded": int((r.kind == "awarded").sum()),
            "linked_to_a_ward": sum(1 for x in tenders if x["areas"]),
            "wards_with_a_tender": len(by_ward),
            "wards_on_map": len(wards),
        },
        "tenders": tenders,
        "by_ward": by_ward,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))

    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1e6:.1f} MB)")
    print(json.dumps(out["counts"], indent=1))
    print("awarded after cut-off, counted as coming up:",
          int((awarded_after & upcoming).sum()))


if __name__ == "__main__":
    main()
