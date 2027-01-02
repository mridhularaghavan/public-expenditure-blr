#!/usr/bin/env python3
"""One CSV per document type, every road job in column A.

    python3 pipeline/export_doc_csvs.py

Run from ped-map. Writes ped-map/data/lists/extracted/:
    01_road_history.csv           Road History sheet (WB-RH)
    02_completion_certificate.csv Completion Certificate (WB-CC)
    03_sanction.csv               Estimate and Administrative Sanction (WO-1, WO-2)
    04_work_order_wo7.csv         Work Order letter (WO-7)
    05_agreement_wo6.csv          Agreement (WO-6)

Rows: the frozen v1 road-job list (Road + Mixed road package = 2,133), one
row per document read. A job with no document of that type gets one row
with read_status = "no document read". That is not evidence the document
does not exist.

Every file starts with the same key columns:
    job_number, work_name (from the bills), work_order_number (WO-7 register),
    tender_number (+ tender_method, tender_confidence)

Not exported: sanction and estimate amounts (we read the sanction for the
reason, the requester and the approver; amounts only pick the right work),
and anything from WO-11/12/13.
"""
from __future__ import annotations

import csv
import glob
import json
import sys
from collections import defaultdict
from pathlib import Path

PIPE = Path(__file__).resolve().parent
MAP = PIPE.parent
sys.path.append(str(Path(__file__).resolve().parents[1]))  # repo, for ped.config
from ped import config, corrections  # noqa: E402
from ped.bills import NEW_WORKS  # noqa: E402
TOP = config.DATA_DIR
OUT = MAP / "data" / "lists" / "extracted"
ROAD_LIST = MAP / "data" / "lists" / "road_job_list_v1.csv"
WO_REG = TOP / "out" / "wo_register" / "work_order_register.csv"
WO7_LINKS = TOP / "out" / "wo_register" / "tender_links_wo7.csv"
TEXT_LINKS = TOP / "out" / "wo_register" / "text_indents.csv"

sys.path.insert(0, str(PIPE))
import extract_sanction as es  # noqa: E402  reuse the work grouping

KEYS = ["job_number", "work_name", "work_order_number",
        "tender_number", "tender_method", "tender_confidence"]


def read_csv(p: Path) -> list[dict]:
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def join(values) -> str:
    seen = []
    for v in values:
        v = str(v or "").strip()
        if v and v not in seen:
            seen.append(v)
    return " | ".join(seen)


TENDERS = TOP / "data" / "tenders.parquet"
WO6_LINKS = PIPE / "cc_wo6_all" / "tender_links_wo6.json"
# Bills-file run (17 Nov 2026): papers for the road jobs job_codes missed.
GAP_STATE = PIPE / "bills_gap" / "state.json"
GAP_LINKS = PIPE / "bills_gap" / "tender_links_bills_gap.json"
GAP_READ_BY = "model, bills-file run (17 Nov 2026)"
# New works paid in November 2026 (Mridhula, 17 Dec 2026): their road jobs join
# the export, read by the same runner as the bills-file run.
# December 2026 joined on 2 Jan 2027; the folders are listed once, in ped/bills.py.
NEW_READ_BY = {"pay_nov26_new": "model, new works run (17 Dec 2026)",
               "2026-12": "model, December bills run (2 Jan 2027)"}
BILLS_RUNS = ((GAP_STATE, GAP_READ_BY), *((d / "state.json", NEW_READ_BY[d.name]) for d in NEW_WORKS))


def new_road_jobs() -> dict[str, str]:
    """{job: bill descriptions} for the new road works (job year 2022-23 on)."""
    return {j["job_number"]: j["descriptions"] for d in NEW_WORKS
            for j in json.loads((d / "jobs.json").read_text())["jobs"]
            if j["in_scope"] and j["sector"] == "roads"}


def gap_docs(slot: str):
    """Real documents of one slot from the bills-file runs. r["_by"] names the run."""
    for state, by in BILLS_RUNS:
        if not state.exists():
            continue
        for r in json.loads(state.read_text()).values():
            d = r.get("doc")
            if r.get("slot") == slot and r.get("read") == "ok" and isinstance(d, dict) \
                    and "error" not in d and d.get("document_type") != "other":
                yield {**r, "_by": by}, d


