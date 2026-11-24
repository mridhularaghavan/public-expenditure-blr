# Payments 1 Aug – 31 Oct 2026: road jobs, key documents

## Status (24 Nov 2026)
- **Cutoff stays 31 Oct 2026** (Mridhula, 24 Nov 2026). October is full except
  1–7 Oct (3 payments). Label: "payments to 31 Oct 2026, as pulled 16 Nov".
  Re-pull later from the laptop to catch late-posted bills.
- **Demo sectors only: Roads, Parks, Lakes** (Mridhula, 24 Nov 2026).
  Other sectors are not read.
- **Phase A done (main Mac).** Payments pulled 16 Nov. Sectors and park/lake
  file lists added 24 Nov. File list: `targets.json`.
- **Phase B built (24 Nov).** `run_aug_oct26.py`. Tested here on 4 files
  (road WO-9 and WO-7, park WO-2, lake WO-7): all read, under $0.01.
  They are in `state.json` and are skipped.
- `bills_aug_oct26.csv` = all 1,879 bills, with sector, road status and a
  match to bills before August (`match_to_old_bills`).
- Phase C (merge into `data/lists/extracted/`) comes after Phase B.
- Nothing here feeds the site. `CONTEXT.md` still says past works end on
  31 Jul 2026. That rule needs Mridhula's OK before this data is used.

## Phase B steps (other Mac, from the `ped-map` folder)
1. Run all files. Downloads, reads, deletes each file. Resumable.
   ```bash
   caffeinate -i python3 pipeline/pay_aug_oct26/run_aug_oct26.py run 2>&1 | tee pipeline/pay_aug_oct26/run.log
   ```
2. Commit `pipeline/pay_aug_oct26/state.json` and `run.log`, and push.
   (The CSV is made on the main Mac: `run_aug_oct26.py export`.
   `*.csv` is git-ignored.)
- Cost: about $2–5 on Gemini (flash-lite). Time: a few hours.
- If it stops, run step 1 again. Finished files are skipped.
- "server blocked us": BBMP is refusing requests. Wait an hour, run again.
- Stopping early is fine: do step 2 anyway. Unread files show `not_run`.

## Files to read (`targets.json`, 24 Nov)
| Sector | Jobs | Files |
|---|---:|---:|
| Roads (Road + Mixed) | 613 | 1,886 |
| Parks, trees and landscaping | 65 | 240 |
| Lakes and water bodies | 46 | 169 |
| **Total** | **724** | **2,295** |

| Slot | Files | Read for |
|---|---:|---|
| WO-9 tender documents | 804 | all three |
| WO-6 agreement | 553 | all three |
| WO-7 work order | 553 | all three |
| WB-CC completion certificate | 163 | all three |
| WB-RH road history | 134 | roads only |
| WO-2 admin sanction | 88 | parks and lakes only |

- Road and park/lake slots follow the earlier runs (`bills_gap`, `wo9_scan`,
  `parks_lakes`), with the same prompts. Park and lake reads add `asset_name`.
- Road files fell from 1,935 (16 Nov) to 1,886: the 17 Nov run read 49 of them.
- These are working counts for this run. They are not `NUMBERS.md` figures.

## How a job gets its sector
- Jobs on the frozen v1 list keep their v1 category
  (`out/road_job_list/job_categories_v1.csv`).
- New jobs: the v1 category rules unchanged (`build_job_categories.py`), on
  this page's bill descriptions only. `sector_method` ends `_aug_oct26`.
- All 1,676 jobs: Roads 613, out of scope (FY) 417, Drains 160,
  Streetlights 158, Buildings 108, **Parks 65**, **Lakes 46**, others 109.

## Source
- Public IFMS citizen page: https://accounts.bbmp.gov.in/vssWB/ (no login).
- Filtered by **RTGS (payment) date**, 1 Aug – 31 Oct 2026.
- Kept: job number, name of work, contractor **name**, BR and RTGS numbers
  and dates, gross, deduction, nett.
- Dropped: the contractor phone that the grid prints under the name. The
  bill-detail call (it returns phone and email) is never used.
- Names of WO-11/12/13 files (PAN, GST, licence) are not stored. They can
  carry a PAN number.

## Phase A result (16 Nov, roads only)
| Step | Count |
|---|---:|
| Payment rows (= bills) | 1,879 |
| Job numbers | 1,676 |
| Out of scope (FY part not 23–26) | 417 |
| Road + Mixed jobs | 613 (139 on v1, 474 new) |
| Road bills listed | 691 |
| File entries on those bills | 13,854 |
| **Files to read (`targets.json`)** | **1,935** across 546 jobs |

| Slot | Files |
|---|---:|
| WO-9 tender documents | 681 |
| WO-6 agreement | 489 |
| WO-7 work order | 488 |
| WB-CC completion certificate | 143 |
| WB-RH road history | 134 |

These are working counts for this run. They are not `NUMBERS.md` figures.

## How a job is called road
- Jobs on the frozen v1 list keep their v1 status.
- New jobs use the **v1 rules unchanged** (`out/road_job_list/build_road_job_list.py`),
  on this page's bill descriptions only. No work-order title and no budget line
  here, so new jobs are `confidence = low`.
- `road_jobs_aug_oct26.json` covers Aug–Oct jobs only. It is **not** the v2 list.
  v1 (2,133) is not edited.

## What is dropped before download
- WO-11/12/13 (never read or published), other slots, placeholders
  (NA, Not App., ಖಾಲಿ, Blank, LETTER).
- The same file repeated on a job's several bills.
- Files already read by an earlier run (by file name: every `pipeline/*/state.json`,
  the WO-7 log and the extracted CSVs).
- WB-RH on a job whose Road History is already read. RH reads are keyed `job__N`,
  not by file name, so this skip is per job.
- Copies with a different name are caught later by SHA-256 in Phase B.

## Files
| File | What |
|---|---|
| `build_targets.py` | Phase A. `payments`, `classify`, `files`, `targets`, or `all`. Main Mac only. |
| `payments_aug_oct26.json` | One row per payment. |
| `road_jobs_aug_oct26.json` | One row per job: status, method, confidence, reason, source (v1 / new). |
| `bill_files.json` | Each road bill's file list, as the page gives it. |
| `targets.json` | Files for Phase B, with job, slot, URL and job status. |
| `summary.json` | Counts and drop reasons. |
| `state.json` | Phase B reads, one entry per file. Source for the two files below. |
| `merge_aug_oct26.py` | Old CSVs (`data/lists/extracted/`) + Aug–Oct reads → `merged_to_oct26.xlsx`. Does not touch `data/lists/extracted/`. |

## Phase B result (24 Nov 2026, this Mac)
- 2,292 of 2,295 files done: 1,906 read, 386 duplicates, 3 errors. ~$0.88, ~70 min.
- The CSV and xlsx are git-ignored. Rebuild them on any Mac, from `ped-map`:
  ```bash
  .venv/bin/python pipeline/pay_aug_oct26/run_aug_oct26.py export
  .venv/bin/python pipeline/pay_aug_oct26/merge_aug_oct26.py
  ```

## Known limits
- One job number can be two works (`key_warning`). The page gives no office,
  so the office-family key cannot be applied here.
- 1–7 Oct 2026 shows only 3 payments. Not checked: holiday or missing data.
- New-job calls are rule-based on short text. "Road side drains" reads as Mixed.
