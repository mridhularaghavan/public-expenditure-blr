"""First-pass review of West promise matches (Claude, 9 Nov 2026), written
into a review workbook for a human to confirm.

Each verdict was set by reading the promise quote and every proposed tender,
plus a keyword search of all West tender titles and descriptions
(Nov 2025 - Oct 2026, the 29 Oct tender copy). Not a human review.

Output: review_west.xlsx  (column "Your verdict" is for the human reviewer)
"""
from pathlib import Path
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

HERE = Path(__file__).resolve().parent

# verdict labels
EXACT = "Tendered: named work"
KIND = "Tendered: same kind of work"
PROG = "Tendered: part of a programme"
BEFORE = "Tendered before the speech only"
EARLY = "Early step only (consultancy / study)"
RECALLED = "Tendered, then recalled"
POSSIBLE = "Possible: inside a package, check"
NONE = "No tender found"
NOT_TENDER = "Not a tender item"
BROAD = "Too broad to match"

V = {  # promise_id: (verdict, note)
    "West-p007-00": (BEFORE, "Only 2 fencing tenders, Dec 2025, for 2 BBMP properties. No 2026-27 tender for the Rs 5 cr."),
    "West-p007-01": (EARLY, "Feasibility study for foot over bridges at 16 locations (Apr 2026). Promise is 50 skywalks."),
    "West-p008-02": (NOT_TENDER, "Admin cell."),
    "West-p008-03": (NOT_TENDER, "Land acquisition is not tendered."),
    "West-p010-05": (NONE, "Keyword search: only one road-widening tender in all of West (Goraguntepalya)."),
    "West-p010-06": (NONE, "Same as Ittamadu."),
    "West-p010-07": (NONE, "Same as Ittamadu."),
    "West-p010-08": (NONE, "Same as Ittamadu."),
    "West-p010-09": (NONE, "Same as Ittamadu."),
    "West-p010-10": (NONE, "Same as Ittamadu."),
    "West-p011-11": (NONE, "Same as Ittamadu."),
    "West-p011-12": (NONE, "Same as Ittamadu."),
    "West-p012-14": (NONE, "No urban design or master plan tender. A strategy consultancy (SE0106) is a different scope."),
    "West-p012-15": (NOT_TENDER, "Recruitment."),
    "West-p014-03": (EXACT, "SE0162 (Jun 2026): 10 mechanical sweepers, Rs 69.5 cr, under evaluation. Title is only a reference number; found from the description. Value is above the Rs 25 cr allocation (multi-year contract?)."),
    "West-p014-04": (NONE, "No equipment tender by West. Waste is run by BSWML, which may tender it."),
    "West-p015-05": (NONE, "No transfer-station tender."),
    "West-p018-14": (NOT_TENDER, "Publicity."),
    "West-p019-01": (NOT_TENDER, "Admin cell."),
    "West-p020-04": (PROG, "2025-26 work the speech reports. Ward and constituency park maintenance tenders, Feb-Mar 2026."),
    "West-p020-05": (PROG, "2025-26 work the speech reports. Park improvement tenders, Nov 2025-Mar 2026."),
    "West-p020-06": (RECALLED, "82 West park-maintenance tenders published Jun-Jul 2026, all RECALLED; none re-published by 29 Oct. City-wide: 307 recalled across the five corporations. Rs 47.45 cr promise."),
    "West-p020-07": (PROG, "Several park development tenders Jun-Sep 2026; some are road+drain+park packages."),
    "West-p020-08": (KIND, "Kuvempu Park fencing (Ward 159, Apr 2026) and Yeshwanthapura parks fencing (Sep 2026)."),
    "West-p020-09": (NONE, "No Miyawaki tender."),
    "West-p021-10": (NONE, "No special-needs or pet park tender."),
    "West-p021-12": (NONE, "No EV charging tender."),
    "West-p021-13": (KIND, "Rainwater harvesting in parks: Feb 2026, then RR Nagar Phase II (Jun) and Yeshwanthapura Phase II (no bids, Jul)."),
    "West-p021-14": (NONE, "No cycle track tender."),
    "West-p022-15": (NOT_TENDER, "Events by private bodies."),
    "West-p022-16": (POSSIBLE, "Named parks not found. Ward packages 538 and 540 include park development in Mahalakshmi Layout wards. The Kuvempu Park fencing tender is in R.R. Nagara, not this one."),
    "West-p022-17": (BEFORE, "One of the 4 lakes found: Lingadheeranahalli fencing, Jan 2026, awarded."),
    "West-p023-19": (BEFORE, "One of the 8 lakes found: Deepanjali lake, Dec 2025, awarded."),
    "West-p023-20": (EXACT, "Deepanjalinagar Lake Phase 2, Rs 9.47 cr, Jul 2026, under evaluation. Plus Sankey Lake open gym."),
    "West-p023-21": (PROG, "11 lake maintenance packages, Dec 2025 (before the speech), plus Yediyur Lake, Aug 2026."),
    "West-p023-22": (NONE, "Only match is a Jan 2026 repair at one lake. No 2026-27 lake fencing tender."),
    "West-p023-23": (NONE, "Yediyur has an annual maintenance tender, not desilting or encroachment removal. Nothing for Chikkallasandra."),
    "West-p031-00": (BROAD, ""),
    "West-p031-01": (KIND, "ABC and vaccination EOIs, Feb and May 2026."),
    "West-p031-02": (NOT_TENDER, "Admin."),
    "West-p031-03": (KIND, "Same EOIs as ABC."),
    "West-p032-04": (NOT_TENDER, "Awareness campaign."),
    "West-p032-05": (NONE, ""),
    "West-p032-06": (NOT_TENDER, "Licensing."),
    "West-p032-07": (NONE, "No pet-friendly park tender."),
    "West-p032-08": (BEFORE, "Dog shelter construction at Sajjepalya, 16 Mar 2026 (11 days before the speech)."),
    "West-p033-11": (POSSIBLE, "PMC tenders for 'multipurpose building' packages in Vijayanagar and Yediyur, Feb 2026. P.F. Layout not named."),
    "West-p034-16": (BROAD, ""),
    "West-p035-17": (NONE, "SWD remodelling at Vijayanagar (Jul 2026) is not in the named valleys."),
    "West-p035-18": (BEFORE, "Arterial road packages awarded Nov 2025. The Excel shows Rs 667.74 cr as 'pending and spillover' under GOK Special Infrastructure: carried-over work, not new."),
    "West-p035-19": (KIND, "Road widening at Goraguntepalya, Jul 2026. The only widening tender."),
    "West-p035-20": (BROAD, "Excel shows Rs 317.25 cr as spillover under CMIDP: carried-over work."),
    "West-p036-21": (KIND, "Junction improvement tenders, Jul 2026."),
    "West-p036-22": (BROAD, ""),
    "West-p036-23": (BROAD, ""),
    "West-p036-24": (NONE, "Model matched a road widening near Taj Hotel. That is not transit-oriented development. Wrong match."),
    "West-p036-25": (NONE, "No bridge tender. Only small culverts."),
    "West-p037-00": (NONE, "No bridge tender."),
    "West-p037-01": (KIND, "Malleshwaram parking fee tenders got no bids (Jan-Mar). Rajajinagar smart parking, Sep 2026."),
    "West-p037-02": (BEFORE, "Towing vehicles on hire, Jan 2026, Rs 2.46 cr."),
    "West-p037-03": (NONE, "No multi-level parking tender."),
    "West-p037-04": (EXACT, "Kempegowda Community Hall, Hampinagar, Rs 19.7 cr, Aug 2026, under evaluation (Rs 25 cr promised)."),
    "West-p038-06": (NONE, "No solar tender."),
    "West-p038-07": (NONE, "No solar tender."),
    "West-p038-08": (NONE, "No LED tender by West. May be a state or ESCO contract."),
    "West-p038-09": (EXACT, "Kumbalagodu electric crematorium, Sep 2026. Re-tendered 7 Nov 2026 (BWCC/2026-27/BD/WORK_INDENT732/CALL-2), open for bids."),
    "West-p038-10": (KIND, "O&M of Dr Rajkumar Indoor Stadium and Auditorium, Mico Layout. First call Mar 2026. Check it is the same auditorium."),
    "West-p038-11": (KIND, "Auditorium repair tenders in several constituencies."),
    "West-p039-12": (BROAD, "Many 'comprehensive development' packages; cannot tie to this Rs 5 cr."),
    "West-p039-13": (BROAD, "Same."),
    "West-p039-14": (BROAD, "Same."),
    "West-p039-15": (NONE, "No Gyanasoudha tender."),
    "West-p040-16": (EXACT, "Ganesha Play Ground, Kengeri, Sep 2026. Re-tendered 7 Nov 2026 (BWCC/2026-27/OW/WORK_INDENT733/CALL-2), open for bids."),
    "West-p040-17": (NONE, "No Kalakshetra tender."),
    "West-p041-18": (NONE, "No Kumaraswamy Park tower tender."),
    "West-p041-19": (NONE, "No legislator office tender."),
    "West-p046-05": (BROAD, ""),
}
ORDER = [EXACT, KIND, PROG, BEFORE, EARLY, RECALLED, POSSIBLE, NONE, NOT_TENDER, BROAD]


