"""Which paper wins for each event of a work: the one place the choice is made.

build_site.py asks here, then turns the chosen read into a timeline event.
Two kinds of reads come in:
  roads   rows of data/lists/extracted/0N_*.csv, {job: [row]}, after hand
          corrections (ped/corrections.py)
  others  parks, lakes and other sectors: state-file reads, {job: [read]},
          each {"slot", "filename", "url", "doc": {...}}

Rules (CONTEXT.md, CLAUDE.md):
  * Only rows that were actually read count (read_status "read").
  * A DPR / PMC consultant's paper prints the road job's number but is not
    evidence about the road work (pipeline/consultant_papers.py).
  * A page that prints a different job number is not this job's paper.
  * A reading by eye wins over the model's (ped/corrections.py).
  * Tender: the first tender number found, in TENDER_ORDER.
"""
from __future__ import annotations

import re

import pandas as pd

from ped import corrections
from ped.rules import iso_text as iso
from pipeline.consultant_papers import is_consultant_report

JOB_RE = re.compile(r"\d{3}-\d{2}-\d{6}")

# Road papers searched for a tender number, in this order: the first hit wins.
# Each extracted CSV carries the job's merged tender link (export_doc_csvs.py),
# so the order matters only when two papers disagree.
TENDER_ORDER = ("road history", "completion certificate", "sanction", "work order", "agreement")


def s(v):
    """Clean string or None."""
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    v = str(v).strip()
    return v or None


def page_names_other_job(job, on_page) -> bool:
    found = JOB_RE.findall(str(on_page or ""))
    return bool(found) and job[-13:] not in found and job not in found


def first_read(rows: dict, job: str, cols: list[str]) -> list:
    """Rows of one extracted CSV for one job that were actually read."""
    g = rows.get(job)
    if g is None:
        return []
    return [r for r in g if r.get("read_status") == "read" and any(s(r.get(c)) for c in cols)]


# ---------------------------------------------------------------- shared definitions
def is_own_sanction(row) -> bool:
    """A sanction order read and marked as this job's own work. The site's
    "sanction read" and NUMBERS.md N18 both count by this."""
    return row.get("read_status") == "read" and s(row.get("is_this_jobs_work")) == "yes"


def own_sanctions(df: pd.DataFrame) -> pd.DataFrame:
    """The rows of 03_sanction.csv that pass is_own_sanction."""
    return df[(df.read_status == "read") & (df.is_this_jobs_work.fillna("").str.strip() == "yes")]


# ---------------------------------------------------------------- roads
def sanction(sn: dict, job: str):
    """A sanction order not marked as another work's; one marked as this job's first."""
    got = [x for x in first_read(sn, job, ["sanction_date"]) if s(x.get("is_this_jobs_work")) != "no"]
    got.sort(key=lambda x: s(x.get("is_this_jobs_work")) != "yes")
    return got[0] if got else None


def tender(job: str, papers: tuple) -> tuple:
    """(tender number, method, confidence) from the first paper in TENDER_ORDER
    that carries one; (None, None, None) when none does."""
    assert len(papers) == len(TENDER_ORDER)
    for rows in papers:
        for x in rows.get(job, []):
            if s(x.get("tender_number")):
                return s(x["tender_number"]), s(x.get("tender_method")), s(x.get("tender_confidence"))
    return None, None, None


def work_order(wo: dict, job: str, consultant_orders: set):
    """The first WO-7 read that is not the consultant's."""
    got = [x for x in first_read(wo, job, ["wo_date"]) if (job, x.get("filename")) not in consultant_orders]
    return got[0] if got else None


def agreement(ag: dict, job: str, key: str | None = None) -> tuple:
    """(agreement read, date of a hand reading or None). Not the consultant's;
    a hand reading wins and borrows the file name from the model's read.
    key = "job~scheme" for a twin work: its own agreement only."""
    got = [x for x in first_read(ag, job, ["agreement_date"])
           if not is_consultant_report(x.get("work_name_on_page"))]
    got, twin_on = corrections.twin_agreement(got, job, key or job)
    if twin_on:
        return got[0], twin_on
    got, human_on = corrections.prefer_hand_reading(got, s)
    return (got[0] if got else None), human_on


def completion(cc: dict, job: str):
    """The latest completion date on a certificate that names no other job
    and is not the consultant's report."""
    good = [x for x in first_read(cc, job, ["completion_date"])
            if not page_names_other_job(job, x.get("job_number_on_page"))
            and not is_consultant_report(x.get("work_name_on_page"))]
    return max(good, key=lambda x: iso(x.get("completion_date")) or "") if good else None


# ---------------------------------------------------------------- other sectors
def from_state(pstate: dict, job: str, slot: str, date_field: str):
    """The first state-file read of a slot that gives a date in date_field."""
    for v in pstate.get(job, []):
        if v["slot"] == slot and iso(v["doc"].get(date_field)):
            return v
    return None
