"""Write data/DATA.md from data/datapackage.json (the source of truth) and data/processed/.

    python3 pipeline/build_data_md.py        (from public-expenditure, after build_processed.py)

Edit column meanings, sources and vocabularies in datapackage.json, never in
DATA.md: a re-run overwrites it. Fixed prose lives in this script.

Stops with an error when:
- a CSV header differs from its schema in datapackage.json;
- a value is outside a column's allowed list (enum);
- a primary key repeats;
- 05_works does not match NUMBERS.md N12a (works) and N12 (Rs crore paid).
"""
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

PM = Path(__file__).resolve().parents[1]
D = PM / "data"
PKG = json.loads((D / "datapackage.json").read_text())
RES = {r["name"]: r for r in PKG["resources"]}
SRC = {s["name"]: s for s in PKG["sources"]}
errors = []


def paths(r):
    return r["path"] if isinstance(r["path"], list) else [r["path"]]


def rows(r):
    out = []
    for p in paths(r):
        with open(D / p, encoding="utf-8", newline="") as f:
            rd = csv.DictReader(f)
            want = [x["name"] for x in r["schema"]["fields"]]
            if rd.fieldnames != want:
                errors.append(f"{p}: header differs from datapackage.json")
            out.extend(rd)
    return out


DATA = {name: rows(r) for name, r in RES.items()}

# ---------------------------------------------------------------- checks
for name, r in RES.items():
    for fld in r["schema"]["fields"]:
        enum = (fld.get("constraints") or {}).get("enum")
        if enum:
            bad = {x[fld["name"]] for x in DATA[name]} - set(enum) - {""}
            if bad:
                errors.append(f"{name}.{fld['name']}: values not in the allowed list: {sorted(bad)[:5]}")
    pk = r["schema"].get("primaryKey")
    if pk:
        keys = Counter(tuple(x[k] for k in pk) for x in DATA[name])
        dup = [k for k, n in keys.items() if n > 1]
        if dup:
            errors.append(f"{name}: primary key {pk} repeats, e.g. {dup[0]}")

numbers = (PM / "docs" / "NUMBERS.md").read_text()
def fact(i):
    m = re.search(rf"^\| {i} \| \**([\d,]+)\** \|", numbers, re.M)
    return int(m.group(1).replace(",", ""))
works = DATA["work"]
paid_cr = round(sum(int(x["paid_rs"] or 0) for x in works) / 1e7)
if len(works) != fact("N12a"):
    errors.append(f"05_works has {len(works):,} works; NUMBERS.md N12a says {fact('N12a'):,}")
if paid_cr != fact("N12"):
    errors.append(f"05_works paid Rs {paid_cr:,} crore; NUMBERS.md N12 says {fact('N12'):,}")

if errors:
    print("DATA.md not written:\n- " + "\n- ".join(errors))
    sys.exit(1)

# ---------------------------------------------------------------- helpers
def esc(s):
    return str(s).replace("|", "\\|").replace("\n", " ")


def table(head, body):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    out += ["| " + " | ".join(esc(c) for c in row) + " |" for row in body]
    return "\n".join(out)


def ftype(f):
    t = {"string": "text", "integer": "integer", "number": "number", "date": "date (YYYY-MM-DD)",
         "boolean": "yes/no"}[f["type"]]
    return t


def fdesc(f):
    d = f["description"]
    enum = (f.get("constraints") or {}).get("enum")
    if f["name"] == "review_status":
        return "How far this row has been checked. See [review_status](#review_status)."
    if enum:
        d += " Allowed: " + ", ".join(f"`{v}`" for v in enum) + "."
    elif f.get("x_format"):
        d += f" Format: {f['x_format']}."
    return d


def files(r):
    return ", ".join(f"[`{p}`]({p})" for p in paths(r))


FILE_OF = {r["name"]: Path(paths(r)[0]).stem.split("_part")[0] for r in PKG["resources"]}

# ---------------------------------------------------------------- vocabularies from the data
heads = Counter(x["budget_head"] for x in DATA["bill"])
plain = {x["code"]: x["name_plain"] for x in DATA["funding_origin"] if x["kind"] == "budget_head"}
def head_code(h):
    m = re.match(r"\s*(P?\d+)", h or "")      # P3877 ... or 220602 ...
    return m.group(1) if m else ""
