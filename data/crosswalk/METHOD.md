# Ward crosswalk xw-v1: method

How each old ward (198, 225 and 243 maps) maps to the 369 wards of 2025.
Built 11 Dec 2026. Rule and loader: `ped/crosswalk.py`. Generator:
`python3 pipeline/crosswalk/build_crosswalk.py` (from `ped-map`). Needs
`shapely` and `pyproj` (pinned in `requirements.txt`). Run it twice and the
files come out the same.

## Files

| File | What it holds |
|---|---|
| `ward_crosswalk_xw-v1.csv` | One row per (old ward, 2025 ward it touches), plus one `OUTSIDE_369` row per old ward |
| `ward_crosswalk_xw-v1.json` | The same rows, plus sources, file hashes, bands and software versions |
| `repairs_xw-v1.csv` | Every shape repair and every sliver, with area before and after |
| `coverage_xw-v1.csv` | For each 2025 ward and old map: the part no old ward covers |
| `grid_vs_polygon_xw-v1.csv` | This method beside the old 25 m grid (`data/ward_overlap.json`) |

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
6. **Weight** = piece area ÷ old ward area. The `OUTSIDE_369` row takes the
   rest, so each old ward's weights add to exactly 1.
7. **Band** each row by its weight: full containment (99.9%+), near-complete
   (95%+), majority (over 50%), secondary. Bands describe a row. They never
   decide money or listing.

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
- **Narrow border strips are kept.** Strips wider than the sliver rule still
  carry money and list works, even when they are likely drawing mismatches
  (Mridhula, 11 Dec 2026: keep them until there is evidence).
