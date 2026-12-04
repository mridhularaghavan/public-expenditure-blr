#!/usr/bin/env python3
"""Road works workbook: one Excel file, roads only.

    python3 pipeline/export_roads_workbook.py

Run from ped-map. Writes ../out/roads_workbook/roads_workbook_<today>.xlsx

Sheets
  1 With documents     Road jobs (v1 list of 2,133) that have documents: a
                       document list in job_codes, or a document read from
                       another source (Road History PDFs; letters from the
                       Govindarajanagar test). One row per job. Bill fields, the
                       tender link, and every field read from the five
                       document types. Several documents of one type: values
                       joined with " | ".
  2 No documents       The other road jobs. Bill fields only.
  3 Awarded since Apr  Road tenders awarded from 1 Apr 2026, KPPP copy of
                       29 Oct 2026. Same selection rule as
                       pipeline/nit_period_awarded (issuer, WORKS, road topic).
                       Time allowed and repair period only where that run
                       read the tender files (awarded 29 Apr onwards).
  Read me              What each sheet is, and its limits.

Roads only: parks, lakes and playgrounds are left out. Sheets 1 and 2 are the
road list, so they hold no park or lake jobs. Sheet 3 keeps tenders tagged
road; a tender also tagged park or lake says so in a column.

Not exported: contractor phone and email, documents WO-11/12/13, and the
payments work_order_number (an IFMS counter, not the work order).
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd

MAP = Path(__file__).resolve().parent.parent
sys.path.append(str(Path(__file__).resolve().parents[1]))  # repo, for ped.config
from ped import config  # noqa: E402
TOP = config.DATA_DIR
EXT = MAP / "data" / "lists" / "extracted"
ROAD_LIST = MAP / "data" / "lists" / "road_job_list_v1.csv"
JOB_CODES = TOP / "data" / "job_codes.parquet"
TENDERS = TOP / "data" / "tenders_2026-10-29.parquet"
PERIODS = MAP / "pipeline" / "nit_period_awarded" / "tender_periods.json"
SINCE = "2026-04-01"
OUT = TOP / "out" / "roads_workbook" / f"roads_workbook_{date.today().isoformat()}.xlsx"

# Document type -> (file, column prefix). Key columns repeat in every file.
DOCS = {
    "Road History": ("01_road_history.csv", "RH"),
    "Completion Certificate": ("02_completion_certificate.csv", "CC"),
    "Sanction": ("03_sanction.csv", "SAN"),
    "Work Order (WO-7)": ("04_work_order_wo7.csv", "WO7"),
    "Agreement (WO-6)": ("05_agreement_wo6.csv", "WO6"),
}
KEY = ["job_number", "work_name", "work_order_number", "tender_number", "tender_method", "tender_confidence", "read_status"]

BILL_COLS = {
    "job_number": "Job number", "status": "Road list status", "ward_number": "Ward number (bills)",
    "ward_scheme": "Ward map (scheme)", "ward_name": "Ward name (bills)", "zone": "Zone",
    "ddo_names": "Paying office", "contractors": "Payees on the bills", "n_bills": "Bills",
    "gross_paid_rs": "Paid, gross (Rs)", "first_rtgs": "First payment", "last_rtgs": "Last payment",
    "descriptions": "Work description (bills)", "key_warning": "Job number warning",
}


def joined(values) -> str:
    """Distinct non-empty values, in order, joined."""
    seen = []
    for v in values:
        v = "" if pd.isna(v) else str(v).strip()
        if v and v not in seen:
            seen.append(v)
    return " | ".join(seen)


def bills() -> pd.DataFrame:
    r = pd.read_csv(ROAD_LIST, dtype=str)
    r = r[r.status.isin(["Road", "Mixed road package"])]
    assert len(r) == 2133, len(r)
    r = r[list(BILL_COLS)].copy()
    r["n_bills"] = pd.to_numeric(r.n_bills)
    r["gross_paid_rs"] = pd.to_numeric(r.gross_paid_rs).round().astype("Int64")
    return r


def doc_fields() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Wide table of extracted fields per job, and the shared key columns."""
    parts, keys = [], None
    for name, (fn, pre) in DOCS.items():
        d = pd.read_csv(EXT / fn, dtype=str)
        if keys is None:
            keys = d.groupby("job_number")[KEY[1:6]].first()
        read = d[d.read_status == "read"]
        cols = [c for c in d.columns if c not in KEY]
        w = read.groupby("job_number")[cols].agg(joined)
        w.columns = [f"{pre}: {c.removesuffix('.1')}" for c in cols]
        w.insert(0, f"{pre}: documents read", read.groupby("job_number").size())
        parts.append(w)
    return pd.concat(parts, axis=1), keys


