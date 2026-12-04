"""Split the v1 job list into work categories, for the internal page.

Road + Mixed (2,133) stay one row: "Roads and footpaths".
Every other job (Non-road + Unclear) gets ONE category: the first rule
below that matches its bill descriptions. Work-order titles are a fallback
only: a job often carries a side work order (a DPR, a PMC) that is not the work.
Order matters. A contract's nature (consultancy, hiring labour or vehicles)
wins over the asset it serves. Falls back to the budget line, then "Other".

Reads road_job_list_v1.csv. Never edits it. Writes job_categories_v1.csv
and job_categories_v1.json.
"""
import json
import re

import pandas as pd

SRC = "road_job_list_v1.csv"

ROAD = "Roads and footpaths"
OTHER = "Other or unclear"

# (category, description rule). First match wins.
RULES = [
    ("Water supply and borewells", r"water (?:supply )?(?:through|by) (?:\w+ ){0,2}tanker|tanker"),
    ("Consultancy and surveys",
     r"consultan|\bdpr\b|detailed project report|survey|third ?party|\btpi\b|"
     r"quality (?:control|audit)|feasibility|design (?:and|&) drawing|project management"),
    ("Labour, vehicles and operations",
     r"hir(?:e|ing)|engag\w*|gang ?m[ae]n|labou?r|tractor|\bjcb\b|vehicles?|"
     r"lorr(?:y|ies)|man ?power|security (?:guard|service)|outsourc"),
    ("Drains, SWD and flood control",
     r"drains?|\bswd\b|culverts?|storm ?water|vented dam|flood|inundat|raja ?kaluve|"
     r"retaining wall|nala|\bdrainage"),
    ("Water supply and borewells",
     r"water supply|drinking water|bore ?wells?|\bro plant|r\.o\.? plant|pipe ?line|"
     r"pump ?sets?|motor|aquifer|rain ?water|water (?:tank|atm|kiosk)|recharge"),
    ("Lakes and water bodies",
     r"\blakes?\b|\bkere\b|\btanks?\b|kalyani|pond|wetland|diversion|inlet|outlet|"
     r"\bstp\b|sewage treatment"),
    ("Parks, trees and landscaping",
     r"\bparks?\b|playground|horticultur|trees?\b|plantation|garden|landscap|"
     r"lawn|greenery|sapling|hedge"),
    ("Buildings and public facilities",
     r"buildings?|school|college|hospital|dispensar|maternity|community hall|"
     r"anganwadi|library|office|crematori|burial|toilet|\bgym\b|compound wall|"
     r"stadium|auditorium|hostel|\bphc\b|health|clinic|bhavan|mandir|tailoring|"
     r"glass house|control room|premises|temple|renovat|market|shelter|"
     r"bus (?:stop|shelter)|indira canteen|canteen|kitchen"),
    ("Streetlights, electrical works and signs",
     r"street ?lights?|streeet|lighting|lights?\b|electric|high ?mast|\bled\b|"
     r"\bslm\b|panel boards?|name ?boards?|sign ?boards?|signage|cctv|\bcc camera|"
     r"camera|signal"),
    ("Waste, sanitation and debris",
     r"garbage|solid waste|\bswm\b|debris|sewer|sewage|\bugd\b|desilt|silt|"
     r"sanitation|clean|sweep|mosquito|fogging|dog|cattle|carcass|black ?spot|"
     r"waste|dump|sanitar"),
    # Ward upkeep with no asset named: an operations contract.
    ("Labour, vehicles and operations",
     r"emergency works?|ward maint|maint\w* (?:works )?(?:in|of) (?:the )?ward|"
     r"essential materials"),
]
RULES = [(c, re.compile(rx, re.I)) for c, rx in RULES]

# Budget line, used only when the description says nothing.
BUDGET = [
    ("Lakes and water bodies", r"lake"),
    ("Drains, SWD and flood control", r"swd|drain"),
    ("Streetlights, electrical works and signs", r"electric|\bslm\b|light"),
    ("Buildings and public facilities", r"building"),
    ("Parks, trees and landscaping", r"horticultur|park"),
    ("Waste, sanitation and debris", r"\bswm\b|garbage"),
]
BUDGET = [(c, re.compile(rx, re.I)) for c, rx in BUDGET]

ORDER = [ROAD,
         "Drains, SWD and flood control",
         "Water supply and borewells",
         "Parks, trees and landscaping",
         "Lakes and water bodies",
         "Buildings and public facilities",
         "Labour, vehicles and operations",
         "Streetlights, electrical works and signs",
         "Waste, sanitation and debris",
         "Consultancy and surveys",
         OTHER]


def categorise(row):
    if row.status in ("Road", "Mixed road package"):
        return ROAD, "v1 status"
    for field in ("descriptions", "work_order_titles"):
        for cat, rx in RULES:
            if rx.search(getattr(row, field) or ""):
                return cat, "description" if field == "descriptions" else "work-order title"
    for cat, rx in BUDGET:
        if rx.search(row.categories or ""):
            return cat, "budget line"
    return OTHER, "none"


def main():
    d = pd.read_csv(SRC, dtype=str, keep_default_na=False)
    d["gross_paid_rs"] = pd.to_numeric(d.gross_paid_rs, errors="coerce").fillna(0).astype("int64")
    d[["category", "category_method"]] = d.apply(lambda r: pd.Series(categorise(r)), axis=1)
    d[["job_number", "status", "category", "category_method", "gross_paid_rs",
       "descriptions"]].to_csv("job_categories_v1.csv", index=False)

    g = d.groupby("category").agg(jobs=("job_number", "size"),
                                  paid_rs=("gross_paid_rs", "sum"))
    rows = [{"category": c, "jobs": int(g.jobs.get(c, 0)),
             "paid_rs": int(g.paid_rs.get(c, 0))} for c in ORDER]
    out = {"version": "v1", "source": SRC, "jobs": int(len(d)),
           "paid_rs": int(d.gross_paid_rs.sum()), "rows": rows,
           "by_method": d.groupby(["category", "category_method"]).size()
                         .reset_index(name="n").to_dict("records")}
    json.dump(out, open("job_categories_v1.json", "w"), indent=2)
    for r in rows:
        print(f"{r['category']:45s} {r['jobs']:6,d} {r['paid_rs']/1e7:10,.0f} cr")
    print(f"{'Total':45s} {out['jobs']:6,d} {out['paid_rs']/1e7:10,.0f} cr")


if __name__ == "__main__":
    main()
