"""Review sheet for all five corporations: budget-speech promises vs KPPP tenders.

Verdict per promise:
1. A rule sets a first verdict from the model's matches (strength, dates,
   statuses). See rule_verdict().
2. Claude's hand overrides replace it where Claude read the promise and its
   tenders and judged otherwise (OVERRIDES below, and all of West from
   review_west.py). verdict_source says which one applies.
Not a human review. The human columns are your_verdict / your_note.

Output: review_all.xlsx
"""
import re
from pathlib import Path
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from review_west import (V as WEST, EXACT, KIND, PROG, BEFORE, EARLY, RECALLED, POSSIBLE, NONE,
                         NOT_TENDER, BROAD, ORDER)
from match_tenders import SPEECHES_DATE

HERE = Path(__file__).resolve().parent
CORPS = ["Central", "East", "North", "South", "West"]
REPEAT = "Repeat of another promise"
ORDER = ORDER + [REPEAT]

PARK_RECALL_NOTE = ("Ward park-maintenance tenders recalled. City-wide: 307 park-maintenance tenders published "
                    "9 Jun - 16 Jul 2026 by the five corporations, all recalled; none re-published by 29 Oct. Contracts "
                    "tendered before April may still run. One parks borewell-maintenance tender (South) is under evaluation.")

# Who tendered the work. Prefix of the KPPP tender number.
AGENCY = {"BWCC": "Own corporation", "BCCC": "Own corporation", "BECC": "Own corporation", "BNCC": "Own corporation",
          "BSCC": "Own corporation", "GBA": "GBA", "BSMILE": "B-SMILE", "BBMP": "BBMP (before the split)", "GBDA": "GBDA"}
TENDERED = None  # set after verdict labels are imported


def tendered_by(r):
    """Agency for rows with a tender. Hand rows: agencies named in the note, else own corporation.
    Rule rows: prefixes of the matched tender numbers."""
    if r.verdict not in (EXACT, KIND, PROG, BEFORE, EARLY, RECALLED, POSSIBLE):
        return ""
    if r.verdict_source != "rule":
        pats = ((r"by GBA|GBA (supervision|tendered)", "GBA"), (r"B-SMILE", "B-SMILE"), (r"by BBMP", "BBMP (before the split)"))
        named = [a for k, a in pats if re.search(k, str(r.note))]
        return "; ".join(named) or "Own corporation"
    found = []
    for num in re.findall(r"(?:^| \|\| )([A-Z]+)/\d{4}-\d{2}/", str(r.tenders)):
        a = AGENCY.get(num, num)
        if a not in found:
            found.append(a)
    return "; ".join(found)


