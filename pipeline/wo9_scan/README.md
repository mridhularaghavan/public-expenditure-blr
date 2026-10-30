# Tender notification (WO-9) scans: unlinked road jobs (for the other Mac)

## What this does
- Reads the **scanned WO-9** files of the **388 road jobs** (v1) that still
  have no tender link. 622 files.
- The 28 Oct text pass already read every WO-9 with a text layer. 78% are
  scans, so it got nothing from them. This reads those scans by vision.
- Each file is downloaded, read, then **deleted**. Disk use stays small.
- Copies of the same file are skipped by content (SHA-256).
- Cost: about **$0.50** on Gemini (flash-lite). Test: 2 files, 12,100 tokens, under $0.01.
- Time: about an hour. Resumable. If it stops, run it again.
- Expect a low hit rate, maybe 1 in 10. Most WO-9s print BBMP's own
  notification number, which does not join KPPP. Both test files did.

## Gets
KPPP tender number and indent, BBMP notification number and date, package,
job number, work name, estimated value, issuing officer.
No phone numbers, emails, PAN, GST or addresses are asked for.

## Steps (other Mac)
1. Pilot, 50 jobs. The last lines print the hit rate:
   ```bash
   JOBS=50 caffeinate -i python3 pipeline/wo9_scan/run_wo9.py run 2>&1 | tee pipeline/wo9_scan/pilot.log
   ```
2. If the pilot finds tender numbers, run the rest:
   ```bash
   caffeinate -i python3 pipeline/wo9_scan/run_wo9.py run 2>&1 | tee pipeline/wo9_scan/run.log
   ```

## If it stops
- Run the same step again. Finished files are skipped.
- "server blocked us": the BBMP server is refusing requests. Wait an hour, then run again.
- Run from a laptop on normal internet. The BBMP file server blocks cloud machines.

## How to read the results
- "Tender number or indent printed" is not a link yet. Each one is checked
  against the KPPP tender workbook on the main Mac (ward, contractor, value).
- `targets` (rebuilds the file list) works only on the main Mac. It needs
  `out/wo_register/`, which is not in the repo.
- One notification can list many works (one test file listed 84). The number
  it prints may belong to another work in the list. Never treat it as fact.
