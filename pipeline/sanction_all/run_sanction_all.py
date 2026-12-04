#!/usr/bin/env python3
"""Administrative Sanction (WO-2) for every road job with one (995 jobs, 1,730 files).

    python3 pipeline/sanction_all/run_sanction_all.py run      download, read, delete; resumable
    python3 pipeline/sanction_all/run_sanction_all.py report   one row per job + yield

Run from the ped-map folder. Needs GEMINI_API_KEY. Outputs here:
state.json (every read) and sanction_all.json (one row per job).
`targets` rebuilds targets_all.json and works only on the main Mac (needs
job_codes.parquet and the frozen road list, which stay outside the repo).
RUN=pilot50 reproduces the 28 Oct 50-job pilot.

Question: how often does a sanction order say WHY the road needed work, city-wide?
The 19 Oct pilot said 5 of 17, but all 17 were Govindarajanagar and 4 of the 5
were one flood sanction. This draws 50 at random from the 995 road jobs with a
non-empty WO-2.

Reuses ped-map/pipeline/extract_sanction.py (PROMPT, render, 404 check) and
extract_cc.py (download, key). Neither is modified. The model's reason_stated is
not trusted alone: reason_kind re-reads reason_text and marks the stock
"inspected and found necessary" certificate as "stock", not a reason.
"""
import concurrent.futures as cf
import hashlib
import json
import os
import random
import re
import sys
import time
from urllib.parse import quote
from collections import Counter
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent            # ped-map/pipeline/sanction_all
sys.path.append(str(Path(__file__).resolve().parents[2]))  # repo, for ped.config
from ped import config  # noqa: E402
from ped import models  # noqa: E402
ROOT = config.DATA_DIR                            # outside the repo; see ped/config.py
sys.path.insert(0, str(HERE.parent))
import extract_cc as ec          # noqa: E402
import extract_sanction as es    # noqa: E402

# Caches sit beside the other pipeline caches, which .gitignore already drops.
RAW, PNG = HERE.parent / "sanction_all_raw", HERE.parent / "sanction_all_png"
STATE = HERE / "state.json"
# RUN=pilot50 (default): 50 random jobs.  RUN=all: every road job with a WO-2.
RUN = os.environ.get("RUN", "all")
TARGETS = HERE / f"targets_{RUN}.json"
OUT = HERE / f"sanction_{RUN}.json"
# Work-order dates for the "sanction before work order" check. Lives outside
# the repo; when absent (the other Mac) the check is left blank.
WO_REGISTER = ROOT / "out/wo_register/work_order_register.csv"
PARALLEL_READ = 4
SEED, N = 20261028, 50
EMPTY = re.compile(r"not ?app|kali|ಖಾಲಿ|lettr|letter|\.gif$|\bnil\b|n\.a", re.I)
STOCK = re.compile(r"inspect|found (to be )?necessary|necessary and|work is necessary|"
                   r"certified that|ಅವಶ್ಯಕ", re.I)
# Gemini Flash-Lite list price, USD per million tokens (input, output).
PRICE = (0.10, 0.40)


def load(p, default):
    return json.loads(p.read_text()) if p.exists() else default


def save(s):
    STATE.write_text(json.dumps(s, indent=1, ensure_ascii=False))


def cmd_targets():
    r = pd.read_csv(config.REPO / "data/lists/road_job_list_v1.csv")
    road = set(r[r.status.isin(["Road", "Mixed road package"])].job_number)
    jc = pd.read_parquet(ROOT / "data/job_codes.parquet")
    files = {}
    for job, dd in zip(jc.WO, jc.documents_detail):
        if job not in road:
            continue
        for part in str(dd).split(" | "):
            if ":" not in part:
                continue
            fn = part.split(":", 1)[1].strip()
            if fn.startswith("WO-2-") and not EMPTY.search(fn):
                files.setdefault(job, set()).add(fn)
    jobs = sorted(files)
    pick = jobs if RUN == "all" else sorted(random.Random(SEED).sample(jobs, N))
    rows = [dict(job=j, slot="WO-2", filename=fn,
                 url="https://accounts.bbmp.gov.in/vssIFMS/Files1/" + quote(fn))
            for j in pick for fn in sorted(files[j])]
    TARGETS.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    print(f"{len(jobs)} road jobs with a WO-2; drew {len(pick)}; {len(rows)} files -> {TARGETS}")


