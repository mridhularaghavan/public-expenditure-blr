# PED fact sheet: the numbers we quote

**This is the one place for quoted numbers.** The wiki, the site and any
note to people outside must use these figures and these words.

- Checked by `python3 pipeline/check_numbers.py` (run from `ped-map`).
  It recounts every number from its source file and stops if one has moved.
- **A number here never changes silently.** It changes only when its source
  data changes, and then it gets a dated line in the change log below.
- Last checked: **10 Nov 2026**. All numbers recounted.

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
| N7 | **218** | Road tenders awarded 1 Apr – 29 Oct 2026. Issuer BBMP, a city corporation or GBA; works; road or footpath topic | `data/tenders_2026-10-29.parquet` (KPPP copy, 29 Oct) |
| N7a | 177 | Of N7, tenders whose time allowed was read from the tender files (all awarded from 29 Apr) | `pipeline/nit_period_awarded/tender_periods.json` |

- The site's "awarded" count uses 29 Apr – 29 Oct (6 months), so it shows
  177 road tenders. N7 starts on 1 Apr. Say which window you mean.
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

## Drains, streetlights and water: documents and tender links

From the 8 Nov run on the other Mac (`pipeline/sectors_next/`). The base for
each sector is its primary-sector jobs in N9 (drains 605, streetlights 408,
water 372). Only jobs with a document list could be read.
A document counts when it was read and its type is not "other".
A job can be in several document rows, so **the rows do not add up**.

| ID | Number | What it counts | Base |
|---|---:|---|---|
| N10a | 426 | Drains jobs with a document list | of 605 (N9c) |
| N10b | 79 | Streetlights jobs with a document list | of 408 (N9i) |
| N10c | 129 | Water jobs with a document list | of 372 (N9d) |
| N10d | 390 | Drains jobs with a Work Order letter read (WO-7) | of 605 |
| N10e | 379 | Drains jobs with an Agreement read (WO-6) | of 605 |
| N10f | 219 | Drains jobs with a tender notice read (WO-9) | of 605 |
| N10g | 376 | Drains jobs with a sanction read (WO-2) | of 605 |
| N10h | 261 | Drains jobs with a completion document read (WB-CC) | of 605 |
| N10i | 79 | Streetlights jobs with a Work Order letter read (WO-7) | of 408 |
| N10j | 78 | Streetlights jobs with an Agreement read (WO-6) | of 408 |
| N10k | 40 | Streetlights jobs with a tender notice read (WO-9) | of 408 |
| N10l | 79 | Streetlights jobs with a sanction read (WO-2) | of 408 |
| N10m | 76 | Streetlights jobs with a completion document read (WB-CC) | of 408 |
| N10n | 129 | Water jobs with a Work Order letter read (WO-7) | of 372 |
| N10o | 128 | Water jobs with an Agreement read (WO-6) | of 372 |
| N10p | 93 | Water jobs with a tender notice read (WO-9) | of 372 |
| N10q | 126 | Water jobs with a sanction read (WO-2) | of 372 |
| N10r | 108 | Water jobs with a completion document read (WB-CC) | of 372 |
| N10s | 222 | Drains jobs linked to a KPPP tender | of 605 |
| N10t | 36 | Streetlights jobs linked to a KPPP tender | of 408 |
| N10u | 77 | Water jobs linked to a KPPP tender | of 372 |

- Tender links here use a looser contractor-name check than parks and lakes
  (`pipeline/sectors_next/link_tenders.py`). A job with no link is unknown,
  not "no tender".
- Streetlights is thin: most of its jobs are yearly maintenance packages with no document list.
- Amounts read from these documents can be off by 10x or 1,000x (lakhs). Check against the bills.
- The site shows 362 streetlights works, not 408: 46 of these jobs are listed
  as parks or lakes on the older category list the site uses for those sectors. Each job shows once.

## Budget speech promises 2026-27 vs tenders

The five city corporations' budget speeches (English part), read by Gemini,
matched to KPPP tenders Nov 2025 – 29 Oct 2026, plus works tenders published
29 Oct – 8 Nov 2026 (`match_new_tenders.py`). Works promises only.
Source: `pipeline/budget_promises/review_all.csv` (built 10 Nov 2026 by
`review_all.py`). Verdicts by rule or by Claude; **not human-reviewed**.
Internal only until reviewed. One repeated promise is left out of every row.

