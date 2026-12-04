#!/usr/bin/env python3
"""One name per lake, for the lakes jobs.

    python3 pipeline/parks_lakes/merge_lake_names.py

Reads state.json (asset_name on every document). Writes lakes.json:
    lakes: one row per lake: name, spellings, jobs, method, confidence
    jobs:  job -> lake names

Which names a job gets:
    - Names from WO-7, WO-6, WO-2 and WB-CC. A WO-9 notification often lists
      a whole package of lakes, so its names count only when no other
      document names one.

How spellings merge:
    1. Same key -> same lake (high). The key drops case, spaces, punctuation,
       the word lake / kere / tank, "Sy no", brackets, and doubled letters.
       "Doddane Kundi lake" = "Doddanekundi Lake".
    2. Near key -> same lake (medium). Near = same first 4 letters, same
       digits, >= 85% alike, and the only differences are typos: one or two
       letters added or dropped, a vowel for a vowel, c for k. A consonant
       swapped for another blocks it: "Kundalahalli" never joins
       "Kundanahalli", "Ambalipura Kelagina" never joins "Ambalipura Melina".
       "Nayandahalli" = "Nayandanahalli"; "Panathur lake-1" never joins "-2".
    3. A bracketed name that is itself a known lake is an alias (medium).
       "Lingadeeranahalli (Handrahalli) Lake" joins Handrahalli Lake.
in_bill counts the lake's jobs whose bill description (job_categories_v1.csv)
contains the name. That is the check: the model's name agrees with what BBMP
wrote on the bill. Main Mac only; elsewhere it uses the work name read off
the documents.
"""
import difflib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
import sys  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[2]))  # repo, for ped.config
from ped import config  # noqa: E402
JOBS = config.DATA_DIR / "out" / "road_job_list" / "job_categories_v1.csv"
STATE = HERE / "state.json"
OUT = HERE / "lakes.json"
CATEGORY = "Lakes and water bodies"
GENERIC = r"\b(lakes?|kere|keres|tank|pond|bed|sy\.? ?no\.?|survey no\.?|the|of)\b"


def key(name):
    s = re.sub(r"\(.*?\)", " ", name.lower())
    s = re.sub(GENERIC, " ", s)
    s = re.sub(r"[^a-z0-9]", "", s)
    s = re.sub(r"(.)\1+", r"\1", s)               # doubled letters
    s = re.sub(r"y(?=\d|$)", "i", s)              # -hally -> -halli
    return s


VOWELS = set("aeiou")
SAME = [set("aeiou"), {"c", "k"}, {"i", "y"}]


def typo_only(a, b):
    """True if b differs from a only by small insertions, deletions,
    vowel-for-vowel or c-for-k swaps. A consonant swap means another place."""
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b).get_opcodes():
        x, y = a[i1:i2], b[j1:j2]
        if op in ("insert", "delete") and len(x + y) > 2:
            return False
        if op == "replace" and not (len(x) == len(y) == 1 and any({x, y} <= g for g in SAME)):
            return False
    return True


def near(a, b):
    return (a[:4] == b[:4] and re.sub(r"\D", "", a) == re.sub(r"\D", "", b)
            and min(len(a), len(b)) >= 6 and typo_only(a, b)
            and difflib.SequenceMatcher(None, a, b).ratio() >= 0.85)


def split(asset):
    parts = re.split(r"\s*\|\s*|\s*;\s*|\s+&\s+|,\s*(?=[A-Z])|\s+and\s+(?=[A-Z])", str(asset))
    return [p.strip(" .-") for p in parts if len(p.strip(" .-")) > 2]


