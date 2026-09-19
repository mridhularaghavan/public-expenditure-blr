# pipeline — where the data comes from

## What this is, in one line

**This turns BBMP's scanned PDFs into the numbers the map shows.**

## The longer version, plainly

BBMP publishes a pile of paperwork for every road work — a road history sheet,
an agreement, a bill, photographs, a completion certificate. Most of it is a
**photograph of a piece of paper**, saved as a PDF. A computer cannot read it
by itself.

This folder is the machinery that reads it:

1. **Fetch** — download the PDFs from BBMP's server. Politely: three at a time.
2. **Render** — turn each page into an image.
3. **Read** — show the image to a model and ask for specific fields.
4. **Check** — prove the answer with arithmetic before believing it.

Step 4 is the important one. A model will confidently give you a wrong number.
So no number is accepted because it looks right. Every number has to survive a
test that does not involve the model at all:

- A road segment prints **both** its length and its two end coordinates. The
  distance between the coordinates must match the printed length. If it does
  not, the segment is rejected.
- A contract value must sit **below** the sanctioned amount, and not absurdly
  below. Outside that band it is a misread.
- A stated saving must equal sanctioned minus final. If it does not, it is
  marked inconsistent and not used.

**A model is never asked how confident it is.** Confidence is something we
measure, not something we ask for.

## Why it is called "pilot"

It began as a measurement, not a data run. The question was: *if we try to
read 100 of these documents, how many will actually give us anything?* The
answer was 86% for well-named road history sheets and 0% for files named
"LETTER". That let us skip a quarter of the corpus for free.

The name stuck. It is now the whole reading pipeline, not just the trial.

## The scripts

| Script | What it reads | What it produces |
|---|---|---|
| `rh_pilot.py` | The original 100-document yield test | `results.csv` |
| `extract_testset.py` | Road history sheets | `testset/<job>.json` — coordinates, street id, dates, contractor |
| `tender_link.py` | Agreements, BoQs, tender notices | `tender_link/state.json` — contract values, the tender key where it exists |
| `extract_cc.py` | Completion certificates | `cc/completion.json` — final cost, saving or excess |
| `extract_template.py` | A blank example to copy | — |

The map's own builders live one level up and read these outputs:
`build_roads.py`, `build_documents.py`, `build_contracts.py`.

## Running it

Each script takes a step name, and each step is safe to stop and restart.
Already-finished files are skipped.

```bash
python3 tender_link.py fetch     # download
python3 tender_link.py text      # free pass: any text layer?
python3 tender_link.py vision    # read the scans
python3 tender_link.py report    # what we got
```

Reading needs an API key, in `pipeline/.env.docs`:

```
GEMINI_API_KEY=...
```

That file is git-ignored and must stay that way. If it is missing, the scripts
fall back to the key in your shell.

## What is NOT stored here

The downloaded PDFs and the rendered images — about **1.3 GB**. They are
git-ignored because every one can be fetched or re-rendered. What is committed
is the code and the small JSON results, which are the part that cost money and
time to produce.

## Two things learned the hard way

- **Blank pages are not always in English.** `kali.pdf` is ಖಾಲಿ — "empty". An
  English-only filter under-counts them.
- **A missing file comes back as a web error page saved as a PDF**, about 283
  bytes. Checking the file size does not catch it. You have to look inside.
