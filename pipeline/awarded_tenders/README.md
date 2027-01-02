# Awarded tenders: time allowed and repair period

Takes the date of the tender copy, so no dates are typed in. First used for the
copy of 2 Jan 2027. Free: a text search of KPPP files, no Gemini.

## For the other Mac (after the December bill papers)
293 tenders, up to 535 files.
1. Pull in GitHub Desktop.
2. Run:
   ```bash
   caffeinate -i python3 pipeline/awarded_tenders/run.py 2027-01-02 run 2>&1 | tee pipeline/awarded_tenders/2027-01-02/run.log
   ```
3. If it stops, or some say `retry`, run it again. Finished ones are skipped.
   "KPPP blocked us": wait an hour first.
4. Commit `state.json`, `tender_periods.json` and `run.log` from
   `pipeline/awarded_tenders/2027-01-02/`. Mridhula pushes from GitHub Desktop.

## Why they are read again (2 Jan 2027)
- One notice often lists many works. The old search took the first period after
  the heading, which was often another work's.
- `ped/tender_period.py` now takes this tender's own row, or its contract data.
  When it cannot tell, it leaves a blank.
- The 126 December readings that came from contract data are kept.

## Test on 18 tenders that also have a signed agreement
- 15 match (two print "12 months" where the agreement says "365 days").
- 3 do not: the notice itself prints a different time (INDENT34, 68, 108).
  The signed agreement is the better source where we hold one.
- Working counts, not `NUMBERS.md` figures.
