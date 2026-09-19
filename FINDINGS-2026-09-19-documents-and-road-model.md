# Findings — document types and the road data model

Session of 19 Sep 2026. Written before any code changed.

Three questions were asked. This file answers the two that could be answered
by measurement, and states plainly what is still unmeasured.

1. Which document types exist, and which are worth extracting?
2. Can the tender ↔ work join be solved at scale?
3. What must change so the map can aggregate by road, not by work order?

Sources used: `bills-filtered-2026-09-17.xlsx` (the `source_document_urls`
column), `tenders-filtered-2026-09-17.xlsx`, `pilot/extracted/*.json`,
`ped-map/data/works.json`, and 18 documents downloaded by hand.

---

## 1. Document types are solved, and it cost nothing

BBMP names every uploaded file with a **slot code**. The code is the first
token of the filename. It says which box on the upload form the file went
into, which is a statement of what the document is meant to be.

```
WB-RH--69847934-RoadHistoryRpt.pdf
^^ ^^
|  └── slot code
└───── stage: WO = work order stage, WB = bill stage
```

This needed no model, no OCR and no downloads. It parses **99.0%** of the
corpus — 1,376 of 132,288 filenames do not match.

### The corpus

| | Count |
|---|---|
| Bills read | 6,728 |
| URL mentions | 153,432 |
| **Unique document files** | **132,288** |
| Job numbers covered | 5,099 |

### What each slot holds

Slot meaning was read off the descriptive tail of the filename, counted across
all files in that slot. "Empty" counts filenames that say `kali` (ಖಾಲಿ),
`blank`, `blonk`, `not applicable`, `N A` or similar.

| Slot | Document | Files | Empty | Worth extracting? |
|---|---|---|---|---|
| WO-1 | **Estimate** | 6,150 | 7% | Yes — the asking price |
| WO-2 | Administrative Sanction | 5,654 | 6% | Yes — approval date, authority |
| WO-3 | Technical Sanction | 5,689 | 6% | Yes — sanctioned amount |
| WO-4 | **Schedule B / BoQ** | 5,721 | 10% | **Yes — carries the tender indent** |
| WO-5 | Schedule B, second copy | 3,358 | 40% | No — duplicate of WO-4 |
| WO-6 | **Agreement** | 5,742 | 5% | Yes — contract value, parties |
| WO-7 | Work Order | 5,745 | 5% | Yes — order number and date |
| WO-8 | DPR / PMC work order | 5,670 | 53% | Low priority |
| WO-9 | **Tender notification** | 6,706 | 8% | **Yes — carries the tender indent** |
| WO-10 | PMC work order | 5,682 | 53% | No — mostly empty |
| WO-11 | Contractor PAN card | 5,488 | 12% | **No — see privacy below** |
| WO-12 | Contractor GST certificate | 5,464 | 11% | **No — see privacy below** |
| WO-13 | Contractor trade licence | 5,631 | 12% | **No — see privacy below** |
| WO-JC | Job code certificate | 5,716 | 4% | Yes — confirms the job number |
| WB-RH | **Road History** | 2,241 | 36% | Already in use |
| WB-MB | Measurement Book | 3,932 | 1% | Yes — what was actually built |
| WB-QC | Quality Control report | 2,940 | 10% | Yes — was it tested |
| WB-CC | Completion Certificate | 2,567 | 12% | Yes — the completion date |
| WB-Bill | Bill form | 2,880 | 1% | Yes — amount claimed |
| WB-IR | Inspection Report | 1,885 | 36% | Medium |
| WB-photo1/2/3 | Before / during / after | 7,174 | ~8% | Yes — the citizen-facing proof |
| WB-Chart | Bar chart, lead chart, sketch | 1,739 | 52% | Low |
| WB-GSTInv | GST invoice | 1,773 | 35% | Low |
| WB-Ot | Catch-all | 12,953 | 0% | Mixed — see note |
| BA | Bill annexures | 10,357 | 0% | Mixed |
| Pmc | PMC report | 2,055 | 31% | Low |

Totals by family: WO-* 78,416 · WB-* 40,084 · BA 10,357 · Pmc 2,055.