def same_job(page, job) -> bool:
    import re
    m = re.search(r"(\d{1,3})\s*-\s*(\d{2})\s*-\s*(\d{1,8})", str(page or ""))
    if not m:
        return False
    w, fy, n = job.lstrip("o").split("-")
    return (int(m[1]), m[2], int(m[3])) == (int(w), fy, int(n))


def gap_tender_links() -> dict[str, list[dict]]:
    """Tender links from the bills-file run's WO-6 and WO-7. Same rule and
    confidence as wo6_tender_links (KPPP winner vs signed contractor)."""
    links = wo6_tender_links(GAP_STATE, ("WO-6", "WO-7"), GAP_LINKS, label=True)
    for d in NEW_WORKS:          # all sectors; build_site.py reads the files for the rest
        for job, v in wo6_tender_links(d / "state.json", ("WO-6", "WO-7"), d / "tender_links.json",
                                       label=True).items():
            links.setdefault(job, v)
    return links


def wo6_tender_links(state_path: Path = PIPE / "cc_wo6_all" / "state.json",
                     slots=("WO-6",), cache: Path = WO6_LINKS,
                     label: bool = False) -> dict[str, list[dict]]:
    """Tender links from the agreement (WO-6). Built from tenders.parquet on
    the main Mac and cached to WO6_LINKS, so the other Mac can reuse them.

    The agreement prints the full KPPP number on ~1 in 17, the indent on
    ~1 in 5. An indent counts only when exactly one BBMP tender carries it.
    Confidence comes from the KPPP winner, checked against the contractor
    who signed:  winner matches = high, no bidder data = medium,
    winner differs = low (a spelling variant or a wrong link; not a fact).
    """
    if not TENDERS.exists():
        return json.loads(cache.read_text()) if cache.exists() else {}
    if not state_path.exists():
        return {}
    import difflib
    import re
    import pandas as pd
    t = pd.read_parquet(TENDERS, columns=["tenderNumber", "biddersJson"]) \
        .drop_duplicates("tenderNumber").set_index("tenderNumber")
    by_indent = defaultdict(set)
    for tn in t.index:
        m = re.search(r"WORK_INDENT(\d+)$", str(tn))
        if m and str(tn).startswith("BBMP/"):
            by_indent[m.group(1)].add(tn)

    def norm(s):
        s = re.sub(r"[^a-z ]", " ", str(s).lower())
        s = re.sub(r"\b(m s|ms|sri|shri|prop|pvt|ltd|private|limited|constructions?|and|co|the)\b", "", s)
        return s.replace(" ", "")

    def winners(tn):
        b = t.biddersJson.get(tn)
        try:
            return [x if isinstance(x, str) else (x.get("name") or "")
                    for x in json.loads(b if isinstance(b, str) else "[]")]
        except ValueError:
            return []

    out = defaultdict(dict)
    for r in json.loads(state_path.read_text()).values():
        d = r.get("doc") or {}
        if r.get("slot") not in slots or r.get("read") != "ok" or not isinstance(d, dict):
            continue
        paper = {"WO-6": "WO-6 agreement", "WO-7": "WO-7 work order"}[r["slot"]]
        if label:
            paper += ", bills-file run"
        tn = (d.get("tender_number") or "").replace(" ", "")
        tn = re.sub(r"WORK-INDENT", "WORK_INDENT", tn)   # some papers print a hyphen (2 Jan 2027)
        ind = str(d.get("work_indent") or "").strip()
        if not ind.isdigit():
            m = re.search(r"INDENT\s*(\d+)", tn, re.I)
            ind = m.group(1) if m else ""
        if tn in t.index:
            how = f"{paper}, full tender number printed"
        elif ind and len(by_indent.get(ind, ())) == 1:
            tn, how = next(iter(by_indent[ind])), f"{paper}, indent {ind} (one BBMP tender)"
        else:
            continue
        names = winners(tn)
        signed = d.get("contractor_name")
        if not names or not signed:
            conf, check = "medium", "no KPPP bidder data"
        else:
            sim = max(difflib.SequenceMatcher(None, norm(n), norm(signed)).ratio() for n in names)
            conf, check = ("high", "KPPP winner matches signer") if sim >= 0.7 \
                else ("low", "KPPP winner differs from signer")
        prev = out[r["job"]].get(tn)
        if not prev or ["high", "medium", "low"].index(conf) < ["high", "medium", "low"].index(prev["confidence"]):
            out[r["job"]][tn] = {"tender_number": tn, "method": f"{how}; {check}",
                                 "confidence": conf, "filename": r["filename"]}
    links = {j: sorted(v.values(), key=lambda x: x["tender_number"]) for j, v in sorted(out.items())}
    cache.write_text(json.dumps(links, indent=1, ensure_ascii=False))
    return links


