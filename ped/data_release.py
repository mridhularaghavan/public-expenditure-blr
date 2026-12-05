"""Copy the team data files to the live site, behind the key check.

    python3 -m ped.data_release

Copies every file listed in data/datapackage.json ("resources") from
data/processed/ to web/data/latest/, plus datapackage.json (paths made flat)
and DATA.md. Teammates read them at
https://public-expenditure-blr.vercel.app/data/latest/<file> with their key
(web/middleware.ts, ped/data_keys.py). Invite-only, 5 Dec 2026.

The file list lives in datapackage.json only. Files in web/data/latest/ that
are no longer listed are removed, so a teammate never reads a stale file.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from ped import config

REPO = config.REPO
SRC = REPO / "data"
DEST = REPO / "web" / "data" / "latest"
KEEP = {"_gate_test.csv"}          # the key-check test file (stage 1)


def listed(package: dict) -> list[str]:
    """Paths of the data files, relative to data/, in datapackage.json order."""
    out: list[str] = []
    for r in package["resources"]:
        p = r["path"]
        out.extend(p if isinstance(p, list) else [p])
    return out


def flat(package: dict) -> dict:
    """The same package with each path reduced to its file name."""
    pkg = json.loads(json.dumps(package))
    for r in pkg["resources"]:
        p = r["path"]
        r["path"] = [Path(x).name for x in p] if isinstance(p, list) else Path(p).name
    return pkg


def release(src: Path = SRC, dest: Path = DEST) -> list[str]:
    package = json.loads((src / "datapackage.json").read_text())
    files = listed(package)
    missing = [f for f in files if not (src / f).is_file()]
    if missing:
        raise SystemExit(f"Missing in {src}: {', '.join(missing)}")
    dest.mkdir(parents=True, exist_ok=True)
    wanted = {Path(f).name for f in files} | {"datapackage.json", "DATA.md"} | KEEP
    for old in dest.iterdir():
        if old.name not in wanted:
            old.unlink()
    for f in files:
        shutil.copyfile(src / f, dest / Path(f).name)
    (dest / "datapackage.json").write_text(json.dumps(flat(package), indent=1, ensure_ascii=False) + "\n")
    shutil.copyfile(src / "DATA.md", dest / "DATA.md")
    return [Path(f).name for f in files]


def main() -> int:
    names = release()
    print(f"{len(names)} data files, datapackage.json and DATA.md -> {DEST.relative_to(REPO)}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
