#!/usr/bin/env python3
"""Bring the first extraction run's output into the shape the road builder reads.

WHY THIS EXISTS
---------------
The pilot of 18-19 Sep 2026 read 100 PDFs with an extractor that assumed one
Road History sheet per file. It wrote one flat JSON record per document:

    {"job_no": "058-23-000007", "segments": [...], "dlp_to": "2027-04-03", ...}

We then learned that about one PDF in five holds SEVERAL complete sheets, so
the reader was rewritten to split a document first. Its output wraps the
sheets in an envelope:

    {"file": ..., "job_from_filename": ..., "n_sheets": 2, "sheets": [ {...}, {...} ]}

`build_roads.py` reads only the envelope:

    for s in doc.get("sheets") or []:

An old file has no `sheets` key, so it contributes nothing - silently, with no
error. That is how 50 works from the pilot, including the only three whose
contractors are still liable for defects, disappeared from the map when it was
rebuilt from the later batch.

WHAT THIS DOES, AND WHAT IT DOES NOT
------------------------------------
It puts each old record inside the envelope. Nothing else. The old field names
are already the right ones, and the dates are already ISO, so no value is
touched or renamed.

It cannot invent the four fields the old prompt never asked for:

    street_name           the road's printed name
    significant_landmark  the landmark the sheet calls significant
    road                  the reader's own reading of the road
    header_street_ids     the page-1 list of every street in the ward

Their absence weakens road NAMING for these works - they will be named from
the landmark seen most often along them rather than from the printed name.
It does not weaken road IDENTITY: `street_id`, the one that matters, is
present in the old records.

It also cannot recover what the old reader never saw. Sheets two and after,
inside a multi-sheet PDF, were dropped at read time. Recovering those needs a
re-read, which costs model calls. This script costs none.

    python3 convert_old_extraction.py
    OLD_EXTRACTED=... CONVERTED_OUT=... python3 convert_old_extraction.py
"""

from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _path(var: str, default: Path) -> Path:
    v = os.environ.get(var)
    return Path(v).expanduser().resolve() if v else default


OLD = _path("OLD_EXTRACTED", ROOT / "extracted")
OUT = _path("CONVERTED_OUT", ROOT / "testset_from_pilot")

# Everything the road builder and the sheet reader look for. A record missing
# all of these is not an extraction result at all.
MARKERS = ("job_no", "segments", "is_road_history_sheet", "actual_document_type")


def records_in(doc) -> list[dict]:
    """The old run wrote a bare record per file, except where a document held
    two and the reader returned a list. Accept both, and pass an already
    converted file through untouched."""
    if isinstance(doc, dict) and "sheets" in doc:
        return [s for s in (doc.get("sheets") or []) if isinstance(s, dict)]
    if isinstance(doc, list):
        return [r for r in doc if isinstance(r, dict)]
    if isinstance(doc, dict):
        return [doc]
    return []


def main() -> None:
    if not OLD.exists():
        raise SystemExit(f"{OLD} not found")
    OUT.mkdir(parents=True, exist_ok=True)

    tally = Counter()
    jobs: set[str] = set()
    written = 0

    for f in sorted(OLD.glob("*.json")):
        recs = [r for r in records_in(json.loads(f.read_text()))
                if any(k in r for k in MARKERS)]
        if not recs:
            tally["file was not an extraction result"] += 1
            continue

        for r in recs:
            tally["sheets carried over"] += 1
            if r.get("is_road_history_sheet"):
                tally["of those, road history sheets"] += 1
                if r.get("job_no"):
                    jobs.add(r["job_no"])

        job = next((r.get("job_no") for r in recs if r.get("job_no")), None)
        # Keep the source stem in the name. These documents were downloaded
        # under anonymous names (P004.pdf), so the stem is the only thread
        # back to the original file.
        (OUT / f"pilot-{f.stem}.json").write_text(json.dumps({
            "file": f"{f.stem}.pdf",
            "job_from_filename": job,
            "n_sheets": len(recs),
            "sheets": recs,
            "_converted_from": str(f.relative_to(ROOT)),
        }, indent=1))
        written += 1

    print(f"read  {OLD}")
    print(f"wrote {written} files to {OUT}")
    for k, v in tally.most_common():
        print(f"  {v:>4}  {k}")
    print(f"  {len(jobs):>4}  distinct jobs with a road history sheet")


if __name__ == "__main__":
    main()