def cmd_fetch():
    ec.RAW = RAW
    RAW.mkdir(parents=True, exist_ok=True)
    ts = json.loads(TARGETS.read_text())
    state, tally = load(STATE, {}), Counter()

    def one(t):
        k, st = ec.fetch_one(t)
        if st in ("missing", "failed"):      # the server keeps some under Files/, not Files1/
            alt = dict(t, url=t["url"].replace("/Files1/", "/Files/"))
            k, st = ec.fetch_one(alt)
            if st == "ok":
                t = alt
        return k, st, t

    with cf.ThreadPoolExecutor(max_workers=ec.PARALLEL) as pool:
        for k, st, t in pool.map(one, ts):
            tally[st] += 1
            state.setdefault(k, {}).update(job=t["job"], slot=t["slot"], url=t["url"],
                                           filename=t["filename"], download=st)
            if st == "blocked":
                print("server blocked us; stopping"); break
    save(state)
    print("fetch:", dict(tally))


def ask(pages):
    from google.genai import types
    model = models.model()
    parts = [types.Part.from_bytes(data=p.read_bytes(), mime_type="image/png") for p in pages]
    parts.append(types.Part.from_text(text=es.PROMPT))
    last = None
    for attempt in range(3):
        try:
            r = ec.client().models.generate_content(
                model=model, contents=parts,
                config=types.GenerateContentConfig(response_mime_type="application/json",
                                                   temperature=0, max_output_tokens=4000,
                                                   http_options=types.HttpOptions(timeout=120_000)))
            models.note(model, es.PROMPT)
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


def cmd_read():
    import threading
    es.PNG = PNG
    PNG.mkdir(parents=True, exist_ok=True)
    state, seen, tally, todo = load(STATE, {}), {}, Counter(), []
    jobs = {t["job"] for t in json.loads(TARGETS.read_text())}
    for k, r in state.items():
        if r["job"] not in jobs:
            continue
        f = list(RAW.glob(f"{k}.*"))
        if not f or f[0].stat().st_size <= ec.MIN_BYTES:
            r["read"] = "no_file"; continue
        if es.is_404(f[0]):
            r["read"] = "404_page"; continue
        sha = hashlib.sha256(f[0].read_bytes()).hexdigest()[:16]
        r["sha"] = sha
        if sha in seen:
            r["read"], r["duplicate_of"] = "duplicate", seen[sha]; continue
        seen[sha] = k
        if not (r.get("doc") and "error" not in r["doc"]):
            todo.append((k, f[0]))
    print(f"{len(todo)} to read")
    lock = threading.Lock()

    def one(item):
        k, src = item
        r = state[k]
        try:
            pages, n = es.render(src, k)
            doc, ti, to = ask(pages)
            upd = dict(doc=doc, pages_total=n, pages_read=len(pages), read="ok",
                       tokens_in=ti, tokens_out=to, **models.last_stamp())
        except Exception as e:
            upd = dict(doc={"error": str(e)[:200]}, read="error")
        with lock:
            r.update(upd)
            tally[r["read"]] += 1
            done = sum(tally.values())
            if done % 25 == 0:
                save(state)
                print(f"  {done}/{len(todo)}  {dict(tally)}", flush=True)

    with cf.ThreadPoolExecutor(max_workers=PARALLEL_READ) as pool:
        list(pool.map(one, todo))
    save(state)
    print("read:", dict(tally))
    cmd_report()


def cmd_run():
    """Download, read, then DELETE each file, so disk use stays small.
    Resumable: anything already read or marked duplicate is skipped."""
    import shutil
    import threading
    ec.RAW, es.PNG = RAW, PNG
    RAW.mkdir(parents=True, exist_ok=True); PNG.mkdir(parents=True, exist_ok=True)
    state, tally, lock = load(STATE, {}), Counter(), threading.Lock()
    seen = {r["sha"]: k for k, r in state.items() if r.get("sha") and r.get("read") == "ok"}
    todo = [t for t in json.loads(TARGETS.read_text())
            if state.get(ec.key_of(t), {}).get("read") not in ("ok", "duplicate", "404_page")]
    print(f"{len(todo)} files to do, {len(seen)} already read", flush=True)

    def one(t):
        k0 = ec.key_of(t)                      # state key: always the Files1 URL, so resume works
        k, st = ec.fetch_one(t)
        if st in ("missing", "failed"):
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


