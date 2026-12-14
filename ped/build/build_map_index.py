"""Build data/site/map.json: every work that has a Road History line, city-wide.

The Map page (#/map) reads this one file. It lists each work once, with its
line segments and the 2025 wards it is listed under.

Input:  data/site/ward/*.json and data/site/lines/*.json (from build_site.py).
Run after build_site.py:  python3 ped/build/build_map_index.py

A work is listed on every ward its old ward overlaps, so the same work appears
in several ward files. Here it is kept once, by its record key. Line files are
keyed by job number inside one ward, so the join is made ward by ward.
"""
import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402
# Moved to ped/build/ on 14 Dec 2026. Put the repo folder on the path, so
# `from ped import ...` and sibling imports work when run as a script.
_sys.path[:0] = [p for p in (str(_Path(__file__).resolve().parents[2]), str(_Path(__file__).resolve().parent)) if p not in _sys.path]
import json
from pathlib import Path

SITE = Path(__file__).resolve().parents[2] / "data" / "site"


def main():
    works, total = {}, set()
    for wf in sorted((SITE / "ward").glob("*.json")):
        W = json.loads(wf.read_text())
        lf = SITE / "lines" / wf.name
        lines = json.loads(lf.read_text()) if lf.exists() else {}
        for r in W["works"]:
            total.add(r["key"])
            segs = lines.get(r["job"])
            if not segs:
                continue
            w = works.get(r["key"])
            if w is None:
                works[r["key"]] = w = {
                    "k": r["key"], "j": r["job"], "t": r["title"], "sec": r["sector"],
                    "p": r["paid_rs"], "s": r["status"], "f": r.get("finish"), "d": r.get("dlp_to"),
                    "c": r.get("contractor"), "o": r["old_ward"].get("name") or r["old_ward"].get("number"),
                    "w": [], "g": segs,
                }
            w["w"].append([W["key"], W["name"]])
    out = {"works": sorted(works.values(), key=lambda w: -w["p"]), "total_works": len(total)}
    (SITE / "map.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    print(f"map.json: {len(works)} works with a line, of {len(total)} works on ward pages")


if __name__ == "__main__":
    main()
