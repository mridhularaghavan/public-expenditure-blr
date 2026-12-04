#!/usr/bin/env python3
"""Papers for the 962 road jobs where we hold no document (N4x).

    python3 pipeline/bills_gap/run_bills_gap.py targets   main Mac only; rebuilds targets.json
    python3 pipeline/bills_gap/run_bills_gap.py run       download, read, delete; resumable
    python3 pipeline/bills_gap/run_bills_gap.py report    counts and cost

Run from the ped-map folder. Needs GEMINI_API_KEY (or pipeline/.env.docs).

Why: every earlier run took its targets from job_codes, which lists papers
for only 1,001 of the 2,133 road jobs. The bills file (payments_live,
column `files`) lists papers for all of them. This reads four slots for the
jobs job_codes missed: WO-7 Work Order, WO-6 Agreement, WB-CC Completion
Certificate, WB-RH Road History.

Reuses, unmodified: extract_cc.py (download, key, CC prompt),
extract_sanction.py (render, 404 check), extract_testset.py (Road History
prompt, JSON repair), cc_wo6_all (WO-6 prompt, empty-file rule). The WO-7
prompt is copied from out/wo_register/wo_pilot.py, which is not in the repo.
Each file is deleted once read.
"""
import concurrent.futures as cf
import hashlib
import json
import os
import shutil
import sys
import threading
import time
from collections import Counter
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent            # ped-map/pipeline/bills_gap
MAP = HERE.parents[1]                             # ped-map
sys.path.append(str(Path(__file__).resolve().parents[2]))  # repo, for ped.config
from ped import config  # noqa: E402
from ped import models  # noqa: E402
ROOT = config.DATA_DIR                            # outside the repo; see ped/config.py
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / "cc_wo6_all"))
import extract_cc as ec           # noqa: E402
import extract_sanction as es     # noqa: E402
import extract_testset as ets     # noqa: E402
import run_cc_wo6_all as cw       # noqa: E402

RAW, PNG = HERE.parent / "bills_gap_raw", HERE.parent / "bills_gap_png"
STATE = HERE / "state.json"
TARGETS = HERE / "targets.json"
SLOTS = ("WO-7", "WO-6", "WB-CC", "WB-RH")
EMPTY = cw.EMPTY
PRICE = cw.PRICE
RH_MAX_PAGES = 12   # one Road History PDF can hold several sheets, 2 pages each