def main():
    state = json.loads(STATE.read_text())
    named = defaultdict(lambda: defaultdict(Counter))  # job -> slot -> Counter(name)
    bills = {}
    for r in state.values():
        d = r.get("doc") or {}
        if r.get("category") != CATEGORY or r.get("read") != "ok" or d.get("document_type") == "other":
            continue
        for n in split(d.get("asset_name") or ""):
            named[r["job"]][r["slot"]][n] += 1
        bills.setdefault(r["job"], [])
        bills[r["job"]].append(str(d.get("work_name") or ""))

    job_names = {}
    for job, by_slot in named.items():
        core = sum((c for s, c in by_slot.items() if s != "WO-9"), Counter())
        job_names[job] = core or by_slot.get("WO-9", Counter())

    # Spellings per key, then join near keys with the same digits.
    spell = defaultdict(Counter)
    for c in job_names.values():
        for n, k in c.items():
            if key(n):
                spell[key(n)][n] += k
    keys = sorted(spell, key=lambda k: -sum(spell[k].values()))
    parent, how = {}, {}
    for k in keys:                                 # most-used spelling becomes the root
        p = next((r for r in keys if parent.get(r) == r and near(r, k)), None)
        parent[k] = p or k
        if p:
            how[k] = "medium"
    root = lambda k: parent[k] if parent[k] == k else root(parent[k])

    # Aliases: "A (B) Lake" where B is itself a known lake.
    aliases = []
    for k, c in list(spell.items()):
        for n in c:
            for b in re.findall(r"\((.*?)\)", n):
                kb = key(b)
                if kb in spell and root(kb) != root(k):
                    ra, rb = root(k), root(kb)
                    parent[rb], how[rb] = ra, "medium"
                    aliases.append((n, b))

    groups = defaultdict(Counter)
    for k, c in spell.items():
        groups[root(k)].update(c)
    canon = {g: re.sub(r"\bLakes\b", "Lake", re.sub(r"\s+", " ", c.most_common(1)[0][0].title()))
             for g, c in groups.items()}
    for g in canon:
        if not re.search(r"\b(lake|kere|kalyani|tank|pond)\b", canon[g], re.I):
            canon[g] += " Lake"

    lake_jobs, jobs_out = defaultdict(set), {}
    for job, c in job_names.items():
        names = sorted({canon[root(key(n))] for n in c if key(n)})
        jobs_out[job] = names
        for n in names:
            lake_jobs[n].add(job)

    if JOBS.exists():
        import pandas as pd
        c = pd.read_csv(JOBS, keep_default_na=False)
        bills = dict(zip(c.job_number, c.descriptions.str.split(" || ", regex=False)))
    bill_key = {j: key(" ".join(b)) for j, b in bills.items()}
    lakes = []
    for g, c in groups.items():
        name = canon[g]
        jobs = sorted(lake_jobs[name])
        merged = {k for k in spell if root(k) == g}
        lakes.append(dict(
            name=name, spellings=sorted(c), jobs=jobs, n_jobs=len(jobs),
            method="same key" if len(merged) == 1 else "near key or alias",
            confidence="high" if all(how.get(k) is None for k in merged) else "medium",
            in_bill=sum(g in bill_key.get(j, "") for j in jobs)))
    lakes.sort(key=lambda x: (-x["n_jobs"], x["name"]))
    OUT.write_text(json.dumps({"lakes": lakes, "jobs": dict(sorted(jobs_out.items()))},
                              indent=1, ensure_ascii=False))

    raw = len({n for c in job_names.values() for n in c})
    print(f"{len(job_names)} lake jobs named; {raw} raw spellings -> {len(spell)} keys -> {len(lakes)} lakes")
    print(Counter(x["confidence"] for x in lakes))
    print(f"jobs naming one lake: {sum(len(v) == 1 for v in jobs_out.values())}, "
          f"several: {sum(len(v) > 1 for v in jobs_out.values())}")
    print("aliases:", sorted(set(aliases)))
    for x in lakes[:15]:
        print(f"{x['n_jobs']:3} {x['name']:32} {x['confidence']:6} {x['spellings'][:4]}")


if __name__ == "__main__":
    main()
