# Public Expenditure Dashboard (PED), Bengaluru

Where is Bengaluru's public money going? Ward level information for better
participatory planning of Bengaluru: public works tenders and bills, the
contractors, and the documents behind them.

**Live:** https://public-expenditure-blr.vercel.app (files in `web/`)

**Older site:** https://public-expenditure.vercel.app (ward-first): switched off 12 Dec 2026; code kept until the FAQs move

## Why this exists

Bengaluru publishes public-works data across several portals. Nothing links a
tender, a payment, a contractor and a place into one view. A resident cannot
ask "what was spent in my ward?" and get an answer.

Start with a **ward** or a question. See which works were paid for, who was
paid, whether completion is recorded, and which works were awarded recently.
Open a work for its bills, documents and timeline.

## From payments to documents

BBMP and city-corporation works, FY 2023 to 2026. The road list is built from
bills paid to 31 Jul 2026. Every figure here is from
[`NUMBERS.md`](docs/NUMBERS.md), the only source for quoted numbers.

| Number | What it counts |
|---:|---|
| 4,581 | Job numbers in the payments file, FY 2023–26, all work types |
| **2,133** | **Road jobs.** Frozen list v1, 28 Oct 2026 |
| 1,993 | Road jobs where we have at least one document, from any source |
| 140 | Road jobs where we have no document at all |
| 735 | Road jobs linked to a KPPP tender (34% of 2,133) |

- **Road jobs: 2,133.** Road only 654, Mixed road package 1,479.
  [The full list, with the reason for each call](data/lists/road_job_list_v1.csv).
  - Mixed stays in: a job that also has drains or lights is still road work.
  - "Road" as an address ("drains at 5th Main Road") is not road work.
  - This list is frozen. A new payments file makes a v2; v1 is never edited.
- **Tenders and payments are separate records.** Tender value is the estimate,
  not the contract amount. 735 of the 2,133 road jobs link to a tender.
  A job with no link is unknown, not a job without a tender.
- **"No document" means we have none.** It does not mean none exists.
- **The road map draws only works with a readable Road History sheet.** A
  mapped work that is not on the road list is tagged.
  [All mapped works, with their status](data/lists/mapped_works.csv).
- Road jobs with no line on the map are shown at ward level instead.

## What has been read from the documents

Road jobs, of 2,133, with at least one document of that type read. A job can
be in several rows, so the rows do not add up.

| Document | Road jobs read | What we take from it |
|---|---:|---|
| Work Order (`WO-7`) | 1,815 | Work-order number, contractor, tender number |
| Agreement (`WO-6`) | 1,684 | Agreed contract value, tender number |
| Completion Certificate (`WB-CC`) | 938 | Completion date, final cost, saving or excess |
| Road History (`WB-RH`) | 798 | Segment coordinates, street id, defect liability dates, sanctioned amount |
| Estimate or sanction (`WO-1`, `WO-2`) | 569 | Estimate or sanctioned amount, date, approving authority, budget head |

- **Road History is the core of the road map.** It gives segment coordinates,
  the street id and the defect liability dates.
- **Work orders and agreements are the tender key.**

## The road key

A BBMP Road History sheet prints the Street ID **twice**. The two mean
different things:

| Where | What it holds |
|---|---|
| Page 1 header | **Every street in the ward**, up to 25. Ward context only. |
| Section 3, Contractor Details | **One** street. The road this work was on. |

The road id is read from `Segment_No` (`103/S-W0316/S12667`) and cross-checked
against section 3. The id is accepted only when both agree.

**A work is not on one road.** Many touch several. So road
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
   points must match the length. A segment that fails is dropped.

## Honest limits

- **Straight lines.** BBMP records a start and an end point, not a path. A
  curved road draws as a chord.
- **Geometry gives a stretch, not a whole road.** BBMP records short,
  disconnected pieces.
- **Most road jobs have no line.** Only jobs with a readable Road History are
  drawn. Recent years have almost no documents yet.
- **Tender links are partial.** 735 of 2,133. Many documents print
  BBMP's own notification number, which does not match the tender records.
- **Agreed and final values are read from scans.** They are accepted only
  inside a plausible band against the sanctioned amount.
- Ward numbers change between BBMP ward schemes. The number shown is the one
  printed on the source document.

## Not published

Contractor PAN cards, GST certificates and trade licences (upload slots
`WO-11`, `WO-12`, `WO-13`), and the same papers, Aadhaar cards and
cancelled cheques uploaded under any other slot (`ped/privacy.py`). A PAN card carries a photograph and a date of
birth. BBMP published them; that is not a reason for this project to.
Contractor name and BBMP registration number are kept. The Road History sheet
prints them.

## Running locally

No build step. Any static server works:

```bash
python3 -m http.server 4173   # then open http://localhost:4173/older-site/
```

The live site: `cd web && python3 -m http.server 4174`, then http://localhost:4174

## Contributing

See [`docs/contributing.md`](docs/contributing.md): setup, the build command, checks and the rules.

## Files

```
web/                    the live site (public-expenditure-blr); web/fill_ours.py fills it
web/wiki/               the team wiki, at /wiki on the live site; not linked from it
index.html  site/       the older ward-first site (public-expenditure)
api/                    the older site's Ask function (the live one is web/api/ask.mjs)
data/site/              BUILT: the older site reads it, web/ is filled from it; never edit by hand
data/lists/             frozen lists (road job list v1) and hand-made overrides
data/corrections/       hand fixes to model reads
data/processed/         CSV release of the data (not served)
build_*.py              the site build; python3 -m ped.build runs it all
ped/                    shared code: paths, data rules, privacy, checks, Gemini calls
pipeline/               how the PDFs are read; see pipeline/README.md
explainers/             explainer pages and their source PDFs
tests/                  pytest
docs/                   contributing.md, the engineering plan, design notes
NUMBERS.md              the only source of figures quoted outside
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
