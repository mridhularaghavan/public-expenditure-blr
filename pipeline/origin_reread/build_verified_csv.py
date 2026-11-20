#!/usr/bin/env python3
"""One row per work: what the site's "Who asked for it" says now, what the
two-pass re-read found on the sanction papers, and a plain status (19 Nov 2026).

    .venv/bin/python pipeline/origin_reread/build_verified_csv.py

Reads origin_reread_labelled.csv (the 506 papers that give a site label) and
data/site/work/*.json. Writes who_asked_verified.csv. Does not change the site.
"""
import csv
import glob
import json
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
PED = HERE.parents[1]

# Re-read groups in plain words. NEW_TO_SITE gives the site label a group
# corresponds to, where one exists, so "same" can be judged.
PLAIN = {
    "engineer": "Engineer", "state_government": "State government", "administrator": "Administrator",
    "minister_and_mla": "Minister and MLA", "commissioner": "Commissioner (delegation order only)",
    "not_stated": "Not stated", "council": "Council or standing committee", "mla": "MLA",
    "minister": "Minister", "mayor": "Mayor", "corporator": "Corporator", "citizens": "Citizens",
}
NEW_TO_SITE = {
    "engineer": "An engineer inspected the site", "state_government": "State government order",
    "council": "Council or standing committee", "mla": "MLA", "minister": "Minister",
    "mayor": "Mayor", "corporator": "Corporator", "citizens": "Citizens or residents' association",
}

papers = list(csv.DictReader(open(HERE / "origin_reread_labelled.csv", encoding="utf-8-sig")))
by_job = defaultdict(list)
for p in papers:
    by_job[p["job"]].append(p)

site = defaultdict(lambda: {"keys": [], "labels": set(), "title": ""})
for f in glob.glob(str(PED / "data/site/work/*.json")):
    w = json.load(open(f))
    if w["sector"] != "roads" or not w.get("sanction_read"):
        continue
    s = site[w["job"]]
    s["keys"].append(w["key"]); s["title"] = w["title"]
    s["labels"].update(o["label"] for o in w["origin"])

rows = []
for job, s in sorted(site.items()):
    ps = by_job.get(job, [])
    base = {"job": job, "work_pages": ";".join(sorted(s["keys"])), "title": s["title"],
            "site_shows_now": "; ".join(sorted(s["labels"])) or "Not known"}
    if not ps:
        rows.append({**base, "rechecked_answer": "", "status": "not re-checked",
                     "status_reason": "Site shows no label. Its papers were outside the 506-paper run.",
                     "papers_checked": 0, "papers_flagged": 0})
        continue
    flagged = [p for p in ps if p["status"] != "auto_ok"]
    groups = sorted({p["reread_group"] for p in ps if p["status"] == "auto_ok"})
    also = sorted({g for p in ps for g in p["reread_also"].split(";") if g} - set(groups))
    named = [g for g in groups if g != "not_stated"] or groups
    answer = "; ".join(PLAIN.get(g, g) for g in named)
    if flagged:
        status, why = "UNVERIFIED", "The two AI passes disagree on " + "; ".join(
            f"{p['filename']} ({p['status_why']})" for p in flagged)
    else:
        mapped = {NEW_TO_SITE.get(g) for g in named if g != "not_stated"}
        if mapped == s["labels"] and None not in mapped:
            status, why = "confirmed", "Both AI passes found the quote and agree with the site label."
        else:
            status, why = "corrected", "Both AI passes found the quote. The label differs from the site."
    rows.append({**base, "rechecked_answer": answer, "also_named": "; ".join(PLAIN.get(g, g) for g in also),
                 "status": status, "status_reason": why,
                 "quote_english": " || ".join(f"[{p['filename']}, p{p['page']}] {p['quote_english']}"
                                              for p in ps if p["quote_english"]),
                 "quote_as_printed": " || ".join(f"[{p['filename']}] {p['quote_as_printed']}"
                                                 for p in ps if p["quote_as_printed"]),
                 "papers_checked": len(ps), "papers_flagged": len(flagged),
                 "eye_checked": "; ".join(f"{p['filename']}: {p['eye_checked_group']} "
                                          f"(matches re-read: {p['eye_matches_reread']})"
                                          for p in ps if p["eye_checked_group"]),
                 "source_urls": " ".join(p["url"] for p in ps)})

COLS = ["job", "work_pages", "title", "site_shows_now", "rechecked_answer", "also_named", "status",
        "status_reason", "quote_english", "quote_as_printed", "papers_checked", "papers_flagged",
        "eye_checked", "source_urls"]
order = {"UNVERIFIED": 0, "corrected": 1, "confirmed": 2, "not re-checked": 3}
rows.sort(key=lambda r: (order[r["status"]], r["job"]))
out = HERE / "who_asked_verified.csv"
with open(out, "w", newline="", encoding="utf-8-sig") as fh:   # BOM: Excel reads Kannada
    w = csv.DictWriter(fh, fieldnames=COLS, restval=""); w.writeheader(); w.writerows(rows)
print(f"{len(rows)} works -> {out}")
print(Counter(r["status"] for r in rows))
print(Counter((r["site_shows_now"], r["rechecked_answer"]) for r in rows if r["status"] == "corrected").most_common(12))