OVERRIDES = {
    # ---- Central (read 9 Nov 2026)
    "Central-p009-02": (NOT_TENDER, "Policy."),
    "Central-p011-08": (NOT_TENDER, "Staffing. Outsourcing tenders exist but this is not a public work."),
    "Central-p011-09": (NOT_TENDER, "Training."),
    "Central-p011-10": (NOT_TENDER, "Training."),
    "Central-p011-11": (NOT_TENDER, "Training."),
    "Central-p013-00": (NOT_TENDER, "Land acquisition compensation."),
    "Central-p015-01": (NOT_TENDER, "Master plan by GBA, not the corporation."),
    "Central-p015-02": (EARLY, "Only a survey and land-acquisition consultancy (Rs 93 lakh, Aug 2026) for widening 1.855 km. No widening work tendered."),
    "Central-p022-12": (REPEAT, "Same Russell Market Rs 70 cr as p010-06."),
    "Central-p022-15": (KIND, "Footpath repair tenders Jul-Aug 2026. High-rise pedestrian crossings (HRPC) named in "
                        "road-safety tender BCCC/2026-27/RD/WORK_INDENT596/CALL-2, published 2 Nov 2026, open for bids."),
    "Central-p025-06": (NONE, "Model matched debris removal under one flyover. Wrong match."),
    "Central-p035-25": (NONE, "Model matched debris removal under one flyover. Wrong match."),
    "Central-p025-10": (NOT_TENDER, "A rule for apartments."),
    "Central-p026-15": (POSSIBLE, "Matched to a streetlight pole and cable upgrade (Mar 2026). Not an LED conversion."),
    "Central-p028-22": (NOT_TENDER, "Grant to BSWML, the waste company."),
    "Central-p029-26": (BEFORE, "Kalyani construction tender Feb 2026. The Aug 2026 award is festival lighting, not this work."),
    "Central-p035-22": (RECALLED, PARK_RECALL_NOTE),
    "Central-p029-25": (EXACT, "Ulsoor Lake: bund, desilting and Kalyani tenders Dec 2025 - May 2026. The seating "
                        "plaza and civic centre tender (WORK_INDENT251) is on call 7 (2 Nov 2026); calls 1-6 were "
                        "retendered or got no bids."),
    # ---- East
    "East-p048-01": (NOT_TENDER, "Khata conversion."),
    "East-p050-04": (NOT_TENDER, "Land acquisition compensation."),
    "East-p053-11": (NOT_TENDER, "Training."),
    "East-p054-00": (NOT_TENDER, "Legal cell."),
    "East-p059-17": (NOT_TENDER, "Grant to BSWML, the waste company."),
    "East-p065-29": (BEFORE, "Road works tendered Nov 2025. The May 2026 award is the consultancy (PMC), not the works."),
    "East-p066-03": (POSSIBLE, "Speech lists widening of many named roads. Only match is road and drain improvements on Kalkere Khane main road (Jun 2026), not widening."),
    "East-p067-04": (KIND, "LED streetlight supply tenders in all divisions, awarded Jun 2026."),
    "East-p074-11": (POSSIBLE, "Matched to seedling raising at the existing Kemapura nursery. No new nursery centre found."),
    "East-p076-20": (BEFORE, "Only a veterinary office renovation, Feb 2026. No new clinic found."),
    # ---- South
    "South-p045-02": (NOT_TENDER, "Training."),
    "South-p046-06": (NOT_TENDER, "Staff regularisation."),
    "South-p046-07": (NOT_TENDER, "Vigilance squad."),
    "South-p046-08": (NOT_TENDER, "Committee."),
    "South-p047-01": (NOT_TENDER, "Audit."),
    "South-p049-06": (NOT_TENDER, "Land acquisition."),
    "South-p050-11": (NOT_TENDER, "Land acquisition cases."),
    "South-p059-04": (NOT_TENDER, "Traffic rule."),
    "South-p065-05": (NOT_TENDER, "Grant to BSWML, the waste company."),
    "South-p050-07": (POSSIBLE, "Only pothole and bad-reach repair on Bannerghatta Road (May 2026). No development project found."),
    "South-p055-11": (POSSIBLE, "Matched to streetlight O&M in BDA layouts. No layout development plan found."),
    "South-p054-07": (EARLY, "Feasibility study for foot over bridges at 18 locations (Feb 2026). A skywalk O&M tender is for existing skywalks."),
    "South-p056-16": (EXACT, "The promise is a feasibility study. Feasibility and DPR consultancies for grade separators tendered May 2026."),
    "South-p056-17": (EARLY, "DPR consultancy for junction improvements (Jul 2026). No works tender yet."),
    "South-p057-18": (POSSIBLE, "Matched to bridge works on the BTM-Hosur Road 20 m corridor (Feb 2026). No CDP road-widening tender found."),
    # ---- North
    "North-p053-05": (NOT_TENDER, "Audit cell."),
    "North-p054-06": (NOT_TENDER, "Land acquisition."),
    "North-p056-01": (NOT_TENDER, "Staffing."),
    "North-p056-04": (NOT_TENDER, "Training."),
    "North-p063-11": (NOT_TENDER, "Grant to BSWML, the waste company."),
    "North-p063-12": (NOT_TENDER, "Grant to BSWML, the waste company."),
    "North-p063-13": (NOT_TENDER, "Grant to BSWML, the waste company."),
    "North-p064-20": (NOT_TENDER, "Awareness campaign."),
    "North-p065-28": (NOT_TENDER, "Awareness programme."),
    "North-p070-09": (NOT_TENDER, "Awareness campaign."),
    "North-p057-07": (NONE, "Only a diesel generator for the Yelahanka Mini Vidhana Soudha (27 Mar 2026). Not the office complex."),
    "North-p063-14": (KIND, "Promise is to buy sweepers. Tender is to hire 10 sweepers for 7 years (Jul 2026, under evaluation)."),
    "North-p071-15": (RECALLED, "Three arterial-road tenders of 25 May 2026 all recalled. Rs 248.7 cr programme."),
    "North-p073-29": (KIND, "1 of 4 roads: Gas Pipeline Road new 30 m link road, works tendered Feb 2026, PMC Jul 2026. The other 3 roads not found."),
    "North-p074-01": (PROG, "Before the speech: 4 lake-maintenance tenders, Mar 2026. After: 6 annual-maintenance "
                      "tenders covering 20 lakes (BNCC/2026-27/OW/WORK_INDENT676-682), published 3 Nov 2026, open for bids."),
    "North-p074-05": (NONE, "Only match is poles and cables at Singapura Lake. No revival plan for the five lakes."),
    # ---- City-wide agencies (GBA, B-SMILE, BBMP), checked after adding them to the matcher
    "Central-p015-01": (KIND, "Tendered by GBA for the city: GIS master plan, first call recalled Dec 2025, re-tendered Jun 2026 (evaluation completed)."),
    "South-p051-16": (KIND, "Tendered by GBA: GIS master plan, Jun 2026 (evaluation completed)."),
    "North-p055-09": (KIND, "Tendered by GBA: GIS master plan, Jun 2026 (evaluation completed)."),
    "Central-p021-09": (BEFORE, "World Bank drain works (KWSRP) tendered by BBMP Jul 2025: East zone package 1, Rs 65.5 cr, awarded."),
    "Central-p023-20": (NONE, "Model matched a B-SMILE white-topping tender, but it covers roads in South (Padmanabhanagar, BTM, Jayanagar). Wrong match."),
    "Central-p026-13": (POSSIBLE, "Only a GBA supervision tender for retention tanks in parks; 4 calls, then no bids (Jan 2026)."),
    "East-p053-10": (EARLY, "B-SMILE DPR consultancy for office buildings of the city corporations (Jan 2026, under evaluation)."),
    "North-p057-06": (EARLY, "B-SMILE DPR consultancy for office buildings of the city corporations (Jan 2026, under evaluation)."),
    "South-p045-04": (EARLY, "B-SMILE DPR consultancy for office buildings of the city corporations (Jan 2026, under evaluation)."),
    "East-p063-10": (RECALLED, "Tendered by B-SMILE in 2 packages (Rs 81.7 cr + Rs 184.5 cr), Mar 2026 and again Jun 2026. All 4 recalled."),
    "East-p066-01": (KIND, "B-SMILE supervision (PMC) tender for a 2-lane ROB at Baiyyappanahalli level crossing and IOC junction flyover (Apr 2026)."),
    "East-p069-17": (BEFORE, "World Bank drain works (KWSRP) tendered by BBMP Jul 2025: Mahadevapura packages 1-5, about Rs 432 cr, awarded."),
    "East-p069-18": (BEFORE, "World Bank drain works (KWSRP) tendered by BBMP Jul 2025: K R Puram package 7, Rs 71.2 cr, awarded."),
    "North-p072-24": (BEFORE, "World Bank drain works (KWSRP), Yelahanka zone packages 1-3: GBA supervision tenders Dec 2025-Jan 2026. Works tender predates the data (Nov 2025)."),
    "South-p054-08": (BEFORE, "World Bank drain works (KWSRP), Bommanahalli zone: GBA supervision tenders Dec 2025-Jan 2026. Works tender predates the data (Nov 2025)."),
    "North-p074-02": (EXACT, "Tendered by GBA: Hebbal Lake phase 2 works (Sep 2026) and its PMC (Jun 2026); Nagawara lakefront DPR (Oct 2026)."),
    "South-p050-10": (EXACT, "Tendered by B-SMILE on 28 Oct 2026: elevated corridor Sarjapura junction to Electronic City flyover, integrating Ejipura flyover, Rs 500 cr."),
    "South-p062-17": (POSSIBLE, "Only a GBA supervision tender for retention tanks in parks; no bids (Jan 2026)."),
    "West-p010-05": (EARLY, "B-SMILE survey and land-acquisition consultancy for widening 1.2 km of Ittamadu Main Road (Jul 2026). No works tender."),
    "West-p012-14": (POSSIBLE, "GBA tendered a city-wide GIS master plan (Jun 2026). No West urban design cell tender."),
    "West-p035-17": (BEFORE, "World Bank drain works (KWSRP) tendered by BBMP Jul 2025: RR Nagar zone packages 1-2 (Rs 365 cr) and Dasarahalli zone (Rs 166 cr). Check these are the 'Jalasiri' works."),
    "Central-p021-08": (POSSIBLE, "Only annual SWD maintenance tenders found. The promise is development of major drains (Rs 69 cr)."),
    "Central-p027-17": (POSSIBLE, "Only tenders to hire large sweeping machines (no bids, then retendered). No purchase of litter pickers found."),
    "South-p062-16": (POSSIBLE, "Only broad Dec 2025 packages that include park works. No new-park tender found."),
}