head_rows = sorted({(head_code(h), h, plain.get(head_code(h), "")) for h in heads if h})
who = sorted({x["who_asked"] for x in DATA["funding_origin"] if x["who_asked"]})
bill_types = sorted({x["bill_type"] for x in DATA["bill"] if x["bill_type"]})
tender_sectors = sorted({s.strip() for x in DATA["upcoming_tender"] for s in x["sectors"].split("|") if s.strip()})
slots_seen = {x["slot"] for x in DATA["document"]}

SLOTS = [
    ("WO-1", "Estimate"), ("WO-2", "Administrative sanction. Also holds other approvals: pick by order type"),
    ("WO-3", "Technical sanction"), ("WO-4", "Schedule B / bill of quantities"), ("WO-5", "Schedule B / bill of quantities"),
    ("WO-6", "Agreement (contract)"), ("WO-7", "Work order letter: work-order number, often the tender number"),
    ("WO-8", "DPR consultant order"), ("WO-9", "Tender notification. Often lists a whole package"),
    ("WO-10", "PMC consultant order"), ("WO-JC", "Job code certificate"),
    ("WO-11, WO-12, WO-13", "Contractor PAN, GST certificate, trade licence. **Never published; removed from this data**"),
    ("WB-RH", "Road History sheet: stretch coordinates, street id, repair period, sanctioned amount"),
    ("WB-MB", "Measurement book (contents not read)"), ("WB-QC", "Quality control report (contents not read)"),
    ("WB-CC", "Completion certificate"), ("WB-Bill", "Bill form"), ("WB-IR", "Inspection report"),
    ("WB-photo1 / 2 / 3", "Photos before / during / after"), ("WB-Chart", "Chart or sketch"),
    ("WB-GSTInv", "GST invoice"), ("WB-Ot", "Other"), ("BA-*", "Bill annexure"), ("Pmc*", "Consultant (PMC) report"),
]

# ---------------------------------------------------------------- prose
asof = [(f"[`{FILE_OF[r['name']]}`](#{FILE_OF[r['name']]})", r["x_data_as_of"]) for r in PKG["resources"]]

src_rows = []
for s in PKG["sources"]:
    used = [f"`{FILE_OF[r['name']]}`" for r in PKG["resources"] if s["name"] in r["x_sources"]]
    if s["name"] == "job-codes":
        used = ["`10_documents` (with IFMS)"]
    if s["name"] == "osm":
        used = ["`09_road_segments` (street check)"]
    link = f"[{s['title']}]({s['path']})" if s["path"] else s["title"]
    src_rows.append((link, s["x_endpoint"], ", ".join(used) or "—", s["x_data_as_of"], s["x_licence"]))

derived_rows = [(f"`{FILE_OF[r['name']]}`", ", ".join(r["x_derived_from"]) or "—") for r in PKG["resources"]]

parts = []
P = parts.append


def crosswalk_method():
    """The crosswalk method, from data/crosswalk/METHOD.md (one place), headings moved down one level."""
    md = (D / "crosswalk" / "METHOD.md").read_text(encoding="utf8")
    keep, out = False, []
    for line in md.splitlines():
        if line.startswith("## "):
            keep = line[3:].startswith(("Steps", "Narrow overlaps", "Limits"))
        if keep:
            out.append("#" + line if line.startswith("#") else line)
    return "\n".join(out).strip()


XW_METHOD = crosswalk_method()

