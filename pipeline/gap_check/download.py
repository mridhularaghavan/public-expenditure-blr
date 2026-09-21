#!/usr/bin/env python3
"""Download + SHA-256 the WB-RH files for the 24 jobs flagged as having an
un-extracted Road History sheet. Same polite-fetch pattern as rh_pilot.py:
low concurrency, curl with -k (BBMP's cert doesn't match its host), retries
with backoff, and a hard stop on any 429/502/503/403.
"""
from __future__ import annotations

import concurrent.futures as cf
import hashlib
import json
import subprocess
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "raw"
ROWS = json.loads((ROOT / "to_download.json").read_text())

PARALLEL = 3
TIMEOUT = 90
RETRIES = 3
BACKOFF = 4
POLITE_DELAY = 0.4
MIN_BYTES = 200  # a real 404 page is ~283 bytes; we keep it and label it, not skip it
UA = "ped-road-history-gap-check/1.0 (public expenditure research; contact: repo owner)"
STOP_CODES = {429, 503, 502, 403}


def dest_for(i: int, row: dict) -> Path:
    ext = row["ext"] or "bin"
    return RAW / f"{i:03d}.{ext}"


def fetch_one(i: int, row: dict) -> tuple[int, str, int]:
    dest = dest_for(i, row)
    if dest.exists() and dest.stat().st_size > 0:
        return i, "cached", dest.stat().st_size

    delay = BACKOFF
    for attempt in range(RETRIES):
        proc = subprocess.run(
            ["curl", "-ksL", "--max-time", str(TIMEOUT),
             "-A", UA,
             "-w", "%{http_code}",
             "-o", str(dest), row["url"]],
            capture_output=True, text=True,
        )
        code_txt = (proc.stdout or "").strip()[-3:]
        try:
            code = int(code_txt)
        except ValueError:
            code = 0

        if code in STOP_CODES:
            return i, "blocked", 0
        if code == 200 and dest.exists():
            time.sleep(POLITE_DELAY)
            return i, "ok", dest.stat().st_size
        if code == 404:
            return i, "404", dest.stat().st_size if dest.exists() else 0

        if attempt < RETRIES - 1:
            time.sleep(delay)
            delay *= 2

    return i, "failed", 0


def main() -> None:
    RAW.mkdir(exist_ok=True)
    print(f"fetching {len(ROWS)} files, {PARALLEL} at a time")

    tally = Counter()
    stop = False
    with cf.ThreadPoolExecutor(max_workers=PARALLEL) as pool:
        futures = {pool.submit(fetch_one, i, row): i for i, row in enumerate(ROWS)}
        try:
            for fut in cf.as_completed(futures):
                i, status, size = fut.result()
                tally[status] += 1
                ROWS[i]["fetch_status"] = status
                ROWS[i]["bytes"] = size
                if status == "blocked" and not stop:
                    stop = True
                    print("\n!! server backed us off — stopping. re-run to resume.")
                    for f in futures:
                        f.cancel()
                    break
        except KeyboardInterrupt:
            print("\ninterrupted — progress saved")

    for i, row in enumerate(ROWS):
        dest = dest_for(i, row)
        if dest.exists() and dest.stat().st_size > 0:
            row["sha256"] = hashlib.sha256(dest.read_bytes()).hexdigest()
        else:
            row["sha256"] = None

    (ROOT / "downloaded.json").write_text(json.dumps(ROWS, indent=1))
    print("\nfetch tally:", dict(tally))


if __name__ == "__main__":
    main()
