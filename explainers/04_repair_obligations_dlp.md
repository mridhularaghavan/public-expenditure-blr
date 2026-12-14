# Who must fix a road after it is finished

**In short**
- After a work is finished, the contractor must still fix defects for a set time. This time is the **Defects Liability Period (DLP)**.
- During the DLP, the contractor repairs defects **at their own cost**. If they do not, BBMP can charge them for the repair.
- A work under DLP is **finished**. DLP does not mean construction is still going on.

*Draft, 31 Oct 2026. Source type in brackets: [P] primary, [D] our own data. Numbers point to Sources.*

## What a defect is
- The BBMP contract defines a **defect** as "any part of the Works not completed in accordance with the Contract". [P 1, Conditions of Contract, definitions]
- Examples: a surface that breaks up, a drain cover that sinks, a footpath slab that cracks. The contract does not list examples. These are ours.

## When the clock starts and stops
- The DLP starts at **Completion**. [P 1, clause 31.1]
- Its length is written in the **Contract Data**, a short table near the end of the tender document. A typical line: "The Defects Liability Period is 1 years from the date of completion of Work". [P 1]
- **The DLP gets longer while defects stay unfixed.** The contract says it "shall be extended for as long as Defects remain to be corrected." [P 1, clause 31.1]
- Some signed agreements start the clock at the **final bill**, not at completion. A final bill can come months after completion. [D 2]

## How long it usually is
| Length | Awarded Bengaluru tenders, Apr–Oct 2026 |
|---|---:|
| 1 year | 68 |
| 2 years | 36 |
| 3 years | 27 |

- Source: Contract Data lines in 133 tender files. [D 3]
- Older signed agreements show the same pattern: mostly 12 or 36 months. [D 2]

## What the contractor must do
| Step | Who | What the contract says |
|---|---|---|
| 1. Find the defect | BBMP (the "Employer") | BBMP checks the work and tells the contractor about defects. [P 1, cl. 29.1] |
| 2. Give notice | BBMP | Notice must be given **before the DLP ends**. [P 1, cl. 31.1] |
| 3. Fix it | Contractor | Within the time BBMP's notice sets. [P 1, cl. 31.2] |
| 4. If not fixed | BBMP | BBMP works out the cost of the repair, and the contractor pays it. [P 1, cl. 32.1] |

- The contractor also repairs any loss or damage caused by their own acts, up to the end of the DLP, at their own cost. [P 1, cl. 44.1]

## The money BBMP holds back
- Before signing, the contractor gives BBMP a **security deposit**: 5% of the contract price. [P 1, ITT cl. 29.1]
- The deposit must stay valid until **30 days after the DLP ends**. [P 1, cl. 29.1 and Section 10]
- BBMP can take money from this deposit if the contractor does not pay. [P 1]
- At the end of the DLP, BBMP issues a **Defect Liability Certificate** and makes the final payment. [P 1, cl. 47.1]

## Where BBMP prints the DLP dates
- The **Road History sheet**, page 2, prints "Defect Liability Period From" and "To". [D 4]
- The **signed agreement** often prints a length and the event that starts it. [D 2]
- The two sources **disagree on 24 of 39** works that have both. This does not prove either is wrong. They may measure different things. [D 2]
- **Completion certificates do not print the DLP.** 0 of 44 in a pilot. [D 5]

## How we show it on this site
- **Still under repair guarantee** = the work has a completion date, **and** its DLP end date is today or later.
- We show the end date and where it came from:
  - **Documented:** the date is printed on the Road History sheet.
  - **Calculated:** completion date plus the length in the agreement. We mark it "estimated".
- If we have no DLP date, we say **"not known"**. We never say "expired" without a date.
- For 1,198 of 2,133 road works, we do not know the DLP yet. [D 6]

## What a resident can do
- If a road under DLP has a defect, report it to the ward engineer and name the work number.
- The contractor must fix it at no cost to the public, if BBMP gives notice before the DLP ends.
- Or use **Report on Sahaaya (1533)** on the work's page.

## Sources
1. BBMP standard tender document for works (KW-4 format): Instructions to Tenderers cl. 29; Conditions of Contract cl. 29–32, 44, 47; Contract Data; Section 10 (bank guarantee format). [P] Text read from a BBMP road-maintenance tender for Ward 139 Moodalapalya, `data/tender_docs_txt/0ba31853c0ab.txt`. The "Uncorrected defects" clause appears in 19 of the 35 tender texts on disk; the DLP-extension sentence in 17.
2. Our reading of 81 signed agreements (WO-6) for 62 jobs, 19 Sep 2026. [D] `docs/findings/FINDINGS-2026-09-19-defect-liability-in-agreements.md`
3. Our text search of KPPP tender files for 196 awarded tenders, 31 Oct 2026. [D] `ped-map/pipeline/nit_period_awarded/tender_periods.json`
4. Road History sheets, page 2. [D] DLP dates found on 83% of clearly named Road History documents.
5. Completion-certificate DLP pilot, 31 Oct 2026. [D] `ped-map/pipeline/cc_dlp/`
6. DLP status for the 2,133 road jobs. [D] `ped-map/pipeline/delivery/summary.json`: 61 active, 874 expired, 1,198 unknown, as of 31 Oct 2026.

## Not found / open questions
- **Which date is right when the Road History sheet and the agreement disagree?** No rule found. We show the printed Road History date and note the conflict.
- **Does BBMP publish DLP notices or Defect Liability Certificates?** None found in the document lists.
- **The complaint channel** for DLP repairs in each GBA corporation. Not found.
- **The state or BBMP circular that sets the default DLP length** (1, 2 or 3 years) by type of work. Not found.
