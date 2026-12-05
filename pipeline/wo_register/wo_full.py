"""FINISHED RUN (Oct 2026). Kept as a record of how the work-order register was read.
Not on ped.extract: it retries and counts tokens its own way. A new read
of these documents should be a run script on ped.extract.gemini.ask_json.

Full WO-7 vision pass: work-order number + tender number, all road jobs with documents.

Download -> sha dedupe -> render 2 pages -> Gemini -> delete PDF and PNGs (disk is nearly full).
Resumable: full_state.jsonl, one line per file. Reuses the 50-job pilot readings.

    python3 wo_full.py run
    python3 wo_full.py build     -> work_order_register.csv, tender_links_wo7.csv
"""
import os
import concurrent.futures as cf, hashlib, json, re, shutil, subprocess, sys, threading, time
from collections import Counter
from pathlib import Path
from urllib.parse import quote
import pandas as pd

# Code lives in the repo; caches and CSVs live outside it (disk, and *.csv is gitignored).
sys.path.append(str(Path(__file__).resolve().parents[2]))  # repo, for ped.config
from ped import config  # noqa: E402
HERE = Path(os.environ.get("WO_OUT", config.DATA_DIR / "out/wo_register"))
CODE = Path(__file__).resolve().parent
sys.path.insert(0, str(CODE))
import wo_pilot as P  # PROMPT, render, MODEL, prices, tender_link path

STATE = HERE / "full_state.jsonl"; TMP = HERE / "full_tmp"
WORKERS = 3
lock = threading.Lock(); stop = threading.Event()
sha_seen: dict = {}


def key(r): return f"{r['job']}__{r['slot']}__{hashlib.sha1(r['url'].encode()).hexdigest()[:8]}"


def ask(pages):
    import tender_link as tl
    from google.genai import types
    parts = [types.Part.from_bytes(data=p.read_bytes(), mime_type="image/png") for p in pages]
    parts.append(types.Part.from_text(text=P.PROMPT))
    err = None
    for attempt in range(4):
        try:
            r = tl.client().models.generate_content(
                model=P.MODEL, contents=parts,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0,
                                                   max_output_tokens=2000,
                                                   http_options=types.HttpOptions(timeout=180_000)))
            u = r.usage_metadata
            return dict(vision=json.loads(r.text), tokens_in=u.prompt_token_count or 0,
                        tokens_out=(u.candidates_token_count or 0) + (getattr(u, "thoughts_token_count", 0) or 0))
        except Exception as e:
            err = str(e)[:300]
            if "429" in err or "RESOURCE_EXHAUSTED" in err or "spend" in err.lower():
                time.sleep(30 * (attempt + 1))
            else:
                time.sleep(5 * (attempt + 1))
    return dict(vision_error=err)


def one(r):
    if stop.is_set(): return None
    k = key(r); rec = dict(key=k, job=r["job"], slot=r["slot"], filename=r["filename"])
    TMP.mkdir(exist_ok=True); dest = TMP / f"{k}.bin"
    code = "000"
    for attempt in range(3):
        p = subprocess.run(["curl", "-ksL", "--max-time", "120", "-A", P.UA, "-w", "%{http_code}",
                            "-o", str(dest), quote(r["url"], safe=":/")], capture_output=True, text=True)
        code = (p.stdout or "")[-3:]
        if code in ("429", "502", "503", "403"): stop.set(); rec["download"] = "blocked"; return rec
        if code in ("200", "404"): break
        time.sleep(4 * (attempt + 1))
    time.sleep(0.4)
    if code != "200" or not dest.exists() or dest.stat().st_size <= 1000:
        dest.unlink(missing_ok=True); rec["download"] = f"fail_{code}"; return rec
    b = dest.read_bytes(); sha = hashlib.sha256(b).hexdigest()[:16]
    rec.update(download="ok", sha=sha, bytes=len(b))
    with lock:
        dup = sha_seen.get(sha)
        if not dup: sha_seen[sha] = k
    if dup:
        dest.unlink(missing_ok=True); rec["duplicate_of"] = dup; return rec
    try:
        pages = P.render(dest, k)
        rec.update(ask(pages)); rec["pages_read"] = len(pages)
    except Exception as e:
        rec["vision_error"] = f"render: {str(e)[:200]}"
    dest.unlink(missing_ok=True); shutil.rmtree(P.PNG / k, ignore_errors=True)
    return rec


