#!/usr/bin/env python3
"""Future works: how long the contractor gets, for AWARDED Bengaluru tenders.

    python3 pipeline/nit_period_awarded/run_awarded.py targets   main Mac only
    python3 pipeline/nit_period_awarded/run_awarded.py run       download, read, delete; resumable
    python3 pipeline/nit_period_awarded/run_awarded.py report    counts

Same reader as pipeline/nit_period (text search of KPPP tender files, no model).
That run read tenders with NO contractor yet. Open tenders are not future works,
so this run reads the awarded ones instead.

WHICH TENDERS
-------------
  Source : data/tenders_2026-11-01.parquet (tendersir copy of KPPP, 1 Nov 2026; was 29 Oct until 10 Nov 2026)
  Awarded: awardedDate in the 6 months before the file date (1 May - 1 Nov 2026)
  Issuer : BBMP, the 5 city corporations, GBA
  Kind   : category WORKS, and one of these sectors
             road  - topic Road or Footpath, and no building/school/toilet/park/health topic
             park  - "park", "open gym", "playground" or "children's equipment"
                     in title or description. The KPPP topic "Park & Garden" is
                     NOT used: it fires on place names ("Wilson Garden",
                     "Sommanna garden"). Changed 8 Nov 2026.
             A park tag only blocks "road" when the title itself says park.
             lake  - topic Irrigation & Tank, or lake / kere / tank in title or description
  The sector is a keyword match. It is a first pass, not a checked fact.
  A tender can carry more than one sector.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "nit_period"))
import run_nit_period as nit  # noqa: E402

nit.HERE = HERE
nit.STATE = HERE / "state.json"
nit.TARGETS = HERE / "targets.json"
nit.RAW = HERE.parent / "nit_period_awarded_raw"     # ignored by git

FILE_DATE = "2026-11-01"
ISSUER = r"Bruhat Bengaluru Mahanagara Palike|City Corporation|Greater Bengaluru"
ROAD = {"Road", "Footpath"}
NOT_ROAD = {"Building", "School & Education", "Toilet", "Park & Garden", "Health & Medical"}


def topics(s):
    try:
        return set(json.loads(s)) if isinstance(s, str) and s else set()
    except ValueError:
        return set()


PARK = re.compile(r"\bpark\b|open\s*gym|play\s*ground|children'?s?\s+(?:play\s+)?equipment", re.I)


def sectors(tp: set, text: str) -> list[str]:
    out = []
    is_park = bool(PARK.search(text))
    blocks = tp & NOT_ROAD if is_park else tp & (NOT_ROAD - {"Park & Garden"})
    if tp & ROAD and not blocks:
        out.append("road")
    if is_park:
        out.append("park")
    if "Irrigation & Tank" in tp or re.search(r"\blake|\bkere\b|\btank\b", text, re.I):
        out.append("lake")
    return out


# The pilot missed 4 of 5: the Contract Data line breaks over two lines
# ("for the whole | of the Works is 6 months") or uses a colon
# ("for the whole of the Works: 9 Months from the Start Date"). Read it from
# the joined text. Failing that, the bid-capacity formula prints
# "N = Number of years prescribed for completion ... i.e. 9 months".
INTENDED_JOINED = re.compile(
    r"intended\s+completion\s+date\s+for\s+the\s+whole\s+of\s+the\s+works\s*(?:is|:|-)\s*", re.I)
BID_CAPACITY_N = re.compile(
    r"number\s+of\s+years\s+prescribed\s+for\s+completion\s+of\s+the\s+works[^.]{0,80}?i\.?\s*e\.?\s*", re.I)


def _value_after(text: str, head: re.Pattern, label: str):
    for m in head.finditer(text):
        tail = text[m.end():m.end() + 60]
        v = nit.VALUE.search(tail)
        if v and v.start() <= 25:
            n = v.group(1).lower()
            n = int(n) if n.isdigit() else nit.WORDS[n]
            if 0 < n <= 1000:
                snip = f"[{label}] " + text[m.start():m.end() + v.end()][:300]
                return v.group(0), n * nit.UNIT_DAYS[v.group(2).lower()], snip
    return None


def find_intended(lines: list[str]):
    text = re.sub(r"\s+", " ", " ".join(lines))
    return (_value_after(text, INTENDED_JOINED, "contract data")
            or _value_after(text, BID_CAPACITY_N, "bid capacity N"))


nit.find_intended = find_intended

# The contract line wins over the looser heading look-ahead: in the pilot the
# heading rule took "Three months" from an advance-loan clause.
_find = nit.find


def find_period_first(lines, head, look=25):
    if head is nit.HEAD_PERIOD:
        return find_intended(lines) or _find(lines, head, look)
    return _find(lines, head, look)


nit.find = find_period_first

# Full run: one heading read took "30 days" from a price-adjustment clause.
_usable = nit.usable_period


def usable_period(r) -> bool:
    return _usable(r) and not re.search(r"price\s+adjust", r["period"]["snippet"], re.I)


nit.usable_period = usable_period


def cmd_targets():
    import pandas as pd
    t = pd.read_parquet(nit.ROOT / f"data/tenders_{FILE_DATE}.parquet")
    awarded = pd.to_datetime(t.awardedDate, utc=True, errors="coerce")
    end = pd.Timestamp(FILE_DATE, tz="UTC")
    t = t[(awarded >= end - pd.DateOffset(months=6))
          & t.department.str.contains(ISSUER, case=False, na=False)
          & t.category.eq("WORKS")].copy()
    t["awarded"] = awarded
    rows = []
    for x in t.drop_duplicates("tenderNumber").itertuples():
        sec = sectors(topics(x.topicsJson), f"{x.title or ''} {x.description or ''}")
        if not sec:
            continue
        files = [f for f in json.loads(x.documentsJson or "[]") if f.get("uuid")]
        files = [f for f in files if "corrigendum" not in f"{f.get('documentType')} {f.get('fileName')}".lower()]
        files.sort(key=nit.rank)
        rows.append(dict(tender_number=x.tenderNumber, nit_id=int(x.nitId), title=x.title,
                         department=x.department, sectors=sec,
                         published=str(x.publishedDate)[:10], awarded=str(x.awarded)[:10],
                         files=[dict(uuid=f["uuid"], name=f.get("fileName"),
                                     type=f.get("documentType")) for f in files]))
    rows.sort(key=lambda r: r["tender_number"])
    nit.TARGETS.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    print(f"{len(rows)} tenders, {sum(len(r['files']) for r in rows)} files -> {nit.TARGETS}")


if __name__ == "__main__":
    {"targets": cmd_targets, "run": nit.cmd_run, "report": nit.cmd_report}[sys.argv[1]]()
