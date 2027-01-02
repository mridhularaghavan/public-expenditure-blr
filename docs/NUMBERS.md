# PED fact sheet: the numbers we quote

**This is the one place for quoted numbers.** The wiki, the site and any
note to people outside must use these figures and these words.

- Checked by `python3 pipeline/check_numbers.py` (run from `public-expenditure`).
  It recounts every number from its source file and stops if one has moved.
- **A number here never changes silently.** It changes only when its source
  data changes, and then it gets a dated line in the change log below.
- Last checked: **2 Jan 2027**. All numbers recounted.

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
| N4 | **1,993** | Road jobs where **we have at least one document**, from any source | **Yes** |
| N4x | **140** | Road jobs where **we have no document at all** | **Yes** |
| N3 | 1,001 | Road jobs with a document list in the job codes file (`job_codes`) | Internal only |
| N3x | 1,132 | Road jobs with no document list in `job_codes` | Internal only |

- N4 + N4x = 2,133. N3 + N3x = 2,133.
- N4 is larger than N3 by 992 jobs. They have no `job_codes` list, but we
  have a document from elsewhere: 156 a Road History PDF (separate source),
  14 a Work Order letter (Govindarajanagar test, 28 Oct), and 822 a paper
  listed on their bills and read on 17 Nov (`pipeline/bills_gap/`).
- A file that is a byte copy of a file on another job counts for the first
  job only. Same rule as the earlier runs.
- **"No document" means we have none.** It does not mean none exists.
- Retired, do not use: **962** (N4x before 17 Nov) and **1,171** (N4 before 17 Nov).
- Retired, do not use: **1,118**. It was N3x minus the 14 letters, and it
  left out the 156 Road History PDFs.

## Work orders and tenders

| ID | Number | What it counts | Source |
|---|---:|---|---|
| N5 | **1,719** | Road jobs with an official work-order number, read from the Work Order letter (WO-7) | `out/wo_register/work_order_register.csv` + `pipeline/bills_gap/state.json` |
| N5a | **2,211** | Distinct official work orders on those 1,719 jobs. One job can have several | same |
| N6 | **738** | Road jobs linked to a KPPP tender (35% of 2,133). WO-7, WO-6, WO-9 and text search. Only the 2,133 v1 road jobs (since 17 Dec 2026; the new November road works are not in the base) | `data/lists/extracted/*.csv`, key columns |

- A work order is not a job. **Never add N5a to a count of jobs.**
- A road job with no tender link is **unknown**, not "no tender".
- Retired, do not use: **1,759 work orders on 1,035 jobs**. Built 20 Oct on
  the old 2,105 list. It counted jobs outside the road list.

## Documents read, by type

Road jobs, of 2,133, with at least one document of that type read by AI.
A job can be in several rows, so **the rows do not add up**.

| ID | Number | Document | Source |
|---|---:|---|---|
| N8a | 1,815 | Work Order letter (WO-7) | `data/lists/extracted/04_work_order_wo7.csv` |
| N8b | 1,684 | Agreement (WO-6) | `05_agreement_wo6.csv` |
| N8c | 938 | Completion Certificate | `02_completion_certificate.csv` |
| N8d | 798 | Road History sheet | `01_road_history.csv` |
| N8e | 569 | Estimate or administrative sanction (WO-1, WO-2) | `03_sanction.csv` |

- N8a (1,815 jobs with a letter read) is not N5 (1,719 with a work-order
  number). Some letters were read but no number was found on them.

## Awarded road tenders (future works)

| ID | Number | What it counts | Source |
|---|---:|---|---|
| N7 | **218** | Road tenders awarded 1 Apr – 29 Oct 2026. Issuer BBMP, a city corporation or GBA; works; road or footpath topic | `data/tenders_2026-10-29.parquet` (KPPP copy, 29 Oct) |
| N7a | 177 | Of N7, tenders whose time allowed was read from the tender files (all awarded from 29 Apr) | `pipeline/nit_period_awarded/tender_periods.json` |

- The site's awarded list is not N7. Since 10 Nov 2026 it uses the 1 Nov
  copy and awards 1 May – 31 Oct 2026 (6 months): 199 works, 183 of them
  road. The time allowed is read for 189 of 199; 10 awarded 29–31 Oct are not
  read yet. N7 starts on 1 Apr and stays on the 29 Oct copy. Say which you mean.
- Site label: "Tender data updated 8 Nov 2026" (new tenders checked by hand on
  KPPP to 8 Nov; none awarded). Awards are known to 31 Oct only.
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
- Since 10 Nov 2026 the site also lists 8 jobs as streetlights that the
  category list puts under parks ("garden" in a place name). Hand fix in
  `data/lists/sector_overrides.csv`. N9 is unchanged.
- The site shows 381 streetlights works, not 408 (site build of 19 Nov 2026).
  38 of the 408 jobs are listed as parks (34) or lakes (4) on the older
  category list the site uses for those sectors. 11 site streetlights works
  are not in the 408: each is a job number shared by two works, and the work
  takes the sector of its own bills (16 Nov rule). Each work shows once.

