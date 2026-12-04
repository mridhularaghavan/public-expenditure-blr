#!/usr/bin/env python3
"""Tender notification (WO-9), scans only, for road jobs with no tender link.

    python3 pipeline/wo9_scan/run_wo9.py targets   main Mac only; rebuilds targets.json
    python3 pipeline/wo9_scan/run_wo9.py run       download, read, delete; resumable
    python3 pipeline/wo9_scan/run_wo9.py report    counts, hit rate and cost

Run from the ped-map folder. Needs GEMINI_API_KEY. JOBS=50 reads only the
first 50 jobs (a random sample, fixed seed), to measure the hit rate first.

The 28 Oct text pass read the text layer of every WO-9. 78% of the files are
scans, so it read nothing there. This reads those scans by vision, only for
the 388 road jobs (v1) that still have no tender link from WO-7, WO-6 or the
text pass. Pilot (19 jobs): WO-9 gave 1 of the 2 links found.

Reuses extract_cc.py (download, key) and extract_sanction.py (render: first 4
pages plus the last; 404 check). Neither is modified. The pattern is
cc_wo6_all/run_cc_wo6_all.py.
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

HERE = Path(__file__).resolve().parent            # ped-map/pipeline/wo9_scan
sys.path.append(str(Path(__file__).resolve().parents[2]))  # repo, for ped.config
from ped import config  # noqa: E402
from ped import models  # noqa: E402
ROOT = config.DATA_DIR                            # outside the repo; see ped/config.py
sys.path.insert(0, str(HERE.parent))
import extract_cc as ec          # noqa: E402
import extract_sanction as es    # noqa: E402

RAW, PNG = HERE.parent / "wo9_scan_raw", HERE.parent / "wo9_scan_png"
STATE = HERE / "state.json"
TARGETS = HERE / "targets.json"
SLOTS = ("WO-9",)
EMPTY = re.compile(r"not ?app|kali|ಖಾಲಿ|lettr|letter|\.gif$|\bnil\b|n\.a", re.I)
# Gemini Flash-Lite list price, USD per million tokens (input, output).
PRICE = (0.10, 0.40)

WO9_PROMPT = """You are reading a BBMP tender notification (WO-9) for a public
work. It is usually a scan, in English or Kannada. It may include a printout
from the Karnataka e-procurement portal (KPPP). You see the first pages and
the last page.

Return ONLY a JSON object. No prose, no markdown fence.

{
  "document_type": "Tender notification | KPPP printout | other",
  "tender_number": "a KPPP number such as BBMP/2022-23/RD/WORK_INDENT51777, or null",
  "work_indent": "the digits after WORK_INDENT, or null",
  "tender_notification_number": "BBMP's own notification number, e.g. EE(GRN)/TN/GL-07/2022-23, or null",
  "notification_date": "YYYY-MM-DD or null",
  "package": "package name or number as printed, e.g. Package-GRN-12, or null",
  "job_number": "e.g. 131-21-000003, or null",
  "work_name": "string or null",
  "estimated_value": integer rupees or null,
  "issued_by": "designation of the issuing officer, or null",
  "remarks": "string or null"
}

RULES
* Never copy personal details: no phone numbers, emails, PAN, GST, bank
  details or home addresses.
* tender_number and tender_notification_number are different things. Do not
  put one in the other. A tender_number always contains WORK_INDENT or a
  KPPP-style path such as BBMP/2022-23/RD/...
* If several works or indents are listed, put the one that matches this
  job's work in tender_number, and list the others in remarks.
* Amounts are plain integers in rupees: 4000000, not "40,00,000" or "40 lakh".
  If printed in lakhs, convert: 40.00 lakhs = 4000000.
