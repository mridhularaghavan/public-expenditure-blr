# Budget promises vs tenders (2026-27) — all five corporations

Internal exploration, 9 Nov 2026. Not reviewed. Not for the public site.

## What it does
1. `extract_promises.py West` — Gemini Flash reads the English budget speech
   (text layer, no images) and lists every work, scheme or plan it announces.
   Output: `promises_west.jsonl`, one row per item, with page and exact quote.
   Raw model answers: `raw/`.
2. `match_tenders.py West` — one Gemini call compares the works promises with
   every West tender on KPPP published from 1 Apr 2026
   (`data/tenders_2026-10-29.parquet`). Output: `promise_status_west.csv`.
   Every link is `method = gemini_title_match` and needs human review
   (`human_reviewed` column is empty).

Source PDFs and Excels (OpenCity, "GBA Corporation Budgets 2026-27") are
outside git in `../data/budgets_2026_27/`. Cost of the West run: about $0.25.

## Read the status with care
- "No tender found" means no matching **title** in the 29 Oct tender copy.
  It does not mean the work was never tendered. A work can sit inside a
  broad package title ("Improvements of roads and drains in …").
- Tenders published before 1 Apr 2026 are not matched. Some budget items
  (towing vehicles, sweeping machines) were tendered in Jan–Mar 2026.
- Only 49 of 556 West tenders since 1 Apr show AWARDED on KPPP. Many sit at
  "Evaluation completed". So "not yet awarded" is weak evidence.
- Matches found by Gemini were cross-checked with a keyword search on named
  places. The two agreed on the main gaps (road widening, Miyawaki, cycle
  tracks, LED, solar, transfer stations, Chikkallasandra lake).

## Review (9 Nov 2026)
- Matcher v2: reads the description when a title is only a reference number
  (30 West tenders since April), matches tenders from Nov 2025 and flags
  those before the speech (27 Mar 2026), adds a "programme" strength.
  v1 outputs kept in `raw/*.v1.*`. Gemini's counts shift a little between runs.
- `review_west.py` writes `review_west.xlsx`: Claude's first-pass verdict and
  note per promise, plus empty `your_verdict` / `your_note` for a human.

## All five corporations (9 Nov 2026)
- `extract_promises.py <Corp>` for Central, East, North, South, West.
  English part only: East from page 42, South from 41, North from 50.
- `match_tenders.py <Corp>` (v3) matches each corporation's own tenders plus
  city-wide agencies: GBA, B-SMILE, the old BBMP label, GBDA. BSWML (waste) is
  left out. v2 (corporation tenders only) kept in `raw/matches_v2_corp_only/`.
  A cut-off model answer is retried, never saved.
- Speech dates: East and West 27 Mar 2026, South and North 28 Mar. Central
  prints no date; 27 Mar assumed.
- `review_all.py` writes `review_all.xlsx`: one row per works promise, a
  verdict set by rule or by Claude by hand (`verdict_source`), and empty
  `your_verdict` / `your_note` columns. Replaces `review_west.xlsx`
  (`review_west.py` still holds the West hand verdicts).

## Known gaps
- Tender data starts Nov 2025. Big works tendered earlier (World Bank KWSRP
  drains, Jul 2025) show only as later re-calls or supervision tenders.
- "No tender found" can still hide work inside broad ward packages.
- Rupee totals add amounts as the speech prints them. Repeats found are
  excluded; others may remain.

## Add-on: new tenders, 29 Oct – 8 Nov 2026 (run 10 Nov 2026)
- `python3 match_new_tenders.py`. Matches only tenders not in the 29 Oct copy:
  18 from the 1 Nov mirror, 125 from the KPPP pull (`data/kppp_works_2026-10-29_to_11-08.csv`,
  title only, no value). The existing matches are not re-run.
- 5 Gemini calls, 12 proposed matches, all checked by Claude. Output:
  `new_tenders_2026-11-08.csv`, `status_changes_2026-11-01.csv`, `raw/new_matches_*.json`.
- Changed verdicts: North-p074-01 (before speech → programme), Central-p022-15
  (possible → same kind). Notes on Central-p029-25, West-p038-09, West-p040-16.
