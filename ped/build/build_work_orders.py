#!/usr/bin/env python3
"""
Build data/work_orders.json: the official work-order register and the tender
numbers printed on the work orders, for every road job read so far.

    python3 ped/build/build_work_orders.py

INPUTS (outside the repo, made by pipeline/wo_register/):
    out/wo_register/work_order_register.csv   one row per distinct work order
    out/wo_register/tender_links_wo7.csv      WORK_INDENT printed on WO-7
    out/wo_register/text_indents.csv          WORK_INDENT in WO-4 / WO-9 text layers
    data/tenders.parquet                      KPPP workbook, to check every indent

RULES
* A tender is kept only when its indent exists in the KPPP workbook.
* "high" needs the job number printed on the same work order to match the job.
* A job with no tender here is not evidence the work had no tender.
"""
from __future__ import annotations
import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402
# Moved to ped/build/ on 14 Dec 2026. Put the repo folder on the path, so
# `from ped import ...` and sibling imports work when run as a script.
_sys.path[:0] = [p for p in (str(_Path(__file__).resolve().parents[2]), str(_Path(__file__).resolve().parent)) if p not in _sys.path]

import hashlib
import json
import math
import os
import re
from collections import Counter
from datetime import date
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parents[2]
WO = Path(os.environ.get("WO_OUT", HERE.parent / "out" / "wo_register"))
from ped import config  # noqa: E402

TENDERS = config.DATA_DIR / "data" / "tenders.parquet"
OUT = HERE / "data" / "work_orders.json"
PREFIX = re.compile(r"\b(BBMP|BWCC|BWSSB)\s*/\s*(20\d\d-\d\d)\s*/\s*([A-Z]{1,3})\s*/?\s*"
                    r"W\s*O\s*R\s*K\s*[_ ]?\s*I\s*N\s*D\s*E\s*N\s*T\s*[-:]?\s*(\d{1,6})", re.I)


