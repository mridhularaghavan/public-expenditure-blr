"""Build the 50-work display-description pilot (CONTEXT.md publication step 6; Mridhula, 11 Dec 2026).

Reads  pipeline/display_descriptions/pilot_works.csv     (select_pilot.py)
       pipeline/display_descriptions/pilot_written.json  (descriptions written for the pilot)
Writes pipeline/display_descriptions/display_descriptions_pilot.json (one record per work, the agreed fields)
       pipeline/display_descriptions/pilot_review.csv    (the same, one row per work, for review)
Run:   python3 pipeline/display_descriptions/build_pilot.py   (from ped-map)

Data only, kept in pipeline/ so the older site never serves it (.vercelignore).
Generated text is "unchecked"; none may reach the site until reviewed
(ped/descriptions.py publishable). Text Mridhula wrote is "edited" and "reviewed".
`job` stays as BBMP records it: the leading "o" (85 job numbers) is in BBMP's own
bills file, and 5 of those numbers name a different job without it.
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ped import descriptions as D  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "display_descriptions_pilot.json"
REVIEW = HERE / "pilot_review.csv"

rows = list(csv.DictReader((HERE / "pilot_works.csv").open(encoding="utf8")))
written = {k: v for k, v in json.loads((HERE / "pilot_written.json").read_text(encoding="utf8")).items() if not k.startswith("_")}
assert len(rows) == 50

recs, over_target, over_max = [], [], []
for r in rows:
    t, k = r["official_title"], D.kind(r["official_title"])
    comp, status = D.components(t), D.component_status(t)
    w = written.get(r["key"], {})
    flags = list(D.count_flags(t))
    if status in ("extraction_failed",) and not flags:
        flags.append("components listed but not extracted")
    if w.get("flag"):
        flags.append(w["flag"])
    if k == "reuse":
        assert r["key"] not in written, f"{r['key']}: reuse work has written text"
        disp, src, rev = D.clean_title(t), "official", "unchecked"
    else:
        assert w.get("d"), f"{r['key']}: no description written"
        disp = w["d"]
        src, rev = ("edited", "reviewed") if w.get("by") == "mridhula" else ("generated", "unchecked")
        n = D.word_count(disp)
        if n > D.MAX_WORDS:
            over_max.append(f"{r['key']}: {n} words")
        elif n > D.SHORT_WORDS[1]:
            over_target.append(f"{r['key']}: {n} words")
    wc = w.get("components") or []
    assert not wc or len(wc) == len(comp), f"{r['key']}: {len(wc)} written components, {len(comp)} listed"
    for text in [disp] + wc:
        bad = D.unsupported_names(text, t)
        if bad and src != "official":
            flags.append("check spelling, not in the official title: " + ", ".join(bad))
    recs.append({
        "key": r["key"], "job": r["job"], "sector": r["sector"], "kind": k,
        "display_description": disp,
        "official_title": t,
        "is_package": k == "package",
        "package_work_count": D.stated_total(t) if D.stated_counts(t) else (len(comp) or None),
        "component_status": status,
        "package_components": [{"n": i + 1, "official": c, "display": wc[i] if wc else None} for i, c in enumerate(comp)],
        "description_source": src,
        "review_status": rev,
        "needs_review": bool(flags),
        "review_note": " | ".join(flags),
        "publishable": D.publishable({"description_source": src, "review_status": rev}),
    })

assert not over_max, f"over {D.MAX_WORDS} words: {over_max}"
OUT.write_text(json.dumps({"about": "Display descriptions, 50-work pilot, round 2, 11 Dec 2026. Not used by the site. "
                           "Rule: ped/descriptions.py. Generated text is unchecked.",
                           "component_status": D.COMPONENT_STATUS, "works": recs}, ensure_ascii=False, indent=1), encoding="utf8")
with REVIEW.open("w", newline="", encoding="utf8") as f:
    wr = csv.writer(f)
    wr.writerow(["key", "job", "sector", "kind", "official_chars", "display_description", "display_words",
                 "description_source", "review_status", "needs_review", "review_note", "package_work_count",
                 "component_status", "components_display", "official_title"])
    for x in recs:
        wr.writerow([x["key"], x["job"], x["sector"], x["kind"], len(x["official_title"]), x["display_description"],
                     D.word_count(x["display_description"]), x["description_source"], x["review_status"],
                     "yes" if x["needs_review"] else "", x["review_note"], x["package_work_count"] or "",
                     x["component_status"] or "",
                     " | ".join(f"{c['n']}. {c['display']}" for c in x["package_components"] if c["display"]),
                     x["official_title"]])
print("works", len(recs), dict(Counter(x["kind"] for x in recs)), "sources", dict(Counter(x["description_source"] for x in recs)))
print("component status", dict(Counter(x["component_status"] for x in recs if x["component_status"])))
print("flagged", sum(x["needs_review"] for x in recs), "publishable now", sum(x["publishable"] for x in recs))
print("13-15 words (over target, under max):", over_target or "none")
