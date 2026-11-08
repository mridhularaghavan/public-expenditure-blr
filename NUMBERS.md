# PED fact sheet: the numbers we quote

**This is the one place for quoted numbers.** The wiki, the site and any
note to people outside must use these figures and these words.

- Checked by `python3 pipeline/check_numbers.py` (run from `ped-map`).
  It recounts every number from its source file and stops if one has moved.
- **A number here never changes silently.** It changes only when its source
  data changes, and then it gets a dated line in the change log below.
- Last checked: **8 Nov 2026**. All 32 numbers recounted.

## Road jobs

| ID | Number | What it counts | Source |
|---|---:|---|---|
| N1 | **4,581** | Job numbers in the payments file, FY 2023–26, all work types | `out/road_job_list/job_categories_v1.csv` |
| N2 | **2,133** | **Road jobs.** Frozen list v1, 28 Oct 2026. N2a + N2b | `data/lists/road_job_list_v1.csv` |
| N2a | 654 | Road only | same |
| N2b | 1,479 | Mixed road package: road work plus drains, lights or buildings | same |

## Documents for the 2,133 road jobs

Two different questions. **Do not mix them.**

| ID | Number | What it counts | Quote outside? |
|---|---:|---|---|
| N4 | **1,171** | Road jobs where **we have at least one document**, from any source | **Yes** |
| N4x | **962** | Road jobs where **we have no document at all** | **Yes** |
| N3 | 1,001 | Road jobs with a document list in the job codes file (`job_codes`) | Internal only |
| N3x | 1,132 | Road jobs with no document list in `job_codes` | Internal only |

- N4 + N4x = 2,133. N3 + N3x = 2,133.
- N4 is larger than N3 by 170 jobs. They have no `job_codes` list, but we
  have a document from elsewhere: 156 a Road History PDF (separate source),
  14 a Work Order letter (Govindarajanagar test, 28 Oct).
- **"No document" means we have none.** It does not mean none exists.
- Retired, do not use: **1,118**. It was N3x minus the 14 letters, and it
  left out the 156 Road History PDFs.

## Work orders and tenders

| ID | Number | What it counts | Source |
|---|---:|---|---|
| N5 | **989** | Road jobs with an official work-order number, read from the Work Order letter (WO-7) | `out/wo_register/work_order_register.csv` |
| N5a | **1,591** | Distinct official work orders on those 989 jobs. One job can have several | same |
| N6 | **468** | Road jobs linked to a KPPP tender (22% of 2,133). WO-7, WO-6, WO-9 and text search | `data/lists/extracted/*.csv`, key columns |

- A work order is not a job. **Never add N5a to a count of jobs.**
- A road job with no tender link is **unknown**, not "no tender".
- Retired, do not use: **1,759 work orders on 1,035 jobs**. Built 20 Oct on
  the old 2,105 list. It counted jobs outside the road list.

## Documents read, by type

Road jobs, of 2,133, with at least one document of that type read by AI.
A job can be in several rows, so **the rows do not add up**.

| ID | Number | Document | Source |
|---|---:|---|---|
| N8a | 1,005 | Work Order letter (WO-7) | `data/lists/extracted/04_work_order_wo7.csv` |
| N8b | 984 | Agreement (WO-6) | `05_agreement_wo6.csv` |
| N8c | 848 | Completion Certificate | `02_completion_certificate.csv` |
| N8d | 791 | Road History sheet | `01_road_history.csv` |
| N8e | 569 | Estimate or administrative sanction (WO-1, WO-2) | `03_sanction.csv` |

- N8a (1,005 letters read) is not N5 (989 with a work-order number).
  16 letters were read but no number was found on them.

## Awarded road tenders (future works)

| ID | Number | What it counts | Source |
|---|---:|---|---|
| N7 | **214** | Road tenders awarded 1 Apr – 29 Oct 2026. Issuer BBMP, a city corporation or GBA; works; road or footpath topic | `data/tenders_2026-10-29.parquet` (KPPP copy, 29 Oct) |
| N7a | 175 | Of N7, tenders whose time allowed was read from the tender files (all awarded from 29 Apr) | `pipeline/nit_period_awarded/tender_periods.json` |

- The site's "awarded" count uses 29 Apr – 29 Oct (6 months), so it shows
  175 road tenders. N7 starts on 1 Apr. Say which window you mean.
- This is the one number expected to change: weekly, as new awards come in.
  Each refresh gets a change-log line.

## All 4,581 jobs by sector

One primary sector per job, of N1 = 4,581. The rows add up to 4,581.
Source: `data/lists/sector_job_list_v1.csv` (built 8 Nov 2026 by
`out/sector_job_list/build_sector_job_list.py`). Rule-based, not hand-checked.

| ID | Number | What it counts |
|---|---:|---|
| N9a | 2,133 | Roads and footpaths: the v1 road list (= N2) |
| N9b | 19 | Road work the v1 road list missed. **Not** in the 2,133 |
| N9c | 605 | Drains, storm-water drains and flood control |
| N9d | 372 | Water supply and borewells |
| N9e | 111 | Parks, trees and landscaping |
| N9f | 332 | Lakes and water bodies |
| N9g | 344 | Buildings and public facilities |
| N9h | 110 | Labour, vehicles and operations |
| N9i | 408 | Streetlights, electrical works and signs |
| N9j | 68 | Waste, sanitation and debris |
| N9k | 3 | Consultancy and surveys |
| N9l | 76 | Other or unclear |
| N9m | 1,848 | Jobs whose bills name more than one sector (any primary sector) |
| N9n | 33 | v1 road jobs whose road status rests on the work-order title only. Internal only |

- **N9b is not a road job.** The road denominator stays 2,133 until a v2 list.
- Primary sector = the sector with the most bill money, read from each
  bill's description. Never from the work-order title.

## How to quote

- Always give the base: "989 **of 2,133** road jobs", not "989 jobs".
- Use the "what it counts" words exactly.
- If you need a number that is not here, ask for it to be added first.

## Change log

| Date | Change | Why |
|---|---|---|
| 8 Nov 2026 | Added N9a–N9n: all 4,581 jobs by sector (`sector_job_list_v1.csv`). N1, N2 unchanged | Plan extraction for sectors beyond roads |
| 2 Nov 2026 | Fact sheet created. 18 numbers fixed. 1,118 and 1,759/1,035 retired | Numbers had been quoted under similar names with different meanings |
