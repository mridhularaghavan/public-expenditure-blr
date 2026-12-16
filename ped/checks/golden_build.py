"""Golden build: does the code rebuild data/site exactly as committed?

For refactors only: a change meant to alter nothing (moving code, renaming).
Not part of CI or of a plain "pytest" run, and not a gate for everyday work.
The everyday check is ped/checks/site_summary.py (the meaning check).

    python3 -m ped.checks.golden_build          (from ped-map; about 30 seconds)
    pytest -m golden                            the same, as a test

Copies the repo's tracked files (as they are on disk, data/site left out) to
a temporary folder, runs the three site builders there as if today were the
date in data/site/meta.json "built", and compares every file with data/site.
Nothing in the repo is written.

Exit 0: identical. Exit 1: files differ (listed). Exit 2: inputs missing.

When a change is meant to alter the site: rebuild, look at what changed,
and commit data/site with the code. This check then passes again.

Needs the build inputs outside the repo (ped/config.py, PED_DATA_DIR):
data/payments_live.parquet, data/tenders_2026-11-01.parquet,
data/tenders.parquet. Check with
    python3 pipeline/data_manifest.py --verify --site
"""
from __future__ import annotations

import argparse
import filecmp
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from ped import config

REPO = config.REPO
SITE = Path("data/site")
# Run in this order: map and promises read what build_site writes.
BUILDERS = ["ped/build/build_site.py", "ped/build/build_map_index.py", "ped/build/build_promises.py"]
INPUTS = ["data/payments_live.parquet", "data/tenders_2026-11-01.parquet", "data/tenders_2026-12-16.parquet",
          "data/tenders.parquet"]

# Runs a builder with date.today() fixed, so dated fields match the committed build.
RUN_ON_DATE = """
import datetime as _dt, runpy, sys
y, m, d = map(int, sys.argv[1].split("-"))
class FixedDate(_dt.date):
    @classmethod
    def today(cls): return cls(y, m, d)
_dt.date = FixedDate
script = sys.argv[2]; sys.argv = [script]
sys.path.insert(0, ".")
runpy.run_path(script, run_name="__main__")
"""


def missing_inputs() -> list[str]:
    return [p for p in INPUTS if not (config.DATA_DIR / p).exists()]


def built_date(site: Path) -> str:
    return json.loads((site / "meta.json").read_text())["built"]


def copy_repo(dest: Path) -> None:
    """Tracked files as they are on disk, without data/site."""
    files = subprocess.run(["git", "-C", str(REPO), "ls-files", "-z"], capture_output=True,
                           check=True).stdout.decode().split("\0")
    for f in files:
        if not f or f.startswith(f"{SITE}/"):
            continue
        src = REPO / f
        if not src.is_file():          # deleted on disk, or a broken link
            continue
        out = dest / f
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, out)


def all_files(root: Path) -> set[str]:
    return {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}


def tracked(folder: Path) -> set[str]:
    """Files git tracks in folder, relative to it (stray local copies are not the site)."""
    out = subprocess.run(["git", "-C", str(REPO), "ls-files", "-z", str(folder.relative_to(REPO))],
                         capture_output=True, check=True).stdout.decode().split("\0")
    return {str(Path(f).relative_to(folder.relative_to(REPO))) for f in out if f}


def compare(want: Path, got: Path) -> dict[str, list[str]]:
    a, b = tracked(want), all_files(got)
    changed = sorted(f for f in a & b if not filecmp.cmp(want / f, got / f, shallow=False))
    return {"changed": changed, "missing": sorted(a - b), "extra": sorted(b - a)}


def build(tmp: Path, day: str) -> None:
    env = {**os.environ, "PED_DATA_DIR": str(config.DATA_DIR)}
    for script in BUILDERS:
        r = subprocess.run([sys.executable, "-c", RUN_ON_DATE, day, script], cwd=tmp, env=env,
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"{script} failed:\n{r.stderr[-3000:]}")


def run() -> dict[str, list[str]]:
    want = REPO / SITE
    day = built_date(want)
    with tempfile.TemporaryDirectory(prefix="ped-golden-") as d:
        tmp = Path(d)
        copy_repo(tmp)
        build(tmp, day)
        return compare(want, tmp / SITE)


def main(argv=None) -> int:
    argparse.ArgumentParser(description=__doc__.split("\n")[0]).parse_args(argv)
    gone = missing_inputs()
    if gone:
        print(f"golden build: inputs missing in {config.DATA_DIR}: {', '.join(gone)}")
        return 2
    diff = run()
    n = sum(len(v) for v in diff.values())
    for kind, files in diff.items():
        for f in files[:20]:
            print(f"{kind:8s} data/site/{f}")
        if len(files) > 20:
            print(f"{kind:8s} ... and {len(files) - 20} more")
    print(f"golden build as of {built_date(REPO / SITE)}: "
          + ("identical" if not n else f"{len(diff['changed'])} changed, "
             f"{len(diff['missing'])} missing, {len(diff['extra'])} extra"))
    return 1 if n else 0


if __name__ == "__main__":
    sys.exit(main())
