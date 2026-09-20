#!/usr/bin/env python3
"""
Write one row per published number, with the document it came from.

    python3 build_facts.py

Reads  ped-map/data/roads.json          works, segments, dates
       ped-map/data/documents.json      the bill ledger, and every file's URL
       ped-map/data/contracts.json      agreed values, and the ones rejected
       pipeline/cc/completion.json      final cost, saving, completion date
       pipeline/tender_link/links.json  the tender, where one was found
Writes ped-map/out/facts.csv

WHY THIS FILE IS LONG AND NOT WIDE
----------------------------------
A work has one sanction but many segments, many bills and many documents. A
row per work cannot hold them, and leaves nowhere to say where each number
came from. So the grain here is ONE NUMBER, not one work:

    job_number,field,value,...,source_doc,source_url,method,confidence

To read one work, filter by `job_number`. To compare one field across works,
filter by `field`. To rebuild a wide sheet, pivot on the two.

REJECTED FIGURES ARE ROWS TOO
-----------------------------
A value the arithmetic threw out still appears, with `confidence` saying it
was rejected and `note` saying why. That is the point of the file: it is the
audit trail, not the summary. Publishing only what we accepted would hide the
judgement calls, and the judgement calls are where the mistakes live.

All amounts are integers in rupees.
"""
from __future__ import annotations

import csv
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _path(var: str, default: Path) -> Path:
    """Run-path override, as in the read and build steps, so this always
    exports whichever run the map is currently serving."""
    v = os.environ.get(var)
    return Path(v).expanduser().resolve() if v else default


ROADS = _path("ROADS_OUT", ROOT / "data" / "roads.json")
DOCUMENTS = _path("DOCS_OUT", ROOT / "data" / "documents.json")
CONTRACTS = _path("CONTRACTS_OUT", ROOT / "data" / "contracts.json")
CC = _path("CC_OUT", ROOT / "pipeline" / "cc") / "completion.json"
LINKS = _path("TENDER_OUT", ROOT / "pipeline" / "tender_link") / "links.json"
OUT = _path("CSV_OUT", ROOT / "out") / "facts.csv"

COLS = ["job_number", "field", "value", "unit", "source", "source_slot",
        "source_doc", "source_url", "method", "confidence", "note"]

LEDGER = "BBMP bill ledger"
SHEET = "Road History sheet"


def rupees(v):
    """Amounts are integers in rupees. Model reads arrive as floats, and a
    tender with no published value arrives as NaN, which is not a number."""
    if v is None or v == "":
        return None
    f = float(v)
    return None if f != f else int(round(f))


def load(p, default=None):
    return json.loads(p.read_text()) if p.exists() else default


