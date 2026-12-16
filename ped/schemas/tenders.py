"""Schema for a Tendersir copy of KPPP tenders (data/tenders_<date>.parquet).

    check(new, file_date, previous=None) -> Report

`file_date` is the date in the file name (ISO). `previous` is the last copy we
used, if any: it lets the check see tenders that vanished or award dates that
changed.

Stops look at every row. Flags look only at tenders that are new, or whose
status or award date changed, since `previous` (all rows if there is none), so
old rows do not raise the same flags with every pull (Mridhula, 16 Dec 2026).

Limits agreed with Mridhula, 16 Dec 2026. Values seen in the 1 Nov 2026 copy
(132,676 rows) and the 16 Dec copy (134,562): 42 columns; largest value
Rs 2,560 cr, largest estimate Rs 8,928 cr; 9 statuses; no award date before
its published date; 451 "Awarded" rows with no award date (allowed);
contactPerson holds an official's phone number on 149 rows (never publish it).
"""
from __future__ import annotations

import json
import re

import pandas as pd

from . import Report

COLUMNS = (
    "id", "source", "tenderNumber", "slug", "title", "description", "department",
    "location", "category", "categorySlug", "subCategory", "status", "statusLabel",
    "evaluationType", "inviteType", "evalType", "value", "tenderFee", "emd",
    "noOfCalls", "bidValidityPeriod", "contactPerson", "nitId", "tenderId",
    "publishedDate", "closingDate", "awardedDate", "year", "numCorrigendums",
    "numAddendums", "numDocuments", "estimatedValue", "biddersJson", "numBidders",
    "topicsJson", "placesJson", "valueBucket", "emdBucket", "documentsJson",
    "corrigendumsJson", "addendumsJson", "searchText")
SOURCES = {"eproc", "kppp"}
CATEGORIES = {"WORKS", "SERVICES", "GOODS"}
STATUSES = {"EVALUATION_COMPLETED", "RETENDERED", "RECALLED", "NO_BIDS_RECEIVED",
            "AWARDED", "UNDER_EVALUATION", "EVALUATION_SUSPENDED", "PUBLISHED", "CLOSED"}
MONEY = ("value", "tenderFee", "emd", "estimatedValue")
COUNTS = ("noOfCalls", "bidValidityPeriod", "numCorrigendums", "numAddendums",
          "numDocuments", "numBidders")
LISTS = ("biddersJson", "topicsJson", "placesJson", "documentsJson",
         "corrigendumsJson", "addendumsJson")
FLAG_MONEY_OVER_RS = 1000 * 10**7        # Rs 1,000 crore
TZ = "Asia/Kolkata"
PHONE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


def _blank(s: pd.Series) -> pd.Series:
    return s.isna() | s.astype("string").str.strip().eq("")


def _dates(s: pd.Series):
    """(parsed dates in IST, mask of filled-in values that are not real dates)."""
    d = pd.to_datetime(s.where(~_blank(s)), utc=True, errors="coerce", format="ISO8601")
    return d.dt.tz_convert(TZ), ~_blank(s) & d.isna()


def _list_ok(v) -> bool:
    if v is None or (isinstance(v, float) and pd.isna(v)) or v == "":
        return True
    try:
        return isinstance(json.loads(v), list)
    except (TypeError, ValueError):
        return False


