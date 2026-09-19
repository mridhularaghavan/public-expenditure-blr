# Road History pilot — results

100 documents, stratified by filename risk bucket. Run 18–19 Sep 2026.
Extraction: `gemini-3.1-flash-lite`, temperature 0, JSON response mode.
Validation: arithmetic only — no model was asked how confident it was.

## Headline

**Only bucket A is worth extracting at scale.** It is 64% of the corpus and
yields almost everything. Buckets D and E — 378 documents, 25% of the corpus —
yield essentially nothing and should be skipped.

## Yield per bucket

| Bucket | n | is a Road History sheet | has coords | DLP dates | Street ID | sanctioned amount |
|---|---|---|---|---|---|---|
| **A** says Road History / RH | 42 | **98%** | **86%** | **83%** | **88%** | **93%** |
| **B** says road, not history | 12 | 58% | 42% | 42% | 42% | 67% |
| **C** camera/scan name | 12 | 25% | 25% | 25% | 25% | 25% |
| **D** says LETTER | 8 | **0%** | 0% | 0% | 0% | 0% |
| **E** unclear name | 26 | 12% | **0%** | 0% | 4% | 19% |

165 coordinate-validated segments were extracted from the 100 documents.

## What buckets D and E actually are

The model was asked to name the document type when it was not a Road History
sheet. For bucket E:

```
  4  (no label given)        2  DPR Work
  3  Blank Page              1  Administrative Sanction
  3  Not Applicable          1  Job Number Certificate
  2  Blank page              1  Road Improvement Map
  1  blank document          1  Blank document
```

Bucket D is two scanned images — one blank sheet with "Not Applicable"
handwritten on it, one reading Kannada **ಅನ್ವಯಿಸುವುದಿಲ್ಲ** ("not applicable") —
re-uploaded against six different job numbers.

The one bucket E document with a segment table was a **log book**: 9 rows,
every coordinate empty.

## Projection to the full corpus

| Bucket | Population | × coords rate | Documents worth reading | Segments |
|---|---|---|---|---|
| A | 977 | 86% | **837** | ~3,046 |
| B | 100 | 42% | 42 | ~143 |
| C | 69 | 25% | 17 | ~96 |
| D | 83 | 0% | **0** | 0 |
| E | 295 | 0% | **0** | 0 |
| | **1,524** | | **≈896** | **≈3,285** |

Skipping D and E removes **378 downloads — 25% of the corpus — at no cost.**

## Failure modes found and fixed

| Problem | Cause | Fix |
|---|---|---|
| Invalid JSON | Model copied the hyphen that separates latitude from longitude into the number: `13.04093905488-` | regex repair before parsing; sharper prompt |
| Truncated output | Multi-road package tables exceed 16k tokens | `max_output_tokens=32000` |
| `AttributeError: 'list' has no attribute 'get'` | Model occasionally returns a bare list instead of an object | `normalise()` / `coerce()` recover it |
| 12 duplicate documents | Same file uploaded against sibling jobs | dedupe by SHA-256, not filename |

Placeholder detection by filename is **not sufficient**: `kali.pdf` (ಖಾಲಿ,
"empty"), `Not App.pdf` and `LETTR.jpg` all passed an English placeholder
regex and all are blank.

## Model notes

On this API key, `gemini-flash-latest` and `gemini-3.5-flash` returned 503
overloaded and `gemini-pro-latest` returned 429 quota exceeded.
`gemini-3.1-flash-lite` and `gemini-flash-lite-latest` worked throughout.

Accuracy was not the constraint. Every coordinate the model returned for the
first three test documents matched the length printed on the same page to a
ratio of 1.00. The cheapest model was accurate enough; the validator is what
proves it, not the model's own confidence.

## Recommended full run

1. Extract buckets **A, B and C only** — 1,146 documents, not 1,524.
2. Deduplicate by SHA-256 before downloading.
3. Keep the length-ratio gate. It is the only independent check.
4. Expect roughly **896 documents with usable coordinates** and **~3,285 road
   segments** — against 96 segments mapped today.
