"""Place names printed in work titles, for the place chips on a ward page.

Rule-based, no model. A name is kept AS PRINTED in the title and typed by its
suffix (Road, Layout, Park, Kere ...). It is not a mapped location.
Spellings are never merged: a consonant swap is a different place (CONTEXT.md).

Adds `places: [[type, name], ...]` to each work in data/site/ward/*.json.
Runs at the end of build_site.py; safe to run again on its own.
Rules from out/place_names_test/pull_names.py (tested on the 5-AC handover).
"""
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from ped import config

HERE = config.REPO
WARDS = HERE / "data" / "site" / "ward"

TYPES = [  # (type, suffix regex) - first match wins
    ("lake", r"(lake|kere|kalyani|tank|pond)"),
    ("park", r"(park|playground|ground|garden park)"),
    ("street", r"(road|rd|street|st|main|main road|cross|cross road|crs|lane|avenue|circle|marg|link road)"),
    ("area", r"(layout|lyt|nagar|nagara|garden|colony|block|extension|town|market|halli|palya|pet|pete|puram|bazar|quarters|quatres|stage|phase|sector)"),
]
GENERIC = re.compile(r"^(the |all |selected |various |necessary |main |cross |road|roads|park|parks|lake|ward|surroundings|surrounding area|cc road|cc roads|drain|drains|footpath|asphalt roads?|service road|cross roads?|main roads?|link road|ring road|internal roads?|by lanes?|arterial|sub ?arterial)\b.*$|^(road|roads|park|parks|lake|lakes|street|cross|main)$")
CUT = re.compile(r"\b(in|of)\s+ward\b.*$|\bward\s*no\b.*$|\bunder\b.*$|\bfor the (year|period)\b.*$|\bpackage\b.*$|&?\s*surround\w*.*$|\bsurrounding area\b.*$", re.I)
NORM = [(r"\brd\b", "road"), (r"\bst\b", "street"), (r"\bcrs\b", "cross"), (r"\blyt\b", "layout"), (r"\bopp\b\.?", ""), (r"[^a-z0-9 ]", " "), (r"\broads$", "road"), (r"\b(\d+(?:st|nd|rd|th)) (main|cross)$", r"\1 \2 road"), (r"\s+", " ")]
DROP = re.compile(r"census|constituency|\bblock\s*no|^block\b|^\d+(st|nd|rd|th)? (block|phase|stage|sector)$|^[a-z] sector$|^street (areas?|colony)$|^play ground")
NUMBERED = re.compile(r"(\d+(st|nd|rd|th)? )?(main|cross)( road)?")  # "4th Cross": not a named place
ABBR = {"oph", "mm", "hal", "sr", "gvs", "ews", "btm", "hsr", "kr", "gkvk", "ak", "tc", "sg", "jp", "hbr", "bel", "cv", "rt", "cbi", "gm"}
FIX = [(r"\brd\b\.?", "road"), (r"\bst\b\.?$", "street"), (r"\bcrs\b\.?", "cross"), (r"\blyt\b", "layout"),
       (r"\b(\d+(?:st|nd|rd|th)) main$", r"\1 main road"), (r"\b(\d+(?:st|nd|rd|th)) cross$", r"\1 cross road"),
       (r"\broads$", "road"), (r"\bquatres\b", "quarters"), (r"\s+", " ")]


def chunks(title):
    m = re.search(r"\b(at|to|in|on|near|along)\b\s+(.*)", title, re.I)
    body = title if not m else title[m.start():]
    body = re.sub(r"^\s*(at|to|in|on|near|along)\s+", "", body, flags=re.I)
    body = CUT.sub("", body)
    for p in re.split(r",|&|\band\b|/|;|\bat\b|\bto\b|\bin\b|\bnear\b|\bfrom\b|\bopp\.?\b", body, flags=re.I):
        yield p.strip(" .-:()")


def norm(s):
    s = s.lower()
    for a, b in NORM:
        s = re.sub(a, b, s)
    return s.strip()


def display(raw):
    t = re.sub(r"^(the|opp\.?|behind)\s+", "", raw.strip(" .-:()"), flags=re.I).lower()
    for a, b in FIX:
        t = re.sub(a, b, t)
    out = []
    for w in t.split():
        k = w.replace(".", "")
        out.append(k.upper() if k in ABBR else (w if re.match(r"\d", w) else w[:1].upper() + w[1:]))
    t = " ".join(out).replace("O.P.H", "OPH")
    return re.sub(r"-([a-z]+)", lambda m: "-" + (m.group(1).upper() if m.group(1) in ABBR else m.group(1).capitalize()), t)


def names(title):
    """[(type, norm, display)] for one title."""
    out, seen = [], set()
    for c in chunks(str(title or "")):
        n = norm(c)
        if len(n) < 4 or len(n.split()) > 7 or GENERIC.match(n) or re.match(r"^\d+$", n) or DROP.search(n):
            continue
        typ = next((ty for ty, rx in TYPES if re.search(rf"\b{rx}$", n) or re.search(rf"\b{rx}\b", n)), None)
        if not typ or NUMBERED.fullmatch(n) or n in seen:
            continue
        seen.add(n)
        out.append((typ, n, display(c)))
    return out


def main():
    files = sorted(WARDS.glob("*.json"))
    wards = [(f, json.loads(f.read_text())) for f in files]
    # One display spelling per normalised name, city-wide, so a chip reads the same on every ward.
    found, shown = {}, defaultdict(Counter)
    for _, W in wards:
        for w in W["works"]:
            if w["key"] not in found:
                found[w["key"]] = names(w["title"])
                for t, n, d in found[w["key"]]:
                    shown[(t, n)][d] += 1
    for f, W in wards:
        for w in W["works"]:
            w["places"] = [[t, shown[(t, n)].most_common(1)[0][0]] for t, n, _ in found[w["key"]]]
        f.write_text(json.dumps(W, ensure_ascii=False, separators=(",", ":")))
    named = sum(1 for v in found.values() if v)
    print(f"places: {named} of {len(found)} works name a place in the title; {len(shown)} distinct names")


if __name__ == "__main__":
    main()
