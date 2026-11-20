#!/usr/bin/env python3
"""Random sample for a hand check of the re-read (19 Nov 2026).
30 works, split like the results (20 corrected, 10 confirmed), skipping works
already eye-checked. One paper per work. The 2 UNVERIFIED works are added on
top: they need a person anyway. Seed fixed, so the pick can be repeated.

    .venv/bin/python pipeline/origin_reread/pick_handcheck.py
"""
import csv
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = 20261119
PLAIN = {"engineer": "Engineer", "state_government": "State government", "administrator": "Administrator",
         "minister_and_mla": "Minister and MLA", "commissioner": "Commissioner (delegation order only)",
         "not_stated": "Not stated", "council": "Council or standing committee", "mla": "MLA",
         "minister": "Minister", "mayor": "Mayor", "corporator": "Corporator", "citizens": "Citizens"}

works = list(csv.DictReader(open(HERE / "who_asked_verified.csv", encoding="utf-8-sig")))
papers = list(csv.DictReader(open(HERE / "origin_reread_labelled.csv", encoding="utf-8-sig")))
rng = random.Random(SEED)

def pool(status):
    return [w for w in works if w["status"] == status and not w["eye_checked"]]

pick = [("corrected", w) for w in rng.sample(pool("corrected"), 20)] + \
       [("confirmed", w) for w in rng.sample(pool("confirmed"), 10)]
rng.shuffle(pick)
pick += [("UNVERIFIED", w) for w in pool("UNVERIFIED")]

rows = []
for i, (st, w) in enumerate(pick, 1):
    ps = [p for p in papers if p["job"] == w["job"]]
    if st == "UNVERIFIED":
        ps = [p for p in ps if p["status"] != "auto_ok"] or ps
    p = rng.choice(ps)
    rows.append({"n": i, "job": w["job"], "title": w["title"], "status": st,
                 "file": p["filename"], "link": p["url"], "page": p["page"],
                 "site_shows_now": w["site_shows_now"],
                 "ai_answer": PLAIN.get(p["reread_group"], p["reread_group"]),
                 "ai_checker_answer": PLAIN.get(p["check_group"], p["check_group"]),
                 "ai_quote_english": p["quote_english"], "ai_quote_as_printed": p["quote_as_printed"],
                 "YOU_quote_is_on_page": "", "YOU_who_asked": "", "YOU_ai_answer_right": "", "YOU_notes": ""})

out = HERE / "handcheck_30.csv"
with open(out, "w", newline="", encoding="utf-8-sig") as fh:
    wr = csv.DictWriter(fh, fieldnames=list(rows[0])); wr.writeheader(); wr.writerows(rows)
print(len(rows), "rows ->", out)
from collections import Counter
print(Counter(r["status"] for r in rows), Counter(r["ai_answer"] for r in rows))
