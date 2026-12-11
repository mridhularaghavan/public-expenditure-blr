"""Pick the 50-work pilot for display descriptions (Mridhula, 11 Dec 2026).

Reads  data/site/work/*.json (the 4,246 site works, NUMBERS.md N12a)
Writes pipeline/display_descriptions/pilot_works.csv
Run:   python3 pipeline/display_descriptions/select_pilot.py   (from ped-map)

Mix (as drawn): 12 reuse, 14 shorten, 10 shorten whose title names a package (one job),
14 package (multi-work). The 50 are frozen in FROZEN below. The four examples
from Mridhula's brief and the longest single-work title are always in.
"""
import csv
import glob
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ped import config, descriptions as D  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "pilot_works.csv"
MUST = ["308-23-000065", "317-23-000024", "317-23-000082", "o103-23-000006", "202-24-000007",
        "008-24-000006", "308-23-000090", "025-23-000003", "149-24-000003", "157-23-000001"]
QUOTA = {"reuse": 12, "shorten": 14, "shorten_pkgname": 10, "package": 14}
SEED = 20261211
# The pilot as first drawn (seed below, 11 Dec 2026), frozen so that a later rule change
# (e.g. stripping a trailing full stop moved some titles across 100 characters) does not reshuffle it.
FROZEN = [
    # reuse
    "308-23-000065", "100-23-000009", "308-23-000037", "227-23-000014", "196-25-000001", "211-23-000001",
    "090-24-000011", "079-23-000009", "200-24-000001", "083-23-000008", "002-25-000013", "104-23-000002",
    # shorten
    "202-24-000007", "317-23-000082", "o103-23-000006", "195-23-000011", "117-23-000015", "079-23-000016",
    "174-23-000006", "001-24-000013", "026-24-000009", "097-23-000003", "153-24-000004", "o017-24-000004",
    "317-24-000041", "317-23-000005",
    # shorten, title names a package (one job)
    "317-23-000024", "088-23-000003~198", "076-25-000016", "307-23-000116", "317-23-000027", "118-24-000008",
    "307-23-000117", "019-25-000007", "028-25-000013", "218-25-000006",
    # package (multi-work)
    "008-24-000006", "025-23-000003", "149-24-000003", "157-23-000001", "308-23-000090", "194-24-000001",
    "308-23-000088", "036-24-000005", "026-23-000002", "o009-24-000005~225", "054-23-000002~198",
    "175-23-000004~198", "033-24-000005", "307-23-000050",
]

works = [json.loads(Path(f).read_text()) for f in sorted(glob.glob(str(config.REPO / "data/site/work/*.json")))]
assert len(works) == 4246, len(works)


def group(w):
    k = D.kind(w["title"])
    if k == "shorten" and re.search(r"package|pkg", w["title"], re.I):
        return "shorten_pkgname"
    return k


by = {}
for w in works:
    by.setdefault(group(w), []).append(w)
pick = {g: [w for w in by[g] if w["key"] in MUST] for g in QUOTA}
rng = random.Random(SEED)
for g, n in QUOTA.items():
    rest = [w for w in by[g] if w["key"] not in MUST]
    rest.sort(key=lambda w: (w["sector"], w["key"]))
    pick[g] += rng.sample(rest, n - len(pick[g]))
drawn = {w["key"] for g in QUOTA for w in pick[g]}   # what the seed gives today (may differ after rule changes)
byk = {w["key"]: w for w in works}
rows = [byk[k] for k in FROZEN]
assert len(rows) == 50 and len({w["key"] for w in rows}) == 50
assert set(MUST) <= {w["key"] for w in rows}, set(MUST) - {w["key"] for w in rows}

with OUT.open("w", newline="", encoding="utf8") as f:
    wr = csv.writer(f)
    wr.writerow(["key", "job", "sector", "group", "kind", "chars", "stated_works", "listed_works", "count_flags", "official_title"])
    for w in rows:
        t = w["title"]
        wr.writerow([w["key"], w["job"], w["sector"], group(w), D.kind(t), len(t), "+".join(map(str, D.stated_counts(t))),
                     len(D.components(t)), "; ".join(D.count_flags(t)), t])
print("pilot", len(rows), {g: len(v) for g, v in pick.items()}, "->", OUT.relative_to(config.REPO))
