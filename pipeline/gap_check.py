#!/usr/bin/env python3
"""Find Road History extraction gaps automatically, instead of by chance.

Two ways a job's road data can be silently wrong, found the hard way on
204-24-000002 (20-21 Sep 2026):

  1. MISSING SHEET  - a job has more WB-RH documents than extracted sheets.
     A job can have one Road History PDF per ward/area it touches. The
     extractor has, at times, only ever read one of them.
  2. OLD SCHEMA     - a sheet was read before the header-list / section-3
     street-id split existed (see extract_testset.py's docstring). Its
     street_id field holds the WARD HEADER LIST, not the work's own street,
     so road identity for that sheet is unrecoverable until it is re-read.

This script checks every job currently in scope and reports both, plus any
sheet where the two printed street ids openly disagree (road_identity's
"conflicting_street_ids" case, already computed by build_roads.py). It reads
existing JSON only - no network, no paid model calls - so it costs nothing
to run on every build.

    python3 gap_check.py                 # print + write report.json
    python3 gap_check.py --job 204-24-000002   # just one job
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "ped" / "build")]
import build_roads  # reuse its own dedup logic - see load_sheets()

DOCUMENTS = ROOT / "data" / "documents.json"
EXTRACTED = ROOT / "pipeline" / "rh_extracted_current"
ROADS = ROOT / "data" / "roads.json"
REPORT = ROOT / "pipeline" / "gap_check" / "report.json"

# A sheet extracted with the corrected prompt always carries this key, even
# when its value ends up null. Its absence is the fingerprint of the old
# schema - see build_roads.py's `better_read`.
NEW_SCHEMA_MARKER = "header_street_ids"


def rh_doc_count_per_job() -> dict[str, int]:
    """How many real (non-empty) WB-RH PDFs each job has on file.

    A blank scan or a 404-saved-as-pdf is not a sheet to extract -
    `looks_empty` already screens those out. Separately: 10 of 183 WB-RH
    filenames are .jpg/.jpeg/.png, not .pdf. On inspection (204-24-000002)
    these are a few KB and the exact same filename BBMP reuses across many
    unrelated document slots for that job - a generic placeholder photo,
    not a scanned sheet. Every real extraction so far has come from a PDF,
    so images are excluded here rather than counted as an un-extracted
    sheet. They are a separate, smaller open question, not this gap.
    """
    if not DOCUMENTS.exists():
        return {}
    data = json.loads(DOCUMENTS.read_text())
    counts: dict[str, int] = {}
    for job, docs in data.get("documents", {}).items():
        counts[job] = sum(
            1 for d in docs
            if d.get("slot") == "WB-RH" and not d.get("looks_empty")
            and d.get("filename", "").lower().endswith(".pdf")
        )
    return counts


def attempted_per_job() -> dict[str, int]:
    """How many sheets were ever READ for a job, real Road History or not.

    A WB-RH-labelled PDF is sometimes actually a map, a sketch, or a stray
    signature page - BBMP filing is not perfectly consistent. Once that has
    been read and correctly identified as "not a Road History sheet", it is
    resolved, not a gap - the true gap is a document nobody has looked at
    yet. `extracted_sheets_per_job` (RH-only, deduplicated) cannot tell the
    two apart, so this counts every sheet entry any extraction file returned
    for a job, whatever its verdict, as one attempt on one document.
    """
    counts: dict[str, int] = defaultdict(int)
    if not EXTRACTED.exists():
        return counts
    for f in sorted(EXTRACTED.glob("*.json")):
        doc = json.loads(f.read_text())
        job = doc.get("job_from_filename")
        sheets = doc.get("sheets") or []
        if job:
            counts[job] += len(sheets)
            continue
        for s in sheets:
            j = s.get("job_no")
            if j:
                counts[j] += 1
    return counts


def extracted_sheets_per_job() -> tuple[dict[str, int], list[dict]]:
    """How many road-history sheets exist per job, and which files are on
    the old schema (and so need a re-read, not just a re-count).

    Uses build_roads.load_sheets() rather than reading every file in the
    folder directly, so a stale file already superseded by a better read of
    the same sheet (same job, same segment coordinates) is not counted or
    flagged twice - that dedup is exactly what build_roads.py itself does
    before publishing, so the check should see what the build sees.
    """
    kept, _dupes = build_roads.load_sheets()
    counts: dict[str, int] = defaultdict(int)
    old_schema: list[dict] = []
    for s in kept:
        job = s.get("_job")
        if not job:
            continue
        counts[job] += 1
        if NEW_SCHEMA_MARKER not in s:
            old_schema.append({
                "job": job, "file": s.get("_src"), "sheet_index": s.get("_sheet_index"),
                "reason": "old schema - street_id may be the ward "
                          "header list, not this work's street",
            })
    return counts, old_schema


def conflicting_roads() -> list[dict]:
    if not ROADS.exists():
        return []
    roads = json.loads(ROADS.read_text()).get("roads", [])
    out = []
    for r in roads:
        ident = r.get("identity") or {}
        if ident.get("method") == "conflicting_street_ids":
            out.append({
                "road_id": r["road_id"], "name": r["name"],
                "jobs": sorted({w["job_number"] for w in r["works"]}),
                "note": ident.get("note"),
            })
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--job", help="only report on this job number")
    args = ap.parse_args()

    doc_counts = rh_doc_count_per_job()
    sheet_counts, old_schema = extracted_sheets_per_job()
    attempted_counts = attempted_per_job()

    missing_sheets = []
    for job, n_docs in sorted(doc_counts.items()):
        n_attempted = attempted_counts.get(job, 0)
        if n_attempted < n_docs:
            missing_sheets.append({
                "job": job, "rh_documents": n_docs,
                "sheets_attempted": n_attempted,
                "sheets_confirmed_road_history": sheet_counts.get(job, 0),
                "gap": n_docs - n_attempted,
            })

    conflicts = conflicting_roads()

    if args.job:
        missing_sheets = [g for g in missing_sheets if g["job"] == args.job]
        old_schema = [g for g in old_schema if g["job"] == args.job]
        conflicts = [g for g in conflicts if args.job in g["jobs"]]

    report = {
        "checked": {
            "jobs_with_documents": len(doc_counts),
            "sheets_extracted": sum(sheet_counts.values()),
        },
        "missing_sheets": missing_sheets,
        "old_schema_sheets": old_schema,
        "conflicting_street_ids": conflicts,
    }

    if not args.job:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps(report, indent=1))

    print(f"jobs checked: {report['checked']['jobs_with_documents']}  "
          f"sheets on file: {report['checked']['sheets_extracted']}")
    print(f"\n{len(missing_sheets)} job(s) with an un-read RH document:")
    for g in missing_sheets:
        print(f"  {g['job']}  has {g['rh_documents']} RH doc(s), "
              f"only {g['sheets_attempted']} ever read")

    old_by_file = Counter(g["file"] for g in old_schema)
    print(f"\n{len(old_by_file)} file(s) on the old schema, needing a re-read:")
    for f, n in old_by_file.most_common(10):
        print(f"  {f}  ({n} sheet(s))")
    if len(old_by_file) > 10:
        print(f"  ... and {len(old_by_file) - 10} more")

    print(f"\n{len(conflicts)} road(s) with two disagreeing street ids:")
    for c in conflicts:
        print(f"  {c['road_id']:<10} {c['name'][:30]:<30} {c['note']}")

    if not args.job:
        print(f"\nwrote {REPORT}")


if __name__ == "__main__":
    main()
