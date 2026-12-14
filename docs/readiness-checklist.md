# PED: contributor readiness checklist

Status at 12 Dec 2026; updated 14 Dec 2026, twice (see "Changes since 12 Dec"). Replaces the "done" marks in `docs/engineering-plan.md`
as the measure of readiness.

**Goal:** a new contributor can work safely without the project lead at their
side. **Not the goal:** a perfect codebase. No refactors, no new technology,
no new features come from this list.

A tick counts only when its acceptance test was **run and passed**. A script,
test or document that exists is not a tick.

| Mark | Means |
|---|---|
| PASS | Acceptance test run on 12 Dec 2026 and passed |
| PARTLY | Works, with a gap named in the row |
| FAIL | Acceptance test run and failed |
| NOT SHOWN | No one has run the acceptance test |

How it was checked (12 Dec 2026, on the history before the 14 Dec cleanup):
- A fresh `git clone` of `main` into a throwaway folder, with no
  `PED_DATA_DIR`, then `python3 -m ped.build --sample`.
- `python3 -m ped.checks.privacy_scan web` on that clean copy.
- Code reads for the 27 Nov audit defects; counts read from `data/site/work/*.json`.
- The test audit of the same day (`everything-else/test-audit-2026-12-12.md`),
  which broke the code on purpose to see what the tests catch.

## Changes since 12 Dec

Commit IDs written before 14 Dec belong to the old history (now the private `public-expenditure-blr-old`).

| Date | What changed | Rows |
|---|---|---|
| 14 Dec | Privacy scan opens our own Excel downloads (`web/work-xlsx/`) and scans every cell; any other Excel file is still blocked. 4 new tests. The trial page for 107-23-000012 removed | P3, M1 |
| 14 Dec | A fresh clone builds the sample site with every check passing (`ped.build --sample`, exit 0) | P2, R1, R3, M2 |
| 14 Dec | `docs/contributing.md` brought up to date (repo address, branches and pull requests, hand fixes, the area split, who commits built files). New `docs/contributing-gis.md` for GIS contributors | 2-4, R7, M4 |
| 14 Dec | Top folder tidied: the older site in `older-site/`, the 15 build scripts in `ped/build/`, notes in `docs/`. Golden build identical; 258 tests pass | — |
| 14 Dec | Every file in every past version scanned (38,293 file versions). 1,481 contractor identity-paper names, 1 GST number and 1 mobile number blanked from the whole history; all 301 commits kept. Published as a new repo, `public-expenditure-blr`; the old one is private as `public-expenditure-blr-old`, to be deleted | R5, T8 |
| 14 Dec | Code check fixed (two unused imports). GitHub checks green on `main` and `staging` | P10, M1 |
| 14 Dec | "Protect main" rule active on GitHub; the project lead can bypass it | P10, M3 |
| 14 Dec | `staging` branch with its own preview address on Vercel, behind Vercel sign-in; shareable links for people outside Vercel | — |

---

## 1. The old ticks, reassessed

From "What P0 and P1 did" and "P2: next" in `docs/engineering-plan.md`.

| # | Old claim | Acceptance test | Result | Evidence |
|---|---|---|---|---|
| P1 | One paths file (`ped/config.py`) | A fresh clone builds with no personal paths | PASS | The fresh clone got through site, map, promises, live site and index |
| P2 | Fresh clone builds | Fresh clone, `ped.build --sample`, exit 0 | PASS (14 Dec) | Fresh clone (14 Dec), no `PED_DATA_DIR`: every step and check passed. Was FAIL on 12 Dec (P3) |
| P3 | Privacy scan blocks private data | Scan passes on `main` and fails on a planted phone or PAN | PASS (14 Dec) | 0 findings on the repo and on `web/`; planted cases caught (`test_privacy_scan.py`, 12 tests). Was failing on two Excel downloads; now our own downloads are opened and scanned cell by cell. Still scans served files only, not every tracked file (R5) |
| P4 | Map and diagram libraries pinned | Every CDN tag on the live site has an integrity hash | PASS | 1 CDN tag in `web/`, with integrity |
| P5 | Gemini models pinned; reads record `model` and `prompt_sha` | Every model call goes through one wrapper that records both | **PARTLY** | Pinned in `ped/models.py`, no "-latest". 3 scripts call the model outside the wrapper: `extract_template.py`, `extract_testset.py`, `origin_reread/run_origin_reread.py`. Older outputs carry no model name |
| P6 | README numbers match `NUMBERS.md` | A check fails when they differ | NOT SHOWN | `check_numbers.py` is not in CI or in `pytest` |
| P7 | Same tools for everyone (`pyproject.toml`, `.python-version`) | Clean venv from `requirements-dev.txt` runs the tests | NOT SHOWN | The fresh-clone run used an existing Python 3.13, not a clean venv |
| P8 | Data rules in `ped/rules.py`, with tests | Breaking a rule makes a test fail | **PARTLY** | Breaking dedupe in `rules.py` fails a test. Removing the dedupe call from the build, or from `build_processed.py`, fails nothing (test audit E5, E7) |
| P9 | Refactor check (golden build) | Fails when the site changes; cannot pass by accident | **PARTLY** | Catches changes. **Skips with exit 0** when the data folder is missing. Not in CI |
| P10 | GitHub checks on every push | Checks run, pass on `main`, and a red check blocks a merge | PASS (14 Dec) | Green on `main` and `staging` after the code-check fix. The "Protect main" rule is active: others need passing checks; the project lead can bypass |
| P11 | Live site moved into `web/` | One push deploys the live site from `web/` | PASS | Live since 5 Dec; `new-ped` archived 12 Dec |
| P12 | Meaning check | A planted error fails the check | **PARTLY** | 13 planted errors caught (`test_site_meaning.py`). One duplicated bill (₹10 lakh) passes (test audit E9c) |
| 2-1 | One build command, `ped.build` | One command builds both sites and runs checks | PASS | Ran it on the fresh clone |
| 2-4 | Contributor guide: "a new engineer rebuilds the site from the guide alone" | Someone other than the author follows `docs/contributing.md` on a clean machine | NOT SHOWN | Guide updated 14 Dec, and our own fresh-clone build now passes (P2). Still needs someone other than the author to follow it on a clean machine |
| 2-5 | Small fixes | — | NOT SHOWN | Not re-checked one by one. Low risk |

