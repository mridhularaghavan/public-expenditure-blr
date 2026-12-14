"""Budget promises 2026-27 for the Awarded works pages (17 Nov 2026).

Reads pipeline/budget_promises/review_all.csv (built by review_all.py) and
writes data/site/promises.json. Works promises from the five corporations'
budget speeches, with the tender check for each. The repeated promise is
left out, as in NUMBERS.md N11 (369).

Not human-reviewed. Mridhula decided on 17 Nov 2026 to publish all of them,
each marked "not yet checked by a person". When `your_verdict` is filled in,
that row is shown as checked, with her verdict.

Run from ped-map:  python3 ped/build/build_promises.py
"""
import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402
# Moved to ped/build/ on 14 Dec 2026. Put the repo folder on the path, so
# `from ped import ...` and sibling imports work when run as a script.
_sys.path[:0] = [p for p in (str(_Path(__file__).resolve().parents[2]), str(_Path(__file__).resolve().parent)) if p not in _sys.path]
import json
import re
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parents[2]
SRC = HERE / "pipeline" / "budget_promises" / "review_all.csv"
OUT = HERE / "data" / "site" / "promises.json"
REPEAT = "Repeat of another promise"
TENDER = re.compile(r"([A-Z][A-Z0-9-]*/\d{4}-\d{2}/[A-Z0-9/_-]+?) \[(\d{4}-\d{2}-\d{2}), ([A-Z_]+)")


def clean(v):
    return None if pd.isna(v) or str(v).strip() == "" else str(v).strip()


def main():
    d = pd.read_csv(SRC)
    d = d[d.verdict != REPEAT]
    rows = {}
    for r in d.itertuples():
        corp = r.corporation.lower()
        tenders = [{"number": m[0], "published": m[1], "status": m[2].replace("_", " ").capitalize()}
                   for m in TENDER.findall(clean(r.model_matched_tenders) or "")][:3]
        mine = clean(r.your_verdict)
        rows.setdefault(corp, []).append({
            "id": r.promise_id, "page": int(r.page), "sector": r.sector, "kind": r.kind,
            "what": clean(r.what), "places": clean(r.places),
            "amount_rs": int(round(float(r.amount_cr) * 1e7)) if clean(r.amount_cr) else None,
            "quote": clean(r.quote), "verdict": mine or r.verdict, "tendered_by": clean(r.tendered_by),
            "tenders": tenders, "human_reviewed": bool(mine),
        })
    n = sum(len(v) for v in rows.values())
    assert n == 369, f"expected 369 works promises (NUMBERS.md N11), got {n}"
    OUT.write_text(json.dumps({"source": "Budget speeches 2026-27 of the five city corporations (English part), read by Gemini; "
                                         "tender check against KPPP tenders Nov 2025 - 8 Nov 2026",
                               "built_from": "pipeline/budget_promises/review_all.csv", "count": n,
                               "corporations": rows}, ensure_ascii=False, separators=(",", ":")))
    print(f"promises: {n} -> {OUT.relative_to(HERE)}", {k: len(v) for k, v in rows.items()})


if __name__ == "__main__":
    main()
