# Ward crosswalk xw-v2: method

How each old ward (198, 225 and 243 maps) maps to the 369 wards of 2025.
Built 11 Dec 2026. xw-v2 adds the 10 m rule (step 7) to xw-v1. Rule and loader: `ped/crosswalk.py`. Generator:
`python3 pipeline/crosswalk/build_crosswalk.py` (from `ped-map`). Needs
`shapely` and `pyproj` (pinned in `requirements.txt`). Run it twice and the
files come out the same.

## Files

| File | What it holds |
|---|---|
| `ward_crosswalk_xw-v2.csv` | One row per (old ward, 2025 ward it touches), plus one `OUTSIDE_369` row per old ward. Excluded narrow overlaps keep their row |
| `ward_crosswalk_xw-v2.json` | The same rows, plus sources, file hashes, rules, bands and software versions |
| `repairs_xw-v2.csv` | Every shape repair, every sliver and every excluded narrow overlap, with area before and after |
| `coverage_xw-v2.csv` | For each 2025 ward and old map: the part no old ward covers |
| `grid_vs_polygon_xw-v2.csv` | This method beside the old 25 m grid (`data/ward_overlap.json`) |
| `*_xw-v1.*` | The previous version, kept for audit. Same as xw-v2 without step 7 |

Fields are described in `data/DATA.md` (`16_ward_crosswalk`).

## Steps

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

## Narrow overlaps: the 10 m rule (xw-v2)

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

### Why 10 m: the sensitivity test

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

### Before and after (xw-v1 → xw-v2)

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

### Regression tests

`tests/test_crosswalk.py`: narrow pieces get weight 0 and a reason; wider
pieces keep weight; no old ward loses all successors; weights follow the
redistribution formula; `OUTSIDE_369` unchanged; bands follow area share;
every repair and exclusion logged; xw-v1 kept; rebuild identical.
`tests/test_allocation.py`: a weight-0 piece gets no rupees and no listing,
and the work's rupees still add up; every rupee in one bucket; ward totals =
listed shares = sector totals. `tests/test_mcp.py`: site, connector and
team files give the same figures for all 369 wards.

## Shape repairs that changed area

Four 243-map wards store separate parts as "holes" outside the main shape.
`make_valid` turns them back into parts, so the area grows. The old grid
method counted the same parts, and its areas agree.

| Ward | Before | After | Grid method |
|---|---:|---:|---:|
| 243-1 | 10.35 km² | 11.37 km² | 11.36 km² |
| 243-34 | 6.40 km² | 6.78 km² | 6.76 km² |
| 243-105 | 2.95 km² | 14.45 km² | 14.41 km² |
| 243-206 | 1.20 km² | 1.34 km² | not checked |

The other 40 repairs (mostly self-crossing edges) changed area by under 0.1%.

## Areas no map covers

| Old map | Old wards with over 1% outside today's outline | Worst | Area of 2025 wards it does not cover |
|---|---:|---:|---:|
| 198 (2010) | 15 | 16.0% | 13.9 km² |
| 225 (2023) | 1 | 1.2% | 0.75 km² |
| 243 (2022) | 0 | 0.6% | 0.32 km² |

Money from the part of an old ward outside the 2025 outline is **not** spread
to wards. It stays "no ward we can use" (`NUMBERS.md` N22b).

## Polygon method vs the old 25 m grid

| Old map | Pieces in both | Median gap | Largest gap | Pieces the grid dropped (under 2%) |
|---|---:|---:|---:|---:|
| 198 | 668 | 0.06 pts | 1.08 pts | 808 |
| 225 | 738 | 0.07 pts | 1.11 pts | 331 |
| 243 | 814 | 0.07 pts | 1.01 pts | 307 |

The grid dropped small pieces and did not rescale the rest, so some old wards
added up to under 100%. That money reached no ward. The polygon method keeps
every piece.

## Limits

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
