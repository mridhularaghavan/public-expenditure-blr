# Bengaluru Road Works

A map of public road works across Bengaluru.
Click any road segment to see what was spent on it, who built it, whether the
contractor is still liable for defects, and what has been tendered for that ward.

**Live:** https://public-expenditure.vercel.app

## Why this exists

Bengaluru publishes road-works data across several portals, but nothing links a
tender, a payment, a contractor and a location into one view. A resident cannot
ask "what happened on my road?" and get an answer.

This prototype answers that for 62 works across nine zones.

## What is on the map

| | |
|---|---|
| Works | 62 |
| Road segments | 258 |
| Road length | 31.14 km |
| Wards | 39 |
| Zones | 9 |

Two datasets are combined, and each work states which it came from:

- **Govindarajanagar set** — 19 works read one page at a time, the original
  hand-checked sample.
- **Citywide pilot** — 43 works from a stratified 100-document sample drawn
  across all nine zones, extracted with `gemini-3.1-flash-lite`.

Every field comes from the **BBMP Road History Data Sheet** for that job number —
a PDF published by BBMP's Engineering Department. Nothing is estimated or inferred
unless the interface says so.

## How the data was made

1. Road History PDF links were read from the `source_document_urls` column of a
   BBMP bills export.
2. Placeholder uploads (`Not Applicable.pdf`, `BLANK.pdf`, …) were filtered out —
   32% of them.
3. The remaining PDFs were downloaded and screened for HTTP 404 pages saved under
   a `.pdf` name, and for zero-page files.
4. Pages were rendered at 150–200 dpi and read. Most have no text layer; the few
   that do include scanner-generated layers with mangled labels, so every document
   was read visually.
5. **Validation:** each segment carries both a printed length and a start/end
   coordinate pair. The distance between the transcribed coordinates is compared
   against the printed length, and every point is checked against Bengaluru's
   bounding box. **Only segments passing both gates appear on this map.**
   No segment is trusted because a model said so.

## Honest limits

- **Straight lines.** BBMP records a start and an end point per segment, not a
  path. A curved road draws as a chord.
- **Gaps in segment numbers** are real — BBMP files only the segments worked on.
- **Coverage is thin and uneven.** A stratified pilot of 100 documents found
  that files clearly named "Road History" yield coordinates 86% of the time,
  while files with unclear names yield almost none. A ward with nothing on the
  map means "no usable document", not "no spending".
- **Tender links are two different strengths.** A `Package-GRN-N` code shared by
  the work and the tender description is a direct match and is labelled `LINKED`.
  Everything else is ward-name context and is labelled as a candidate, not a fact.
- Ward numbers change between BBMP ward schemes. The number shown is the one
  printed on the source document.

## Running locally

No build step. Any static server works:

```bash
python3 -m http.server 4173
```

Then open http://localhost:4173

## Files

```
index.html          layout, header, search
app.js              map, filters, search, detail card
style.css           theme
data/works.json     19 works with their segments
data/tenders.json   tender context, by package and by ward
```

## Data sources

- BBMP Road History Data Sheets — `accounts.bbmp.gov.in`
- BBMP bill payments export
- Karnataka public procurement tender export (KPPP / e-proc)
