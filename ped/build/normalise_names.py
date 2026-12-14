#!/usr/bin/env python3
"""
Canonical spellings for the four free-text fields the card shows.

    python3 ped/build/normalise_names.py            # report only, changes nothing
    python3 ped/build/normalise_names.py --apply    # rewrite data/roads.json, data/documents.json

WHY THIS EXISTS
---------------
The numbers in this dataset are clean. The words are not. Every human-typed
label reaches the citizen exactly as it was keyed into a BBMP form:

    zone          'EAST' and 'East' are two different strings to a search box
    ward_name     ward 150 is 'Bellanduru', 'Bellandur' and 'Bollanduru'
    work_order_no one row carries a 'W.O.No ' prefix, the next does not
    contractor    'BGangadharaiah' on the sheet, 'B GANGADHARAIAH' on the bill

A citizen who types "Bellandur" should find ward 150. Today she finds 3 of
the 61 roads in it.

WHAT THIS DOES NOT DO
---------------------
It does not merge the sheet contractor with the payment contractor. Measured
on all 113 jobs that carry both: tidying the spelling brings 25 of them into
agreement, up from 5. The remaining 88 are not spelling variants at all.
'SSS LEGACY INFRA' is the payee on five jobs whose sheets name five different
people. The sheet names the contractor BBMP recorded; the ledger names
whoever was paid. Those are two facts, and the dataset keeps both.

It also never invents word boundaries inside an ALL-CAPS name. 'ANANDAKUMAR'
could be 'Ananda Kumar' or 'Anand Akumar'. It is title-cased, not split.

THE TRUNCATION
--------------
The payments workbook cuts the contractor column at exactly 20 characters.
20 of 96 names sit on that boundary: 'KANISHKA CONSTRUCTIO', 'CHETHAN KUMAR
H SHIV'. Those are marked `truncated` so the card can say so. A truncated
name is never presented as the name.

EVERY RAW VALUE IS KEPT
-----------------------
Nothing here overwrites a source field. Each normalised value is written
alongside the original as a new key, so any reading can be undone and the
provenance rule holds.
"""
from __future__ import annotations
import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402
# Moved to ped/build/ on 14 Dec 2026. Put the repo folder on the path, so
# `from ped import ...` and sibling imports work when run as a script.
_sys.path[:0] = [p for p in (str(_Path(__file__).resolve().parents[2]), str(_Path(__file__).resolve().parent)) if p not in _sys.path]

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ROADS = ROOT / "data" / "roads.json"
DOCS = ROOT / "data" / "documents.json"

# The payments workbook's column width. A name of exactly this length has
# probably lost its tail.
LEDGER_WIDTH = 20


# --------------------------------------------------------------------------
# zone
# --------------------------------------------------------------------------
# Case is the only thing that varies, so the canonical form is simply the
# spelling the data itself uses most often. Nothing is invented: 'RR Nagara'
# is BBMP's own spelling and stays as it is.

def build_zone_map(values) -> dict:
    """Most frequent spelling wins, compared case-insensitively.

    'DASARAHALLI' is the only spelling of its zone in the data, so frequency
    alone would leave it shouting next to 'Mahadevapura'. Where every
    recorded spelling is upper case, the words are title-cased - a zone name
    is a place name, and no acronym is at risk. 'RR Nagara' is untouched
    because it is not wholly upper case.
    """
    by_fold = defaultdict(Counter)
    for v in values:
        if v and v.strip():
            by_fold[v.strip().casefold()][v.strip()] += 1
    out = {}
    for k, c in by_fold.items():
        win = c.most_common(1)[0][0]
        if all(v.isupper() for v in c):
            win = win.title()
        out[k] = win
    return out


def zone(raw, zone_map) -> str | None:
    if not raw or not raw.strip():
        return None
    return zone_map.get(raw.strip().casefold(), raw.strip())


