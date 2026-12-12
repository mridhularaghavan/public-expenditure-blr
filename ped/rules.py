"""Data rules from CONTEXT.md, one function each. Tested in tests/test_rules.py.

Change a rule here, not in a script, and add a test. A changed rule changes
what the site shows: rebuild and compare before committing.

    repair_json      the hyphen between latitude and longitude breaks JSON two ways
    length_ok        coordinates must agree with the length printed on the same row
    counts_in_ward   a work counts in a ward's totals only above MAJORITY_PCT
    iso_text         read a date as ISO YYYY-MM-DD; never day-first
    parse_iso_dates  the same, for a pandas column
    rupee_col        amounts are whole rupees (integers)
    dedupe_bills     bill files share no id: deduplicate by content
    not_rateable     hired labour, vehicles, machinery and tanker water get no quality rating
"""
from __future__ import annotations

import math
import re

# --------------------------------------------------------------- JSON repair
# The source cell prints "12.9491863-" / "77.5219331", where the hyphen
# separates latitude from longitude. Models copy that hyphen in two ways,
# and both produce invalid JSON. A JSON number can never contain an internal
# hyphen, so neither repair can corrupt a well-formed value.
TRAILING_HYPHEN = re.compile(r"(\d)-(?=\s*[,\]\}])")
# "12.94918635406844-77.52193316817285" — latitude and longitude fused into
# one token. The longitude is already emitted as the next array element, so
# keep the part before the hyphen.
FUSED_PAIR = re.compile(r"(\d+\.\d+)\s*-\s*\d+\.\d+")   # also split by a line break
# "13.006216890261877.54953309593613" — the same pair fused with the hyphen
# dropped. Only repaired when the token ends with the exact longitude that
# follows it, so a well-formed value can never match.
FUSED_NO_HYPHEN = re.compile(r"(\d+\.\d+?)(\d+\.\d+)(\s*,\s*)\2(?!\d)")


def repair_json(text: str) -> str:
    """Model output with lat-long hyphen damage, made parseable."""
    text = FUSED_NO_HYPHEN.sub(r"\1\3\2", text)
    return TRAILING_HYPHEN.sub(r"\1", FUSED_PAIR.sub(r"\1", text))


# ------------------------------------------------ coordinates vs printed length
# Straight line between a segment's two recorded points ÷ the length printed on
# the same row. Roads curve, so the ratio should be at or below 1. Outside this
# band at least one coordinate is wrong: the segment is counted, never drawn.
LENGTH_RATIO_MIN, LENGTH_RATIO_MAX = 0.30, 1.20


def length_ok(ratio: float | None) -> bool | None:
    """True / False for a ratio; None when there is no printed length."""
    if ratio is None:
        return None
    return LENGTH_RATIO_MIN <= ratio <= LENGTH_RATIO_MAX


# ------------------------------------------------------------- ward majority
# A work's old ward is placed on 2025 wards by area. Its money counts towards
# a ward's totals only when that ward holds MORE THAN half of the old ward.
# Otherwise it is listed with its full package value, kept out of totals.
# Agreed 10 Nov 2026, kept after review.
MAJORITY_PCT = 50.0


def counts_in_ward(pct_of_old_ward: float) -> bool:
    return pct_of_old_ward > MAJORITY_PCT


# --------------------------------------------------------------------- dates
# Extracted dates are ISO. dayfirst=True silently swaps day and month.
ISO_PREFIX = re.compile(r"(\d{4}-\d{2}-\d{2})")
EARLIEST = "2000-01-01"   # earlier dates are misreads


def iso_text(v) -> str | None:
    """'YYYY-MM-DD' from the start of a value, or None (blank, NaN, not ISO, before 2000)."""
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    v = str(v).strip()
    m = ISO_PREFIX.match(v)
    if not m or m.group(1) < EARLIEST:
        return None
    return m.group(1)


def parse_iso_dates(col):
    """A pandas column of ISO dates to datetimes; anything else becomes NaT."""
    import pandas as pd
    return pd.to_datetime(col, errors="coerce", format="%Y-%m-%d")


# --------------------------------------------------------------------- bills
# Amounts are whole rupees. Bill files store some as floats ("29764118.0"),
# so compare and sum only after casting: 29764118.0 is 29764118.
def rupee_col(col):
    """A pandas column of amounts as int64 rupees; blanks and text become 0."""
    import pandas as pd
    return pd.to_numeric(col, errors="coerce").fillna(0).round().astype("int64")


# Bill files share no id (in payments_live "id" is a row counter), so a bill
# is the same bill when these match. Needs "gross" from rupee_col() and
# "paid_on" from iso_text().
BILL_KEY = ["job_number", "bill_type", "gross", "paid_on", "rtgs_number"]


def dedupe_bills(pay):
    return pay.drop_duplicates(BILL_KEY)


# --------------------------------------------------------------- ratings
# Residents rate the quality of a work. Hired labour, vehicles and machinery
# (tractor and labour for maintenance, tippers, JCBs, gang men) and water supplied
# by tanker are services, not something a resident can inspect, so the site asks
# for no rating (Mridhula, 12 Dec 2026). Read from the title: the category is not
# reliable (86 such works sit under "Roads and footpaths", and some works under
# "Labour, vehicles and operations" are real works such as an RCC drain).
_HIRE_WHAT = r"(tractors?|labou?rs?|gang\s?m[ae]n?s?|tippers?|jcbs?|vehicles?|man\s?power|machiner(?:y|ies)|tankers?)"
HIRE = re.compile(
    r"\b(?:engag\w*|providing|hir(?:e|ing)(?:\s+of)?)\b[^.;]{0,40}?\b" + _HIRE_WHAT + r"\b"
    r"|\b(?:tractors?|tankers?)\b.{0,15}\b(?:and|&)\b.{0,10}\b(?:labou?rs?|tankers?)\b"
    r"|\bwater\b.{0,30}\b(?:through|by|in)\s+(?:tractors?\s+(?:and|&)\s+)?tankers?\b",
    re.I)


def not_rateable(title: str) -> bool:
    return bool(HIRE.search(title or ""))