def load_full():
    out = {}
    if STATE.exists():
        for l in STATE.open():
            if l.strip():
                r = json.loads(l); out[r["key"]] = r
    return out


def cmd_run():
    t = pd.read_csv(HERE / "targets.csv"); t = t[(t.slot == "WO-7") & ~t["empty"]]
    done = load_full()
    # seed from the pilot
    pilot = json.loads(P.STATE.read_text())
    with STATE.open("a") as f:
        for k, v in pilot.items():
            if k.startswith("_") or v.get("slot") != "WO-7" or k in done: continue
            if "vision" in v or "duplicate_of" in v:
                r = dict(key=k, **{x: v[x] for x in ("job", "slot", "filename", "download", "sha") if x in v},
                         **{x: v[x] for x in ("vision", "tokens_in", "tokens_out", "duplicate_of", "pages_read") if x in v},
                         source="pilot")
                f.write(json.dumps(r) + "\n"); done[k] = r
    for r in done.values():
        if r.get("sha") and "duplicate_of" not in r and "vision" in r: sha_seen.setdefault(r["sha"], r["key"])
    ok = lambda r: r.get("download") == "ok" and ("vision" in r or "duplicate_of" in r)
    todo = [r for r in t.to_dict("records") if not ok(done.get(key(r), {}))]
    print(f"{len(t)} WO-7 files, {len(todo)} to do", flush=True)
    n = 0
    with cf.ThreadPoolExecutor(WORKERS) as pool, STATE.open("a") as f:
        futs = [pool.submit(one, r) for r in todo]
        for fu in cf.as_completed(futs):
            rec = fu.result()
            if rec is None: continue
            with lock: f.write(json.dumps(rec) + "\n"); f.flush()
            n += 1
            if n % 50 == 0: print(f"  {n}/{len(todo)}", flush=True)
            if stop.is_set(): print("server asked us to back off; stopping", flush=True); break
    cmd_build()


IND = re.compile(r"W\s*O\s*R\s*K\s*[_ ]?\s*I\s*N\s*D\s*E\s*N\s*T\s*[-:]?\s*(\d{1,6})", re.I)
FY = re.compile(r"(20\d\d|\b\d\d)\s*[-–]\s*(\d{2,4})\s*$")