def clean(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return v


def rupees(v):
    v = clean(v)
    try:
        return int(round(float(v))) if v is not None else None
    except (TypeError, ValueError):
        return None


def main() -> None:
    reg = pd.read_csv(WO / "work_order_register.csv", dtype={"wo_serial": str})
    wo7 = pd.read_csv(WO / "tender_links_wo7.csv", dtype={"indent": str})
    txt = pd.read_csv(WO / "text_indents.csv", dtype={"indent": str})

    t = pd.read_parquet(TENDERS, columns=["tenderNumber", "title", "estimatedValue",
                                          "publishedDate", "status"])
    # WORK_INDENT is a per-department counter: 3614 is BBMP/2024-25/OW and also
    # BBMP/2012-13/WS and BWSSB/2017-18/WS. Match on the printed prefix too.
    parts = t.tenderNumber.str.extract(PREFIX)
    t = t.assign(org=parts[0].str.upper(), fy=parts[1], dept=parts[2].str.upper(), ind=parts[3])
    t = t[t.ind.notna()].sort_values("publishedDate")
    kppp = {ind: g for ind, g in t.groupby("ind")}
    skipped = []

    jobs: dict[str, dict] = {}

    for r in reg[reg.work_order_number.notna()].itertuples():
        j = jobs.setdefault(r.job, {"work_orders": [], "tenders": []})
        j["work_orders"].append({
            "number": r.work_order_number,
            "office": clean(r.office),
            "fy": clean(r.wo_fy),
            "serial_blank": pd.isna(r.wo_serial),
            "date": clean(r.wo_date),
            "contractor": clean(r.contractor),
            "approved_amount": rupees(r.approved_amount_rs),
            "job_on_page": clean(r.job_on_page),
            "job_on_page_matches": clean(r.job_on_page_matches),
            "method": "gemini_vision_WO-7_p1-2",
            "source_file": r.filename,
        })

    # Dates each job's work orders were issued, to test a tender's date against.
    wo_dates = reg.dropna(subset=["wo_date"]).groupby("job").wo_date.agg(["min", "max"])

    def plausible(job, g):
        """A tender is published before its work order, and not years before.
        WO-9 'notifications' are sometimes newspaper pages that also carry
        other bodies' tenders (a KPTCL ad gave WORK_INDENT9271, a 2014 tender)."""
        pub = str(g.publishedDate.min())[:10]
        if job in wo_dates.index:
            lo, hi = str(wo_dates.loc[job, "min"])[:10], str(wo_dates.loc[job, "max"])[:10]
            lo_y = str(int(lo[:4]) - 3) + lo[4:]
            hi_m = str(pd.Timestamp(hi) + pd.Timedelta(days=60))[:10]
            return lo_y <= pub <= hi_m
        fy = 2000 + int(job.split("-")[1])          # 115-23-... is FY 2022-23
        return str(fy - 4) <= pub[:4] <= str(fy + 1)

    def add_tender(job, ind, method, confidence, printed):
        g = kppp.get(ind)
        if g is None:
            return
        note = None
        m = PREFIX.search(printed or "")
        if m:
            org, fy, dept = m.group(1).upper(), m.group(2), m.group(3).upper()
            h = g[(g.org == org) & (g.dept == dept)]
            if (h.fy == fy).any():
                h = h[h.fy == fy]
            if h.empty:
                # Letters print BD/PM/RD where KPPP files OW, same year and number.
                # Accept only when org + year + number leaves one tender, filed under OW
                # (the generic code). RD on the letter vs EL in KPPP is a different tender.
                h = g[(g.org == org) & (g.fy == fy)]
                if h.dept.nunique() != 1 or h.dept.iloc[0] != "OW":
                    skipped.append((job, ind, "printed prefix matches no KPPP tender")); return
                note = f"The letter prints department {dept}; KPPP files it under {h.dept.iloc[0]}."
                confidence = "medium" if confidence == "high" else confidence
            g = h
        elif "WO-9" in method:
            # WO-9 "notifications" are often newspaper pages carrying other
            # bodies' tenders, so a bare number there can belong to anyone.
            skipped.append((job, ind, "bare indent on a WO-9 page")); return
        elif g[["org", "dept", "fy"]].drop_duplicates().shape[0] > 1:
            skipped.append((job, ind, "bare indent shared by several departments")); return
        if not plausible(job, g):
            skipped.append((job, ind, "tender date does not fit the work order")); return
        j = jobs.setdefault(job, {"work_orders": [], "tenders": []})
        base = re.sub(r"/CALL-\d+$", "", g.tenderNumber.iloc[-1], flags=re.I)
        have = next((x for x in j["tenders"] if x["tender_number"].startswith(base)), None)
        if have:
            if method not in have["methods"]:
                have["methods"].append(method)
            rank = {"high": 2, "medium": 1, "low": 0}
            if rank[confidence] > rank[have["confidence"]]:
                have["confidence"] = confidence
                have.pop("note", None)
            return
        last = g.iloc[-1]
        j["tenders"].append({
            "indent": ind,
            "tender_number": last.tenderNumber,
            "calls": list(g.tenderNumber),
            "title": last.title,
            "published": str(last.publishedDate)[:10],
            "estimated_value": rupees(last.estimatedValue),
            "status": last.status,
            "printed_as": printed,
            "methods": [method],
            "confidence": confidence,
            **({"note": note} if note else {}),
        })

    for r in wo7[wo7.in_kppp].itertuples():
        add_tender(r.job, r.indent, "printed on WO-7 work order, read by vision",
                   "high" if r.confidence == "high" else "medium", r.tender_number_printed)
    for r in txt[txt.in_kppp].itertuples():
        url = "https://accounts.bbmp.gov.in/vssIFMS/Files1/" + r.filename
        f = WO / "text" / f"{r.job}__{r.slot}__{hashlib.sha1(url.encode()).hexdigest()[:8]}.txt"
        printed = None
        if f.exists():
            printed = next((m.group(0) for m in PREFIX.finditer(f.read_text()) if m.group(4) == r.indent), None)
        add_tender(r.job, r.indent, f"text layer of {r.slot}", "high", printed)

    for j in jobs.values():
        j["work_orders"].sort(key=lambda w: (w["date"] or "9999", w["number"]))
        if len(j["tenders"]) > 1:
            for x in j["tenders"]:
                x["several"] = True   # this job's documents name more than one tender

    counts = {
        "jobs_read": int(reg.job.nunique()),
        "jobs_with_work_order": sum(1 for j in jobs.values() if j["work_orders"]),
        "work_orders": sum(len(j["work_orders"]) for j in jobs.values()),
        "jobs_with_tender": sum(1 for j in jobs.values() if j["tenders"]),
        "jobs_with_high_tender": sum(1 for j in jobs.values()
                                     if any(x["confidence"] == "high" for x in j["tenders"])),
    }
    doc = {
        "generated": date.today().isoformat(),
        "scope": "Road jobs FY 2022-23 to 2025-26 that have a document list in job_codes "
                 f"({counts['jobs_read']} of about 2,105).",
        "source": "WO-7 Work Order letters, first 2 pages read by Gemini; WO-4 and WO-9 "
                  "text layers. Every tender indent checked against the KPPP workbook.",
        "caveat": "Read from scanned letters by a model. A work-order number is copied as "
                  "printed; some print the serial blank. A job with no tender here is not "
                  "evidence the work had no tender.",
        "counts": counts,
        "jobs": dict(sorted(jobs.items())),
    }
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
    print(counts, f"{OUT.stat().st_size / 1e6:.2f} MB")
    print(f"skipped {len(skipped)} indent hits:", Counter(x[2] for x in skipped))


def cross_check(doc) -> None:
    """Printed numbers and work names check each other.

    * A printed tender whose KPPP title does not resemble the job's work name
      came from a letter for another work filed under this job. Demote to low:
      build_roads.py shows only high and medium.
    * Where nothing printed survives, add the tender matched by work name +
      contractor is the KPPP winner + date (pipeline/wo_register/name_bidder_match.py).
    """
    import sys
    sys.path.insert(0, str(HERE / "pipeline" / "wo_register"))
    import name_bidder_match as M
    links = WO / "name_bidder_links.csv"
    if not links.exists():
        print("no name_bidder_links.csv; run name_bidder_match.py run first"); return
    jobs, _ = M.load()
    desc = jobs.set_index("job_number").desc
    demoted = added = 0
    for job, v in doc["jobs"].items():
        for x in v["tenders"]:
            if x.get("matched") or job not in desc.index:
                continue
            x["name_score"] = M.name_score(desc[job], x["title"])
            if x["name_score"] < 0.5 and x["confidence"] != "low":
                x["confidence"] = "low"
                x["note"] = ("Printed on a letter filed with this job, but the tender's "
                             "work name is a different work.")
                demoted += 1
    m = pd.read_csv(links)
    m = m[m.confidence.isin(["high", "medium"])]
    for r in m.itertuples():
        v = doc["jobs"].setdefault(r.job, {"work_orders": [], "tenders": []})
        if any(x["confidence"] in ("high", "medium") for x in v["tenders"]):
            continue
        v["tenders"].append({
            "indent": re.search(r"INDENT(\d+)", r.tender_number).group(1),
            "tender_number": r.tender_number, "title": r.title, "published": r.published,
            "calls": int(r.calls), "printed_as": None, "matched": True,
            "methods": ["matched by work name, contractor is the KPPP winner, and date; not printed"],
            "name_score": float(r.name_score),
            "confidence": "medium",
        })
        added += 1
    print(f"cross-check: demoted {demoted} printed links; added {added} matched links")


def clean_existing() -> None:
    """Apply the WO-9 and date checks to the committed work_orders.json in place.
    For when this Mac lacks some of the readings the file was built from."""
    doc = json.loads(OUT.read_text())
    dropped = Counter()
    for job, v in doc["jobs"].items():
        dates = sorted(w["date"] for w in v["work_orders"] if w.get("date"))
        keep = []
        for x in v["tenders"]:
            only_wo9 = all("WO-9" in m for m in x["methods"])
            if only_wo9 and not x.get("printed_as"):
                dropped["bare indent on a WO-9 page"] += 1; continue
            pub = x.get("published") or ""
            if dates:
                lo = str(int(dates[0][:4]) - 3) + dates[0][4:]
                hi = str(pd.Timestamp(dates[-1]) + pd.Timedelta(days=60))[:10]
                ok = lo <= pub <= hi
            else:
                fy = 2000 + int(job.split("-")[1])
                ok = str(fy - 4) <= pub[:4] <= str(fy + 1)
            if not ok:
                dropped["tender date does not fit the work order"] += 1; continue
            keep.append(x)
        for x in keep:
            x.pop("several", None)
            if len(keep) > 1:
                x["several"] = True
        v["tenders"] = keep
    cross_check(doc)
    c = doc["counts"]
    c["jobs_matched_only"] = sum(1 for v in doc["jobs"].values()
                                 if v["tenders"] and all(x.get("matched") for x in v["tenders"]))
    c["jobs_with_tender"] = sum(1 for v in doc["jobs"].values() if v["tenders"])
    c["jobs_with_high_tender"] = sum(1 for v in doc["jobs"].values()
                                     if any(x["confidence"] == "high" for x in v["tenders"]))
    doc["generated"] = date.today().isoformat()
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
    print(c, "| dropped:", dict(dropped))


if __name__ == "__main__":
    import sys
    clean_existing() if sys.argv[1:] == ["clean"] else main()