---

## 2. The ten readiness items

| # | Item | Today | Acceptance test (what "done" means) | Group |
|---|---|---|---|---|
| R1 | Frontend work on clean sample data | **PARTLY.** `data/sample/` (5 ACs, 70 wards, contacts and private papers removed, `tests/test_sample.py`). The sample build passes (14 Dec). Not yet shown: a contributor changing a page and seeing it | A contributor with no `PED_DATA_DIR` builds the sample, opens the live site locally, changes a page, and sees it. The serve command is in `docs/contributing.md` | 1 |
| R2 | Versioned data contract, pipeline → frontend | **Not in place.** `web/fill_ours.py` reads `data/site/*.json` by habit. The meaning check holds a list of required fields; no schema, no version number | `data/site/meta.json` carries a `schema_version`. A written schema for `meta`, `work`, `ward`. CI fails when a build breaks it | 2 |
| R3 | Rebuild on a fresh machine | **PARTLY.** Sample build passes on a fresh clone (P2). Not yet in CI; not yet tried with a clean venv | Clean clone, new venv, `pip install -r requirements-dev.txt`, `ped.build --sample`: exit 0. Run in CI on every push so it stays true. Full-data rebuild: `data_manifest.py --verify` passes on a second Mac | 1 (sample), 2 (full data) |
| R4 | Every 27 Nov audit defect checked, with a regression test | **3 of 8 fixed with tests.** Table in section 3 | Each defect is fixed with a test that fails on the old code, or has an owner and an issue | 1 (live-site ones), 2 (rest) |
| R5 | Privacy scan over every tracked file | **PARTLY.** One full scan of every tracked file and every past version on 14 Dec; history cleaned and republished. The scan that runs on every push still covers only what each site serves | A CI step scans every file `git ls-files` lists; each allowed exception is written down. Git history scanned once (done 14 Dec) | 1 (CI step) |
| R6 | End-to-end integration test | **Not in place.** Tests check that layers agree, not that inputs are right (test audit F5) | Made-up bills and tenders go through the real build to a ward total with known answers (test audit "Improvement 1") | 2 |
| R7 | Generated files kept out of source control | **Not in place.** `data/site/` (64 MB) and `web/data/` (50 MB) are committed on each rebuild. `.git` is 138 MB. 14 Dec: both contributor guides now say these are built, and only the project lead commits them | Short term: a written list of generated folders that no one edits by hand. Long term: the deploy builds them, or they ship as a release file | 1 (the list), 2 (the move) |
| R8 | Extraction: same input gives no new calls; model and prompt recorded | **PARTLY.** Runs resume through `state.json`; models pinned; 3 scripts call the model without recording `prompt_sha` (P5) | A re-run on finished input makes 0 model calls (test). Every saved read carries `model` and `prompt_sha`. Prompts in their own files | 2 |
| R9 | Scheduling, logging, monitoring | **None.** Every run is by hand. No `logging` in `ped/` or `pipeline/` | Weekly tender refresh runs on a schedule and leaves a run record. Later: alerts on failure | 2 (tender refresh), 3 (the rest) |
| R10 | CODEOWNERS and written architecture boundaries | **Not in place.** No `CODEOWNERS`. Module ownership is a table in `CONTEXT.md` | `CODEOWNERS` covers `NUMBERS.md`, `CONTEXT.md`, `PRINCIPLES.md`, `ped/privacy.py`, `ped/rules.py`, `ped/allocation.py`, `ped/crosswalk.py`, `web/vercel.json`. `main` requires the `checks` job and one review. One page states the layers and who may change what | 1 |

---

## 3. The 27 Nov architecture audit: each defect

Source: "PED Data Architecture" audit, 27 Nov 2026 (wiki `/wiki/architecture`).