**Note on WB-Ot and BA.** These two are 18% of the corpus and hold no single
type. Their most common tails are `emb` (extra measurement book), `eot`
(extension of time), `drudikarana`, `note sheet`, `sketch` and `royalty`.
`eot` matters — it changes the defect liability window. Treat WB-Ot as a
second pass, classified by tail, not as one type.

### Coverage for the 58 jobs already on the map

2,868 files. Coverage is near total, so the deepening in part 1 is not
blocked by missing documents.

| Document | Jobs covered (of 58) |
|---|---|
| Road History, Agreement, Work Order, Job code, photos | **58** |
| Measurement Book, Bill form | 57 |
| Estimate, AS, TS, Schedule B | 55 |
| Tender notification | 55 |
| Completion Certificate | 52 |

### Privacy — a decision is needed before extraction

WO-11, WO-12 and WO-13 are **16,583 files of contractor identity documents**:
PAN cards, GST certificates, trade licences. A PAN card is a government ID
with a photograph and a date of birth. BBMP published these; that does not
mean the project should republish them.

Recommendation: **never download, never extract, never link these three
slots.** Skipping them also removes 12% of the corpus at no cost to the
story. Contractor name and registration number are already on the Road
History sheet and are legitimately public.

---

## 2. The tender join is findable — the indent number is in the documents

`CLAUDE.md` calls this the central open problem. It is not unsolved. It is
unread.

`WORK_INDENT<n>` is the KPPP key. A tender number looks like
`BBMP/2022-23/OW/WORK_INDENT50376`. The tenders file holds **37,241 rows with
an indent, 24,153 distinct**.

### Direct evidence

18 documents were downloaded and opened. Two printed the indent in plain text:

| Document | Slot | Text found |
|---|---|---|
| `WO-4--65281871-Sc-b.50376.pdf` | Schedule B | `wORK_INDENT50376` |
| `WO-9--55010269-NOTIFICATION.pdf` | Tender notification | `WORK_INDENT8194` |

The first is the stronger result. `CLAUDE.md` already says to map works to
tenders "using the tender indent number, from the contract agreement or BoQ
first". The BoQ is slot WO-4. It is there, and it is readable.

### A free partial join, available today

Some filenames carry the indent themselves — `Sc-b.50376.pdf`,
`Est.50376.pdf`. Matching 5-and-6-digit numbers in filenames against known
indents gives:

| | |
|---|---|
| Files matched | 558 |
| **Jobs matched** | **163** (3.2% of 5,099) |
| Jobs with exactly one candidate | 158 |

Against 12 jobs from `Package-GRN`, this is a 13× improvement for zero
downloads. Job `012-18-000016` → indent 50376 is confirmed true: the same
document's text contains `WORK_INDENT50376`.

**A warning that cost an hour.** Matching 3-and-4-digit numbers appears to
give 1,646 jobs — 32%. It is noise. `140-20-000005` matching `140` is the
ward number, not a tender. Only accept 5 digits and up.

### What is not yet measured

The three Agreement PDFs sampled had **no text layer** — 44, 44 and 22
characters. They are scans. So the scale path for the indent is not a grep;
it is OCR or a vision model over WO-4 and WO-9.

I do not know the text-layer share per slot across the corpus. That is the
measurement that was interrupted, and it decides whether part 2 is an
eight-hour model run or a twenty-minute one. It is the first thing to run.

---

## 3. Why road-level aggregation fails today

The map cannot tell a road's story because the current data model has no
reliable road key. Three specific defects.

### Defect A — the wrong field is used as road identity

The Road History sheet prints Street ID **twice**, and they mean different
things.

| Where | What it holds | Example |
|---|---|---|
| Page 1 header | **Every street in the ward.** Ward context. | `I0411,W0421,W0103,W0098,W0105,W0103,W0107,...` — 14 to 25 IDs |
| Section 3, Contractor Details | **The one street this work is on.** | `Street ID: W0105` |

`works.json` stores the header list. Only **17 of 62** works have a single
street ID in that field. **30 of 62 hold six.** You cannot group by a field
that holds six values, so the rollup silently does nothing.

Fix: read section 3. Keep the header list under a different name —
`ward_street_index` — because it is useful ward context, just not identity.

