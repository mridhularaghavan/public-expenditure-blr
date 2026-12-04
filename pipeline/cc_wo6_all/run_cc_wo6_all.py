#!/usr/bin/env python3
"""Completion Certificate (WB-CC) and Agreement (WO-6) for every road job.

    python3 pipeline/cc_wo6_all/run_cc_wo6_all.py targets   main Mac only; rebuilds targets_all.json
    python3 pipeline/cc_wo6_all/run_cc_wo6_all.py run       download, read, delete; resumable
    python3 pipeline/cc_wo6_all/run_cc_wo6_all.py report    counts and cost

Run from the ped-map folder. Needs GEMINI_API_KEY. Writes state.json here
(one entry per file, with the model's raw answer). Downloads and renders go
to pipeline/cc_wo6_all_raw/ and _png/, which .gitignore drops, and each file
is deleted once read.

Until now both were read only in pilots: CC for 33 road jobs (the under- or
over-sanction question), WO-6 for 24 (the tender join, where WO-7 won). This
reads them for their own content.

Reuses extract_cc.py (download, key, CC prompt) and extract_sanction.py
(render, 404 check). Neither is modified. CC files already read by the CC
pilot and scale runs are seeded in and skipped; WO-6 is re-read in full,
because the tender-link run asked a different question.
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

HERE = Path(__file__).resolve().parent            # ped-map/pipeline/cc_wo6_all
sys.path.append(str(Path(__file__).resolve().parents[2]))  # repo, for ped.config
from ped import config  # noqa: E402
from ped import models  # noqa: E402
ROOT = config.DATA_DIR                            # outside the repo; see ped/config.py
sys.path.insert(0, str(HERE.parent))
import extract_cc as ec          # noqa: E402
import extract_sanction as es    # noqa: E402

RAW, PNG = HERE.parent / "cc_wo6_all_raw", HERE.parent / "cc_wo6_all_png"
STATE = HERE / "state.json"
TARGETS = HERE / "targets_all.json"
SLOTS = ("WB-CC", "WO-6")
EMPTY = re.compile(r"not ?app|kali|ಖಾಲಿ|lettr|letter|\.gif$|\bnil\b|n\.a", re.I)
# Gemini Flash-Lite list price, USD per million tokens (input, output).
PRICE = (0.10, 0.40)

WO6_PROMPT = """You are reading a BBMP contract Agreement (WO-6) for a public
work. It is usually a scan, in English or Kannada, and may be long. You see
the first pages and the last page.

Return ONLY a JSON object. No prose, no markdown fence.

{
  "document_type": "Agreement | other",
  "agreement_no": "as printed, e.g. EE(GRN)/AG/88/2022-23, or null",
  "agreement_date": "YYYY-MM-DD or null",
  "agreement_value": integer rupees or null,
  "rate_vs_estimate": "e.g. +4.00% or -2.50% or 'at par', as printed, or null",
  "contractor_name": "string or null",
  "contractor_address": null,
  "job_number": "e.g. 131-21-000003, or null",
  "work_name": "string or null",
  "work_order_no": "string or null",
  "tender_number": "a KPPP number such as BBMP/2022-23/RD/WORK_INDENT51777, or null",
  "work_indent": "the digits after WORK_INDENT, or null",
  "tender_notification_number": "BBMP's own notification number, e.g. EE(GRN)/TN/GL-07/2022-23, or null",
  "completion_period": "as printed, e.g. '6 months', or null",
  "defect_liability_period": "as printed, e.g. '2 years', or null",
  "signed_for_bbmp_by": "designation of the BBMP officer who signed, or null",
  "remarks": "string or null"
}

RULES
* Never copy personal details: no phone numbers, emails, PAN, GST, bank
  details or home addresses. contractor_address stays null.
* tender_number and tender_notification_number are different things. Do not
  put one in the other.
* Amounts are plain integers in rupees: 4000000, not "40,00,000" or "40 lakh".
  If printed in lakhs, convert: 40.00 lakhs = 4000000.
