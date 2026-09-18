# Road Works — Govindarajanagar

A map of public road works in the Govindarajanagar constituency, Bengaluru.
Click any road segment to see what was spent on it, who built it, whether the
contractor is still liable for defects, and what has been tendered for that ward.

**Live:** _(add the Vercel URL here after the first deploy)_

## Why this exists

Bengaluru publishes road-works data across several portals, but nothing links a
tender, a payment, a contractor and a location into one view. A resident cannot
ask "what happened on my road?" and get an answer.

This prototype answers that for one constituency.

## What is on the map

| | |
|---|---|
| Works | 19 |
| Road segments | 96 |
| Road length | 12.76 km |
| Wards | 6 |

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
   coordinate pair. The distance between the transcribed coordinates was compared
   against the printed length. Median ratio **1.00** across all 96 segments, and
   zero coordinates fell outside Bengaluru's bounds.

## Honest limits

- **Straight lines.** BBMP records a start and an end point per segment, not a
  path. A curved road draws as a chord.
- **Gaps in segment numbers** are real — BBMP files only the segments worked on.
- **19 of 75 works** in this constituency have a usable Road History document.
  A blank ward means "no document", not "no spending".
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
