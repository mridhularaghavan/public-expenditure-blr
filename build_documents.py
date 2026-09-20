#!/usr/bin/env python3
"""
Build the document index for the jobs in the road dataset.

    python3 build_documents.py

Reads  ped-map/data/roads.json          (which jobs to index)
       bills-filtered-2026-09-17.xlsx   (source_document_urls, and the money)
Writes ped-map/data/documents.json

WHY THE SLOT CODE MATTERS
-------------------------
BBMP names every uploaded file with a slot code:

    WB-RH--69847934-RoadHistoryRpt.pdf
    ^^ ^^
    |  +-- slot: which box on the upload form
    +----- stage: WO = work order, WB = bill

The slot says what the document is. It parses 99% of 132,288 files and needs
no model and no downloads. That is the whole document taxonomy, for free.

WHAT IS DELIBERATELY EXCLUDED
-----------------------------
Slots WO-11, WO-12 and WO-13 are contractor PAN cards, GST certificates and
trade licences. A PAN card carries a photograph and a date of birth. BBMP
published them; that is not a reason for this project to republish them. They
are dropped here and never written to the output.

Contractor name and BBMP registration number are kept. Those are printed on
the Road History sheet and are properly public.
"""
from __future__ import annotations

import json
import re
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent


def _path(var: str, default: Path) -> Path:
    """Same run-path override the read steps use, so a scale run cannot
    overwrite the pilot index the live map reads."""
    import os
    v = os.environ.get(var)
    return Path(v).expanduser().resolve() if v else default


# BBMP budget head code -> what it means in words a citizen uses. The
# official name is kept alongside; this is a gloss, never a replacement.
BUDGET_HEADS = {
    "P3726": "The ward's own road budget. Every ward gets a fixed yearly pot "
             "- Rs 1.2 crore for an old ward, Rs 1.8 crore for a new one.",
    "P3877": "Amruth Nagarothana, a state scheme for city development.",
    "P3867": "Repairing roads that BWSSB dug up to lay water pipes.",
    "P3075": "The minister in charge of Bengaluru chose this work.",
    "P1878": "An earmarked welfare fund, 18 per cent of the ward's works.",
    "P3111": "State Finance Commission money, not tied to a scheme.",
    "P1771": "The zone's general public works budget.",
    "P0190": "The Mayor chose this work.",
    "P3296": "14th Finance Commission money for road and footpath upkeep.",
    "P3744": "CM's Nava Nagarothana road development scheme.",
    "P2415": "The Taxation and Finance Committee's reserve fund.",
    "P2178": "The Deputy Mayor chose this work.",
    "P3591": "A special grant of Rs 10 crore each to ten named wards.",
    "P0541": "The Commissioner chose this work.",
    "P3588": "A special grant of Rs 20 crore to each of eight assembly "
             "constituencies.",
    "P3175": "A special grant of Rs 4 crore each to nine named wards.",
    "P2337": "A programme for economically backward classes.",
}

# The head's own official name says so. Derived, not hand-listed, so a head
# this pilot has never seen is still classified correctly.
_DISCRETIONARY = re.compile(r"discretionary|sanctioned by", re.I)


def split_budget_head(raw):
    """'P3726 Zonal Public Works - POW ...' -> code, official name."""
    if not raw or not str(raw).strip():
        return None, None
    s = str(raw).strip()
    m = re.match(r"^(P\d+)\s+(.*)$", s, re.S)
    if not m:
        return None, re.sub(r"\s+", " ", s)
    return m.group(1), re.sub(r"\s+", " ", m.group(2))


ROADS = _path("ROADS_OUT", ROOT / "data" / "roads.json")
BILLS = _path("BILLS", Path.home() / "Downloads" / "bills-filtered-2026-09-17.xlsx")
OUT = _path("DOCS_OUT", ROOT / "data" / "documents.json")

