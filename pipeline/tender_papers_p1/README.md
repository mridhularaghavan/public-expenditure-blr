# Priority 1 bodies: read their tender papers (for the other Mac)

Asked for by Mridhula, 22 Dec 2026.

## Why
- Our tender **list** already goes back to November 2025 for the 5 corporations.
- Our **reading of the tender papers** does not. It covers only tenders awarded
  since 1 Apr 2026, and only roads, parks and lakes.
- No papers have been read for BSWML or B-SMILE.

## Priority 1 bodies
- The 5 city corporations: Central, East, North, South, West
- GBA (Greater Bengaluru Authority)
- BSWML (Bengaluru Solid Waste Management Limited)
- B-SMILE (Bengaluru Smart Infrastructure Limited). Mridhula's note: it spends
  about 25% of the city corporation budget. Not checked; not in `NUMBERS.md`.

## What to read
- Every **works** tender published from **1 Nov 2025 to 15 Dec 2026**, whatever
  its status or sector. The list is in `targets.json`, oldest first.
- From each: time allowed to finish, and the defect liability period.

| Body | Tenders | Already read | To read |
|---|---:|---:|---:|
| Central | 898 | 28 | 870 |
| East | 680 | 110 | 570 |
| North | 982 | 30 | 952 |
| South | 621 | 43 | 578 |
| West | 1,016 | 132 | 884 |
| GBA | 10 | 0 | 10 |
| BSWML | 43 | 0 | 43 |
| B-SMILE | 26 | 0 | 26 |
| **All** | **4,276** | **343** | **3,933** |

- Up to 7,305 files. Each is deleted once read, so the disk does not fill up.
- No Gemini key and no cost: it is a text search.
- Working counts for this run, not `NUMBERS.md` figures.

## Steps (other Mac, from the repo folder)
1. Pull in GitHub Desktop.
2. Short test, 3 tenders per body:
   ```bash
   python3 pipeline/tender_papers_p1/run_p1.py pilot 2>&1 | tee pipeline/tender_papers_p1/pilot.log
   ```
   Check the table at the end. If most tenders say `retry` or `blocked`, stop
   and tell Mridhula. Otherwise go on.
3. Full run:
   ```bash
   caffeinate -i python3 pipeline/tender_papers_p1/run_p1.py run 2>&1 | tee pipeline/tender_papers_p1/run.log
   ```
4. Commit `state.json`, `tender_periods.json`, `pilot.log` and `run.log` from
   this folder. Mridhula pushes from GitHub Desktop.

## If it stops
- Run step 3 again. Finished tenders are skipped.
- "KPPP blocked us": wait an hour, then run step 3 again.
- `retry` in the table: a download failed. Run step 3 again.
- Do not run `targets`. It needs the tender list, which is on the main Mac only.

## Not in this run
- **Services and goods tenders** (2,016 of the 6,292 these bodies published in
  the period). Our reader only knows the download address for works tenders.
  This matters most for BSWML: 366 of its 409 are services or goods.
- **Tenders before 1 Nov 2025** from BSWML and B-SMILE.
- **Old BBMP tenders**, even if awarded after the split.
- Nothing here feeds the site or `NUMBERS.md`. That needs Mridhula's yes.
