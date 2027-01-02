"""How long a contractor gets, read from a tender's own papers (text search, no model).

    find_period(lines, title) -> (text, days, snippet, how) or None

Why this exists (2 Jan 2027): one tender notice often lists many works, each with its
own "Period of Completion". The old search took the first period after the heading,
so most tenders got row 1's. Horamavu Agara Lake (row 3, 11 months) was shown with
the 3 months of a road job in row 1.

In order:
  contract data   "The Intended Completion Date for the whole of the Works is 6 Months"
  bid capacity    "Number of years prescribed for completion of the works ... i.e. 9 months"
  own row         the row whose work name matches this tender's title
  all rows        no row matches, but every row in the notice has the same period
Otherwise None. A blank is right when we cannot tell; another work's period is not.
Loose clauses elsewhere in the papers ("price adjustment", "1.1.9") are never read.

A notice can differ from the agreement signed later. The signed agreement wins.
"""
from __future__ import annotations

import re

WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
         "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "eighteen": 18, "twenty four": 24}
UNIT_DAYS = {"day": 1, "week": 7, "month": 30, "year": 365}
NUM = r"(\d+|" + "|".join(sorted(WORDS, key=len, reverse=True)) + ")"
VALUE = re.compile(NUM + r"\s*(?:\(\s*[a-z0-9 ]+\s*\)\s*)?(?:calendar\s+)?(day|week|month|year)s?"
                   r"(?-i:(?![a-z]))", re.I)      # "365 daysSC2" is a cell run into the next; "yearly" is not
INTENDED = re.compile(r"intended\s+completion\s+date\s+for\s+the\s+whole\s+of\s+the\s+works\s*(?:is|:|-)\s*", re.I)
BID_CAPACITY = re.compile(r"number\s+of\s+years\s+prescribed\s+for\s+completion\s+of\s+the\s+works"
                          r"[^.]{0,80}?i\.?\s*e\.?\s*", re.I)
HEAD = re.compile(r"(?<!stipulated )(?:period (?:of )?completion|completion period|time (?:allowed|for) completion)", re.I)
TABLE_END = re.compile(r"calendar of events|validity of tender|terms and conditions|last date|pre.?bid|"
                       r"^\W*(?:sd/?-?|executive engineer|note)\b", re.I)
MIN_DAYS, MAX_DAYS = 14, 1825
MATCH, MARGIN = 0.6, 0.05        # how like the title a row must be, and how far ahead of the next row
STOP = {"the", "of", "in", "to", "at", "and", "for", "no", "with", "on", "by"}


def _days(m) -> int | None:
    n = m.group(1).lower()
    d = (int(n) if n.isdigit() else WORDS[n]) * UNIT_DAYS[m.group(2).lower()]
    return d if MIN_DAYS <= d <= MAX_DAYS else None


def _tokens(text: str) -> set:
    return {t.lstrip("0") or "0" for t in re.findall(r"[a-z]+|\d+", text.lower())} - STOP


def _alike(a: set, b: set) -> float:
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


def _stated(text: str, head: re.Pattern, label: str):
    for m in head.finditer(text):
        v = VALUE.search(text[m.end():m.end() + 60])
        if v and v.start() <= 25 and _days(v):
            return v.group(0), _days(v), f"[{label}] " + text[m.start():m.end() + v.end()][:300], label
    return None


def _tables(lines: list[str]):
    """Each notice table as rows [(work text, period text, days)]. A row ends at its period."""
    i = 0
    while i < len(lines):
        if not HEAD.search(lines[i]):
            i += 1
            continue
        rows, held = [], []
        # Some files run a whole table into one line: cut it after each period.
        rest = lines[i][HEAD.search(lines[i]).end():]
        j, quiet = i, 0
        while True:
            line = rest if j == i else lines[j]
            if j > i and (TABLE_END.search(line) or HEAD.search(line) or quiet > 25):
                break
            if len(line) > 200 and len(VALUE.findall(line)) > 1:
                at = 0
                for v in VALUE.finditer(line):
                    if _days(v):
                        rows.append((" ".join(held + [line[at:v.start()]]), v.group(0), _days(v)))
                        held, at = [], v.end()
                held = [line[at:]]
            else:
                v = VALUE.match(line.lstrip("( "))
                if v and len(line) < 80 and _days(v):
                    rows.append((" ".join(held), line[:80], _days(v)))
                    held, quiet = [], 0
                elif j > i or line.strip():
                    held.append(line)
                    quiet += 1
            j += 1
            if j >= len(lines):
                break
        if rows:
            yield rows
        i = max(j, i + 1)


def _names(row_text: str) -> set:
    """The work's name in a row: drop amounts, serial numbers and stock phrases."""
    t = re.sub(r"as per (?:the )?(?:e-?procurement|kppp?) portal|\(?general\)?|others|\bcat-?\s?i+\b|"
               r"\d[\d,]*\.\d+|\d[\d,]*\s*/-|\b\d{4,}\b", " ", row_text, flags=re.I)
    return _tokens(t)


def find_period(lines: list[str], title: str | None):
    lines = [re.sub(r"\s+", " ", x).strip() for x in lines]
    lines = [x for x in lines if x]
    text = " ".join(lines)
    got = _stated(text, INTENDED, "contract data") or _stated(text, BID_CAPACITY, "bid capacity N")
    if got:
        return got
    want, tables = _tokens(title or ""), list(_tables(lines))
    scored = sorted(((_alike(want, _names(r[0])), r) for t in tables for r in t), key=lambda x: -x[0])
    if scored and scored[0][0] >= MATCH:
        top = scored[0][0]
        if len({r[2] for s, r in scored if s >= top - MARGIN}) == 1:
            r = scored[0][1]
            return r[1], r[2], f"[own row] {r[0].strip()[-240:]} | {r[1]}", "own row"
        return None
    every = [r for t in tables for r in t]
    if len(every) >= 2 and len({r[2] for r in every}) == 1:
        return every[0][1], every[0][2], f"[all rows] every one of {len(every)} works listed: {every[0][1]}", "all rows"
    return None
