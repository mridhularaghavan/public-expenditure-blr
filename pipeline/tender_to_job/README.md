# Tender → job match (reverse match) — brief for the other Mac

Written 24 Nov 2026 on the main Mac. **Nothing is built yet.** No script, no
run. This note sets out the task so the other Mac can start on it.

## The goal
- Today we match **job → tender** only. We read a road job's papers (WO-7,
  WO-6, WO-9), find the tender number printed there, and look it up.
- Build the other direction: **start from a BBMP tender and find its job**
  in the bills.
- Output is a list of **candidates with a score**, never a fact. A link is
  firm only when the job's own paper prints the same indent.

## Where we are (internal counts, not in `NUMBERS.md` unless marked)
- **N6 = 735 road jobs linked to a tender, of 2,133 (34%).** This is the
  only figure to quote outside. Source: `NUMBERS.md`.
- BBMP tenders in `data/tenders.parquet` that link to at least one road job
  (re-issued calls counted once):

| Financial year | Portal | BBMP tenders | Linked to a road job |
|---|---|---:|---:|
| 2021-22 | eProc | 3,271 | 21 |
| 2022-23 | eProc | 4,971 | 488 |
| 2023-24 | KPPP | 3,549 | 105 |
| 2024-25 | KPPP | 4,538 | 141 |
| 2025-26 | KPPP | 2,228 | 24 |

- 869 distinct tender numbers in our link files; 65 are not in this workbook.
- Link files counted: `pipeline/cc_wo6_all/tender_links_wo6.json`,
  `pipeline/wo9_scan/tender_links_wo9.json`,
  `pipeline/bills_gap/tender_links_bills_gap.json`,
  `out/wo_register/tender_links_wo7.csv`, `data/lists/extracted/*.csv`.

## How a tender number is built (checked 24 Nov 2026)
`BBMP / 2018-19 / OW / WORK_INDENT35196 / CALL-2`

| Part | Meaning |
|---|---|
| `BBMP` | Issuing body. Each body has its **own** count. |
| `2018-19` | Financial year |
| `OW` | Department code: `OW` other works, `RD` roads, `EL` electrical, `BD` buildings. Missing in the earliest years. |
| `WORK_INDENT35196` | The indent number. "Indent" = a request for works. No official definition found. |
| `/CALL-2` | Re-issued tender, same indent. Optional. |

- **Two portals.** BBMP tenders up to 2022-23 come from the old **eProc**
  portal (`source = eproc`). From 2023-24 on they come from **KPPP**
  (`source = kppp`). The workbook holds 104,754 eProc and 26,015 KPPP rows.
- **The count reset.** BBMP's indent ran from 1,335 (2010-11) to 57,074
  (2022-23), then went back to 1 in 2023-24 on KPPP. Indent 1335 is two
  different tenders (2010-11 and 2023-24).
- **Every body restarts at 1 on KPPP.** `WORK_INDENT1` exists for BBMP,
  BWSSB, BESCOM, BDA, BMTC and others.
- The five new city corporations tender under their own names (BNCC, BWCC,
  BCCC …). Their ranges are not checked yet.
- **Key = body + financial year + indent.** Never the indent alone.
  Strip `/CALL-n` to group calls, then keep the call that was awarded.
- Some eProc rows do not follow this pattern (`Notification No:n-n/FY`,
  2,608 rows; rows starting `EE`, 3,268). Not checked yet.
- BBMP's own reference (`EE(GRN)/TN/GL-16/2022-23`) **does not join**. One
  such reference covers many tenders (GL-10-01 to GL-10-21).

## Proposed method
1. **Take each awarded BBMP tender.** Keep: key, winner, ward (`placesJson`),
   value, title, award date.
2. **Find candidate jobs in the bills.** Same contractor, same ward, first
   bill after the award date, paid amount near the tender value.
3. **Score candidates.** Tender title vs bill `work_description`.
4. **Confirm from papers.** Check the job's WO-7 / WO-6 / WO-9 for the same
   indent. Only this step makes a firm link.

## Known traps
- **Contractor + ward + date found 0 of 19** in the early pilot. One
  contractor holds many jobs in one ward. Do not trust step 2 alone.
- `placesJson` ward numbers carry **no scheme**. Infer it from the date and
  mark it inferred.
- One tender can pay out as several jobs; one job can carry several tenders.
- `numBidders` / `biddersJson` list the **winner only**.
- Never use `work_order_title` to classify a bill. Use `contractor_name`.
- Every link carries a `method` and a `confidence`. A job with no link is
  **unknown**, not "no tender".
- New bills (1 Aug – 31 Oct 2026) are being prepared in
  `pipeline/pay_aug_oct26/`. Newer tenders may only match those.

## Open before starting (Mridhula to decide)
- **Inputs are not in git.** `tenders.parquet` and `payments.parquet` sit in
  `1-aug-ped/data/`, outside the `ped-map` repo. Copy them to the other Mac by hand. Never send
  `job_codes.parquet` (contractor phones and emails).
- Scope: road tenders only, or every BBMP tender?
- Which years: 2023-24 to 2025-26 (KPPP), or eProc years too?
- Step 4 needs paper reads on Gemini. Cost is not estimated yet.

## Output (planned)
- `pipeline/tender_to_job/candidates.json`: one row per tender, with
  candidate jobs, score, method and confidence.
- Nothing here feeds the site or `NUMBERS.md` until Mridhula approves.