# Slot code -> what the document is. Read off the descriptive tail of the
# filename, counted across all 132,288 files in the corpus.
SLOTS = {
    "WO-1": ("Estimate", "What the work was expected to cost"),
    "WO-2": ("Administrative Sanction", "Permission to spend"),
    "WO-3": ("Technical Sanction", "Engineering approval of the estimate"),
    "WO-4": ("Schedule B / BoQ", "Priced bill of quantities"),
    "WO-5": ("Schedule B (second copy)", "Duplicate of the BoQ"),
    "WO-6": ("Agreement", "The signed contract"),
    "WO-7": ("Work Order", "Instruction to start"),
    "WO-8": ("DPR / PMC work order", "Project report or consultant order"),
    "WO-9": ("Tender notification", "The tender this work came from"),
    "WO-10": ("PMC work order", "Consultant order"),
    "WO-JC": ("Job code certificate", "Confirms the job number"),
    "WB-RH": ("Road History", "Coordinates, street id, defect liability"),
    "WB-MB": ("Measurement Book", "What was actually built, measured"),
    "WB-QC": ("Quality Control report", "Material and workmanship tests"),
    "WB-CC": ("Completion Certificate", "Declared finished"),
    "WB-Bill": ("Bill form", "The amount claimed"),
    "WB-IR": ("Inspection Report", "Site inspection"),
    "WB-photo1": ("Photo — before", "Site before the work"),
    "WB-photo2": ("Photo — during", "Work in progress"),
    "WB-photo3": ("Photo — after", "Site after the work"),
    "WB-Chart": ("Chart or sketch", "Bar chart, lead chart, sketch"),
    "WB-GSTInv": ("GST invoice", "Tax invoice"),
    "WB-Ot": ("Other", "Mixed: extra measurement, extension of time, notes"),
    "BA": ("Bill annexure", "Mixed attachments to the bill"),
    "Pmc": ("PMC report", "Consultant report"),
}

# Never index, never publish. See the note at the top of this file.
PRIVATE = {"WO-11", "WO-12", "WO-13"}

PLACEHOLDER = re.compile(
    r"kali|khali|blank|blonk|not\s*app|^n\.?\s?a$|nota|notappl|empty|letr|lettr",
    re.I)

SLOT_RE = re.compile(r"^(W[BO]|BA|Pmc)-([A-Za-z0-9]{0,9})-")


def slot_of(fname: str) -> str:
    m = SLOT_RE.match(fname)
    if not m:
        return "UNPARSED"
    head, code = m.group(1), m.group(2)
    return head if head in ("BA", "Pmc") else f"{head}-{code or '?'}"


def tail_of(fname: str) -> str:
    f = urllib.parse.unquote(fname)
    f = re.sub(r"\.[A-Za-z]{2,4}$", "", f)
    return f.split("-")[-1].strip()


