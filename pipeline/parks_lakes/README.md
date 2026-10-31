# Parks and lakes: five core documents (for the other Mac)

## What this does
- Reads 5 document types for the **parks (159)** and **lakes (359)** jobs.
  337 of them have a document list.
- Each file is downloaded, read, then **deleted**. Disk use stays small.
- Copies of the same file are skipped by content (SHA-256).
- Cost: about **$1.50** on Gemini (flash-lite). Test: 3 WO-7 files, under $0.01.
- Time: a few hours. Resumable. If it stops, run it again.

| Document | Parks jobs / files | Lakes jobs / files | Gets |
|---|---|---|---|
| WO-7 Work Order | 71 / 113 | 266 / 336 | Work-order number, tender |
| WO-6 Agreement | 70 / 110 | 266 / 331 | Contract value, tender indent |
| WO-9 Tender notification | 71 / 139 | 259 / 763 | Tender indent |
| WO-2 Admin Sanction | 71 / 119 | 266 / 329 | Sanctioned amount |
| WB-CC Completion | 42 / 61 | 66 / 104 | Completion date, final cost |
| **Total** | | | **2,405 files** |

- Same prompts as the road runs, so results compare.
- One extra field on every document: `asset_name`, the park or lake the work is on.
- No phone numbers, emails, PAN, GST or addresses are asked for.

## Run (other Mac, in `ped-map`)
```bash
caffeinate -i python3 pipeline/parks_lakes/run_parks_lakes.py run 2>&1 | tee pipeline/parks_lakes/run.log
```
Then commit `pipeline/parks_lakes/state.json` and push.

## If it stops
- Run the same command again. Finished files are skipped.
- "server blocked us": wait an hour, then run again.
- To run one type only: put `ONLY=WO-7` (or `WO-6`, `WO-9`, `WO-2`, `WB-CC`) before `caffeinate`.

## How to read the results
- `targets` (rebuilds the file list) works only on the main Mac. It needs
  `job_codes.parquet`, which never goes in the repo.
- Amounts can be misread by 10x or 1000x (lakhs). Check against the bills before use.
- Lake jobs are mostly yearly upkeep. One lake has several jobs.