TENDER_RE = re.compile(r"(?P<num>\S+) \[(?P<date>\d{4}-\d{2}-\d{2}), (?P<status>[A-Z_]+), (?P<strength>\w+)\]")


def rule_verdict(r, speech):
    if r.status == "Too broad to match":
        return BROAD, ""
    if not isinstance(r.tenders, str) or not r.tenders:
        return NONE, ""
    ms = [m.groupdict() for m in TENDER_RE.finditer(r.tenders)]
    after = [m for m in ms if m["date"] >= speech]
    live_after = [m for m in after if m["status"] not in ("RECALLED", "NO_BIDS_RECEIVED")]
    if not after:
        return BEFORE, f"{len(ms)} tender(s), all before the speech."
    if after and not live_after and any(m["status"] == "RECALLED" for m in after):
        return RECALLED, "All tenders after the speech were recalled or got no bids."
    strengths = {m["strength"] for m in live_after} or {m["strength"] for m in after}
    if "strong" in strengths:
        return (EXACT if isinstance(r.places, str) and r.places else KIND), ""
    if "medium" in strengths:
        return KIND, ""
    return PROG, ""


def main():
    frames = []
    for corp in CORPS:
        p = HERE / f"promise_status_{corp.lower()}.csv"
        if not p.exists():
            print("missing", corp); continue
        d = pd.read_csv(p)
        d.insert(0, "corporation", corp)
        speech = SPEECHES_DATE[corp]
        rv = d.apply(lambda r: rule_verdict(r, speech), axis=1)
        d["verdict"] = [v for v, _ in rv]
        d["note"] = [n for _, n in rv]
        d["verdict_source"] = "rule"
        hand = {**WEST, **OVERRIDES} if corp == "West" else OVERRIDES
        for i, r in d.iterrows():
            if r.promise_id in hand:
                d.at[i, "verdict"], d.at[i, "note"] = hand[r.promise_id]
                d.at[i, "verdict_source"] = "Claude, by hand"
            elif d.at[i, "verdict"] == RECALLED and re.search(r"park", str(r.what), re.I) and re.search(r"mainten", str(r.what), re.I):
                d.at[i, "note"] = PARK_RECALL_NOTE
        frames.append(d)
    d = pd.concat(frames, ignore_index=True)
    d["amount_cr"] = (d.amount_rs / 1e7).round(2)
    d["tendered_by"] = d.apply(tendered_by, axis=1)
    out = d[["corporation", "promise_id", "page", "kind", "sector", "what", "places", "amount_cr", "quote",
             "verdict", "verdict_source", "tendered_by", "note", "status", "tenders"]].rename(columns={
        "status": "model_status", "tenders": "model_matched_tenders"})
    out["your_verdict"] = ""
    out["your_note"] = ""
    out["_o"] = out.verdict.map(ORDER.index)
    out = out.sort_values(["corporation", "_o", "page"]).drop(columns="_o")

    counted = out[out.verdict != REPEAT]
    summ = counted.pivot_table(index="verdict", columns="corporation", values="promise_id", aggfunc="count",
                               fill_value=0).reindex([v for v in ORDER if v != REPEAT]).fillna(0).astype(int)
    summ["All"] = summ.sum(axis=1)
    by = counted[counted.tendered_by != ""].assign(tendered_by=counted.tendered_by.str.split("; ")).explode("tendered_by")
    agency = by.pivot_table(index="tendered_by", columns="corporation", values="promise_id", aggfunc="count", fill_value=0)
    agency["All"] = agency.sum(axis=1)
    money = counted.pivot_table(index="verdict", columns="corporation", values="amount_cr", aggfunc="sum",
                                fill_value=0).reindex([v for v in ORDER if v != REPEAT]).fillna(0).round(1)
    money["All"] = money.sum(axis=1).round(1)

    out.to_csv(HERE / "review_all.csv", index=False)
    path = HERE / "review_all.xlsx"
    with pd.ExcelWriter(path) as xw:
        out.to_excel(xw, sheet_name="Review", index=False)
        summ.reset_index().to_excel(xw, sheet_name="Count by verdict", index=False)
        money.reset_index().to_excel(xw, sheet_name="Rs crore by verdict", index=False)
        agency.reset_index().to_excel(xw, sheet_name="Tendered by", index=False)
        pd.DataFrame({"Read me": [
            "Five GBA city corporations, budget speeches 2026-27 (English part), against KPPP tenders Nov 2025 - 29 Oct 2026, plus works tenders published 29 Oct - 8 Nov 2026 (match_new_tenders.py).",
            "Only works promises are listed: new allocations, plans and ongoing works. IT, welfare, health and education items are left out.",
            "Promises: extracted by Gemini from the speech text. Page and exact quote given for each.",
            "model_status / model_matched_tenders: proposed by Gemini from tender titles (descriptions for number-only titles).",
            "verdict: set by a rule from the model's matches, or by Claude by hand (verdict_source). Not a human review.",
            "  West: every promise checked by hand. Other corporations: rule, with hand overrides where Claude checked.",
            "tendered_by: who put out the tender. Own corporation = the corporation whose speech it is.",
            "  GBA = Greater Bengaluru Authority, the city-wide authority above the five corporations.",
            "  B-SMILE = Bengaluru Smart Infrastructure Limited, a company under GBA that builds big projects.",
            "  BBMP (before the split) = tenders from the single city corporation before the five were formed, or re-calls of them.",
            "your_verdict / your_note: for the human reviewer.",
            "'No tender found' = no matching title or description in the tender copy. Not proof the work was never tendered.",
            "'Before the speech' = every matching tender predates the speech (27 or 28 Mar 2026). Central prints no date: 27 Mar assumed.",
            "Rupee totals add promise amounts as printed. A speech can name the same money twice; repeats found are marked and left out of the totals.",
        ]}).to_excel(xw, sheet_name="Read me", index=False)

    wb = load_workbook(path)
    ws = wb["Review"]
    widths = dict(zip("ABCDEFGHIJKLMNOPQ", [10, 16, 6, 13, 12, 40, 22, 9, 50, 28, 14, 18, 55, 18, 70, 22, 30]))
    for col, w in widths.items():
        ws.column_dimensions[col].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    for c in ws[1]:
        c.font = Font(bold=True)
    for col in ("P", "Q"):
        for c in ws[col][1:]:
            c.fill = PatternFill("solid", fgColor="FFF7D6")
    ws.freeze_panes = "G2"
    ws.auto_filter.ref = ws.dimensions
    dv = DataValidation(type="list", formula1='"Agree,Disagree,Unsure"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"P2:P{ws.max_row}")
    for name in ("Count by verdict", "Rs crore by verdict", "Tendered by"):
        wb[name].column_dimensions["A"].width = 38
    wb["Read me"].column_dimensions["A"].width = 130
    wb.save(path)
    print(summ.to_string()); print(); print(money.to_string()); print(); print(agency.to_string())


if __name__ == "__main__":
    main()