* Dates printed as DD/MM/YYYY or DD-MM-YYYY become YYYY-MM-DD.
* Use null for anything not printed. Never guess a value.
* If the page is blank, says "not applicable", ಖಾಲಿ, or is a web error page,
  or is not an agreement, set document_type to "other" and remarks to
  "placeholder" when it is empty."""

PROMPTS = {"WB-CC": ec.PROMPT, "WO-6": WO6_PROMPT}


def load(p, default):
    return json.loads(p.read_text()) if p.exists() else default


def save(s):
    STATE.write_text(json.dumps(s, indent=1, ensure_ascii=False))


def slot_of(fn: str):
    return next((s for s in SLOTS if fn.startswith(s + "-")), None)


def cmd_targets():
    import pandas as pd
    r = pd.read_csv(config.REPO / "data/lists/road_job_list_v1.csv")
    road = set(r[r.status.isin(["Road", "Mixed road package"])].job_number)
    jc = pd.read_parquet(ROOT / "data/job_codes.parquet", columns=["WO", "documents_detail"])
    rows, seen = [], set()
    for job, dd in zip(jc.WO, jc.documents_detail):
        if job not in road:
            continue
        for part in str(dd).split(" | "):
            if ":" not in part:
                continue
            fn = part.split(":", 1)[1].strip()
            slot = slot_of(fn)
            if not slot or EMPTY.search(fn) or (job, fn) in seen:
                continue
            seen.add((job, fn))
            rows.append(dict(job=job, slot=slot, filename=fn,
                             url="https://accounts.bbmp.gov.in/vssIFMS/Files1/" + quote(fn)))
    rows.sort(key=lambda t: (t["slot"], t["job"], t["filename"]))
    TARGETS.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    for s in SLOTS:
        ts = [t for t in rows if t["slot"] == s]
        print(f"{s}: {len({t['job'] for t in ts})} road jobs, {len(ts)} files")
    print("->", TARGETS)
    seed()


def seed():
    """Copy CC reads from the pilot and scale runs, so they are not paid for twice."""
    state = load(STATE, {})
    want = {ec.key_of(t) for t in json.loads(TARGETS.read_text()) if t["slot"] == "WB-CC"}
    n = 0
    for p in ("cc", "scale_cc"):
        for k, r in load(HERE.parent / p / "state.json", {}).items():
            cc = r.get("cc")
            if k in want and k not in state and isinstance(cc, dict) and "error" not in cc:
                state[k] = dict(job=r["job"], slot="WB-CC", url=r["url"], filename=r["filename"],
                                download=r.get("download"), sha=r.get("sha"), doc=cc,
                                read="ok", seeded_from=p)
                n += 1
    save(state)
    print(f"seeded {n} CC reads from the earlier runs")


def ask(pages, slot):
    from google.genai import types
    model = models.model()
    parts = [types.Part.from_bytes(data=p.read_bytes(), mime_type="image/png") for p in pages]
    parts.append(types.Part.from_text(text=PROMPTS[slot]))
    last = None
    for attempt in range(3):
        try:
            r = ec.client().models.generate_content(
                model=model, contents=parts,
                config=types.GenerateContentConfig(response_mime_type="application/json",
                                                   temperature=0, max_output_tokens=4000,
                                                   http_options=types.HttpOptions(timeout=120_000)))
            models.note(model, PROMPTS[slot])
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
    """Download, read, then DELETE each file, so disk use stays small.
    Resumable: anything already read, duplicate or a 404 page is skipped.
    LIMIT=20 does a short test run."""
    ec.RAW, es.PNG = RAW, PNG
    RAW.mkdir(parents=True, exist_ok=True); PNG.mkdir(parents=True, exist_ok=True)
    state, tally, lock = load(STATE, {}), Counter(), threading.Lock()
    seen = {r["sha"]: k for k, r in state.items() if r.get("sha") and r.get("read") == "ok"}
    todo = [t for t in json.loads(TARGETS.read_text())
            if state.get(ec.key_of(t), {}).get("read") not in ("ok", "duplicate", "404_page")]
    if os.environ.get("ONLY"):                 # ONLY=WO-6 runs one slot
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
    new = [r for r in state.values() if not r.get("seeded_from")]
    ti = sum(r.get("tokens_in", 0) for r in new)
    to = sum(r.get("tokens_out", 0) for r in new)
    print(f"\ntokens in {ti:,} out {to:,}  ~${ti / 1e6 * PRICE[0] + to / 1e6 * PRICE[1]:.2f}")


if __name__ == "__main__":
    {"targets": cmd_targets, "run": cmd_run, "report": cmd_report}[sys.argv[1]]()
