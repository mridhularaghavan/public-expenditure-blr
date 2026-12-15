"""Schema for a bills pull from the IFMS citizen page (accounts.bbmp.gov.in/vssWB/).

Shape of a pull (as pipeline/pay_aug_oct26/payments_aug_oct26.json):
    {"_source": str, "_pulled": ISO datetime, "_range": [from, to] ISO dates,
     "rows": [ {FIELDS} ... ]}

Limits agreed with Mridhula, 16 Dec 2026. Values seen in the Aug-Oct 2026
pull (1,879 bills): largest bill Rs 21.9 cr; oldest bill date 2020-08-19;
20 job numbers start with "o"; one bill's nett is Rs 1 off gross - deduction.
A minus deduction is a flag, not a stop (Mridhula, 16 Dec 2026; first seen on
123-25-000009, paid 6 Nov 2026).
"""
from __future__ import annotations

import re
from datetime import date

from . import Report

FIELDS = ("bill_id", "job_number", "name_of_work", "contractor", "br_number", "br_date",
          "rtgs_number", "rtgs_date", "gross_rs", "deduction_rs", "nett_rs")
TOP = ("_source", "_pulled", "_range", "rows")

JOB = re.compile(r"o?\d{3}-\d{2}-\d{6}")
FLAG_GROSS_OVER_RS = 100 * 10**7          # Rs 100 crore, one bill
FLAG_BILL_BEFORE = "2015-01-01"
NETT_TOLERANCE_RS = 0                     # any gap is flagged (one bill was Rs 1 off in Aug-Oct)
PHONE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


def _iso(v) -> bool:
    if not isinstance(v, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
        return False
    try:
        date.fromisoformat(v)
        return True
    except ValueError:
        return False


def _int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def check(pull: dict) -> Report:
    rep = Report()
    stop = lambda i, f, m: rep.stops.append((i, f, m))   # noqa: E731
    flag = lambda i, f, m: rep.flags.append((i, f, m))   # noqa: E731

    if not isinstance(pull, dict) or set(pull) != set(TOP):
        stop(None, "file", f"top-level keys must be {TOP}")
        return rep
    rng = pull["_range"]
    if not (isinstance(rng, list) and len(rng) == 2 and all(map(_iso, rng)) and rng[0] <= rng[1]):
        stop(None, "_range", "must be [from, to] ISO dates")
        return rep
    rows = pull["rows"]
    rep.rows = len(rows) if isinstance(rows, list) else 0
    if not isinstance(rows, list) or not rows:
        stop(None, "rows", "no rows")
        return rep

    seen = {}
    for i, r in enumerate(rows):
        if not isinstance(r, dict) or set(r) != set(FIELDS):
            miss = sorted(set(FIELDS) - set(r or {}))
            new = sorted(set(r or {}) - set(FIELDS))
            stop(i, "columns", f"missing {miss} new {new}")
            continue
        # ids
        b = r["bill_id"]
        if not isinstance(b, str) or not b.strip():
            stop(i, "bill_id", "missing")
        elif b in seen:
            stop(i, "bill_id", f"same as row {seen[b]}")
        else:
            seen[b] = i
        if not isinstance(r["job_number"], str) or not JOB.fullmatch(r["job_number"]):
            stop(i, "job_number", f"not shaped like 040-23-000011: {r['job_number']!r}")
        # text
        for f in ("name_of_work", "contractor"):
            if not isinstance(r[f], str) or not r[f].strip():
                stop(i, f, "empty")
        c = r["contractor"] if isinstance(r["contractor"], str) else ""
        if PHONE.search(c) or EMAIL.search(c):
            stop(i, "contractor", "holds a phone number or email")
        # amounts
        g, d, n = r["gross_rs"], r["deduction_rs"], r["nett_rs"]
        for f, v in (("gross_rs", g), ("deduction_rs", d), ("nett_rs", n)):
            if not _int(v):
                stop(i, f, f"not a whole number of rupees: {v!r}")
        if _int(g) and g <= 0:
            stop(i, "gross_rs", f"zero or less: {g}")
        if _int(g) and _int(d) and d > g:
            stop(i, "deduction_rs", f"above the bill: {d} of {g}")
        if _int(d) and d < 0:   # money handed back, e.g. a released deposit (Mridhula, 16 Dec 2026)
            flag(i, "deduction_rs", f"below zero, paid more than the bill: {d}")
        if _int(g) and g > FLAG_GROSS_OVER_RS:
            flag(i, "gross_rs", f"over Rs 100 cr: {g}")
        if all(map(_int, (g, d, n))) and abs(g - d - n) > NETT_TOLERANCE_RS:
            flag(i, "nett_rs", f"not bill minus deduction: {g} - {d} != {n}")
        # dates
        p = r["rtgs_date"]
        if not _iso(p):
            stop(i, "rtgs_date", f"not a real date: {p!r}")
        elif not rng[0] <= p <= rng[1]:
            stop(i, "rtgs_date", f"{p} outside {rng[0]} to {rng[1]}")
        if not isinstance(r["rtgs_number"], str) or not r["rtgs_number"].strip():
            stop(i, "rtgs_number", "missing")
        bd = r["br_date"]
        if bd is not None:
            if not _iso(bd):
                stop(i, "br_date", f"not a real date: {bd!r}")
            else:
                if _iso(p) and bd > p:
                    stop(i, "br_date", f"bill date {bd} after paid date {p}")
                if bd < FLAG_BILL_BEFORE:
                    flag(i, "br_date", f"before 2015: {bd}")
    return rep
