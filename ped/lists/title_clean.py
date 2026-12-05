"""Display titles for works. The title BBMP recorded is kept as is; this makes the shown one readable.
Three fixes only (approved 17 Nov 2026):
  1. English typos from data/lists/title_typos.csv (a reviewed list; never place names).
  2. A title in ALL CAPS -> Title Case. Short forms (BBMP, CC, STP) stay upper case; 1ST -> 1st.
  3. A title starting in lower case -> capital first letter. Nothing else in it changes.
Place-name spellings are NOT fixed here: a consonant swap can be a different place."""
from __future__ import annotations
import csv
import re
from pathlib import Path

from ped import config

TYPOS_CSV = config.REPO / "data/lists/title_typos.csv"
SMALL = {"a", "an", "and", "as", "at", "by", "for", "from", "in", "of", "on", "or", "the", "to", "under", "with", "via"}
ABBR = {"BBMP", "BWSSB", "BESCOM", "BDA", "CC", "RCC", "STP", "UGD", "SWD", "RO", "GO", "GI", "PVC", "LED", "HT", "LT", "KR",
        "HSR", "BTM", "ITI", "NMR", "VSR", "LKR", "SC", "ST", "TSP", "SCP", "PWD", "KRIDL", "NH", "SH", "ORR", "RR", "JP", "HBR",
        "HAL", "DPR", "PMC", "AMC", "UG", "AB", "SL", "MS", "SS", "WBM", "BSK"}


def _load():
    out = []
    for r in csv.DictReader(TYPOS_CSV.open()):
        out.append((re.compile(r"(?<![A-Za-z])" + re.escape(r["wrong"]) + r"(?![A-Za-z])", re.I), r["right"]))
    return out


_TYPOS = _load()


def _fix_typos(t: str) -> str:
    for rx, right in _TYPOS:
        def rep(m, right=right):
            w = m.group(0)
            if right.isupper():
                return right
            if w.isupper():
                return right.upper()
            if w[:1].isupper():
                return right[:1].upper() + right[1:]
            return right
        t = rx.sub(rep, t)
    return t


def _title_case(t: str) -> str:
    out = []
    for i, w in enumerate(t.split(" ")):
        core = re.sub(r"[^A-Za-z]", "", w)
        if core.upper() in ABBR or re.fullmatch(r"(?:[A-Za-z]\.){2,}", w.strip(",;:()")):
            out.append(w)
        elif i and core.lower() in SMALL and re.fullmatch(r"[A-Za-z]+", w):
            out.append(w.lower())
        else:  # capitalise each letter run; a run right after a digit is an ordinal (1ST -> 1st)
            out.append(re.sub(r"[A-Za-z]+", lambda m, w=w: m.group(0).lower()
                              if m.start() and w[m.start() - 1].isdigit() else m.group(0).capitalize(), w))
    s = " ".join(out)
    return s[:1].upper() + s[1:]


def display_title(t: str) -> str:
    if not t:
        return t
    if t.isupper():
        t = _title_case(t)
    elif t[:1].islower():
        t = t[:1].upper() + t[1:]
    return _fix_typos(t)