def check(new: pd.DataFrame, file_date: str, previous: pd.DataFrame | None = None) -> Report:
    rep = Report(rows=len(new))
    pos = {ix: i for i, ix in enumerate(new.index)}

    def stop(mask, f, msg):
        for ix in new.index[mask.fillna(False).to_numpy(bool)]:
            rep.stops.append((pos[ix], f, msg(ix) if callable(msg) else msg))

    if set(new.columns) != set(COLUMNS):
        rep.stops.append((None, "columns", f"missing {sorted(set(COLUMNS) - set(new.columns))} "
                                           f"new {sorted(set(new.columns) - set(COLUMNS))}"))
        return rep
    if new.empty:
        rep.stops.append((None, "rows", "no rows"))
        return rep
    t = new
    end = pd.Timestamp(file_date, tz=TZ) + pd.Timedelta(days=1)   # through the end of file_date

    # ids and labels
    tn = t.tenderNumber
    stop(_blank(tn), "tenderNumber", "missing")
    stop(~_blank(tn) & tn.duplicated(keep="first"), "tenderNumber", lambda ix: f"repeated: {tn[ix]}")
    stop(~t.source.isin(SOURCES), "source", lambda ix: f"not eproc or kppp: {t.source[ix]!r}")
    stop(~t.category.isin(CATEGORIES), "category", lambda ix: f"unknown: {t.category[ix]!r}")
    stop(_blank(t.status), "status", "missing")
    stop(_blank(t.department), "department", "empty")
    stop(_blank(t.title), "title", "empty")
    stop(t.source.eq("kppp") & t.nitId.isna(), "nitId", "missing on a KPPP tender")

    # dates
    pub, bad = _dates(t.publishedDate)
    stop(_blank(t.publishedDate), "publishedDate", "missing")
    stop(bad, "publishedDate", lambda ix: f"not a real date: {t.publishedDate[ix]!r}")
    stop(pub >= end, "publishedDate", lambda ix: f"after the file date: {t.publishedDate[ix]}")
    clo, bad = _dates(t.closingDate)
    stop(bad, "closingDate", lambda ix: f"not a real date: {t.closingDate[ix]!r}")
    stop(clo < pub, "closingDate", lambda ix: f"before published: {t.closingDate[ix]}")
    aw, bad = _dates(t.awardedDate)
    stop(bad, "awardedDate", lambda ix: f"not a real date: {t.awardedDate[ix]!r}")
    stop(aw < pub, "awardedDate", lambda ix: f"before published: {t.awardedDate[ix]}")
    stop(aw >= end, "awardedDate", lambda ix: f"after the file date: {t.awardedDate[ix]}")

    # numbers
    nums = {}
    for f in MONEY + COUNTS:
        v = pd.to_numeric(t[f], errors="coerce")
        stop(t[f].notna() & v.isna(), f, lambda ix, f=f: f"not a number: {t[f][ix]!r}")
        stop(v < 0, f, lambda ix, f=f: f"below zero: {t[f][ix]}")
        nums[f] = v

    # lists
    for f in LISTS:
        stop(~t[f].map(_list_ok), f, "broken list")

    # flags: only tenders new or changed since the previous copy
    scope = pd.Series(True, index=t.index)
    if previous is not None:
        old = previous.drop_duplicates("tenderNumber").set_index("tenderNumber")
        gone = old.index.difference(tn)
        for k in gone[:200]:
            rep.flags.append((None, "tenderNumber", f"in the last copy, gone now: {k}"))
        if len(gone) > 200:
            rep.flags.append((None, "tenderNumber", f"... {len(gone) - 200} more gone"))
        o_aw = tn.map(old.awardedDate)
        o_st = tn.map(old.status)
        known = tn.isin(old.index)
        same = lambda a, b: (a == b) | (a.isna() & b.isna())   # noqa: E731
        scope = ~known | ~same(t.status, o_st) | ~same(t.awardedDate, o_aw)
        moved = known & o_aw.notna() & ~same(t.awardedDate, o_aw)
        for ix in t.index[moved]:
            rep.flags.append((pos[ix], "awardedDate",
                              f"was {o_aw[ix]}, now {t.awardedDate[ix] if pd.notna(t.awardedDate[ix]) else 'blank'}"))

    def flag(mask, f, msg):
        for ix in t.index[(mask.fillna(False) & scope).to_numpy(bool)]:
            rep.flags.append((pos[ix], f, msg(ix)))

    flag(~_blank(t.status) & ~t.status.isin(STATUSES), "status", lambda ix: f"new status: {t.status[ix]}")
    flag(aw.notna() & t.status.ne("AWARDED"), "awardedDate",
         lambda ix: f"award date but status {t.status[ix]}")
    for f in MONEY:
        flag(nums[f] > FLAG_MONEY_OVER_RS, f, lambda ix, f=f: f"over Rs 1,000 cr: {nums[f][ix]:,.0f}")
    cp = t.contactPerson.fillna("").astype(str)
    flag(cp.str.contains(PHONE) | cp.str.contains(EMAIL), "contactPerson",
         lambda ix: "holds a phone number or email")
    return rep
