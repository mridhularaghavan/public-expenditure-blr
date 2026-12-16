#!/usr/bin/env python3
"""
Place awarded tenders in 2025 wards, where the tender's own place list allows it.

    python3 ped/build/place_awarded.py          # adds ward fields to data/site/coming.json, prints coverage

Called by build_site.py ("coming up" block) through place_tender(). Run alone to
patch an existing coming.json without a full site rebuild.

SOURCE
* KPPP `placesJson` on the tender row (../data/tenders.parquet), e.g.
  ["Ward 193", "BHCS Layout", "Padmanabhanagar"]. It gives a ward NUMBER with
  NO ward scheme (198 / 225 / 243 / 369).

METHOD (agreed 8 Nov 2026)
1. Take each "Ward N" in placesJson.
2. Try N under every scheme: 198, 225, 243 (old maps) and 369 (2025 map, in the
   tender's own corporation; 369 numbers repeat across corporations).
3. Keep a scheme only when the ward's NAME agrees with another place name in the
   same placesJson. Agreement is strict: same letters after dropping spaces and
   "ward", or one name inside the other (5+ letters), or the same consonant
   skeleton (vowel swaps and doubled letters only). A consonant swap is a
   different place ("Kundalahalli" != "Kundanahalli").
4. Old ward -> 2025 ward by AREA OVERLAP (data/ward_overlap.json), never by name.
   Every 2025 ward the old ward overlaps is listed, with the share of the old ward.
5. No agreeing scheme, or schemes that agree but place the work differently
   -> no ward. The tender stays corporation-level.

The name check confirms which scheme the number belongs to. It never places a
tender by itself: a tender with place names but no ward number is not placed.
Every placement is INFERRED. Pages must say so.
"""
from __future__ import annotations
import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402
# Moved to ped/build/ on 14 Dec 2026. Put the repo folder on the path, so
# `from ped import ...` and sibling imports work when run as a script.
_sys.path[:0] = [p for p in (str(_Path(__file__).resolve().parents[2]), str(_Path(__file__).resolve().parent)) if p not in _sys.path]

import json
import re
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parents[2]
OV = HERE / "data" / "ward_overlap.json"
from ped import config  # noqa: E402
from ped.wards import ward_key_from_overlap  # noqa: E402

# Same copy as the Upcoming list (build_site.COMING_TENDERS); was data/tenders.parquet
# (30 Jul workbook) until 16 Dec 2026, which lacks tenders published after July.
TENDERS = config.DATA_DIR / "data" / "tenders_2026-12-16.parquet"
COMING = HERE / "data" / "site" / "coming.json"

METHOD = ("Ward number from the tender's place list (KPPP placesJson). Ward map chosen where the "
          "ward's name matches another place in the same list. Old ward to 2025 ward by area overlap.")
CORP_OV = {"central": "Central", "east": "East", "north": "North", "south": "South", "west": "West"}
WARD_RE = re.compile(r"^\s*ward\s*(?:no\.?\s*)?(\d{1,3})\s*$", re.I)


def norm(name: str) -> str:
    s = re.sub(r"^\d+\s*-\s*", "", name.lower())          # "25 - Vinayaka Layout"
    s = re.sub(r"\bward\b", "", s)
    return re.sub(r"[^a-z]", "", s)


def skeleton(n: str) -> str:
    s = re.sub(r"[aeiouy]", "", n)
    return re.sub(r"(.)\1+", r"\1", s)


def agrees(a: str, b: str) -> bool:
    na, nb = norm(a), norm(b)
    if len(na) < 4 or len(nb) < 4:
        return False
    if na == nb:
        return True
    short, long_ = sorted((na, nb), key=len)
    if len(short) >= 5 and short in long_:
        return True
    sa, sb = skeleton(na), skeleton(nb)
    return len(sa) >= 4 and sa == sb