P(f"""# Public Works Bengaluru: data dictionary

What the public site shows, as plain CSV files, for **all 369 wards** of
Bengaluru (28 assembly constituencies, five city corporations).

- **Private.** This repo is private. Do not share these files outside the team.
- **Generated.** This file is written by `pipeline/build_data_md.py` from
  [`datapackage.json`](datapackage.json). Edit that file, not this one.
- **Built:** {PKG['created']}. Version tag `data-{PKG['version']}`.
- **Quoted numbers come from [`NUMBERS.md`](../docs/NUMBERS.md) only.** Row counts
  below describe files. They are not figures to quote.

## Contents
1. [Data as of](#data-as-of)
2. [Sources](#sources)
3. [Sources and credits](#sources-and-credits)
4. [Conventions](#conventions)
5. [Read this first](#read-this-first)
6. [How the files join](#how-the-files-join)
7. [Shared concepts](#shared-concepts): [Corporations](#corporations), [ACs](#assembly-constituencies-acs), [Wards and ward schemes](#wards-and-ward-schemes), [Works and job numbers](#works-and-job-numbers)
8. [Datasets](#datasets)
9. [Derived fields](#derived-fields)
10. [Controlled vocabularies](#controlled-vocabularies)
11. [Known gaps](#known-gaps)
12. [Not in this folder](#not-in-this-folder)
13. [Refresh](#refresh)

## Data as of

{table(["File", "Data as of"], asof)}

- **Bills run to 31 Dec 2026.** Aug-Oct bills are added only for works
  already on the site then. November bills are added for those works and for
  251 new works first paid in November, and December bills for all of
  those and 169 new works first paid in December. Jobs first paid in
  Aug-Oct and not paid since are not in.
  1-7 Oct 2026 shows only 3 payments.
- **Awarded tenders** run from 1 Apr 2026 to 1 Jan 2027 (copy of 2 Jan 2027).

## Sources

{table(["Source", "Endpoint", "Used in", "As of", "Licence"], src_rows)}

The raw files are not in git. [`raw/MANIFEST.csv`](raw/MANIFEST.csv) lists
each one with its SHA-256, so a build can be traced to the exact file.

## Sources and credits

- **Bills and payments:** [blr-municipal-accounts](https://github.com/Vonter/blr-municipal-accounts), by Vonter (Vivek Matthew). Source: BBMP IFMS and Works Bill portals.
- **Tenders:** [blr-tenders-bids](https://github.com/Vonter/blr-tenders-bids), by Vonter (Vivek Matthew), through [TenderSir](https://tendersir.bengawalk.com). Source: KPPP.
- **Budget speeches:** read from [GBA corporation budgets 2026-27](https://data.opencity.in/dataset/gba-corporation-budgets-2026-27), on OpenCity.
- This site contains information from these databases, made available under the [Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/).

Which of our files derive from which repo:

{table(["File", "Derives from"], derived_rows)}

- ODbL is share-alike. If any of these files is released, it must be
  released under ODbL. {PKG['x_licence_status']}
- Ward maps: OpenCity (369 and 225 wards) and DataMeet (198 and 243 wards).
  DataMeet's maps are CC BY-SA 2.5 India, also share-alike.

## Conventions

- **Amounts** are whole rupees (integers). Never lakhs, never crore. Older
  BBMP sources print lakhs; they are converted on the way in.
- **Dates** are ISO `YYYY-MM-DD`. Parse with `format="%Y-%m-%d"`. Never use a
  day-first parser: it swaps day and month without warning.
- **Blank = not known.** An empty cell means we have no value. It never
  means zero, "no" or "did not happen".
- **yes/no** columns hold the words `yes` and `no`.
- **Coordinates** are WGS84. Separate `lat` and `lon` columns; WKT outlines
  are longitude first.
- **Text** is UTF-8. Ward and AC names come in English and Kannada.
- **Lists inside a cell** are separated by ` | `.
- **Row order:** by key (`ac_no`, `ward_key`, `work_key`), then by date.
- **Big files** are split into `_part01`, `_part02` ... so no file is over
  10 MB. Read all parts.

## Read this first

Plain notes on the traps in this data.

- **Which date to filter on.** For money, use `08_bills.rtgs_date` (the day
  BBMP paid). For when a work happened, use `07_work_timeline` events
  (`work_order`, `start`, `completion`). A bill can be paid years after the work.
- **Paid is not completed.** `status = paid` means bills were paid and no
  completion record was found. It does not mean the work is unfinished.
- **Repair period is not construction.** `status = guarantee` means the work
  is finished and its defect liability period (DLP) is still running. The
  contractor must repair defects. It is not work in progress.
- **Join on `work_key`, not `job_number`.** One job number can be two works.
  See [Works and job numbers](#works-and-job-numbers).
- **Ward money is an estimate, split by area** (11 Dec 2026). Most bills name an
  old ward. Old wards don't line up with today's wards, so each work's money is
  split between 2025 wards by area: `06_work_wards.attributed_rs`. A ward's
  total is the sum of `attributed_rs`. `paid_rs_full` is the whole work, for
  context only. Never add it to a ward total.
- **Every rupee lands once** ([`14_allocation`](#14_allocation)): in a ward,
  with a city-wide office, or nowhere we can use. The three add up to N12.
- **No tender link is not "no tender".** A blank `tender_number` means we
  have not linked one yet.
- **Low confidence links are candidates.** `tender_link_confidence = low`
  means the KPPP winner differs from the contractor. Show it only as possible.
- **Upcoming tender wards are inferred** from the tender's place list. Say so.
- **No bidder counts.** KPPP lists the winner only. Never claim
  single-bidder or low competition from this data.
- **Lateness is not shown.** Completion certificates do not say whether a
  delay penalty was levied. Durations are arithmetic only.
- **`special` is not a place.** Bills with ward scheme `special` belong to a
  BBMP department (CE Lakes, CE Major Roads ...). Those works have no ward.
- **AI reads can be wrong.** Check `review_status` on every row. No row is
  human-reviewed yet.
- **Document amounts can cover a package.** A work order or agreement can
  name the value of a whole package, not this one work.

## How the files join

```text
"──<" = one to many.  ">──" = many to one.  "──o" = zero or one.  Join key in brackets.

CORPORATION ──┐ (corporation)
              ├──< WARD ─────────────── WARD_BOUNDARY   (ward_key, one to one)
AC ───────────┘ (ac_no)
 │                  ├──< OLD_WARD_OVERLAP               (ward_key)
 │                  ├──< UPCOMING_TENDER                (ward_key)
 │                  └──< WORK_WARD >── WORK             (ward_key, work_key)
 └──< COVERAGE  (ac_no)                  ├──< BILL               (work_key)
                                         ├──< WORK_EVENT         (work_key)
                                         ├──< DOCUMENT           (work_key)
                                         ├──< FUNDING_ORIGIN     (work_key)
                                         ├──< ROAD_SEGMENT       (work_key)
                                         └──o KPPP_TENDER        (tender_number)
```

{table(["From", "To", "Join key", "Notes"], [
    ("Corporation", "AC", "`02_wards.corporation` + `ac_no`", "Not a strict tree: 5 ACs span two corporations (`01_acs.corporation` lists both)"),
    ("AC", "Ward", "`ac_no`", "Each 2025 ward is in one AC"),
    ("Ward", "Boundary", "`ward_key`", "One to one"),
    ("Ward", "Old ward", "`ward_key` ↔ `old_scheme` + `old_ward_no`", "By area overlap, never by name"),
    ("Ward", "Work", "`06_work_wards` (`ward_key`, `work_key`)", "Many to many. Money: `attributed_rs`"),
    ("Old ward", "2025 ward", "`15_ward_crosswalk` (`hist_ward_id`, `current_ward_id`)", "Weights add to 1 per old ward"),
    ("Work", "Bill (payment)", "`work_key`", "Twin job numbers split by `ward_scheme_on_bill`"),
    ("Work", "Contractor", "`19_contractor_works` (`work_key`, `contractor_id`)", "Group by number, never by name. One `main_contractor = yes` per work"),
    ("Work", "Timeline, documents, funding", "`work_key`", ""),
    ("Work", "Road segment", "`work_key`", "Only works with a Road History sheet"),
    ("Work", "KPPP tender", "`05_works.tender_number` = KPPP `tenderNumber`", "Tender file not in this folder. `method` + `confidence` on every link"),
    ("Ward", "Upcoming tender", "`ward_key`", "Blank for corporation rows"),
])}

## Shared concepts

### Corporations
Greater Bengaluru Authority (GBA) split the city into five corporations in
2025: **Central, East, North, South, West**. `bbmp` in tender data means the
old single corporation, before the split. B-SMILE (Bengaluru Smart
Infrastructure Limited) is a GBA company, not a corporation.

### Assembly constituencies (ACs)
28 ACs, from the OpenCity 369-ward map. Each ward lies in one AC. Most ACs
lie in one corporation; five span two (153, 154, 155, 171, 174). Used in
[`01_acs`](#01_acs), `ac_no` in [`02_wards`](#02_wards), [`06_work_wards`](#06_work_wards),
[`12_upcoming_tenders`](#12_upcoming_tenders), [`13_coverage`](#13_coverage).

### Wards and ward schemes
A ward number means nothing without its **ward scheme**: the map it belongs to.

{table(["Scheme", "Wards", "Map", "Where it appears"], [
    ("198", "198", "DataMeet, 2012 map of the 198-ward BBMP", "Older bills (`old_ward_scheme`, `ward_scheme_on_bill`)"),
    ("243", "243", "DataMeet, 2022 delimitation", "Bills"),
    ("225", "225", "OpenCity, BBMP Final Wards Map 2023", "Bills"),
    ("369", "369", "OpenCity, GBA 2025", "`ward_key` everywhere. The site's wards"),
    ("special", "—", "None: a BBMP department, not a place", "Bills"),
])}

- **`ward_key`** = corporation + ward number (`central-1`). Ward numbers repeat
  across corporations, so `ward_no` alone is not unique.
- **Old to new: by area overlap, never by name.** [`15_ward_crosswalk`](#15_ward_crosswalk)
  gives the share of each old ward inside each 2025 ward (exact polygons,
  version xw-v2; method below and in `data/crosswalk/METHOD.md`). [`04_old_ward_overlap`](#04_old_ward_overlap)
  is the older 25 m grid version, kept for the older site. Name matching placed
  only about half the wards and hid splits.
- Tender ward numbers (KPPP `placesJson`) carry no scheme. The scheme is
  inferred from other place names in the same tender.

### Old wards to 2025 wards: how the crosswalk is made
From `data/crosswalk/METHOD.md`. Code: `ped/crosswalk.py`; money: `ped/allocation.py`.

{XW_METHOD}

### Works and job numbers
- **`job_number`** = old ward – financial year – serial (`149-23-000001`).
- The ward part repeats across schemes, so **one job number can be two works**
  (`149-23-000001` is Kaveripura on the 243 map and Varthuru on the 198 map).
  Such works get **`work_key` = `job~scheme`** (`001-23-000001~198`) and a
  `key_warning`.
- The IFMS `work_order_number` (`WO-000084`) is a counter, not the work order.
  The real number is in `07_work_timeline` (`event = work_order`, `note`).
- `tender_number` (`BBMP/2022-23/OW/WORK_INDENT51940`) is the tender
  portal's number. It joins the tender file. The BBMP notification number
  (`BBMP/EE/BD/Tend-09/2022-23`) does not.
- **Two portals.** BBMP tenders up to 2022-23 are from the old **eProc**
  portal. From 2023-24 on they are from **KPPP**.
- **Key = body + financial year + indent.** Never the indent alone.
  - Form: `BBMP / 2018-19 / OW / WORK_INDENT35196 / CALL-2`. The
    department code (`OW`, `RD`, `EL`, `BD`) is missing in the earliest
    years. The call part is optional.
  - Each issuing body (BBMP, BWSSB, BDA …) has its own count.
  - BBMP's count restarted at 1 on KPPP in 2023-24. Indent 1335 is one
    tender in 2010-11 and a different one in 2023-24.
  - `CALL-n` is a re-issued tender with the same indent.

## Datasets
""")

