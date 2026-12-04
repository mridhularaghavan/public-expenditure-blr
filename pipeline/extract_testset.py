#!/usr/bin/env python3
"""
Re-read the original Govindarajanagar pilot PDFs with a road-aware schema.

This is NOT the full run. It is the 21 cached PDFs in out/rh_pdf/, used to
establish the road aggregation model before anything is scaled.

    python3 extract_testset.py            # every cached PDF
    python3 extract_testset.py 103-22-000013

What is different from extract_template.py, and why:

  1. Output is a LIST of sheets, not one record. One PDF can hold two
     complete Road History sheets for two different jobs. The old schema
     returned one object and silently dropped the second sheet.

  2. Street ID is asked for TWICE, by location, because the page prints it
     twice and the two mean different things:
       - header_street_ids : every street in the ward. Context, not identity.
       - street_id         : section 3 "Contractor Details". The real one.
     The old prompt asked for "street_id" without saying where, so the model
     returned the header list. That is why road grouping never worked.

  3. `segment_no` is parsed in code and cross-checked against `street_id`.
     Two fields printed in different places on the page must agree. That is
     the same discipline the coordinate check uses: never ask the model how
     confident it is, ask for two things that must match, then check them.

The key is read from pilot/.env.docs if that file exists, otherwise from the
environment. Document extraction is meant to move to its own key; this lets
it switch over by dropping the file in, with no code change.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.append(str(Path(__file__).resolve().parents[1]))  # repo, for ped.config
from ped import config  # noqa: E402


def _path(var: str, default):
    v = os.environ.get(var)
    return Path(v).expanduser().resolve() if v else default


PDFS = _path("RH_PDFS", config.DATA_DIR / "out" / "rh_pdf")
PNG = _path("RH_PNG", ROOT / "testset_png")
OUT = _path("RH_EXTRACTED", ROOT / "testset")

# A later run may already have rendered its pages, and may hold images as well
# as PDFs. Point RH_PAGES at a directory of <id>/p*.png and this reads those
# instead of rendering PDFs itself. RH_MANIFEST maps <id> back to a job number
# so the output keeps the same <job>.json name the road builder expects.
PAGES = _path("RH_PAGES", None)
MANIFEST = _path("RH_MANIFEST", None)
ENV_FILE = ROOT / ".env.docs"

DPI = 175
MODEL = os.environ.get("GEMINI_MODEL", "gemini-flash-lite-latest")


PROMPT = """You are reading a scanned BBMP "Road History Data Sheet".

Return ONLY a JSON object. No prose, no markdown fence.

IMPORTANT: one PDF can contain SEVERAL complete Road History sheets, one
after another, each for a different job number and ward. A single sheet is
normally 3 pages: General Details, Work Details / Contractor Details, then
an approval table. If the pages start over with a new "Road History Data
Sheet" heading, that is a NEW sheet. Return one entry per sheet.

{
  "sheets": [
    {
      "is_road_history_sheet": true/false,
      "actual_document_type": "only if the above is false",

      "header_street_ids": ["W0309", "W0321", ...],
      "street_id": "W0316 or null",
      "segment_no": "e.g. 103/S-W0316/S12667, or null",

      "ward_no": int or null,
      "ward_name": "string or null",
      "zone": "string or null",
      "street_name": "string or null",
      "significant_landmark": "string or null",
      "total_length_m": float or null,
      "job_no": "e.g. 103-22-000013, or null",
      "work_name": "string or null",
      "sanctioned_amount": integer rupees or null,
      "sanctioned_year": "e.g. 2022-23, or null",
      "work_order_no": "e.g. EE/GRN/WO/116/2022-23, or null",
      "work_order_date": "YYYY-MM-DD or null",
      "extension_days": int or null,
      "dlp_from": "YYYY-MM-DD or null",
      "dlp_to": "YYYY-MM-DD or null",
      "contractor_name": "string or null",
      "contractor_reg_no": "string or null",

      "segments": [
        {
          "n": int,
          "length_m": float,
          "start": [latitude, longitude],
          "end":   [latitude, longitude],
          "from_landmark": "string or null",
          "to_landmark": "string or null",
          "work_type": "string or null",
          "other_work": "string or null"
        }
      ]
    }
  ]
}

THE TWO STREET ID FIELDS -- read this carefully, it is the whole point:

* Near the top of page 1, under the "Road History Data Sheet" heading, there
  is a "Street ID:" followed by a LONG COMMA-SEPARATED LIST, often 10 to 25
  entries like "W0309,W0321,W0358,W0385". That list is every street in the
  ward. Put it in "header_street_ids". It is NOT this work's street.

* In section "3. Contractor Details", near the contractor name and zone,
  there is a "Street ID:" followed by ONE value, like "W0316". THAT is the
  street this work was done on. Put it in "street_id", as a single string.

* If only one of the two appears, fill the one you can see and use null for
  the other. Never copy the header list into "street_id".

Reading the coordinates -- this is where mistakes happen:

