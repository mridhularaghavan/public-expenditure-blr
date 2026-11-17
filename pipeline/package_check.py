"""Package check: find document amounts on a work page that cover more than this job.

Read-only. No model calls. Reads the built work pages (data/site/work/*.json).

One tender, agreement or work order can cover a package of several job
numbers. The work page headline (paid_rs) is this job's own bills. The
timeline amounts (sanction, work order, agreement, completion) are what the
document prints, often the whole package. This script flags:

  (a) works that share a tender number, a work-order number, or the same
      document amount on the same date with other works -> list the siblings;
  (b) a document amount more than 2x what the job was paid, with a guess at
      why: unit slip (misread) or package or unexplained;
  (c) tender links that join several tender numbers, and the suspect kind:
      the same WORK_INDENT number in different years (the indent is a
      per-department counter, not a global id).

Output (pipeline/package_check/):
  report.json  - summary + one row per flagged work (committed)
  works.csv    - same rows, flat, for Excel (git ignores *.csv)

Counts here are internal. They are not in NUMBERS.md. Do not quote them.

Run from ped-map/:  python3 pipeline/package_check.py
Add notes to built pages:  python3 pipeline/package_check.py --apply
(build_site.py calls add_package_notes() on every build.)
"""
from __future__ import annotations

import csv
import glob
import json
import os
import re
import sys
from collections import defaultdict
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WORK_DIR = os.path.join(ROOT, "data", "site", "work")
OUT_DIR = os.path.join(HERE, "package_check")

DOC_TYPES = ("sanction", "work_order", "agreement", "completion")
FAR_ABOVE = 2.0          # (b): document amount > 2x paid
MIN_SHARED_RS = 100_000  # (a): ignore tiny shared amounts; they collide by chance
# (a): round amounts collide by chance. One sanction order often gives many
# jobs Rs 20 lakh each (per job, not a package), and Rs 4,95,000 is a common
# stub. Link on an amount only if it is not a whole lakh, and, below Rs 1
# crore, not a whole thousand.
UNIT_FACTORS = {100: "x100 (paise or a dropped decimal point)",
                1000: "x1,000 (thousands read as rupees)",
                100_000: "x1 lakh (lakhs read as rupees)",
                10_000_000: "x1 crore (crores read as rupees)"}
IMPLAUSIBLE_RS = 500 * 10**7  # Rs 500 crore for one ward job: almost surely a misread
INDENT_RE = re.compile(r"BBMP/(\d{4}-\d{2})/[A-Z]+/WORK_INDENT(\d+)", re.I)


def parts(s):
    """Split a ' | '-joined field into clean parts."""
    return [p.strip() for p in str(s or "").split("|") if p.strip()]


def tender_base(t):
    return re.sub(r"/CALL-?\d+$", "", t.strip(), flags=re.I).upper()


def wo_key(w):
    """Normalise a work-order number. Keep only ones with a serial digit
    and a year, so generic stubs do not group unrelated works."""
    k = re.sub(r"\s+", "", w.upper()).lstrip("NO.").lstrip(".")
    if not re.search(r"\d{4}-\d{2}", k) or not re.search(r"/\d+/", k):
        return None
    return k


def distinctive(v):
    if v < MIN_SHARED_RS or v % 100_000 == 0:
        return False
    return v >= 10**7 or v % 1000 != 0


def job_fy_start(job):
    """'105-23-000003' -> 2022 (FY23 = 2022-23)."""
    m = re.match(r"\d+-(\d{2})-", job)
    return 2000 + int(m.group(1)) - 1 if m else None


def tender_check(job, tender):
    """Return (trusted parts, flag). A part is trusted for sibling links only
    when the link is not an indent joined across years and the tender year
    is within a year of the job's financial year."""
    tp = parts(tender)
    fy = job_fy_start(job)
    ind, far = defaultdict(set), []
    for t in tp:
        m = INDENT_RE.search(t)
        if m:
            ind[m.group(2)].add(m.group(1))
            y = int(m.group(1)[:4])
            if fy and abs(y - fy) > 1:
                far.append(t)
    same = {i: sorted(y) for i, y in ind.items() if len(y) > 1}
    flag = []
    if same:
        flag.append("same indent, different years: " + "; ".join(
            f"WORK_INDENT{i} in {', '.join(y)}" for i, y in same.items()))
    elif len(tp) > 1:
        flag.append(f"{len(tp)} tender numbers joined")
    if far:
        flag.append(f"tender year far from job year (FY{fy % 100 + 1:02d}): " + ", ".join(far))
    trusted = [] if same else [t for t in tp if t not in far]
    return trusted, "; ".join(flag) or None


