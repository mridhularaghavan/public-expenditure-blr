# Bengaluru Road Histories

Pick a road. See every public work done on it — what was spent, by whom, when,
and the documents behind it.

**Live:** https://public-expenditure.vercel.app

## Why this exists

Bengaluru publishes road-works data across several portals, but nothing links a
tender, a payment, a contractor and a location into one view. A resident cannot
ask "what happened on my road?" and get an answer.

The answer is a **road**, not a work order. That is the whole design.

## What is on the map

| | |
|---|---|
| Roads | 88 |
| Works | 19 |
| Segments | 103 |
| **Roads carrying more than one work** | **7** |
| Wards | 6, in Govindarajanagar |

Scope is deliberately small. These 19 works were read one page at a time and
checked field by field. Correct beats wide.

## The road key

A BBMP Road History sheet prints the Street ID **twice**, and the two mean
different things:

| Where | What it holds |
|---|---|
| Page 1 header | **Every street in the ward** — up to 25. Ward context. |
| Section 3, Contractor Details | **One** street. The road this work was on. |

The road id is read from `Segment_No` (`103/S-W0316/S12667`) and cross-checked
against section 3. They agreed 5 times out of 5 on the sheets with a text layer.
The id is accepted only when both agree.

**A work is not on one road.** All 19 works here touch several. So road
membership sits on the **segment**, never on the work. Where no sheet names a
stretch, the road id reads `GEO-nnnn` and the card says the road was found by
position alone. A street id is never borrowed.

## How the data was made

1. Road History PDF links read from `source_document_urls` in a BBMP bills export.
2. PDFs downloaded, then screened for HTTP 404 pages saved under a `.pdf` name,
   zero-page files, and placeholder uploads — including Kannada ones
   (`kali.pdf` is ಖಾಲಿ, "empty").
3. Pages rendered at 175 dpi and read visually. Most have no text layer.
   **One PDF can hold several complete sheets**; each is read separately.
4. Segments grouped into roads by their axis — sideways offset, gap along the
   road, and bearing. Distance between midpoints alone was not enough: it merges
   overlapping stretches but never two laid end to end.
5. **Validation:** every segment carries a printed length and a coordinate pair.
   The distance between the coordinates is checked against the printed length,
   and every point against Bengaluru's bounding box. All 103 passed.
   No model was ever asked how confident it was.

## Honest limits

- **Straight lines.** BBMP records a start and an end point, not a path. A
  curved road draws as a chord.
- **Geometry gives a stretch, not a whole road.** BBMP records short
  disconnected pieces. 44 of the 88 roads hold a single segment.
- **Some road ids rest on a thin margin.** A sheet's street id goes to whichever
  stretch holds most of its length. On `W0354` that margin is 6 metres.
- **Almost no tender links.** 2 of 19. We read 73 documents across the
  Schedule B, Agreement and tender notification slots. `WORK_INDENT` — the
  e-procurement key — appears in only 2 of them. The documents carry BBMP's
  own notification number instead, and that does not match the tender records.
  An unlinked work is not a work without a tender.
- **The agreed value is read by a model from a scan.** It is accepted only
  when it falls below the sanctioned amount and inside a plausible band. It is
  checked by arithmetic, not confirmed against a second document.
- **Gaps in segment numbers are real.** BBMP files only the segments worked on.
- Ward numbers change between BBMP ward schemes. The number shown is the one
  printed on the source document.

## Not published

Contractor PAN cards, GST certificates and trade licences — 16,583 files across
the corpus, upload slots `WO-11`, `WO-12`, `WO-13`. A PAN card carries a
photograph and a date of birth. BBMP published them; that is not a reason for
this project to. Contractor name and BBMP registration number are kept, because
the Road History sheet prints them.

## Running locally

No build step. Any static server works:

```bash
python3 -m http.server 4173
```

Then open http://localhost:4173

## Files

```
index.html             the page: one panel, one map
app.js                 map, filters, search, road view
design-tokens.css      the design system, single source of truth
style.css              the map, built only from those tokens
styleguide.html        what the system is, and why
data/roads.json        88 roads, their segments and their works
data/documents.json    1,026 documents by type, and the money
data/contracts.json    what was agreed, against what was sanctioned
data/retired/          the old 62-work build — served to nobody
pipeline/              how the PDFs are read — see pipeline/README.md
```

## Rebuilding

```bash
python3 pipeline/extract_testset.py    # read the PDFs   (needs an API key)
python3 build_roads.py                 # works  -> roads
python3 build_documents.py             # documents and money
python3 normalise_names.py --apply     # canonical spellings — ALWAYS after
                                       # build_roads.py, which rewrites the
                                       # file it tidies
python3 pipeline/tender_link.py fetch   # tender documents (needs a key for vision)
python3 build_contracts.py             # agreed value vs sanctioned
python3 export_before_after.py         # the before/after workbook
```

## Design

Monochrome, bento, serif. The system is defined in `design-tokens.css` and
documented at `/styleguide.html`.

Two rules worth knowing before changing anything:

- **Red means one thing.** `--stamp` marks a contractor still liable for
  defects. Not errors, not delete, not a brand accent.
- **No hard-coded colours.** `style.css` and `app.js` read every value from
  the tokens. The map reads them at runtime, so it cannot drift.

## Data sources

- BBMP Road History Data Sheets — `accounts.bbmp.gov.in`
- BBMP bill payments export
- Karnataka public procurement tender export (KPPP / e-proc)