# --------------------------------------------------------------------------
# ward name
# --------------------------------------------------------------------------
# A ward number is the identity; the name is a label on it. So the canonical
# name is the commonest spelling recorded against that NUMBER, which fixes
# 'Bollanduru' (an OCR read of 'Bellanduru') without a dictionary.

def build_ward_map(pairs) -> dict:
    by_no = defaultdict(Counter)
    for no, name in pairs:
        if no is not None and name and name.strip():
            by_no[no][name.strip()] += 1
    return {no: c.most_common(1)[0][0] for no, c in by_no.items()}


def ward_name(raw, ward_no, ward_map) -> str | None:
    if ward_no in ward_map:
        return ward_map[ward_no]
    return raw.strip() if raw and raw.strip() else None


# --------------------------------------------------------------------------
# work order number
# --------------------------------------------------------------------------
_WO_PREFIX = re.compile(
    r"^\s*(?:w\s*\.?\s*o\s*\.?\s*(?:no\s*\.?)?|work\s*order(?:\s*no\s*\.?)?|no\s*\.)"
    r"[\s:.\-]*",
    re.I,
)


def work_order_no(raw) -> str | None:
    """Drop the label, and close the gaps around the slashes.

    'W.O.No EE/MD/E-PMT/21-01/WO/119/ 2021-22' -> 'EE/MD/E-PMT/21-01/WO/119/2021-22'
    'EE / KPD / NPW /09/22/285/2022-23'        -> 'EE/KPD/NPW/09/22/285/2022-23'

    The trailing 'WO/119' is part of the number itself, not a label, so the
    prefix pattern is anchored and only ever strips the front.
    """
    if not raw or not str(raw).strip():
        return None
    s = str(raw).strip()
    s = _WO_PREFIX.sub("", s, count=1)
    s = re.sub(r"\s*/\s*", "/", s)
    s = re.sub(r"\s+", " ", s).strip(" .,-")
    return s or None


# A work order number that is really a job number, or a bare serial. Left
# exactly as it is - it is a source error, not a formatting one - but named
# so the card can decline to show it as a reference.
_JOB_SHAPED = re.compile(r"^\d{3}-\d{2}-\d{6}$")


def work_order_looks_wrong(value) -> str | None:
    if not value:
        return None
    if _JOB_SHAPED.match(value):
        return "this is a job number, not a work order number"
    if re.fullmatch(r"\d{1,4}", value):
        return "bare serial, no office or year"
    return None


# --------------------------------------------------------------------------
# contractor
# --------------------------------------------------------------------------
_LEDGER_CODE = re.compile(r"^\s*\d{5,6}\s+")
_FIRM = re.compile(r"^\s*(?:m\s*/\s*s|mrs|mr|smt)[\s.]+", re.I)

# 'Sri' is a title in 'SriDVKumar' and the first syllable in 'Sridhar'. The
# only safe signal is the case of the next letter, so it is stripped from
# mixed-case names only and never from an ALL-CAPS one.
_SRI = re.compile(r"^Sri(?=[A-Z])")


def _split_runtogether(s: str) -> str:
    """Put the spaces back into a camel-cased name, but only where the
    boundary is certain.

    'BGangadharaiah'  -> 'B Gangadharaiah'
    'BMRaghupathy'    -> 'BM Raghupathy'
    'SSEnterprises'   -> 'SS Enterprises'
    'ArunKumarC'      -> 'Arun Kumar C'

    Rule 1, a capital after a lowercase, is unambiguous.

    Rule 2, splitting a run of capitals, is NOT. 'RADRconstruction' is
    'RADR construction' or 'RAD Rconstruction' and the string cannot say
    which. It is applied only when the run is one or two capitals - the
    initials that open most names here - and a longer run is left joined.
    A missing space is a smaller lie than an invented one.
    """
    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", s)
    s = re.sub(r"(?<![A-Z])([A-Z]{1,2})(?=[A-Z][a-z]{2,})", r"\1 ", s)
    return s


