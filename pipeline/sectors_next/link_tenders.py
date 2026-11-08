#!/usr/bin/env python3
"""Tender links and a summary for the drains, streetlights and water run.

    python3 pipeline/sectors_next/link_tenders.py     needs data/tenders.parquet

Copy of pipeline/parks_lakes/link_tenders.py, same rules. Only change: jobs
come from data/lists/sector_job_list_v1.csv (primary_sector).
Reads state.json (run_sectors_next.py). Writes tender_links.json and summary.json.

Same rules as the road runs (export_doc_csvs.py, wo6/wo9_tender_links):
    - A full KPPP number counts if KPPP has it.
    - An indent counts only when exactly one BBMP tender carries it.
    - WO-7, WO-6 name a contractor: KPPP winner vs contractor.
          matches = high, no bidder data = medium, differs = low.
    - WO-9 names none: KPPP title vs bill description.
          similar = high, partly = medium, different = low.
Low is a lead, not a fact.
"""
import difflib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOP = HERE.parents[2]
TENDERS = TOP / "data" / "tenders.parquet"
JOBS = HERE.parents[1] / "data" / "lists" / "sector_job_list_v1.csv"
STATE = HERE / "state.json"
LINKS = HERE / "tender_links.json"
SUMMARY = HERE / "summary.json"
RANK = ["high", "medium", "low"]
CATEGORIES = ("Drains, SWD and flood control", "Streetlights, electrical works and signs",
              "Water supply and borewells")


def norm_name(s):
    s = re.sub(r"[^a-z ]", " ", str(s).lower())
    s = re.sub(r"\b(m s|ms|sri|shri|prop|pvt|ltd|private|limited|constructions?|and|co|the)\b", "", s)
    return s.replace(" ", "")


def norm_text(s):
    return re.sub(r"[^a-z0-9]+", " ", str(s).lower()).strip()


def main():
    import pandas as pd
    t = pd.read_parquet(TENDERS, columns=["tenderNumber", "title", "biddersJson"]) \
        .drop_duplicates("tenderNumber").set_index("tenderNumber")
    by_indent = defaultdict(set)
    for tn in t.index:
        m = re.search(r"WORK_INDENT(\d+)$", str(tn))
        if m and str(tn).startswith("BBMP/"):
            by_indent[m.group(1)].add(tn)

    def winners(tn):
        b = t.biddersJson.get(tn)
        try:
            return [x if isinstance(x, str) else (x.get("name") or "")
                    for x in json.loads(b if isinstance(b, str) else "[]")]
        except ValueError:
            return []

    c = pd.read_csv(JOBS, keep_default_na=False)
    c = c[c.primary_sector.isin(CATEGORIES)]
    cat = dict(zip(c.job_number, c.primary_sector))
    bills = dict(zip(c.job_number, c.descriptions))
    state = json.loads(STATE.read_text())

    out, printed = defaultdict(dict), defaultdict(set)
    for r in state.values():
        d = r.get("doc") or {}
        if r.get("read") != "ok" or r.get("slot") not in ("WO-7", "WO-6", "WO-9"):
            continue
        tn = (d.get("tender_number") or "").replace(" ", "")
        ind = str(d.get("work_indent") or "").strip()
        if not ind.isdigit():
            m = re.search(r"INDENT\s*(\d+)", tn, re.I)
            ind = m.group(1) if m else ""
        if tn or ind:
            printed[r["job"]].add(r["slot"])
        slot = r["slot"]
        if tn in t.index:
            how = f"{slot}, full tender number printed"
        elif ind and len(by_indent.get(ind, ())) == 1:
            tn, how = next(iter(by_indent[ind])), f"{slot}, indent {ind} (one BBMP tender)"
        else:
            continue
        if slot == "WO-9":
            sim = max(difflib.SequenceMatcher(None, norm_text(b)[:200], norm_text(t.title.get(tn))[:200]).ratio()
                      for b in bills[r["job"]].split(" || "))
            conf, check = ("high", "KPPP title matches bill") if sim >= 0.7 else \
                ("medium", "KPPP title partly matches bill") if sim >= 0.4 else \
                ("low", "KPPP title differs from bill")
        else:
            names, signed = winners(tn), d.get("contractor_name")
            if not names or not signed:
                conf, check = "medium", "no KPPP bidder data"
            else:
                sim = max(difflib.SequenceMatcher(None, norm_name(n), norm_name(signed)).ratio() for n in names)
                conf, check = ("high", "KPPP winner matches contractor") if sim >= 0.7 \
                    else ("low", "KPPP winner differs from contractor")
        prev = out[r["job"]].get(tn)
        if not prev or RANK.index(conf) < RANK.index(prev["confidence"]):
            out[r["job"]][tn] = {"tender_number": tn, "method": f"{how}; {check}",
                                 "confidence": conf, "filename": r["filename"]}
    links = {j: sorted(v.values(), key=lambda x: x["tender_number"]) for j, v in sorted(out.items())}
    LINKS.write_text(json.dumps(links, indent=1, ensure_ascii=False))

    # Per category: what each job got. A duplicate file counts for its own job too.
    by_sha = {r["sha"]: r["doc"] for r in state.values()
              if r.get("read") == "ok" and (r.get("doc") or {}).get("document_type") != "other"}
    docs = defaultdict(list)                                # job -> [(slot, doc)]
    for r in state.values():
        if r.get("sha") in by_sha:
            docs[r["job"]].append((r["slot"], by_sha[r["sha"]]))

    def has(job, slot, field):
        return any(s == slot and d.get(field) not in (None, "", 0) for s, d in docs[job])

    summary = {}
    for k in CATEGORIES:
        jobs = [j for j in cat if cat[j] == k]
        listed = {r["job"] for r in state.values() if r["job"] in jobs}
        best = Counter(min((x["confidence"] for x in links[j]), key=RANK.index)
                       for j in jobs if j in links)
        summary[k] = {
            "jobs": len(jobs), "with_document_list": len(listed),
            "work_order_number": sum(has(j, "WO-7", "work_order_number") for j in listed),
            "contract_value": sum(has(j, "WO-6", "agreement_value") or has(j, "WO-7", "tender_approved_amount")
                                  for j in listed),
            "sanctioned_amount": sum(has(j, "WO-2", "sanctioned_amount") for j in listed),
            "completion_date": sum(has(j, "WB-CC", "completion_date") for j in listed),
            "final_cost": sum(has(j, "WB-CC", "final_cost") for j in listed),
            "asset_name": sum(any(d.get("asset_name") for _, d in docs[j]) for j in listed),
            "indent_printed": sum(j in printed for j in listed),
            "tender_linked": sum(j in links for j in jobs),
            "link_confidence": dict(best),
        }
    SUMMARY.write_text(json.dumps(summary, indent=1, ensure_ascii=False))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
