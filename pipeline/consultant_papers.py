"""Papers that belong to a job's DPR or project-management consultant.

One job number covers the road work and its consultant (DPR, PMC). The
consultant's completion report and work order print the same job number, so
"the page names this job" does not tell them apart. Found 27 Nov 2026 on
131-23-000002. Used by build_site.py and pipeline/delivery/build_delivery.py.

* Completion report: consultant's when the work name printed on it says so
  (CONSULT_PAPER). All 66 site picks this caught were read by eye: all
  consultant papers.
* Work order (WO-7): the read has no work name. A WO-7 is the consultant's when
    the file name says DPR, PMC or consult, or
    a sign (contractor name says "consult", or the same firm signed a
    consultant completion report or agreement on this job) AND the order is
    under SMALL_SHARE of everything paid on the job.
  The size test keeps road orders to firms that also consult (a Rs 19.65 cr
  order to CIVIL HEM) and jobs that are only a consultancy (order = all paid).
"""
from __future__ import annotations

import re

import pandas as pd

CONSULT_PAPER = re.compile(r"consultan|\bDPR\b|detailed? project report|project ma+nagement|\bPMC\b"
                           r"|construction supervision", re.I)
CONSULT_FILE = re.compile(r"\bDPR\b|\bPMC\b|consult", re.I)
CONSULT_NAME = re.compile(r"consult", re.I)
SMALL_SHARE = 0.15


def is_consultant_report(work_name_on_page) -> bool:
    return bool(CONSULT_PAPER.search(str(work_name_on_page or "")))


def _firm(name) -> str:
    n = re.sub(r"(?i)\b(m/?s|sri|smt|pvt|ltd|private|limited)\b", "", str(name or "").lower())
    return re.sub(r"[^a-z]", "", n)[:10]


def consultant_work_orders(wo: pd.DataFrame, cc: pd.DataFrame, ag: pd.DataFrame,
                           paid: pd.Series) -> set[tuple[str, str]]:
    """(job_number, filename) of WO-7 rows that are the consultant's.

    wo, cc, ag: 04_work_order_wo7, 02_completion_certificate, 05_agreement_wo6
    CSVs. paid: rupees paid per job_number."""
    firms: dict[str, set[str]] = {}
    for df in (cc, ag):
        hit = df[df.work_name_on_page.map(is_consultant_report)]
        for job, name in zip(hit.job_number, hit.contractor_name):
            f = _firm(name)
            if len(f) >= 5:
                firms.setdefault(job, set()).add(f)
    out = set()
    for r in wo.itertuples():
        fname, who = str(r.filename or ""), str(r.contractor or "")
        if CONSULT_FILE.search(fname):
            out.add((r.job_number, r.filename))
            continue
        sign = CONSULT_NAME.search(who) or _firm(who) in firms.get(r.job_number, set())
        amt = pd.to_numeric(r.approved_amount_rs, errors="coerce")
        total = paid.get(r.job_number)
        if sign and pd.notna(amt) and total and amt < SMALL_SHARE * total:
            out.add((r.job_number, r.filename))
    return out
