# New works paid in November 2026: the papers to read (for the other Mac)

## What is here
- `jobs.json`: every job with a bill paid 1–30 Nov 2026 that is **not on the
  site** and not in the frozen v1 list (Mridhula, 17 Dec 2026: add these too).
  Bills from our 16 Dec pull, plus 28 November bills (Rs 3.5 cr) that our
  day-by-day pull missed and Vonter's copy has.
  - Sector by the v1 word rules (imported from `ped/lists/v1/`, not copied).
  - Ward scheme from Vonter's copy (`ward_scheme`).
  - Job year 2022-23 to 2026-27 is "in scope". Older job numbers (104 jobs) are
    listed but not read, and stay off the site: the v1 rule left them out (Mridhula, 17 Dec 2026: "Leave them out").
- `targets.json`: unread papers for the in-scope **road, park and lake** jobs.

| Step | Count |
|---|---:|
| New jobs with a November bill | 398 |
| Job year 2022-23 onward | 294 |
| Roads, parks or lakes | 193 |
| Papers still unread | **794** (188 works) |

- 794 = 286 tender notices (WO-9), 195 agreements (WO-6), 194 work orders
  (WO-7), 82 sanction orders (WO-2), 22 Road History, 15 completion certificates.
- Papers listed from Vonter's per-bill file lists; BBMP is not called to list them.
- Some files are missing on BBMP's server (404). The run skips them.
- Cost: well under $1 on Gemini (the 1,233-file parks run cost about $0.55).
- Working counts for this run, not `NUMBERS.md` figures.

## Steps (other Mac, from the repo folder)
1. Pull in GitHub Desktop.
2. Short test (40 files):
   ```bash
   LIMIT=40 python3 pipeline/pay_nov26_new/run_new.py run 2>&1 | tee pipeline/pay_nov26_new/pilot.log
   ```
3. Full run:
   ```bash
   caffeinate -i python3 pipeline/pay_nov26_new/run_new.py run 2>&1 | tee pipeline/pay_nov26_new/run.log
   ```
4. Commit `pipeline/pay_nov26_new/state.json`, `pilot.log` and `run.log`, and push.

## If it stops
- Run step 3 again. Finished files are skipped.
- "server blocked us": wait an hour, then run again.

## Main Mac only
- `kit.py jobs` / `targets`: sort the new jobs, drop papers already read.
  Needs Vonter's copy (`everything-else/data/`, never in git: it holds
  contractor phones and emails).
- `run_new.py export`: after the run, state.json -> `extracted_new.csv`.
- Nothing here feeds the site or `NUMBERS.md`. That needs Mridhula's yes.