* Dates printed as DD/MM/YYYY or DD-MM-YYYY become YYYY-MM-DD.
* Use null for anything not printed. Never guess a value.
* If the page is blank, says "not applicable", ಖಾಲಿ, or is a web error page,
  set document_type to "other" and remarks to "placeholder"."""

PROMPTS = {"WO-9": WO9_PROMPT}


def load(p, default):
    return json.loads(p.read_text()) if p.exists() else default


def save(s):
    STATE.write_text(json.dumps(s, indent=1, ensure_ascii=False))


def slot_of(fn: str):
    return next((s for s in SLOTS if fn.startswith(s + "-")), None)


def cmd_targets():
    """Scan-only WO-9 files of the unlinked road jobs, jobs in a fixed random order."""
    import random
    import pandas as pd
    want = set(pd.read_csv(ROOT / "out/wo_register/wo9_targets_unlinked.csv").job)
    rows = [json.loads(l) for l in (ROOT / "out/wo_register/text_state.jsonl").open()]
    rows = [r for r in rows if r["slot"] == "WO-9" and r["job"] in want
            and r.get("text") == "scanned" and not EMPTY.search(r["filename"])]
    jobs = sorted({r["job"] for r in rows})
    random.Random(9).shuffle(jobs)
    order = {j: i for i, j in enumerate(jobs)}
    out = [dict(job=r["job"], slot="WO-9", filename=r["filename"],
                url="https://accounts.bbmp.gov.in/vssIFMS/Files1/" + quote(r["filename"]))
           for r in rows]
    out.sort(key=lambda t: (order[t["job"]], t["filename"]))
    TARGETS.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"WO-9: {len(jobs)} road jobs, {len(out)} files ->", TARGETS)


SUMMARY_WORK_NAME = ('"work_name": "a short summary of the work in your own words, '
                     'max 15 words, or null"')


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
            # Gemini's copy filter (RECITATION) blanks the reply when work_name is copied
            # word for word. Ask for a short summary instead; 3 of 3 blocked files then read.
            if r.text is None and r.candidates and "RECITATION" in str(r.candidates[0].finish_reason) \
                    and prompt is PROMPTS[slot]:
                prompt = PROMPTS[slot].replace('"work_name": "string or null"', SUMMARY_WORK_NAME)
                continue
            models.note(model, prompt)
            u = r.usage_metadata
            rec = json.loads(r.text)
            if isinstance(rec, dict) and prompt is not PROMPTS[slot]:
                rec["work_name_is_summary"] = True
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
    LIMIT=20 does a short test run."""
    ec.RAW, es.PNG = RAW, PNG
    RAW.mkdir(parents=True, exist_ok=True); PNG.mkdir(parents=True, exist_ok=True)
    state, tally, lock = load(STATE, {}), Counter(), threading.Lock()
    seen = {r["sha"]: k for k, r in state.items() if r.get("sha") and r.get("read") == "ok"}
    todo = [t for t in json.loads(TARGETS.read_text())
            if state.get(ec.key_of(t), {}).get("read") not in ("ok", "duplicate", "404_page")]
    if os.environ.get("JOBS"):                 # JOBS=50: the first 50 jobs only
        first = list(dict.fromkeys(t["job"] for t in json.loads(TARGETS.read_text())))[:int(os.environ["JOBS"])]
        todo = [t for t in todo if t["job"] in set(first)]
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
        r = dict(job=t["job"], slot=t["slot"], url=t["url"], filename=t["filename"], download=st)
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
    for s in SLOTS:
        rs = [r for r in state.values() if r.get("slot") == s]
        ok = [r for r in rs if r.get("read") == "ok" and (r.get("doc") or {}).get("document_type") != "other"]
        print(f"\n{s}: {len([t for t in ts if t['slot'] == s])} target files, "
              f"{len(rs)} done, {len(ok)} real documents, "
              f"{len({r['job'] for r in ok})} jobs")
        print("  ", dict(Counter(r.get("read") for r in rs)))
    hit = {r["job"] for r in state.values() if r.get("read") == "ok"
           and re.search(r"\d", str((r.get("doc") or {}).get("work_indent") or "")
                         + str((r.get("doc") or {}).get("tender_number") or ""))}
    done = {r["job"] for r in state.values()}
    print(f"\njobs with a tender number or indent printed: {len(hit)} of {len(done)} done"
          f" (not yet checked against KPPP; that runs on the main Mac)")
    new = [r for r in state.values() if not r.get("seeded_from")]
    ti = sum(r.get("tokens_in", 0) for r in new)
    to = sum(r.get("tokens_out", 0) for r in new)
    print(f"\ntokens in {ti:,} out {to:,}  ~${ti / 1e6 * PRICE[0] + to / 1e6 * PRICE[1]:.2f}")


if __name__ == "__main__":
    {"targets": cmd_targets, "run": cmd_run, "report": cmd_report}[sys.argv[1]]()
