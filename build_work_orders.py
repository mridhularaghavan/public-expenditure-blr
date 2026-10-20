#!/usr/bin/env python3
"""
Build data/work_orders.json: the official work-order register and the tender
numbers printed on the work orders, for every road job read so far.

    python3 build_work_orders.py

INPUTS (outside the repo, made by pipeline/wo_register/):
    out/wo_register/work_order_register.csv   one row per distinct work order
    out/wo_register/tender_links_wo7.csv      WORK_INDENT printed on WO-7
    out/wo_register/text_indents.csv          WORK_INDENT in WO-4 / WO-9 text layers
    data/tenders.parquet                      KPPP workbook, to check every indent

RULES
* A tender is kept only when its indent exists in the KPPP workbook.
* "high" needs the job number printed on the same work order to match the job.
* A job with no tender here is not evidence the work had no tender.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
from collections import Counter
from datetime import date
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
WO = Path(os.environ.get("WO_OUT", HERE.parent / "out" / "wo_register"))
TENDERS = HERE.parent / "data" / "tenders.parquet"
OUT = HERE / "data" / "work_orders.json"
PREFIX = re.compile(r"\b(BBMP|BWCC|BWSSB)\s*/\s*(20\d\d-\d\d)\s*/\s*([A-Z]{1,3})\s*/?\s*"
                    r"W\s*O\s*R\s*K\s*[_ ]?\s*I\s*N\s*D\s*E\s*N\s*T\s*[-:]?\s*(\d{1,6})", re.I)


def clean(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return v


def rupees(v):
    v = clean(v)
    try:
        return int(round(float(v))) if v is not None else None
    except (TypeError, ValueError):
        return None


def main() -> None:
    reg = pd.read_csv(WO / "work_order_register.csv", dtype={"wo_serial": str})
    wo7 = pd.read_csv(WO / "tender_links_wo7.csv", dtype={"indent": str})
    txt = pd.read_csv(WO / "text_indents.csv", dtype={"indent": str})

    t = pd.read_parquet(TENDERS, columns=["tenderNumber", "title", "estimatedValue",
                                          "publishedDate", "status"])
    # WORK_INDENT is a per-department counter: 3614 is BBMP/2024-25/OW and also
    # BBMP/2012-13/WS and BWSSB/2017-18/WS. Match on the printed prefix too.
    parts = t.tenderNumber.str.extract(PREFIX)
    t = t.assign(org=parts[0].str.upper(), fy=parts[1], dept=parts[2].str.upper(), ind=parts[3])
    t = t[t.ind.notna()].sort_values("publishedDate")
    kppp = {ind: g for ind, g in t.groupby("ind")}
    skipped = []

    jobs: dict[str, dict] = {}

    for r in reg[reg.work_order_number.notna()].itertuples():
        j = jobs.setdefault(r.job, {"work_orders": [], "tenders": []})
        j["work_orders"].append({
            "number": r.work_order_number,
            "office": clean(r.office),
            "fy": clean(r.wo_fy),
            "serial_blank": pd.isna(r.wo_serial),
            "date": clean(r.wo_date),
            "contractor": clean(r.contractor),
            "approved_amount": rupees(r.approved_amount_rs),
            "job_on_page": clean(r.job_on_page),
            "job_on_page_matches": clean(r.job_on_page_matches),
            "method": "gemini_vision_WO-7_p1-2",
            "source_file": r.filename,
        })

    def add_tender(job, ind, method, confidence, printed):
        g = kppp.get(ind)
        if g is None:
            return
        note = None
        m = PREFIX.search(printed or "")
        if m:
            org, fy, dept = m.group(1).upper(), m.group(2), m.group(3).upper()
            h = g[(g.org == org) & (g.dept == dept)]
            if (h.fy == fy).any():
                h = h[h.fy == fy]
            if h.empty:
                # Letters print BD/PM/RD where KPPP files OW, same year and number.
                # Accept only when org + year + number leaves one tender, filed under OW
                # (the generic code). RD on the letter vs EL in KPPP is a different tender.
                h = g[(g.org == org) & (g.fy == fy)]
                if h.dept.nunique() != 1 or h.dept.iloc[0] != "OW":
                    skipped.append((job, ind, "printed prefix matches no KPPP tender")); return
                note = f"The letter prints department {dept}; KPPP files it under {h.dept.iloc[0]}."
                confidence = "medium" if confidence == "high" else confidence
            g = h
        elif g[["org", "dept", "fy"]].drop_duplicates().shape[0] > 1:
            skipped.append((job, ind, "bare indent shared by several departments")); return
        j = jobs.setdefault(job, {"work_orders": [], "tenders": []})
        base = re.sub(r"/CALL-\d+$", "", g.tenderNumber.iloc[-1], flags=re.I)
        have = next((x for x in j["tenders"] if x["tender_number"].startswith(base)), None)
        if have:
            if method not in have["methods"]:
                have["methods"].append(method)
            rank = {"high": 2, "medium": 1, "low": 0}
            if rank[confidence] > rank[have["confidence"]]:
                have["confidence"] = confidence
                have.pop("note", None)
            return
        last = g.iloc[-1]
        j["tenders"].append({
            "indent": ind,
            "tender_number": last.tenderNumber,
            "calls": list(g.tenderNumber),
            "title": last.title,
            "published": str(last.publishedDate)[:10],
            "estimated_value": rupees(last.estimatedValue),
            "status": last.status,
            "printed_as": printed,
            "methods": [method],
            "confidence": confidence,
            **({"note": note} if note else {}),
        })

    for r in wo7[wo7.in_kppp].itertuples():
        add_tender(r.job, r.indent, "printed on WO-7 work order, read by vision",
                   "high" if r.confidence == "high" else "medium", r.tender_number_printed)
    for r in txt[txt.in_kppp].itertuples():
        url = "https://accounts.bbmp.gov.in/vssIFMS/Files1/" + r.filename
        f = WO / "text" / f"{r.job}__{r.slot}__{hashlib.sha1(url.encode()).hexdigest()[:8]}.txt"
        printed = None
        if f.exists():
            printed = next((m.group(0) for m in PREFIX.finditer(f.read_text()) if m.group(4) == r.indent), None)
        add_tender(r.job, r.indent, f"text layer of {r.slot}", "high", printed)

    for j in jobs.values():
        j["work_orders"].sort(key=lambda w: (w["date"] or "9999", w["number"]))
        if len(j["tenders"]) > 1:
            for x in j["tenders"]:
                x["several"] = True   # this job's documents name more than one tender

    counts = {
        "jobs_read": int(reg.job.nunique()),
        "jobs_with_work_order": sum(1 for j in jobs.values() if j["work_orders"]),
        "work_orders": sum(len(j["work_orders"]) for j in jobs.values()),
        "jobs_with_tender": sum(1 for j in jobs.values() if j["tenders"]),
        "jobs_with_high_tender": sum(1 for j in jobs.values()
                                     if any(x["confidence"] == "high" for x in j["tenders"])),
    }
    doc = {
        "generated": date.today().isoformat(),
        "scope": "Road jobs FY 2022-23 to 2025-26 that have a document list in job_codes "
                 f"({counts['jobs_read']} of about 2,105).",
        "source": "WO-7 Work Order letters, first 2 pages read by Gemini; WO-4 and WO-9 "
                  "text layers. Every tender indent checked against the KPPP workbook.",
        "caveat": "Read from scanned letters by a model. A work-order number is copied as "
                  "printed; some print the serial blank. A job with no tender here is not "
                  "evidence the work had no tender.",
        "counts": counts,
        "jobs": dict(sorted(jobs.items())),
    }
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
    print(counts, f"{OUT.stat().st_size / 1e6:.2f} MB")
    print(f"skipped {len(skipped)} indent hits:", Counter(x[2] for x in skipped))


if __name__ == "__main__":
    main()
