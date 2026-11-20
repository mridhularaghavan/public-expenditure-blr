# Bengaluru Road Histories

Pick a road. See every public work done on it: what was spent, by whom, when,
and the documents behind it.

**Live:** https://public-expenditure.vercel.app

## Why this exists

Bengaluru publishes road-works data across several portals. Nothing links a
tender, a payment, a contractor and a location into one view. A resident
cannot ask "what happened on my road?" and get an answer.

The answer is a **road**, not a work order. That is the whole design.

## From tender to map

BBMP and city-corporation works, FY 2022-23 to 2025-26. Bills paid to
31 Jul 2026. Values in ₹ crore.

| FY | All tenders issued | Road tenders | Road jobs paid | Have a document list | On the map |
|---|---:|---:|---:|---:|---:|
| 2022-23 | 6,510 (2,656) | 1,790 (965) | 1,031 (4,390) | 886 | 684 |
| 2023-24 | 3,270 (3,799) | 828 (2,478) | 559 (895) | 41 | 52 |
| 2024-25 | 4,636 (6,109) | 1,475 (1,819) | 424 (502) | 36 | 0 |
| 2025-26 | 3,632 (6,659) | 1,219 (2,188) | 94 (192) | 23 | 0 |
| **Total** | **18,048 (19,224)** | **5,312 (7,450)** | **2,133 (6,060)** | **1,001** | **737** |

- **Road jobs paid: 2,133, ₹6,060 crore.** We sorted all 4,581 paid jobs
  (₹9,356 crore) into road or not, one status each.
  [The full list, with the reason for each call](data/lists/road_job_list_v1.csv).
  Road 654, Mixed road package 1,479, Non-road 2,114, Unclear 334.
  - Mixed stays in: a job that also has drains or lights is still road work.
  - "Road" as an address ("drains at 5th Main Road") is not road work.
  - This list is frozen. A new payments file makes a v2; v1 is never edited.
- **Tenders and payments are separate records.** Tender value is the estimate,
  not the contract amount. Only **255 of the 2,133 road jobs** link to a
  tender (179 at high confidence). So the tender columns are context, not the
  top of the same funnel.
- **The document list is the ceiling.** 1,132 road jobs have no document list
  in BBMP's job-code export, so nothing can be read for them.
- **The map shows 847 works. 737 of them are road jobs.** The other 110 have
  a line on a road but are not on the road list: 61 non-road (mostly drains),
  44 not on the list, 5 unclear. The site tags each one.
  [All 847, with their status](data/lists/mapped_works.csv).
- Road jobs with no line on the map are shown at ward level instead.

## What has been read from the documents

Counts are road jobs on the 2,133 list.

| Document | Jobs with the file | Jobs read | What we take from it |
|---|---:|---:|---|
| Road History (`WB-RH`) | 853 | 802 | Segment coordinates, street id, defect liability dates, sanctioned amount |
| Work Order (`WO-7`) | 1,000 | 999 | Work-order number, contractor, tender number. Links 255 jobs to a tender |
| Completion Certificate (`WB-CC`) | 891 | 33 | Completion date, final cost, saving or excess |
| Estimate (`WO-1`) | — | ~20 (pilot) | Estimate amount, any reason printed for the work |
| Sanction (`WO-2`) | — | 50 (pilot) | Sanctioned amount, date, approving authority, budget head |
| Agreement (`WO-6`) | — | 55 | Agreed contract value |

- **Road History is the core.** It gives 10,235 checked segments on 6,663 roads.
  For the 847 mapped works: defect liability dates on 832, street id on 820.
- **Work Orders are the tender key.** One in four read jobs links to a KPPP
  tender. An unlinked job is not a job without a tender.
- **Completion certificates, estimates, sanctions and agreements are pilots.**
  The full sanction run (995 jobs) is set up and not yet run.
- "Jobs read" can exceed "jobs with the file". Some files came from the bills
  export, not the job-code export.

## The road key

A BBMP Road History sheet prints the Street ID **twice**. The two mean
different things:

| Where | What it holds |
|---|---|
| Page 1 header | **Every street in the ward**, up to 25. Ward context only. |
| Section 3, Contractor Details | **One** street. The road this work was on. |

The road id is read from `Segment_No` (`103/S-W0316/S12667`) and cross-checked
against section 3. The id is accepted only when both agree.

**A work is not on one road.** Most touch several (716 of 847). So road
membership sits on the **segment**, never on the work. Where no sheet names a
stretch, the road id reads `GEO-nnnn` and the card says the road was found by
position alone.