## Budget speech promises 2026-27 vs tenders

The five city corporations' budget speeches (English part), read by Gemini,
matched to KPPP tenders Nov 2025 – 29 Oct 2026, plus works tenders published
29 Oct – 8 Nov 2026 (`match_new_tenders.py`). Works promises only.
Source: `pipeline/budget_promises/review_all.csv` (built 10 Nov 2026 by
`review_all.py`). Verdicts by rule or by Claude; **not human-reviewed**.
Published 17 Nov 2026 on the Awarded works pages, each promise marked "Not yet checked by a person" (Mridhula's decision). One repeated promise is left out of every row.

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

## Money story on the older site's start page: payment categories, budget heads, who signed

Added 10 Nov 2026. Base: every work on the public site, six sectors (roads,
drains, water, streetlights, lakes, parks), bills to 31 Dec 2026. Built by
`build_site.py` into `data/site/meta.json` `story`. Not the 2,133 road base.

| ID | Number | What it counts | Base |
|---|---:|---|---|
| N12 | 9,538 | Rs crore gross paid in bills, all works on the public site (six sectors), bills to 31 Dec 2026 | `data/site/meta.json` |
| N12a | 4,666 | Works on the public site (a job number, split in two where two ward maps use the same number), six sectors | same |
| N12b | 2,283 | Rs crore paid under payment category “GOKN - Ward” (337 works) | of N12 |
| N12c | 1,094 | Rs crore paid under payment category “Corp_GOK Fund” (284 works) | of N12 |
| N12d | 1,000 | Rs crore paid under payment category “GOK-Commissioner Discretionary Category” (175 works) | of N12 |
| N12e | 859 | Rs crore paid under payment category “Corp_Corporation Fund” (1,429 works) | of N12 |
| N12f | 778 | Rs crore paid under payment category “Amrutha Nagrothana” (200 works) | of N12 |
| N12g | 355 | Rs crore paid under payment category “Category not printed” (the category is blank on the record we hold) (327 works) | of N12 |
| N12h | 3,169 | Rs crore paid under payment categories outside the top six (3,054 works) | of N12 |
| N12i | 67 | Payment categories printed on the bills of N12a | of N12a |
| N12j | 4,308 | Rs crore paid from budget head P3877 (331 works). Counted bill by bill, so heads add up to N12 | of N12 |
| N12k | 1,514 | Rs crore paid from budget head P3879 (91 works). Counted bill by bill, so heads add up to N12 | of N12 |
| N12l | 588 | Rs crore paid from budget head P3726 (1,897 works). Counted bill by bill, so heads add up to N12 | of N12 |
| N12m | 354 | Rs crore paid from budget head P3867 (26 works). Counted bill by bill, so heads add up to N12 | of N12 |
| N12n | 307 | Rs crore paid from budget head P2902 (64 works). Counted bill by bill, so heads add up to N12 | of N12 |
| N12o | 281 | Rs crore paid from budget head P3803 (99 works). Counted bill by bill, so heads add up to N12 | of N12 |
| N12p | 2,187 | Rs crore paid from budget heads outside the top six (2,161 works). Counted bill by bill, so heads add up to N12 | of N12 |
| N12q | 71 | Budget heads printed on the bills of N12a | of N12a |

- Counted bill by bill. A work paid from two heads splits across them, so
  N12b–h and N12j–p each add up to N12 (the checker asserts it).
- Category and head names are as BBMP prints them on the bill.

| ID | Number | What it counts | Base |
|---|---:|---|---|
| N14 | 1,677 | Works with their own sanction order read. Roads: WO-1/WO-2 checked as this job's work. Other sectors: WO-2 | of N12a |
| N14a | 515 | Works whose most senior sanction signer is: Commissioner | of N14 |
| N14b | 414 | Works whose most senior sanction signer is: Executive Engineer | of N14 |
| N14c | 295 | Works whose most senior sanction signer is: Chief Engineer | of N14 |
| N14d | 125 | Works whose most senior sanction signer is: Chief Commissioner | of N14 |
| N14e | 94 | Works whose most senior sanction signer is: Council or Standing Committee | of N14 |
| N14f | 80 | Works whose most senior sanction signer is: Not printed, or not readable | of N14 |
| N14g | 71 | Works whose most senior sanction signer is: Administrator | of N14 |
| N14h | 68 | Works whose most senior sanction signer is: State government | of N14 |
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
| N13 | 76 | Tenders by Bengaluru Smart Infrastructure Limited (B-SMILE) on KPPP, in the 1 Nov 2026 copy | `data/tenders_2026-11-01.parquet` |
| N13a | 3 | Of N13, status Awarded | of N13 |
| N13b | 17 | Of N13, status Recalled | of N13 |


## Who asked for a road work (older site's start page)

Added 10 Nov 2026. Base: **road works on the site**, a job number, split in two where two ward maps use the same number
(2,194). This is **not** the 2,133 road-job list (N2). Built by
`build_site.py` into `data/site/meta.json` `origin`. Not human-reviewed.
Since 20 Nov 2026 the groups come from a two-pass AI re-read of the
sanction papers (`pipeline/origin_reread/`). Administrator and Commissioner
approvals count as not stated: they approve, they do not ask.

| ID | Number | What it counts | Base |
|---|---:|---|---|
| N15 | 2,425 | Road works on the site (a job number, split in two where two ward maps use the same number) | `data/site/meta.json` |
| N15r | 566 | Road works with their own sanction order read | of N15 |
| N15s | 330 | Of those, orders that say who asked for the work | of N15r |
| N15a | 196 | Orders naming: An engineer inspected the site | of N15s |
| N15b | 0 | Orders naming: Other | of N15s |
| N15c | 91 | Orders naming: State government order | of N15s |
| N15d | 3 | Orders naming: Council or standing committee | of N15s |
| N15e | 50 | Orders naming: Minister | of N15s |
| N15f | 52 | Orders naming: MLA | of N15s |
| N15g | 0 | Orders naming: Corporator | of N15s |
| N15h | 0 | Orders naming: Citizens or residents' association | of N15s |
| N15i | 1 | Orders naming: Mayor | of N15s |

- One order can name more than one source, so N15a–i add up to more than N15s.
- A model read each order and sorted the source into a group. "Other" is a
  source outside these groups.
- It shows where requests came from, as the orders state them. It is not a
  full measure of who was involved.

## Per-ward amounts in the 2026-27 budget speeches (ward page)

Added 16 Nov 2026. What each corporation's English budget speech says it sets
aside **per ward**, in the speech's own words. Source: `pipeline/budget_promises/promises_<corp>.jsonl`,
read by a model from the speech (page and para as extracted). Not human-reviewed.

| ID | Number | What it counts | Base |
|---|---:|---|---|
| N16a | ₹1.5 crore | Central, per ward, for development programs (p22, para 40) | `promises_central.jsonl` |
| N16b | ₹75 lakh | Central, per ward, for maintenance works such as filling potholes and desilting drains (p22, para 40) | same |
| N16c | ₹2.25 crore | East, per ward, for development and annual maintenance of all roads and drainage systems (p63, para 61) | `promises_east.jsonl` |
| N16d | ₹1.5 crore | North, per ward, for development works including ward-level roads and major road repairs and maintenance (p72, para 122) | `promises_north.jsonl` |
| N16e | ₹20 lakh | North, per ward, for desilting drains (p72, para 122) | same |
| N16f | ₹10 lakh | North, per ward, for filling potholes (p72, para 122) | same |
| N16g | ₹20 lakh | North, per ward, for repair and maintenance of traffic engineering works (p72, para 122) | same |
| N16h | ₹25 lakh | North, per ward, for pedestrian path repair and reconstruction (p72, para 123) | same |
| N16i | ₹2.25 crore | South, per ward, for capital and maintenance works, emergency repair works and infrastructure (p53, para 37) | `promises_south.jsonl` |
| N16j | ₹1.5 crore | West, per ward, for capital works (p36, para 95) | `promises_west.jsonl` |
| N16k | ₹75 lakh | West, per ward, for maintenance works (p36, para 95) | same |

- These are **promises in a speech**. They do not show the money was released or spent.
- **Never call these "the ward's budget"**, and do not add them up into one
  figure per ward. Each corporation splits the money differently.
- West prints ₹75 lakh per ward and a total of ₹85.50 crore; 112 wards × ₹75 lakh is ₹84 crore. Quote the per-ward figure as printed.

## Parks money by budget head (older site's start page)

Added 16 Nov 2026. Base: **park works on the site** (206), bills to 31 Dec 2026.
This is **not** the 159-job parks list in `job_categories_v1.csv`. Built by
`build_site.py` into `data/site/meta.json` `story.park_heads`. Counted bill by
bill, so heads add up to N17.

| ID | Number | What it counts | Base |
|---|---:|---|---|
| N17 | 435 | Rs crore gross paid in bills, park works on the site | `data/site/meta.json` |
| N17a | 300 | Rs crore paid to park works from budget head P3877 Amrutha Nagarothana (38 works) | of N17 |
| N17b | 61 | Rs crore paid to park works from budget head P3803 15th Finance Commission (22 works) | of N17 |
| N17c | 27 | Rs crore paid to park works from budget head P3918 Brand Bengaluru – Green Bengaluru (30 works) | of N17 |
| N17d | 48 | Rs crore paid to park works from the other 18 budget heads (117 works) | of N17 |
| N17e | 30 | Park works paid from P3918, all with a 2024-25 job number | of N17c |

- The ₹35 crore Brand Bengaluru allotment printed in the 2024-25 sanction
  orders is **not** a quoted number. It is an allotment, not money paid.

## Does the sanction order give a reason? (explainer)

Added 17 Nov 2026. From `data/lists/extracted/03_sanction.csv` (the N2 road
jobs). One row per sanction order read; a job can have several. Counts
orders, not jobs, and not pages. AI reading; not human-reviewed.

| ID | Number | What it counts | Base |
|---|---:|---|---|
| N18 | 963 | Sanction orders read that are the job's own work | `03_sanction.csv` |
| N18a | 301 | Of those, orders that record a reason for the work | of N18 |
| N18j | 534 | Road jobs these orders cover | of N2 (2,133) |

## Road jobs booked to a city-wide office, not a ward

Added 20 Nov 2026. Some bills are booked to a city-wide engineering office
("CE Road Infra", "CE Project", "CE Major Roads", "CE Lakes") instead of a
ward. The payments file marks these `ward_scheme` "special". Source:
`data/payments_live.parquet` (bills to 31 Jul 2026), the N2 road jobs.

| ID | Number | What it counts | Base |
|---|---:|---|---|
| N19 | 202 | Road jobs whose bills name a city-wide office, not a ward | of N2 (2,133) |

- Counts a job only when **every** bill is booked this way.
- It means **the bills name no ward**. It does not mean the work has no
  location: a Road History sheet or another document may still place it.

## Where the money goes on the ward pages (live site)

Added 11 Dec 2026. Every rupee of N12 lands in one of three places. Most bills
name an old ward (2010, 2022 or 2023 map). Old wards don't line up with today's
369 wards, so the site splits each work's money by area (`ped/allocation.py`,
crosswalk `data/crosswalk/`, version xw-v2). Source: `data/site/work/*.json`.

