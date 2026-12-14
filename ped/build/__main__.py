"""Build both sites and check them: one command, in the right order.

    python3 -m ped.build                    build as of today, then check
    python3 -m ped.build --as-of 2026-11-27 build as if today were that date
    python3 -m ped.build --check-only       run the checks on what is on disk
    python3 -m ped.build --sample           build on the cleaned 5-AC sample, in a
                                            temporary copy; needs no data outside the repo

Run from ped-map. Steps, in order; it stops at the first failure:

  1 inputs     the source files match data/raw/MANIFEST.csv   pipeline/data_manifest.py --verify --site
  2 site       data/site/ (work, ward, meta, learn pages)      build_site.py
  3 map        data/site/map.json                              build_map_index.py
  4 promises   data/site/promises.json                         build_promises.py
  5 live site  web/ pages filled from data/site/               web/fill_ours.py
  5b team data data/processed/ CSVs -> web/data/latest/ (sign-in) ped/data_release.py
  6 checks     privacy scan (both sites), meaning check against the last
               commit, NUMBERS.md recount, tests

--sample: for a fresh clone. Copies the repo to a temporary folder and builds
there on data/sample/ (pipeline/sample/make_sample.py). Your data/site/ and web/
are not touched. Skipped there: the input hashes, team data, the meaning check
against the last commit and the NUMBERS.md recount (they are city-wide figures).
The folder is kept, so you can open its web/index.html.

It writes data/site/ and web/ only. It never commits or pushes: look at what
changed (git status, and the meaning-check report), then commit.

The date matters. A work's repair period counts as running when it ends on or
after "today", so a build on a later day can change the site even with the
same data. To change nothing but what you meant to, build as of the date in
data/site/meta.json ("built"), e.g. --as-of 2026-11-27.

Not run here: the steps that make build_site's inputs (extraction runs,
build_delivery, build_ward_overlap, export_doc_csvs, site_bills, ...). Run
those first when their sources change; build_site reads their outputs.
"""
from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import subprocess
import sys
import time
from pathlib import Path

from ped import config
from ped.checks.golden_build import RUN_ON_DATE

REPO = config.REPO
PY = sys.executable


def dated(script: str, day: str) -> list[str]:
    """Run a script with date.today() fixed to day."""
    return [PY, "-c", RUN_ON_DATE, day, script]


def steps(day: str, check_only: bool, sample: bool = False) -> list[tuple[str, list[str]]]:
    build = [
        ("inputs", [PY, "pipeline/data_manifest.py", "--verify", "--site"]),
        ("site", dated("ped/build/build_site.py", day)),
        ("map", dated("ped/build/build_map_index.py", day)),
        ("promises", dated("ped/build/build_promises.py", day)),
        ("live site", [PY, "web/fill_ours.py"]),
        ("team data", [PY, "-m", "ped.data_release"]),
    ]
    checks = [
        ("privacy, older site", [PY, "-m", "ped.checks.privacy_scan"]),
        ("privacy, live site", [PY, "-m", "ped.checks.privacy_scan", "web"]),
        ("meaning check", [PY, "-m", "ped.checks.site_summary", "--against", "HEAD"]),
        ("numbers", [PY, "pipeline/check_numbers.py"]),
        ("tests", [PY, "-m", "pytest", "-q"]),
    ]
    if sample:
        skip = {"inputs", "team data", "numbers", "tests"}
        build = [s for s in build if s[0] not in skip]
        # the privacy scan reads what git tracks; the temporary copy is not a repo yet.
        # Add what the build wrote, then (with -f) every file the repo tracks: some
        # tracked files match .gitignore (data/lists/extracted/*.csv).
        build.append(("index", ["sh", "-c", "git init -q && git add -A && git -C \"$PED_REPO\" ls-files -z "
                                "| xargs -0 sh -c 'for f; do [ -f \"$f\" ] && printf \"%s\\0\" \"$f\"; done' _ "
                                "| xargs -0 git add -f --"]))
        checks = [("meaning check", [PY, "-m", "ped.checks.site_summary"]) if s[0] == "meaning check" else s
                  for s in checks if s[0] not in skip]
        return build + checks
    if importlib.util.find_spec("pytest") is None:
        print("skip  tests                 pytest not installed: pip install -r requirements-dev.txt")
        checks = checks[:-1]
    return checks if check_only else build + checks


def run(name: str, cmd: list[str], cwd: Path = REPO, env: dict | None = None) -> tuple[bool, str]:
    t = time.time()
    r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
    secs = time.time() - t
    out = (r.stdout + r.stderr).strip()
    ok = r.returncode == 0
    print(f"{'ok  ' if ok else 'FAIL'}  {name:20s} {secs:5.1f}s")
    if not ok:
        print("\n".join("      " + x for x in out.splitlines()[-25:]))
    return ok, out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--as-of", metavar="YYYY-MM-DD", help="build as if today were this date")
    ap.add_argument("--check-only", action="store_true", help="skip the build; run the checks only")
    ap.add_argument("--sample", action="store_true", help="build on the 5-AC sample in a temporary copy")
    a = ap.parse_args(argv)
    day = a.as_of or dt.date.today().isoformat()
    dt.date.fromisoformat(day)                     # stop early on a bad date
    if a.sample:
        return sample_build(day)
    if not a.check_only:
        print(f"Building both sites as of {day} (data/site last built "
              f"{json.loads((REPO / 'data/site/meta.json').read_text())['built']}).")
    report = ""
    for name, cmd in steps(day, a.check_only):
        ok, out = run(name, cmd)
        if name == "meaning check":
            report = out
        if not ok:
            print(f"\nStopped at '{name}'. Nothing was committed.")
            return 1
    print("\n" + report)
    changed = subprocess.run(["git", "status", "--short", "data/site", "web"], cwd=REPO,
                             capture_output=True, text=True).stdout.splitlines()
    print(f"\nDone. {len(changed)} file(s) changed in data/site/ and web/. Nothing was committed.")
    return 0


def sample_build(day: str) -> int:
    """Build both sites on data/sample/ in a temporary copy of the repo."""
    import os
    import shutil
    import tempfile

    from ped.checks.golden_build import copy_repo

    src = REPO / "data/sample"
    if not (src / "data/payments_live.parquet").exists():
        print("No sample in data/sample/. Make it: python3 pipeline/sample/make_sample.py")
        return 2
    tmp = Path(tempfile.mkdtemp(prefix="ped-sample-"))
    copy_repo(tmp)
    shutil.copytree(src, tmp / "data/sample", dirs_exist_ok=True)   # also when not yet in git
    env = {**os.environ, "PED_DATA_DIR": str(tmp / "data/sample"), "PED_SAMPLE": "1",
           "PED_DOWNLOADS_DIR": str(tmp / "data/sample"), "PED_REPO": str(REPO)}
    print(f"Building both sites on the 5-AC sample, as of {day}, in {tmp}")
    for name, cmd in steps(day, False, sample=True):
        ok, out = run(name, cmd, cwd=tmp, env=env)
        if not ok:
            print(f"\nStopped at '{name}'. The temporary copy is kept: {tmp}")
            return 1
    print(f"\nDone. Open {tmp / 'web/index.html'} (serve the folder: "
          f"python3 -m http.server -d {tmp}). Nothing in this repo was changed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