# Copied verbatim from out/wo_register/wo_pilot.py (used for the WO-7 full run).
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
Dates printed as DD.MM.YYYY or DD/MM/YYYY become YYYY-MM-DD. Use null for anything not printed."""

PROMPTS = {"WO-7": WO7_PROMPT, "WO-6": cw.WO6_PROMPT, "WB-CC": ec.PROMPT, "WB-RH": ets.PROMPT}


def load(p, default):
    return json.loads(p.read_text()) if p.exists() else default


def save(s):
    STATE.write_text(json.dumps(s, indent=1, ensure_ascii=False))


def slot_of(fn: str):
    return next((s for s in SLOTS if fn.startswith(s + "-")), None)


def gap_jobs():
    """The N4x jobs: road jobs with no job_codes list and no document read.
    Same rule as check_numbers.py."""
    import pandas as pd
    r = pd.read_csv(MAP / "data/lists/road_job_list_v1.csv", dtype=str)
    jobs = set(r[r.status.isin(["Road", "Mixed road package"])].job_number)
    jc = set(pd.read_parquet(ROOT / "data/job_codes.parquet", columns=["WO"]).WO.astype(str).str.strip())
    read = set()
    for f in sorted((MAP / "data/lists/extracted").glob("0*.csv")):
        d = pd.read_csv(f, dtype=str, usecols=["job_number", "read_status"])
        read |= set(d[d.read_status == "read"].job_number)
    return jobs - (jobs & jc) - (jobs & read)


def cmd_targets():
    import pandas as pd
    gap = gap_jobs()
    p = pd.read_parquet(ROOT / "data/payments_live.parquet", columns=["job_number", "files"])
    p = p[p.job_number.isin(gap)]
    rows, seen = [], set()
    for job, files in zip(p.job_number, p.files):
        try:
            lst = json.loads(files) if files else []
        except json.JSONDecodeError:
            continue
        for d in lst:
            fn = (d.get("name") or "").strip()
            slot = slot_of(fn)
            if not slot or EMPTY.search(fn) or (job, fn) in seen:
                continue
            seen.add((job, fn))
            rows.append(dict(job=job, slot=slot, filename=fn,
                             url="https://accounts.bbmp.gov.in/vssIFMS/Files1/" + quote(fn)))
    rows.sort(key=lambda t: (SLOTS.index(t["slot"]), t["job"], t["filename"]))
    TARGETS.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    print(f"gap jobs (N4x): {len(gap)}")
    for s in SLOTS:
        ts = [t for t in rows if t["slot"] == s]
        print(f"{s}: {len({t['job'] for t in ts})} jobs, {len(ts)} files")
    print("->", TARGETS)


def render(src: Path, key: str, slot: str):
    if slot != "WB-RH" or src.suffix.lower() != ".pdf":
        return es.render(src, key)
    import fitz
    target = PNG / key
    target.mkdir(parents=True, exist_ok=True)
    d = fitz.open(src)
    n = len(d)
    out = []
    for i in range(min(n, RH_MAX_PAGES)):
        q = target / f"p{i + 1}.png"
        if not q.exists():
            d[i].get_pixmap(dpi=ets.DPI).save(q)
        out.append(q)
    d.close()
    return out, n


def ask(pages, slot):
    from google.genai import types
    model = models.model()
    parts = [types.Part.from_bytes(data=p.read_bytes(), mime_type="image/png") for p in pages]
    parts.append(types.Part.from_text(text=PROMPTS[slot]))
    rh = slot == "WB-RH"
    last = None
    for attempt in range(3):
        try:
            r = ec.client().models.generate_content(
                model=model, contents=parts,
                config=types.GenerateContentConfig(response_mime_type="application/json",
                                                   temperature=0,
                                                   max_output_tokens=32000 if rh else 4000,
                                                   http_options=types.HttpOptions(timeout=180_000)))
            models.note(model, PROMPTS[slot])
            u = r.usage_metadata
            if rh:
                sheets = ets.normalise(json.loads(ets.repair_json(r.text)))
                ok = any(s.get("is_road_history_sheet") for s in sheets)
                rec = {"document_type": "Road History" if ok else "other", "sheets": sheets}
            else:
                rec = json.loads(r.text)
                rec = rec if isinstance(rec, dict) else {}
            return rec, u.prompt_token_count or 0, u.candidates_token_count or 0
        except json.JSONDecodeError as e:
            last = f"non-JSON: {e}"
        except Exception as e:
            last = str(e)
            if any(c in last for c in ("429", "RESOURCE_EXHAUSTED", "503", "500", "timed out", "Timeout")):
                time.sleep(5 * (attempt + 1)); continue
            break
    raise RuntimeError(last or "unknown failure")


def cmd_run():
    """Download, read, then DELETE each file. Resumable.
    LIMIT=20 does a short test. ONLY=WB-CC runs one slot."""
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
        ec.client()     # once, before the threads

    def one(t):
        k0 = ec.key_of(t)
        k, st = ec.fetch_one(t)
        if st in ("missing", "failed"):        # some files sit under Files/, not Files1/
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
                        seen[r["sha"]] = k
                if dup:
                    r.update(read="duplicate", duplicate_of=dup)
                else:
                    try:
                        pages, n = render(f[0], k, t["slot"])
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
              f"{len(rs)} done, {len(ok)} real documents, {len({r['job'] for r in ok})} jobs")
        print("  ", dict(Counter(r.get("read") for r in rs)))
    ti = sum(r.get("tokens_in", 0) for r in state.values())
    to = sum(r.get("tokens_out", 0) for r in state.values())
    print(f"\ntokens in {ti:,} out {to:,}  ~${ti / 1e6 * PRICE[0] + to / 1e6 * PRICE[1]:.2f}")


if __name__ == "__main__":
    {"targets": cmd_targets, "run": cmd_run, "report": cmd_report}[sys.argv[1]]()
