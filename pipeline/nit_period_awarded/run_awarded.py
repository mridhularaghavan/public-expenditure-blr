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


# How the period is read: ped/tender_period.py (one rule, one place; 2 Jan 2027).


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
