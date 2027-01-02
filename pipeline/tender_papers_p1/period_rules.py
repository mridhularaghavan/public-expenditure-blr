"""Second look for the time allowed, in papers where the first reader found none.

The first reader (pipeline/nit_period) skips the heading "Stipulated period of
completion" on purpose: it also heads the bidder-experience table. Here it is
read only next to this tender's own title, so that table cannot match.

Three places are read (2 Jan 2027):
  contract   "Intended Completion Date for the whole of the Works is ........ 6 Months"
  notice     the tender notice table. One notice lists many works, so the value
             is taken from the row that carries this tender's title. If the title
             is not found, a value is used only when every row prints the same one.
  duration   "Duration of the Tender should be 12 Months from the Date of Work Order"

When two places disagree, the contract's value is kept and `conflict` lists the rest.
"""
from __future__ import annotations

import re

NUMS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
        "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "eighteen": 18}
UNIT = {"day": 1, "week": 7, "month": 30, "year": 365}
N = r"(\d{1,3}|" + "|".join(NUMS) + r")"
VAL = N + r"\s*(?:\(\s*[a-z ]+\s*\)\s*)?-?\s*(?:calendar\s+)?(day|week|month|year)s?\b"
CELL = re.compile(r"^\W*" + VAL + r"\W*(?:\(?including.{0,30})?$", re.I)      # a table cell with only a time
CONTRACT = re.compile(r"intended\s+completion\s+date\s+for\s+the\s+whole\s+of\s+the\s+works\s*"
                      r"(?:is|:|-)?[\s.…_:\-–]*" + VAL, re.I)
DURATION = re.compile(r"duration\s+of\s+the\s+(?:tender|work|contract)\s+(?:should|shall|will)\s+be\s+" + VAL, re.I)
HEADING = re.compile(r"period\s+(?:of\s+)?completion", re.I)
TABLE_END = re.compile(r"calendar\s+of\s+events|essential\s+conditions|terms\s*(?:&|and)\s*conditions|^note\b", re.I)
DLP = re.compile(r"defects?\s+liability\s+period\s+is\s*[:\-–]\s*" + VAL, re.I)
ROW_LINES = 12      # lines from the title to its time, in one table row
TABLE_LINES = 400


def _value(m):
    n = m.group(1).lower()
    n = int(n) if n.isdigit() else NUMS[n]
    days = n * UNIT[m.group(2).lower()]
    return (f"{n} {m.group(2).lower()}s", days) if 7 <= days <= 3650 else None


def _squash(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _cells(lines):
    """Lines that hold only a time. "365" and "Days" on two lines are one cell."""
    out = {}
    for i, ln in enumerate(lines):
        two = f"{ln} {lines[i + 1]}" if ln.isdigit() and i + 1 < len(lines) else ln
        m = CELL.match(two)
        v = m and _value(m)
        if v:
            out[i] = v
    return out


def _title_ends(lines, title):
    """Line numbers where the full title ends, even when it is split over lines."""
    want = _squash(title)
    if len(want) < 20:
        return []
    stream, owner = [], []
    for i, ln in enumerate(lines):
        s = _squash(ln)
        stream.append(s)
        owner += [i] * len(s)
    text, out, at = "".join(stream), [], 0
    while (k := text.find(want, at)) >= 0:
        out.append(owner[k + len(want) - 1])
        at = k + len(want)
    return out


def _notice(lines, title):
    heads = [i for i, ln in enumerate(lines)
             if HEADING.search(f"{ln} {lines[i + 1] if i + 1 < len(lines) else ''}")]
    if not heads:
        return None
    cells = _cells(lines)
    found = []
    for end in _title_ends(lines, title):
        if not any(0 <= end - h <= TABLE_LINES for h in heads):
            continue
        hit = next((i for i in range(end, min(end + ROW_LINES + 1, len(lines))) if i in cells), None)
        if hit is not None:
            found.append((cells[hit], lines[end:hit + 1]))
    if found:
        if len({v[1] for v, _ in found}) > 1:
            return None
        return (*found[0][0], "[notice, own row] " + " | ".join(found[0][1])[:270])
    h = heads[0]
    stop = next((i for i in range(h + 1, min(h + TABLE_LINES, len(lines))) if TABLE_END.search(lines[i])), None)
    rows = [cells[i] for i in range(h, stop) if i in cells] if stop else []
    if rows and len({v[1] for v in rows}) == 1:
        return (*rows[0], f"[notice, all {len(rows)} rows the same] {lines[h]} | {rows[0][0]}"[:300])
    return None


def _first(text, rx, label):
    for m in rx.finditer(text):
        v = _value(m)
        if v:
            return (*v, f"[{label}] " + re.sub(r"[.…_]{3,}", "…", m.group(0))[:280])
    return None


def find_period(files, title):
    """files: [(name, text)]. Returns (period, conflict); either may be None."""
    got = {}
    for name, text in files:
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        flat = re.sub(r"\s+", " ", text)
        for key, v in (("contract", _first(flat, CONTRACT, "contract data")),
                       ("notice", _notice(lines, title)),
                       ("duration", _first(flat, DURATION, "duration of tender"))):
            if v and key not in got:
                got[key] = dict(text=v[0], days=v[1], snippet=v[2], file=name)
    picks = [got[k] for k in ("contract", "notice", "duration") if k in got]
    if not picks:
        return None, None
    best = picks[0]
    # 12 months (360) and 365 days are the same answer
    other = [p for p in picks[1:] if abs(p["days"] - best["days"]) > 0.05 * max(p["days"], best["days"])]
    return best, other or None


def find_dlp(files):
    for name, text in files:
        v = _first(re.sub(r"\s+", " ", text), DLP, "contract data")
        if v and v[1] >= 30:
            return dict(text=v[0], days=v[1], snippet=v[2], file=name)
    return None