def main():
    d = pd.read_csv(HERE / "promise_status_west.csv")
    missing = set(d.promise_id) - set(V)
    assert not missing, missing
    d["claude_verdict"] = d.promise_id.map(lambda k: V[k][0])
    d["claude_note"] = d.promise_id.map(lambda k: V[k][1])
    d["amount_cr"] = (d.amount_rs / 1e7).round(2)
    out = d[["promise_id", "page", "kind", "sector", "what", "places", "amount_cr", "quote",
             "claude_verdict", "claude_note", "status", "tenders"]].rename(columns={
        "status": "model_status", "tenders": "model_matched_tenders"})
    out["your_verdict"] = ""
    out["your_note"] = ""
    out = out.sort_values(["claude_verdict", "page"], key=lambda s: s.map(ORDER.index) if s.name == "claude_verdict" else s)

    summ = out.groupby("claude_verdict", sort=False).agg(promises=("promise_id", "count"),
                                                         promised_cr=("amount_cr", "sum")).reindex(ORDER).fillna(0)
    path = HERE / "review_west.xlsx"
    with pd.ExcelWriter(path) as xw:
        out.to_excel(xw, sheet_name="Review", index=False)
        summ.reset_index().to_excel(xw, sheet_name="Summary", index=False)
        pd.DataFrame({"Read me": [
            "West City Corporation, budget speech 2026-27 (English), against KPPP tenders Nov 2025 - 29 Oct 2026.",
            "Promises: extracted by Gemini from the speech text. Page and quote are given for each.",
            "model_status / model_matched_tenders: proposed by Gemini from tender titles (descriptions for number-only titles).",
            "claude_verdict / claude_note: first-pass check by Claude, 9 Nov 2026. Not a human review.",
            "your_verdict / your_note: for the human reviewer.",
            "'No tender found' = no matching title or description in the tender copy. Not proof the work was never tendered.",
            "Speech printed 27 Mar 2026. 'Before the speech' = the tender predates it.",
        ]}).to_excel(xw, sheet_name="Read me", index=False)

    wb = load_workbook(path)
    ws = wb["Review"]
    widths = {"A": 14, "B": 6, "C": 13, "D": 12, "E": 40, "F": 22, "G": 9, "H": 50, "I": 26, "J": 55,
              "K": 18, "L": 70, "M": 22, "N": 30}
    for col, w in widths.items():
        ws.column_dimensions[col].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    for c in ws[1]:
        c.font = Font(bold=True)
    for col in ("M", "N"):
        for c in ws[col][1:]:
            c.fill = PatternFill("solid", fgColor="FFF7D6")
    ws.freeze_panes = "F2"
    ws.auto_filter.ref = ws.dimensions
    dv = DataValidation(type="list", formula1='"Agree,Disagree,Unsure"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"M2:M{ws.max_row}")
    wb["Summary"].column_dimensions["A"].width = 40
    wb["Read me"].column_dimensions["A"].width = 120
    wb.save(path)
    print(summ.to_string())


if __name__ == "__main__":
    main()