* A coordinate cell wraps across several lines, like:
      12.95772417
      9544211-
      77.51302286
      982538
  Join them: latitude 12.957724179544211, longitude 77.51302286982538.
  The hyphen separates latitude from longitude. It is not a minus sign and
  it is NOT part of either number. Never emit a value like 13.04093905488-
  with a trailing hyphen; that is not valid JSON. Emit 13.04093905488.
* Bengaluru latitudes are about 12.8-13.2 and longitudes about 77.4-77.7.
  If a value falls far outside that, you have misread it.
* Copy every digit. Do not round, do not tidy.

Other notes:

* Segment numbers are often not consecutive (1, 2, 5, 4). Record what is
  printed. Do not renumber and do not invent missing rows.
* The segment table may continue onto a later page of the SAME sheet.
* Amounts are plain integers in rupees: 4000000, not "40,00,000".
* Dates on the page are DD/MM/YYYY. Convert to YYYY-MM-DD.
* Use null for anything not printed. Never guess a value.

If a page is not a Road History Data Sheet at all, return one entry with
is_road_history_sheet false and empty segments."""


# ------------------------------------------------------------------ key

def load_key() -> str:
    """Prefer pilot/.env.docs, fall back to the environment.

    Document extraction is meant to run on its own key. Dropping the file in
    switches it over without touching this script or the Road History run.
    """
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
                v = v.strip().strip("'\"")
                if v:
                    print(f"key: {ENV_FILE.name}")
                    return v
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not key:
        sys.exit(f"No key. Put one in {ENV_FILE} as GEMINI_API_KEY=...\n"
                 f"or in your Terminal run: source ~/.zshrc")
    print("key: environment")
    return key


_client = None


def client():
    global _client
    if _client is None:
        from google import genai
        _client = genai.Client(api_key=load_key())
    return _client


# ------------------------------------------------------------------ render

def render(pdf: Path, job: str) -> list[Path]:
    import fitz

    target = PNG / job
    target.mkdir(parents=True, exist_ok=True)
    existing = sorted(target.glob("p*.png"), key=lambda p: int(p.stem[1:]))
    if existing:
        return existing
    doc = fitz.open(pdf)
    pages = []
    for i in range(len(doc)):
        p = target / f"p{i + 1}.png"
        doc[i].get_pixmap(dpi=DPI).save(p)
        pages.append(p)
    doc.close()
    return pages


# ------------------------------------------------------------------ model

# The source cell prints "12.9491863-" / "77.5219331", where the hyphen
# separates latitude from longitude. Models copy that hyphen in two ways,
# and both produce invalid JSON. A JSON number can never contain an internal
# hyphen, so neither repair can corrupt a well-formed value.
TRAILING_HYPHEN = re.compile(r"(\d)-(?=\s*[,\]\}])")
# "12.94918635406844-77.52193316817285" — latitude and longitude fused into
# one token. The longitude is already emitted as the next array element, so
# keep the part before the hyphen.
FUSED_PAIR = re.compile(r"(\d+\.\d+)\s*-\s*\d+\.\d+")   # also split by a line break
# "13.006216890261877.54953309593613" — the same pair fused with the hyphen
# dropped. Only repaired when the token ends with the exact longitude that
# follows it, so a well-formed value can never match.
FUSED_NO_HYPHEN = re.compile(r"(\d+\.\d+?)(\d+\.\d+)(\s*,\s*)\2(?!\d)")


def repair_json(text: str) -> str:
    text = FUSED_NO_HYPHEN.sub(r"\1\3\2", text)
    return TRAILING_HYPHEN.sub(r"\1", FUSED_PAIR.sub(r"\1", text))


def normalise(rec) -> list[dict]:
    """Always return a list of sheet dicts, whatever shape came back."""
    if isinstance(rec, dict):
        if isinstance(rec.get("sheets"), list):
            return [s for s in rec["sheets"] if isinstance(s, dict)]
        return [rec]                      # a bare single sheet
    if isinstance(rec, list):
        out = []
        for x in rec:
            if isinstance(x, dict):
                out.extend(normalise(x))
        return out
    return [{"is_road_history_sheet": False, "segments": [],
             "extraction_error": f"unexpected type {type(rec).__name__}"}]


def call_model(pages: list[Path]) -> list[dict]:
    import time

    from google.genai import types

    parts = [types.Part.from_bytes(data=p.read_bytes(), mime_type="image/png")
             for p in pages]
    parts.append(types.Part.from_text(text=PROMPT))

    last = None
    for attempt in range(3):
        try:
            resp = client().models.generate_content(
                model=MODEL,
                contents=parts,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0,
                    max_output_tokens=32000,
                ),
            )
            return normalise(json.loads(repair_json(resp.text)))
        except json.JSONDecodeError as exc:
            last = f"model returned non-JSON: {exc}"
        except Exception as exc:
            last = str(exc)
            if any(t in last for t in ("429", "RESOURCE_EXHAUSTED", "503", "500")):
                time.sleep(5 * (attempt + 1))
                continue
            break
    raise RuntimeError(last or "unknown extraction failure")


# ------------------------------------------------------------------ check

SEGNO = re.compile(r"\s*(\d+)\s*/\s*([SC])\s*-?\s*([A-Z]\d+)\s*/\s*(\S+)")


def parse_segment_no(value):
    """`103/S-W0316/S12667` -> ward 103, kind S, street W0316, series S12667."""
    m = SEGNO.match(str(value or ""))
    if not m:
        return None
    return {"ward_no": m.group(1), "kind": m.group(2),
            "street_id": m.group(3), "series": m.group(4)}


def cross_check(sheet: dict) -> dict:
    """Two fields printed in different places must agree.

    Confirmed on the 5 text-layer PDFs in the pilot set: the street inside
    Segment_No equalled the section 3 Street ID 5 times out of 5.
    """
    parsed = parse_segment_no(sheet.get("segment_no"))
    section3 = (sheet.get("street_id") or "").strip().upper() or None

    # A model that ignored the instruction and copied the header list in.
    if section3 and ("," in section3 or len(section3) > 8):
        section3 = None
        note = "section3 looked like the header list; rejected"
    else:
        note = ""

    from_segno = parsed["street_id"] if parsed else None

    if from_segno and section3:
        agree = from_segno == section3
        return {"road_key": from_segno if agree else None,
                "road_key_method": "segment_no+section3",
                "road_key_confidence": "high" if agree else "conflict",
                "segment_no_parsed": parsed, "section3_street_id": section3,
                "note": note or ("" if agree else
                                 f"conflict {from_segno} vs {section3}")}
    if from_segno:
        return {"road_key": from_segno, "road_key_method": "segment_no",
                "road_key_confidence": "medium",
                "segment_no_parsed": parsed, "section3_street_id": None,
                "note": note or "section 3 street id not read"}
    if section3:
        return {"road_key": section3, "road_key_method": "section3",
                "road_key_confidence": "medium",
                "segment_no_parsed": None, "section3_street_id": section3,
                "note": note or "segment_no not read"}
    return {"road_key": None, "road_key_method": None,
            "road_key_confidence": "none",
            "segment_no_parsed": None, "section3_street_id": None,
            "note": note or "neither field readable"}


# ------------------------------------------------------------------ main

def units() -> list[tuple[str, str, list[Path] | Path]]:
    """One unit of work: (name for the output file, source label, pages or pdf).

    Two sources are supported. Cached PDFs named <job>__*.pdf, which this
    script renders itself, and a directory of already-rendered pages, which a
    download step produced. The second form also covers JPEGs, which the first
    cannot open.
    """
    if PAGES:
        names = {}
        if MANIFEST and MANIFEST.exists():
            import csv as _csv
            with MANIFEST.open() as f:
                for row in _csv.DictReader(f):
                    if row.get("usable") == "yes":
                        names[row["pilot_id"]] = row["job_number"]
        out = []
        for d in sorted(x for x in PAGES.iterdir() if x.is_dir()):
            if names and d.name not in names:
                continue          # screened out as junk or a duplicate
            pages = sorted(d.glob("p*.png"), key=lambda p: int(p.stem[1:]))
            out.append((names.get(d.name, d.name), d.name, pages))
        return out
    if not PDFS.exists():
        sys.exit(f"no cached PDFs at {PDFS}")
    return [(p.name.split("__")[0], p.name, p) for p in sorted(PDFS.glob("*.pdf"))]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    PNG.mkdir(parents=True, exist_ok=True)

    wanted = sys.argv[1:]
    work = units()
    if wanted:
        work = [u for u in work if u[0] in wanted or u[1] in wanted]
    if not work:
        sys.exit("nothing to do")

    ok = skipped = failed = 0
    for job, label, src in work:
        target = OUT / f"{job}.json"
        if target.exists():
            skipped += 1
            continue
        try:
            pages = src if isinstance(src, list) else render(src, job)
        except Exception as exc:
            print(f"  {job}  RENDER FAILED {str(exc)[:60]}")
            failed += 1
            continue
        if not pages:
            print(f"  {job}  zero pages")
            failed += 1
            continue
        try:
            sheets = call_model(pages)
        except Exception as exc:
            target.write_text(json.dumps(
                {"file": label, "sheets": [],
                 "extraction_error": str(exc)[:300]}, indent=1))
            print(f"  {job}  ERROR {str(exc)[:60]}")
            failed += 1
            continue

        for s in sheets:
            s["road"] = cross_check(s)
        target.write_text(json.dumps(
            {"file": label, "job_from_filename": job,
             "n_sheets": len(sheets), "sheets": sheets}, indent=1))
        ok += 1

        for i, s in enumerate(sheets):
            r = s["road"]
            segs = len(s.get("segments") or [])
            print(f"  {job}  sheet {i + 1}/{len(sheets)}  "
                  f"road={r['road_key'] or '-':<7} "
                  f"{r['road_key_confidence']:<8} {segs:>2} segs"
                  + (f"  [{r['note']}]" if r["note"] else ""))

    print(f"\nread {ok}, skipped {skipped} (already done), errors {failed}")
    print(f"output in {OUT}/<job>.json")


if __name__ == "__main__":
    main()
