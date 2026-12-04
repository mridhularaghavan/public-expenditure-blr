#!/usr/bin/env python3
"""Completion Certificates, re-read for the Defect Liability Period (and the time stipulated to finish).

    python3 pipeline/cc_dlp/run_cc_dlp.py targets   main Mac only; rebuilds targets.json
    python3 pipeline/cc_dlp/run_cc_dlp.py run       download, read, delete; resumable
    python3 pipeline/cc_dlp/run_cc_dlp.py report    counts, cost, and agreement with Road History

Run from the ped-map folder. Uses the Gemini key in pipeline/.env.docs.
Downloads go to pipeline/cc_dlp_raw/ and _png/ (ignored by git) and are
deleted once read. LIMIT=10 does a short test.

WHY
---
The first CC run (pipeline/cc_wo6_all/) asked for dates, cost and quality, not
DLP. Road History gives DLP for 757 of 2,133 road jobs. This run asks the CC
for DLP on the jobs Road History does not cover.

TARGETS
-------
  * Every CC file the first run read as a real Completion Certificate or
    Completion Report, for jobs whose DLP is still unknown
    (pipeline/delivery/delivery.json, dlp_status == "unknown").
  * Plus a CHECK SAMPLE: CC files for 40 jobs whose DLP Road History already
    gives. `report` compares the two. If they rarely agree, do not use this run.
"""
from __future__ import annotations

import concurrent.futures as cf
import hashlib
import json
import os
import random
import re
import shutil
import sys
import threading
import time
from collections import Counter
from pathlib import Path
import sys  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1]))  # repo, for ped
from ped import models  # noqa: E402

HERE = Path(__file__).resolve().parent            # ped-map/pipeline/cc_dlp
sys.path.insert(0, str(HERE.parent))
import extract_cc as ec          # noqa: E402
import extract_sanction as es    # noqa: E402

RAW, PNG = HERE.parent / "cc_dlp_raw", HERE.parent / "cc_dlp_png"
STATE = HERE / "state.json"
TARGETS = HERE / "targets.json"
CHECK_JOBS = 40
PRICE = (0.10, 0.40)   # Gemini Flash-Lite, USD per million tokens (in, out)

PROMPT = """You are reading a BBMP Completion Certificate or Completion Report
for a public work. It is usually a scan, in English or Kannada.

Find the DEFECT LIABILITY PERIOD (DLP): the time after completion during which
the contractor must repair defects free of cost. Kannada: ದೋಷ ಹೊಣೆಗಾರಿಕೆ ಅವಧಿ.

Return ONLY a JSON object. No prose, no markdown fence.

{
  "document_type": "Completion Certificate | Completion Report | other",
  "job_number": "e.g. 131-23-000003, or null",
  "work_name": "string or null",
  "work_started": "YYYY-MM-DD or null",
  "completion_date": "YYYY-MM-DD or null",
  "time_stipulated": "time allowed to finish the work, as printed, e.g. '120 days', or null",
  "dlp_period": "as printed, e.g. '2 years', '24 months', or null",
  "dlp_from": "YYYY-MM-DD or null",
  "dlp_to": "YYYY-MM-DD or null",
  "dlp_text": "the exact phrase or table row that states the DLP, or null"
}

RULES
* Use null for anything not printed. Never guess or compute a value.
* Do not confuse DLP with the time allowed to finish the work
  (time_stipulated), or with any extension of time. The standard Completion
  Report form has no DLP line; DLP is often absent. Then return null.
* Dates printed as DD/MM/YYYY or DD-MM-YYYY become YYYY-MM-DD.
* Never copy phone numbers, emails, PAN, GST or bank details."""


def load(p, default):
    return json.loads(p.read_text()) if p.exists() else default


def save(s):
    STATE.write_text(json.dumps(s, indent=1, ensure_ascii=False))


def cmd_targets():
    first = load(HERE.parent / "cc_wo6_all/state.json", {})
    deliv = {r["job_number"]: r for r in load(HERE.parent / "delivery/delivery.json", [])}
    real = [r for r in first.values()
            if r.get("slot") == "WB-CC" and r.get("read") == "ok"
            and (r.get("doc") or {}).get("document_type") in ("Completion Certificate", "Completion Report")
            and r["job"] in deliv]
    unknown = {j for j, r in deliv.items() if r["dlp_status"] == "unknown"}
    known = sorted({r["job"] for r in real if deliv[r["job"]]["dlp_status"] != "unknown"})
    random.seed(7)
    check = set(random.sample(known, min(CHECK_JOBS, len(known))))
    rows = [dict(job=r["job"], url=r["url"], filename=r["filename"],
                 purpose="fill" if r["job"] in unknown else "check",
                 rh_dlp_to=deliv[r["job"]].get("dlp_to"))
            for r in real if r["job"] in unknown or r["job"] in check]
    rows.sort(key=lambda t: (t["purpose"] != "check", t["job"], t["filename"]))
    TARGETS.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    c = Counter(t["purpose"] for t in rows)
    print(f"fill: {len({t['job'] for t in rows if t['purpose'] == 'fill'})} jobs, {c['fill']} files")
    print(f"check: {len(check)} jobs, {c['check']} files  -> {TARGETS}")


