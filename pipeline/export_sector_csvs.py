#!/usr/bin/env python3
"""Non-road sectors: one CSV per sector, one row per job, every field read.

    python3 pipeline/export_sector_csvs.py

Run from ped-map. Same layout as sheet 1 of the roads workbook
(export_roads_workbook.py). Writes ped-map/data/lists/extracted/sectors/:
    1_parks.csv, 2_lakes.csv, 3_drains.csv, 4_streetlights.csv,
    5_water_supply_borewells.csv
Columns: job and bill fields first, then one block per document type,
by prefix: WO7 Work Order letter, WO6 Agreement, WO9 Tender notification,
WO2 Administrative sanction, CC Completion Certificate. Several documents of
one type: values joined with " | ". Blank = not read or not printed; that is
not evidence the document does not exist.

Sources (read by Gemini on the other Mac):
    pipeline/parks_lakes/   Parks; Lakes. Jobs from
                            out/road_job_list/job_categories_v1.csv (159, 359).
    pipeline/sectors_next/  Drains; Streetlights; Water supply and borewells.
                            Jobs = primary_sector in
                            data/lists/sector_job_list_v1.csv (605, 408, 372).

Rows in 01-05: one per document read. A job with no document of that type
gets one row, read_status = "no document read". That is not evidence the
document does not exist. A file seen twice for one job is one row. A file
shared with another job is copied from that job's read and says so.

Not exported: contractor address (WO-6), anything from WO-11/12/13.
Amounts are as the model read them: they can be 10x or 1000x off (lakhs).
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

PIPE = Path(__file__).resolve().parent
MAP = PIPE.parent
TOP = MAP.parent
OUT = MAP / "data" / "lists" / "extracted" / "sectors"
SECTOR_LIST = MAP / "data" / "lists" / "sector_job_list_v1.csv"
OLD_CATS = TOP / "out" / "road_job_list" / "job_categories_v1.csv"

SECTORS = [  # folder, category name in the run, run folder, job list
    ("1_parks", "Parks, trees and landscaping", "parks_lakes", "old"),
    ("2_lakes", "Lakes and water bodies", "parks_lakes", "old"),
    ("3_drains", "Drains, SWD and flood control", "sectors_next", "new"),
    ("4_streetlights", "Streetlights, electrical works and signs", "sectors_next", "new"),
    ("5_water_supply_borewells", "Water supply and borewells", "sectors_next", "new"),
]

DOCS = [  # file, slot, fields in order
    ("01_work_order_wo7.csv", "WO-7",
     ["work_order_number", "work_order_date", "issuing_office", "agreement_number",
      "agreement_date", "contractor_name", "tender_approved_amount",
      "percentage_above_below_sr", "tender_number_on_page", "tender_notification_number",
      "job_number_on_page", "asset_name"]),
    ("02_agreement_wo6.csv", "WO-6",
     ["agreement_no", "agreement_date", "agreement_value", "rate_vs_estimate",
      "contractor_name", "work_order_no", "tender_number_on_page", "work_indent",
      "tender_notification_number", "completion_period", "defect_liability_period",
      "signed_for_bbmp_by", "job_number_on_page", "work_name_on_page", "asset_name",
      "remarks"]),
    ("03_tender_notification_wo9.csv", "WO-9",
     ["tender_number_on_page", "work_indent", "tender_notification_number", "notification_date",
      "package", "estimated_value", "issued_by", "job_number_on_page",
      "work_name_on_page", "asset_name", "remarks"]),
    ("04_admin_sanction_wo2.csv", "WO-2",
     ["sanction_order_number", "sanction_date", "sanctioning_authority",
      "estimate_amount", "sanctioned_amount", "budget_head", "ward_on_page",
      "request_source", "request_reference", "reason_stated", "reason_text",
      "main_items", "job_number_on_page", "work_name_on_page", "asset_name", "remarks"]),
    ("05_completion_certificate.csv", "WB-CC",
     ["commencement_date", "completion_date", "sanctioned_amount", "agreement_amount",
      "final_cost", "excess_amount", "savings_amount", "excess_or_saving_text",
      "quality_certified", "contractor_name", "work_order_no", "job_number_on_page",
      "work_name_on_page", "asset_name", "remarks"]),
]

JOB_COLS = ["job_number", "sector", "sector_in_current_list", "ward_number",
            "ward_scheme", "ward_name", "zone", "work_name", "contractors",
            "n_bills", "gross_paid_rs", "has_document_list", "work_order_number",
            "tender_number", "tender_method", "tender_confidence"]
DOC_KEYS = ["job_number", "sector", "ward_number", "ward_name", "work_name",
            "tender_number"]  # tender_number = linked tender; printed one is *_on_page
RENAME = {"job_number": "job_number_on_page", "tender_number": "tender_number_on_page", "work_name": "work_name_on_page",
          "ward": "ward_on_page", "sanction_authority": "sanctioning_authority",
          "sanction_ing_authority": "sanctioning_authority",
          "tender_indent": "work_indent",
          "percentage_above_below_serial_rate": "percentage_above_below_sr"}
CONF = ["high", "medium", "low"]
PREFIX = {"WO-7": "WO7", "WO-6": "WO6", "WO-9": "WO9", "WO-2": "WO2", "WB-CC": "CC"}


def read_csv(p: Path) -> list[dict]:
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def join(values) -> str:
    seen = []
    for v in values:
        v = str(v if v is not None else "").strip()
        if v and v not in seen:
            seen.append(v)
    return " | ".join(seen)


def cell(v):
    return json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v


def main() -> None:
    bills = {r["job_number"]: r for r in read_csv(SECTOR_LIST)}
    old = defaultdict(list)
    for r in read_csv(OLD_CATS):
        old[r["category"]].append(r["job_number"])
    runs = {p: json.loads((PIPE / p / "state.json").read_text())
            for p in ("parks_lakes", "sectors_next")}
    links = {p: json.loads((PIPE / p / "tender_links.json").read_text()) for p in runs}
    summary = {}

    for folder, cat, run, src in SECTORS:
        jobs = sorted(old[cat]) if src == "old" else \
            sorted(j for j, r in bills.items() if r["primary_sector"] == cat)
        state = runs[run]
        recs = [r for r in state.values() if r["category"] == cat and r["job"] in set(jobs)]
        with_list = {r["job"] for r in recs}

        # one row per (job, slot, file); a shared file copies its first read
        docs = defaultdict(list)
        seen = set()
        for r in sorted(recs, key=lambda r: (r["job"], r["slot"], r["filename"])):
            if (r["job"], r["slot"], r.get("sha")) in seen and r.get("sha"):
                continue
            seen.add((r["job"], r["slot"], r.get("sha")))
            src_r, status = r, "read"
            if r.get("read") == "duplicate":
                src_r = state.get(r.get("duplicate_of"), {})
                hops = 0
                while src_r.get("read") == "duplicate" and hops < 5:
                    src_r, hops = state.get(src_r.get("duplicate_of"), {}), hops + 1
                other, oslot = src_r.get("job"), src_r.get("slot")
                if other == r["job"] and oslot == r["slot"]:
                    continue  # same file under another name for this job
                status = f"same file as job {other}, read as {oslot}"
                if oslot != r["slot"]:
                    status += "; fields of this sheet left blank"
            d = src_r.get("doc")
            if r.get("download") == "missing" or src_r.get("download") == "missing":
                status, d = "file missing on BBMP server", None
            elif not isinstance(d, dict) or "error" in d or src_r.get("read") not in ("ok",):
                status, d = "read failed", None
            if d and src_r.get("slot") != r["slot"]:
                d = {}  # read with another sheet's questions; its answers do not fit here
            row = {"filename": r["filename"], "url": r["url"], "read_status": status,
                   "document_type": (d or {}).get("document_type")}
            for k, v in (d or {}).items():
                if k in ("contractor_address", "document_type", "text_is_summary",
                         "defect_liability_pki"):
                    continue
                row[RENAME.get(k, k)] = cell(v)
            docs[(r["job"], r["slot"])].append(row)

        # key columns
        wo = defaultdict(list)
        for (job, slot), rows in docs.items():
            if slot == "WO-7":
                wo[job] += [x.get("work_order_number") for x in rows]
        keys = {}
        for job in jobs:
            b = bills.get(job, {})
            tl = links[run].get(job) or []
            best = min(tl, key=lambda x: CONF.index(x["confidence"])) if tl else None
            keys[job] = {
                "job_number": job, "sector": cat,
                "sector_in_current_list": b.get("primary_sector", ""),
                **{k: b.get(k, "") for k in ("ward_number", "ward_scheme", "ward_name",
                                            "zone", "contractors", "n_bills", "gross_paid_rs")},
                "ward_number": str(b.get("ward_number", "")).removesuffix(".0"),
                "work_name": b.get("descriptions", ""),
                "has_document_list": "yes" if job in with_list else "no",
                "work_order_number": join(wo.get(job, [])),
                "tender_number": join(x["tender_number"] for x in tl
                                      if best and x["confidence"] == best["confidence"]),
                "tender_method": best["method"] if best else "",
                "tender_confidence": best["confidence"] if best else ""}

        # one row per job; each document type's fields side by side,
        # several documents of one type joined with " | " (as the roads workbook)
        s = {"jobs": len(jobs), "with_document_list": len(with_list),
             "tender_linked": sum(1 for j in jobs if keys[j]["tender_number"])}
        cols = list(JOB_COLS)
        for _, slot, fields in DOCS:
            p = PREFIX[slot]
            cols += [f"{p}: documents read", f"{p}: filename", f"{p}: url",
                     f"{p}: document_type", *(f"{p}: {c}" for c in fields)]
        out_rows = []
        for job in jobs:
            row = dict(keys[job])
            for _, slot, fields in DOCS:
                p = PREFIX[slot]
                got = [x for x in docs.get((job, slot), [])
                       if any(x.get(c) not in (None, "") for c in fields)]
                row[f"{p}: documents read"] = len(got)
                for c in ["filename", "url", "document_type", *fields]:
                    row[f"{p}: {c}"] = join(x.get(c) for x in got)
                s.setdefault(slot, {"jobs_with_doc": 0, "documents": 0})
                s[slot]["jobs_with_doc"] += bool(got)
                s[slot]["documents"] += len(got)
            out_rows.append(row)
        OUT.mkdir(parents=True, exist_ok=True)
        with open(OUT / f"{folder}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(out_rows)
        s["columns"] = len(cols)
        summary[folder] = s

    (OUT / "summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
