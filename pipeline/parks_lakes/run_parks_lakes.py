#!/usr/bin/env python3
"""Five core documents for the parks and lakes jobs.

    python3 pipeline/parks_lakes/run_parks_lakes.py targets   main Mac only; rebuilds targets.json
    python3 pipeline/parks_lakes/run_parks_lakes.py run       download, read, delete; resumable
    python3 pipeline/parks_lakes/run_parks_lakes.py report    counts and cost

Run from the ped-map folder. Needs GEMINI_API_KEY. Writes state.json here
(one entry per file, with the model's raw answer). Downloads and renders go
to pipeline/parks_lakes_raw/ and _png/, which .gitignore drops, and each file
is deleted once read.

Jobs: "Parks, trees and landscaping" (159) and "Lakes and water bodies" (359)
in data/lists/job_categories_v1.csv. 337 of them have a document list.

Documents and why:
    WO-7   Work Order          work-order number, tender
    WO-6   Agreement           contract value, tender indent
    WO-9   Tender notification tender indent
    WO-2   Admin Sanction      sanctioned amount
    WB-CC  Completion          completion date, final cost

Prompts are the ones the road runs used, so results compare: WO-6 from
cc_wo6_all, WO-9 from wo9_scan, WO-2 from extract_sanction.py, WB-CC from
extract_cc.py, WO-7 from out/wo_register/wo_pilot.py (copied here; out/ is
not in the repo). Each prompt gets one extra field, asset_name, the park or
lake the work is on. The pattern is cc_wo6_all/run_cc_wo6_all.py.
"""
import concurrent.futures as cf
import hashlib
import json
import os
import re
import shutil
import sys
import threading
import time
from collections import Counter
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent            # ped-map/pipeline/parks_lakes
sys.path.append(str(Path(__file__).resolve().parents[2]))  # repo, for ped.config
from ped import config  # noqa: E402
from ped import models  # noqa: E402
ROOT = config.DATA_DIR                            # outside the repo; see ped/config.py
for p in (HERE.parent, HERE.parent / "cc_wo6_all", HERE.parent / "wo9_scan"):
    sys.path.insert(0, str(p))
import extract_cc as ec          # noqa: E402
import extract_sanction as es    # noqa: E402
from run_cc_wo6_all import WO6_PROMPT   # noqa: E402
from run_wo9 import WO9_PROMPT          # noqa: E402

RAW, PNG = HERE.parent / "parks_lakes_raw", HERE.parent / "parks_lakes_png"
STATE = HERE / "state.json"
TARGETS = HERE / "targets.json"
CATEGORIES = ("Parks, trees and landscaping", "Lakes and water bodies")
SLOTS = ("WO-7", "WO-6", "WO-9", "WO-2", "WB-CC")
EMPTY = re.compile(r"not ?app|kali|ಖಾಲಿ|lettr|letter|\.gif$|\bnil\b|n\.a", re.I)
# Gemini Flash-Lite list price, USD per million tokens (input, output).
PRICE = (0.10, 0.40)

WO7_PROMPT = """You are reading a scanned BBMP (Bengaluru) Work Order or Agreement.

Return ONLY a JSON object. No prose, no markdown fence.

{
  "document_type": "Work Order | Agreement | other",
  "work_order_number": "the work order reference number exactly as printed, or null",
  "work_order_date": "YYYY-MM-DD or null",
  "issuing_office": "the office that issued it, e.g. Executive Engineer, Bangalore South Division, or null",
  "agreement_number": "the agreement number exactly as printed, or null",
  "agreement_date": "YYYY-MM-DD or null",
  "job_number": "e.g. 192-23-000001, or null",
  "tender_number": "only if it contains WORK_INDENT, e.g. BBMP/2022-23/OW/WORK_INDENT50376, else null",
  "tender_notification_number": "a BBMP internal tender notification number, e.g. EE/BSD/Tend/06/2022-23, or null",
  "contractor_name": "string or null",
  "tender_approved_amount": integer rupees or null,
  "percentage_above_below_sr": "e.g. 3.60% Above, or null"
}

HOW TO TELL THE NUMBERS APART:
* `work_order_number` is the letter's own reference, printed at the top as
  "No. EE/B.S.D/Online w.o/78/2022-23" or "No:EE(RR)/WO/115/2023-24". It is
  the number OF this letter. Copy it exactly, keeping slashes and the year.
* The tender notification number, the Administrative Approval number and the
  Technical Sanction number are OTHER references quoted in the body. Never put
  them in `work_order_number`.
* `tender_number` must contain WORK_INDENT. Otherwise null.
* In an Agreement, the work order number is often absent. Then use null. Do not
  copy the agreement number into `work_order_number`.
Amounts are plain integers in rupees: 137663704, not "1,37,66,3704.63".
Dates printed as DD.MM.YYYY or DD/MM/YYYY become YYYY-MM-DD. Use null for anything not printed.
Never copy phone numbers, emails, PAN, GST, bank details or home addresses."""

