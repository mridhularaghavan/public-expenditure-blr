"""Extra content for the two-column work page (Mridhula, 12 Dec 2026). One job so far.

Writes data/work_pages/<job>.json, which web/fill_ours.py adds to the work's file as "v2",
and web/work-xlsx/<job>.xlsx, the page's "Download Excel".
Only facts we read go in the timeline. Papers we have not read stay "not verified".
Run from ped-map:  python3 pipeline/work_pages/build.py
"""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from ped.privacy import private_doc  # noqa: E402

OUT = ROOT / "data/work_pages"
XL = ROOT / "web/work-xlsx"
AI = [1, 0, 0]   # read by AI from a document; not checked by a rule; not checked by a person

# ---------------------------------------------------------------- 107-23-000012
# Agreement (WO-6) and work order (WO-7) read by AI from the scans on 12 Dec 2026.
# The work order prints "JOB CODE: 107-23-000012 (Indent:56369)" -> KPPP BBMP/2022-23/OW/WORK_INDENT56369.
J = "107-23-000012"
site = json.loads((ROOT / f"data/site/work/{J}.json").read_text())
url = {}
for d in json.loads((ROOT / f"web/work/{J}.json").read_text())["docs"]:
    url.setdefault(d[0], d[2])
AG, WO = url["WO-6"], url["WO-7"]
KPPP = "https://tendersir.bengawalk.com/tender/eproc-bbmp-2022-23-ow-work-indent56369-18f94381fb83"
TN = "BBMP/2022-23/OW/WORK_INDENT56369"
bh = (site.get("budget_heads") or [None])[0]

page = {
    "parts": [
        "Construction of first floor and other works to samudaya bhavana in Ambedkar Nagar ward no-107 Garudacharpalya (Rs.30.00 Lakhs)",
        "Improvements to internal roads, drains and culverts at Garudacharpalya cross roads in ward no-107 Garudacharpalya (Rs.20.00 Lakhs)",
        "Providing cc camera in ward no-107 Garudacharpalya (Rs.30.00 Lakhs)",
        "Improvements to cc roads and drains and culverts at Papareddy layout and surrounding areas in ward no-107 Garudacharpalya (Rs.30.00 Lakhs)",
    ],
    # **text** is shown in bold. Wording approved by Mridhula, 12 Dec 2026.
    "note": "Agreed as **4 works for ₹1.10 crore** (29 Mar 2023). The work order (2 Nov 2023) lists "
            "**3 works for ₹73.8 lakh**. The CC cameras (₹30 lakh) are not in it, and the papers do not say why. "
            "**₹69.9 lakh** paid so far.",
    # One line in the same box, under the note.
    "ask": "**Do CC cameras still matter to you here?** Talk to your ward office, quoting job number 107-23-000012, "
           "or seek the missing records through RTI.",
    "note_src": "Amounts include 18% GST. From the agreement and the work order, read by AI. "
                "Paid amount from BBMP payment records, gross, to 31 Oct 2026.",
    "ev": [
        {"type": "sanction", "date": "2022-10-21", "label": "Estimate sanctioned (AS/170 to 173/22-23)", "value": 11000000, "src": ["Agreement", AG], "rv": AI},
        {"type": "tender_notice", "date": "2023-01-30", "label": "Tender notice issued (EE/MDP/E-PMT/16/2022-23)", "src": ["Agreement", AG], "rv": AI},
        {"type": "tender", "date": "2023-02-11", "label": f"Tender published on the state portal ({TN})",
         "src": ["State tender portal record. Linked by the indent number 56369 printed on the work order", KPPP], "rv": AI},
        {"type": "agreement", "date": "2023-03-29", "label": "Agreement signed: 4 works, to finish in 6 months. Price with 18% GST", "value": 10957927, "src": ["Agreement", AG], "rv": AI},
        {"type": "work_order", "date": "2023-11-02", "label": "Notice to proceed: 3 works (CC cameras not listed), to finish in 9 months. Price with 18% GST", "value": 7382736, "src": ["Work order", WO], "rv": AI},
    ],
    "read": ["WB-RH", "WO-6", "WO-7"],   # papers in the timeline; the rest are "not verified"
    "snap": [
        ["i-rupee", "Amount paid", "₹69.9 lakh", f"In {site['bills']} bills. From BBMP payment records."],
        ["i-case", "Contractor", site["contractor"], "From BBMP payment records."],
        ["i-tender", "Tender", "Linked", f"{TN}. The indent number 56369 is printed on the work order. Read by AI; not checked by a person."],
        ["i-q", "Who asked for it", "Not known", "We have not read a sanction order for this work."],
        ["i-check", "Completion", "Not recorded", "We found no completion certificate date. Bills alone do not show whether the work was completed."],
        ["i-wrench", "Repair period", "Ended 8 Feb 2025", "Printed on the Road History sheet. We have no completion record for this work, so we cannot confirm when the period started."],
    ],
    "money": [bh["official"], bh["plain"]] if bh else None,
    "xlsx": f"work-xlsx/{J}.xlsx",
}
OUT.mkdir(parents=True, exist_ok=True)
(OUT / f"{J}.json").write_text(json.dumps(page, ensure_ascii=False, indent=1), encoding="utf8")

