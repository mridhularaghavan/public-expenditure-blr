# Contributing to PED

How to set up, build, check and change this project. Read
`docs/engineering-plan.md` first for what the project is and where it stands.

## What you are working on
- **PED (Public Expenditure Dashboard)** follows public money for BBMP and
  city-corporation works in Bengaluru: payments, contractors, tenders and the
  documents that prove a work was done.
- **One site deploys from this repo, branch `main`** (the older site was switched off on 12 Dec 2026):

| Site | Files | Note |
|---|---|---|
| https://public-expenditure-blr.vercel.app | `web/` | The live site, shared with everyone. Team wiki at `/wiki` (`web/wiki/`), not linked |
| https://public-expenditure.vercel.app | `older-site/` | The older ward-first site. Switched off; code kept until the FAQs move |

## 1. Set up (once)

```bash
git clone https://github.com/mridhularaghavan/public-expenditure-blr.git
cd public-expenditure-blr
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt   # build packages + pytest + ruff, pinned
```

- Python **3.13** (`.python-version`).
- `requirements.txt` pins the versions that built the site. Change a version
  only together with a passing build check (section 5).

**No source data yet? Start with the sample.** `data/sample/` holds a cleaned
cut of the three source files for 5 assembly constituencies (70 wards). It is
in git, with phones, e-mails and private papers removed. Build both sites on it:

```bash
.venv/bin/python -m ped.build --sample
```

It builds in a temporary copy of the repo and prints where; your `data/site/`
and `web/` are not touched. Checks of the city-wide figures (`NUMBERS.md`) are
skipped there. Details: `data/sample/README.md`.

**Source data.** The full build reads three files that are not in git:
`data/payments_live.parquet`, `data/tenders.parquet`,
`data/tenders_2026-11-01.parquet`. Ask the project lead for access. Then:

```bash
export PED_DATA_DIR=/path/to/the/folder/that/holds/data   # see ped/config.py
.venv/bin/python pipeline/data_manifest.py --verify --site  # checks each file by SHA-256
```

- These files hold contractor phone numbers and e-mails. **Never commit
  them, never share them outside the team, never upload them anywhere public.**

## 2. Look at the sites locally

```bash
python3 -m http.server 4173          # older site (off online; still opens here): http://localhost:4173/older-site/
cd web && python3 -m http.server 4174   # live site: http://localhost:4174
```

No build step for the pages themselves: they read the JSON files in `data/site/` and `web/work/`.

## 3. Build both sites

```bash
.venv/bin/python -m ped.build --as-of 2026-11-27   # use the "built" date in data/site/meta.json
```

- One command: checks the source files, builds `data/site/`, fills `web/`,
  then runs every check. It stops at the first failure and never commits.
- **The date matters.** A repair period counts as running when it ends on or
  after "today". Build as of the last build date to change only what you meant
  to. Build as of today only when a refresh is the point.
- `--check-only` runs the checks without building.

## 4. Where things are

| Folder or file | What |
|---|---|
| `ped/` | Shared Python: `config.py` (paths), `rules.py` (data rules), `privacy.py` (what never gets published), `models.py` (pinned Gemini models), `extract/` (Gemini calls), `checks/`, `build/` |
| `ped/build/` | The site build: `build_site.py` writes `data/site/`; the other `build_*.py`; `python3 -m ped.build` runs them in order |
| `web/fill_ours.py` | Fills the live site from `data/site/` |
| `pipeline/` | Extraction runs (Gemini reads of BBMP documents), exports, data checks |
| `data/site/` | **Generated.** The site's data. Never edit by hand |
| `data/lists/` | Frozen lists (road job list v1) and hand-made overrides |
| `data/corrections/*.json` | Hand fixes to model reads. Edit these, never the generated output |
| `explainers/` | Explainer pages (Markdown) and their source PDFs |
| `NUMBERS.md` | The only source of figures quoted outside |
| `tests/` | Tests; `pytest` runs them |
| `docs/` | This guide, the plan, the proposed folder structure |

A tidier layout is proposed in `docs/folder-structure.md`.

## 5. Checks