class Placer:
    def __init__(self, ovkey_to_w: dict[str, str] | None = None):
        ov = json.loads(OV.read_text())
        self.old = ov["old_wards"]                      # scheme -> number -> {ward_name, parts}
        self.new = ov["new_wards"]                      # "Corp|id" -> {ward_name, ...}
        # build_site passes its own key map; standalone, derive "north-12" from "North|12".
        self.key = ovkey_to_w or {k: ward_key_from_overlap(k) for k in self.new}

    def candidates(self, n: int, corp: str | None):
        """(scheme, ward name, [(ward_key, pct_of_old)]) for ward number n on each map."""
        for sc in ("198", "225", "243"):
            row = self.old.get(sc, {}).get(str(n))
            if row:
                yield sc, row["ward_name"], [(self.key[p["new"]], round(p["pct_of_old"])) for p in row["parts"] if p["new"] in self.key]
        oc = CORP_OV.get(corp or "")
        if oc and f"{oc}|{n}" in self.new:
            k = f"{oc}|{n}"
            yield "369", self.new[k]["ward_name"], [(self.key[k], 100)]

    def place(self, places: list[str], corp: str | None):
        """Return (wards, why). wards = [{key, share}] or []; why explains a non-placement."""
        nums = [int(m.group(1)) for p in places if (m := WARD_RE.match(str(p)))]
        names = [p for p in places if not WARD_RE.match(str(p))]
        if not nums:
            return [], "no ward number in the place list"
        if not names:
            return [], "ward number without a place name to check the ward map"
        found: dict[str, int] = {}
        for n in nums:
            hits = [(sc, parts) for sc, wname, parts in self.candidates(n, corp)
                    if parts and any(agrees(wname, x) for x in names)]
            if not hits:
                continue
            placements = {tuple(sorted(k for k, _ in parts)) for _, parts in hits}
            if len(placements) > 1:
                return [], f"ward {n} fits more than one ward map, with different places"
            for _, parts in hits:
                for k, share in parts:
                    found[k] = max(found.get(k, 0), share)
        if not found:
            return [], "ward name does not match the other places listed"
        return [{"key": k, "share": s} for k, s in sorted(found.items(), key=lambda x: -x[1])], None


def load_places() -> dict[str, list[str]]:
    import pandas as pd
    df = pd.read_parquet(TENDERS, columns=["tenderNumber", "placesJson"])
    out = {}
    for tno, pj in zip(df.tenderNumber, df.placesJson):
        if isinstance(pj, str) and pj.startswith("["):
            try:
                out[tno] = json.loads(pj)
            except ValueError:
                pass
    return out


def place_tender(placer: Placer, places: dict, tno: str, corp: str) -> dict:
    """Fields to merge into one coming.json tender row."""
    base = re.sub(r"/CALL-?\d+$", "", tno)
    pl = places.get(tno) or places.get(base)
    if pl is None:
        return {"wards": [], "ward_method": None, "ward_confidence": None, "ward_why": "tender row has no place list"}
    wards, why = placer.place(pl, corp)
    return {"wards": wards, "ward_method": METHOD if wards else None,
            "ward_confidence": "inferred" if wards else None, "ward_why": why}


def main():
    C = json.loads(COMING.read_text())
    placer, places = Placer(), load_places()
    tally, whys = Counter(), Counter()
    for corp, rows in C["corporations"].items():
        for t in rows:
            t.update(place_tender(placer, places, t["tender"], corp))
            tally["placed" if t["wards"] else "not placed"] += 1
            if t["ward_why"]:
                whys[t["ward_why"]] += 1
    C["ward_method"] = METHOD
    COMING.write_text(json.dumps(C, ensure_ascii=False, separators=(",", ":")))
    total = sum(tally.values())
    print(f"awarded tenders: {total}")
    print(f"  placed in a 2025 ward (inferred): {tally['placed']}")
    for w, n in whys.most_common():
        print(f"  not placed, {w}: {n}")


if __name__ == "__main__":
    main()