### Defect B — one PDF can hold two complete Road History sheets

`P076.pdf` is six pages. It is not one long sheet. It is **two sheets**:

| Pages | Ward | Street ID | Segment_No |
|---|---|---|---|
| 1–3 | 194 Gottigere | W0105 | `194/S-W0105/S13090` |
| 4–6 | 195 Konanakunte | W0096 | `195/S-W0096/S13091` |

The extraction prompt returns **one record per file**. The second sheet and
all its segments are dropped without an error.

Scale of the loss: 8 of 42 usable bucket-A documents have 4 or more pages,
and a single sheet is 3 pages. 6 of 23 documents with a text layer mention
"Job No" more than once. So roughly **one in five Road History PDFs is
affected**. Those are whole roads missing from the map.

Fix: split by sheet before extracting. One output record per sheet, keyed by
`(job_number, segment_no)`, not by file.

### Defect C — works are not deduplicated

`works.json` holds 62 records for 58 job numbers. `071-19-000034` appears
three times. Same work, drawn three times, counted three times in the
"62 works" headline.

Fix: dedupe on `(job_number, segment_no)`. Keep the document SHA-256 on each
record so a duplicate upload is visible rather than silently merged.

### The key that does work

`Segment_No` is well formed and parses cleanly:

```
194 / S - W0105 / S13090
 |    |    |        └── segment series id
 |    |    └── STREET ID  ← the road key
 |    └── S = street, C = cross
 └── ward number
```

It parses for **51 of 62** works — 82%, without touching the header field at
all. And the segment numbers inside one sheet are **non-consecutive**
(1, 2, 7, 8, 10, 11). That is not a bug. It means `Seg No` indexes a series
that belongs to **the road**, not to the work. A later work on the same road
will reuse the same segment numbers. That is precisely the join needed to
build a road's history over time.

### Does the rollup actually pay off?

Honest answer: not yet, at this sample size. Across the 62 works there are 46
distinct streets, and only five streets carry more than one work:

```
W0316 ×2   W0242 ×2   W0046 ×2   W0319 ×2   W0345 ×2
```

Five roads with a history. That is thin. The rollup becomes worth a redesign
after the full run over 1,146 documents, which is a 20× increase in works.

**This changes the order of the three parts.** Part 3's value depends on
part 2 finishing first.

---

## What the model should become

Today: one flat list of works. Proposed: the road is the primary object.

```
ROAD            street_id (W0105)
  name          street name, else the most common landmark
  ward,zone     from Segment_No and the sheet
  └── SEGMENT   street_id + seg_no          ← geometry lives here
        └── WORK        job_number          ← an event on a segment
              ├── TENDER    indent number, with method + confidence
              ├── BILLS     payments against the job
              └── DOCUMENTS by slot code
```

Concrete changes, in order:

1. Split multi-sheet PDFs. One record per sheet. *(Defect B)*
2. Read Street ID from section 3. *(Defect A)*
3. Parse `Segment_No` into ward, kind, street_id, series id.
4. Dedupe on `(job_number, segment_no)` and file SHA-256. *(Defect C)*
5. Emit `roads.json` keyed by `street_id`: rolled-up spend, date range,
   contractors, DLP state, work count, document count.
6. Build road geometry as the union of its segments across all works, with
   near-identical repeats collapsed.
7. Attach tenders by indent. Every link carries `method` and `confidence`,
   per the standing rule in `CLAUDE.md`.

### One open gap in the UI plan

A road needs a human name. `W0105` is not one. The sheet prints "Street
Name" and "Significant Landmark", but Street Name was **blank** on one of the
two sheets in `P076`. Fall back to the most frequent `from_landmark` across
the road's segments, and mark it as derived.

---

## Configuration

Document extraction will use a separate API key at **`pilot/.env.docs`**,
git-ignored, read only by the document-extraction script. The Road History
pipeline keeps its existing key and is not touched.

---

## Next measurement

Text-layer share per slot, over a stratified sample of WO-4, WO-9, WO-6,
WO-1, WB-CC and WB-MB. It sizes the full run and decides grep versus vision.
Nothing else should start before it.