ASSET = """

ONE MORE FIELD. Add it to the same JSON object:
  "asset_name": "the park, lake, garden or water body this work is on, exactly
  as printed, e.g. 'Harohalli Lake' or 'Vivekananda Park'. Several -> join
  with ' | '. None named -> null. A ward or layout name alone is not an asset."
"""

PROMPTS = {s: p + ASSET for s, p in
           {"WO-7": WO7_PROMPT, "WO-6": WO6_PROMPT, "WO-9": WO9_PROMPT,
            "WO-2": es.PROMPT, "WB-CC": ec.PROMPT}.items()}


def load(p, default):
    return json.loads(p.read_text()) if p.exists() else default


def save(s):
    STATE.write_text(json.dumps(s, indent=1, ensure_ascii=False))


def slot_of(fn: str):
    return next((s for s in SLOTS if fn.startswith(s + "-")), None)


def cmd_targets():
    import pandas as pd
    c = pd.read_csv(config.REPO / "data/lists/job_categories_v1.csv", keep_default_na=False)
    cat = dict(zip(c.job_number, c.category))
    want = {j for j, k in cat.items() if k in CATEGORIES}
    jc = pd.read_parquet(ROOT / "data/job_codes.parquet", columns=["WO", "documents_detail"])
    rows, seen = [], set()
    for job, dd in zip(jc.WO, jc.documents_detail):
        if job not in want:
            continue
        for part in str(dd).split(" | "):
            if ":" not in part:
                continue
            fn = part.split(":", 1)[1].strip()
            slot = slot_of(fn)
            if not slot or EMPTY.search(fn) or (job, fn) in seen:
                continue
            seen.add((job, fn))
            rows.append(dict(job=job, category=cat[job], slot=slot, filename=fn,
                             url="https://accounts.bbmp.gov.in/vssIFMS/Files1/" + quote(fn)))
    rows.sort(key=lambda t: (SLOTS.index(t["slot"]), t["job"], t["filename"]))
    TARGETS.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    for k in CATEGORIES:
        for s in SLOTS:
            ts = [t for t in rows if t["slot"] == s and t["category"] == k]
            print(f"{k[:5]}  {s:6} {len({t['job'] for t in ts}):4} jobs {len(ts):5} files")
    print(len(rows), "files ->", TARGETS)


SUMMARY_WORK_NAME = ('"work_name": "a short summary of the work in your own words, '
                     'max 15 words, or null"')
SUMMARY_NOTE = """
For every long text field (work name, description, remarks), write a short summary
in your own words, max 15 words. Do not copy long passages. Numbers, dates and
names (asset_name too) stay exactly as printed."""


def ask(pages, slot):
    from google.genai import types
    model = models.model()
    parts = [types.Part.from_bytes(data=p.read_bytes(), mime_type="image/png") for p in pages]
    prompt = PROMPTS[slot]
    last = None
    for attempt in range(3):
        try:
            r = ec.client().models.generate_content(
                model=model, contents=parts + [types.Part.from_text(text=prompt)],
                config=types.GenerateContentConfig(response_mime_type="application/json",
                                                   temperature=0, max_output_tokens=4000,
                                                   http_options=types.HttpOptions(timeout=120_000)))
            # Gemini's copy filter (RECITATION) blanks the reply when long text is copied
            # word for word. Ask for summaries instead (fixed 15 of 15 in the WO-9 road run).
            if r.text is None and r.candidates and "RECITATION" in str(r.candidates[0].finish_reason) \
                    and prompt is PROMPTS[slot]:
                prompt = PROMPTS[slot].replace('"work_name": "string or null"', SUMMARY_WORK_NAME) \
                    + SUMMARY_NOTE
                continue
            models.note(model, prompt)
            u = r.usage_metadata
            rec = json.loads(r.text)
            if isinstance(rec, dict) and prompt is not PROMPTS[slot]:
                rec["text_is_summary"] = True
            return (rec if isinstance(rec, dict) else {}), u.prompt_token_count or 0, \
                u.candidates_token_count or 0
        except json.JSONDecodeError as e:
            last = f"non-JSON: {e}"
        except Exception as e:
            last = str(e)
            if any(c in last for c in ("429", "RESOURCE_EXHAUSTED", "503", "500", "timed out", "Timeout")):
                time.sleep(5 * (attempt + 1)); continue
            break
    raise RuntimeError(last or "unknown failure")