## How the data was made

1. Document links read from BBMP's bill and job-code exports.
2. PDFs screened for 404 pages saved as `.pdf`, empty files, and placeholder
   uploads, including Kannada ones (`kali.pdf` is ಖಾಲಿ, "empty").
3. Pages rendered as images and read visually. Most have no text layer. One
   PDF can hold several Road History sheets; each is read separately.
4. Segments grouped into roads by their axis: sideways offset, gap along the
   road, and bearing.
5. **Every number is checked by arithmetic, not by asking a model.** A
   segment prints its length and both end points. The distance between the
   points must match the length. 333 segments failed and were dropped; 863
   more had unusable coordinates.

## Honest limits

- **Straight lines.** BBMP records a start and an end point, not a path. A
  curved road draws as a chord.
- **Geometry gives a stretch, not a whole road.** BBMP records short,
  disconnected pieces.
- **Most road jobs have no line.** Only jobs with a readable Road History are
  drawn. Recent years have almost no documents yet.
- **Tender links are thin.** 255 of 2,133. Most documents print BBMP's own
  notification number, which does not match the tender records.
- **Agreed and final values are read from scans.** They are accepted only
  inside a plausible band against the sanctioned amount.
- Ward numbers change between BBMP ward schemes. The number shown is the one
  printed on the source document.

## Not published

Contractor PAN cards, GST certificates and trade licences: 16,583 files, upload
slots `WO-11`, `WO-12`, `WO-13`. A PAN card carries a photograph and a date of
birth. BBMP published them; that is not a reason for this project to.
Contractor name and BBMP registration number are kept. The Road History sheet
prints them.

## Running locally

No build step. Any static server works:

```bash
python3 -m http.server 4173
```

Then open http://localhost:4173

## Files

```
index.html              the map
app.js                  map, filters, search, road view
discover.html           insights page, reads data/insights.json
design-tokens.css       the design system, single source of truth
styleguide.html         what the system is, and why
data/roads.json         roads, their segments and their works
data/ward_works.json    road jobs with no line, placed by ward
data/upcoming_tenders.json   road tenders not yet awarded ("Coming up")
data/contracts.json     agreed value against sanctioned value
data/lists/             the road-job list and the mapped-works list (CSV)
data/retired/           old builds, served to nobody
pipeline/               how the PDFs are read; see pipeline/README.md
build_*.py              turn pipeline output into the files in data/
```

## Data sources

- BBMP bill payments and job-code exports (IFMS)
- BBMP Road History sheets and other work documents, `accounts.bbmp.gov.in`
- Karnataka Public Procurement Portal (KPPP) tenders, via the
  `tendersir.pages.dev` mirror by Vivek Matthew

Built by Janaagraha.

## Data

This repo is private. The public site reads `data/site/` only.

| Folder | Holds |
|---|---|
| `data/raw/MANIFEST.csv` | One row per source file: source, date, rows, SHA-256. The files are not in git: they are over 10 MB and some carry contractor phones and emails. |
| `data/processed/` | One CSV per entity. Only what the public site shows, with a `review_status` column. |
| `data/boundaries/` | Ward maps (198, 225, 243, 369) and the old-to-new ward overlap. |
| `data/DATA.md`, `data/datapackage.json` | Data dictionary. |

- **Raw extraction is kept apart from public-ready output.** AI readings and
  pipeline outputs stay in `pipeline/` and `data/lists/`. Only records the site
  shows go into `data/processed/`.
- A review step before publication may come. Its reviewers and scope are not
  yet agreed. A record in this repo is not human-reviewed unless its
  `review_status` says so.
- Each data refresh is tagged by date, for example `data-2026-11-19`.
- Never commit `job_codes.parquet` or any file with contractor phones or emails.

## Sources and credits

- **Bills and payments:** [blr-municipal-accounts](https://github.com/Vonter/blr-municipal-accounts), by Vonter (Vivek Matthew). Source: BBMP IFMS and Works Bill portals.
- **Tenders:** [blr-tenders-bids](https://github.com/Vonter/blr-tenders-bids), by Vonter (Vivek Matthew), through [TenderSir](https://tendersir.bengawalk.com). Source: KPPP.
- **Budget speeches:** read from [GBA corporation budgets 2026-27](https://data.opencity.in/dataset/gba-corporation-budgets-2026-27), on OpenCity.
- This site contains information from these databases, made available under the [Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/).
