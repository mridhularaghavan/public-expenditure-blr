# Bills 1 Oct – 30 Nov 2026, and the papers to read (for the other Mac)

## What is here
- `payments_oct_nov26.json`: 1,186 bills paid 1 Oct – 30 Nov 2026 (IFMS citizen
  page, by payment date), pulled 16 Dec on the main Mac (`pull.py`). Passed
  the bills schema (`ped/schemas/bills.py`): 0 stops, 1 flag.
- October is the overlap with the 16 Nov pull: 667 bills match; 4 held bills
  are no longer listed by BBMP; no late-posted bills.
- `targets.json`: papers to read for **November bills on works already on the
  site** (Mridhula, 16 Dec 2026: "site works only"). Roads, parks, lakes only.

| Step | Count |
|---|---:|
| November bills on site works | 102 |
| Held: job number is two site works | 3 |
| On roads, parks or lakes | 65 |
| Papers listed on those bills, still unread | **38** (19 road works) |

- 38 = 28 tender notices (WO-9), 5 agreements (WO-6), 5 work orders (WO-7).
  Every other paper on these bills was already read. No completion
  certificates are new.
- Cost: a few cents on Gemini. Time: a few minutes.
- Working counts for this run, not `NUMBERS.md` figures.

## Steps (other Mac, from the repo folder)
1. Pull in GitHub Desktop.
2. Run (38 files, so no separate test):
   ```bash
   caffeinate -i python3 pipeline/pay_oct_nov26/run_nov26.py run 2>&1 | tee pipeline/pay_oct_nov26/run.log
   ```
3. Commit `pipeline/pay_oct_nov26/state.json` and `run.log`, and push.

## If it stops
- Run step 2 again. Finished files are skipped.
- "server blocked us": wait an hour, then run again.

## Main Mac only
- `pull.py pull` / `compare`: fetch and check the bills.
- `kit.py files` / `targets`: list each bill's papers, drop those already read.
- `run_nov26.py export`: after the run, state.json -> `extracted_nov26.csv`.
- Nothing here feeds the site or `NUMBERS.md`. That needs Mridhula's yes.
