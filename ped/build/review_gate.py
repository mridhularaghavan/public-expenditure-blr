"""The review gate: jobs marked "Has an issue" on the review page stay off the site.

    from review_gate import held_jobs
    held = held_jobs()          # {job_number: note}

The review page (ped-map/wiki/review.html, served at /wiki/review) exports the marks as
ped-reviews-YYYY-MM-DD.csv. Save the export into 1-aug-ped/review/. The
newest file there wins; it holds every mark the browser has, not just new
ones. Set REVIEWS_CSV to read a different file.

Rules
* mark = "issue"  -> held back. The job is left out of every site file.
* mark = "ok" or no mark -> published as before. An unreviewed job is not
  held: the gate stops known problems, it does not certify the rest.
* No export found -> nothing is held, and the build says so loudly.

The CSV stays OUTSIDE this repo on purpose. Its notes are working
comments, and everything committed here is served by Vercel.
"""
from __future__ import annotations
import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402
# Moved to ped/build/ on 14 Dec 2026. Put the repo folder on the path, so
# `from ped import ...` and sibling imports work when run as a script.
_sys.path[:0] = [p for p in (str(_Path(__file__).resolve().parents[2]), str(_Path(__file__).resolve().parent)) if p not in _sys.path]

import csv
import os
from pathlib import Path

from ped import config

REVIEW_DIR = config.DATA_DIR / "review"


def reviews_file() -> Path | None:
    if os.environ.get("REVIEWS_CSV"):
        return Path(os.environ["REVIEWS_CSV"]).expanduser().resolve()
    found = sorted(REVIEW_DIR.glob("ped-reviews-*.csv"), key=lambda p: p.stat().st_mtime)
    return found[-1] if found else None


def held_jobs(quiet: bool = False) -> dict[str, str]:
    path = reviews_file()
    if path is None or not path.exists():
        if not quiet:
            print(f"   REVIEW GATE OFF: no ped-reviews-*.csv in {REVIEW_DIR}. "
                  "Nothing is held back.")
        return {}
    with open(path, newline="", encoding="utf-8") as f:
        held = {r["job_number"].strip(): (r.get("note") or "").strip()
                for r in csv.DictReader(f) if (r.get("mark") or "").strip() == "issue"}
    if not quiet:
        print(f"   review gate: {len(held)} job(s) held back, from {path.name}")
    return held