def main() -> None:
    if not ROADS.exists():
        raise SystemExit(f"{ROADS} not found — run build_roads.py first")
    if not BILLS.exists():
        raise SystemExit(f"{BILLS} not found")

    roads = json.loads(ROADS.read_text())
    jobs = {w["job_number"] for r in roads["roads"] for w in r["works"]}
    print(f"{len(jobs)} jobs in the road dataset")

    bills = pd.read_excel(BILLS, dtype=str)
    bills = bills[bills.job_number.isin(jobs)]
    print(f"{len(bills)} bills matched")

    docs = defaultdict(list)
    seen = set()
    skipped_private = 0
    for _, row in bills.iterrows():
        job = row.job_number
        for url in re.split(r"[\s,;|]+", row.source_document_urls or ""):
            url = url.strip()
            if not url.startswith("http") or url in seen:
                continue
            seen.add(url)
            fname = url.rsplit("/", 1)[-1]
            slot = slot_of(fname)
            if slot in PRIVATE:
                skipped_private += 1
                continue
            label, why = SLOTS.get(slot, ("Unclassified", ""))
            tail = tail_of(fname)
            docs[job].append({
                "slot": slot,
                "type": label,
                "what_it_is": why,
                "url": url,
                "filename": urllib.parse.unquote(fname),
                "looks_empty": bool(PLACEHOLDER.search(tail)),
            })

    # Money, straight from the bills. Amounts are integers in rupees.
    #
    # Two columns the dashboard used to throw away:
    #
    #   bill_type    'First and Final' is the common case but NOT the rule.
    #                57 of 171 bills are Running bills, and 28 jobs are paid
    #                more than once - one of them seven times.
    #   budget_head  which pot the money came out of. Populated on every
    #                bill, 17 distinct heads. Four of them are a named
    #                officeholder's discretionary grant, which is the
    #                question 'who chose this road' answered in one line.
    money = {}
    for job, grp in bills.groupby("job_number"):
        def total(col):
            v = pd.to_numeric(grp[col], errors="coerce").sum()
            return int(v) if pd.notna(v) else None
        # One row per bill, oldest first, so a citizen can see a job that was
        # paid in instalments as a sequence rather than a single total.
        seq = grp.sort_values("date", na_position="last")
        bill_rows, heads = [], {}
        for _, r in seq.iterrows():
            code, official = split_budget_head(r.get("budget_head"))
            if code or official:
                heads.setdefault(code or official, {
                    "code": code,
                    "official_name": official,
                    "plain": BUDGET_HEADS.get(code),
                    "discretionary": bool(_DISCRETIONARY.search(official or "")),
                })
            def rupees(v):
                v = pd.to_numeric(v, errors="coerce")
                return int(v) if pd.notna(v) else None
            bill_rows.append({
                "type": (str(r.get("bill_type")).strip()
                         if pd.notna(r.get("bill_type")) else None),
                "date": str(r["date"]) if pd.notna(r.get("date")) else None,
                "gross": rupees(r.get("gross_amount")),
                "net": rupees(r.get("net_amount")),
                "budget_head": code,
            })

        money[job] = {
            "n_bills": len(grp),
            "bills": bill_rows,
            # In the order they were paid, repeats collapsed. 'Running, then
            # Second and Final' is the story; 'First and Final' alone is not.
            "bill_types": list(dict.fromkeys(
                b["type"] for b in bill_rows if b["type"])),
            "paid_in_instalments": len(bill_rows) > 1,
            "budget_heads": list(heads.values()),
            "gross_paid": total("gross_amount"),
            "net_paid": total("net_amount"),
            "deductions": total("deduction_amount"),
            "contractors": sorted({c for c in grp.contractor_name.dropna()}),
            "first_bill": min(grp.date.dropna(), default=None),
            "last_bill": max(grp.date.dropna(), default=None),
            "rtgs_dates": sorted({d for d in grp.rtgs_date.dropna()}),
        }

    payload = {
        "generated": roads["generated"],
        "note": "Contractor PAN, GST and trade licence documents (slots "
                "WO-11/12/13) are deliberately excluded.",
        "slot_legend": {k: {"type": v[0], "what_it_is": v[1]}
                        for k, v in SLOTS.items()},
        "documents": {j: sorted(v, key=lambda d: d["slot"])
                      for j, v in docs.items()},
        "money": money,
    }
    OUT.write_text(json.dumps(payload, indent=1))

    n = sum(len(v) for v in docs.values())
    empty = sum(1 for v in docs.values() for d in v if d["looks_empty"])
    print(f"{n} documents for {len(docs)} jobs "
          f"({empty} look like placeholders)")
    print(f"{skipped_private} contractor identity documents excluded")
    print("\nby type:")
    for slot, c in Counter(d["slot"] for v in docs.values()
                           for d in v).most_common():
        print(f"  {c:>4}  {slot:<10} {SLOTS.get(slot, ('?',))[0]}")
    print(f"\nwrote {OUT}")

    # This step runs last in the build, so it is the one place where both
    # files exist. The names BBMP typed are canonicalised here rather than in
    # either builder, so the rule lives in one file and a rebuild reproduces
    # exactly what the live map shows. Raw values are kept alongside.
    import normalise_names
    stats, _, _ = normalise_names.apply(ROADS, OUT, write=True)
    print("\nnames canonicalised:")
    for k, v in sorted(stats.items()):
        print(f"  {v:>5}  {k}")


if __name__ == "__main__":
    main()
