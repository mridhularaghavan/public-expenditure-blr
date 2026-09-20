# Findings — the defect liability clause in BBMP agreements

Session of 19 Sep 2026. Written after the measurement, before any code changed.

Two questions were asked:

1. Does the contract agreement print a Defect Liability Period?
2. Is there an Annual Maintenance Clause?

Both are now answered by measurement over **81 agreements**.

---

## The answer, in three lines

- **Yes, the agreement prints a liability period.** 44 of 81 documents carry
  one, covering 42 jobs.
- **No, there is no Annual Maintenance Contract.** Zero of 81 agreements use
  "AMC" or "annual maintenance contract". BBMP writes one post-completion
  liability period instead.
- **The agreement and the Road History sheet disagree on 24 of 39 works.**
  The map currently shows only the Road History figure, and shows it as fact.

---

## Why this matters

The map carries a red stamp reading **Still liable**. It means a contractor
can still be made to repair this road at their own cost. That stamp decides
whether a citizen has someone to complain to.

It is built from one source. A second source exists, says something different
62% of the time, and nobody had read it.

---

## Method

| Step | What was done |
|---|---|
| Source | Slot `WO-6`, the signed agreement. Already downloaded. |
| Files | 95 PDFs on disk → **81 unique** after SHA-256 dedupe → 62 jobs. |
| Text layer | Only 10 of 95 have one. The rest are scans. |
| Reading | First 4 pages rendered at 175 dpi and read by vision. |
| Cost | No new downloads. The PDFs were fetched in an earlier run. |

The clause sits early. 50 of 81 documents are 2 pages or fewer, and no
agreement in this set runs past 4 pages, so **nothing was cut off by the page
cap**. Of the 44 clauses found, 31 were on page 2, 12 on page 3 and 1 on
page 4.

---

## 1. What the agreements carry

| | Documents |
|---|---|
| **Repair or maintenance clause** | **44** (42 jobs) |
| Security-deposit refund period only | 19 |
| No clause of any kind | 14 |
| Failed to read | 4 |

43 of the 44 gave a usable term. One is flagged and not published — see
*Two traps* below.

**A job can have two agreements**, one carrying the clause and one not. The
term is taken from the document that carries it, not from the first document.

### The terms

| Term | Jobs |
|---|---|
| 12 months | 27 |
| 36 months | 13 |
| 24 months | 3 |
| 6 months | 1 |

### The clock is not the same clause to clause

| Starts from | Jobs |
|---|---|
| Date of completion | 31 |
| **Date of final bill** | 9 |
| Not stated | 4 |

This is not a detail. A final bill can follow completion by months. Two works
with "12 months" on paper can stop being covered on very different days.

> "The Maintenance Period is 3 (THREE) years from Completion of the Work"
> — `018-20-000011`

> "shall rectify all the defects developed within the guaranteed period of
> 3 (Three) years from the date of Final Bill" — `054-23-000001`

---

## 2. BBMP writes this eight different ways

| Label printed | Documents |
|---|---|
| Defect Liability Period | 15 |
| Guaranteed Period | 9 |
| Maintenance Period | 7 |
| DLP Period | 4 |
| Defects and Liability Period | 3 |
| Defects Liability Period | 2 |
| Defective Liability Period | 1 |
| The Maintenance Period | 1 |

**A keyword search for "defect liability" would have missed 20 of 44.** Any
future grep over this slot must match on the obligation, not the label.

---

## 3. The disagreement with the Road History sheet

39 jobs have a liability period in **both** documents.

| | Jobs |
|---|---|
| Agree within 2 months | 15 |
| **Disagree** | **24** |

The direction is mixed. This is not a constant offset, so it cannot be
corrected by a rule.

| Job | Road History | Agreement | Agreement's clock |
|---|---|---|---|
| 052-23-000001 | 9 mo | 36 mo | completion |
| 033-23-000002 | 3 mo | 12 mo | completion |
| 018-20-000011 | 24 mo | 36 mo | completion |
| 018-20-000129 | 24 mo | 12 mo | completion |
| 054-23-000006 | 36 mo | 24 mo | final bill |
| 083-23-000003 | 12 mo | 24 mo | final bill |

**What is NOT established.** This does not prove the Road History sheet is
wrong. The sheet prints two fixed dates; the agreement prints a duration and
a starting event. They may be measuring different things. What is established
is that the site shows one number as fact while a second document, from the
same work, says otherwise.

---

## 4. Annual Maintenance Contract — it is not there

81 agreements. Zero mentions of "AMC" or "annual maintenance contract".

**Inferred:** BBMP does not raise a separate annual maintenance agreement for
these road works. The post-completion liability period is the whole mechanism.
81 documents is enough to stop looking in this slot. It is not enough to say
BBMP never does this anywhere.

---

## Two traps, both hit during this run

**1. The deposit-refund sentence is not a defect clause.**
BBMP agreements print:

> "...shall be released only after the guarantee period of one year without
> any interest thereon."

That names a period and creates no duty to repair anything. It is about
refunding the security deposit. A first pass read it as a liability clause in
**4 of 10** documents. The prompt now names that sentence and asks the model
to classify what it found, instead of answering yes or no. All 4 were then
correctly rejected.

**2. Do not let the model do arithmetic.**
Asked to convert "12 months", a model returned **3**. The conversion now
happens in Python, from a number and a unit reported exactly as printed, and
the result is checked against the quoted sentence by regex. 37 of 37 agree.

A first version of that check was also wrong. Where model and sentence
disagreed it took the sentence's first number — and on `052-22-000013` the
sentence held two periods:

> "complete the same within 6 Months ... and Maintenance period ... One year
> from date of completion"

The first number is the time allowed to **build**, not the time liable after.
A disagreement is now **flagged and dropped**. Nothing is published from it.
That is 1 of 44.

---

## Honest limits

- 4 of 81 documents failed to read. They are re-runnable, not lost.
- 14 documents print no clause at all. Silence is not proof there is no
  liability period; the tender conditions may carry it, and those were not read.
- Every term here was read by a model from a scan. The quoted sentence travels
  with each one, so a reader can check it. Nothing is confirmed against a
  second document.
- 62 jobs is the sample. The corpus holds 5,742 agreements.

---

## Where the evidence is

Results and the reading script are **not yet in the repo**. They sit in a
session scratchpad, which is temporary:

- `amc_all.json` — one row per agreement: clause kind, term, clock, the
  verbatim sentence, the page, and the arithmetic check.
- `amc_run.py` — the prompt and the checks described above.

**This must be moved into `pipeline/` before the findings can be relied on.**
A findings file whose evidence has been deleted is worth nothing.

---

## Next measurement

Read slot `WO-9`, the tender notification, for the same 62 jobs. Two of the
agreements point at tender conditions they do not quote. If `WO-9` carries the
period, the 14 silent agreements may be answerable without guessing.

Nothing should be shown on the map until the term, the clock and the sentence
can all be published together. A period without its starting event is not a
date, and the map shows dates.
