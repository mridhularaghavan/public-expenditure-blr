# Papers for the 962 road jobs with no document (for the other Mac)

## What this does
- Reads four papers for the **962 road jobs where we hold no document** (N4x).
- Earlier runs took their file lists from `job_codes`, which covers only
  1,001 of 2,133 road jobs. This run takes them from the bills file
  (`payments_live`, column `files`), which lists papers for all of them.
- Each file is downloaded from BBMP, read, then **deleted**. Disk use stays small.
- Copies of the same file are skipped by content (SHA-256).

| Paper | Jobs | Files |
|---|---:|---:|
| Work Order (WO-7) | 939 | 987 |
| Agreement (WO-6) | 938 | 978 |
| Completion Certificate (WB-CC) | 101 | 133 |
| Road History (WB-RH) | 64 | 81 |
| **Total** | | **2,179** |

- Cost: about **$1–2** on Gemini (flash-lite). Test, 17 Nov 2026: 4 files, under $0.01, all read.
- Time: a few hours. Resumable. If it stops, run it again.
- The 4 test files are already in `state.json` and are skipped.

## Gets
Same fields as the earlier WO-7, WO-6, CC and Road History runs (same prompts).
No phone numbers, emails, PAN, GST or addresses are asked for.

## Steps (other Mac, from the `ped-map` folder)
1. Pilot, 40 files:
   ```bash
   LIMIT=40 caffeinate -i python3 pipeline/bills_gap/run_bills_gap.py run 2>&1 | tee pipeline/bills_gap/pilot.log
   ```
2. If the pilot reads cleanly, run the rest:
   ```bash
   caffeinate -i python3 pipeline/bills_gap/run_bills_gap.py run 2>&1 | tee pipeline/bills_gap/run.log
   ```
3. Commit `pipeline/bills_gap/state.json` and the logs, and push.

## If it stops
- Run the same step again. Finished files are skipped.
- "server blocked us": the BBMP server is refusing requests. Wait an hour, then run again.
- Run from a laptop on normal internet. The BBMP file server blocks cloud machines.

## Notes
- `targets` (rebuilds the file list) works only on the main Mac. It needs
  `data/payments_live.parquet` and `data/job_codes.parquet`, which are not in the repo.
- Some slots hold the wrong paper (the test "Road History" was a Measurement
  Book). Those come back as `document_type: other` and are not counted.
- Results are not yet in `data/lists/extracted/` or NUMBERS.md. That is a
  separate step on the main Mac after the run.
