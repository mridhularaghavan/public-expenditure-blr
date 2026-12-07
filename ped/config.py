"""Where PED's files live. The one place for paths outside the repo.

The repo holds code and small, reviewed data. Large or private source files
live outside it: bills and job codes carry contractor phones and e-mails, so
they are never committed. Hashes for every source file are in
data/raw/MANIFEST.csv.

Two folders, each set by an environment variable:

    PED_DATA_DIR        holds data/*.parquet, data/wards_raw/, out/
                        default: the folder above this repo (the main Mac layout)
    PED_DOWNLOADS_DIR   holds the Sep 2026 filtered exports
                        (bills-filtered-2026-09-17.xlsx, tenders-filtered-2026-09-17.xlsx)
                        default: ~/Downloads

Scripts in subfolders import this module after adding the repo to sys.path:

    sys.path.append(str(Path(__file__).resolve().parents[N]))   # N = depth to the repo
    from ped import config
"""
from __future__ import annotations

import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def _dir(var: str, default: Path) -> Path:
    v = os.environ.get(var)
    return Path(v).expanduser().resolve() if v else default


DATA_DIR = _dir("PED_DATA_DIR", REPO.parent)
DOWNLOADS_DIR = _dir("PED_DOWNLOADS_DIR", Path.home() / "Downloads")

# A build on the cleaned 5-AC sample (data/sample/, python3 -m ped.build --sample).
# Checks of the city-wide figures (NUMBERS.md) are skipped there; every other check runs.
SAMPLE = os.environ.get("PED_SAMPLE") == "1"