| # | Defect | Status, 12 Dec 2026 | Test | Group |
|---|---|---|---|---|
| D1 | "Human-reviewed" never true (exact string match) | **Fixed.** `ped/corrections.is_hand()` uses "starts with human". 5 of 4,246 works show a human-reviewed event | `test_corrections.py`, `test_evidence.py` | Done |
| D2 | Consultant's (DPR) completion certificate accepted as the road's | **Fixed.** `ped/evidence.py` skips consultant papers | `test_evidence.py:14`, `:42` | Done |
| D3 | Review gate holds nothing (its folder is missing) | **Open.** `meta.json` `held_back_by_review` = 0. Never used | None | 2: make it real or remove it |
| D4 | "Start is before finish" shown as a check that no code runs | **Open.** Label still at `build_site.py:759`; no check found | None | **1**: the site claims a check it does not run (Principle I5) |
| D5 | Completion hand fixes do not reach the work page | **Fixed.** `corrections.fix_completion_rows()` runs in the build | `test_corrections.py:11` | Done |
| D6 | The two-pass re-read overwrites "who asked" hand fixes | **Open.** Re-read runs after the fixes (`build_site.py:528–545`). 2 of 4 fixes are covered by it. Today the re-read agrees with the fixes, so the site is right by luck | None | 2 |
| D7 | Several tenders joined by "\|" shown as one link | **Open, on the live site.** 30 works; 8 marked "high". N6 (735) counts 25 of them (test audit F3) | Connector wording only (`test_mcp.py:161`) | **1**: needs Mridhula's rule first |
| D8 | Bills join on job number, not job + office family | **Open.** Documented in `CONTEXT.md`; code raises a warning only | None | 2 |

---

## 4. Remaining work in three groups

### Group 1: must be done before onboarding contributors

| # | Work | Done when | Who decides | Status, 14 Dec |
|---|---|---|---|---|
| M1 | Make the checks pass on `main` (the two trial Excel files) | `privacy_scan web` exits 0 on `main`; the GitHub run is green | Mridhula: allow these timeline downloads, or stop committing them | **Done** (14 Dec): green on GitHub |
| M2 | Fresh machine, sample data (R1, R3) | A clean clone builds the sample (exit 0), in CI on every push; `contributing.md` has the local serve command | — | **Half done.** Fresh clone builds; serve command in the guide. Not yet in CI |
| M3 | Guard `main` (R10) | Branch protection requires `checks` and one review; `CODEOWNERS` committed | Mridhula sets it on GitHub | **Mostly done.** Rule active on `main`. Not yet: `CODEOWNERS`; confirm the one-review setting |
| M4 | One page of boundaries (R7 short term, R10) | It lists the layers, the generated folders no one edits by hand, and the `data/site` → `web/` hand-off | — | **Partly.** The guides name the built folders. No single boundaries page yet |
| M5 | Privacy scan of every tracked file (R5) | CI step passes on `main`; exceptions listed | — | **Half done.** One-off full scan and history cleanup done (14 Dec). CI step not yet |
| M6 | The two audit defects that show on the live site (D4, D7) | D4: label removed or check added. D7: a written rule for several possible tenders, then a test | Mridhula: site wording and the N6 rule | Not started; waits for your rules |

### Group 2: for the incoming technical maintainer

| # | Work | Source |
|---|---|---|
| T1 | Versioned `data/site` contract with a schema check in CI | R2 |
| T2 | End-to-end test, bills → ward total; unit tests for the tender-link rule | R6; test audit Improvements 1 and 2 |
| T3 | Audit defects D3, D6, D8; dedupe rule for re-pulled bills (needs a decision); dedupe copy in `build_processed.py` | Section 3; test audit F1, F7 |
| T4 | Extraction: every read records `model` and `prompt_sha`; prompts in files; re-run makes no new calls | R8 |
| T5 | Golden build fails, not skips, when data is missing; check for `build_processed.py` | P9; test audit F8 |
| T6 | Move generated files out of git | R7 |
| T7 | Weekly tender refresh on a schedule, with a run record | R9 (the only freshness promise that needs one) |
| T8 | Full-data rebuild on a second machine; one privacy scan of git history | R3, R5. History scan done 14 Dec; second-machine rebuild not yet |
| T9 | Put `check_numbers.py` in CI where it can run without the full data | P6 |

### Group 3: future engineering improvements

- Logging, monitoring and alerts beyond the tender refresh.
- Batch model calls; cost from the bill, not an estimate.
- A database or API in place of static JSON.
- Folder tidy-up move 3 (paused); the reads loader (5 Dec review, card 6).
- Dependency alerts.
- Remove the older site's code once the FAQs move.

---

## 5. Stopping point for this hardening exercise

**Stop when M1 to M6 are done.** At that point:
- a fresh clone builds the sample site, and CI proves it on every push;
- `main` is protected, its checks are green, and owners are named;
- no private data sits in any tracked file;
- the live site claims no check it does not run.

Everything in Group 2 then goes to the incoming maintainer as issues, with
this file as the brief. Group 3 waits for a need. No new hardening work starts
until M1 to M6 are done.
