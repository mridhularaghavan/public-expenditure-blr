"""Free text-layer pass over WO-4 / WO-9 for all road jobs.

Download -> read text layer -> save text -> delete PDF (disk is nearly full).
Resumable: state.jsonl is appended per file; finished keys are skipped.

    python3 text_pass.py fetch     download + text, all WO-4/WO-9
    python3 text_pass.py report    indents found, validated against KPPP
"""
import os
import concurrent.futures as cf, hashlib, json, re, subprocess, sys, time, threading
from collections import Counter, defaultdict
from pathlib import Path
import pandas as pd
from urllib.parse import quote

# Code lives in the repo; caches and CSVs live outside it (disk, and *.csv is gitignored).
sys.path.append(str(Path(__file__).resolve().parents[2]))  # repo, for ped.config
from ped import config  # noqa: E402
HERE = Path(os.environ.get("WO_OUT", config.DATA_DIR / "out/wo_register"))
CODE = Path(__file__).resolve().parent
ROOT = config.DATA_DIR
TXT = HERE / "text"; TMP = HERE / "tmp"; STATE = HERE / "text_state.jsonl"
SLOTS = {"WO-4", "WO-9"}
UA = "ped-tender-link/1.0 (public expenditure research; contact: repo owner)"
PARALLEL, DELAY, MIN_BYTES = 3, 0.4, 1000
STOP = {429, 502, 503, 403}

INDENT = re.compile(r"W\s*O\s*R\s*K\s*_?\s*I\s*N\s*D\s*E\s*N\s*T\s*(\d{1,6})", re.I)
TENDER_NO = re.compile(r"\b(?:BBMP|BWCC)\s*/\s*20\d\d-\d\d\s*/\s*[A-Z]{1,3}\s*/?\s*"
                       r"W\s*O\s*R\s*K\s*_?\s*I\s*N\s*D\s*E\s*N\s*T\s*(\d{1,6})", re.I)


def key(r): return f"{r['job']}__{r['slot']}__{hashlib.sha1(r['url'].encode()).hexdigest()[:8]}"


lock = threading.Lock()
stop_flag = threading.Event()


def one(r):
    k = key(r)
    if stop_flag.is_set():
        return None
    TMP.mkdir(exist_ok=True)
    dest = TMP / f"{k}.bin"
    rec = dict(key=k, job=r["job"], slot=r["slot"], filename=r["filename"])
    code = 0
    for attempt in range(3):
        p = subprocess.run(["curl", "-ksL", "--max-time", "120", "-A", UA, "-w", "%{http_code}",
                            "-o", str(dest), quote(r["url"], safe=":/")], capture_output=True, text=True)
        try: code = int((p.stdout or "")[-3:])
        except ValueError: code = 0
        if code in STOP: stop_flag.set(); rec["download"] = "blocked"; return rec
        if code in (200, 404): break
        time.sleep(4 * (attempt + 1))
    time.sleep(DELAY)
    if code == 404 or not dest.exists() or dest.stat().st_size <= MIN_BYTES:
        rec["download"] = "missing"; dest.unlink(missing_ok=True); return rec
    if code != 200:
        rec["download"] = f"failed_{code}"; dest.unlink(missing_ok=True); return rec
    b = dest.read_bytes()
    rec.update(download="ok", bytes=len(b), sha=hashlib.sha256(b).hexdigest()[:16])
    txt, pages = "", 0
    if b[:4] == b"%PDF":
        try:
            import fitz
            d = fitz.open(dest); pages = len(d); txt = "".join(pg.get_text() for pg in d); d.close()
        except Exception:
            rec["text"] = "corrupt"
    else:
        rec["text"] = "not_pdf"
    dest.unlink(missing_ok=True)
    rec["pages"] = pages; rec["text_chars"] = len(txt)
    if "text" not in rec:
        if "requested URL was not found" in txt or "Not Found" in txt[:2000]:
            rec["text"] = "404_page"
        elif len(txt) < 400:
            rec["text"] = "scanned"
        else:
            rec["text"] = "read"
            TXT.mkdir(exist_ok=True); (TXT / f"{k}.txt").write_text(txt)
            rec["indents_full"] = sorted(set(TENDER_NO.findall(txt)))
            rec["indents_bare"] = sorted(set(INDENT.findall(txt)))
    return rec


def done_keys():
    if not STATE.exists(): return set()
    return {json.loads(l)["key"] for l in STATE.open() if l.strip()
            and json.loads(l).get("download") == "ok"}


def cmd_fetch():
    t = pd.read_csv(HERE / "targets.csv")
    t = t[t.slot.isin(SLOTS) & ~t["empty"]]
    todo = [r for r in t.to_dict("records") if key(r) not in done_keys()]
    print(f"{len(t)} files, {len(todo)} to do", flush=True)
    n = 0
    with cf.ThreadPoolExecutor(PARALLEL) as pool, STATE.open("a") as out:
        for rec in (f.result() for f in cf.as_completed([pool.submit(one, r) for r in todo])):
            if rec is None: continue
            with lock:
                out.write(json.dumps(rec) + "\n"); out.flush()
            n += 1
            if n % 100 == 0: print(f"  {n}/{len(todo)}", flush=True)
            if stop_flag.is_set():
                print("server asked us to back off; stopping"); break
    cmd_report()


def known_indents():
    t = pd.read_parquet(ROOT / "data" / "tenders.parquet", columns=["tenderNumber", "title", "estimatedValue", "publishedDate", "status"])
    t["ind"] = t.tenderNumber.str.extract(r"WORK_INDENT\s*(\d+)", flags=re.I)[0]
    k = defaultdict(list)
    for r in t[t.ind.notna()].itertuples():
        k[r.ind].append(r.tenderNumber)
    return k


def cmd_report():
    recs = {}
    for l in STATE.open():
        r = json.loads(l); recs[r["key"]] = r
    recs = list(recs.values())
    print("download:", Counter(r["download"] for r in recs))
    ok = [r for r in recs if r["download"] == "ok"]
    seen, dup = set(), 0
    for r in ok:
        if r["sha"] in seen: r["dup"] = True; dup += 1
        seen.add(r["sha"])
    print("text:", Counter(r.get("text") for r in ok), "byte-duplicates:", dup)
    known = known_indents()
    rows = []
    for r in ok:
        for ind in dict.fromkeys(r.get("indents_full", []) + r.get("indents_bare", [])):
            rows.append(dict(job=r["job"], slot=r["slot"], filename=r["filename"], indent=ind,
                             printed_in_full=ind in r.get("indents_full", []),
                             in_kppp=ind in known, tender_numbers=" | ".join(known.get(ind, []))))
    h = pd.DataFrame(rows)
    jobs_all = pd.read_csv(HERE / "targets.csv").job.nunique()
    jobs_read = len({r["job"] for r in ok})
    jobs_text = len({r["job"] for r in ok if r.get("text") == "read"})
    print(f"jobs with docs: {jobs_all}; with a WO-4/9 downloaded: {jobs_read}; with a text layer: {jobs_text}")
    if len(h):
        h.to_csv(HERE / "text_indents.csv", index=False)
        v = h[h.in_kppp]
        print(f"jobs with any indent printed: {h.job.nunique()}; with a KPPP-valid indent: {v.job.nunique()}")
        multi = v.groupby("job").indent.nunique()
        print(f"jobs with >1 valid indent (ambiguous): {(multi > 1).sum()}")
        print("by slot:", v.groupby("slot").job.nunique().to_dict())


if __name__ == "__main__":
    {"fetch": cmd_fetch, "report": cmd_report}[sys.argv[1]]()