| Check | Command | Needs source data? |
|---|---|---|
| Tests | `.venv/bin/pytest` | No |
| Code check | `.venv/bin/ruff check .` | No |
| Privacy scan | `.venv/bin/python -m ped.checks.privacy_scan` and `... privacy_scan web` | No |
| Meaning check | `.venv/bin/python -m ped.checks.site_summary --against HEAD` | No |
| Numbers | `.venv/bin/python pipeline/check_numbers.py` | Yes |
| Refactor check | `.venv/bin/python -m ped.checks.golden_build` | Yes |

- `python -m ped.build` runs all of them except the refactor check.
- **GitHub runs** the privacy scans, the meaning check, the tests and the code
  check on every push. A failure shows as a red cross on the commit.
- **Meaning check:** fails when the numbers do not add up (city total, ward
  totals, missing work pages). It also reports what moved since the last
  commit: read the report before you commit a rebuild.
- **Refactor check:** only for changes meant to alter nothing (moving or
  renaming code). It must say "identical".

## 6. Making a change

Make a short branch for each piece of work and open a pull request. GitHub
runs the checks and Vercel makes a preview link. The project lead reviews and
merges. Never push to `main`. GIS work: also read `docs/contributing-gis.md`.

**Every change:**
1. Change the code.
2. Add or update a test when you change a rule or a check.
3. Rebuild if the change affects the site (`python -m ped.build --as-of …`).
4. Read the meaning-check report. Is every change one you meant?
5. Commit your code with a message that says what changed and how you
   checked it. Do not commit rebuilt `data/site/` or `web/data/`: the project
   lead rebuilds and commits those, so pull requests do not clash.

**Ask the project lead first before you change:**
- any wording, label, note or number on either site;
- a section, page, tab or feature;
- a figure in `NUMBERS.md`, or a rule in `CONTEXT.md`;
- what counts as private (`ped/privacy.py`).

## 7. Rules that are never broken

| Rule | Where it lives |
|---|---|
| Quote figures only from `NUMBERS.md`, by ID. Run `pipeline/check_numbers.py` first | `NUMBERS.md` |
| Never publish contractor PAN, GST certificates, trade or contractor licences, Aadhaar, cheques (slots WO-11, WO-12, WO-13, or the same papers under any slot) | `ped/privacy.py` |
| Never commit source workbooks, `*.parquet`, `job_codes`, keys or `.env` files | `.gitignore`, privacy scan |
| Hand fixes go in `data/corrections/*.json`, never in generated output | `ped/corrections.py` |
| The road job list v1 (2,133 jobs) is frozen. A new payments file makes v2 | `data/lists/` |
| All amounts are whole rupees | `ped/rules.py` |
| Dates are ISO `YYYY-MM-DD`; never parse day-first | `ped/rules.py` |
| A work's money is split between 2025 wards by the share of its old ward's area in each; overlaps under 10 m wide get none | `ped/allocation.py`, `ped/crosswalk.py` |
| A fuzzy or inferred link is never shown as a fact; it carries a method and a confidence | `CONTEXT.md` |
| A missing tender link means unknown, not "no tender" | `CONTEXT.md` |

`CONTEXT.md` holds the project's decisions and findings in full. Read its
"Extraction rules learned the hard way" before you touch `pipeline/`.

## 8. Reading documents with Gemini (extraction runs)

- **Key:** each person uses their own Gemini key, in `pipeline/.env.docs`
  (`GEMINI_API_KEY=…`) or the `GEMINI_API_KEY` environment variable. Both are
  git-ignored. Never paste a key into code, a commit or a chat.
- **Models are pinned** in `ped/models.py`. `GEMINI_MODEL=<id>` overrides for
  one run.
- **Use the shared call:** `ped.extract.gemini.ask_json(pages, prompt, client=…)`.
  It retries, stamps the read and returns one record. Save
  `**models.last_stamp()` with each record, so every read says which model
  and prompt made it.
- **Start a new run** by copying a run script that already uses `ask_json`,
  e.g. `pipeline/cc_dlp/run_cc_dlp.py`. Runs are resumable and keep a state
  file; `LIMIT=20` does a short test run first.
- **Cost and time:** do a short test run, look at the records, then the full
  run. Large runs go on the other Mac; send them through git in
  `pipeline/<run>/`.
- `pipeline/wo_register/` is a finished run kept as a record. Do not copy it.

## 9. Questions
Ask the project lead. If something in this guide is wrong or missing, fix it
in the same commit as the change that showed it.