def ask(pages):
    from google.genai import types
    model = models.model()
    parts = [types.Part.from_bytes(data=p.read_bytes(), mime_type="image/png") for p in pages]
    parts.append(types.Part.from_text(text=PROMPT))
    last = None
    for attempt in range(3):
        try:
            r = ec.client().models.generate_content(
                model=model, contents=parts,
                config=types.GenerateContentConfig(response_mime_type="application/json",
                                                   temperature=0, max_output_tokens=2000,
                                                   http_options=types.HttpOptions(timeout=120_000)))
            models.note(model, PROMPT)
            u = r.usage_metadata
            rec = json.loads(r.text)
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
    ec.RAW, es.PNG = RAW, PNG
    RAW.mkdir(parents=True, exist_ok=True); PNG.mkdir(parents=True, exist_ok=True)
    state, tally, lock = load(STATE, {}), Counter(), threading.Lock()
    seen = {r["sha"]: k for k, r in state.items() if r.get("sha") and r.get("read") == "ok"}
    todo = [t for t in load(TARGETS, [])
            if state.get(ec.key_of(t), {}).get("read") not in ("ok", "duplicate", "404_page")]
    if os.environ.get("LIMIT"):
        todo = todo[:int(os.environ["LIMIT"])]
    print(f"{len(todo)} files to do, {len(seen)} already read", flush=True)
    if todo:
        ec.client()     # once, before the threads

    def one(t):
        k0 = ec.key_of(t)
        k, st = ec.fetch_one(t)
        if st in ("missing", "failed"):        # some files live under Files/, not Files1/
            alt = dict(t, url=t["url"].replace("/Files1/", "/Files/"))
            k, st = ec.fetch_one(alt)
        r = dict(job=t["job"], purpose=t["purpose"], url=t["url"], filename=t["filename"],
                 rh_dlp_to=t.get("rh_dlp_to"), download=st)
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
                        seen[r["sha"]] = k
                if dup:
                    r.update(read="duplicate", duplicate_of=dup)
                else:
                    try:
                        pages, n = es.render(f[0], k)
                        doc, ti, to = ask(pages)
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


def _date(s):
    return s if isinstance(s, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", s) else None


def cmd_report():
    state = load(STATE, {})
    ts = load(TARGETS, [])
    print(f"{len(ts)} target files, {len(state)} done: {dict(Counter(r.get('read') for r in state.values()))}")
    ok = [r for r in state.values() if r.get("read") == "ok"]
    has = [r for r in ok if (r.get("doc") or {}).get("dlp_period") or _date((r.get("doc") or {}).get("dlp_to"))]
    fill = {r["job"] for r in has if r["purpose"] == "fill"}
    print(f"files that print a DLP: {len(has)} of {len(ok)} read")
    print(f"jobs newly given a DLP: {len(fill)}")
    stip = {r["job"] for r in ok if (r.get("doc") or {}).get("time_stipulated")}
    print(f"jobs with a printed time stipulated: {len(stip)}")
    # check sample: does the CC agree with Road History?
    agree = total = 0
    for r in has:
        if r["purpose"] != "check" or not r.get("rh_dlp_to"):
            continue
        to = _date(r["doc"].get("dlp_to"))
        if to:
            total += 1
            from datetime import date
            gap = abs((date.fromisoformat(to) - date.fromisoformat(r["rh_dlp_to"])).days)
            agree += gap <= 31
    print(f"check sample: CC 'DLP to' within 31 days of Road History on {agree} of {total}")
    ti = sum(r.get("tokens_in", 0) for r in state.values())
    to = sum(r.get("tokens_out", 0) for r in state.values())
    print(f"tokens in {ti:,} out {to:,}  ~${ti / 1e6 * PRICE[0] + to / 1e6 * PRICE[1]:.2f}")


if __name__ == "__main__":
    {"targets": cmd_targets, "run": cmd_run, "report": cmd_report}[sys.argv[1]]()