for r in PKG["resources"]:
    stem = FILE_OF[r["name"]]
    srcs = ", ".join(SRC[s]["title"] for s in r["x_sources"]) or "Built from the other files"
    pk = r["schema"].get("primaryKey")
    P(f"""### {stem}

- **Download:** {files(r)}
- **{r['x_row']}**
- **Rows in this build:** {len(DATA[r['name']]):,}
- **Data as of:** {r['x_data_as_of']}
- **Source:** {srcs}
- **Derives from:** {', '.join(r['x_derived_from']) or '—'}
- **review_status:** {r['x_review_status']}
- **Key:** {', '.join(f'`{k}`' for k in pk) if pk else 'none (several rows per work)'}
{''.join(f'- {n}' + chr(10) for n in r.get('x_notes', []))}
{table(["Column", "Type", "Description"], [(f"`{f['name']}`", ftype(f), fdesc(f)) for f in r['schema']['fields']])}
""")

P(f"""## Derived fields

How each computed column is made. Population is **not** used: there are no
per-resident figures.

{table(["Field", "Formula", "Inputs"], [
    ("`05_works.paid_rs`", "Sum of `gross_rs` of paid bills", "`08_bills`"),
    ("`05_works.sector`", "The sector with the most bill money, read from each bill's own description. Never the work-order title. Hand fixes in `data/lists/sector_overrides.csv`", "Bill descriptions, payee, paying office"),
    ("`05_works.status`", "`guarantee` if a repair period ends today or later; else `finished` if a completion date exists; else `paid`", "`completion_date`, `dlp_end_date`"),
    ("`05_works.dlp_end_date` (`calculated`)", "Completion date + repair period in the agreement", "Completion certificate, agreement"),
    ("`06_work_wards.attributed_rs`", "Work's paid amount, split by each bill's financial year, × `allocation_weight`, rounded so the parts add back exactly (`ped/allocation.py`)", "`08_bills`, `15_ward_crosswalk`"),
    ("`06_work_wards.primary_ward_attribution`", "`yes` when the ward holds more than half of the old ward", "`15_ward_crosswalk`"),
    ("`15_ward_crosswalk.hist_overlap_pct`", "Area of old ward ∩ 2025 ward ÷ area of old ward × 100, exact polygons in UTM 43N", "Ward maps"),
    ("`15_ward_crosswalk.mean_width_m`", "2 × area ÷ perimeter of the shared area, metres", "Ward maps"),
    ("`15_ward_crosswalk.allocation_weight`", "Area share; 0 if under 10 m wide, and the old ward's other in-city pieces scaled up pro rata (see the crosswalk method)", "`hist_overlap_pct`, `mean_width_m`"),
    ("`04_old_ward_overlap.pct_*`", "Older method: area on a 25 m grid. Kept for the older site only", "Ward maps"),
    ("`05_works.owned_by_ac`", "ACs of the wards that hold more than half of the work's old ward", "`06_work_wards`, `02_wards`"),
    ("`05_works.location_level`", "`segment` if at least one stretch has `draw_on_map = yes`, else `ward`", "`09_road_segments`"),
    ("`09_road_segments.length_ratio`", "Straight-line length ÷ printed length", "Coordinates, printed length"),
    ("`09_road_segments.draw_on_map`", "Ratio 0.30–1.20, inside Bengaluru, within 300 m of the work's wards", "As named"),
    ("`05_works.has_full_story`", "All five links: tender, start record, paid bill, completion date, repair-period end", "`05_works.has_*`"),
    ("`18_contractors.contractor_number`", "Six-digit number before the payee's name on the bills of the work's main contractor (`ped/contractors.py`)", "`08_bills.payee`, `05_works.contractor`"),
    ("`07_work_timeline` durations", "End date − start date, end day counted. Never compared with time allowed", "Event dates"),
])}

## Controlled vocabularies

### review_status
{table(["Value", "Meaning"], list(PKG['x_vocabularies']['review_status'].items()))}

### Sectors
Six sectors on the site: `roads`, `drains`, `streetlights`, `water`, `parks`,
`lakes`. Footpaths sit inside roads. One sector per work, from its own bills
(see [Derived fields](#derived-fields)). The older finer `category` is not
included: it is unverified and can disagree with the sector.

### Work status
{table(["Value", "Meaning"], [("paid", "Bills paid; no completion record found"), ("finished", "Completion recorded"), ("guarantee", "Finished; repair period (DLP) still running")])}

### Timeline events
`sanction`, `tender`, `award`, `work_order`, `agreement`, `start`, `completion`,
`dlp_from`, `dlp_to`, `bill`.

### Bill types
{', '.join(f'`{b}`' for b in bill_types)}.

### Budget heads
As printed on the bills. "Plain" is our wording, where written.

{table(["Code", "As printed", "Plain"], [(c, re.sub(r"^\s*P?\d+\s*", "", h).strip(), pl) for c, h, pl in head_rows])}

### Who asked for the work
Groups for the source named on a sanction order (`11_funding_and_origin.who_asked`):
{', '.join(f'`{w}`' for w in who)}.

### Document slots
The slot code starts every BBMP file name.

{table(["Slot", "Document"], SLOTS)}

### Tender stages (KPPP status)
{', '.join(PKG['x_vocabularies']['kppp_tender_status'])}. `12_upcoming_tenders`
holds **Awarded** only. Upcoming tender sectors: {', '.join(f'`{s}`' for s in tender_sectors)}.

## Known gaps

- **Bills end 31 Dec 2026.** Jobs first paid in Aug-Oct 2026 are not in (see Data as of).
- **Not every rupee has a ward.** `special`-scheme works (city-wide offices)
  have no row in `06_work_wards`. Part of some 2010-map wards lies outside the
  2025 outline; that money is "unallocated" in `14_allocation`. Both count in
  city totals only (`NUMBERS.md` N22a, N22b).
- **Area is not location.** `attributed_rs` is a guess by area. A work may sit
  in just one part of its old ward.
- **The 10 m rule can exclude real land.** Overlaps under 10 m wide get no
  money; a truly shared narrow strip loses its share to the old ward's other
  pieces (see the crosswalk method).
- **Road lines are stretches, not roads.** Road History sheets print short,
  disconnected stretches. They rarely join into whole named roads. Most works
  have no line at all (`location_level = ward`); a missing line never hides
  a work.
- **Street names do not match maps.** Sheet street names rarely match
  OpenStreetMap names. `check_on_osm_street` tests position, not name.
- **Tender links are partial.** {fact('N6'):,} of {fact('N2'):,} road jobs link to a KPPP tender (NUMBERS.md N6).
  Other sectors are thinner.
- **Documents are missing for some works.** {fact('N4x'):,} of {fact('N2'):,} road jobs have no document at all
  (NUMBERS.md N4x). That means we hold none, not that none exists.
- **Some wards rest on estimates only.** Where no old ward lies mostly in a
  2025 ward, its primary ward attribution is ₹0. All of its money is additional
  estimated expenditure from old wards that lie mostly in other wards.
- **Streetlights are thin.** Most are yearly maintenance packages with no document list.
- **Awarded works cover roads, parks and lakes only.**
- **Measurement books and quality reports** are classified but not read.
- **No human review yet.** Every AI-read row is `AI read, ...`.
- **Document links** point to accounts.bbmp.gov.in. Some may not open.

## Not in this folder

Internal working files. They feed the files above. Not public-ready.

{table(["File", "What it is"], [
    ("`data/lists/road_job_list_v1.csv`", "Frozen road job list v1 (NUMBERS.md N2). Never edit; a new payments file makes v2"),
    ("`data/lists/sector_job_list_v1.csv`", "One primary sector per job, 2023–26 (N9)"),
    ("`data/lists/extracted/*.csv`", "Raw AI reads, one file per document type"),
    ("`data/raw/MANIFEST.csv`", "Source files with SHA-256 (files not in git)"),
    ("`data/boundaries/`", "The four ward maps and the overlap table"),
    ("`pipeline/`", "Extraction runs and their outputs"),
])}

## Refresh

From `public-expenditure`, in this order:

1. New source files → re-run `python3 pipeline/data_manifest.py`.
2. Rebuild the site data (`build_site.py` and the other `build_*.py`).
3. `python3 pipeline/build_processed.py` → `data/processed/`.
4. `python3 pipeline/build_data_md.py` → this file. It stops if the files and
   `NUMBERS.md` disagree.
5. `python3 pipeline/check_numbers.py`.
6. Commit, then tag `data-YYYY-MM-DD`. Push from GitHub Desktop.

Never commit `job_codes.parquet` or any file with contractor phones or emails.
""")

(D / "DATA.md").write_text("\n".join(parts))
print(f"wrote data/DATA.md: {len(PKG['resources'])} datasets, "
      f"{sum(len(r['schema']['fields']) for r in PKG['resources'])} columns")