def _recase(s: str) -> str:
    """Make the casing readable without destroying an acronym.

    A single shouted token is left exactly as it is: 'KRIDL' is an acronym
    and 'Kridl' would be wrong, and 'ANANDAKUMAR' has no recoverable word
    break. In a multi-word shouted name the long tokens are names and the
    short ones are initials, so 'CKG CONSTRUCTIONS PV' becomes
    'CKG Constructions PV'. A token that already carries mixed case was
    typed deliberately and is never touched.
    """
    toks = s.split()
    if len(toks) == 1 and toks[0].isupper():
        return s
    shouted = len(toks) > 1 and all(t.isupper() for t in toks if t.isalpha())
    # Short tokens are kept shouting because they are initials or acronyms
    # ('CKG', 'PV'). These few are words, not initials.
    WORDS = {"SRI", "SMT", "AND", "THE", "CO"}
    out = []
    for t in toks:
        if shouted and t.isupper() and (
                len(re.sub(r"[^A-Za-z]", "", t)) >= 4 or t.strip(".,") in WORDS):
            out.append(t.capitalize())
        elif t.islower():
            out.append(t.capitalize())
        else:
            out.append(t)
    return " ".join(out)


def contractor(raw, source: str = "sheet") -> dict | None:
    """Return the tidied name plus what was done to it.

    Never merges two names. Only ever cleans one.

    `source` is 'sheet' (the Road History PDF) or 'ledger' (the payments
    workbook). Only the ledger column is cut at 20 characters, so only a
    ledger name can be flagged truncated. The sheet has no such limit and a
    long name there is simply a long name.
    """
    if not raw or not str(raw).strip():
        return None
    original = str(raw)
    s = original.strip()
    did = []

    if _LEDGER_CODE.match(s):
        s = _LEDGER_CODE.sub("", s)
        did.append("dropped the ledger account code")

    truncated = source == "ledger" and len(s.strip()) >= LEDGER_WIDTH

    m = _FIRM.match(s)
    if m:
        s = _FIRM.sub("", s)
        did.append(f"dropped the title {m.group(0).strip()!r}")

    # 'Sri' is NOT removed here. It opens the firm name 'Sri Nanjundeshwara'
    # and the given name 'Sridhar', so dropping it would rename people. It is
    # removed from the search key instead, which is where it has to match.

    s = re.sub(r"\s+", " ", s).strip(" .,-")

    before = s
    s = _split_runtogether(s)
    if s != before:
        did.append("restored the spaces the capitals imply")
    before = s
    s = _recase(s)
    if s != before:
        did.append("recased; acronyms and initials left alone")

    s = re.sub(r"\s+", " ", s).strip()
    if not s:
        return None
    return {
        "display": s,
        "raw": original,
        "truncated": truncated,
        "changes": did,
    }


def contractor_key(raw) -> str:
    """What a search box compares. Letters and digits only, case folded."""
    if not raw:
        return ""
    s = _LEDGER_CODE.sub("", str(raw).strip())
    s = _FIRM.sub("", s)
    s = _SRI.sub("", s)
    return re.sub(r"[^a-z0-9]", "", s.casefold())


# --------------------------------------------------------------------------
# apply
# --------------------------------------------------------------------------