def cmd_build():
    recs = load_full()
    by_key = {k: r for k, r in recs.items()}
    # duplicates inherit the reading of the file they copy
    for r in recs.values():
        if "duplicate_of" in r and r["duplicate_of"] in by_key:
            src = by_key[r["duplicate_of"]]
            if "vision" in src: r["vision"] = src["vision"]; r["inherited"] = True
    t = pd.read_parquet(config.DATA_DIR / "data" / "tenders.parquet",
                        columns=["tenderNumber", "title", "estimatedValue", "publishedDate", "status"])
    t["ind"] = t.tenderNumber.str.extract(r"WORK_INDENT\s*(\d+)", flags=re.I)[0]
    kp = t[t.ind.notna()].groupby("ind")

    reg, links = [], []

    def add(r, x):
        won = re.sub(r"\s+", " ", (x.get("work_order_number") or "")).strip() or None
        fy = None
        if won:
            m = FY.search(won.rstrip(" ."));
            if m:
                a, b = m.group(1), m.group(2)
                fy = (a if len(a) == 4 else "20" + a) + "-" + b[-2:]
        serial = None
        if won:
            m = re.search(r"/\s*([0-9]{1,6})\s*/\s*(?:20)?\d\d\s*[-–]\s*\d{2,4}\s*\.?$", won)
            serial = m.group(1) if m else None
        jn = (x.get("job_number") or "").replace(" ", "") or None
        reg.append(dict(job=r["job"], work_order_number=won, office=x.get("issuing_office"),
                        wo_fy=fy, wo_serial=serial, wo_date=x.get("work_order_date"),
                        contractor=x.get("contractor_name"), approved_amount_rs=x.get("tender_approved_amount"),
                        percentage_vs_sr=x.get("percentage_above_below_sr"),
                        tender_notification_number=x.get("tender_notification_number"),
                        tender_number_printed=x.get("tender_number"),
                        job_on_page=jn, job_on_page_matches=(jn == r["job"]) if jn else None,
                        filename=r["filename"], sha=r.get("sha"),
                        method="gemini_vision_WO-7_p1-2", duplicate_file=bool(r.get("inherited"))))
        tn = x.get("tender_number") or ""
        m = IND.search(tn)
        if m:
            ind = m.group(1)
            hit = kp.get_group(ind) if ind in kp.groups else None
            links.append(dict(job=r["job"], indent=ind, tender_number_printed=tn,
                              in_kppp=hit is not None,
                              kppp_tender_numbers=" | ".join(hit.tenderNumber) if hit is not None else None,
                              kppp_title=hit.title.iloc[0] if hit is not None else None,
                              job_on_page_matches=(jn == r["job"]) if jn else None,
                              method="WO-7 work order, printed tender number, vision",
                              confidence="high" if hit is not None and jn == r["job"] else
                                         "medium" if hit is not None else "low",
                              filename=r["filename"]))

    for r in recs.values():
        vs = r.get("vision")
        vs = vs if isinstance(vs, list) else [vs]   # the model sometimes wraps the object in a list
        for x in vs:
            if isinstance(x, dict): add(r, x)
    R = pd.DataFrame(reg); L = pd.DataFrame(links)
    # one row per distinct work order per job
    R["_k"] = R.work_order_number.fillna("").str.replace(r"\s", "", regex=True).str.upper()
    R = R.sort_values(["job", "duplicate_file"]).drop_duplicates(["job", "_k"]).drop(columns="_k")
    R.to_csv(HERE / "work_order_register.csv", index=False)
    if len(L):
        L = L.drop_duplicates(["job", "indent"]); L.to_csv(HERE / "tender_links_wo7.csv", index=False)

    allj = pd.read_csv(HERE / "targets.csv").job.nunique()
    w7 = pd.read_csv(HERE / "targets.csv"); w7 = w7[(w7.slot == "WO-7") & ~w7["empty"]].job.nunique()
    print("download:", Counter(r.get("download") for r in recs.values()),
          "| duplicates:", sum("duplicate_of" in r for r in recs.values()),
          "| vision errors:", sum("vision_error" in r and "vision" not in r for r in recs.values()))
    print(f"jobs with documents {allj}; with a WO-7 file {w7}; read {R.job.nunique()}")
    has = R[R.work_order_number.notna()]
    print(f"jobs with a WO number: {has.job.nunique()}; with office+year: {has[has.office.notna() & has.wo_fy.notna()].job.nunique()}; "
          f"with serial: {has[has.wo_serial.notna()].job.nunique()}")
    print(f"register rows (distinct WOs): {len(has)}; jobs with >1 WO: {(has.groupby('job').size() > 1).sum()}")
    print(f"job-on-page mismatches: {(R.job_on_page_matches == False).sum()} rows")
    if len(L):
        v = L[L.in_kppp]
        print(f"jobs with a printed WORK_INDENT: {L.job.nunique()}; KPPP-valid: {v.job.nunique()}; "
              f"high confidence: {L[L.confidence == 'high'].job.nunique()}; jobs with >1 valid indent: {(v.groupby('job').indent.nunique() > 1).sum()}")
        tx = pd.read_csv(HERE / "text_indents.csv"); tx = set(tx[tx.in_kppp].job)
        print(f"union with free text pass: {len(set(v.job) | tx)} jobs (text alone {len(tx)})")
    ti = sum(r.get("tokens_in", 0) for r in recs.values()); to = sum(r.get("tokens_out", 0) for r in recs.values())
    print(f"tokens in {ti:,} out {to:,}; ~${ti / 1e6 * P.PRICE_IN + to / 1e6 * P.PRICE_OUT:.2f} at assumed list price")


if __name__ == "__main__":
    {"run": cmd_run, "build": cmd_build}[sys.argv[1]]()