def doc_lists() -> pd.DataFrame:
    jc = pd.read_parquet(JOB_CODES, columns=["WO", "document_count", "doctypes_present"])
    jc["WO"] = jc.WO.astype(str).str.strip()
    g = jc.groupby("WO")
    return pd.DataFrame({
        "Documents listed (job_codes)": g.document_count.max(),
        "Document types listed": g.doctypes_present.agg(lambda s: joined(x for v in s.dropna() for x in str(v).split(","))),
    })


def sheet_jobs():
    b = bills()
    fields, keys = doc_fields()
    lists = doc_lists()
    b = b.join(lists, on="job_number")
    has_list = b["Documents listed (job_codes)"].notna()
    any_read = b.job_number.isin(fields.dropna(how="all").index)
    with_docs = has_list | any_read

    k = keys.rename(columns={"work_order_number": "Work order number(s) (WO-7 register)",
                             "tender_number": "KPPP tender number", "tender_method": "Tender link method",
                             "tender_confidence": "Tender link confidence"}).drop(columns="work_name")
    s1 = b[with_docs].join(k, on="job_number").join(fields, on="job_number")
    # No job_codes list: say which documents were read. Road History PDFs
    # come from the separate Road History source; other letters from the
    # Govindarajanagar test (28 Oct).
    read_types = fields[[f"{pre}: documents read" for _, pre in DOCS.values()]].notna()
    names = {f"{pre}: documents read": n for n, (_, pre) in DOCS.items()}
    where = s1.job_number.map(lambda j: "Document list in job_codes" if has_list[b.job_number == j].iloc[0]
                              else "No list in job_codes. Read: " + ", ".join(names[c] for c in read_types.columns if read_types.at[j, c]))
    s1.insert(len(BILL_COLS) + 2, "Where the documents came from", where)
    s2 = b[~with_docs].drop(columns=list(lists.columns)).copy()
    s2["Why no documents"] = "No document list in job_codes, and no document read from another source"
    rename = dict(BILL_COLS)
    return s1.rename(columns=rename), s2.rename(columns=rename)


def sheet_awards() -> pd.DataFrame:
    import sys
    sys.path.insert(0, str(MAP / "pipeline" / "nit_period_awarded"))
    sys.argv = ["x"]
    from run_awarded import ISSUER, sectors, topics  # same rule as the awarded run

    t = pd.read_parquet(TENDERS)
    aw = pd.to_datetime(t.awardedDate, utc=True, errors="coerce")
    t = t[(aw >= pd.Timestamp(SINCE, tz="UTC"))
          & t.department.str.contains(ISSUER, case=False, na=False)
          & t.category.eq("WORKS")].copy()
    t["awarded"] = aw.dt.strftime("%Y-%m-%d")
    t = t.drop_duplicates("tenderNumber")
    t["sec"] = [sectors(topics(x.topicsJson), f"{x.title or ''} {x.description or ''}") for x in t.itertuples()]
    t = t[t.sec.map(lambda s: "road" in s)]
    per = {p["tender_number"]: p for p in json.loads(PERIODS.read_text())}
    win = lambda s: (json.loads(s) or [None])[0] if isinstance(s, str) and s else None
    rows = []
    for x in t.sort_values(["awarded", "tenderNumber"], ascending=[False, True]).itertuples():
        p = per.get(x.tenderNumber)
        read = p is not None
        rows.append({
            "KPPP tender number": x.tenderNumber, "Name of work": x.title, "Issuer": x.department,
            "Also tagged": ", ".join(s for s in x.sec if s != "road"),
            "Published": str(x.publishedDate)[:10], "Awarded": x.awarded,
            "Winning bidder": win(x.biddersJson),
            "KPPP value (Rs)": round(x.value) if pd.notna(x.value) else None,
            "KPPP estimated value (Rs)": round(x.estimatedValue) if pd.notna(x.estimatedValue) else None,
            "Time allowed (days)": p.get("completion_days") if read else None,
            "Time allowed, as printed": p.get("completion_text") if read else None,
            "Time allowed: source line": p.get("completion_source") if read else None,
            "Repair period (days)": p.get("dlp_days") if read else None,
            "Repair period: source line": p.get("dlp_source") if read else None,
            "Start date": "Not in the records",
            "Tender files read": "Yes" if read else ("No: no usable period found" if x.awarded >= "2026-04-29" else "No: awarded before 29 Apr, outside the run"),
            "How read": p.get("method") if read else None, "Confidence": p.get("confidence") if read else None,
            "Tendersir link": f"https://tendersir.bengawalk.com/tender/{x.slug}" if isinstance(x.slug, str) and x.slug else None,
        })
    return pd.DataFrame(rows)