def near_factor(a, b, tol=0.02):
    """If a is b times one of the unit factors (within tol), return that factor."""
    if not a or not b:
        return None
    r = a / b
    for f in UNIT_FACTORS:
        if abs(r / f - 1) <= tol:
            return f
    return None


def load():
    pages = {}
    for f in sorted(glob.glob(os.path.join(WORK_DIR, "*.json"))):
        d = json.load(open(f))
        pages[d["key"]] = d
    return pages


def from_pages(pages):
    works = {}
    for d in pages.values():
        docs = {}
        for e in d.get("events", []):
            if e["type"] in DOC_TYPES and e.get("value"):
                docs.setdefault(e["type"], {"value": int(e["value"]), "date": e.get("date"),
                                            "note": e.get("note"),
                                            "file": (e.get("source") or {}).get("file")})
        works[d["key"]] = {
            "key": d["key"], "job": d["job"], "sector": d.get("sector"),
            "title": d.get("title"), "paid_rs": int(d.get("paid_rs") or 0),
            "contractor": d.get("contractor"),
            "old_ward": (d.get("old_ward") or {}),
            "tender": (d.get("tender") or {}).get("number"),
            "tender_conf": (d.get("tender") or {}).get("confidence"),
            "docs": docs,
            "file_names": [x.get("file") or "" for x in d.get("documents", [])],
            "key_warning": bool(d.get("key_warning")),
        }
    return works