WO9_STATE = PIPE / "wo9_scan" / "state.json"
WO9_LINKS = PIPE / "wo9_scan" / "tender_links_wo9.json"
# Papers read for November's existing road jobs. Only the WO-9 tender numbers are
# used: its WO-6 and WO-7 are the supervision consultants', not the work's (2 Jan 2027).
NOV_STATE = PIPE / "pay_oct_nov26" / "state.json"
NOV_LINKS = PIPE / "pay_oct_nov26" / "tender_links_wo9.json"


def wo9_tender_links(jobs: dict[str, dict], state: Path = WO9_STATE,
                     cache: Path = WO9_LINKS) -> dict[str, list[dict]]:
    """Tender links from the scanned tender notification (WO-9), read for the
    388 road jobs no other source linked. Cached to WO9_LINKS like WO-6.

    An indent counts only when exactly one BBMP tender carries it. A WO-9
    names no contractor, and one notification can list many works, so the
    printed number may belong to another work on the list. Confidence comes
    from the KPPP title checked against the bill description:
    similar = high, partly similar = medium, different = low (not a fact).
    """
    if not TENDERS.exists():
        return json.loads(cache.read_text()) if cache.exists() else {}
    import difflib
    import re
    import pandas as pd
    t = pd.read_parquet(TENDERS, columns=["tenderNumber", "title"]) \
        .drop_duplicates("tenderNumber").set_index("tenderNumber")
    by_indent = defaultdict(set)
    for tn in t.index:
        m = re.search(r"WORK_INDENT(\d+)$", str(tn))
        if m and str(tn).startswith("BBMP/"):
            by_indent[m.group(1)].add(tn)

    def norm(s):
        return re.sub(r"[^a-z0-9]+", " ", str(s).lower()).strip()

    out = defaultdict(dict)
    for r in json.loads(state.read_text()).values():
        d = r.get("doc") or {}
        if r.get("read") != "ok" or r["job"] not in jobs or r.get("slot", "WO-9") != "WO-9":
            continue
        # Some replies put BBMP's notification number in tender_number.
        tn = (d.get("tender_number") or "").replace(" ", "")
        ind = str(d.get("work_indent") or "").strip()
        if not ind.isdigit():
            m = re.search(r"INDENT\s*(\d+)", tn, re.I)
            ind = m.group(1) if m else ""
        if tn in t.index:
            how = "WO-9 tender notification, full tender number printed"
        elif ind and len(by_indent.get(ind, ())) == 1:
            tn, how = next(iter(by_indent[ind])), f"WO-9 tender notification, indent {ind} (one BBMP tender)"
        else:
            continue
        bill = jobs[r["job"]]["descriptions"].split(" || ")
        sim = max(difflib.SequenceMatcher(None, norm(b)[:200], norm(t.title.get(tn))[:200]).ratio()
                  for b in bill)
        conf, check = ("high", "KPPP title matches bill") if sim >= 0.7 else \
            ("medium", "KPPP title partly matches bill") if sim >= 0.4 else \
            ("low", "KPPP title differs from bill")
        prev = out[r["job"]].get(tn)
        if not prev or ["high", "medium", "low"].index(conf) < ["high", "medium", "low"].index(prev["confidence"]):
            out[r["job"]][tn] = {"tender_number": tn, "method": f"{how}; {check}",
                                 "confidence": conf, "filename": r["filename"]}
    links = {j: sorted(v.values(), key=lambda x: x["tender_number"]) for j, v in sorted(out.items())}
    cache.write_text(json.dumps(links, indent=1, ensure_ascii=False))
    return links


