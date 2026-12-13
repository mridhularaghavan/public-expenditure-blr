# PED: engineering plan

Status at 5 Dec 2026. Read this first if you are joining the project.

**12 Dec 2026:** the "done" marks below were re-checked against acceptance
tests. Some failed. See `docs/readiness-checklist.md` for the current state.

## In one line
The project was safe to run on one Mac only. P0 and P1 made it safe to
share: one repo, privacy guarded, rules tested, checks on every push.
P2 makes it easy to work on.

## The two sites (one repo, `public-expenditure`, branch `main`)

| Site | Files | Who sees it |
|---|---|---|
| https://public-expenditure-blr.vercel.app | `web/` (Vercel root folder `web/`) | The live site, shared with everyone |
| https://public-expenditure.vercel.app | `index.html`, `site/`, `wiki/` at the top | The older ward-first site. Kept; its ideas may carry over |

- One push to `main` updates both. Vercel skips BLR when `web/` did not change.
- `web/vercel.json` and `web/.vercelignore` must stay. Without them the
  live site takes the root settings and work pages give 404.

## How the site is built

One command builds both sites and runs every check (about 1 minute):

```bash
python3 -m ped.build --as-of 2026-11-27   # same date as data/site/meta.json "built": changes only what you meant to
python3 -m ped.build                      # as of today
python3 -m ped.build --check-only         # checks only, no build
```

It stops at the first failure, never commits, and ends with the meaning-check
report. What it runs:

```
source data (outside git, PED_DATA_DIR)
   │  payments, tenders, job codes; extraction outputs
   ▼
build_site.py ─► build_map_index.py ─► build_promises.py
   │  writes data/site/ (4,246 work pages, 369 ward pages, meta.json)
   ▼
python3 web/fill_ours.py
   │  fills the live site's pages from data/site/
   ▼
commit and push  ─►  GitHub checks  ─►  Vercel deploys both sites
```

## What P0 and P1 did

| PR | What | Why it matters |
|---|---|---|
| 1 | One paths file, `ped/config.py` (`PED_DATA_DIR`) | Code no longer points at one person's folders |
| 2 | Fresh clone builds; `pipeline/data_manifest.py --verify --site` | Checks you have the right source files, by SHA-256 |
| — | Contractor identity papers removed from both sites | PAN, Aadhaar, cheques, GST copies, licences are never linked |
| 3 | Privacy scan, `python3 -m ped.checks.privacy_scan [folder]` | Blocks phones, PANs, ID-paper links, keys in what a site serves |
| 4 | Map and diagram libraries pinned with integrity hashes | A changed CDN file is refused by the browser |
| 5 | Gemini models pinned; new reads record `model` and `prompt_sha` | Two runs a month apart use the same model; reads are traceable |
| 6 | README numbers match `NUMBERS.md` | Quoted figures have one source |
| 7 | `pyproject.toml`, `requirements-dev.txt`, `.python-version` (3.13) | Everyone runs the same tools |
| 8 | Data rules in one file, `ped/rules.py`, with tests | The 50% ward rule, bill dedupe, ISO dates, coordinate check, JSON repair live once |
| 9 | Refactor check, `python3 -m ped.checks.golden_build` | For refactors only: proves a move changed no byte of the site |
| 10 | GitHub checks on every push; `requirements.txt` pinned to the versions that built the site | A mistake shows as a red cross on the commit |
| 11 | Live site moved from the `new-ped` repo into `web/` | One repo, one push, both sites checked |
| 12 | Meaning check, `python3 -m ped.checks.site_summary --against HEAD~1` | Hard checks (totals add up, no lost works) and a report of what moved |

## Checks that run on every push (GitHub)

| Check | Fails the run when |
|---|---|
| Privacy scan, both sites | A phone, PAN, GSTIN, key or ID-paper link is served |
| Meaning check | City total ≠ sum of works or ≠ N12; a ward total does not add up; a listed work has no page; a required field is missing |
| Tests (`pytest`) | A data rule or privacy rule breaks |
| Code check (`ruff check ped tests`) | A real code mistake in `ped/` or `tests/` |

- The meaning check also **reports, without failing**, what moved since the
  last push: city total, works gone or added, ward totals, link rates. Read
  it on the run's summary page.
- The refactor check does not run on GitHub; it needs the source data.

## Rules you must not break
- Quote numbers only from `NUMBERS.md`, by ID. Run `python3 pipeline/check_numbers.py` first.
- Never publish slots WO-11, WO-12, WO-13 (PAN, GST certificate, trade licence),
  nor the same papers under another slot. The rule is `ped/privacy.py`.
- Never commit `job_codes.parquet` or the source workbooks: they hold contractor phones and e-mails.
- Hand fixes to model reads go in the correction files (`*_corrections.json`), never in generated output.
- The road-job list v1 (2,133) is frozen. A new payments file makes v2.
- Site wording, numbers shown and new pages need the project lead's OK.

## P2: next

| Order | Step | Done when |
|---|---|---|
| 1 | **One build command**, `python3 -m ped.build`. DONE 5 Dec 2026 | A data refresh is one command |
| 2 | **Shared extraction library**. 5 Dec 2026: `ped/extract/gemini.py` (`ask_json`) serves 10 scripts (7 run scripts, `extract_cc`, `extract_sanction`, `tender_link`). `budget_promises` keeps its own calls (text prompts, cached replies) and now saves `prompt_sha`. `wo_register` is a finished run, left as it was. Next: the download-and-read loop, prompts and schemas in their own files | Each run script is thin; every new read carries `model` and `prompt_sha` |
| 3 | **Folder tidy-up** (`docs/folder-structure.md`). 5 Dec 2026: notes into `docs/`, corrections into `data/corrections/`; moving code into `ped/` paused | Refactor check identical after each move |
| 4 | **Contributor guide**, `docs/contributing.md`. DONE 5 Dec 2026 | A new engineer rebuilds the site from the guide alone |
| 5 | **Small fixes**. DONE 5 Dec 2026: lint findings, the promise reviewed twice, bill dedupe in `build_delivery.py`, one length rule, the template's JSON repair | — |

Later: logging and a record per run; schema for `data/site` files;
dependency alerts; scheduled tender refresh.

## Before more engineers join (decisions for the project lead)
- **Source data location.** Proposed: a restricted Google shared drive,
  synced to each laptop; `PED_DATA_DIR` points at it; `data_manifest.py --verify` checks it.
- **Git workflow.** Today: one person commits to `main`, no branches, no PRs.
  With more engineers: protected `main`, short branches, PRs, one maintainer
  merges, CODEOWNERS for `NUMBERS.md`, `CONTEXT.md`, `ped/privacy.py`, `ped/rules.py`.

## Setup (today)

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
export PED_DATA_DIR=/path/to/source/data     # the folder that holds data/*.parquet
.venv/bin/pytest                             # quick tests, no data needed
.venv/bin/python -m ped.checks.site_summary  # meaning check, no data needed
.venv/bin/python pipeline/data_manifest.py --verify --site   # needs the data
```