| ID | Number | What it counts | Base |
|---|---:|---|---|
| N11 | 369 | Works promises in the five speeches | Central 83, East 72, North 66, South 71, West 77 |
| N11a | 16 | Tendered: the named work | of 369 |
| N11b | 51 | Tendered: the same kind of work | of 369 |
| N11c | 20 | Tendered: part of a programme | of 369 |
| N11d | 50 | Tendered before the speech only | of 369 |
| N11e | 8 | Early step only (consultancy or study) | of 369 |
| N11f | 6 | Tendered, then recalled | of 369 |
| N11g | 14 | Possible match inside a package; to check | of 369 |
| N11h | 126 | No tender found | of 369 |
| N11i | 41 | Not a tender item (staff, training, grants, land) | of 369 |
| N11j | 37 | Too broad to match | of 369 |
| N11k | 155 | Promises whose verdict Claude set by hand | of 369 |
| N11l | 165 | Promises with a tender of some kind (N11a–g) | of 369 |
| N11m | 21 | Of N11l, tendered by GBA, B-SMILE or BBMP, not the corporation | of 165 |
| N11n | 3,283 | Rs crore promised, tendered before the speech only | promise amounts as printed |
| N11o | 812 | Rs crore promised, tendered then recalled | same |
| N11p | 1,055 | Rs crore promised, no tender found | same |
| N11q | 307 | Park-maintenance tenders by the five corporations, published 1 Apr – 29 Oct 2026, now RECALLED (published 9 Jun – 16 Jul) | `data/tenders_2026-10-29.parquet` |

- **"No tender found" is not proof of no tender.** Work can sit inside a
  broad ward package, or predate the data (Nov 2025).
- Rupee figures add amounts as each speech prints them. A promise without a
  printed amount adds nothing.
- N11q: title says maintenance and park or horticulture. The data shows when
  each was published, not when it was recalled.

## Money story on the start page: payment categories, budget heads, who signed

Added 10 Nov 2026. Base: every work on the public site, six sectors (roads,
drains, water, streetlights, lakes, parks), bills to 31 Jul 2026. Built by
`build_site.py` into `data/site/meta.json` `story`. Not the 2,133 road base.

| ID | Number | What it counts | Base |
|---|---:|---|---|
| N12 | 8,626 | Rs crore gross paid in bills, all works on the public site (six sectors), bills to 31 Jul 2026 | `data/site/meta.json` |
| N12a | 4,267 | Works on the public site (a job number plus its paying office), six sectors | same |
| N12b | 2,271 | Rs crore paid under payment category “GOKN - Ward” (345 works) | of N12 |
| N12c | 1,102 | Rs crore paid under payment category “Corp_GOK Fund” (284 works) | of N12 |
| N12d | 1,003 | Rs crore paid under payment category “GOK-Commissioner Discretionary Category” (177 works) | of N12 |
| N12e | 822 | Rs crore paid under payment category “Amrutha Nagrothana” (200 works) | of N12 |
| N12f | 670 | Rs crore paid under payment category “Corp_Corporation Fund” (1,234 works) | of N12 |
| N12g | 288 | Rs crore paid under payment category “GBA_GOK CC Discretionary Category” (62 works) | of N12 |
| N12h | 2,470 | Rs crore paid under payment categories outside the top six (2,920 works) | of N12 |
| N12i | 59 | Payment categories printed on the bills of N12a | of N12a |
| N12j | 4,288 | Rs crore paid from budget head P3877 (333 works). Counted bill by bill, so heads add up to N12 | of N12 |
| N12k | 1,367 | Rs crore paid from budget head P3879 (90 works). Counted bill by bill, so heads add up to N12 | of N12 |
| N12l | 561 | Rs crore paid from budget head P3726 (1,874 works). Counted bill by bill, so heads add up to N12 | of N12 |
| N12m | 331 | Rs crore paid from budget head P3867 (26 works). Counted bill by bill, so heads add up to N12 | of N12 |
| N12n | 284 | Rs crore paid from budget head P2902 (64 works). Counted bill by bill, so heads add up to N12 | of N12 |
| N12o | 228 | Rs crore paid from budget head P3803 (93 works). Counted bill by bill, so heads add up to N12 | of N12 |
| N12p | 1,569 | Rs crore paid from budget heads outside the top six (1,787 works). Counted bill by bill, so heads add up to N12 | of N12 |
| N12q | 71 | Budget heads printed on the bills of N12a | of N12a |

