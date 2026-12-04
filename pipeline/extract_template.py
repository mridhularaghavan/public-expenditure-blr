#!/usr/bin/env python3
"""
Extraction step — the only part of the pilot that calls a model.

Reads png/<pilot_id>/p*.png and writes extracted/<pilot_id>.json.
Fill in `call_model()` with whichever vision API you use. Everything else,
including the output contract, stays the same.

    python3 extract_template.py            # all prepared documents
    python3 extract_template.py P001 P002  # named ones only

Two rules that matter more than the model you pick:

  1. `is_road_history_sheet` is the first field. It is what measures buckets
     B to E — whether a file named AS.pdf is actually a Road History sheet.

  2. Every segment must carry `length_m` AND its coordinates. The two are
     compared against each other in `rh_pilot.py validate`. That comparison
     is the only independent check that the numbers were read correctly.
     Never ask the model how confident it is. Ask for two numbers that must
     agree, then check them in code.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path
import sys  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[0]))  # repo, for ped
from ped import models  # noqa: E402

ROOT = Path(__file__).resolve().parent


def _path(var: str, default: Path) -> Path:
    """Same run-path override as rh_pilot.py, so a second run cannot overwrite
    the first. Unset environment reproduces the original yield test."""
    v = os.environ.get(var)
    return Path(v).expanduser().resolve() if v else default


PNG = _path("RH_PNG", ROOT / "png")
OUT = _path("RH_EXTRACTED", ROOT / "extracted")

PROMPT = """You are reading a BBMP (Bruhat Bengaluru Mahanagara Palike) "Road History Data Sheet".

Return ONLY a JSON object. No prose, no markdown fence.

{
  "is_road_history_sheet": true/false,
  "actual_document_type": "string, only if the above is false (e.g. Administrative Sanction, Letter, Completion Certificate)",
  "ward_no": int or null,
  "ward_name": "string or null",
  "zone": "string or null",
  "street_id": ["W0126", ...],
  "segment_no": "e.g. 128/S-W0126/S12550, or null",
  "total_length_m": float or null,
  "job_no": "e.g. 153-23-000001, or null",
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

Reading the coordinates — this is where mistakes happen:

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
* The segment table may continue onto a later page. Include every row.
* Amounts are plain integers in rupees: 4000000, not "40,00,000" or "40 lakh".
* Dates on the page are DD/MM/YYYY. Convert to YYYY-MM-DD.
* Use null for anything not printed. Never guess a value.
* The work name sometimes states both ward numbers, e.g. "in ward No 152
  (old ward No 127)". Keep that text intact in work_name.

If the page is not a Road History Data Sheet, set is_road_history_sheet to
false, fill actual_document_type, and return empty segments."""


MODEL = models.model()

_client = None


def client():
    """One client for the whole run. Key comes from the environment only."""
    global _client
    if _client is None:
        key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if not key:
            sys.exit("GEMINI_API_KEY is not set. In your Terminal:\n"
                     "    source ~/.zshrc")
        from google import genai
        _client = genai.Client(api_key=key)
    return _client


# The source documents split a coordinate cell as "12.9577241-" / "77.5130228",
# where the hyphen separates latitude from longitude. Models sometimes copy that
# hyphen onto the end of the number, which is not valid JSON. Repair it rather
# than discarding an otherwise good extraction.
TRAILING_HYPHEN = re.compile(r"(\d)-(?=\s*[,\]\}])")


def repair_json(text: str) -> str:
    return TRAILING_HYPHEN.sub(r"\1", text)


def normalise(rec):
    """Models occasionally return a bare list instead of the object asked for.

    Usually that is a single record wrapped in a list, or the segments array on
    its own. Recover both rather than losing the document."""
    if isinstance(rec, dict):
        return rec
    if isinstance(rec, list):
        if len(rec) == 1 and isinstance(rec[0], dict) and "segments" in rec[0]:
            return rec[0]
        if rec and isinstance(rec[0], dict) and "start" in rec[0]:
            return {"is_road_history_sheet": True, "segments": rec,
                    "recovered_from": "bare segments list"}
        if len(rec) == 1 and isinstance(rec[0], dict):
            return rec[0]
    return {"is_road_history_sheet": False, "segments": [],
            "extraction_error": f"unexpected top-level type {type(rec).__name__}"}


def call_model(image_paths: list[Path]) -> dict:
    """Send the rendered pages to Gemini and return the parsed JSON.

    Pages go in document order, so a segment table continuing onto page 2 is
    read as one table. `response_mime_type` forces JSON, which removes the
    markdown-fence stripping that otherwise breaks parsing at random.
    """
    from google.genai import types

    parts = [types.Part.from_bytes(data=p.read_bytes(), mime_type="image/png")
             for p in image_paths]
    parts.append(types.Part.from_text(text=PROMPT))

    last = None
    for attempt in range(3):
        try:
            resp = client().models.generate_content(
                model=MODEL,
                contents=parts,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0,          # transcription, not authorship
                    max_output_tokens=32000,   # big multi-road tables truncate below this
                ),
            )
            return normalise(json.loads(repair_json(resp.text)))
        except json.JSONDecodeError as exc:
            last = f"model returned non-JSON: {exc}"
        except Exception as exc:
            last = str(exc)
            # Rate limit or transient server error: wait and retry.
            if any(t in last for t in ("429", "RESOURCE_EXHAUSTED", "503", "500")):
                time.sleep(5 * (attempt + 1))
                continue
            break
    raise RuntimeError(last or "unknown extraction failure")


def main() -> None:
    OUT.mkdir(exist_ok=True)
    wanted = sys.argv[1:]
    dirs = sorted(d for d in PNG.iterdir() if d.is_dir()) if PNG.exists() else []
    if wanted:
        dirs = [d for d in dirs if d.name in wanted]
    if not dirs:
        sys.exit(f"nothing to extract in {PNG} — run: python3 rh_pilot.py prepare")

    ok = skipped = failed = 0
    for d in dirs:
        target = OUT / f"{d.name}.json"
        if target.exists():
            skipped += 1
            continue
        pages = sorted(d.glob("p*.png"), key=lambda p: int(p.stem[1:]))
        if not pages:
            continue
        try:
            rec = normalise(call_model(pages))
        except NotImplementedError:
            raise
        except Exception as exc:                      # keep going; log the rest
            target.write_text(json.dumps(
                {"is_road_history_sheet": False,
                 "extraction_error": str(exc)[:300],
                 "segments": []}, indent=1))
            failed += 1
            print(f"  {d.name}  ERROR {str(exc)[:70]}")
            continue
        target.write_text(json.dumps(rec, indent=1))
        ok += 1
        n = len(rec.get("segments") or [])
        flag = "" if rec.get("is_road_history_sheet") else "  [not a road history sheet]"
        print(f"  {d.name}  {n} segments{flag}")

    print(f"\nextracted {ok}, skipped {skipped} (already done), errors {failed}")
    print("Next: python3 rh_pilot.py validate")


if __name__ == "__main__":
    main()
