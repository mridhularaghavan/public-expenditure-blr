"""Sector job list v1: one primary sector per job, for all 4,581 FY23-26 jobs.

Run from the project root:  python3 out/sector_job_list/build_sector_job_list.py

Reads
  out/road_job_list/road_job_list_v1.csv   frozen road list (never edited)
  data/payments_live.parquet               bills, for per-bill description,
                                           payee and amount
Writes out/sector_job_list/v1/
  sector_job_list_v1.csv   one row per job number
  summary_v1.json          counts, reconciliation
and copies the CSV to ped-map/data/lists/sector_job_list_v1.csv.

Rules
- Road and Mixed jobs in v1 (2,133) keep "Roads and footpaths". v1 is frozen.
- Every other job is read bill by bill:
  - Text = the bill's work_description. Never work_order_title: on a
    contractor's bill it often carries the consultant's title.
  - A bill paid to a consultant firm (payee name) is consultancy money. It
    does not decide the job's sector unless every bill is consultancy.
  - In a description, the FIRST sector word that is not an address wins.
    "Drains at Kere Road": "Kere" is an address, so drains.
    A word is an address when "at / in / near / on ..." comes just before
    it, or a place word ("road", "layout", "nagar" ...) comes just after.
  - Each bill's sector carries its gross amount. The sector with the most
    money is the job's primary sector.
- No sector word in any description: payee name, then paying office
  (Electrical, Horticulture, SWD, Lakes, SWM), then budget line, then
  "Other or unclear".
- Road work that v1 missed (spelling "foothpath", "cement concrete to X
  lane") is NOT moved into the 2,133. It gets its own sector label,
  "Roads and footpaths (not in v1 road list)", for review before v2.
- sectors_all = every sector named in the job's descriptions (address words
  removed). multi_sector = True when it holds more than one.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

import pandas as pd

TOP = Path(__file__).resolve().parent.parent.parent
OUT = TOP / "out" / "sector_job_list" / "v1"
SRC_LIST = TOP / "out" / "road_job_list" / "road_job_list_v1.csv"
SRC_PAY = TOP / "data" / "payments_live.parquet"
COPY_TO = TOP / "ped-map" / "data" / "lists" / "sector_job_list_v1.csv"

sys.path.insert(0, str(TOP / "out" / "road_job_list"))
import build_road_job_list as v1  # noqa: E402  (reuse v1's road reading, unchanged)

ROAD = "Roads and footpaths"
ROAD_LATE = "Roads and footpaths (not in v1 road list)"
DRAIN = "Drains, SWD and flood control"
WATER = "Water supply and borewells"
PARK = "Parks, trees and landscaping"
LAKE = "Lakes and water bodies"
BUILD = "Buildings and public facilities"
OPS = "Labour, vehicles and operations"
LIGHT = "Streetlights, electrical works and signs"
WASTE = "Waste, sanitation and debris"
CONSULT = "Consultancy and surveys"
OTHER = "Other or unclear"
ORDER = [ROAD, ROAD_LATE, DRAIN, WATER, PARK, LAKE, BUILD, OPS, LIGHT, WASTE, CONSULT, OTHER]

# Sector words. Order inside a description decides, not order here.
SECTOR_RX = {
    CONSULT: r"consultan\w*|\bdpr\b|detailed project report|surveys?\b|third ?party|\btpi\b|"
             r"quality (?:control|audit)|feasibility|project management|\bpmc\b|"
             r"design (?:and|&) drawings?",
    OPS: r"hir(?:e|ing)\b|on hire|engag\w*|gang ?m[ae]n|labou?rs?\b|tractors?|\bjcb\b|tippers?|"
         r"excavators?|vehicles?|lorr(?:y|ies)|man ?power|security (?:guards?|services?)|"
         r"outsourc\w*|task force|emergency (?:works?|relief)|"
         r"essential materials|ward maint\w*|immersion|idols?|festival",
    DRAIN: r"drains?\b|drainage|\bswd\b|culverts?|storm ?water|vented dam|flood\w*|inundat\w*|"
           r"raja ?kaluve|kaluve|\bnala\b|water ?logg\w*|retaining wall",
    WATER: r"water supply|drinking water|bore ?wells?|\br\.?o\.? plants?|pipe ?lines?|"
           r"pump\w*|motors?\b|sumps?\b|tankers?|aquifer|rain ?water|recharge|"
           r"water (?:tanks?|atm|kiosks?|wells?|scarcity)|hand ?pumps?|mini ?water",
    LAKE: r"\blakes?\b|\bkere\b|kalyani|ponds?\b|wet ?lands?|\bstp\b|tank bund|diversion|inlets?\b|"
          r"outlets?\b|weirs?\b",
    PARK: r"\bparks?\b|playgrounds?|play ?ground|horticultur\w*|\btrees?\b|plantation|"
          r"landscap\w*|lawns?\b|greenery|saplings?|hedges?|gardening|beautif\w*|fountains?|"
          r"open space|green belt",
    BUILD: r"buildings?|schools?|college|hospital|dispensar\w*|maternity|community halls?|"
           r"anganwadi|library|office|crematori\w*|burr?ial|toilets?|e-?toilets?|\bgym\b|"
           r"compound walls?|stadium|auditorium|hostel|\bphc\b|health|clinic|bhavan\w*|"
           r"mandir\w*|tailoring|glass house|control room|premises|temple|markets?\b|"
           r"shelters?|bus (?:stops?|shelters?|bays?)|indira canteen|canteen|kitchen|"
           r"operation theat\w*|\bicu\b|medical|fencing|swimming pool|statues?|ca sites?|vacant (?:bbmp )?land|assets?",
    LIGHT: r"street ?lights?|streeet ?lights?|street fight|lighting|lights?\b|electric\w*|"
           r"high ?mast|\bled\b|\bslm\b|panel boards?|poles?\b|name ?boards?|sign ?boards?|"
           r"signage|cctv|\bcc ?cameras?|cameras?|signals?\b|transformers?|generators?|"
           r"lifts?\b|solar",
    WASTE: r"garbage|solid waste|\bswm\b|debris|sewer\w*|sewage|\bugd\b|sanitation|sanitary|"
           r"sweep\w*|mosquito|fogging|\bdogs?\b|cattle|carcass|black ?spots?|dump\w*|"
           r"waste|desilt\w*|\bsilt\b",
}
SECTOR_RX = {k: re.compile(v, re.I) for k, v in SECTOR_RX.items()}
# "Desilting of drains": desilt is the verb, drain is the object. A generic
# verb-word loses to any object word in the same description.
WEAK = {WASTE: re.compile(r"desilt\w*|\bsilt\b", re.I),
        BUILD: re.compile(r"fencing", re.I)}

# Road work that v1's words miss (spelling, phrasing). Description only.
ROAD_EXTRA = re.compile(
    r"\bfoo?th?\s*h?paths?\b|\bfootpth\b|\bc\.? ?c\.? roads?\b|\bnmt\b|pedestrian|"
    r"cycl\w* (?:track|lane|facilit\w*)|under ?bridge|over ?bridge|\br\.?u\.?b\b|\br\.?o\.?b\b|"
    r"cement concrete (?:to|works?)\b(?![^|]{0,40}(?:drain|slab|wall|lining|plant))", re.I)

PLACE_AFTER = re.compile(
    r"^\s*(?:road|rd|layout|lyt|nagar\w*|main|cross|street|colony|extension|extn|ward|"
    r"view|side|bund|halli|palya|block|stage|phase|area|circle|junction|apartments?|"
    r"apts|village|town|garden|park\b)", re.I)
WORD = re.compile(r"[A-Za-z][A-Za-z\-\.]*")

PAYEE_CONSULT = re.compile(r"consult|associates|architect|design", re.I)
PAYEE_HINT = [(LIGHT, re.compile(r"electric|electricals|lighting", re.I)),
              (PARK, re.compile(r"nurser|garden|horti|landscap", re.I)),
              (OPS, re.compile(r"transport|travels|earth ?movers|tanker", re.I))]
OFFICE_HINT = [(LIGHT, re.compile(r"electric", re.I)),
               (PARK, re.compile(r"horticulture", re.I)),
               (DRAIN, re.compile(r"\bswd\b", re.I)),
               (LAKE, re.compile(r"lakes", re.I)),
               (WASTE, re.compile(r"\bswm\b", re.I))]
BUDGET_HINT = [(LAKE, re.compile(r"lake", re.I)),
               (DRAIN, re.compile(r"swd|drain", re.I)),
               (LIGHT, re.compile(r"electric|\bslm\b|light", re.I)),
               (BUILD, re.compile(r"building", re.I)),
               (PARK, re.compile(r"horticultur|park|green", re.I)),
               (WASTE, re.compile(r"\bswm\b|garbage", re.I)),
               (WATER, re.compile(r"water supply", re.I))]


def is_address(text: str, start: int, end: int) -> bool:
    """A sector word is an address if a place preposition sits just before it
    (no work verb in between), or a place word comes right after it."""
    if PLACE_AFTER.match(text[end:end + 14]):
        return True
    before = WORD.findall(text[max(0, start - 40):start])[-4:][::-1]
    for b in before:
        b = b.lower().strip(".")
        if v1.WORK_VERB.match(b):
            return False
        if b in v1.ADDR_PREP:
            return True
    return False


def hits(text: str):
    """All sector words in a text: (position, sector, is_address, is_weak)."""
    out = []
    for sec, rx in SECTOR_RX.items():
        for m in rx.finditer(text):
            weak = bool(WEAK.get(sec) and WEAK[sec].fullmatch(m.group(0)))
            out.append((m.start(), sec, is_address(text, m.start(), m.end()), weak))
    return sorted(out)


def bill_sector(text: str):
    """(sector, address_only) for one description, or (None, False)."""
    h = hits(text)
    if not h:
        return None, False
    # Water by tanker is water supply, even when the bill says "hiring".
    if re.search(r"tanker", text, re.I) and re.search(r"water", text, re.I):
        return WATER, False
    for want_addr in (False, True):
        cand = [x for x in h if x[2] == want_addr]
        strong = [x for x in cand if not x[3]]
        pick = (strong or cand)
        if pick:
            return pick[0][1], want_addr
    return None, False


def main():
    jobs = pd.read_csv(SRC_LIST, dtype=str, keep_default_na=False)
    p = pd.read_parquet(SRC_PAY, columns=["job_number", "work_description", "contractor_name",
                                          "ddo_name", "category", "budget_head", "gross_amount"])
    p = p[p.job_number.isin(set(jobs.job_number))].copy()
    p["gross"] = pd.to_numeric(p.gross_amount, errors="coerce").fillna(0)
    p["desc"] = p.work_description.fillna("").astype(str)
    p["payee"] = p.contractor_name.fillna("").astype(str)
    ward = dict(zip(jobs.job_number, jobs.ward_name))
    p["clean"] = [v1.clean(d, ward.get(j, "").split(" || ")) for j, d in zip(p.job_number, p.desc)]
    p["consult_payee"] = p.payee.str.contains(PAYEE_CONSULT)
    cache = {}
    for t in p.clean.unique():
        cache[t] = bill_sector(t)
    p["bill_sector"] = p.clean.map(lambda t: cache[t][0])
    p["bill_addr"] = p.clean.map(lambda t: cache[t][1])

    rows = []
    for j, b in p.groupby("job_number", sort=False):
        r = jobs.loc[jobs.job_number == j].iloc[0]
        text_all = " || ".join(dict.fromkeys(b.clean))
        named = sorted({s for _, s, a, w in hits(text_all) if not a and not w})
        if r.status in ("Road", "Mixed road package"):
            # Did v1 find road work in the descriptions alone, without work-order titles?
            d_only = v1.classify(" || ".join(dict.fromkeys(b.desc)), [], ward.get(j, "").split(" || "))
            flag_wo = d_only[0] not in ("Road", "Mixed road package")
            secs = sorted(set(named) | {ROAD}, key=ORDER.index)
            rows.append(dict(job_number=j, primary_sector=ROAD, method="v1 road list",
                             confidence="v1", sectors_all=secs, road_from_wo_title_only=flag_wo,
                             why=f"v1 status {r.status}"))
            continue

        late = bool(ROAD_EXTRA.search(text_all))
        work = b[~b.consult_payee] if (~b.consult_payee).any() else b
        money = work[work.bill_sector.notna()].groupby("bill_sector").gross.sum()
        method, conf, why = None, None, ""
        if late:
            prim, method, conf = ROAD_LATE, "description (road word v1 missed)", "medium"
            why = "road work in description; v1 called it " + r.status
        elif len(money):
            prim = money.idxmax()
            share = money.max() / money.sum() if money.sum() else 1
            addr = work[work.bill_sector == prim].bill_addr.all()
            method = "description"
            conf = "medium" if addr or share < 0.8 else "high"
            why = (f"{share:.0%} of classified money" + ("; sector word only as address" if addr else ""))
        elif b.consult_payee.all():
            prim, method, conf, why = CONSULT, "payee", "medium", "every bill paid to a consultant firm"
        else:
            prim = None
            payee = " ".join(b.payee.unique())
            for sec, rx in PAYEE_HINT:
                if rx.search(payee):
                    prim, method, conf, why = sec, "payee", "low", "payee name: " + payee[:60]
                    break
            if not prim:
                office = " ".join(b.ddo_name.dropna().unique())
                for sec, rx in OFFICE_HINT:
                    if rx.search(office):
                        prim, method, conf, why = sec, "paying office", "low", office[:70]
                        break
            if not prim:
                budget = " ".join(b.category.dropna().unique()) + " " + " ".join(b.budget_head.dropna().unique())
                for sec, rx in BUDGET_HINT:
                    if rx.search(budget):
                        prim, method, conf, why = sec, "budget line", "low", budget[:90]
                        break
            if not prim:
                prim, method, conf, why = OTHER, "none", "none", "no sector word, payee, office or budget hint"
        secs = sorted(set(named) | {prim} - {OTHER}, key=ORDER.index) or [OTHER]
        rows.append(dict(job_number=j, primary_sector=prim, method=method, confidence=conf,
                         sectors_all=secs, road_from_wo_title_only=False, why=why))

    s = pd.DataFrame(rows)
    s["multi_sector"] = s.sectors_all.map(lambda x: len([v for v in x if v != OTHER]) > 1)
    s["sectors_all"] = s.sectors_all.map(" + ".join)
    d = jobs.drop(columns=["method", "confidence", "reason"]).merge(s, on="job_number", how="left", validate="1:1")
    assert len(d) == 4581 and d.primary_sector.notna().all()
    # Office family: the paying office(s). FY23-26 bills come almost only from
    # EE-level offices, so one office is one family; >1 is flagged in key_warning.
    d["office_family"] = d.ddo_names.str.replace(r"(ddo\d+)\s+", r"\1 ", regex=True)
    cols = ["job_number", "office_family", "key_warning", "status", "primary_sector",
            "multi_sector", "sectors_all", "method", "confidence", "why",
            "road_from_wo_title_only", "ward_number", "ward_scheme", "ward_name", "zone",
            "contractors", "n_bills", "gross_paid_rs", "descriptions"]
    d = d[cols].rename(columns={"status": "v1_status"})
    d["_o"] = d.primary_sector.map(ORDER.index)
    d = d.sort_values(["_o", "job_number"]).drop(columns="_o")
    OUT.mkdir(parents=True, exist_ok=True)
    d.to_csv(OUT / "sector_job_list_v1.csv", index=False)
    shutil.copy(OUT / "sector_job_list_v1.csv", COPY_TO)

    d["gross_paid_rs"] = d.gross_paid_rs.astype("int64")
    g = d.groupby("primary_sector").agg(jobs=("job_number", "size"), paid_rs=("gross_paid_rs", "sum"),
                                        multi=("multi_sector", "sum"))
    summary = {
        "version": "v1", "built_from": str(SRC_LIST.relative_to(TOP)),
        "payments_sha256": hashlib.sha256(SRC_PAY.read_bytes()).hexdigest(),
        "jobs": int(len(d)),
        "by_sector": [{"sector": k, "jobs": int(g.jobs.get(k, 0)), "paid_rs": int(g.paid_rs.get(k, 0)),
                       "multi_sector": int(g.multi.get(k, 0))} for k in ORDER],
        "by_v1_status": d.groupby(["v1_status", "primary_sector"]).size().rename("n").reset_index().to_dict("records"),
        "by_confidence": d.groupby(["primary_sector", "confidence"]).size().rename("n").reset_index().to_dict("records"),
        "multi_sector_jobs": int(d.multi_sector.sum()),
        "road_from_wo_title_only": int(d.road_from_wo_title_only.sum()),
    }
    json.dump(summary, open(OUT / "summary_v1.json", "w"), indent=2)
    for x in summary["by_sector"]:
        print(f"{x['sector']:45s} {x['jobs']:6,d} {x['paid_rs']/1e7:8,.0f} cr  multi {x['multi_sector']}")
    print("total", summary["jobs"], "multi", summary["multi_sector_jobs"],
          "road-from-WO-title-only", summary["road_from_wo_title_only"])


if __name__ == "__main__":
    main()
