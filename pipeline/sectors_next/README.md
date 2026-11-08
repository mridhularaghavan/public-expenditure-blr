# Run card — 8 Nov 2026: drains, streetlights, water (other Mac)

## What this does
- Reads 5 core documents for the next three sectors after roads, parks and lakes.
- Same prompts and same loop as `pipeline/parks_lakes/`. Results compare.
- Each file is downloaded, read, then **deleted**. Resumable.
- Cost: about **$2–3** on Gemini (flash-lite). Parks and lakes: 2,405 files, ~$1.00.
- Time: about twice the parks and lakes run.

| Sector (of 4,581 jobs) | Jobs | With a document list | Files |
|---|---:|---:|---:|
| Drains, SWD and flood control | 605 | 426 | 3,559 |
| Streetlights, electrical works and signs | 408 | 79 | 576 |
| Water supply and borewells | 372 | 129 | 898 |
| **Total** | **1,385** | **634** | **5,033** |

| Document | Gets |
|---|---|
| WO-7 Work Order | Work-order number, tender |
| WO-6 Agreement | Contract value, tender indent |
| WO-9 Tender notification | Tender indent |
| WO-2 Admin Sanction | Sanctioned amount |
| WB-CC Completion | Completion date, final cost |

- Jobs come from `data/lists/sector_job_list_v1.csv` (primary sector).
- Extra field on every document: `asset_name` (the drain, borewell, RO plant, light package).
- No phone numbers, emails, PAN, GST or addresses are asked for.

## Run (other Mac, in `ped-map`, after Pull)
1. Test, 20 files:
```bash
LIMIT=20 python3 pipeline/sectors_next/run_sectors_next.py run
```
2. Full run:
```bash
caffeinate -i python3 pipeline/sectors_next/run_sectors_next.py run 2>&1 | tee pipeline/sectors_next/run.log
```
3. Commit `pipeline/sectors_next/state.json` and push.

## If it stops
- Run the same command again. Finished files are skipped.
- "server blocked us": wait an hour, then run again.
- One type only: put `ONLY=WO-7` (or `WO-6`, `WO-9`, `WO-2`, `WB-CC`) before `caffeinate`.

## Notes
- `targets` (rebuilds the file list) works only on the main Mac. It needs `job_codes.parquet`.
- Streetlights: only 79 of 408 jobs have a document list. Most are yearly
  maintenance packages.
- Amounts can be misread by 10x or 1000x (lakhs). Check against the bills before use.