| ID | Number | What it counts | Base |
|---|---:|---|---|
| **N22** | **5,374** | Rs crore split between 2025 wards by area | of N12 (9,538) |
| N22a | 4,124 | Rs crore paid by city-wide offices, not split between wards | of N12 |
| N22b | 40 | Rs crore with no ward we can use (part of an old ward outside today's city outline: 38; no ward map on the bill: 2) | of N12 |
| N22c | 3,777 | Works that give money to at least one 2025 ward | of N12a (4,666) |
| N22d | 883 | Works paid by city-wide offices | of N12a |

- N22 + N22a + N22b = N12, to the rupee (the checker asserts it).
- N22 is an **estimate by area**. It does not show where a single work was done.
- Ward pages add up to N22, not N12. That is why they add up to less than the city total.
- N22c and N22d can overlap: a work's money can be partly in wards and partly
  outside the city outline. A work counts once in N22c however many wards it touches.

## The 4,581 jobs against the site, by sector (demo slide)

Added 20 Nov 2026. Accounts for N1 (4,581 job numbers) against N12a (works on
the site) and N12 (Rs crore). Site side: `data/processed/05_works.csv`. Jobs
not on the site: `data/lists/sector_job_list_v1.csv` primary sector, with the
hand fixes in `data/lists/sector_overrides.csv`. Bills to 31 Jul 2026.

| ID | Number | What it counts | Base |
|---|---:|---|---|
| N20 | 4,441 | Job numbers on the site | N20 − N20o of N1 |
| N20a | 225 | Extra works: job numbers shown as two works, because two ward maps use the same number | N20 + N20a = N12a |
| N20b | 2,425 | Works on the site: Roads (roads, footpaths, and mixed road packages that also include drains, lights or buildings) | of N12a |
| N20c | 767 | Works on the site: Drains (storm-water drains and flood control, on their own) | of N12a |
| N20d | 430 | Works on the site: Water supply (water supply and borewells) | of N12a |
| N20e | 415 | Works on the site: Streetlights (streetlights, electrical works and signs) | of N12a |
| N20f | 206 | Works on the site: Parks (parks, trees, landscaping and playgrounds) | of N12a |
| N20g | 423 | Works on the site: Lakes (lakes and water bodies, such as temple tanks) | of N12a |
| N20h | 6,350 | Rs crore paid, works on the site: Roads | of N12 |
| N20i | 1,915 | Rs crore paid, works on the site: Drains | of N12 |
| N20j | 259 | Rs crore paid, works on the site: Water supply | of N12 |
| N20k | 182 | Rs crore paid, works on the site: Streetlights | of N12 |
| N20l | 435 | Rs crore paid, works on the site: Parks (= N17) | of N12 |
| N20m | 397 | Rs crore paid, works on the site: Lakes | of N12 |
| N20n | 150 | Rs crore paid to the other work of a shared job number, where that work is off the site | outside N12 |
| N20o | 420 | Job numbers on the site that are not in N1: works first paid 1 Nov – 31 Dec 2026 (job years 2022-23 to 2026-27) | of N20 |
| N21 | 560 | Job numbers not on the site (sectors not read yet) | of N1 |
| N21r | 619 | Rs crore paid to those jobs | outside N12 |
| N21a | 305 | Jobs not on the site: Buildings and public facilities | of N21 |
| N21b | 97 | Jobs not on the site: Labour, vehicles and operations | of N21 |
| N21c | 72 | Jobs not on the site: Other or unclear | of N21 |
| N21d | 65 | Jobs not on the site: Waste, sanitation and debris | of N21 |
| N21e | 19 | Jobs not on the site: Road work the v1 list missed | of N21 |
| N21f | 2 | Jobs not on the site: Consultancy and surveys | of N21 |
| N21g | 442 | Rs crore, jobs not on the site: Buildings and public facilities | of N21r |
| N21h | 33 | Rs crore, jobs not on the site: Labour, vehicles and operations | of N21r |
| N21i | 53 | Rs crore, jobs not on the site: Other or unclear | of N21r |
| N21j | 38 | Rs crore, jobs not on the site: Waste, sanitation and debris | of N21r |
| N21k | 37 | Rs crore, jobs not on the site: Road work the v1 list missed | of N21r |
| N21l | 16 | Rs crore, jobs not on the site: Consultancy and surveys | of N21r |

- Jobs: N20 − N20o + N21 = N1 (4,272 − 251 + 560 = 4,581).
- Money: N12 + N20n + N21r = Rs 9,356 crore paid to all 4,581 jobs, **bills to 31 Jul 2026** (8,586 + 150 + 619 = 9,355, rounding). This sum uses N12 as it stood then (8,586), not today's N12 (8,936). Since 25 Nov 2026, N12 and N20h–m also hold Rs 350 crore of Aug–Oct 2026 bills on works already on the site; since 17 Dec 2026 also Rs 60 crore of Nov 2026 bills on those works and Rs 261 crore on the works new in November; since 2 Jan 2027 also Rs 71 crore of Dec 2026 bills on works on the site and Rs 219 crore on the 169 works new in December. N20n and N21r stay at bills to 31 Jul 2026.
- Rs crore per row is rounded, so rows may differ from the total by 1.

## How to quote

- Always give the base: "989 **of 2,133** road jobs", not "989 jobs".
- Use the "what it counts" words exactly.
- If you need a number that is not here, ask for it to be added first.

## Change log

| Date | Change | Why |
|---|---|---|
| 2 Jan 2027 | N6 735 → 738 (35% of 2,133). Source data unchanged; 3 tender notifications (WO-9) read with the November bills were not used until now (`pipeline/pay_oct_nov26/tender_links_wo9.json`). Also one misread completion cost fixed (001-24-000014, 2,595,052 → 25,950,524); no numbered figure moves | Mridhula asked to bring these in |
| 2 Jan 2027 | N12 9,248 → 9,538, N12a 4,497 → 4,666, N12c 1,084 → 1,094, N12e 804 → 859, N12g 304 → 355 (now “Category not printed”; was GBA_GOK CC Discretionary Category), N12h 2,996 → 3,169, N12j 4,306 → 4,308, N12k 1,510 → 1,514, N12l 587 → 588, N12o 279 → 281, N12p 1,906 → 2,187 (now “65 other”), N12q 70 → 71, N14 1,585 → 1,677, N14a 486 → 515, N14b 397 → 414, N14c 285 → 295, N14d 99 → 125, N14e 92 → 94, N14f 77 → 80, N14g 69 → 71, N14h 67 → 68, N14i 13 → 15, N15 2,307 → 2,425, N17 426 → 435, N17b 60 → 61, N17d 39 → 48 (now 18 other heads), N22 5,203 → 5,374, N22a 4,005 → 4,124, N22c 3,614 → 3,777, N22d 877 → 883, N20 4,272 → 4,441, N20b 2,307 → 2,425, N20c 752 → 767, N20d 419 → 430, N20e 403 → 415, N20f 196 → 206, N20g 420 → 423, N20h 6,143 → 6,350, N20i 1,856 → 1,915, N20j 253 → 259, N20k 177 → 182, N20l 426 → 435, N20m 394 → 397, N20o 251 → 420. Source data changed: bills 1–31 Dec 2026 (IFMS citizen page, pulled 2 Jan 2027; 3 bills it missed from Vonter's copy) added for works on the site (103 bills, Rs 71 cr), plus 169 works first paid in December in the six sectors, job years 2022-23 to 2026-27 (188 bills, Rs 219 cr, of which 13 bills, Rs 44 cr, were paid before December; papers read 2 Jan 2027). 13 bills held out (Rs 19 cr): another work shares the job number. The citizen page prints no payment category or budget head, so N12g is now “Category not printed”. 20 works' sectors decided by Mridhula after a second AI check. N1–N11, N15r–s, N18–N19, N21, N22b unchanged | Mridhula: add December and rebuild, 2 Jan 2027 |
| 17 Dec 2026 | N12 8,927 → 9,248, N12a 4,246 → 4,497, N12c 1,080 → 1,084, N12e now Corp_Corporation Fund 804 (was Amrutha Nagrothana 778), N12f now Amrutha Nagrothana 778 (was Corp_Corporation Fund 720), N12g 301 → 304, N12h 2,764 → 2,996 (now "61 other"), N12i 59 → 67, N12j 4,274 → 4,306, N12k 1,472 → 1,510, N12l 574 → 587, N12o 270 → 279, N12p 1,676 → 1,906 (now "64 other"), N12q 64 → 70, N14 1,509 → 1,585, N14a 475 → 486, N14b 382 → 397, N14c 259 → 285, N14d 96 → 99, N14e 81 → 92, N14f 71 → 77, N14g now Administrator 69 (was State government 67), N14h now State government 67 (was Administrator 66), N14i 12 → 13, N15 2,194 → 2,307, N17 401 → 426, N17a 299 → 300, N17b 51 → 60, N17c 23 → 27, N17d 28 → 39 (now 17 other heads), N17e 27 → 30, N20 4,021 → 4,272, N20b 2,194 → 2,307, N20c 719 → 752, N20d 416 → 419, N20e 381 → 403, N20f 174 → 196, N20g 362 → 420, N20h 5,973 → 6,143, N20i 1,763 → 1,856, N20j 252 → 253, N20k 169 → 177, N20l 401 → 426, N20m 367 → 394, N22 5,020 → 5,203, N22a 3,867 → 4,005, N22c 3,431 → 3,614, N22d 809 → 877. Added N20o 251. Source data changed: bills 1–30 Nov 2026 (Vonter's payments copy, one row per bill; pulled 16 Dec 2026) added for works on the site (105 bills, Rs 60 cr), plus 251 works first paid in November in the six sectors, job years 2022-23 to 2026-27 (290 bills, Rs 261 cr; papers read 17 Dec 2026). 7 bills held out (Rs 3 cr): another work shares the job number. Works with job numbers before 2022-23 stay out. Sums fixed so nothing else moves: N6 counts only the 2,133 v1 road jobs; N20n takes the November bills back out; N1 = N20 − N20o + N21. N1, N2–N11, N15r–s, N18–N19, N21, N22b unchanged | Mridhula: bring the new works onto the site, 17 Dec 2026 |
| 16 Dec 2026 | N12 8,936 → 8,927. 12 bills on 11 works were counted twice (₹8.80 cr). BBMP paid them in two parts (75%, then the rest); the Aug–Oct additions listed each again at its full amount on the later date. Also moved: N12h 2,773 → 2,764, N12j 4,281 → 4,274, N12n 308 → 307, N12p 1,677 → 1,676, N20h 5,982 → 5,973, N22 5,027 → 5,020, N22a 3,869 → 3,867. Now held out in `pipeline/pay_aug_oct26/site_bills.py`. Each work's History box says so | Found by comparing with Vonter's payments copy (one row per bill). Approved by Mridhula, 16 Dec 2026 |
| 12 Dec 2026 | No number changed. Notes only: crosswalk named xw-v2 in the N22 section; the 9,356 sum says it uses N12 at bills to 31 Jul; "start page" sections marked as the older site's; folder name `public-expenditure` | Doc clean-up against the live site. Approved by Mridhula, 12 Dec 2026 |
| 11 Dec 2026 | Added N22–N22d: where the money goes on the ward pages. No existing number changed. Replaces the old split (counted in one ward ₹2,903 cr / spread over several wards ₹2,161 cr / city-wide ₹3,871 cr), which was never in this file | Ward pages now split money by area (design A). Approved by Mridhula, 11 Dec 2026 |
| 11 Dec 2026 | Crosswalk xw-v1 → xw-v2: overlaps under 10 m wide get no money; their share goes pro rata to the old ward's other pieces. N22–N22d unchanged at this rounding (ward total moves by a few rupees of rounding) | Mapping errors along shared borders (sensitivity test of 0.1–5% and 5–15 m). Approved by Mridhula, 11 Dec 2026 |
| 25 Nov 2026 | N12 8,586 → 8,936, N12b 2,269 → 2,283, N12c 1,071 → 1,080, N12f 670 → 720, N12g 289 → 301, N12h 2,510 → 2,773 (now "53 other"), N12i 58 → 59, N12j 4,202 → 4,281, N12k 1,367 → 1,472, N12l 561 → 574, N12m 331 → 354, N12n 284 → 308, N12o 256 → 270, N12p 1,586 → 1,677, N17 389 → 401, N17a 290 → 299, N17b 49 → 51, N17d 27 → 28, N20h 5,778 → 5,982, N20i 1,644 → 1,763, N20j 251 → 252, N20k 163 → 169, N20l 389 → 401, N20m 362 → 367. Source data changed: bills 1 Aug – 31 Oct 2026 from the IFMS citizen page (pulled 16 Nov 2026) added for works already on the site only (`pipeline/pay_aug_oct26/site_bills.py`): 352 bills, Rs 350 crore. 65 bills held out (job number is two works; the bill prints no ward map). The citizen page prints no payment category; 224 bills (Rs 205 crore) whose job's earlier bills disagree show as "Category not printed", the 59th category. N12a, N20, N20n, N21 and N1, N2 unchanged. 1–7 Oct 2026 has only 3 payments; not checked | Mridhula: rebuild the site with the Aug–Oct bills, 25 Nov 2026 |
| 20 Nov 2026 | Added N20–N20n and N21–N21l: the 4,581 jobs (N1) against the site works (N12a) and money (N12), by sector. No existing number changed | Demo slide "Sorting works into sectors". Asked for by Mridhula, 20 Nov 2026 |
| 20 Nov 2026 | N12 8,470 → 8,586, N12a 4,221 → 4,246, N12b 2,250 → 2,269, N12c 1,050 → 1,071, N12d 993 → 1,000, N12e 767 → 778, N12g 286 → 289, N12h 2,455 → 2,510, N12j 4,145 → 4,202, N12l 560 → 561, N12o 230 → 256, N12p 1,553 → 1,586, N17 323 → 389, N17a 246 → 290, N17b 28 → 49, N17d 26 → 27. N17d now "14 other" budget heads. N17e 26 → 27. Source data unchanged. 26 jobs fell between the two sector lists: the 31 Oct list put them outside the site sectors, the 8 Nov list calls them parks or lakes. The build now takes parks and lakes from the 8 Nov list for those jobs. 25 added (17 parks, 8 lakes); `308-25-000051` (leaf composting units) is waste, not parks (`data/lists/sector_overrides.csv`). N1, N2 (2,133) unchanged | Mridhula: why 4,581 jobs do not add up to 4,221 works; add the missed parks and lakes jobs, 20 Nov 2026 |
| 20 Nov 2026 | N15s 413 → 330; N15a 150 → 196, N15b 118 → 0, N15c 79 → 91, N15d 79 → 3, N15e 35 → 50, N15f 23 → 52, N15g 4 → 0. Groups now from the two-pass re-read of the 506 labelled sanction papers (504 agree, 2 disagree and show nothing). "Minister and MLA" counts under both N15e and N15f. Administrator (89 papers) and Commissioner delegation orders (15) are approvals, not requests, so not stated. N15, N15r unchanged | Mridhula: QA re-read done on the other Mac; show Administrator and Commissioner as not stated, 20 Nov 2026 |
| 20 Nov 2026 | Added N19: road jobs whose bills name a city-wide office, not a ward (202 of 2,133). No existing number changed | Demo slide on what we could not establish. Approved by Mridhula, 20 Nov 2026 |
| 19 Nov 2026 | N15s 414 → 413, N15h 2 → 0. The two "citizens or residents' association" reads were checked by eye against the papers (054-23-000003, 226-23-000002; also 044-23-000002 and 160-23-000002, not on the site). None of the papers says citizens asked; the model's reason text is not on three of them. Fixes in `pipeline/origin_corrections.json`. Other N15 groups not yet checked | Mridhula: remove the wrong citizen rows from the site, 19 Nov 2026 |
| 19 Nov 2026 | Wording only, N12a and N15: "a job number plus its paying office" → "a job number, split in two where two ward maps use the same number". No figure changed. The site never split works by paying office; it splits a job number only when two ward maps use it. 1,437 job numbers have more than one paying office on one ward map; the site counts each as one work | DATA.md build found the mismatch. Approved by Mridhula, 19 Nov 2026 |
| 19 Nov 2026 | Note under N10 only: site streetlights works 362 → 381. No numbered figure changed (N9i stays 408). 370 of the 408 jobs are on the site as streetlights, 38 as parks or lakes; 11 more are job numbers shared by two works, sectored by their own bills since 16 Nov. The 362 note dated from 8 Nov and missed the 10 Nov and 16 Nov sector changes | DATA.md build found the mismatch. Approved by Mridhula, 19 Nov 2026 |
| 17 Nov 2026 | N11 numbers unchanged. N11 promises now public on the Awarded works pages (`build_promises.py` → `data/site/promises.json`, 369 rows), each marked not checked by a person | Mridhula: show budget promises beside awarded tenders |
| 17 Nov 2026 | Added N18, N18a, N18j: sanction orders that record a reason for the work. No existing number changed. Explainer "Funding and approval" now says "orders read", not "pages read" | The explainer quoted 301 of 963 without a fact-sheet entry. Approved by Mridhula, 17 Nov 2026 |
| 17 Nov 2026 | N4 1,171 → 1,993, N4x 962 → 140, N5 989 → 1,719, N5a 1,591 → 2,211, N6 468 → 735, N8a 1,005 → 1,815, N8b 984 → 1,684, N8c 848 → 938, N8d 791 → 798. Source data unchanged; new documents read. Earlier runs took their file lists from `job_codes` only (1,001 of 2,133 jobs). The bills file (`payments_live`, column `files`) lists papers for every road job. `pipeline/bills_gap/` read WO-7, WO-6, WB-CC and WB-RH for the 962 N4x jobs: 2,179 files. The new tender links (267 jobs) use the WO-6 rule: 127 high, 118 medium, 22 low. N2, N3 unchanged | Crosscheck workbook showed papers listed for the 962 jobs. Approved by Mridhula, 17 Nov 2026 |
| 16 Nov 2026 | Added N17–N17e: park works on the site by budget head. No existing number changed | Start page calls out the largest heads for parks. Approved by Mridhula, 16 Nov 2026 |
| 16 Nov 2026 | N12a 4,227 → 4,221, N14 1,515 → 1,509, N14a 478 → 475, N14f 73 → 71, N14g Administrator 67 → State government 67, N14h State government 67 → Administrator 66 (order swapped). Source data unchanged. 6 works tagged Lakes only because their title says "tank" leave the site (`data/lists/sector_overrides.csv`): 4 Ganesha idol immersion tanks (other) and 2 school sump tanks (buildings), ₹70 lakh. N12 (₹8,470 crore) and N9 unchanged | Mridhula found 006-23-000006 under Lakes. Approved by Mridhula, 16 Nov 2026 |
| 16 Nov 2026 | Added N16a–N16k: per-ward amounts in the five 2026-27 budget speeches, as printed. No existing number changed | Ward page budget section shows what the corporation's speech sets aside per ward. Approved by Mridhula, 16 Nov 2026 |
| 16 Nov 2026 | N12 8,622 → 8,470, N12a 4,263 → 4,227, N12b 2,271 → 2,250, N12c 1,102 → 1,050, N12d 1,003 → 993, N12e 822 → 767, N12h 2,468 → 2,455, N12j 4,285 → 4,145, N12l 561 → 560, N12o 228 → 230, N12p 1,566 → 1,553 (now "58 other"), N12q 70 → 64, N14 1,614 → 1,515, N14a 513 → 478, N14b 405 → 382, N14c 269 → 259, N14d 105 → 96, N14e 83 → 81, N14f 82 → 73, N14g State government 73 → Administrator 67, N14h Administrator 69 → State government 67 (tied, order swapped), N14i 15 → 12, N15 2,337 → 2,194, N15r 647 → 566, N15s 482 → 414, N15a 174 → 150, N15b 137 → 118, N15c 96 → 79, N15d 91 → 79, N15e 40 → 35, N15f 28 → 23, N15h 3 → 2. Source data unchanged; the sector rule changed. A job number shared by two works on different ward maps (591 works) gave both works one sector. Each such work now takes the sector of its own bills (`twin_sectors.py`, log in `data/lists/twin_work_sectors.csv`): 231 changed sector, 84 left the site (buildings, halls, labour). N1, N2 (2,133) and N9 unchanged | 5-AC sector check found 15 of 20 mismatches were such works. Approved by Mridhula, 16 Nov 2026 |
| 10 Nov 2026 | N12 8,626 → 8,622, N12a 4,267 → 4,263, N12g 288 → 286, N12h 2,470 → 2,468, N12i 59 → 58, N12j 4,288 → 4,285, N12p 1,569 → 1,566, N12q 71 → 70, N14 1,617 → 1,614, N14e 84 → 83, N14g 75 → 73. Source data unchanged. Four works the parks rule caught on "garden" in a place name are buildings (crematorium, school, Shishuvihara, sanitary line), so they leave the site (`data/lists/sector_overrides.csv`). N9 unchanged | Approved by Mridhula, 10 Nov 2026 |
| 10 Nov 2026 | Added N15–N15i (who asked for a road work, from sanction orders; base 2,337 site road works). N13 74 → 76: B-SMILE now counted in the 1 Nov copy, not 29 Oct. Site awarded list moved to the 1 Nov copy (awards 1 May – 31 Oct). N7, N7a unchanged (29 Oct copy). 8 parks works shown as streetlights on the site; N9 unchanged | Start page leads with "Who asked for it"; tender surfaces refreshed; place-name "garden" fix |
| 10 Nov 2026 | N11b 50→51, N11c 19→20, N11d 51→50, N11g 15→14, N11k 153→155, N11n 3,291→3,283. Matched 143 tenders published 29 Oct – 8 Nov (1 Nov mirror + KPPP pull). North lake maintenance: before-speech-only → programme (6 tenders, 3 Nov). Central high-rise pedestrian crossings: possible → same kind (named in a 2 Nov tender). Ulsoor note set by hand | New tenders since the 29 Oct copy |
| 10 Nov 2026 | Added N12–N12q (money by payment category and budget head, all site works), N13–N13b (B-SMILE tenders), N14–N14i (who signed the sanction). Budget-head totals now counted bill by bill; the old work-level head table credited a work's full amount to every head | Start page becomes the money story
| 10 Nov 2026 | Added N11–N11q: budget speech promises 2026-27 vs tenders (`pipeline/budget_promises/`). Not human-reviewed | New wiki page, Budget promises |
| 8 Nov 2026 | Added N10a–N10u: drains, streetlights and water documents read and tender links (`pipeline/sectors_next/`, other Mac). Same document rule as that run | The three sectors are now on the public ward pages |
| 8 Nov 2026 | N7 214 → 218, N7a 175 → 177. Source data unchanged; the sector rule changed. The KPPP topic "Park & Garden" no longer makes a tender a park or blocks "road"; only "park", "open gym", "playground" or "children's equipment" in the text does (`run_awarded.py`) | The topic fired on place names ("Sommanna garden", "Javarayaiah Garden"), hiding road packages under Parks |
| 8 Nov 2026 | Added N9a–N9n: all 4,581 jobs by sector (`sector_job_list_v1.csv`). N1, N2 unchanged | Plan extraction for sectors beyond roads |
| 2 Nov 2026 | Fact sheet created. 18 numbers fixed. 1,118 and 1,759/1,035 retired | Numbers had been quoted under similar names with different meanings |
