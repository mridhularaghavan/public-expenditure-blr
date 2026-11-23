# Conversation, 24 Nov 2026: tender numbers and the tender ↔ job match

Mridhula asked how BBMP's references relate to the tender portal, and why the
match is hard. Each step below gives her question, what was checked and what
was found. Everything was read-only except the two file edits at the end.

## 1. BBMP's reference vs the portal's reference
**Question:** Give an example of each, and say why matching is hard.

- BBMP internal reference: `EE(GRN)/TN/GL-16/2022-23`. It is printed on BBMP papers.
- Portal reference: `BBMP/2020-21/OW/WORK_INDENT46586`. This is the tender key.
- The **indent number** (46586) is the part that joins the two.
- Matching is hard because:
  - BBMP papers seldom print the portal reference (2 of 64 in the pilot).
  - One BBMP reference covers many tenders (`GL-10-01` to `GL-10-21`).
  - Most papers are scans, so a model must read them.
  - Many jobs had no paper list in `job_codes`.

## 2. Does the indent number keep changing?
**Check:** indent ranges by year in `data/tenders.parquet` (56,621 BBMP numbers read).

- It counts up and stays fixed on each tender.
- **It reset to 1 in 2023-24.** It ran to 57,074 in 2022-23, then restarted.
  Indent 1335 is one tender in 2010-11 and a different one in 2023-24.
- So we match on **indent + financial year**, then check the winner against
  the agreement's signer to set confidence.

## 3. "Is this KPPP?"
- Mridhula asked whether the ranges were KPPP numbers.
- First answer: yes, from the tender workbook. **This was later corrected** (step 4).

## 4. "Is anything before it eProc?"
**Check:** the workbook's `source` column.

- **Yes.** BBMP tenders up to 2022-23 are from the old **eProc** portal.
  From 2023-24 on they are from **KPPP**.
- Workbook: 104,754 eProc rows, 26,015 KPPP rows, of 130,769.
- This explains the reset: the new portal started its own count.
- Correction: earlier replies had called all the ranges KPPP.

## 5. Is the count only for BBMP?
**Check:** KPPP 2023-24 indents by issuing body.

- **Yes. Each body has its own count**, and each started at 1 on KPPP.
  BBMP 1–3,171; BWSSB 1–456; BESCOM 1–159; BMTC 1–43; BDA 1–45.
- So the key is **body + financial year + indent**.
- The new city corporations (BNCC, BWCC, BCCC …) tender under their own names.

## 6. How eProc numbers are written
**Check:** number shapes in the 71,448 BBMP eProc rows.

- Form: `BBMP / year / department / WORK_INDENTn / CALL-n` (call is optional).
- Department codes: `OW` other works, `RD` roads, `EL` electrical, `BD` buildings.
- The earliest years have no department code.
- `CALL-n` is a re-issued tender with the same indent.
- Some rows follow other forms (`Notification No:…`, rows starting `EE`). Not checked.

## 7. What does "WORK_INDENT" mean?
**Check:** one web search; indent types in the workbook.

- No official definition was found.
- Likely meaning: "indent" is a government word for a formal request, so this is a request for works.
- Every indent in the workbook is `WORK_INDENT`. 100,731 of those rows are category "WORKS".
- Other bodies use the same form (BWSSB, DMA), so it comes from the portal.
- To confirm: the eProcurement/KPPP department manual, or a BBMP EE office.

## 8. Have all tenders been matched to a work?
- First answer: very few (e.g. 0 in 2025-26). **That answer used stale files.**
- 9,174 is the highest indent, not a count of tenders.

## 9. "Are you sure? I thought we were at 40%."
**Check:** `NUMBERS.md` and `check_numbers.py`.

- The quoted figure, 468 of 2,133 (22%), came from an out-of-date line in `CONTEXT.md`.
- **The current figure is N6 = 735 road jobs linked to a tender, of 2,133 (34%).**
  It rose on 17 Nov 2026, when the bills-file papers were read.
- The tender counts were redone with all the link files, including `bills_gap`:

| Financial year | Portal | BBMP tenders | Linked to a road job |
|---|---|---:|---:|
| 2021-22 | eProc | 3,271 | 21 |
| 2022-23 | eProc | 4,971 | 488 |
| 2023-24 | KPPP | 3,549 | 105 |
| 2024-25 | KPPP | 4,538 | 141 |
| 2025-26 | KPPP | 2,228 | 24 |

- These tender counts are internal. They are not in `NUMBERS.md`.
- Most tenders have no link because we match only from road jobs, and the
  workbook holds every kind of BBMP tender.

## 10. How a reverse match (tender → job) would work
1. Take an awarded tender: body, year, indent, winner, ward, value, title, award date.
2. Find candidate jobs in the bills: same contractor and ward, a bill after the award date, an amount near the value.
3. Score candidates on title vs bill description.
4. Confirm from the job's papers: the same indent must be printed there.

- Steps 1–3 give candidates, not facts. The early contractor + ward + date test found 0 of 19.

## 11. Changes made
| File | Change |
|---|---|
| `CONTEXT.md` | Added a line: bills-file papers lift tender links to 735 of 2,133 (34%), N6. It tells readers to quote N6. |
| `pipeline/tender_to_job/README.md` | New brief for the other Mac: goal, findings, method, traps, open decisions. |
| `pipeline/tender_to_job/CONVERSATION_2026-11-24.md` | This narration. |

- Nothing is committed. No data or site files changed.

## Open
- Inputs for the other Mac (`tenders.parquet`, `payments.parquet`) are outside git.
- To decide: scope (roads or all), years (KPPP only or eProc too), Gemini cost for step 4.
- Two `CONTEXT.md` lines may be stale and were left as they are:
  "KPPP tenders" for the whole workbook, and "per-department counter".
