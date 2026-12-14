"""Build the "Tendered, not yet awarded" list of city road tenders.

Input : data/tenders_2026-10-19.parquet  (tendersir daily file, 19 Oct 2026)
Output: ped-map/out/tendered_not_awarded.csv

Rules
- Issuer: BBMP, the 5 city corporations, GBA, GBDA.
- Road scope: WORKS tenders tagged Road or Footpath. Drop any also tagged
  Building / School / Toilet / Park / Health (not V1 road works).
- One row per tender: calls (/CALL-2, /CALL-3) are folded into one. Only the
  latest call counts. If the latest call was awarded, the tender is out.
- "Not yet awarded" = latest call is PUBLISHED, UNDER_EVALUATION or
  NO_BIDS_RECEIVED. EVALUATION_COMPLETED is left out: KPPP rarely records the
  award, so we cannot say.
- Recent only: latest call published in the last 6 months. Older statuses go
  stale (some say Under Evaluation since 2009).
- Wards are copied as printed. The tender does not say which ward scheme.
  Titles often print both old and new numbers, so ward_scheme = "unresolved".
"""
import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402
# Moved to ped/build/ on 14 Dec 2026. Put the repo folder on the path, so
# `from ped import ...` and sibling imports work when run as a script.
_sys.path[:0] = [p for p in (str(_Path(__file__).resolve().parents[2]), str(_Path(__file__).resolve().parent)) if p not in _sys.path]
import json
import re

import pandas as pd

from ped import config

ROOT = config.DATA_DIR
SRC = ROOT / "data" / "tenders_2026-10-19.parquet"
OUT = config.REPO / "out" / "tendered_not_awarded.csv"

AS_OF = pd.Timestamp("2026-10-19", tz="UTC")
WINDOW_START = AS_OF - pd.DateOffset(months=6)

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
NEW_WARD_RE = re.compile(r"new\s*ward\s*(?:no\.?\s*)?(\d{1,3})", re.I)


def topics(s):
    try:
        return set(json.loads(s)) if isinstance(s, str) and s else set()
    except ValueError:
        return set()


def wards(s):
    try:
        places = json.loads(s) if isinstance(s, str) and s else []
    except ValueError:
        return []
    return sorted({int(m.group(1)) for p in places
                   if (m := re.fullmatch(r"Ward (\d+)", p))})


def main():
    t = pd.read_parquet(SRC)
    t = t[t.department.str.contains(ISSUER, case=False, na=False)].copy()
    t["published"] = pd.to_datetime(t.publishedDate, utc=True, errors="coerce")

    # Fold calls: BCCC/2025-26/BD/WORK_INDENT106/CALL-2 -> .../WORK_INDENT106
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
    keep = (is_road
            & latest.status.isin(OPEN_STATUS)
            & (latest.published >= WINDOW_START))
    r = latest[keep].copy()

    amount = r.value.fillna(r.estimatedValue)
    out = pd.DataFrame({
        "issuer": r.department,
        "division": r.location,
        "wards_as_printed": r.placesJson.map(wards).map(
            lambda w: ", ".join(map(str, w))),
        "new_ward_in_title": r.title.map(
            lambda s: ", ".join(sorted(set(NEW_WARD_RE.findall(s or ""))))),
        "ward_scheme": "unresolved",
        "status": r.status,
        "status_plain": r.status.map(STATUS_TEXT),
        "tender_value_rs": amount.round().astype("Int64"),
        "published_date": r.published.dt.tz_convert("Asia/Kolkata").dt.date,
        "closing_date": pd.to_datetime(r.closingDate, errors="coerce",
                                       utc=True).dt.tz_convert("Asia/Kolkata").dt.date,
        "num_calls": r.num_calls,
        "num_bidders": r.numBidders,
        "tender_number": r.tenderNumber,
        "title": r.title.str.strip(),
        "topics": r.topicsJson.map(lambda s: ", ".join(sorted(topics(s)))),
        "link": "https://tendersir.bengawalk.com/tender/" + r.slug,
        "method": "kppp_status_latest_call+topic_filter",
        "as_of": AS_OF.date(),
    }).sort_values(["issuer", "division", "published_date"])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT, index=False)

    print(f"wrote {len(out)} tenders -> {OUT.relative_to(config.REPO)}")
    print(out.groupby(["issuer", "status_plain"]).size().unstack(fill_value=0))
    print("total value, Rs crore:", round(out.tender_value_rs.sum() / 1e7, 1))
    print("with a ward:", (out.wards_as_printed != "").sum())


if __name__ == "__main__":
    main()