def reason_kind(doc):
    t = (doc.get("reason_text") or "").strip()
    if not doc.get("reason_stated") or not t:
        return "none"
    # A real reason can sit next to the stock line; only call it stock when
    # the stock wording is all there is.
    rest = STOCK.sub("", t)
    return "stock" if STOCK.search(t) and len(re.sub(r"[^a-z]", "", rest.lower())) < 40 else "specific"


SCHEME = [("Amrut Nagarothana", r"amrut|amruth|nagaroth|ಅಮೃತ|ನಗರೋತ್ಥಾನ|6000\.00\s*ಕೋಟಿ|6,?000 ?(?:cr|crore)"),
          ("White-topping programme", r"white.?topping|ವೈಟ್ ಟಾಪಿಂಗ್|1200\.00\s*ಕೋಟಿ"),
          ("Flood works", r"flood|ಪ್ರವಾಹ"),
          ("Nava Bengaluru / Nagarothana other", r"nava\s*bengaluru|ನವ ಬೆಂಗಳೂರು")]


def scheme_of(*texts):
    t = " ".join(str(x) for x in texts if x)
    return next((name for name, rx in SCHEME if re.search(rx, t, re.I)), None)


def cmd_report():
    state = load(STATE, {})
    first_wo = pd.Series(dtype="datetime64[ns]")
    if WO_REGISTER.exists():
        wo = pd.read_csv(WO_REGISTER)
        wo["wo_date"] = pd.to_datetime(wo.wo_date, errors="coerce")
        first_wo = wo.groupby("job").wo_date.min()
    jobs = sorted({t["job"] for t in json.loads(TARGETS.read_text())})
    rows = []
    for job in jobs:
        rs = [r for r in state.values() if r["job"] == job]
        docs = [r["doc"] for r in rs if isinstance(r.get("doc"), dict) and "error" not in r["doc"]
                and (r["doc"].get("remarks") or "") != "placeholder"
                and r["doc"].get("document_type") != "other"]
        kinds = [reason_kind(d) for d in docs]
        best = next((d for d, k in zip(docs, kinds) if k == "specific"),
                    next((d for d, k in zip(docs, kinds) if k == "stock"), docs[0] if docs else {}))
        sd = pd.to_datetime(best.get("sanction_date"), errors="coerce")
        wd = first_wo.get(job)
        rows.append(dict(
            job=job, files=len(rs), downloads=";".join(sorted({str(r.get("download")) for r in rs})),
            readable=bool(docs), document_type=best.get("document_type"),
            reason_kind="specific" if "specific" in kinds else "stock" if "stock" in kinds
            else "none" if docs else None,
            reason_text=best.get("reason_text"), request_reference=best.get("request_reference"),
            sanction_date=best.get("sanction_date"),
            sanctioning_authority=best.get("sanctioning_authority"),
            sanctioned_amount=best.get("sanctioned_amount"), budget_head=best.get("budget_head"),
            first_wo_date=wd.date().isoformat() if pd.notna(wd) else None,
            sanction_before_wo=(bool(sd <= wd) if pd.notna(sd) and pd.notna(wd) else None),
            scheme=scheme_of(*[d.get(f) for d in docs for f in
                               ("reason_text", "request_reference", "remarks", "work_name")]),
            work_name=best.get("work_name")))
    d = pd.DataFrame(rows)
    OUT.write_text(d.to_json(orient="records", indent=1, force_ascii=False))
    reads = Counter(r.get("read", r.get("download")) for r in state.values())
    ti = sum(r.get("tokens_in", 0) for r in state.values())
    to = sum(r.get("tokens_out", 0) for r in state.values())
    h = d[d.readable]
    print("\nfiles:", dict(reads))
    print(f"jobs {len(d)}, readable {len(h)}")
    print("reason_kind:", h.reason_kind.value_counts().to_dict())
    for f in ("sanction_date", "sanctioning_authority", "sanctioned_amount", "budget_head",
              "request_reference"):
        print(f"  {f:<22} {h[f].notna().sum()}")
    print("scheme:", h.scheme.value_counts(dropna=False).to_dict())
    print("  sanction_before_wo    ", h.sanction_before_wo.value_counts(dropna=False).to_dict())
    print(f"tokens in {ti:,} out {to:,}  ~${ti / 1e6 * PRICE[0] + to / 1e6 * PRICE[1]:.3f}")
    print("wrote", OUT)


if __name__ == "__main__":
    {"targets": cmd_targets, "fetch": cmd_fetch, "read": cmd_read, "run": cmd_run,
     "report": cmd_report}[sys.argv[1]]()