def cmd_run():
    """Download, read, then DELETE each file, so disk use stays small.
    Resumable: anything already read, duplicate or a 404 page is skipped.
    LIMIT=20 does a short test run. ONLY=WO-7 runs one slot."""
    ec.RAW, es.PNG = RAW, PNG
    RAW.mkdir(parents=True, exist_ok=True); PNG.mkdir(parents=True, exist_ok=True)
    state, tally, lock = load(STATE, {}), Counter(), threading.Lock()
    seen = {r["sha"]: k for k, r in state.items() if r.get("sha") and r.get("read") == "ok"}
    todo = [t for t in json.loads(TARGETS.read_text())
            if state.get(ec.key_of(t), {}).get("read") not in ("ok", "duplicate", "404_page")]
    if os.environ.get("ONLY"):
        todo = [t for t in todo if t["slot"] == os.environ["ONLY"]]
    if os.environ.get("LIMIT"):
        todo = todo[:int(os.environ["LIMIT"])]
    print(f"{len(todo)} files to do, {len(seen)} already read", flush=True)
    if todo:
        ec.client()     # once, before the threads: parallel first calls race and close each other's client

    def one(t):
        k0 = ec.key_of(t)                      # state key: always the Files1 URL, so resume works
        k, st = ec.fetch_one(t)
        if st in ("missing", "failed"):        # the server keeps some under Files/, not Files1/
            alt = dict(t, url=t["url"].replace("/Files1/", "/Files/"))
            k, st = ec.fetch_one(alt)
            if st == "ok":
                t = alt
        r = dict(job=t["job"], category=t["category"], slot=t["slot"], url=t["url"],
                 filename=t["filename"], download=st)
        f = list(RAW.glob(f"{k}.*"))
        try:
            if st == "blocked":
                r["read"] = "blocked"
            elif not f or f[0].stat().st_size <= ec.MIN_BYTES:
                r["read"] = "no_file"
            elif es.is_404(f[0]):
                r["read"] = "404_page"
            else:
                r["sha"] = hashlib.sha256(f[0].read_bytes()).hexdigest()[:16]
                with lock:
                    dup = seen.get(r["sha"])
                    if not dup:
                        seen[r["sha"]] = k      # claim it before reading
                if dup:
                    r.update(read="duplicate", duplicate_of=dup)
                else:
                    try:
                        pages, n = es.render(f[0], k)
                        doc, ti, to = ask(pages, t["slot"])
                        r.update(doc=doc, pages_total=n, pages_read=len(pages), read="ok",
                                 tokens_in=ti, tokens_out=to, **models.last_stamp())
                    except Exception as e:
                        r.update(doc={"error": str(e)[:200]}, read="error")
                        with lock:
                            seen.pop(r["sha"], None)
        finally:
            for x in f:
                x.unlink(missing_ok=True)
            shutil.rmtree(PNG / k, ignore_errors=True)
        with lock:
            state.setdefault(k0, {}).update(r)
            tally[r["read"]] += 1
            done = sum(tally.values())
            if done % 25 == 0 or done == len(todo):
                save(state)
                print(f"  {done}/{len(todo)}  {dict(tally)}", flush=True)
        return r["read"]

    with cf.ThreadPoolExecutor(max_workers=ec.PARALLEL) as pool:
        for res in pool.map(one, todo):
            if res == "blocked":
                print("server blocked us; stopping. Run again later."); break
    save(state)
    print("run:", dict(tally))
    cmd_report()


def cmd_report():
    state = load(STATE, {})
    ts = json.loads(TARGETS.read_text())
    for k in CATEGORIES:
        print(f"\n## {k}")
        for s in SLOTS:
            tk = [t for t in ts if t["slot"] == s and t["category"] == k]
            rs = [r for r in state.values() if r.get("slot") == s and r.get("category") == k]
            ok = [r for r in rs if r.get("read") == "ok"
                  and (r.get("doc") or {}).get("document_type") != "other"]
            print(f"  {s:6} {len(tk):4} files, {len(rs):4} done, {len(ok):4} real, "
                  f"{len({r['job'] for r in ok}):3} jobs  {dict(Counter(r.get('read') for r in rs))}")
    ti = sum(r.get("tokens_in", 0) for r in state.values())
    to = sum(r.get("tokens_out", 0) for r in state.values())
    print(f"\ntokens in {ti:,} out {to:,}  ~${ti / 1e6 * PRICE[0] + to / 1e6 * PRICE[1]:.2f}")


if __name__ == "__main__":
    {"targets": cmd_targets, "run": cmd_run, "report": cmd_report}[sys.argv[1]]()