- Counted bill by bill. A work paid from two heads splits across them, so
  N12b–h and N12j–p each add up to N12 (the checker asserts it).
- Category and head names are as BBMP prints them on the bill.

| ID | Number | What it counts | Base |
|---|---:|---|---|
| N14 | 1,617 | Works with their own sanction order read. Roads: WO-1/WO-2 checked as this job's work. Other sectors: WO-2 | of N12a |
| N14a | 513 | Works whose most senior sanction signer is: Commissioner | of N14 |
| N14b | 405 | Works whose most senior sanction signer is: Executive Engineer | of N14 |
| N14c | 269 | Works whose most senior sanction signer is: Chief Engineer | of N14 |
| N14d | 105 | Works whose most senior sanction signer is: Chief Commissioner | of N14 |
| N14e | 84 | Works whose most senior sanction signer is: Council or Standing Committee | of N14 |
| N14f | 82 | Works whose most senior sanction signer is: Not printed, or not readable | of N14 |
| N14g | 75 | Works whose most senior sanction signer is: State government | of N14 |
| N14h | 69 | Works whose most senior sanction signer is: Administrator | of N14 |
| N14i | 15 | Works whose most senior sanction signer is: Superintending Engineer | of N14 |

- The signer is the title printed on the order, read by a model, grouped by
  a fixed word list (English and Kannada) in `build_site.py` `SIGNERS`. A
  work with several orders counts under its most senior signer. Not
  human-reviewed.
- No elected council since Sep 2020. Some Standing Committee orders say the
  administrator used the committee's powers.

## B-SMILE tenders

B-SMILE = Bengaluru Smart Infrastructure Limited, a company under GBA for big
projects. Its tenders are **not** in N7 or the awarded lists: the issuer
filter there does not match its name.

| ID | Number | What it counts | Base |
|---|---:|---|---|
| N13 | 74 | Tenders by Bengaluru Smart Infrastructure Limited (B-SMILE) on KPPP, published 5 Jul 2025 – 28 Oct 2026 | `data/tenders_2026-10-29.parquet` |
| N13a | 3 | Of N13, status Awarded | of N13 |
| N13b | 17 | Of N13, status Recalled | of N13 |


## How to quote

- Always give the base: "989 **of 2,133** road jobs", not "989 jobs".
- Use the "what it counts" words exactly.
- If you need a number that is not here, ask for it to be added first.

## Change log

| Date | Change | Why |
|---|---|---|
| 10 Nov 2026 | N11b 50→51, N11c 19→20, N11d 51→50, N11g 15→14, N11k 153→155, N11n 3,291→3,283. Matched 143 tenders published 29 Oct – 8 Nov (1 Nov mirror + KPPP pull). North lake maintenance: before-speech-only → programme (6 tenders, 3 Nov). Central high-rise pedestrian crossings: possible → same kind (named in a 2 Nov tender). Ulsoor note set by hand | New tenders since the 29 Oct copy |
| 10 Nov 2026 | Added N12–N12q (money by payment category and budget head, all site works), N13–N13b (B-SMILE tenders), N14–N14i (who signed the sanction). Budget-head totals now counted bill by bill; the old work-level head table credited a work's full amount to every head | Start page becomes the money story
| 10 Nov 2026 | Added N11–N11q: budget speech promises 2026-27 vs tenders (`pipeline/budget_promises/`). Not human-reviewed | New wiki page, Budget promises |
| 8 Nov 2026 | Added N10a–N10u: drains, streetlights and water documents read and tender links (`pipeline/sectors_next/`, other Mac). Same document rule as that run | The three sectors are now on the public ward pages |
| 8 Nov 2026 | N7 214 → 218, N7a 175 → 177. Source data unchanged; the sector rule changed. The KPPP topic "Park & Garden" no longer makes a tender a park or blocks "road"; only "park", "open gym", "playground" or "children's equipment" in the text does (`run_awarded.py`) | The topic fired on place names ("Sommanna garden", "Javarayaiah Garden"), hiding road packages under Parks |
| 8 Nov 2026 | Added N9a–N9n: all 4,581 jobs by sector (`sector_job_list_v1.csv`). N1, N2 unchanged | Plan extraction for sectors beyond roads |
| 2 Nov 2026 | Fact sheet created. 18 numbers fixed. 1,118 and 1,759/1,035 retired | Numbers had been quoted under similar names with different meanings |
