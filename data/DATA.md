# Public Works Bengaluru: data dictionary

What the public site shows, as plain CSV files, for **all 369 wards** of
Bengaluru (28 assembly constituencies, five city corporations).

- **Private.** This repo is private. Do not share these files outside the team.
- **Generated.** This file is written by `pipeline/build_data_md.py` from
  [`datapackage.json`](datapackage.json). Edit that file, not this one.
- **Built:** 2026-12-25. Version tag `data-2026-12-25`.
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

| File | Data as of |
|---|---|
| [`01_acs`](#01_acs) | OpenCity GBA 369-ward map (2025); copy of 28 Oct 2026 |
| [`02_wards`](#02_wards) | same |
| [`03_ward_boundaries`](#03_ward_boundaries) | same |
| [`04_old_ward_overlap`](#04_old_ward_overlap) | maps as above; computed 31 Oct 2026 |
| [`05_works`](#05_works) | bills to 31 Dec 2026; documents read to 2 Jan 2027 |
| [`06_work_wards`](#06_work_wards) | work list from bills to 31 Dec 2026 |
| [`07_work_timeline`](#07_work_timeline) | bills to 31 Dec 2026; documents read to 2 Jan 2027 |
| [`08_bills`](#08_bills) | bills to 31 Dec 2026 (first 19 Aug 2022) |
| [`09_road_segments`](#09_road_segments) | documents read to 2 Jan 2027; OSM 30 Oct 2026 |
| [`10_documents`](#10_documents) | document lists from bills to 31 Dec 2026 |
| [`11_funding_and_origin`](#11_funding_and_origin) | bills to 31 Dec 2026; documents read to 2 Jan 2027 |
| [`12_upcoming_tenders`](#12_upcoming_tenders) | awarded 1 Apr 2026 – 1 Jan 2027 (2 Jan 2027 copy) |
| [`13_coverage`](#13_coverage) | built with the site |
| [`14_allocation`](#14_allocation) | built with the site |
| [`15_ward_crosswalk`](#15_ward_crosswalk) | built with the site |
| [`16_ward_allocation`](#16_ward_allocation) | built with the site |
| [`17_allocation_reconciliation`](#17_allocation_reconciliation) | built with the site |
| [`18_contractors`](#18_contractors) | built with the site |
| [`19_contractor_works`](#19_contractor_works) | built with the site |

- **Bills run to 31 Dec 2026.** Aug-Oct bills are added only for works
  already on the site then. November bills are added for those works and for
  251 new works first paid in November, and December bills for all of
  those and 169 new works first paid in December. Jobs first paid in
  Aug-Oct and not paid since are not in.
  1-7 Oct 2026 shows only 3 payments.
- **Awarded tenders** run from 1 Apr 2026 to 1 Jan 2027 (copy of 2 Jan 2027).

## Sources

| Source | Endpoint | Used in | As of | Licence |
|---|---|---|---|---|
| [BBMP IFMS bills and payments](https://github.com/Vonter/blr-municipal-accounts) | IFMS portal accounts.bbmp.gov.in/vssWB and Works Bill portal accounts.bbmp.gov.in/PublicView, via blr-municipal-accounts (Vonter) | `05_works`, `06_work_wards`, `07_work_timeline`, `08_bills`, `10_documents`, `11_funding_and_origin` | bills to 31 Jul 2026; IFMS citizen page 1 Aug – 31 Oct 2026 (pulled 16 Nov 2026), existing works only; 1 – 30 Nov 2026 and every bill of the 251 works new in November (Vonter's copy, 5 Dec 2026); 1 – 31 Dec 2026 and every bill of the 169 works new in December (IFMS citizen page, pulled 2 Jan 2027) | ODbL 1.0 |
| BBMP job codes workbook (document lists) | to confirm | `10_documents` (with IFMS) | 30 Jul 2026 | to confirm |
| [BBMP work documents (PDF scans), read by a model (Gemini)](https://accounts.bbmp.gov.in/vssIFMS/Files1/) | `accounts.bbmp.gov.in/vssIFMS/Files1/{file name}` | `05_works`, `07_work_timeline`, `09_road_segments`, `11_funding_and_origin` | read to 2 Jan 2027 | public record |
| [KPPP tenders](https://github.com/Vonter/blr-tenders-bids) | kppp.karnataka.gov.in, via blr-tenders-bids (Vonter) and TenderSir (tender-sir.data.vonter.in/tenders/tenders.parquet) | `07_work_timeline`, `12_upcoming_tenders` | awarded works: awards to 1 Jan 2027; past works: awards to 31 Oct 2026 | ODbL 1.0 |
| [KPPP tender files (time allowed, repair period), read by a model](https://kppp.karnataka.gov.in) | kppp.karnataka.gov.in tender documents | `12_upcoming_tenders` | awarded works: 2 Jan 2027 copy; past works: 1 Nov 2026 copy | public record |
| [OpenCity GBA 369-ward map (2025)](https://data.opencity.in) | OpenCity data portal | `01_acs`, `02_wards`, `03_ward_boundaries`, `04_old_ward_overlap` | 2025 map; copy 28 Oct 2026 | to confirm |
| [OpenCity BBMP Final Wards Map – 2023 (225 wards)](https://data.opencity.in) | OpenCity data portal | `04_old_ward_overlap` | 2023 map; copy 31 Oct 2026 | to confirm |
| [DataMeet Bangalore ward maps (198 and 243 wards)](https://github.com/datameet/Municipal_Spatial_Data) | DataMeet Municipal_Spatial_Data repo | `04_old_ward_overlap` | 198: 2012 map; 243: 2022 delimitation; copy 28 Oct 2026 | CC BY-SA 2.5 India |
| [OpenStreetMap streets](https://www.openstreetmap.org) | OSM extract | `09_road_segments` (street check) | 30 Oct 2026 | ODbL 1.0 |

The raw files are not in git. [`raw/MANIFEST.csv`](raw/MANIFEST.csv) lists
each one with its SHA-256, so a build can be traced to the exact file.

## Sources and credits

- **Bills and payments:** [blr-municipal-accounts](https://github.com/Vonter/blr-municipal-accounts), by Vonter (Vivek Matthew). Source: BBMP IFMS and Works Bill portals.
- **Tenders:** [blr-tenders-bids](https://github.com/Vonter/blr-tenders-bids), by Vonter (Vivek Matthew), through [TenderSir](https://tendersir.bengawalk.com). Source: KPPP.
- **Budget speeches:** read from [GBA corporation budgets 2026-27](https://data.opencity.in/dataset/gba-corporation-budgets-2026-27), on OpenCity.
- This site contains information from these databases, made available under the [Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/).

Which of our files derive from which repo:

| File | Derives from |
|---|---|
| `01_acs` | — |
| `02_wards` | — |
| `03_ward_boundaries` | — |
| `04_old_ward_overlap` | — |
| `05_works` | blr-municipal-accounts |
| `06_work_wards` | blr-municipal-accounts |
| `07_work_timeline` | blr-municipal-accounts, blr-tenders-bids |
| `08_bills` | blr-municipal-accounts |
| `09_road_segments` | — |
| `10_documents` | blr-municipal-accounts |
| `11_funding_and_origin` | blr-municipal-accounts |
| `12_upcoming_tenders` | blr-tenders-bids |
| `13_coverage` | blr-municipal-accounts, blr-tenders-bids |
| `14_allocation` | blr-municipal-accounts |
| `15_ward_crosswalk` | blr-municipal-accounts |
| `16_ward_allocation` | blr-municipal-accounts |
| `17_allocation_reconciliation` | blr-municipal-accounts |
| `18_contractors` | blr-municipal-accounts |
| `19_contractor_works` | blr-municipal-accounts |

- ODbL is share-alike. If any of these files is released, it must be
  released under ODbL. Not released. The repo is private. If released, parts derived from Vonter's databases must be released under ODbL (share-alike).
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

| From | To | Join key | Notes |
|---|---|---|---|
| Corporation | AC | `02_wards.corporation` + `ac_no` | Not a strict tree: 5 ACs span two corporations (`01_acs.corporation` lists both) |
| AC | Ward | `ac_no` | Each 2025 ward is in one AC |
| Ward | Boundary | `ward_key` | One to one |
| Ward | Old ward | `ward_key` ↔ `old_scheme` + `old_ward_no` | By area overlap, never by name |
| Ward | Work | `06_work_wards` (`ward_key`, `work_key`) | Many to many. Money: `attributed_rs` |
| Old ward | 2025 ward | `15_ward_crosswalk` (`hist_ward_id`, `current_ward_id`) | Weights add to 1 per old ward |
| Work | Bill (payment) | `work_key` | Twin job numbers split by `ward_scheme_on_bill` |
| Work | Contractor | `19_contractor_works` (`work_key`, `contractor_id`) | Group by number, never by name. One `main_contractor = yes` per work |
| Work | Timeline, documents, funding | `work_key` |  |
| Work | Road segment | `work_key` | Only works with a Road History sheet |
| Work | KPPP tender | `05_works.tender_number` = KPPP `tenderNumber` | Tender file not in this folder. `method` + `confidence` on every link |
| Ward | Upcoming tender | `ward_key` | Blank for corporation rows |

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

| Scheme | Wards | Map | Where it appears |
|---|---|---|---|
| 198 | 198 | DataMeet, 2012 map of the 198-ward BBMP | Older bills (`old_ward_scheme`, `ward_scheme_on_bill`) |
| 243 | 243 | DataMeet, 2022 delimitation | Bills |
| 225 | 225 | OpenCity, BBMP Final Wards Map 2023 | Bills |
| 369 | 369 | OpenCity, GBA 2025 | `ward_key` everywhere. The site's wards |
| special | — | None: a BBMP department, not a place | Bills |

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

### Steps

1. **Read the maps, never change them.** Files in `data/boundaries/`. Their
   SHA-256 is stored in the JSON. A test fails if a file changes.
2. **Project before measuring.** Lon/lat (WGS 84) to UTM zone 43N
   (EPSG:32643), in metres. Areas are never taken in degrees.
3. **Repair broken shapes** with `shapely.make_valid`. 44 shapes were invalid.
   Each one is logged.
4. **Intersect** every old ward with every 2025 ward it touches.
5. **Slivers.** A piece under 100 m² *and* under 0.01% of the old ward is a
   drawing mismatch along a shared border. Its area goes to the old ward's
   largest piece (`artefact_area_m2` on that row). 1,689 slivers, 11,703 m² in
   all. Nothing is dropped.
6. **Area share** = piece area ÷ old ward area (`hist_overlap_pct`). The
   `OUTSIDE_369` row takes the rest, so each old ward's shares add to 1.
7. **Narrow overlaps (xw-v2).** A piece under 10 m wide on average gets no
   money. Its share goes to the old ward's other pieces inside the city. See
   the next section.
8. **Weight** (`allocation_weight`) = the area share after step 7. Each old
   ward's weights, `OUTSIDE_369` included, still add to exactly 1.
9. **Band** each row by its area share: full containment (99.9%+),
   near-complete (95%+), majority (over 50%), secondary. Bands describe a
   row. They never decide money or listing. Majority and above is "primary
   ward attribution" on the site.

### Narrow overlaps: the 10 m rule (xw-v2)

Agreed with Mridhula, 11 Dec 2026. Code: `ped/crosswalk.py` (`MIN_WIDTH_M`).

**Why slivers occur.** Each ward map was drawn by a different team, at a
different time, at a different scale. Where two maps show the same border,
their lines rarely sit exactly on top of each other. Laid one over the other,
they leave thin strips along the border. A strip like that is two lines that
disagree by a few metres. It is not land that the old ward and the new ward
really share.

**How width is measured.** Mean width of a piece = 2 × area ÷ perimeter, in
metres (UTM 43N). For a long thin strip this is close to its true width. For
a compact shape it is smaller than the true width, so the rule leans towards
keeping compact pieces.

**The rule.** A piece with mean width under 10 m gets `allocation_weight` 0
and `excluded_reason` = `under_10m_wide`. Its row stays, with its area, area
share and width, for audit. It is also logged in `repairs_xw-v2.csv`.

**Redistribution.** For an old ward with in-city pieces *i* (area shares
*s<sub>i</sub>*):

    weight_i = s_i × (Σ s, all in-city pieces) ÷ (Σ s, kept pieces)    for a kept piece
    weight_i = 0                                                          for an excluded piece

The `OUTSIDE_369` share is not changed. If every in-city piece of an old ward
is narrow, the largest one is kept, so no old ward loses all its successors.
No money is dropped. Each work's rupees still add up exactly
(`ped/allocation.py`).

**Result.** 1,135 of 3,666 in-city pieces are excluded. All are under 2% of
their old ward. 4 are 1% or more:

| Old ward | 2025 ward | Share of old ward | Mean width | Money it carried in xw-v1 |
|---|---|---:|---:|---:|
| 198-135 Padarayanapura | west-85 Adi Chunchanagiri Ward | 1.54% | 6.4 m | ₹0 |
| 198-138 Chalavadipalya | central-57 Cottonpete | 1.12% | 7.0 m | ₹0 |
| 198-185 Yelchenahalli | south-5 Kane Muneshwara Ward | 1.09% | 8.9 m | ₹25.4 lakh (2 works) |
| 225-168 Nilasandra | central-27 Ambedkarnagar | 1.54% | 4.4 m | ₹1.1 lakh (2 works) |

#### Why 10 m: the sensitivity test

Script: `pipeline/crosswalk/sliver_sensitivity.py` (`pct` or `width`). It
runs the same allocation code on all 369 wards, changing only the crosswalk.
Base: xw-v1. "Money moved" counts each rupee once, out of ₹5,027 crore
split between wards.

Cut-off by share of the old ward:

| Cut-off | Pieces excluded | Of those, under 10 m wide | Money moved | Wards changing over 5% | Works listed per ward, median / max |
|---|---:|---:|---:|---:|---|
| none (xw-v1) | 0 | — | — | — | 43 / 157 |
| 0.1% | 837 | 804 | ₹2.1 cr | 5 | 34 / 127 |
| 0.5% | 1,232 | 1,106 | ₹7.5 cr | 12 | 29 / 111 |
| 1% | 1,323 | 1,131 | ₹11.7 cr | 17 | 27 / 108 |
| 2% | 1,449 | 1,135 | ₹26.3 cr | 32 | 26 / 105 |
| 5% | 1,683 | 1,135 | ₹61.1 cr | 68 | 24 / 105 |

Cut-off by mean width:

| Cut-off | Pieces excluded | Of those, 1% or more of the old ward | Money moved | Largest change in one ward | Wards changing over 5% | Works listed per ward, median / max |
|---|---:|---:|---:|---:|---:|---|
| 5 m | 935 | 1 | ₹3.1 cr | ₹0.14 cr | 5 | 33 / 128 |
| **10 m** | **1,135** | **4** | **₹4.8 cr** | **₹0.27 cr** | **8** | **31 / 127** |
| 15 m | 1,194 | 5 | ₹5.7 cr | ₹0.27 cr | 10 | 29 / 127 |

Width of all in-city pieces:

| Mean width | Pieces |
|---|---:|
| under 5 m | 929 |
| 5–10 m | 204 |
| 10–15 m | 60 |
| 15–30 m | 107 |
| 30–100 m | 421 |
| 100 m and over | 1,945 |

Reasons for 10 m:
- **Width is evidence; size is not.** A 2–5 m strip cannot be shared land.
  A share cut-off judges a piece by size only. At 2% and above it removes
  wide, real overlaps (no piece between 2% and 5% is under 10 m wide).
- **It sits where the widths thin out.** Pieces fall off steadily up to about
  10 m. From 10 m to 30 m there are few.
- **It is the cautious choice.** 10–15 m pieces could be real land or a road
  drawn on its centre line in one map and its edge in the other. When unsure,
  the money stays where the maps put it.
- **It moves little.** Less than half the money of a 1% cut-off.

#### Before and after (xw-v1 → xw-v2)

| Check | xw-v1 | xw-v2 |
|---|---:|---:|
| Split between wards | ₹50,269,700,053 | ₹50,269,700,067 |
| City-wide offices | ₹38,688,223,499 | ₹38,688,223,499 |
| No ward we can use | ₹398,496,190 | ₹398,496,176 |
| Distinct works giving a ward money | 3,431 | 3,431 |
| Work listings across all wards | 18,144 | 13,448 |
| Wards with ₹0 | 0 | 0 |
| Old wards with no successor | 0 | 0 |

The ward total moves by ₹14 of rounding (each work's rupees are re-split to
the rupee). Every ward's listed shares and sector totals add to its total.

Wards whose total changed by more than 5%. All lose money from narrow strips
of one or two old wards:

| 2025 ward | xw-v1 | xw-v2 | Change | Works listed | Main source of the change |
|---|---:|---:|---:|---|---|
| west-5 Rajeshwarinagar | ₹6.8 lakh | ₹2.8 lakh | −58% | 6 → 3 | 198-69 strip |
| west-7 Rajagopala Nagara | ₹7.2 lakh | ₹4.1 lakh | −44% | 6 → 2 | 198-69 strip |
| north-64 Yeshwanthpura | ₹14.6 lakh | ₹11.9 lakh | −19% | 8 → 7 | 198-45 strip |
| west-8 Hegganahalli | ₹6.2 lakh | ₹5.2 lakh | −17% | 7 → 4 | 198-69 strip |
| west-4 Parvathi Nagar | ₹14.1 lakh | ₹11.8 lakh | −17% | 9 → 4 | 198-38, 198-69 strips |
| central-13 Krishnaiahnapalya | ₹1.86 cr | ₹1.69 cr | −9% | 68 → 38 | 198-57 strip |
| west-96 Kathriguppe | ₹39.7 lakh | ₹37.2 lakh | −6% | 18 → 9 | 198-162 strip |
| west-1 Nagasandra | ₹90.8 lakh | ₹85.5 lakh | −6% | 55 → 18 | 225-26 strip |

Large % changes are on wards with little money. No ward gains or loses more
than ₹0.27 crore.

Areas and streets named in work descriptions follow the works list. Across
all wards: areas 6,020 → 4,199, streets 3,257 → 2,317 (ward-name pairs).
15 wards that showed some now show none; they still list works.

#### Regression tests

`tests/test_crosswalk.py`: narrow pieces get weight 0 and a reason; wider
pieces keep weight; no old ward loses all successors; weights follow the
redistribution formula; `OUTSIDE_369` unchanged; bands follow area share;
every repair and exclusion logged; xw-v1 kept; rebuild identical.
`tests/test_allocation.py`: a weight-0 piece gets no rupees and no listing,
and the work's rupees still add up; every rupee in one bucket; ward totals =
listed shares = sector totals. `tests/test_mcp.py`: site, connector and
team files give the same figures for all 369 wards.

### Limits

- **Area is not location.** A ward's share is a guess by area. A work may sit
  in just one part of its old ward.
- **The old maps are not official BBMP files.** 198 and 243 are DataMeet
  copies (CC BY-SA 2.5 IN); 225 is OpenCity's copy of the 2023 map.
- **A ward number needs its map.** A bill with no ward map, or a number not on
  its map, is not guessed. Its money stays "no ward we can use".
- **The 10 m rule can exclude real land.** A narrow piece that is truly
  shared (a thin strip of a park or a road) gets no money. Its money goes to
  the same old ward's other pieces. The 4 excluded pieces of 1% or more are
  listed above for review.
- **Mean width is an estimate.** 2 × area ÷ perimeter fits long thin strips.
  It is lower than the true width for compact or ragged pieces.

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

### 01_acs

- **Download:** [`processed/01_acs.csv`](processed/01_acs.csv)
- **Each row is an assembly constituency (AC).**
- **Rows in this build:** 28
- **Data as of:** OpenCity GBA 369-ward map (2025); copy of 28 Oct 2026
- **Source:** OpenCity GBA 369-ward map (2025)
- **Derives from:** —
- **review_status:** public map
- **Key:** `ac_no`

| Column | Type | Description |
|---|---|---|
| `ac_no` | text | Assembly constituency number. Primary key. |
| `ac_name` | text | AC name in English. |
| `ac_name_kn` | text | AC name in Kannada. |
| `corporation` | text | City corporation(s) holding the AC's wards, pipe-separated. An AC can span two corporations (e.g. 155 Dasarahalli: West and North). Format: North, East, Central, South, West; pipe-separated. |
| `wards` | integer | Number of 2025 wards in the AC. |
| `area_km2` | number | Sum of ward areas. Format: km². |
| `ward_keys` | text | The AC's ward_keys, pipe-separated. |
| `review_status` | text | How far this row has been checked. See [review_status](#review_status). |

### 02_wards

- **Download:** [`processed/02_wards.csv`](processed/02_wards.csv)
- **Each row is a 2025 ward (369-ward GBA map).**
- **Rows in this build:** 369
- **Data as of:** same
- **Source:** OpenCity GBA 369-ward map (2025)
- **Derives from:** —
- **review_status:** public map
- **Key:** `ward_key`

| Column | Type | Description |
|---|---|---|
| `ward_key` | text | 2025 ward id. Primary key. Corporation + ward number. Format: e.g. central-1. |
| `corporation` | text | City corporation. Allowed: `North`, `East`, `Central`, `South`, `West`. |
| `ward_no` | integer | Ward number inside its corporation. Not unique city-wide. |
| `ward_name` | text | Ward name in English. |
| `ward_name_kn` | text | Ward name in Kannada. |
| `ac_no` | text | AC the ward belongs to. Joins 01_acs. |
| `ac_name` | text | AC name. |
| `zone` | text | Administrative zone name. |
| `area_km2` | number | Ward area. Format: km². |
| `centroid_lat` | number | Centre point of the ward, latitude. For labels and zoom only. Format: WGS84. |
| `centroid_lon` | number | Centre point of the ward, longitude. Format: WGS84. |
| `review_status` | text | How far this row has been checked. See [review_status](#review_status). |

### 03_ward_boundaries

- **Download:** [`processed/03_ward_boundaries.csv`](processed/03_ward_boundaries.csv)
- **Each row is the outline of one 2025 ward.**
- **Rows in this build:** 369
- **Data as of:** same
- **Source:** OpenCity GBA 369-ward map (2025)
- **Derives from:** —
- **review_status:** public map
- **Key:** `ward_key`

| Column | Type | Description |
|---|---|---|
| `ward_key` | text | Joins 02_wards. |
| `boundary_wkt` | text | Ward outline as WKT MULTIPOLYGON, longitude first. Public map, not extracted by us. Format: WGS84 (EPSG:4326). |
| `review_status` | text | How far this row has been checked. See [review_status](#review_status). |

### 04_old_ward_overlap

- **Download:** [`processed/04_old_ward_overlap.csv`](processed/04_old_ward_overlap.csv)
- **Each row is one old ward × one 2025 ward that it overlaps.**
- **Rows in this build:** 2,220
- **Data as of:** maps as above; computed 31 Oct 2026
- **Source:** DataMeet Bangalore ward maps (198 and 243 wards), OpenCity BBMP Final Wards Map – 2023 (225 wards), OpenCity GBA 369-ward map (2025)
- **Derives from:** —
- **review_status:** derived by rule
- **Key:** none (several rows per work)

| Column | Type | Description |
|---|---|---|
| `old_scheme` | text | Which old ward map the old ward number belongs to. Bills carry an old ward number; it means nothing without the scheme. Allowed: `198`, `225`, `243`. |
| `old_ward_no` | text | Old ward number in that scheme. |
| `old_ward_name` | text | Old ward name. |
| `ward_key` | text | 2025 ward that overlaps the old ward. Joins 02_wards. |
| `pct_of_old_ward` | number | Share of the OLD ward's area that lies in this 2025 ward. Drives the more-than-half rule. Format: 0-100. |
| `pct_of_new_ward` | number | Share of the 2025 ward's area covered by this old ward. Format: 0-100. |
| `old_ward_outside_city_pct` | number | Share of the old ward that no 2025 ward covers. Format: 0-100. |
| `review_status` | text | How far this row has been checked. See [review_status](#review_status). |

### 05_works

- **Download:** [`processed/05_works.csv`](processed/05_works.csv)
- **Each row is a work: a job number, split by ward scheme where one number is two works.**
- **Rows in this build:** 4,666
- **Data as of:** bills to 31 Dec 2026; documents read to 2 Jan 2027
- **Source:** BBMP IFMS bills and payments, BBMP work documents (PDF scans), read by a model (Gemini)
- **Derives from:** blr-municipal-accounts
- **review_status:** derived by rule
- **Key:** `work_key`
- **Dropped: `category`** (19 Nov 2026). The site's work files carry a finer category from an older list. It is unverified and can disagree with `sector`, so it is left out. Use `sector`.

| Column | Type | Description |
|---|---|---|
| `work_key` | text | Work id. Primary key. The job number, plus '~scheme' when one job number is used by two works on different ward maps. Format: e.g. 062-23-000001 or 001-23-000001~198. |
| `job_number` | text | BBMP job number: old ward - financial year - serial. NOT unique on its own. Format: NNN-YY-NNNNNN. |
| `sector` | text | Sector used on the platform. Footpaths are inside roads. Allowed: `roads`, `drains`, `streetlights`, `water`, `parks`, `lakes`. |
| `title` | text | Work name as written on the bills. |
| `status` | text | paid = bills paid, no completion record; finished = completion recorded; guarantee = finished and repair period (DLP) still running. DLP is a repair duty, not construction. Allowed: `paid`, `finished`, `guarantee`. |
| `contractor` | text | Contractor name. Completed from documents where the payment system cut it. |
| `contractor_name_cut_in_source` | yes/no | The payment system cut the name and we could not complete it. |
| `paid_rs` | integer | Total gross amount of paid bills. Format: rupees. |
| `bills_paid` | integer | Number of paid bills. |
| `bills_unpaid` | integer | Bills recorded with no payment date yet. |
| `completion_date` | date (YYYY-MM-DD) | Date on the completion certificate. Format: YYYY-MM-DD. |
| `dlp_end_date` | date (YYYY-MM-DD) | End of the defect liability (repair) period. Format: YYYY-MM-DD. |
| `dlp_source` | text | documented = printed on a document; calculated = completion date + repair period from the agreement. Allowed: `documented`, `calculated`. |
| `repair_period` | text | Repair period stated in the agreement. |
| `time_allowed` | text | Time allowed to finish the work, as stated. |
| `tender_number` | text | Tender number linked to the work: eProc up to 2022-23, KPPP from 2023-24. Blank = not linked. Blank does NOT mean the work had no tender. Format: e.g. BBMP/2022-23/OW/WORK_INDENT51940. |
| `tender_link_method` | text | How the tender was linked. |
| `tender_link_confidence` | text | Confidence of the tender link. Show low as a candidate, never as fact. Allowed: `high`, `medium`, `low`. |
| `tender_kppp_url` | text | Link to the tender page, when known. Format: URL. |
| `old_ward_scheme` | text | Ward map of the old ward on the bills. 'special' is a BBMP department (CE Lakes, CE Major Roads ...), not a place: such works have no ward. Allowed: `198`, `225`, `243`, `special`. |
| `old_ward_no` | text | Old ward number on the bills. |
| `old_ward_name` | text | Old ward name on the bills. |
| `old_zone` | text | Zone on the bills. |
| `lake_name` | text | Lake the work belongs to (lakes only). |
| `owned_by_ac` | text | AC(s) of the wards that hold more than half of the work's old ward (primary ward attribution). Blank = no ward holds more than half, or no ward (special scheme, or old ward outside the 2025 map). Format: pipe-separated ac_no. |
| `location_level` | text | Finest place we can show. segment = at least one road line passes the checks in 09; ward = show in the ward list only. Allowed: `segment`, `ward`. |
| `has_tender_link` | yes/no | Chain link 1: a tender is linked. |
| `has_start_record` | yes/no | Chain link 2: work order, agreement or start date on file. |
| `has_paid_bill` | yes/no | Chain link 3: at least one bill paid. |
| `has_completion_date` | yes/no | Chain link 4: completion date on file. |
| `has_dlp_end_date` | yes/no | Chain link 5: repair-period end date on file. |
| `has_full_story` | yes/no | All five chain links present: tender to repair period. |
| `missing_notes` | text | What is missing and how to word it. |
| `key_warning` | text | Set when the job number is shared by two works. Read before joining on job_number. |
| `review_status` | text | How far this row has been checked. See [review_status](#review_status). |

### 06_work_wards

- **Download:** [`processed/06_work_wards.csv`](processed/06_work_wards.csv)
- **Each row is one work × one 2025 ward it gives money to: the ward gets the share of the work's paid amount that matches the share of the work's old ward that lies in it (ped/allocation.py, 11 Dec 2026). Every work a ward lists is here.**
- **Rows in this build:** 14,743
- **Data as of:** work list from bills to 31 Dec 2026
- **Source:** BBMP IFMS bills and payments
- **Derives from:** blr-municipal-accounts
- **review_status:** derived by rule
- **Key:** `work_key`, `ward_key`

| Column | Type | Description |
|---|---|---|
| `work_key` | text | Joins 05_works. |
| `ward_key` | text | A 2025 ward that overlaps the work's old ward. Joins 02_wards. |
| `ac_no` | text | AC of that ward. |
| `hist_ward_id` | text | The work's old ward, with its map: '198-104'. Joins 15_ward_crosswalk. |
| `pct_of_old_ward_in_this_ward` | number | Share of the work's old ward that lies in this ward, by polygon area (15_ward_crosswalk). Area only; it says nothing about where the work was. Format: 0-100. |
| `overlap_band` | text | full_containment (99.9%+), near_complete (95%+), majority (over 50%) or secondary. Description only. |
| `primary_ward_attribution` | yes/no | yes when this ward holds more than half of the old ward (site: 'Primary ward attribution'); no = 'Additional estimated expenditure'. Both are estimates. |
| `attributed_rs` | integer | Rupees of this work placed in this ward, by area share. Adds up to the ward's combined estimated expenditure. |
| `paid_rs_full` | integer | The work's full paid amount, for context. Not this ward's spending. |
| `review_status` | text | How far this row has been checked. See [review_status](#review_status). |

### 07_work_timeline

- **Download:** [`processed/07_work_timeline.csv`](processed/07_work_timeline.csv)
- **Each row is one dated event of a work (sanction, tender, order, agreement, start, completion, repair period, bill).**
- **Rows in this build:** 23,502
- **Data as of:** bills to 31 Dec 2026; documents read to 2 Jan 2027
- **Source:** BBMP IFMS bills and payments, BBMP work documents (PDF scans), read by a model (Gemini), KPPP tenders
- **Derives from:** blr-municipal-accounts, blr-tenders-bids
- **review_status:** per row
- **Key:** none (several rows per work)

| Column | Type | Description |
|---|---|---|
| `work_key` | text | Joins 05_works. |
| `event` | text | Event type. Allowed: `sanction`, `tender`, `award`, `work_order`, `agreement`, `start`, `completion`, `dlp_from`, `dlp_to`, `bill`. |
| `date` | date (YYYY-MM-DD) | Event date. Format: YYYY-MM-DD. |
| `label` | text | Plain label for the event. |
| `value_rs` | integer | Amount tied to the event (work order value, agreement value, final cost, bill amount). Format: rupees. |
| `note` | text | Extra detail, such as work order number or signer. |
| `source_slot` | text | BBMP document slot code. See README for the slot list. Format: e.g. WO-7, WB-CC. |
| `source_document` | text | Document type in words. |
| `source_file` | text | File name, or IFMS bill number for bills. |
| `source_url` | text | Link to the BBMP file (accounts.bbmp.gov.in). Some links may not open. Format: URL. |
| `method` | text | How the date was obtained. |
| `confidence` | text | Confidence where set. 'none' = set, but no level given (some sanction orders). Allowed: `high`, `medium`, `low`, `none`. |
| `ai_extracted` | yes/no | Read by a model. |
| `auto_checked` | yes/no | Passed an automatic check. |
| `auto_check` | text | Which check. |
| `human_reviewed` | yes/no | Checked by a person. |
| `reviewed_by` | text | Reviewer, when reviewed. |
| `reviewed_on` | date (YYYY-MM-DD) | Review date. Format: YYYY-MM-DD. |
| `review_status` | text | How far this row has been checked. See [review_status](#review_status). |

### 08_bills

- **Download:** [`processed/08_bills.csv`](processed/08_bills.csv)
- **Each row is one paid bill of a work.**
- **Rows in this build:** 9,342
- **Data as of:** bills to 31 Dec 2026 (first 19 Aug 2022)
- **Source:** BBMP IFMS bills and payments
- **Derives from:** blr-municipal-accounts
- **review_status:** source record
- **Key:** none (several rows per work)

| Column | Type | Description |
|---|---|---|
| `work_key` | text | Joins 05_works. Twin job numbers are split by the ward scheme on the bill. |
| `job_number` | text | Job number on the bill. |
| `bill_type` | text | Bill type. Format: Running, First and Final, Second and Final ... Sixth and Final, Final, Mobilisation Advance. |
| `payee` | text | Payee as recorded (IFMS code + name). |
| `gross_rs` | integer | Gross bill amount. Format: rupees. |
| `net_rs` | integer | Amount after deductions. Format: rupees. |
| `deductions_rs` | integer | Deductions. Format: rupees. |
| `paid` | yes/no | yes = has an RTGS payment date. |
| `rtgs_date` | date (YYYY-MM-DD) | Payment date. Format: YYYY-MM-DD. |
| `rtgs_number` | text | Payment reference. |
| `budget_head` | text | Budget head code and name. |
| `ward_scheme_on_bill` | text | Ward map of the ward on the bill. Allowed: `198`, `225`, `243`, `special`. |
| `ward_no_on_bill` | text | Old ward number on the bill. |
| `ward_name_on_bill` | text | Old ward name on the bill. |
| `zone_on_bill` | text | Zone on the bill. |
| `work_order_date_ifms` | date (YYYY-MM-DD) | Work order date in IFMS. The IFMS work order number is a counter, not the real work order; use 07 for that. Format: YYYY-MM-DD. |
| `work_description_on_bill` | text | Work description on the bill. |
| `review_status` | text | How far this row has been checked. See [review_status](#review_status). |

### 09_road_segments

- **Download:** [`processed/09_road_segments.csv`](processed/09_road_segments.csv)
- **Each row is one road stretch printed on a Road History sheet.**
- **Rows in this build:** 9,600
- **Data as of:** documents read to 2 Jan 2027; OSM 30 Oct 2026
- **Source:** BBMP work documents (PDF scans), read by a model (Gemini), OpenStreetMap streets
- **Derives from:** —
- **review_status:** per row
- **Key:** none (several rows per work)

| Column | Type | Description |
|---|---|---|
| `work_key` | text | Joins 05_works. |
| `job_number` | text | Job number on the Road History file. |
| `source_read` | text | Id of the Road History read (job__file-number). |
| `sheet_no` | integer | Sheet within the PDF. One PDF can hold several sheets. |
| `segment_no_in_sheet` | integer | Row number of the stretch on the sheet. |
| `sheet_street_id` | text | BBMP street id from section 3 of the sheet. Names the work's primary road only. |
| `sheet_segment_no` | text | Segment number printed on the sheet (ward/S-street/series). |
| `sheet_street_name` | text | Street name printed on the sheet. Does not reliably match map names. |
| `sheet_ward_no` | text | Ward number printed on the sheet (old scheme). |
| `sheet_ward_name` | text | Ward name printed on the sheet. |
| `sheet_landmark` | text | Landmark printed on the sheet. |
| `from_landmark` | text | Start landmark of the stretch. |
| `to_landmark` | text | End landmark of the stretch. |
| `work_type` | text | Work-type tick box. 'Others' means read other_work. |
| `other_work` | text | Work type when 'Others' is ticked. |
| `start_lat` | number | Start point latitude. Format: WGS84. |
| `start_lon` | number | Start point longitude. Format: WGS84. |
| `end_lat` | number | End point latitude. Format: WGS84. |
| `end_lon` | number | End point longitude. Format: WGS84. |
| `printed_length_m` | number | Length printed on the sheet. Format: metres. |
| `measured_length_m` | number | Straight-line distance between start and end. Format: metres. |
| `length_ratio` | number | measured / printed. |
| `check_length_ok` | yes/no | Ratio between 0.30 and 1.20. |
| `check_in_bengaluru` | yes/no | Both points fall in the Bengaluru box. |
| `check_near_work_wards` | yes/no | Midpoint inside, or within 300 m of, a 2025 ward the work's old ward overlaps. 'no' often means the sheet belongs to another work with the same job number, or bad coordinates. |
| `twin_job_number_resolved` | yes/no | Only for job numbers shared by two works: whether the stretch could be given to one of them by place. |
| `ward_key_at_midpoint` | text | 2025 ward that contains the midpoint. |
| `ac_no_within_300m` | text | AC the midpoint falls in, or within 300 m of. |
| `osm_street_name` | text | OpenStreetMap street the stretch runs along, when matched. |
| `osm_highway` | text | OSM road class. |
| `osm_share_on_street` | number | Share of the stretch on that street. Format: 0-1. |
| `check_on_osm_street` | yes/no | 80% of the stretch lies within 10 m of a street running the same way. |
| `draw_on_map` | yes/no | Our suggestion: draw when length OK, in Bengaluru and near the work's wards. |
| `review_status` | text | How far this row has been checked. See [review_status](#review_status). |

### 10_documents

- **Download:** [`processed/10_documents_part01.csv`](processed/10_documents_part01.csv), [`processed/10_documents_part02.csv`](processed/10_documents_part02.csv), [`processed/10_documents_part03.csv`](processed/10_documents_part03.csv)
- **Each row is one BBMP document file listed for a work.**
- **Rows in this build:** 167,376
- **Data as of:** document lists from bills to 31 Dec 2026
- **Source:** BBMP IFMS bills and payments, BBMP job codes workbook (document lists)
- **Derives from:** blr-municipal-accounts
- **review_status:** source record
- **Key:** none (several rows per work)

| Column | Type | Description |
|---|---|---|
| `work_key` | text | Joins 05_works. |
| `slot` | text | BBMP slot code from the file name. See 'Document slots'. WO-11/12/13 (PAN, GST, licences) are removed, also when filed under another slot. |
| `document_type` | text | Document type in words. |
| `file_name` | text | BBMP file name. |
| `url` | text | BBMP file link (accounts.bbmp.gov.in). Some links may not open. Format: URL. |
| `looks_empty` | yes/no | File name marks a placeholder (e.g. ಖಾಲಿ, 'Not App'). |
| `review_status` | text | How far this row has been checked. See [review_status](#review_status). |

### 11_funding_and_origin

- **Download:** [`processed/11_funding_and_origin.csv`](processed/11_funding_and_origin.csv)
- **Each row is one budget head that paid a work, or one 'who asked for it' line from its sanction order.**
- **Rows in this build:** 5,062
- **Data as of:** bills to 31 Dec 2026; documents read to 2 Jan 2027
- **Source:** BBMP IFMS bills and payments, BBMP work documents (PDF scans), read by a model (Gemini)
- **Derives from:** blr-municipal-accounts
- **review_status:** per row
- **Key:** none (several rows per work)
- **Who asked: re-read by Gemini (applied 20 Nov 2026).** A second Gemini run re-read the 506 sanction papers that give a 'who asked' line. Each paper was read twice. A line is kept only where both passes agree on the group and find the quote on the page. `reason` is that quote, in English. Administrator and Commissioner approvals are left out: they approve, they do not ask. A person has not checked these rows.

| Column | Type | Description |
|---|---|---|
| `work_key` | text | Joins 05_works. |
| `kind` | text | budget_head = which budget paid; who_asked = who asked for the work, from the sanction order. Allowed: `budget_head`, `who_asked`. |
| `code` | text | Budget head code. Format: e.g. P3877. |
| `name_official` | text | Official budget head name. |
| `name_plain` | text | Budget head in plain words. |
| `nagarothana_scheme` | yes/no | Paid from the state's Nagarothana grants. |
| `who_asked` | text | Who asked for the work (citizens, elected representative, budget, engineers, state order...). |
| `reference` | text | Reference printed on the sanction order (may be Kannada). |
| `reason` | text | The words on the sanction order that say who asked, in English. |
| `source_slot` | text | Slot of the source document. |
| `source_document` | text | Source document type. |
| `source_file` | text | Source file name. |
| `source_url` | text | Source link. Format: URL. |
| `review_status` | text | How far this row has been checked. See [review_status](#review_status). |

### 12_upcoming_tenders

- **Download:** [`processed/12_upcoming_tenders.csv`](processed/12_upcoming_tenders.csv)
- **Each row is one awarded tender × one 2025 ward it is placed in; or one corporation row when no ward could be placed.**
- **Rows in this build:** 554
- **Data as of:** awarded 1 Apr 2026 – 1 Jan 2027 (2 Jan 2027 copy)
- **Source:** KPPP tenders, KPPP tender files (time allowed, repair period), read by a model
- **Derives from:** blr-tenders-bids
- **review_status:** per row
- **Key:** none (several rows per work)

| Column | Type | Description |
|---|---|---|
| `tender_number` | text | KPPP tender number. Not unique per row: one tender placed in several wards has one row per ward. |
| `title` | text | Tender title. |
| `sectors` | text | Sector(s) of the tender. |
| `issuer` | text | Issuing body. |
| `issuer_corporation` | text | Corporation that issued it. bbmp = the old single corporation. Allowed: `north`, `east`, `central`, `south`, `west`, `bbmp`. |
| `published_date` | date (YYYY-MM-DD) | Tender published. Format: YYYY-MM-DD. |
| `awarded_date` | date (YYYY-MM-DD) | Tender awarded. All rows are awarded tenders (1 May - 31 Oct 2026). Format: YYYY-MM-DD. |
| `contractor` | text | Winner. KPPP lists the winner only; never infer bidder counts. |
| `value_rs` | integer | Tender value, when known. Format: rupees. |
| `completion_days` | integer | Contract duration in days. |
| `completion_text` | text | Duration as printed. |
| `completion_source` | text | Where the duration was read. |
| `dlp_days` | integer | Repair period in days. |
| `start_date` | date (YYYY-MM-DD) | Start date, only when a record supports it. Format: YYYY-MM-DD. |
| `kppp_url` | text | Tender page. Format: URL. |
| `tender_files_read` | yes/no | Tender files were read for the duration. |
| `ai_extracted` | yes/no | Read by a model. |
| `auto_checked` | yes/no | Passed an automatic check. |
| `human_reviewed` | yes/no | Checked by a person. |
| `review_status` | text | How far this row has been checked. See [review_status](#review_status). |
| `place_level` | text | ward = placed in a ward (inferred); corporation = no ward could be placed, show at corporation level. Allowed: `ward`, `corporation`. |
| `ward_key` | text | Ward the tender is placed in. Joins 02_wards. |
| `ac_no` | text | AC of that ward. |
| `ward_share_pct` | number | Share of the tender's named old ward that falls in this ward. Format: 0-100. |
| `placement_method` | text | How the ward was placed (KPPP place list + area overlap). |
| `placement_confidence` | text | 'inferred' for ward rows. Blank for corporation rows. Format: inferred. |
| `why_not_placed` | text | Reason, for corporation-level rows. |

### 13_coverage

- **Download:** [`processed/13_coverage.csv`](processed/13_coverage.csv)
- **Each row is one AC × one sector: what the data holds and what is missing.**
- **Rows in this build:** 196
- **Data as of:** built with the site
- **Source:** Built from the other files
- **Derives from:** blr-municipal-accounts, blr-tenders-bids
- **review_status:** derived by rule
- **Key:** `ac_no`, `sector`

| Column | Type | Description |
|---|---|---|
| `ac_no` | text | AC. |
| `sector` | text | Sector, or 'all'. |
| `works_listed_in_ac` | integer | Works listed on any ward of the AC (including not-counted ones). |
| `works_owned_by_ac` | integer | Works where an AC ward holds more than half of the old ward. |
| `attributed_rs_in_ac` | integer | Rupees placed in this AC's wards by area share (ped/allocation.py), for works listed in the AC. Format: rupees. |
| `owned_with_map_line` | integer | Owned works with location_level = segment. |
| `owned_with_tender_link` | integer | Owned works with a tender link. |
| `owned_with_completion_date` | integer | Owned works with a completion date. |
| `owned_with_dlp_end` | integer | Owned works with a repair-period end date. |
| `owned_with_full_story` | integer | Owned works with all five chain links. |
| `upcoming_tenders_distinct` | integer | Distinct awarded tenders placed in the AC's wards. |
| `upcoming_tender_ward_placements` | integer | Tender x ward rows in the AC. Higher than distinct: one tender can name several wards. |
| `status` | text | All rows are internal working figures. Not in NUMBERS.md; not for quoting outside. |
| `review_status` | text | How far this row has been checked. See [review_status](#review_status). |

### 14_allocation

- **Download:** [`processed/14_allocation.csv`](processed/14_allocation.csv)
- **Each row is one work × one financial year of its bills × one place its money goes: a 2025 ward, a city-wide office, or unallocated. allocated_rs adds back to the year's bills exactly.**
- **Rows in this build:** 22,325
- **Data as of:** built with the site
- **Source:** Built from the other files
- **Derives from:** blr-municipal-accounts
- **review_status:** derived by rule
- **Key:** none (several rows per work)

| Column | Type | Description |
|---|---|---|
| `work_key` | text | Joins 05_works. |
| `job` | text | BBMP job number. |
| `sector` | text | Sector of the work. |
| `status` | text | Work status. |
| `fy` | text | Indian financial year of the bill payments, e.g. 2023-24. |
| `paid_rs_fy` | integer | Bills paid for this work in this financial year, rupees. |
| `bucket` | text | ward, city_wide_office or unallocated. |
| `reason` | text | Why unallocated: outside_369 (part of the old ward outside the 2025 outline), no_ward_map, no_ward_number, ward_not_on_map. city_wide_office for that bucket. Empty for ward rows. |
| `ward_key` | text | 2025 ward receiving the money (ward rows only). Joins 02_wards. |
| `corporation` | text | Corporation of that ward. |
| `hist_ward_id` | text | The work's old ward, with its map: '198-104'. Joins 15_ward_crosswalk. |
| `allocation_weight` | number | Share of the old ward's area this row stands for (0 to 1). |
| `hist_overlap_pct` | number | allocation_weight as a percentage. |
| `overlap_band` | text | full_containment (99.9%+), near_complete (95%+), majority (over 50%) or secondary. Description only; it decides nothing. |
| `allocated_rs` | integer | Rupees placed here: paid_rs_fy × weight, rounded by largest remainder so rows add to paid_rs_fy. |
| `mapping_version` | text | Crosswalk version. |
| `review_status` | text | How far this row has been checked. See [review_status](#review_status). |

### 15_ward_crosswalk

- **Download:** [`processed/15_ward_crosswalk.csv`](processed/15_ward_crosswalk.csv)
- **Each row is one old ward (198, 225 or 243 map) × one 2025 ward it overlaps, plus one OUTSIDE_369 row per old ward. allocation_weight adds to 1 per old ward. Built by pipeline/crosswalk/build_crosswalk.py; method in data/crosswalk/METHOD.md.**
- **Rows in this build:** 4,332
- **Data as of:** built with the site
- **Source:** Built from the other files
- **Derives from:** blr-municipal-accounts
- **review_status:** derived by rule
- **Key:** none (several rows per work)

| Column | Type | Description |
|---|---|---|
| `hist_boundary_version` | text | Old ward map: 198, 225 or 243. |
| `hist_ward_id` | text | '198-104': map and number. |
| `hist_ward_no` | text | Old ward number. |
| `hist_ward_name` | text | Old ward name as on its map. |
| `current_boundary_version` | text | 369 (GBA 2025). |
| `current_ward_id` | text | 2025 ward key, or OUTSIDE_369. |
| `current_ward_no` | text | 2025 ward number. |
| `current_ward_name` | text | 2025 ward name. |
| `current_corporation_id` | text | Corporation id on the 2025 map. |
| `current_corporation_name` | text | Corporation. |
| `hist_area_m2` | number | Old ward area, square metres (UTM 43N), after shape repair. |
| `current_area_m2` | number | 2025 ward area, square metres. |
| `intersection_area_m2` | number | Area shared by both, square metres. For OUTSIDE_369: area of the old ward outside the 2025 outline. |
| `artefact_area_m2` | number | Slivers under 100 m² and 0.01% of the old ward, added to its largest piece. |
| `hist_overlap_pct` | number | Shared area as % of the old ward. Geography only: the allocation weight can be larger (see excluded_reason). |
| `current_overlap_pct` | number | Shared area as % of the 2025 ward. |
| `mean_width_m` | number | Mean width of the shared area, metres: 2 x area / perimeter. Blank for OUTSIDE_369. |
| `excluded_reason` | text | under_10m_wide when the overlap is narrower than 10 m on average and gets no money; blank otherwise. The row is kept for audit. |
| `allocation_weight` | number | Share of the old ward's money placed in this 2025 ward. 0 for a narrow overlap; its share goes to the old ward's other in-city pieces, pro rata. |
| `overlap_band` | text | Band of hist_overlap_pct (full / near-complete / majority / secondary). Description only; majority and above = primary ward attribution. |
| `mapping_type` | text | full_containment, partial_overlap, or for OUTSIDE_369 rows unresolved (some area outside) / none. |
| `mapping_version` | text | Crosswalk version. |
| `boundary_source` | text | Where the old ward map came from. |
| `review_status` | text | How far this row has been checked. See [review_status](#review_status). |

### 16_ward_allocation

- **Download:** [`processed/16_ward_allocation.csv`](processed/16_ward_allocation.csv)
- **Each row is one 2025 ward × sector × overlap band: works listed and rupees attributed. Sum over a ward = the ward's estimated total. A work listed in several wards appears in each.**
- **Rows in this build:** 2,056
- **Data as of:** built with the site
- **Source:** Built from the other files
- **Derives from:** blr-municipal-accounts
- **review_status:** derived by rule
- **Key:** none (several rows per work)

| Column | Type | Description |
|---|---|---|
| `ward_key` | text | Joins 02_wards. |
| `ward_name` | text | 2025 ward name. |
| `corporation` | text | Corporation. |
| `sector` | text | Sector. |
| `overlap_band` | text | Band. Description only. |
| `works_listed` | integer | Works in this ward, sector and band. Not split. |
| `attributed_rs` | integer | Rupees attributed to this ward, by area share. |
| `paid_rs_full` | integer | Full paid value of those works, for context. Not this ward's spending. |
| `review_status` | text | How far this row has been checked. See [review_status](#review_status). |

### 17_allocation_reconciliation

- **Download:** [`processed/17_allocation_reconciliation.csv`](processed/17_allocation_reconciliation.csv)
- **Each row is one bucket × reason × sector × financial year. The rs column adds to the city total (NUMBERS.md N12).**
- **Rows in this build:** 83
- **Data as of:** built with the site
- **Source:** Built from the other files
- **Derives from:** blr-municipal-accounts
- **review_status:** derived by rule
- **Key:** none (several rows per work)

| Column | Type | Description |
|---|---|---|
| `bucket` | text | ward, city_wide_office or unallocated. |
| `reason` | text | Reason within the bucket (see 14_allocation). |
| `sector` | text | Sector. |
| `fy` | text | Financial year of the bills. |
| `rs` | integer | Rupees. |
| `review_status` | text | How far this row has been checked. See [review_status](#review_status). |

### 18_contractors

- **Download:** [`processed/18_contractors.csv`](processed/18_contractors.csv)
- **Each row is one contractor that is the main contractor of at least one work.**
- **Rows in this build:** 1,188
- **Data as of:** built with the site
- **Source:** Built from the other files
- **Derives from:** blr-municipal-accounts
- **review_status:** derived by rule
- **Key:** `contractor_id`
- Group by `contractor_id`, never by name (rule: `ped/contractors.py`).

| Column | Type | Description |
|---|---|---|
| `contractor_id` | text | The contractor number, or `name:` plus the name's letters when no number was found. |
| `contractor_number` | text | Six-digit number printed before the payee's name on the bills. Text: keep the leading zeros. The bills do not say what it is; it looks like the payment system's own payee number. |
| `name` | text | The best name we have: the most used one that does not look cut. |
| `name_status` | text | may_be_cut = every name we have stops where the payment system cuts names (20 or 40 letters). Allowed: `looks_complete`, `may_be_cut`. |
| `works` | integer | Works on which this is the main contractor (the payee paid the most). |
| `paid_rs` | integer | Gross rupees paid to this contractor on those works. |
| `other_works` | integer | Other works on which this contractor was paid, but another was paid the most. |
| `other_works_paid_rs` | integer | Gross rupees paid to this contractor on those other works. |
| `other_spellings` | text | Other spellings under the same number, separated by ` \| `. |
| `same_name_numbers` | text | Other numbers printed with the same name. Not merged: one contractor registered twice, or two contractors. |
| `review_status` | text | How far this row has been checked. See [review_status](#review_status). |

### 19_contractor_works

- **Download:** [`processed/19_contractor_works.csv`](processed/19_contractor_works.csv)
- **Each row is one contractor and one work it was paid on.**
- **Rows in this build:** 4,865
- **Data as of:** built with the site
- **Source:** Built from the other files
- **Derives from:** blr-municipal-accounts
- **review_status:** derived by rule
- **Key:** `contractor_id`, `work_key`
- Payees that are never a main contractor (mostly consultants) are not listed.

| Column | Type | Description |
|---|---|---|
| `contractor_id` | text | Joins `18_contractors`. |
| `work_key` | text | Joins `05_works`. |
| `main_contractor` | text | yes = `contractor` in `05_works` for this work. Each work has exactly one. Allowed: `yes`, `no`. |
| `paid_to_contractor_rs` | integer | Gross rupees of the work's paid bills that went to this contractor. Can be less than the work's `paid_rs`: others, such as consultants, are paid on the same work. |
| `number_from` | text | bill = printed on this work's bills; same_name = from other bills with exactly this name; none = no number found. Allowed: `bill`, `same_name`, `none`. |
| `review_status` | text | How far this row has been checked. See [review_status](#review_status). |

## Derived fields

How each computed column is made. Population is **not** used: there are no
per-resident figures.

| Field | Formula | Inputs |
|---|---|---|
| `05_works.paid_rs` | Sum of `gross_rs` of paid bills | `08_bills` |
| `05_works.sector` | The sector with the most bill money, read from each bill's own description. Never the work-order title. Hand fixes in `data/lists/sector_overrides.csv` | Bill descriptions, payee, paying office |
| `05_works.status` | `guarantee` if a repair period ends today or later; else `finished` if a completion date exists; else `paid` | `completion_date`, `dlp_end_date` |
| `05_works.dlp_end_date` (`calculated`) | Completion date + repair period in the agreement | Completion certificate, agreement |
| `06_work_wards.attributed_rs` | Work's paid amount, split by each bill's financial year, × `allocation_weight`, rounded so the parts add back exactly (`ped/allocation.py`) | `08_bills`, `15_ward_crosswalk` |
| `06_work_wards.primary_ward_attribution` | `yes` when the ward holds more than half of the old ward | `15_ward_crosswalk` |
| `15_ward_crosswalk.hist_overlap_pct` | Area of old ward ∩ 2025 ward ÷ area of old ward × 100, exact polygons in UTM 43N | Ward maps |
| `15_ward_crosswalk.mean_width_m` | 2 × area ÷ perimeter of the shared area, metres | Ward maps |
| `15_ward_crosswalk.allocation_weight` | Area share; 0 if under 10 m wide, and the old ward's other in-city pieces scaled up pro rata (see the crosswalk method) | `hist_overlap_pct`, `mean_width_m` |
| `04_old_ward_overlap.pct_*` | Older method: area on a 25 m grid. Kept for the older site only | Ward maps |
| `05_works.owned_by_ac` | ACs of the wards that hold more than half of the work's old ward | `06_work_wards`, `02_wards` |
| `05_works.location_level` | `segment` if at least one stretch has `draw_on_map = yes`, else `ward` | `09_road_segments` |
| `09_road_segments.length_ratio` | Straight-line length ÷ printed length | Coordinates, printed length |
| `09_road_segments.draw_on_map` | Ratio 0.30–1.20, inside Bengaluru, within 300 m of the work's wards | As named |
| `05_works.has_full_story` | All five links: tender, start record, paid bill, completion date, repair-period end | `05_works.has_*` |
| `18_contractors.contractor_number` | Six-digit number before the payee's name on the bills of the work's main contractor (`ped/contractors.py`) | `08_bills.payee`, `05_works.contractor` |
| `07_work_timeline` durations | End date − start date, end day counted. Never compared with time allowed | Event dates |

## Controlled vocabularies

### review_status
| Value | Meaning |
|---|---|
| source record | Copied from a BBMP or KPPP table. Not read by AI. |
| source record, rule checked | Copied from a table, and a fixed rule checked it (e.g. bill amount and date from the payments table). |
| public map | From a published ward map. Not extracted by us. |
| derived by rule | Worked out from other rows by a fixed rule (formula in 'Derived fields'). |
| AI read, not checked | A model read it from a scanned document. No rule checked it. |
| AI read, rule checked | A model read it, and a fixed rule checked it. Not a person. |
| AI read, failed rule check | A model read it, and a rule found a problem (e.g. road stretch length does not match the printed length). |
| human reviewed | A person checked it. None yet. |

### Sectors
Six sectors on the site: `roads`, `drains`, `streetlights`, `water`, `parks`,
`lakes`. Footpaths sit inside roads. One sector per work, from its own bills
(see [Derived fields](#derived-fields)). The older finer `category` is not
included: it is unverified and can disagree with the sector.

### Work status
| Value | Meaning |
|---|---|
| paid | Bills paid; no completion record found |
| finished | Completion recorded |
| guarantee | Finished; repair period (DLP) still running |

### Timeline events
`sanction`, `tender`, `award`, `work_order`, `agreement`, `start`, `completion`,
`dlp_from`, `dlp_to`, `bill`.

### Bill types
`Fifth and Final`, `Final`, `First and Final`, `Fourth and Final`, `Mobilisation Advance`, `Running`, `Second and Final`, `Sixth and Final`, `Third and Final`.

### Budget heads
As printed on the bills. "Plain" is our wording, where written.

| Code | As printed | Plain |
|---|---|---|
| 220602 | Repairs & Maintenance Arterial and Sub Arterial Roads |  |
| 220610 | Repairs & Maintenance - Collector and Local Street Roads |  |
| 220702 | Repairs & Maintenance of Storm Water Drains |  |
| 220902 | Repairs & Maintenance Annual Street Light  Maintenance |  |
| 220902 | Repairs & Maintenance Annual Street Light  Maintenance |  |
| 22150102 | Repairs & Maintenance of Electrical  Fittings-M & R to Electrical Installations in Parks & Gardens, Playgrounds |  |
| 221802 | Lake Maintenance Expenses |  |
| 330501 | SC/ST Welfare Fund |  |
| 330502 | OBC/BCM Welfare Fund |  |
| 340102 | 15th Central Finance Commission Grant |  |
| 340203 | Special Infrastructure Project Grant |  |
| 340207 | CMIDP |  |
| 340304 | World Bank Extranally Aided Project |  |
| 340305 | Eastern Periphery Bund Improvement and Desilting of Ulsoor Lake Bed, Bengaluru Ward 121 |  |
| 400410 | Collector and Local Street Roads |  |
| 40041001 | Capital Works- Construction/ Development / Improvement of  Ward Works [Per K.M basis as per new guidelines for 225 wards] |  |
| P0190 | Works sanctioned by Hon Mayor | The Mayor chose this work. |
| P0290 | BBMP Assets - Fencing of Vacant BMP Land (including Parks, Playgrounds and Gardens) |  |
| P0294 | M and R to Electrical Inst in BMP Buildings, Schools, M.Homes, Community Halls, Markets and Others |  |
| P0298 | M and R to Electrical Installations in Parks and Gardens, Playgrounds, Burial Grounds |  |
| P0300 | M and R to Street Lights - Replacement of Burnt Bulbs etc. (Package) |  |
| P0486 | MandR to Burial Grounds and Burning ghats / Electrical creamtoruim |  |
| P0541 | Commissioner Discretionary Grants | The Commissioner chose this work. |
| P0583 | MLA Grant Works |  |
| P0613 | Redoing of Road cut Portions (Deposit Contributions) |  |
| P0973 | Lighting of Parks, Toilet Amenities |  |
| P0979 | M and R of Hospitals, Maternity Homes, Dispensary and Doctors Qtrs / Clinical Laboratories |  |
| P1802 | Water Supply New Areas |  |
| P1828 | Provision of Additional Fittings Streetlights |  |
| P1878 | 18per - Works (Bhagyajyothi, Sooru / Neeru Yojane and General) (54 Lakhs / New Wards) | An earmarked welfare fund, 18 per cent of the ward's works. |
| P1924 | Maintenance of Roads and Flyovers |  |
| P2178 | Works sanctioned by Dy. Mayor | The Deputy Mayor chose this work. |
| P2197 | M and R to Head Office / Annex / Council Buildings |  |
| P2348 | Deposit Contribution Works |  |
| P2415 | Reserve fund for TandF Committee | The Taxation and Finance Committee's reserve fund. |
| P2741 | Improvements of Lakes under GoK Grants |  |
| P2902 | Strenthening and widening of Arterial and Sub-arterial roads in Road Infrastructure Division in all the 8 zones of BBMP (Est Cost: Rs 300 Cr) |  |
| P3028 | Maintenance of Lakes current works |  |
| P3075 | Special comprehensive development works in Bangalore city (Bangalore city in charge Minister Discretionary Grants) | The minister in charge of Bengaluru chose this work. |
| P3111 | State Finance Commission Untied Grant Works | State Finance Commission money, not tied to a scheme. |
| P3122 | AMRUT Project Horticulture |  |
| P3124 | Improvements to K.G.Park at Shankarmatth ward |  |
| P3158 | SIP Infrastructure Project works |  |
| P3215 | Development of New parks in New Zones  (Each zone Rs.6.CR civil works |  |
| P3247 | Providing Rain water Harvesting in BBMP Buildings |  |
| P3254 | Maintenance of Community hall (Electrical 32 Community Halls) |  |
| P3285 | M and R of School and College buildings |  |
| P3476 | Repairs and development of BBMP quarters B and C Block Mission Road |  |
| P3607 | Annual Maintenance of Storm Water Drains-Escrow Account |  |
| P3726 | Zonal Public Works - POW Works -60per for  Annual Maintenance and Re-asphalting of roads in Ward jurisdiction -Escrow Account - Old Ward Rs.1.20 Cr per ward and Rs.1.80 Cr for new wards | The ward's own road budget. Every ward gets a fixed yearly pot - Rs 1.2 crore for an old ward, Rs 1.8 crore for a new one. |
| P3744 | CM Nava Nagarothana- Road Development | CM's Nava Nagarothana road development scheme. |
| P3746 | CM Nava Nagarothana- Construction of Grade Separator |  |
| P3748 | CM Nava Nagarothana- Buildings, Parks, Playgrounds, Hospitals and Other Works |  |
| P3751 | CM Nava Nagarothana- Development of N.A.L Wind Tunnel Road |  |
| P3752 | CM Nava Nagarothana- Development works at land handed over by Defence Department |  |
| P3759 | Subra Bengaluru- SWM core Activity works |  |
| P3772 | BBMP Assets - Fencing of BBMP  Assets |  |
| P3803 | 15th Finance Commission Works [Allocation as per Annexure] |  |
| P3812 | SWD Emergency Repairs Works |  |
| P3863 | Infrastructural and individual programmes for Backward classes |  |
| P3867 | SIP- Restoration of 110 villages roads dug up by BWSSB for water supply works | Repairing roads that BWSSB dug up to lay water pipes. |
| P3868 | Fencing of Lakes |  |
| P3877 | Amruth Nagarothana | Amruth Nagarothana, a state scheme for city development. |
| P3879 | Emergency Grants for Storm Water Drain Imporvement |  |
| P3882 | Improvements to Library buildings of BBMP |  |
| P3898 | Development/Improvement of Ward Works Rs.1.25 Cr per ward Total 243 Wards |  |
| P3909 | Improvements of 75 Road Junctions and Removal of 75 Bottle Necks and Beautification of Junctions [Escrow Account] |  |
| P3914 | Brand Bengaluru - Sugama Sanchara Bengaluru |  |
| P3918 | Brand Bengaluru - Green Bengaluru |  |
| P3926 | Comprehensive development of Roads with White topping under GOK Grants |  |
| P3927 | C M Special Grant under GOK |  |

### Who asked for the work
Groups for the source named on a sanction order (`11_funding_and_origin.who_asked`):
`An engineer inspected the site`, `Council or standing committee`, `MLA`, `Mayor`, `Minister`, `State government order`.

### Document slots
The slot code starts every BBMP file name.

| Slot | Document |
|---|---|
| WO-1 | Estimate |
| WO-2 | Administrative sanction. Also holds other approvals: pick by order type |
| WO-3 | Technical sanction |
| WO-4 | Schedule B / bill of quantities |
| WO-5 | Schedule B / bill of quantities |
| WO-6 | Agreement (contract) |
| WO-7 | Work order letter: work-order number, often the tender number |
| WO-8 | DPR consultant order |
| WO-9 | Tender notification. Often lists a whole package |
| WO-10 | PMC consultant order |
| WO-JC | Job code certificate |
| WO-11, WO-12, WO-13 | Contractor PAN, GST certificate, trade licence. **Never published; removed from this data** |
| WB-RH | Road History sheet: stretch coordinates, street id, repair period, sanctioned amount |
| WB-MB | Measurement book (contents not read) |
| WB-QC | Quality control report (contents not read) |
| WB-CC | Completion certificate |
| WB-Bill | Bill form |
| WB-IR | Inspection report |
| WB-photo1 / 2 / 3 | Photos before / during / after |
| WB-Chart | Chart or sketch |
| WB-GSTInv | GST invoice |
| WB-Ot | Other |
| BA-* | Bill annexure |
| Pmc* | Consultant (PMC) report |

### Tender stages (KPPP status)
Published, Under Evaluation, Evaluation Completed, Evaluation Suspended, Awarded, No Bids Received, Recalled, Retendered, Closed. `12_upcoming_tenders`
holds **Awarded** only. Upcoming tender sectors: `lake`, `park`, `road`.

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
- **Tender links are partial.** 738 of 2,133 road jobs link to a KPPP tender (NUMBERS.md N6).
  Other sectors are thinner.
- **Documents are missing for some works.** 140 of 2,133 road jobs have no document at all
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

| File | What it is |
|---|---|
| `data/lists/road_job_list_v1.csv` | Frozen road job list v1 (NUMBERS.md N2). Never edit; a new payments file makes v2 |
| `data/lists/sector_job_list_v1.csv` | One primary sector per job, 2023–26 (N9) |
| `data/lists/extracted/*.csv` | Raw AI reads, one file per document type |
| `data/raw/MANIFEST.csv` | Source files with SHA-256 (files not in git) |
| `data/boundaries/` | The four ward maps and the overlap table |
| `pipeline/` | Extraction runs and their outputs |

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