def key_columns() -> dict[str, dict]:
    jobs = {r["job_number"]: r for r in read_csv(ROAD_LIST)
            if r["status"] in ("Road", "Mixed road package")}
    for job, desc in new_road_jobs().items():
        jobs.setdefault(job, {"job_number": job, "descriptions": desc})
    wos = defaultdict(list)
    for r in read_csv(WO_REG):
        wos[r["job"]].append(r["work_order_number"])
    for r, d in gap_docs("WO-7"):
        wos[r["job"]].append(d.get("work_order_number"))
    tenders = {}
    for r in read_csv(WO7_LINKS):
        if r["in_kppp"] == "True":
            tenders.setdefault(r["job"], (r["tender_number_printed"] or r["kppp_tender_numbers"],
                                          r["method"], r["confidence"]))
    for r in read_csv(TEXT_LINKS):
        if r["in_kppp"] == "True":
            tenders.setdefault(r["job"], (r["tender_numbers"],
                                          f"text layer of {r['slot']}, indent {r['indent']}",
                                          "high" if r["printed_in_full"] == "True" else "medium"))
    for job, links in [*wo6_tender_links().items(), *wo9_tender_links(jobs).items(),
                       *gap_tender_links().items(),
                       *wo9_tender_links(jobs, NOV_STATE, NOV_LINKS).items()]:
        if job in tenders:
            continue
        best = min(links, key=lambda x: ["high", "medium", "low"].index(x["confidence"]))
        tenders[job] = (join(x["tender_number"] for x in links if x["confidence"] == best["confidence"]),
                        best["method"], best["confidence"])
    keys = {}
    for job, r in jobs.items():
        t = tenders.get(job, ("", "", ""))
        keys[job] = {"job_number": job, "work_name": r["descriptions"],
                     "work_order_number": join(wos.get(job, [])),
                     "tender_number": t[0], "tender_method": t[1],
                     "tender_confidence": t[2]}
    return keys


def write(name: str, keys: dict, rows_by_job: dict, fields: list[str]) -> dict:
    cols = KEYS + ["read_status"] + fields
    n_docs = n_jobs = 0
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for job in sorted(keys):
            rows = rows_by_job.get(job)
            if not rows:
                w.writerow({**keys[job], "read_status": "no document read"})
                continue
            n_jobs += 1
            for r in rows:
                n_docs += 1
                # key columns last, so a document's own job_number or
                # work_name never overwrites them
                w.writerow({**{k: (json.dumps(v, ensure_ascii=False)
                                   if isinstance(v, (list, dict)) else v)
                               for k, v in r.items()},
                            **keys[job], "read_status": "read"})
    return {"file": name, "jobs_with_doc": n_jobs, "documents": n_docs}


# ---------------------------------------------------------------- per type

RH_FIELDS = ["source_file", "sheet", "job_no", "work_name_on_sheet", "street_id",
             "segment_no", "street_name", "ward_no", "ward_name", "zone",
             "significant_landmark", "total_length_m", "n_segments",
             "sanctioned_amount", "sanctioned_year", "work_order_no",
             "work_order_date", "extension_days", "dlp_from", "dlp_to",
             "contractor_name", "contractor_reg_no", "road_key",
             "road_key_method", "road_key_confidence"]


