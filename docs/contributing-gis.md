# Contributing GIS work to PED

For a contributor who works on maps, ward boundaries and the old-ward to
new-ward match. Read this first, then `docs/contributing.md` for set-up.

## What PED needs from GIS

Bengaluru has had four ward maps: 198 wards (2010), 243 wards (2022),
225 wards (2023) and 369 wards (GBA, 2025). Bills name a ward on an old map.
Residents look up their ward on the 2025 map. Your work connects the two.

**Example.** A road was paid in old ward 131, Nayandahalli (198 map). That
old ward lies mostly in new ward 79 (55%) and new ward 81 (43%), with a small
piece in ward 80 (2%). Two thin strips touch wards 22 and 23, but they are
under 10 m wide, so they get nothing (see the 10 m rule below). The site gives
each new ward its share of the road's money.
(Source: `data/crosswalk/ward_crosswalk_xw-v2.csv`, `allocation_weight`.)

## How to work

1. The project lead adds you to the GitHub repo with the **Write** role.
2. Make a branch for each piece of work, for example `gis/fix-ward-47-edge`.
3. Keep each pull request small: one topic, done in a few days.
4. Before you start each piece, bring in the latest `main`.
5. Open a pull request. GitHub runs the checks, and Vercel makes a preview
   link. The project lead reviews and merges. You never push to `main`.

## Your files

| File or folder | What it holds |
|---|---|
| `data/boundaries/*.geojson` | The four ward maps and the city outline |
| `ped/crosswalk.py` | Old ward → 2025 ward, by area of overlap |
| `pipeline/crosswalk/build_crosswalk.py` | Rebuilds the match tables |
| `data/crosswalk/` | The match tables (versions `xw-v1`, `xw-v2`) and `METHOD.md` |
| `ped/allocation.py` | Splits each work's money between wards, using the match table |
| `ped/geo/` | Place names and other map helpers |
| `tests/test_crosswalk.py`, `test_allocation*.py`, `test_narrow_rule.py` | The tests for all of the above |

Start with `data/crosswalk/METHOD.md`. It explains the method and why each
choice was made.

## Files you do not change

- `data/site/` and `web/data/`: these are built. Only the project lead
  rebuilds and commits them. If two people commit them, they clash every time.
- `web/` pages, site wording and `NUMBERS.md`: ask the project lead first.
- `ped/privacy.py`, `ped/rules.py`: ask first.

## Rules that do not change without the project lead's OK

| Rule | Why |
|---|---|
| Match old wards to new wards by **area of overlap**, never by ward name | Names placed only about half the wards and hid splits |
| A ward number always carries its map (198, 225, 243 or 369) | Ward 131 on one map is a different place from ward 131 on another |
| **The 10 m rule:** an overlap under 10 m wide on average gets no money. Its share goes to the old ward's other pieces, by area. Its row stays, for audit | Strips that narrow are drawing errors along shared borders. Chosen after a test (`METHOD.md`) |
| The 10 m rule lives only in `ped/crosswalk.py` (`MIN_WIDTH_M`). No other file compares a width with a number | One rule, one place |
| Never edit a match table by hand. Change the code, then re-run `build_crosswalk.py` | A hand edit is lost on the next run and cannot be traced |
| A change to the method makes a **new version** (`xw-v3`), with a line in `METHOD.md` saying what changed and why | Old figures stay explainable |

## Before you open a pull request

```bash
.venv/bin/python pipeline/crosswalk/build_crosswalk.py   # only if you changed the method or a map
.venv/bin/pytest tests/test_crosswalk.py tests/test_allocation.py tests/test_allocation_export.py tests/test_narrow_rule.py
.venv/bin/pytest                                          # everything
```

In the pull request, say:
- what changed, and why;
- how many wards gain or lose money, and the largest change in rupees;
- whether the version number changed.

A change to the method is checked on the site and on the Claude connector
before it is merged. The project lead does this.

## Questions

Ask the project lead. If this note is wrong or missing something, fix it in
your pull request.