# ---------------------------------------------------------------- Excel
import openpyxl  # noqa: E402
from openpyxl.styles import Font  # noqa: E402
RV = lambda r: ("Read by AI from a document" if r[0] else "Taken from an official table") + \
    ("; checked by a rule" if r[1] else "; not checked by a rule") + ("; checked by a person" if r[2] else "; not checked by a person")
ev = page["ev"] + [{"type": e["type"], "date": e["date"], "label": e["label"], "value": e.get("value"),
                    "src": [e["source"]["document"], e["source"].get("url") or ""],
                    "rv": [int(e["review"]["ai_extracted"]), int(e["review"]["auto_checked"]), int(e["review"]["human_reviewed"])]}
                   for e in site["events"]]
ev.sort(key=lambda e: e["date"])
wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Timeline"
ws.append(["Job", "Date", "Event", "Amount (Rs)", "Source", "Link", "How we know"])
for e in ev:
    link = e["src"][1] or (url.get("WB-RH") if e["src"][0] == "Road History" else "")
    ws.append([J, e["date"], e["label"], e.get("value"), e["src"][0], link, RV(e["rv"])])
ws2 = wb.create_sheet("BBMP documents, not verified"); ws2.append(["BBMP's label", "Link"])
for d in json.loads((ROOT / f"web/work/{J}.json").read_text())["docs"]:
    if d[0] not in page["read"] and not private_doc(d[2].rsplit("/", 1)[-1]):
        ws2.append([d[1], d[2]])
for s in (ws, ws2):
    for c in s[1]: c.font = Font(bold=True)
for col, w in zip("ABCDEFG", (15, 12, 70, 14, 40, 60, 60)): ws.column_dimensions[col].width = w
ws2.column_dimensions["A"].width = 30; ws2.column_dimensions["B"].width = 100
XL.mkdir(parents=True, exist_ok=True)
wb.save(XL / f"{J}.xlsx")
print("wrote", OUT / f"{J}.json", "and", XL / f"{J}.xlsx", "|", len(ev), "events")

# ---------------------------------------------------------------- 040-23-000011
# Reviewer's Note only (Mridhula, 16 Dec 2026). The Road History sheet gives one 159.71 m stretch.
# The measurement sheets ("m sheet 1", "m sheet 2") and the detailed estimate list the streets.
# Read by AI from the scans on 16 Dec 2026. Wording approved by Mridhula, 16 Dec 2026.
J2 = "040-23-000011"
page2 = {
    "note": "The Road History sheet shows only one stretch of **159.71 m**. For every street worked on, "
            "see the **measurement sheets** (\"m sheet 1\" and \"m sheet 2\") and the **detailed estimate**.",
    "note_src": "Read by AI from the Road History sheet, the estimate and the measurement sheets.",
}
(OUT / f"{J2}.json").write_text(json.dumps(page2, ensure_ascii=False, indent=1), encoding="utf8")
print("wrote", OUT / f"{J2}.json")
