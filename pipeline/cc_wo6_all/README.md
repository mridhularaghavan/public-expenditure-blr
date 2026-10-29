# Completion Certificate + Agreement (WO-6) run: all road jobs (for the other Mac)

## What this does
- Reads every **Completion Certificate (WB-CC)** and **Agreement (WO-6)** on the 2,133 road jobs.
- **WB-CC:** 863 jobs, 2,215 files. 52 were read before and are skipped.
- **WO-6:** 992 jobs, 1,773 files.
- Copies of the same file are skipped by content (SHA-256).
- Each file is downloaded, read, then **deleted**. Disk use stays small.
- Cost: about **$1.50–2** on Gemini (flash-lite). Test: 8 files, under $0.01.
- Time: a few hours. Resumable. If it stops, run it again.

## Gets
| Document | Fields |
|---|---|
| Completion Certificate | completion and start dates, final cost, excess or saving (and the sentence that states it), quality certified |
| Agreement (WO-6) | agreement number and date, value, rate vs estimate, contractor, tender and notification numbers, completion period, defect liability period, signing officer |

No phone numbers, emails, PAN, GST or addresses are asked for.

## Steps (other Mac)
1. In GitHub Desktop: **Fetch origin**, then **Pull**.
2. Open Terminal in the `ped-map` folder:
   ```bash
   cd ~/Desktop/1-aug-ped/ped-map
   ```
3. Set the Gemini key, if `pipeline/.env.docs` is not there:
   ```bash
   export GEMINI_API_KEY="paste-key-here"
   ```
4. Run it. Keep the Mac awake and on power:
   ```bash
   caffeinate -i python3 pipeline/cc_wo6_all/run_cc_wo6_all.py run 2>&1 | tee pipeline/cc_wo6_all/run.log
   ```
   It prints a progress line every 25 files.
5. When it ends, rebuild the CSVs:
   ```bash
   python3 pipeline/export_doc_csvs.py
   ```
6. Commit `pipeline/cc_wo6_all/state.json` and `data/lists/extracted/` in GitHub Desktop, then push.

## If it stops
- Run step 4 again. Finished files are skipped.
- "server blocked us": the BBMP server is refusing requests. Wait an hour, then run again.
- Run from a laptop on normal internet. The BBMP file server blocks cloud machines.
- To run one type only: put `ONLY=WO-6` or `ONLY=WB-CC` before `caffeinate`.

## How to read the results
- `targets` (rebuilds the file list) works only on the main Mac. It needs
  `job_codes.parquet`, which never goes in the repo.
- Amounts can be misread by 10x or 1000x (lakhs). Check against the bills before use.
- A job's file list can mix works (job numbers repeat across ward schemes).
  Check the work name on the page before trusting a row.
