#!/usr/bin/env python3
"""Re-read every WB-RH PDF for a job flagged by gap_check.py, with the
current (correct) prompt, and write one fresh file per job into
rh_extracted_current/.

Unlike extract_testset.py, this is driven by JOB NUMBER against
data/documents.json - not by an anonymized local PDF cache - because the
BBMP portal itself has been down since 5 Sep 2025 and documents.json (built
from an earlier scrape) is the only remaining source of these files' URLs.

    python3 gap_reextract.py 204-24-000002          # one job
    python3 gap_reextract.py --from-report          # every gap_check job
    python3 gap_reextract.py --from-report --limit 2   # first N, for a test
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import extract_testset as X  # reuse PROMPT, call_model, repair_json, cross_check

DOCUMENTS = ROOT.parent / "data" / "documents.json"
REPORT = ROOT / "gap_check" / "report.json"
RAW = ROOT / "gap_check" / "raw2"
OUT = ROOT / "rh_extracted_current"
PNG = ROOT / "testset_png2"

RAW.mkdir(parents=True, exist_ok=True)
PNG.mkdir(parents=True, exist_ok=True)

UA = "ped-road-history-gap-reextract/1.0 (public expenditure research)"
STOP_CODES = {429, 503, 502, 403}


def jobs_from_report() -> list[str]:
    report = json.loads(REPORT.read_text())
    jobs = {g["job"] for g in report["missing_sheets"]}
    jobs |= {g["job"] for g in report["old_schema_sheets"]}
    return sorted(jobs)


def rh_pdfs_for(job: str) -> list[dict]:
    docs = json.loads(DOCUMENTS.read_text())["documents"]
    return [d for d in docs.get(job, [])
            if d.get("slot") == "WB-RH" and not d.get("looks_empty")
            and d.get("filename", "").lower().endswith(".pdf")]


def fetch(job: str, doc: dict, idx: int) -> Path | None:
    dest = RAW / f"{job}__{idx}.pdf"
    if dest.exists() and dest.stat().st_size > 200:
        return dest
    delay = 4
    for attempt in range(3):
        proc = subprocess.run(
            ["curl", "-ksL", "--max-time", "90", "-A", UA,
             "-w", "%{http_code}", "-o", str(dest), doc["url"]],
            capture_output=True, text=True,
        )
        code = (proc.stdout or "").strip()[-3:]
        try:
            code = int(code)
        except ValueError:
            code = 0
        if code in STOP_CODES:
            print(f"  ! blocked ({code}) fetching {doc['filename']} — stopping")
            return None
        if code == 200 and dest.exists() and dest.stat().st_size > 200:
            time.sleep(0.4)
            return dest
        if attempt < 2:
            time.sleep(delay)
            delay *= 2
    print(f"  ! failed to fetch {doc['filename']}")
    return None


def render(pdf: Path, tag: str) -> list[Path]:
    import fitz
    target = PNG / tag
    target.mkdir(parents=True, exist_ok=True)
    existing = sorted(target.glob("p*.png"), key=lambda p: int(p.stem[1:]))
    if existing:
        return existing
    doc = fitz.open(pdf)
    pages = []
    for i in range(len(doc)):
        p = target / f"p{i + 1}.png"
        doc[i].get_pixmap(dpi=X.DPI).save(p)
        pages.append(p)
    doc.close()
    return pages


def process_job(job: str) -> str:
    target = OUT / f"reread-{job}.json"
    pdfs = rh_pdfs_for(job)
    if not pdfs:
        return "no_pdf_found"

    all_sheets = []
    sources = []
    for idx, doc in enumerate(pdfs):
        dest = fetch(job, doc, idx)
        if dest is None:
            return "fetch_blocked"
        sources.append(doc["filename"])
        try:
            pages = render(dest, f"{job}__{idx}")
        except Exception as exc:
            print(f"  ! render failed for {doc['filename']}: {str(exc)[:80]}")
            continue
        if not pages:
            continue
        try:
            sheets = X.call_model(pages)
        except Exception as exc:
            print(f"  ! model call failed for {doc['filename']}: {str(exc)[:80]}")
            continue
        for s in sheets:
            if s.get("is_road_history_sheet"):
                s["road"] = X.cross_check(s)
            all_sheets.append(s)

    if not all_sheets:
        return "no_sheets_read"

    target.write_text(json.dumps({
        "file": " + ".join(sources),
        "job_from_filename": job,
        "n_sheets": len(all_sheets),
        "sheets": all_sheets,
        "_source": "gap_reextract.py — re-read from documents.json's WB-RH "
                   "URLs with the corrected prompt",
    }, indent=1))
    return f"wrote {len(all_sheets)} sheet(s)"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("jobs", nargs="*")
    ap.add_argument("--from-report", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    jobs = list(args.jobs)
    if args.from_report:
        jobs = jobs_from_report()
    if not jobs:
        sys.exit("no jobs given — pass job numbers or --from-report")
    if args.limit:
        jobs = jobs[: args.limit]

    print(f"processing {len(jobs)} job(s)")
    tally = {}
    for job in jobs:
        target = OUT / f"reread-{job}.json"
        if target.exists():
            print(f"{job}  already done, skipping")
            continue
        result = process_job(job)
        tally[result] = tally.get(result, 0) + 1
        print(f"{job}  {result}")

    print("\ntally:", tally)


if __name__ == "__main__":
    main()