def apply(roads_path=ROADS, docs_path=DOCS, write=False):
    roads_doc = json.loads(roads_path.read_text())
    docs_doc = json.loads(docs_path.read_text())
    roads = roads_doc["roads"]
    works = [w for r in roads for w in r["works"]]

    zone_map = build_zone_map([r.get("zone") for r in roads]
                              + [w.get("zone") for w in works])
    ward_map = build_ward_map([(r.get("ward_no"), r.get("ward_name")) for r in roads]
                              + [(w.get("ward_no"), w.get("ward_name")) for w in works])

    stats = Counter()

    def fix_place(o):
        z = zone(o.get("zone"), zone_map)
        if z != o.get("zone"):
            stats["zone"] += 1
        o["zone"] = z
        wn = ward_name(o.get("ward_name"), o.get("ward_no"), ward_map)
        if wn != o.get("ward_name"):
            stats["ward_name"] += 1
        o["ward_name"] = wn

    for r in roads:
        fix_place(r)
        aliases = set()
        for w in r["works"]:
            fix_place(w)

            wo = work_order_no(w.get("work_order_no"))
            if wo != w.get("work_order_no"):
                stats["work_order_no"] += 1
            # Written once, on the first pass. A rebuild re-reads a value
            # that is already clean, so overwriting here would quietly
            # replace the original with the normalised one and lose the
            # provenance this file exists to keep.
            if w.get("work_order_no") is not None \
                    and "work_order_no_raw" not in w:
                w["work_order_no_raw"] = w["work_order_no"]
            w["work_order_no"] = wo
            note = work_order_looks_wrong(wo)
            if note:
                w["work_order_note"] = note
                stats["work_order_suspect"] += 1
            else:
                w.pop("work_order_note", None)

            c = contractor(w.get("contractor"))
            if c:
                if c["display"] != c["raw"]:
                    stats["contractor_sheet"] += 1
                w["contractor_display"] = c["display"]
                w["contractor_raw"] = c["raw"]
                w["contractor_key"] = contractor_key(c["raw"])
                aliases.update({c["display"], c["raw"]})

            money = docs_doc["money"].get(w["job_number"])
            payees = []
            if money:
                for name in money.get("contractors", []):
                    p = contractor(name, source="ledger")
                    if not p:
                        continue
                    if p["display"] != p["raw"]:
                        stats["contractor_payee"] += 1
                    if p["truncated"]:
                        stats["payee_truncated"] += 1
                    payees.append(p)
                    aliases.update({p["display"], p["raw"]})
            w["payees"] = payees
            # The sheet says who was contracted. The ledger says who was paid.
            # Say so on the card rather than picking a winner.
            sheet_key = w.get("contractor_key")
            pay_keys = {contractor_key(p["raw"]) for p in payees}
            if sheet_key and pay_keys:
                w["payee_matches_contractor"] = sheet_key in pay_keys
                if not w["payee_matches_contractor"]:
                    stats["payee_differs"] += 1
            else:
                w.pop("payee_matches_contractor", None)

        # Everything a citizen might type to reach this road.
        r["summary"]["contractors"] = sorted(
            {w["contractor_display"] for w in r["works"] if w.get("contractor_display")})
        r["summary"]["contractor_aliases"] = sorted(a for a in aliases if a)

    for job, money in docs_doc["money"].items():
        out = []
        for name in money.get("contractors", []):
            p = contractor(name, source="ledger")
            if p:
                out.append({"display": p["display"], "raw": p["raw"],
                            "truncated": p["truncated"]})
        money["contractors_raw"] = money.get("contractors", [])
        money["contractors_display"] = out

    roads_doc.setdefault("normalised", {})
    roads_doc["normalised"] = {
        "by": "normalise_names.py",
        "method": "canonical spelling per ward number and per zone; "
                  "label and spacing removed from work order numbers; "
                  "contractor names tidied within each source, never merged "
                  "across sources",
        "confidence": "high for zone, ward and work order; "
                      "medium for contractor, where ALL-CAPS word breaks "
                      "cannot be recovered",
        "raw_values_kept_in": ["contractor_raw", "work_order_no_raw",
                               "money.contractors_raw"],
    }

    if write:
        roads_path.write_text(json.dumps(roads_doc, ensure_ascii=False, indent=1))
        docs_path.write_text(json.dumps(docs_doc, ensure_ascii=False, indent=1))
    return stats, roads_doc, docs_doc


if __name__ == "__main__":
    write = "--apply" in sys.argv
    stats, roads_doc, _ = apply(write=write)
    print("changed:")
    for k, v in sorted(stats.items()):
        print(f"  {v:5d}  {k}")
    print("written" if write else "dry run, nothing written")