def analyse(pages):
    """All checks. pages = {key: built work page}. Returns (rows, summary)."""
    works = from_pages(pages)

    # ---- (a) sibling links ------------------------------------------------
    links = defaultdict(lambda: defaultdict(set))  # key -> sibling -> {reasons}
    same_job = defaultdict(lambda: defaultdict(set))
    groups = {"tender": defaultdict(set), "work_order": defaultdict(set), "amount": defaultdict(set)}
    for k, w in works.items():
        for t in tender_check(w["job"], w["tender"])[0]:
            groups["tender"][tender_base(t)].add(k)
        wo = w["docs"].get("work_order")
        for n in parts(wo and wo["note"]):
            nk = wo_key(n)
            if nk:
                groups["work_order"][nk].add(k)
        for typ, x in w["docs"].items():
            if distinctive(x["value"]) and x["date"]:
                groups["amount"][(typ, x["value"], x["date"])].add(k)
    for kind, g in groups.items():
        for gk, members in g.items():
            if len(members) < 2:
                continue
            label = gk if isinstance(gk, str) else f"{gk[0]} Rs {gk[1]:,} on {gk[2]}"
            for a in members:
                for b in members:
                    if a == b:
                        continue
                    # Same job number on another ward map: the known key_warning
                    # case (one number, two works, documents may be shared).
                    # Not a package sibling. Kept apart.
                    if works[a]["job"] == works[b]["job"]:
                        same_job[a][b].add(f"{kind}: {label}")
                    else:
                        links[a][b].add(f"{kind}: {label}")

    # package clusters: union of works joined by any link
    parent = {k: k for k in works}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, sibs in links.items():
        for b in sibs:
            parent[find(a)] = find(b)
    cluster = defaultdict(list)
    for k in works:
        cluster[find(k)].append(k)

    # ---- (b) and (c) per work --------------------------------------------
    rows = []
    for k, w in works.items():
        flags = []
        sibs = links.get(k, {})
        members = cluster[find(k)]
        cluster_paid = sum(works[m]["paid_rs"] for m in members)
        has_pkg_word = any(re.search(r"pac?kage|pkg", f or "", re.I)
                           for f in w["file_names"] + [x["file"] for x in w["docs"].values()])

        # (c) tender links
        tender_flag = tender_check(w["job"], w["tender"])[1]
        if tender_flag:
            flags.append("c")

        # (b) document amount far above paid
        amount_flags = []
        for typ, x in w["docs"].items():
            v = x["value"]
            if not w["paid_rs"] or v <= FAR_ABOVE * w["paid_rs"]:
                continue
            others = [o["value"] for t2, o in w["docs"].items() if t2 != typ]
            sib_vals = [o["value"] for sb in sibs for o in works[sb]["docs"].values()]
            slip = next((near_factor(v, o) for o in others + sib_vals if near_factor(v, o)), None)
            # leave out other documents that are themselves a unit slip of this one
            others = [o for o in others if not near_factor(o, v)]
            shared_with = sorted(s for s, why in sibs.items()
                                 if any(r.startswith(("tender", "work_order")) or f" {v:,} " in r for r in why))
            if slip:
                why = f"unit slip likely: {UNIT_FACTORS[slip]} vs another document on this job or a sibling"
            elif v >= IMPLAUSIBLE_RS:
                why = "unit slip likely: over Rs 500 crore for one job"
            elif shared_with:
                why = f"package: shared with {len(shared_with)} other work(s)"
            elif others and all(v > FAR_ABOVE * o for o in others):
                why = "stands out: over 2x every other document on this job (package or misread)"
            elif has_pkg_word:
                why = "package likely: a file name says 'package'; siblings not found"
            elif others and all(o * FAR_ABOVE >= v for o in others):
                why = "documents agree: this job's documents say about the same; paid less so far"
            else:
                why = "unexplained"
            amount_flags.append({"doc": typ, "amount_rs": v, "x_paid": round(v / w["paid_rs"], 1),
                                 "why": why, "shared_with": shared_with if why.startswith("package:") else []})
        if amount_flags:
            flags.append("b")
        # For each shared amount: is it a package (this job paid well under
        # it, the group together comes near it), or the same paper on jobs
        # that were each paid about the whole amount (likely misfiled)?
        shares = []
        for typ, x in w["docs"].items():
            key = (typ, x["value"], x["date"])
            grp = sorted(m for m in groups["amount"].get(key, ()) if works[m]["job"] != w["job"])
            if not grp:
                continue
            grp = [k] + grp
            paid = [works[m]["paid_rs"] for m in grp]
            v = x["value"]
            owner = [m for m in grp if abs(works[m]["paid_rs"] - v) <= 0.1 * v]
            if owner:
                pattern = (f"same paper: matches the pay of {', '.join(owner)}; "
                           "on the other job(s) it may be misfiled")
            elif all(p >= 0.5 * v for p in paid):
                pattern = "same paper: each job paid about this amount (one may be misfiled)"
            elif 0.5 * v <= sum(paid) <= 1.5 * v:
                pattern = "package: the jobs' pay together is near this amount"
            else:
                pattern = "shared, pay does not add up to it"
            shares.append({"doc": typ, "amount_rs": v, "works": len(grp),
                           "group_paid_rs": sum(paid), "pattern": pattern})
        if sibs:
            flags.append("a")
        if not flags:
            continue
        rows.append({
            "key": k, "job": w["job"], "sector": w["sector"], "title": w["title"],
            "old_ward": f"{w['old_ward'].get('scheme', '')}/{w['old_ward'].get('number', '')}",
            "paid_rs": w["paid_rs"], "flags": "".join(sorted(flags)),
            "siblings": [{"key": s, "job": works[s]["job"], "paid_rs": works[s]["paid_rs"],
                          "reasons": sorted(r)} for s, r in sorted(sibs.items())],
            "shared_amounts": shares,
            "same_job_other_map": sorted(same_job.get(k, {})),
            "cluster_size": len(members), "cluster_paid_rs": cluster_paid,
            "doc_amounts": {t: x["value"] for t, x in w["docs"].items()},
            "amount_flags": amount_flags,
            "tender": w["tender"], "tender_confidence": w["tender_conf"], "tender_flag": tender_flag,
            "file_says_package": has_pkg_word, "key_warning": w["key_warning"],
        })

    # ---- summary ---------------------------------------------------------
    def why_count(prefix):
        return sum(1 for r in rows if any(a["why"].startswith(prefix) for a in r["amount_flags"]))
    multi = [c for c in cluster.values() if len(c) > 1]
    summary = {
        "built_on": date.today().isoformat(),
        "work_pages": len(works),
        "a_works_with_siblings": sum(1 for r in rows if "a" in r["flags"]),
        "a_package_clusters": len(multi),
        "a_groups_by_link": {kind: sum(1 for g in grp.values() if len({works[m]["job"] for m in g}) > 1)
                             for kind, grp in groups.items()},
        "a_works_sharing_with_same_job_other_map": len(same_job),
        "a_shared_amount_package": sum(1 for r in rows if any(x["pattern"].startswith("package") for x in r["shared_amounts"])),
        "a_shared_amount_same_paper": sum(1 for r in rows if any(x["pattern"].startswith("same paper") for x in r["shared_amounts"])),
        "a_shared_amount_does_not_add_up": sum(1 for r in rows if any(x["pattern"].startswith("shared,") for x in r["shared_amounts"])),
        "b_works_amount_over_2x_paid": sum(1 for r in rows if "b" in r["flags"]),
        "b_unit_slip_likely": why_count("unit slip"),
        "b_package": why_count("package:"),
        "b_stands_out": why_count("stands out"),
        "b_package_word_only": why_count("package likely"),
        "b_documents_agree": why_count("documents agree"),
        "b_unexplained": why_count("unexplained"),
        "c_works_with_tender_flag": sum(1 for r in rows if "c" in r["flags"]),
        "c_joined_tender_numbers": sum(1 for r in rows if len(parts(r["tender"])) > 1),
        "c_same_indent_different_years": sum(1 for r in rows if "same indent" in (r["tender_flag"] or "")),
        "c_tender_year_far_from_job": sum(1 for r in rows if "far from job year" in (r["tender_flag"] or "")),
        "note": "Internal counts. Not in NUMBERS.md. Do not quote. A work can be in more than one bucket.",
    }
    return rows, summary


