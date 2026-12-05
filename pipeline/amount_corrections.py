"""Apply data/corrections/amount_corrections.json to work pages.

Fixes timeline amounts where a model read rupees-and-paise as rupees
(decimal point dropped, 100x too high). Each fix applies only while the
built amount still equals the 'was' value, so a re-read that changes the
amount turns the fix off by itself.

build_site.py calls apply() on every build.
Patch the pages already built:  python3 pipeline/amount_corrections.py
"""
from __future__ import annotations

import glob
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(HERE, "..", "data", "corrections", "amount_corrections.json")
WORK_DIR = os.path.join(os.path.dirname(HERE), "data", "site", "work")


def check_text(why: str) -> str:
    """Rule text shown under the event, from the correction's 'why'."""
    m = re.search(r"agrees with (.+?) \(Rs", why)
    return ("the amount read was 100 times too high (decimal point dropped); "
            f"divided by 100, it matches {m.group(1) if m else 'another document'}")


def apply(pages: dict) -> set:
    """pages = {work key: page}. Returns the keys changed."""
    fixes = json.load(open(FILE))["corrections"]
    changed = set()
    for key, by_event in fixes.items():
        page = pages.get(key)
        if not page:
            continue
        for e in page["events"]:
            fx = by_event.get(e["type"])
            if not fx or e.get("value") != fx["was"]:
                continue
            e["value"] = fx["value"]
            rv = e.setdefault("review", {})
            rv["auto_checked"] = True
            rv["check"] = "; ".join(c for c in [rv.get("check"), check_text(fx["why"])] if c)
            changed.add(key)
    return changed


def main():
    pages = {}
    for f in glob.glob(os.path.join(WORK_DIR, "*.json")):
        d = json.load(open(f))
        pages[d["key"]] = (f, d)
    changed = apply({k: d for k, (_, d) in pages.items()})
    for k in changed:
        f, d = pages[k]
        open(f, "w").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")))
    print(f"amount corrections applied on {len(changed)} work pages")


if __name__ == "__main__":
    main()