def road_history(jobs) -> dict:
    out = defaultdict(list)
    for f in sorted(glob.glob(str(PIPE / "rh_extracted_current" / "*.json"))):
        d = json.loads(Path(f).read_text())
        for i, sh in enumerate(d["sheets"], 1):
            if not sh.get("is_road_history_sheet"):
                continue
            job = (d.get("job_from_filename") or "").split("__")[0] or sh.get("job_no")
            if job not in jobs:
                continue
            road = sh.get("road") or {}
            out[job].append({
                "source_file": d.get("file"), "sheet": i, "job_no": sh.get("job_no"),
                "work_name_on_sheet": sh.get("work_name"),
                **{k: sh.get(k) for k in RH_FIELDS if k in sh},
                "n_segments": len(sh.get("segments") or []),
                "road_key": road.get("road_key"),
                "road_key_method": road.get("road_key_method"),
                "road_key_confidence": road.get("road_key_confidence")})
    for r, d in gap_docs("WB-RH"):
        if r["job"] not in jobs:
            continue
        for i, sh in enumerate(d.get("sheets") or [], 1):
            if sh.get("is_road_history_sheet"):
                out[r["job"]].append({
                    "source_file": r["filename"], "sheet": i, "job_no": sh.get("job_no"),
                    "work_name_on_sheet": sh.get("work_name"),
                    **{k: sh.get(k) for k in RH_FIELDS if k in sh},
                    "n_segments": len(sh.get("segments") or [])})
    return out


CC_FIELDS = ["filename", "url", "document_type", "job_number_on_page", "work_name_on_page",
             "contractor_name", "work_order_no", "commencement_date",
             "completion_date", "sanctioned_amount", "agreement_amount",
             "final_cost", "excess_amount", "savings_amount",
             "excess_or_saving_text", "quality_certified", "remarks"]


def completion(jobs) -> dict:
    out, seen = defaultdict(list), set()
    for p in ("cc_wo6_all", "cc", "scale_cc", "bills_gap", *NEW_WORKS):   # a full path replaces PIPE
        for r in json.loads((PIPE / p / "state.json").read_text()).values():
            if r.get("slot", "WB-CC") != "WB-CC":
                continue
            cc = r.get("cc") or r.get("doc")
            if isinstance(cc, dict) and cc.get("document_type") == "other":
                continue
            if r["job"] not in jobs or not isinstance(cc, dict) or "error" in cc \
                    or (r["job"], r.get("sha")) in seen:
                continue
            seen.add((r["job"], r.get("sha")))
            out[r["job"]].append({"filename": r["filename"], "url": r["url"], **cc,
                                  "job_number_on_page": cc.get("job_number"),
                                  "work_name_on_page": cc.get("work_name")})
    return out


SANCTION_FIELDS = ["slot", "filename", "url", "document_type", "work_name_on_page",
                   "is_this_jobs_work", "pick_method", "pick_confidence",
                   "sanction_order_number", "sanction_date", "sanctioning_authority",
                   "request_source", "request_reference", "reason_stated",
                   "reason_text", "budget_head", "main_items", "remarks"]


def sanction(jobs) -> dict:
    refs = es.road_history_refs()
    by_job = defaultdict(dict)
    # live run first; the 50-job city-wide pilot fills jobs the live run lacks
    for p in ("sanction_live", "sanction_all"):
        for r in json.loads((PIPE / p / "state.json").read_text()).values():
            if r["job"] in jobs and r.get("sha"):
                by_job[r["job"]].setdefault(r["sha"], r)
    out = defaultdict(list)
    for job, docs in by_job.items():
        docs = [r for r in docs.values()
                if isinstance(r.get("doc"), dict) and "error" not in r["doc"]
                and (r["doc"].get("remarks") or "") != "placeholder"]
        if not docs:
            continue
        groups = es.group_works(docs)
        pick, method, conf = es.pick_work(groups, refs.get(job, {}))
        picked = {id(r) for r in (pick or [])}
        for r in sorted(docs, key=lambda r: (id(r) not in picked, r["slot"])):
            d = r["doc"]
            out[job].append({"slot": r["slot"], "filename": r["filename"], "url": r["url"],
                             **{k: d.get(k) for k in SANCTION_FIELDS if k in d},
                             "work_name_on_page": d.get("work_name"),
                             "is_this_jobs_work": "yes" if id(r) in picked else
                                                  ("unknown" if pick is None else "no"),
                             "pick_method": method, "pick_confidence": conf})
    return out


WO7_FIELDS = ["filename", "work_order_number", "office", "wo_date", "contractor",
              "approved_amount_rs", "percentage_vs_sr", "tender_notification_number",
              "tender_number_printed", "job_on_page", "job_on_page_matches",
              "method", "duplicate_file"]