def package_notes(pages):
    """For the work page: {key: {event type: note}} for document amounts that
    cover a package. Only the clear case: the amount is over 2x this job's pay,
    it is not a likely unit slip, and other job numbers share the tender,
    work-order number or amount. Wording approved by Mridhula 17 Nov 2026."""
    rows, _ = analyse(pages)
    out = {}
    for r in rows:
        for a in r["amount_flags"]:
            if not a["why"].startswith("package:"):
                continue
            others = [{"key": k, "job": pages[k]["job"], "title": pages[k].get("title"),
                       "paid_rs": pages[k].get("paid_rs")} for k in a["shared_with"]]
            out.setdefault(r["key"], {})[a["doc"]] = {"works": 1 + len(others), "others": others}
    return out


def add_package_notes(pages):
    """Put package notes on the matching timeline events. Returns pages changed."""
    notes = package_notes(pages)
    for k, by_type in notes.items():
        for e in pages[k]["events"]:
            if e["type"] in by_type:
                e["package"] = by_type[e["type"]]
    return set(notes)


def apply_to_built():
    """Add package notes to the work pages already built, without a full
    rebuild. build_site.py does the same step on every build."""
    pages = load()
    for d in pages.values():
        for e in d["events"]:
            e.pop("package", None)
    changed = add_package_notes(pages)
    for k, d in pages.items():
        path = os.path.join(WORK_DIR, k.replace("~", "_") + ".json")
        old = open(path).read()
        new = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
        if new != old:
            open(path, "w").write(new)
    print(f"package notes on {len(changed)} work pages")


def main():
    if "--apply" in sys.argv:
        return apply_to_built()
    rows, summary = analyse(load())
    os.makedirs(OUT_DIR, exist_ok=True)
    json.dump({"summary": summary, "works": rows}, open(os.path.join(OUT_DIR, "report.json"), "w"),
              indent=1, ensure_ascii=False)
    with open(os.path.join(OUT_DIR, "works.csv"), "w", newline="") as f:
        cw = csv.writer(f)
        cw.writerow(["key", "job", "sector", "old_ward", "title", "flags", "paid_rs",
                     "sanction_rs", "work_order_rs", "agreement_rs", "completion_rs",
                     "amount_why", "shared_amounts", "cluster_size", "cluster_paid_rs", "siblings",
                     "tender", "tender_confidence", "tender_flag", "file_says_package"])
        for r in sorted(rows, key=lambda r: (-r["cluster_size"], r["key"])):
            d = r["doc_amounts"]
            cw.writerow([r["key"], r["job"], r["sector"], r["old_ward"], r["title"], r["flags"], r["paid_rs"],
                         d.get("sanction"), d.get("work_order"), d.get("agreement"), d.get("completion"),
                         " | ".join(f"{a['doc']} {a['x_paid']}x: {a['why']}" for a in r["amount_flags"]),
                         " | ".join(f"{x['doc']} Rs {x['amount_rs']:,} on {x['works']} works: {x['pattern']}"
                                    for x in r["shared_amounts"]),
                         r["cluster_size"], r["cluster_paid_rs"],
                         " | ".join(s["key"] for s in r["siblings"]),
                         r["tender"], r["tender_confidence"], r["tender_flag"], r["file_says_package"]])
    print(json.dumps(summary, indent=1))
    print(f"wrote {os.path.relpath(OUT_DIR, ROOT)}/report.json and works.csv ({len(rows)} works)")


if __name__ == "__main__":
    main()
