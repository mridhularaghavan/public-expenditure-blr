# A month of bills

One set of scripts that takes a month, so no dates are typed in. First used for
December 2026. Asked for by Mridhula, 2 Jan 2027.

## December 2026: the papers to read (for the other Mac)
- **846 papers on 225 works**, all six sectors. List: `2026-12/targets.json`.
- Cost: under $1 on Gemini (832 November papers cost $0.33).

1. Pull in GitHub Desktop.
2. If the tender job (`tender_papers_p1`) is still running, stop it with Ctrl+C.
   It resumes later. Run this job first.
3. Short test, 40 papers:
   ```bash
   LIMIT=40 python3 pipeline/bills_month/run_papers.py 2026-12 run 2>&1 | tee pipeline/bills_month/2026-12/pilot.log
   ```
   If most say `error` or `blocked`, stop and tell Mridhula.
4. Full run:
   ```bash
   caffeinate -i python3 pipeline/bills_month/run_papers.py 2026-12 run 2>&1 | tee pipeline/bills_month/2026-12/run.log
   ```
5. Commit `state.json`, `pilot.log` and `run.log` from `pipeline/bills_month/2026-12/`.
   Mridhula pushes from GitHub Desktop.
6. Start the tender job again.

If it stops, run step 4 again: finished papers are skipped. "server blocked us":
wait an hour, then run step 4 again.

## How the list was made (main Mac)
| Step | Command | What it does |
|---|---|---|
| 1 | `pull.py 2026-12` | The month's bills, and the month before again. Bills rules: 0 stops, 1 flag |
| 2 | `ward_maps.py 2026-12` | Each bill's old ward map, from BBMP's own ward filter |
| 3 | `kit.py 2026-12 sort` | Known works, new works, bills already counted, bills held |
| 4 | `kit.py 2026-12 files` | Lists each bill's papers |
| 5 | `kit.py 2026-12 targets` | Drops papers already read |

| December 2026 bills | Bills | Rs crore |
|---|---:|---:|
| On works already on the site | 101 | 71.24 |
| On new works in the six sectors (176 works) | 182 | 179.70 |
| On new works in other sectors, off the site | 35 | 12.62 |
| Already counted (a later part-payment) | 87 | 27.36 |
| Older job number, stays off the site | 53 | 39.60 |
| Held: another work shares the job number | 13 | 19.23 |
| Off the site by the v1 list | 8 | 8.37 |
| **All** | **479** | **358.12** |

- Vonter's copy was not refreshed after 5 Dec 2026, so December has no second
  source for amounts. Ward maps were compared: 196 bills in both, 0 disagree.
- No late November bills. One November bill is no longer listed by BBMP.
- Working counts for this run, not `NUMBERS.md` figures. Nothing here feeds the
  site until the papers are read and the site is rebuilt.

## After the papers are read (December 2026, done 2 Jan 2027)
1. `pipeline/sector_check/run.py <month>`; decide the doubtful ones in `data/lists/sector_overrides.csv`.
2. `kit.py <month> sort` again (applies those decisions), then `site_bills.py <month>`.
3. `kit.py <month> extra`: papers of bills that came from Vonter's copy; read them too.
4. Add the month to `BATCHES`, `BILLS_TO` and `NEW_WORKS` in `ped/bills.py`. The build and the exports read them there.
5. `pipeline/export_doc_csvs.py`, `python3 -m ped.build`, then the team files and `NUMBERS.md`.

December: 291 bills, Rs 2,899,695,554, on 78 works already on the site and 169 new ones. 900 papers
listed, 686 read, 214 copies of papers already read, 0 missing.
