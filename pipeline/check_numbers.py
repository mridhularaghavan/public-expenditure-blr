#!/usr/bin/env python3
"""Recount every number in NUMBERS.md and stop if one has moved.

    python3 pipeline/check_numbers.py

Run from ped-map. Each number is counted one way only, from one file.
EXPECTED holds the published figures. If a count differs, the script lists
it and exits with an error. Do not edit EXPECTED to make the check pass:
a changed number needs a dated entry in the NUMBERS.md change log first.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd

MAP = Path(__file__).resolve().parent.parent
sys.path.append(str(MAP))  # repo, for ped.config
from ped import config  # noqa: E402
from ped import allocation, crosswalk  # noqa: E402
from ped import sectors as sector_rules  # noqa: E402
from ped.evidence import own_sanctions  # noqa: E402

TOP = config.DATA_DIR
EXT = MAP / "data" / "lists" / "extracted"

EXPECTED = {
    "N1 job numbers in payments, FY 2023-26": 4581,
    "N2 road jobs": 2133,
    "N2a road only": 654,
    "N2b mixed road package": 1479,
    "N3 road jobs with a document list": 1001,
    "N3x road jobs with no document list": 1132,
    "N4 road jobs with a document found, any source": 1993,
    "N4x road jobs with no document found": 140,
    "N5 road jobs with an official work order": 1719,
    "N5a distinct official work orders on road jobs": 2211,
    "N6 road jobs linked to a KPPP tender": 735,
    "N7 road tenders awarded 1 Apr - 29 Oct 2026": 218,
    "N7a of which time allowed read": 177,
    "N8a road jobs with a Work Order letter read (WO-7)": 1815,
    "N8b road jobs with an Agreement read (WO-6)": 1684,
    "N8c road jobs with a Completion Certificate read": 938,
    "N8d road jobs with a Road History sheet read": 798,
    "N8e road jobs with an estimate or sanction read (WO-1, WO-2)": 569,
    "N9a sector: Roads and footpaths": 2133,
    "N9b sector: Roads and footpaths (not in v1 road list)": 19,
    "N9c sector: Drains, SWD and flood control": 605,
    "N9d sector: Water supply and borewells": 372,
    "N9e sector: Parks, trees and landscaping": 111,
    "N9f sector: Lakes and water bodies": 332,
    "N9g sector: Buildings and public facilities": 344,
    "N9h sector: Labour, vehicles and operations": 110,
    "N9i sector: Streetlights, electrical works and signs": 408,
    "N9j sector: Waste, sanitation and debris": 68,
    "N9k sector: Consultancy and surveys": 3,
    "N9l sector: Other or unclear": 76,
    "N9m jobs naming more than one sector": 1848,
    "N9n v1 road jobs resting on work-order title only": 33,
}
N10 = {"Drains, SWD and flood control": ("Drains", ["N10a", "N10d", "N10e", "N10f", "N10g", "N10h", "N10s"]),
       "Streetlights, electrical works and signs": ("Streetlights", ["N10b", "N10i", "N10j", "N10k", "N10l", "N10m", "N10t"]),
       "Water supply and borewells": ("Water", ["N10c", "N10n", "N10o", "N10p", "N10q", "N10r", "N10u"])}
N10_WHAT = ["jobs with a document list", "WO-7", "WO-6", "WO-9", "WO-2", "WB-CC", "jobs linked to a KPPP tender"]
EXPECTED.update({f"{ids[i]} {name}: {N10_WHAT[i]}": v for name, ids, vals in (
    ("Drains", N10["Drains, SWD and flood control"][1], [426, 390, 379, 219, 376, 261, 222]),
    ("Streetlights", N10["Streetlights, electrical works and signs"][1], [79, 79, 78, 40, 79, 76, 36]),
    ("Water", N10["Water supply and borewells"][1], [129, 129, 128, 93, 126, 108, 77])) for i, v in enumerate(vals)})
READ = {"N8a road jobs with a Work Order letter read (WO-7)": "04_work_order_wo7.csv",
        "N8b road jobs with an Agreement read (WO-6)": "05_agreement_wo6.csv",
        "N8c road jobs with a Completion Certificate read": "02_completion_certificate.csv",
        "N8d road jobs with a Road History sheet read": "01_road_history.csv",
        "N8e road jobs with an estimate or sanction read (WO-1, WO-2)": "03_sanction.csv"}


N11_VERDICTS = [("N11a", "Tendered: named work", 16), ("N11b", "Tendered: same kind of work", 51),
                ("N11c", "Tendered: part of a programme", 20), ("N11d", "Tendered before the speech only", 50),
                ("N11e", "Early step only (consultancy / study)", 8), ("N11f", "Tendered, then recalled", 6),
                ("N11g", "Possible: inside a package, check", 14), ("N11h", "No tender found", 126),
                ("N11i", "Not a tender item", 41), ("N11j", "Too broad to match", 37)]
EXPECTED.update({"N11 budget works promises, five speeches": 369})
EXPECTED.update({f"{i} promises: {v}": n for i, v, n in N11_VERDICTS})
EXPECTED.update({"N11k promises with verdict set by hand": 155,
                 "N11l promises with a tender of some kind": 165,
                 "N11m of which tendered by GBA, B-SMILE or BBMP": 21,
                 "N11n Rs crore promised, tendered before the speech only": 3283,
                 "N11o Rs crore promised, tendered then recalled": 812,
                 "N11p Rs crore promised, no tender found": 1055,
                 "N11q park-maintenance tenders since 1 Apr 2026, recalled": 307})

# N12-N14: the start page's money story (10 Nov 2026), counted from the built
# site data, and B-SMILE tenders, counted from the tender table.
EXPECTED.update({
    "N12 Rs crore gross paid, works on the site": 9538,
    "N12a works on the site": 4666,
    "N12b Rs crore by payment category: GOKN - Ward": 2283,
    "N12c Rs crore by payment category: Corp_GOK Fund": 1094,
    "N12d Rs crore by payment category: GOK-Commissioner Discretionary Category": 1000,
    "N12e Rs crore by payment category: Corp_Corporation Fund": 859,
    "N12f Rs crore by payment category: Amrutha Nagrothana": 778,
    "N12g Rs crore by payment category: Category not printed": 355,
    "N12h Rs crore by payment category: 61 other": 3169,
    "N12i payment categories on site bills": 67,
    "N12j Rs crore by budget head: P3877": 4308,
    "N12k Rs crore by budget head: P3879": 1514,
    "N12l Rs crore by budget head: P3726": 588,
    "N12m Rs crore by budget head: P3867": 354,
    "N12n Rs crore by budget head: P2902": 307,
    "N12o Rs crore by budget head: P3803": 281,
    "N12p Rs crore by budget head: 65 other": 2187,
    "N12q budget heads on site bills": 71,
    "N13 B-SMILE tenders on KPPP, to 1 Nov 2026": 76,
    "N13a B-SMILE tenders awarded": 3,
    "N13b B-SMILE tenders recalled": 17,
    "N14 works with their own sanction order read": 1677,
    "N14a most senior sanction signer: Commissioner": 515,
    "N14b most senior sanction signer: Executive Engineer": 414,
    "N14c most senior sanction signer: Chief Engineer": 295,
    "N14d most senior sanction signer: Chief Commissioner": 125,
    "N14e most senior sanction signer: Council or Standing Committee": 94,
    "N14f most senior sanction signer: Not printed, or not readable": 80,
    "N14g most senior sanction signer: Administrator": 71,
    "N14h most senior sanction signer: State government": 68,
    "N14i most senior sanction signer: Superintending Engineer": 15,
})

# N15: who asked for a road work, as its sanction order says (start page,
# 10 Nov 2026). Base: road works on the site (job number, split by ward map where shared), not N2.
N15_SOURCES = [('a', 'An engineer inspected the site', 196), ('b', 'Other', 0), ('c', 'State government order', 91), ('d', 'Council or standing committee', 3), ('e', 'Minister', 50), ('f', 'MLA', 52), ('g', 'Corporator', 0), ('h', "Citizens or residents' association", 0), ('i', 'Mayor', 1)]
EXPECTED.update({
    "N15 road works on the site": 2425,
    "N15r road works with their own sanction order read": 566,
    "N15s of which the order says who asked": 330,
    **{f"N15{i} orders naming: {lab}": n for i, lab, n in N15_SOURCES},
})

# N17: park works on the site by budget head (16 Nov 2026), from meta.json story.park_heads.
EXPECTED.update({
    "N17 Rs crore gross paid, park works on the site": 435,
    "N17a Rs crore, park works, budget head: P3877": 300,
    "N17b Rs crore, park works, budget head: P3803": 61,
    "N17c Rs crore, park works, budget head: P3918": 27,
    "N17d Rs crore, park works, budget head: 18 other": 48,
    "N17e park works paid from P3918, all with a 2024-25 job number": 30,
})

# N18: does the sanction order give a reason for the work? (17 Nov 2026,
# explainer "Funding and approval"). From 03_sanction.csv, the N2 road jobs.
# One row per order read; a job can have several.
EXPECTED.update({
    "N18 sanction orders read that are the job's own work": 963,
    "N18a of which the order records a reason": 301,
    "N18j road jobs these orders cover": 534,
})

# N19: road jobs whose bills name a city-wide office, not a ward (20 Nov 2026).
# payments_live ward_scheme == "special" on every bill of the job.
EXPECTED.update({
    "N19 road jobs whose bills name a city-wide office, not a ward": 202,
})

# N22: where the money goes on the live site (ward pages), 11 Dec 2026.
# ped/allocation.py on data/site/work/*.json: every rupee of N12 in one of three places.
EXPECTED.update({
    "N22 Rs crore split between 2025 wards by area": 5374,
    "N22a Rs crore paid by city-wide offices, not split between wards": 4124,
    "N22b Rs crore with no ward we can use": 40,
    "N22c works that give money to at least one 2025 ward": 3777,
    "N22d works paid by city-wide offices": 883,
})


# N16: per-ward amounts in the 2026-27 budget speeches (16 Nov 2026). Rupees, read
# from the phrase that must appear in the speech quote at that page and para.
N16_LINES = [
    ("N16a", "central", 22, 40, "₹1.5 crores per ward", 15000000),
    ("N16b", "central", 22, 40, "₹75 lakhs per ward", 7500000),
    ("N16c", "east", 63, 61, "Rs.2.25 crore per ward", 22500000),
    ("N16d", "north", 72, 122, "₹1.50 crores per ward", 15000000),
    ("N16e", "north", 72, 122, "₹20 lakhs per ward have been allocated for desilting drains", 2000000),
    ("N16f", "north", 72, 122, "₹10 lakhs per ward for filling potholes", 1000000),
    ("N16g", "north", 72, 122, "₹20 lakhs per ward for repair and maintenance of traffic", 2000000),
    ("N16h", "north", 72, 123, "Rs. 25 lakh per ward", 2500000),
    ("N16i", "south", 53, 37, "₹2.25 crores to each ward", 22500000),
    ("N16j", "west", 36, 95, "Rs. 1.50 Crores for capital works", 15000000),
    ("N16k", "west", 36, 95, "Rs. 75.00 Lakhs for maintenance works per ward", 7500000),
]
EXPECTED.update({f"{i} {corp} per ward, rupees (p{pg}, para {para})": rs for i, corp, pg, para, _, rs in N16_LINES})


# N20/N21: the 4,581 jobs (N1) against the site (N12a, N12), by sector (20 Nov 2026, demo slide).
N20_SECTORS = [('N20b', 'N20h', 'roads', 'Roads', 2425, 6350), ('N20c', 'N20i', 'drains', 'Drains', 767, 1915), ('N20d', 'N20j', 'water', 'Water supply', 430, 259), ('N20e', 'N20k', 'streetlights', 'Streetlights', 415, 182), ('N20f', 'N20l', 'parks', 'Parks', 206, 435), ('N20g', 'N20m', 'lakes', 'Lakes', 423, 397)]
N21_CATS = [('N21a', 'N21g', 'Buildings and public facilities', 'Buildings and public facilities', 305, 442), ('N21b', 'N21h', 'Labour, vehicles and operations', 'Labour, vehicles and operations', 97, 33), ('N21c', 'N21i', 'Other or unclear', 'Other or unclear', 72, 53), ('N21d', 'N21j', 'Waste, sanitation and debris', 'Waste, sanitation and debris', 65, 38), ('N21e', 'N21k', 'Roads and footpaths (not in v1 road list)', 'Road work the v1 list missed', 19, 37), ('N21f', 'N21l', 'Consultancy and surveys', 'Consultancy and surveys', 2, 16)]
EXPECTED.update({
    "N20 job numbers on the site": 4441,
    "N20a extra works: job numbers shown as two works": 225,
    **{f"{a} works on the site: {lab}": w for a, _, _, lab, w, _ in N20_SECTORS},
    **{f"{b} Rs crore, works on the site: {lab}": cr for _, b, _, lab, _, cr in N20_SECTORS},
    "N20n Rs crore, other half of shared job numbers, off the site": 150,
    "N20o job numbers on the site that are not in N1 (first paid Nov or Dec 2026)": 420,
    "N21 job numbers not on the site": 560,
    "N21r Rs crore paid to job numbers not on the site": 619,
    **{f"{a} jobs not on the site: {lab}": j for a, _, _, lab, j, _ in N21_CATS},
    **{f"{b} Rs crore, jobs not on the site: {lab}": cr for _, b, _, lab, _, cr in N21_CATS},
})

def count() -> dict[str, int]:
    c = {}
    cat = pd.read_csv(MAP / "data" / "lists" / "job_categories_v1.csv", dtype=str)
    c["N1 job numbers in payments, FY 2023-26"] = cat.job_number.nunique()

    r = pd.read_csv(MAP / "data" / "lists" / "road_job_list_v1.csv", dtype=str)
    road = r[sector_rules.is_road(r.status)]
    jobs = set(road.job_number)
    c["N2 road jobs"] = len(jobs)
    c["N2a road only"] = int((road.status == "Road").sum())
    c["N2b mixed road package"] = int((road.status == "Mixed road package").sum())

    jc = set(pd.read_parquet(TOP / "data" / "job_codes.parquet", columns=["WO"]).WO.astype(str).str.strip())
    c["N3 road jobs with a document list"] = len(jobs & jc)
    c["N3x road jobs with no document list"] = len(jobs - jc)

    read = set()
    for f in sorted(EXT.glob("0*.csv")):
        d = pd.read_csv(f, dtype=str, usecols=["job_number", "read_status"])
        read |= set(d[d.read_status == "read"].job_number)
    found = (jobs & jc) | (jobs & read)
    c["N4 road jobs with a document found, any source"] = len(found)
    c["N4x road jobs with no document found"] = len(jobs - found)

    w = pd.read_csv(TOP / "out" / "wo_register" / "work_order_register.csv", dtype=str)
    w = w[w.job.isin(jobs) & (w.work_order_number.fillna("").str.strip() != "")][["job", "work_order_number"]]
    # + work orders read by the bills-file run (17 Nov 2026), for jobs job_codes missed
    g = []
    for r in json.loads((MAP / "pipeline" / "bills_gap" / "state.json").read_text()).values():
        d = r.get("doc")
        if r.get("slot") == "WO-7" and r.get("read") == "ok" and isinstance(d, dict) \
                and "error" not in d and d.get("document_type") != "other" \
                and (d.get("work_order_number") or "").strip() and r["job"] in jobs:
            g.append((r["job"], d["work_order_number"].strip()))
    w = pd.concat([w, pd.DataFrame(g, columns=["job", "work_order_number"])])
    c["N5 road jobs with an official work order"] = w.job.nunique()
    c["N5a distinct official work orders on road jobs"] = w.work_order_number.nunique()

    k = pd.read_csv(EXT / "04_work_order_wo7.csv", dtype=str, usecols=["job_number", "tender_number"])
    # Only the 2,133 v1 road jobs (N2). Road works new in Nov 2026 are not in the base (17 Dec 2026).
    k = k.dropna()
    c["N6 road jobs linked to a KPPP tender"] = k[k.job_number.isin(jobs)].job_number.nunique()

    sys.path.insert(0, str(MAP / "pipeline" / "nit_period_awarded"))
    from run_awarded import ISSUER, sectors, topics
    t = pd.read_parquet(TOP / "data" / "tenders_2026-10-29.parquet")
    aw = pd.to_datetime(t.awardedDate, utc=True, errors="coerce")
    t = t[(aw >= pd.Timestamp("2026-04-01", tz="UTC")) & t.department.str.contains(ISSUER, case=False, na=False)
          & t.category.eq("WORKS")].drop_duplicates("tenderNumber")
    t = t[[("road" in sectors(topics(x.topicsJson), f"{x.title or ''} {x.description or ''}")) for x in t.itertuples()]]
    per = {p["tender_number"] for p in json.loads((MAP / "pipeline" / "nit_period_awarded" / "tender_periods.json").read_text())}
    c["N7 road tenders awarded 1 Apr - 29 Oct 2026"] = len(t)
    c["N7a of which time allowed read"] = int(t.tenderNumber.isin(per).sum())

    for k, f in READ.items():
        d = pd.read_csv(EXT / f, dtype=str, usecols=["job_number", "read_status"])
        c[k] = d[(d.read_status == "read") & d.job_number.isin(jobs)].job_number.nunique()

    sj = pd.read_csv(MAP / "data" / "lists" / "sector_job_list_v1.csv", dtype=str, keep_default_na=False)
    assert sj.job_number.is_unique
    n = sj.primary_sector.value_counts()
    for k in EXPECTED:
        if k.startswith("N9") and " sector: " in k:
            c[k] = int(n.get(k.split(" sector: ", 1)[1], 0))
    c["N9m jobs naming more than one sector"] = int((sj.multi_sector == "True").sum())
    c["N9n v1 road jobs resting on work-order title only"] = int((sj.road_from_wo_title_only == "True").sum())
    c["_N9 total"] = len(sj)

    # N10: the 8 Nov drains / streetlights / water run. "Real" = read and type not "other".
    sn = MAP / "pipeline" / "sectors_next"
    targets = json.loads((sn / "targets.json").read_text())
    state = json.loads((sn / "state.json").read_text())
    links = json.loads((sn / "tender_links.json").read_text())
    for cat, (name, ids) in N10.items():
        base = set(sj[sj.primary_sector == cat].job_number)
        c[f"{ids[0]} {name}: {N10_WHAT[0]}"] = len({t["job"] for t in targets if t["category"] == cat} & base)
        for i, slot in enumerate(["WO-7", "WO-6", "WO-9", "WO-2", "WB-CC"], start=1):
            c[f"{ids[i]} {name}: {slot}"] = len({v["job"] for v in state.values() if v.get("category") == cat and v.get("slot") == slot
                                                 and v.get("read") == "ok" and (v.get("doc") or {}).get("document_type") != "other"} & base)
        c[f"{ids[6]} {name}: {N10_WHAT[6]}"] = len(set(links) & base)
    c["_N9 road set"] = set(sj[sj.primary_sector == "Roads and footpaths"].job_number) == jobs

    # N11: budget speech promises vs tenders (10 Nov 2026). The repeated promise is left out.
    bp = pd.read_csv(MAP / "pipeline" / "budget_promises" / "review_all.csv")
    bp = bp[bp.verdict != "Repeat of another promise"]
    c["N11 budget works promises, five speeches"] = len(bp)
    for i, v, _ in N11_VERDICTS:
        c[f"{i} promises: {v}"] = int((bp.verdict == v).sum())
    c["N11k promises with verdict set by hand"] = int((bp.verdict_source != "rule").sum())
    by = bp.tendered_by.fillna("")
    c["N11l promises with a tender of some kind"] = int((by != "").sum())
    c["N11m of which tendered by GBA, B-SMILE or BBMP"] = int(by.str.contains("GBA|B-SMILE|BBMP").sum())
    for key, v in (("N11n Rs crore promised, tendered before the speech only", "Tendered before the speech only"),
                   ("N11o Rs crore promised, tendered then recalled", "Tendered, then recalled"),
                   ("N11p Rs crore promised, no tender found", "No tender found")):
        c[key] = int(round(bp[bp.verdict == v].amount_cr.sum()))
    t = pd.read_parquet(TOP / "data" / "tenders_2026-10-29.parquet", columns=["department", "publishedDate", "status", "title"])
    t = t[t.department.str.match(r"Bengaluru (Central|East|North|South|West) City Corporation", na=False)
          & (t.publishedDate.astype(str).str[:10] >= "2026-04-01")]
    park = t.title.str.contains("maint", case=False, na=False) & t.title.str.contains(r"\bparks?\b|horticulture", case=False, na=False)
    c["N11q park-maintenance tenders since 1 Apr 2026, recalled"] = int((park & (t.status == "RECALLED")).sum())

    # N12, N14: from data/site/meta.json, built by build_site.py.
    M = json.loads((MAP / "data" / "site" / "meta.json").read_text())
    S = M["story"]
    c["N12 Rs crore gross paid, works on the site"] = round(M["city_paid_rs"] / 1e7)
    c["N12a works on the site"] = sum(v["works"] for v in M["city"].values())
    for name, rows, kinds, first, kind_id in (("payment category", S["categories"]["rows"], S["categories"]["kinds"], "b", "N12i payment categories on site bills"),
                                              ("budget head", S["heads"]["rows"], S["heads"]["kinds"], "j", "N12q budget heads on site bills")):
        for i, r in enumerate(rows):
            lab = r["label"] if name == "payment category" or r.get("rest") else r["label"].split(":")[0]
            c[f"N12{chr(ord(first) + i)} Rs crore by {name}: {lab}"] = round(r["paid_rs"] / 1e7)
        c[kind_id] = kinds
    c["N14 works with their own sanction order read"] = S["signed_by"]["read"]
    for i, (lab, n) in enumerate(S["signed_by"]["by"]):
        c[f"N14{chr(ord('a') + i)} most senior sanction signer: {lab}"] = n
    O = M["origin"]
    c["N15 road works on the site"] = O["roads"]
    c["N15r road works with their own sanction order read"] = O["read"]
    c["N15s of which the order says who asked"] = O["stated"]
    for i, lab, _ in N15_SOURCES:
        c[f"N15{i} orders naming: {lab}"] = dict(O["by"]).get(lab, 0)
    c["_N12 total_rs"] = (S["categories"]["total_rs"], S["heads"]["total_rs"], M["city_paid_rs"])
    # N17: park works by budget head.
    P = S["park_heads"]
    c["N17 Rs crore gross paid, park works on the site"] = round(P["total_rs"] / 1e7)
    for i, r in enumerate(P["rows"]):
        lab = r["label"] if r.get("rest") else r["label"].split(":")[0]
        c[f"N17{chr(ord('a') + i)} Rs crore, park works, budget head: {lab}"] = round(r["paid_rs"] / 1e7)
        if not r.get("rest") and lab == "P3918":
            c["N17e park works paid from P3918, all with a 2024-25 job number"] = r["works"] if P["fy"]["P3918"] == ["25"] else None
    c["_N17 total_rs"] = (sum(r["paid_rs"] for r in P["rows"]), P["total_rs"], M["city"]["parks"]["paid_rs"])

    # N22: where the money goes (ped/allocation.py, the live site's rule).
    works = [json.loads(f.read_text()) for f in sorted((MAP / "data" / "site" / "work").glob("*.json"))]
    A = allocation.summarise(allocation.allocate(works, crosswalk.load()))
    B = A["buckets"]
    c["N22 Rs crore split between 2025 wards by area"] = round(B.get("ward", 0) / 1e7)
    c["N22a Rs crore paid by city-wide offices, not split between wards"] = round(B.get("city_wide_office", 0) / 1e7)
    c["N22b Rs crore with no ward we can use"] = round(B.get("unallocated", 0) / 1e7)
    c["N22c works that give money to at least one 2025 ward"] = A["distinct_works"].get("ward", 0)
    c["N22d works paid by city-wide offices"] = A["distinct_works"].get("city_wide_office", 0)
    c["_N22 total_rs"] = (A["total_rs"], M["city_paid_rs"])

    # N18: reasons in sanction orders.
    so = pd.read_csv(EXT / "03_sanction.csv", dtype=str)
    own = own_sanctions(so)   # the site's own definition (ped/evidence.py)
    c["N18 sanction orders read that are the job's own work"] = len(own)
    c["N18a of which the order records a reason"] = int((own.reason_stated == "True").sum())
    c["N18j road jobs these orders cover"] = own.job_number.nunique()

    # N19: every bill of the road job is booked to a city-wide office (ward_scheme "special").
    pl = pd.read_parquet(TOP / "data" / "payments_live.parquet", columns=["job_number", "ward_scheme"])
    pl = pl[pl.job_number.isin(jobs)]
    sch = pl.groupby("job_number").ward_scheme.apply(lambda x: set(x.astype(str)))
    c["N19 road jobs whose bills name a city-wide office, not a ward"] = int(sum(v == {"special"} for v in sch))

    # N13: B-SMILE tenders.
    tb = pd.read_parquet(TOP / "data" / "tenders_2026-11-01.parquet", columns=["department", "status"])
    tb = tb[tb.department == "Bengaluru Smart Infrastructure Limited"]
    c["N13 B-SMILE tenders on KPPP, to 1 Nov 2026"] = len(tb)
    c["N13a B-SMILE tenders awarded"] = int((tb.status.str.upper() == "AWARDED").sum())
    c["N13b B-SMILE tenders recalled"] = int((tb.status.str.upper() == "RECALLED").sum())

    # N16: the phrase must be in the speech quote at that page and para; rupees read from it.
    for i, corp, pg, para, phrase, _ in N16_LINES:
        rows = [json.loads(l) for l in open(MAP / "pipeline" / "budget_promises" / f"promises_{corp}.jsonl")]
        hit = any(r["page"] == pg and r["para_no"] == para and phrase in (r.get("quote") or "") for r in rows)
        m = re.search(r"(?:₹|Rs\.?)\s*([\d.]+)\s*(crore|lakh)", phrase, re.I)
        c[f"{i} {corp} per ward, rupees (p{pg}, para {para})"] = (
            round(float(m.group(1)) * (1e7 if m.group(2).lower() == "crore" else 1e5)) if hit and m else None)

    # N20/N21: the 4,581 jobs against the site works, by sector.
    w5 = pd.read_csv(MAP / "data" / "processed" / "05_works.csv", dtype={"job_number": str, "paid_rs": float})
    sl = pd.read_csv(MAP / "data" / "lists" / "sector_job_list_v1.csv", dtype=str)
    sl["p"] = pd.to_numeric(sl.gross_paid_rs)
    fix = {"waste": "Waste, sanitation and debris", "buildings": "Buildings and public facilities", "other": "Other or unclear"}
    ov = pd.read_csv(sector_rules.OVERRIDES, dtype=str)
    ov = {r.key: fix[r.sector] for r in ov.itertuples() if "~" not in r.key and r.sector in fix}
    on = set(w5.job_number)
    c["N20 job numbers on the site"] = len(on)
    c["N20a extra works: job numbers shown as two works"] = len(w5) - len(on)
    for a, b, k, lab, _, _ in N20_SECTORS:
        s = w5[w5.sector == k]
        c[f"{a} works on the site: {lab}"] = len(s)
        c[f"{b} Rs crore, works on the site: {lab}"] = round(s.paid_rs.sum() / 1e7)
    # The sector list counts bills to 31 Jul 2026. Take the Aug-Oct bills (25 Nov 2026) back out
    # of the site total so N20n compares like with like.
    ao = MAP / "pipeline" / "pay_aug_oct26" / "site_bills_aug_oct26.json"
    ao = sum(int(b["gross_amount"]) for b in json.loads(ao.read_text()) if b["job_number"] in on) if ao.exists() else 0
    # Same for the Nov 2026 bills (17 Dec 2026): November bills on site works, and every bill
    # of the works new in November (none of them is in the sector list).
    nv = MAP / "pipeline" / "pay_oct_nov26" / "site_bills_nov26.json"
    nv = sum(int(b["gross_amount"]) for b in json.loads(nv.read_text()) if b["job_number"] in on) if nv.exists() else 0
    # And the December 2026 bills (2 Jan 2027): on site works, and every bill of the works new in December.
    dc = json.loads((MAP / "pipeline" / "bills_month" / "2026-12" / "site_bills.json").read_text())
    nv += sum(int(b["gross_amount"]) for b in dc if b["job_number"] in on)
    c["N20n Rs crore, other half of shared job numbers, off the site"] = round((sl[sl.job_number.isin(on)].p.sum() - (w5.paid_rs.sum() - ao - nv)) / 1e7)
    # Job numbers on the site that are not in N1: works first paid after 31 Jul 2026 (17 Dec 2026).
    c["N20o job numbers on the site that are not in N1 (first paid Nov or Dec 2026)"] = len(on - set(sl.job_number))
    off = sl[~sl.job_number.isin(on)].copy()
    off["cat"] = [ov.get(j, s) for j, s in zip(off.job_number, off.primary_sector)]
    c["N21 job numbers not on the site"] = len(off)
    c["N21r Rs crore paid to job numbers not on the site"] = round(off.p.sum() / 1e7)
    for a, b, k, lab, _, _ in N21_CATS:
        s = off[off.cat == k]
        c[f"{a} jobs not on the site: {lab}"] = len(s)
        c[f"{b} Rs crore, jobs not on the site: {lab}"] = round(s.p.sum() / 1e7)
    c["_N21 cats"] = set(off.cat) - {k for _, _, k, _, _, _ in N21_CATS}
    return c


def main():
    got = count()
    bad = [(k, v, got.get(k)) for k, v in EXPECTED.items() if got.get(k) != v]
    for k in EXPECTED:
        print(f"{'OK  ' if got.get(k) == EXPECTED[k] else 'MOVED'} {k}: {got.get(k)}" + ("" if got.get(k) == EXPECTED[k] else f" (published {EXPECTED[k]:,})"))
    # Parts must add up to their whole.
    assert got["N2a road only"] + got["N2b mixed road package"] == got["N2 road jobs"]
    assert got["N3 road jobs with a document list"] + got["N3x road jobs with no document list"] == got["N2 road jobs"]
    assert got["N4 road jobs with a document found, any source"] + got["N4x road jobs with no document found"] == got["N2 road jobs"]
    n9 = sum(got[k] for k in EXPECTED if k.startswith("N9") and " sector: " in k)
    assert n9 == got["_N9 total"] == got["N1 job numbers in payments, FY 2023-26"], "N9 sectors must add up to N1"
    assert got["_N9 road set"], "N9a must be exactly the N2 road jobs"
    assert got["N9a sector: Roads and footpaths"] == got["N2 road jobs"]
    assert sum(got[f"{i} promises: {v}"] for i, v, _ in N11_VERDICTS) == got["N11 budget works promises, five speeches"], "N11a-j must add up to N11"
    assert sum(got[f"{i} promises: {v}"] for i, v, _ in N11_VERDICTS[:7]) == got["N11l promises with a tender of some kind"], "N11l must equal N11a-g"
    assert len(set(got["_N12 total_rs"])) == 1, "N12 categories and heads must add up to N12"
    assert len(set(got["_N17 total_rs"])) == 1, "N17 heads must add up to the parks total on the site"
    assert got["N12a works on the site"] >= got["N14 works with their own sanction order read"]
    assert got["N15s of which the order says who asked"] <= got["N15r road works with their own sanction order read"] <= got["N15 road works on the site"]
    assert got["N18a of which the order records a reason"] <= got["N18 sanction orders read that are the job's own work"]
    assert got["N18j road jobs these orders cover"] <= got["N2 road jobs"]
    assert got["N19 road jobs whose bills name a city-wide office, not a ward"] <= got["N2 road jobs"]
    assert got["N20 job numbers on the site"] - got["N20o job numbers on the site that are not in N1 (first paid Nov or Dec 2026)"] + got["N21 job numbers not on the site"] == got["N1 job numbers in payments, FY 2023-26"], "N20 - N20o + N21 must equal N1"
    assert got["N20 job numbers on the site"] + got["N20a extra works: job numbers shown as two works"] == got["N12a works on the site"]
    assert not got["_N21 cats"], f"N21 misses categories: {got['_N21 cats']}"
    assert len(set(got["_N22 total_rs"])) == 1, "N22, N22a and N22b must add up to N12 to the rupee"
    assert got["N22c works that give money to at least one 2025 ward"] <= got["N12a works on the site"]
    if bad:
        sys.exit(f"{len(bad)} number(s) moved. Do not quote them until NUMBERS.md is updated with a dated reason.")


if __name__ == "__main__":
    main()