def readme(s1, s2, s3) -> pd.DataFrame:
    lines = [
        ("Roads workbook", f"Built {date.today().isoformat()} by ped-map/pipeline/export_roads_workbook.py"),
        ("Scope", "Roads only. Parks, lakes and playgrounds are left out."),
        ("Road jobs", f"Frozen road-job list v1 (28 Oct 2026): 2,133 jobs, Road + Mixed road package, FY 2023-26. Sheet 1 + Sheet 2 = {len(s1)} + {len(s2)} = {len(s1) + len(s2)}."),
        ("Sheet 1", f"{len(s1)} road jobs with documents. One row per job. Columns by prefix: RH Road History, CC Completion Certificate, SAN Sanction, WO7 Work Order letter, WO6 Agreement. Several documents of one type: values joined with ' | '. A blank field means not read, or not printed. It is not evidence the document does not exist."),
        ("Sheet 1: tender link", f"{s1['KPPP tender number'].notna().sum()} jobs linked to a KPPP tender (WO-7, WO-6, WO-9 and text search). A blank tender does not mean the work skipped tendering."),
        ("Sheet 1: source", f"{(s1['Where the documents came from'] == 'Document list in job_codes').sum()} jobs have a document list in job_codes. {(s1['Where the documents came from'] != 'Document list in job_codes').sum()} have none, but a document was read from another source: Road History PDFs, or letters from the Govindarajanagar test (28 Oct)."),
        ("Sheet 2", f"{len(s2)} road jobs with no documents found: no document list in job_codes, and no document read from another source. Bill fields only."),
        ("Sheet 3", f"{len(s3)} road tenders awarded from 1 Apr 2026 to the KPPP copy of 29 Oct 2026. Selection: issuer BBMP, a city corporation or GBA; category WORKS; topic Road or Footpath and no building, school, toilet, park or health topic. The sector is a keyword match, not a checked fact."),
        ("Sheet 3: time allowed", "Read by text search of KPPP tender files for tenders awarded 29 Apr - 29 Oct 2026. Tenders awarded 1-28 Apr were not in that run. Start dates are not in the records."),
        ("Sheet 3: winning bidder", "The KPPP copy names the winner only, not the other bidders."),
        ("Review status", "Document fields are read by an AI model (Gemini) from scans, with some automatic checks. None is checked by a person yet."),
        ("Money", "Integers in rupees. Paid = gross amount of bills with a payment date, to 31 Jul 2026."),
        ("Job number", "Not unique on its own: see 'Job number warning'. 'Work order number(s)' is from the WO-7 letter, not the payments IFMS counter."),
        ("Left out", "Contractor phone and email; contractor identity papers (WO-11, WO-12, WO-13)."),
    ]
    return pd.DataFrame(lines, columns=["Item", "Note"])


def write(sheets: dict[str, pd.DataFrame]):
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUT, engine="openpyxl") as xw:
        for name, df in sheets.items():
            df.to_excel(xw, sheet_name=name, index=False)
            ws = xw.sheets[name]
            ws.freeze_panes = "B2" if name != "Read me" else "A2"
            for c in ws[1]:
                c.font = Font(bold=True)
                c.alignment = Alignment(wrap_text=True, vertical="top")
            for i, col in enumerate(df.columns, 1):
                n = max([len(str(col))] + [len(str(v)) for v in df[col].head(200)])
                ws.column_dimensions[get_column_letter(i)].width = min(60 if name != "Read me" else 140, max(10, n + 2))
            if name != "Read me":
                ws.auto_filter.ref = ws.dimensions
    print(OUT)


def main():
    s1, s2 = sheet_jobs()
    s3 = sheet_awards()
    write({"1 With documents": s1, "2 No documents": s2, "3 Awarded since Apr 2026": s3, "Read me": readme(s1, s2, s3)})
    print(f"sheet 1: {len(s1)} jobs, {s1['KPPP tender number'].notna().sum()} with a tender")
    print(f"sheet 2: {len(s2)} jobs")
    print(f"sheet 3: {len(s3)} tenders, {(s3['Tender files read'] == 'Yes').sum()} with time allowed read")


if __name__ == "__main__":
    main()
