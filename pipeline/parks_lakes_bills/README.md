# Parks and lakes: papers never read (for the other Mac)

## What this does
- Reads five papers for the **210 parks and lakes works** on the live site
  whose papers were never read (16 Dec 2026). 208 of them have papers listed.
- The first run (`pipeline/parks_lakes/`) took its file lists from `job_codes`
  only. These works are missing there. Their papers are listed in the bills
  file (`payments_live`, column `files`). Same gap as the road jobs on 17 Nov
  (`pipeline/bills_gap/`).
- Same reading, same prompts as the first run: the script reuses
  `pipeline/parks_lakes/run_parks_lakes.py`. Results compare.
- Each file is downloaded, read, then **deleted**. Copies are skipped by content.
- A job number can be two works. Bill rows from another work (other ward map)
  are left out: 20 rows.

| Paper | Parks works / files | Lakes works / files |
|---|---|---|
| WO-7 Work Order | 105 / 124 | 102 / 113 |
| WO-6 Agreement | 104 / 123 | 102 / 114 |
| WO-9 Tender notification | 105 / 143 | 101 / 497 |
| WO-2 Admin Sanction | 104 / 119 | 102 / 112 |
| WB-CC Completion | 46 / 60 | 61 / 66 |
| **Total** | | **1,471 files** |

- Cost: about **$1** on Gemini (flash-lite). The first run read 2,405 files for about $1.50.
- Time: a few hours. Resumable. If it stops, run it again.
- No phone numbers, emails, PAN, GST or addresses are asked for.

## Steps (other Mac, from the `ped-map` folder)
1. Pull in GitHub Desktop.
2. Test, 40 files:
   ```bash
   LIMIT=40 caffeinate -i python3 pipeline/parks_lakes_bills/run_parks_lakes_bills.py run 2>&1 | tee pipeline/parks_lakes_bills/pilot.log
   ```
3. Commit `pipeline/parks_lakes_bills/state.json` and `pilot.log`, and push.
   Claude checks the test on the main Mac before the full run.
4. Full run, once the test is checked:
   ```bash
   caffeinate -i python3 pipeline/parks_lakes_bills/run_parks_lakes_bills.py run 2>&1 | tee pipeline/parks_lakes_bills/run.log
   ```
5. Commit `state.json` and `run.log`, and push.

## If it stops
- Run the same step again. Finished files are skipped.
- "server blocked us": wait an hour, then run again.
- Run from a laptop on normal internet. The BBMP file server blocks cloud machines.

## Notes
- `targets` (rebuilds the file list) works only on the main Mac. It needs
  `payments_live.parquet` and the built site (`web/work/`).
- Amounts can be misread by 10x or 1000x (lakhs). Check against the bills before use.
- Results are not on the site and not in `NUMBERS.md`. Bringing them in is a
  separate step on the main Mac, only with Mridhula's yes.