def main() -> None:
    roads = load(ROADS)
    if roads is None:
        raise SystemExit(f"{ROADS} not found — run build_roads.py first")
    docs = load(DOCUMENTS, {"documents": {}, "money": {}})
    contracts = (load(CONTRACTS, {"contracts": {}}) or {}).get("contracts", {})
    completion = (load(CC, {"works": []}) or {}).get("works", [])
    links = load(LINKS, {}) or {}

    # Every figure has to name the page it is printed on. The Road History
    # sheet is where the sanction, the dates and the segments are printed.
    doc_url, rh = {}, {}
    for job, items in (docs.get("documents") or {}).items():
        for it in items:
            doc_url[it["filename"]] = it["url"]
            if it["slot"] == "WB-RH" and job not in rh:
                rh[job] = it

    rows = []

    def add(job, field, value, unit, source, slot=None, doc=None, url=None,
            method=None, confidence=None, note=None):
        if value is None or value == "":
            return
        rows.append({"job_number": job, "field": field, "value": value,
                     "unit": unit, "source": source, "source_slot": slot,
                     "source_doc": doc, "source_url": url, "method": method,
                     "confidence": confidence, "note": note})

    def from_sheet(job, field, value, unit, method="vision", confidence="medium",
                   note=None):
        r = rh.get(job) or {}
        add(job, field, value, unit, SHEET, "WB-RH", r.get("filename"),
            r.get("url"), method, confidence, note)

    # ---- what the Road History sheet prints, plus the segments on it
    seen_work = set()
    for road in roads["roads"]:
        for w in road["works"]:
            job = w["job_number"]
            if job not in seen_work:
                seen_work.add(job)
                from_sheet(job, "sanctioned", rupees(w.get("sanctioned")), "rupees")
                from_sheet(job, "work_order_no", w.get("work_order_no"), "text")
                from_sheet(job, "work_order_date", w.get("work_order_date"), "date")
                from_sheet(job, "contractor", w.get("contractor"), "text")
                from_sheet(job, "dlp_from", w.get("dlp_from"), "date")
                from_sheet(job, "dlp_to", w.get("dlp_to"), "date")
            for sg in (w.get("segments_here") or []):
                n = sg.get("n")
                from_sheet(job, f"segment_{n}_length_m", sg.get("len"), "metres")
                from_sheet(
                    job, f"segment_{n}_length_ratio", sg.get("length_ratio"),
                    "ratio",
                    method="haversine_vs_printed_length",
                    confidence=("rejected" if sg.get("length_check") is False
                                else "high"),
                    note=("the two coordinates disagree with the printed "
                          "length — not drawn on the map"
                          if sg.get("length_check") is False else
                          "distance between the recorded points agrees with "
                          "the printed length"))
        add(road["road_id"], "road_identity_method", road["identity"]["method"],
            "text", "derived", method=road["identity"]["method"],
            confidence=road["identity"]["confidence"],
            note=road["identity"].get("note") or None)

    # ---- what BBMP actually paid
    for job, m in (docs.get("money") or {}).items():
        for field, unit in (("gross_paid", "rupees"), ("net_paid", "rupees"),
                            ("deductions", "rupees"), ("n_bills", "count")):
            v = m.get(field)
            add(job, field, rupees(v) if unit == "rupees" else v, unit,
                LEDGER, method="ledger", confidence="high")
        add(job, "last_bill", str(m.get("last_bill") or "")[:10], "date",
            LEDGER, method="ledger", confidence="high")

    # ---- what the agreement says, including the figures we threw out
    for job, e in contracts.items():
        best = e.get("contract_value")
        for c in (e.get("candidates") or []):
            accepted = best is not None and float(c["value"]) == float(best)
            # A figure can fail the arithmetic, or pass it and simply not be
            # the one taken — several documents restate the same contract and
            # the lowest is used. Those are different things and the file has
            # to say which happened.
            if accepted:
                conf, note = e.get("confidence"), VERDICT_NOTE.get(c["verdict"])
            elif c["verdict"] == "contract_value":
                conf = "not_chosen"
                note = ("passed the check, but a lower figure from another "
                        "document was taken — a contract is not bid upward")
            else:
                conf, note = "rejected", VERDICT_NOTE.get(c["verdict"],
                                                          c["verdict"])
            add(job, "contract_value" if accepted else "contract_value_other",
                rupees(c["value"]), "rupees", "Agreement", c.get("slot"),
                c.get("doc"), doc_url.get(c.get("doc")),
                method=f"vision:{c.get('pass')}", confidence=conf, note=note)
        from_sheet(job, "discount_pct", e.get("discount_pct"), "percent",
                   method="contract_value vs sanctioned",
                   confidence=e.get("confidence"))
        add(job, "tender_indent", e.get("tender_indent"), "text",
            "Agreement or tender notice", method="read_from_document",
            confidence="high")
        d = e.get("disagreement")
        if d:
            add(job, "records_disagree", d["kind"], "text", "derived",
                method="figures compared across documents", confidence="high",
                note=d["note"] + " Not adjudicated.")

    # ---- what the completion certificate says
    for w in completion:
        job = w["job"]
        for field, unit in (("final_cost", "rupees"), ("saving", "rupees"),
                            ("excess", "rupees")):
            add(job, field, rupees(w.get(field)), unit,
                "Completion Certificate", "WB-CC", method="vision",
                confidence="medium", note=w.get("note") or None)
        add(job, "completion_date", w.get("completion_date"), "date",
            "Completion Certificate", "WB-CC", method="vision",
            confidence="medium")
        add(job, "completion_verdict", w.get("verdict"), "text",
            "Completion Certificate", "WB-CC",
            method="final_cost vs sanctioned", confidence="medium",
            note=w.get("note") or None)

    # ---- the tender, where one was found
    for job, v in links.items():
        for t in (v.get("tenders") or []):
            add(job, "tender_number", t["tender_number"], "text", "KPPP export",
                method=v.get("method"), confidence=v.get("confidence"))
            add(job, "tender_estimated_value", rupees(t.get("estimated_value")),
                "rupees", "KPPP export", method=v.get("method"),
                confidence=v.get("confidence"),
                note="the tender's estimate, not this work's contract")

    rows.sort(key=lambda r: (r["job_number"], r["field"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=COLS)
        wr.writeheader()
        wr.writerows(rows)

    fields = {}
    for r in rows:
        fields[r["field"].split("_")[0]] = fields.get(r["field"].split("_")[0], 0) + 1
    print(f"wrote {OUT}")
    print(f"  {len(rows):,} facts across {len({r['job_number'] for r in rows})} keys")
    print(f"  {sum(1 for r in rows if r['confidence'] == 'rejected'):,} rejected "
          "figures kept, with the reason")
    print(f"  {sum(1 for r in rows if r['source_url']):,} rows carry a link to "
          "the document")


VERDICT_NOTE = {
    "contract_value": "below the sanctioned amount and within the plausible band",
    "equals_sanctioned": "equals the sanctioned amount — this is the estimate "
                         "restated, not the contract",
    "out_of_band": "outside the plausible band against the sanctioned amount",
    "package_level": "several times what this job was paid — the agreement "
                     "covers a family of jobs, so this is the family total",
    "matches_payment": "far above the sanctioned amount but within a plausible "
                       "band of what BBMP paid — the sanction is the figure "
                       "out of step",
    "no_sanction_to_check": "no sanctioned amount to check it against",
}


if __name__ == "__main__":
    main()