def wo7(jobs) -> dict:
    out = defaultdict(list)
    for r in read_csv(WO_REG):
        if r["job"] in jobs:
            out[r["job"]].append(r)
    for r, d in gap_docs("WO-7"):
        if r["job"] in jobs:
            out[r["job"]].append({
                "filename": r["filename"], "work_order_number": d.get("work_order_number"),
                "office": d.get("issuing_office"), "wo_date": d.get("work_order_date"),
                "contractor": d.get("contractor_name"),
                "approved_amount_rs": d.get("tender_approved_amount"),
                "percentage_vs_sr": d.get("percentage_above_below_sr"),
                "tender_notification_number": d.get("tender_notification_number"),
                "tender_number_printed": d.get("tender_number"),
                "job_on_page": d.get("job_number"),
                "job_on_page_matches": same_job(d.get("job_number"), r["job"])
                if d.get("job_number") else "",
                "method": r["_by"]})
    return out


WO6_FIELDS = ["filename", "url", "document_type", "work_name_on_page", "agreement_no",
              "agreement_date", "agreement_value", "rate_vs_estimate", "contractor_name",
              "work_order_no", "tender_number", "work_indent", "tender_notification_number",
              "completion_period", "defect_liability_period", "signed_for_bbmp_by",
              "job_number_on_page", "remarks", "read_by"]


def wo6(jobs) -> dict:
    out, seen = defaultdict(list), set()
    # the full run asks the agreement's own questions; use it first
    for r in json.loads((PIPE / "cc_wo6_all" / "state.json").read_text()).values():
        v = r.get("doc")
        if r.get("slot") != "WO-6" or r["job"] not in jobs or r.get("read") != "ok" \
                or not isinstance(v, dict) or v.get("document_type") == "other":
            continue
        seen.add((r["job"], r.get("sha")))
        out[r["job"]].append({"filename": r["filename"], "url": r["url"], **v,
                              "work_name_on_page": v.get("work_name"),
                              "job_number_on_page": v.get("job_number"),
                              "read_by": "model, full WO-6 run"})
    for r, v in gap_docs("WO-6"):
        if r["job"] in jobs and (r["job"], r.get("sha")) not in seen:
            seen.add((r["job"], r.get("sha")))
            out[r["job"]].append({"filename": r["filename"], "url": r["url"], **v,
                                  "work_name_on_page": v.get("work_name"),
                                  "job_number_on_page": v.get("job_number"),
                                  "read_by": r["_by"]})
    for p in ("tender_link_current", "tender_link", "scale_tender_link"):
        for r in json.loads((PIPE / p / "state.json").read_text()).values():
            if r.get("slot") != "WO-6" or r["job"] not in jobs or (r["job"], r.get("sha")) in seen:
                continue
            v = r.get("deep") or r.get("vision")
            if not isinstance(v, dict):
                continue
            seen.add((r["job"], r.get("sha")))
            out[r["job"]].append({"filename": r["filename"], "url": r["url"], **v,
                                  "work_name_on_page": v.get("work_name"),
                                  "job_number_on_page": v.get("job_number"),
                                  "read_by": "model"})
    # hand readings (data/corrections/agreement_corrections.json) win over model rows
    for job, row in corrections.agreement_rows(jobs).items():
        out[job].append(row)
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    keys = key_columns()
    jobs = set(keys)
    print(f"road jobs: {len(jobs)}")
    for name, fn, fields in [
            ("01_road_history.csv", road_history, RH_FIELDS),
            ("02_completion_certificate.csv", completion, CC_FIELDS),
            ("03_sanction.csv", sanction, SANCTION_FIELDS),
            ("04_work_order_wo7.csv", wo7, WO7_FIELDS),
            ("05_agreement_wo6.csv", wo6, WO6_FIELDS)]:
        s = write(name, keys, fn(jobs), fields)
        print(f"  {s['file']:<32} {s['jobs_with_doc']:>5} jobs  {s['documents']:>5} documents")
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
