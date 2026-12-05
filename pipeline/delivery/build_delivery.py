#!/usr/bin/env python3
"""Delivery facts for every road job: on time?, repair guarantee (DLP), DPR money.

    python3 pipeline/delivery/build_delivery.py

Run from the ped-map folder, on the main Mac (needs the frozen road-job list in
data/lists/ and PED_DATA_DIR/data/payments_live.parquet, which is not in the repo).
No downloads. No model calls. Same input gives the same output.

Inputs
  data/lists/road_job_list_v1.csv               the 2,133 road jobs (Road + Mixed)
  data/lists/extracted/01_road_history.csv       DLP dates, approved extension days
  data/lists/extracted/02_completion_certificate.csv   start and finish dates
  data/lists/extracted/04_work_order_wo7.csv     work-order date (start fallback)
  data/lists/extracted/05_agreement_wo6.csv      promised period, DLP text
  ../data/payments_live.parquet                  bills, for DPR / consultancy payees
  ../data/tenders_2026-10-29.parquet             tenders, for DPR / consultancy tenders

Outputs (this folder)
  delivery.json         one record per road job
  dpr_tenders.json      BBMP/GBA tenders that are themselves DPR or consultancy contracts
  summary.json          counts
  reread_targets.json   jobs where a date looks wrong: re-read on the other Mac

ON TIME
-------
  start    = earliest commencement date on the job's completion certificates.
             If none, earliest work-order date (WO-7). Source is recorded.
  promised = longest completion period printed on the job's agreements (WO-6).
             The longest is the kindest reading: a job is called late only if it
             overran even that.
  extended = largest approved extension (days) on the job's Road History sheets.
  due      = start + promised + extended.
  finish   = latest completion date on the job's completion certificates.
  verdict  = on_time (finish <= due), late (finish > due), or cannot_tell + reason.

  A date is not trusted, and the job goes to reread_targets, when:
    finish is before start; the work took over 3 years; or start is before 2018.

  Caveat: a job number can hold two works (see CLAUDE.md). Pieces are not yet
  split by office family, so a verdict can mix two works' papers. key_warning
  is carried through so the site can label these.

DLP
---
  dlp_to = latest "Defect Liability Period To" on the job's Road History sheets.
  If Road History has none: dlp_to = CC finish + DLP length printed on the
  agreement (WO-6), marked dlp_source = "estimated". Where both exist they agree
  within 60 days only about half the time, so the site must show "estimated".
  Completion certificates do not print DLP (0 of 40 in the cc_dlp pilot).
  status on the as-of date: active (contractor must still repair free) or expired.

DPR / CONSULTANCY MONEY
-----------------------
  Bills: a bill is consultancy when the PAYEE looks like a consultant firm, or the
  bill's own work_description says consultancy / DPR. The bill's
  work_order_title is NOT used: on contractor bills it often carries the
  consultant's work-order title for the same job.
  Tenders: kind = dpr (DPR / detailed project report), pmc (project management),
  or other_consultancy (any other consultancy title).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from consultant_papers import consultant_work_orders, is_consultant_report  # noqa: E402

HERE = Path(__file__).resolve().parent
PED = HERE.parent.parent                 # ped-map/
sys.path.append(str(Path(__file__).resolve().parents[2]))  # repo, for ped.config
from ped import config  # noqa: E402
from ped.rules import dedupe_bills, iso_text, parse_iso_dates as iso, rupee_col  # noqa: E402
ROOT = config.DATA_DIR                   # outside the repo; see ped/config.py
EXT = PED / "data/lists/extracted"
AS_OF = pd.Timestamp("2026-10-31")

PAYEE_CONSULT = re.compile(r"consult|associates|architect|design", re.I)
TEXT_CONSULT = re.compile(r"consultan|\bDPR\b|detailed project report|project management", re.I)
TENDER_DPR = re.compile(r"\bDPR\b|detailed project report|project report", re.I)
TENDER_PMC = re.compile(r"\bPMC\b|project management", re.I)
TENDER_CONSULT = re.compile(r"consultan", re.I)


def tender_kind(title: str) -> str | None:
    if TENDER_DPR.search(title):
        return "dpr"
    if TENDER_PMC.search(title):
        return "pmc"
    if TENDER_CONSULT.search(title):
        return "other_consultancy"
    return None

WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
         "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
         "eighteen": 18, "twenty four": 24}
UNIT_DAYS = {"day": 1, "week": 7, "month": 30, "year": 365}


def period_days(text) -> int | None:
    """'3 Months', '90-Days', '9 (Nine) months including monsoon', 'Nine Months'."""
    if not isinstance(text, str):
        return None
    t = text.lower().replace("-", " ")
    m = re.search(r"(\d+)\s*(?:\([a-z ]+\)\s*)?(day|week|month|year)", t)
    if m:
        return int(m.group(1)) * UNIT_DAYS[m.group(2)]
    for word, n in sorted(WORDS.items(), key=lambda kv: -len(kv[0])):
        m = re.search(rf"\b{word}\s*(day|week|month|year)", t)
        if m:
            return n * UNIT_DAYS[m.group(1)]
    return None


def d2s(x):
    return None if pd.isna(x) else x.strftime("%Y-%m-%d")


def main() -> None:
    jobs = pd.read_csv(PED / "data/lists/road_job_list_v1.csv")
    jobs = jobs[jobs.status.isin(["Road", "Mixed road package"])]
    jobs = jobs.set_index("job_number")

    cc = pd.read_csv(EXT / "02_completion_certificate.csv", low_memory=False)
    w7 = pd.read_csv(EXT / "04_work_order_wo7.csv", low_memory=False)
    w6 = pd.read_csv(EXT / "05_agreement_wo6.csv", low_memory=False)
    rh = pd.read_csv(EXT / "01_road_history.csv", low_memory=False)

    # A DPR or project-management consultant's completion report and work
    # order print the road job's number but are about the consultancy.
    # Found 27 Nov 2026 on 131-23-000002. Leave those out (consultant_papers.py).
    paid0 = pd.read_parquet(ROOT / "data/payments_live.parquet", columns=["job_number", "gross_amount"])
    paid0 = pd.to_numeric(paid0.gross_amount, errors="coerce").groupby(paid0.job_number).sum()
    wo_consult = consultant_work_orders(w7.astype(str).replace("nan", None), cc.astype(str).replace("nan", None),
                                        w6.astype(str).replace("nan", None), paid0)
    w7 = w7[[(j, f) not in wo_consult for j, f in zip(w7.job_number, w7.filename)]]
    cc = cc[~cc.work_name_on_page.map(is_consultant_report)]
    w6 = w6[~w6.work_name_on_page.map(is_consultant_report)]
    cc = cc.assign(s=iso(cc.commencement_date), f=iso(cc.completion_date))
    g_cc = cc.groupby("job_number").agg(cc_start=("s", "min"), finish=("f", "max"))
    g_wo = w7.assign(d=iso(w7.wo_date)).groupby("job_number").d.min().rename("wo_date")
    g_p = (w6.assign(p=w6.completion_period.map(period_days))
             .groupby("job_number").p.max().rename("promised_days"))
    g_dlp = (w6.assign(p=w6.defect_liability_period.map(period_days))
               .groupby("job_number").p.max().rename("agreement_dlp_days"))
    rh = rh.assign(to=pd.to_datetime(rh.dlp_to, errors="coerce", format="mixed", dayfirst=False),
                   ext=pd.to_numeric(rh.extension_days, errors="coerce"))
    g_rh = rh.groupby("job_number").agg(dlp_to=("to", "max"), extension_days=("ext", "max"))

    d = jobs[["key_warning"]].join([g_cc, g_wo, g_p, g_dlp, g_rh])
    d["start"] = d.cc_start.fillna(d.wo_date)
    d["start_source"] = d.cc_start.notna().map({True: "completion_certificate", False: "work_order"})
    d.loc[d.start.isna(), "start_source"] = None

    # ---- payments: DPR / consultancy bills -------------------------------------
    pay = pd.read_parquet(ROOT / "data/payments_live.parquet",
                          columns=["job_number", "contractor_name", "work_description", "gross_amount",
                                   "bill_type", "rtgs_date", "rtgs_number"])
    pay = pay[pay.job_number.isin(jobs.index)].copy()
    # Count each bill once, by the same rule as build_site.py (ped.rules).
    pay["gross"] = rupee_col(pay.gross_amount)
    pay["paid_on"] = pay.rtgs_date.map(iso_text)
    pay = dedupe_bills(pay)
    pay["g"] = pay["gross"]
    pay["consult"] = (pay.contractor_name.astype(str).str.contains(PAYEE_CONSULT)
                      | pay.work_description.astype(str).str.contains(TEXT_CONSULT))
    g_pay = pay.groupby("job_number").apply(
        lambda x: pd.Series({"paid_rs": int(x.g.sum()),
                             "consultancy_rs": int(x.loc[x.consult, "g"].sum()),
                             "consultancy_payees": sorted(set(x.loc[x.consult, "contractor_name"].astype(str).str.strip()))}),
        include_groups=False)
    d = d.join(g_pay)

    records, reread = [], []
    for job, r in d.iterrows():
        rec = {"job_number": job, "key_warning": None if pd.isna(r.key_warning) else r.key_warning}
        ext = 0 if pd.isna(r.extension_days) else int(r.extension_days)
        # on time
        why = None
        if pd.isna(r.start):
            why = "no start date"
        elif pd.isna(r.finish):
            why = "no completion certificate date"
        elif pd.isna(r.promised_days):
            why = "no promised period on the agreement"
        bad = None
        if why is None:
            if r.finish < r.start:
                bad = "finish before start"
            elif (r.finish - r.start).days > 3 * 365:
                bad = "took over 3 years: check dates"
            elif r.start.year < 2018:
                bad = "start before 2018"
        if bad:
            why = bad
            reread.append({"job_number": job, "reason": bad, "start": d2s(r.start),
                           "start_source": r.start_source, "finish": d2s(r.finish)})
        rec.update({"start": d2s(r.start), "start_source": r.start_source,
                    "promised_days": None if pd.isna(r.promised_days) else int(r.promised_days),
                    "extension_days": ext, "finish": d2s(r.finish)})
        if why is None:
            due = r.start + pd.Timedelta(days=int(r.promised_days) + ext)
            late = (r.finish - due).days
            rec.update({"due": d2s(due), "days_late": max(late, 0),
                        "on_time": "on_time" if late <= 0 else "late", "on_time_reason": None})
        else:
            rec.update({"due": None, "days_late": None, "on_time": "cannot_tell", "on_time_reason": why})
        # DLP
        dlp_to, src = r.dlp_to, "road_history"
        if pd.isna(dlp_to) or not (2018 <= dlp_to.year <= 2035):
            dlp_to, src = None, None
            if pd.notna(r.finish) and pd.notna(r.agreement_dlp_days):
                dlp_to = r.finish + pd.Timedelta(days=int(r.agreement_dlp_days))
                src = "estimated"       # CC finish + DLP length on the agreement
        if dlp_to is None:
            rec.update({"dlp_to": None, "dlp_status": "unknown", "dlp_source": None})
        else:
            rec.update({"dlp_to": d2s(dlp_to), "dlp_source": src,
                        "dlp_status": "active" if dlp_to >= AS_OF else "expired",
                        "dlp_days_left": max((dlp_to - AS_OF).days, 0)})
        # DPR / consultancy
        rec.update({"paid_rs": None if pd.isna(r.paid_rs) else int(r.paid_rs),
                    "consultancy_rs": 0 if pd.isna(r.consultancy_rs) else int(r.consultancy_rs),
                    "consultancy_payees": r.consultancy_payees if isinstance(r.consultancy_payees, list) else []})
        records.append(rec)

    # ---- tenders that are DPR / consultancy contracts -------------------------
    t = pd.read_parquet(ROOT / "data/tenders_2026-10-29.parquet",
                        columns=["tenderNumber", "slug", "title", "department", "value",
                                 "publishedDate", "status", "year"])
    t = t[t.department.astype(str).str.contains("BBMP|Bruhat|Greater Bengaluru|City Corporation", case=False)]
    t = t.assign(kind=t.title.astype(str).map(tender_kind))
    dpr_t = t[t.kind.notna()]
    dpr_tenders = [{"kind": x.kind, "tender_number": x.tenderNumber, "title": x.title, "department": x.department,
                    "value_rs": None if pd.isna(x.value) else int(round(float(x.value))),
                    "published": str(x.publishedDate)[:10], "status": x.status,
                    "link": "https://tendersir.bengawalk.com/tender/" + str(x.slug)}
                   for x in dpr_t.itertuples()]

    df = pd.DataFrame(records)
    summary = {
        "as_of": d2s(AS_OF), "jobs": len(df),
        "on_time": df.on_time.value_counts().to_dict(),
        "cannot_tell_reasons": df.loc[df.on_time == "cannot_tell", "on_time_reason"].value_counts().to_dict(),
        "late_days_median": None if (df.on_time == "late").sum() == 0 else int(df.loc[df.on_time == "late", "days_late"].median()),
        "start_source": df.start_source.value_counts().to_dict(),
        "dlp_status": df.dlp_status.value_counts().to_dict(),
        "dlp_by_source": df.groupby(df.dlp_source.fillna("unknown")).dlp_status.value_counts().unstack(fill_value=0).to_dict("index"),
        "dlp_active_ending_within_183_days": int(((df.dlp_status == "active") & (df.dlp_days_left <= 183)).sum()),
        "consultancy_jobs": int((df.consultancy_rs > 0).sum()),
        "consultancy_rs": int(df.consultancy_rs.sum()),
        "consultancy_tenders_by_kind": dpr_t.kind.value_counts().to_dict(),
        "dpr_tenders_by_year": dpr_t[dpr_t.kind == "dpr"].year.astype(str).value_counts().sort_index().to_dict(),
        "reread_targets": len(reread),
    }
    for name, obj in [("delivery.json", records), ("dpr_tenders.json", dpr_tenders),
                      ("summary.json", summary), ("reread_targets.json", reread)]:
        (HERE / name).write_text(json.dumps(obj, indent=1, ensure_ascii=False, default=str))
    print(json.dumps(summary, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
