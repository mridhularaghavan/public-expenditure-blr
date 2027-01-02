#!/usr/bin/env python3
"""Priority 1 bodies: read the tender papers of every works tender since 1 Nov 2025.

    python3 pipeline/tender_papers_p1/run_p1.py targets   main Mac only (needs the parquet)
    python3 pipeline/tender_papers_p1/run_p1.py pilot     3 tenders per body
    python3 pipeline/tender_papers_p1/run_p1.py run       full; resumable
    python3 pipeline/tender_papers_p1/run_p1.py reread    tenders with no time found: read again
                                                          with period_rules.py; resumable
    python3 pipeline/tender_papers_p1/run_p1.py report    counts, by body

Same reader as pipeline/nit_period_awarded/run_awarded.py (time allowed to
finish, defect liability period; text search, no model). What differs is the
tender list: 8 bodies, all statuses, all sectors, published since START.
Tenders already read by the two awarded runs are copied, not read again.
"""
from __future__ import annotations

import json
import subprocess
import sys
import threading
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "nit_period_awarded"))
import run_awarded as ra  # noqa: E402  (also applies its reader fixes to nit)
import period_rules  # noqa: E402

nit = ra.nit
nit.HERE = HERE
nit.STATE = HERE / "state.json"
nit.TARGETS = HERE / "targets.json"
nit.RAW = HERE.parent / "tender_papers_p1_raw"   # ignored by git

FILE_DATE = "2026-12-16"
START = "2025-11-01"   # the corporations' first tenders are in Nov 2025
BODIES = {   # name in the tender list -> short name
    "Bengaluru Central City Corporation": "Central",
    "Bengaluru East City Corporation": "East",
    "Bengaluru North City Corporation": "North",
    "Bengaluru South City Corporation": "South",
    "Bengaluru West City Corporation": "West",
    "Greater Bengaluru Authority": "GBA",
    "Bengaluru Solid Waste Management Limited": "BSWML",
    "Bengaluru Smart Infrastructure Limited": "B-SMILE",
}
DONE = ("ok", "no_period_found")

_one = nit.one
_to_text = nit.to_text
_here = threading.local()   # papers that crashed the reader, for the tender in hand
PDF_TEXT = ("import sys, fitz; d = fitz.open(sys.argv[1]); "
            "sys.stdout.buffer.write('\\n'.join(p.get_text() for p in d).encode('utf-8', 'replace'))")


def to_text(p: Path) -> str:
    text = _read(p)
    _here.texts[p.stem] = text
    return text


def _read(p: Path) -> str:
    """Read each PDF in its own process: a damaged one crashed the whole run
    (2 Jan 2027, MuPDF segmentation fault). Now only that paper is lost."""
    try:
        if p.suffix.lower() != ".pdf":
            return _to_text(p)
        r = subprocess.run([sys.executable, "-c", PDF_TEXT, str(p)],
                           capture_output=True, timeout=180)
        if r.returncode == 0:
            return r.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        pass
    _here.crashed.add(p.stem)
    return ""


nit.to_text = to_text


def one(t: dict) -> dict:
    """A failed download is not "no period found": leave it to be tried again."""
    _here.crashed, _here.texts = set(), {}
    r = _one(t)
    for f, tried in zip(t["files"], r["files_tried"]):
        if f["uuid"] in _here.crashed:
            tried["result"] = "reader_crashed"
    if r["read"] == "no_period_found" and any(
            f["http"] not in (200, 404) for f in r["files_tried"]):
        r["read"] = "retry"
    return r


nit.one = one


def one_again(t: dict) -> dict:
    """Same download; then the second set of rules. All papers are read, since
    the first reader stops early only when it has found a time."""
    r = one(t)
    files = [(f["name"], _here.texts[f["uuid"]]) for f in t["files"] if _here.texts.get(f["uuid"])]
    if not r["period"]:
        r["period"], conflict = period_rules.find_period(files, t["title"] or "")
        if conflict:
            r["conflict"] = conflict
    r["dlp"] = r["dlp"] or period_rules.find_dlp(files)
    if r["period"]:
        r["read"] = "ok"
    if r["read"] in DONE:
        r["reread"] = True
    return r


def cmd_targets():
    import pandas as pd
    from ped.schemas import require, tenders
    d = pd.read_parquet(nit.ROOT / f"data/tenders_{FILE_DATE}.parquet")
    print("tenders schema:", require(tenders.check(d, FILE_DATE)).summary())
    missing = set(BODIES) - set(d.department)
    if missing:
        sys.exit(f"not in the tender list: {missing}")
    pub = pd.to_datetime(d.publishedDate, utc=True)
    t = d[d.department.isin(BODIES) & d.category.eq("WORKS")
          & (pub >= pd.Timestamp(START, tz="Asia/Kolkata"))]
    rows = []
    for x in t.drop_duplicates("tenderNumber").itertuples():
        files = [f for f in json.loads(x.documentsJson or "[]") if f.get("uuid")]
        files = [f for f in files
                 if "corrigendum" not in f"{f.get('documentType')} {f.get('fileName')}".lower()]
        files.sort(key=nit.rank)
        rows.append(dict(tender_number=x.tenderNumber, nit_id=int(x.nitId), title=x.title,
                         department=x.department, body=BODIES[x.department], status=x.status,
                         published=str(x.publishedDate)[:10],
                         awarded=str(x.awardedDate)[:10] if pd.notna(x.awardedDate) else None,
                         files=[dict(uuid=f["uuid"], name=f.get("fileName"),
                                     type=f.get("documentType")) for f in files]))
    rows.sort(key=lambda r: (r["published"], r["tender_number"]))   # oldest first
    nit.TARGETS.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    state = nit.load(nit.STATE, {})
    want = {r["tender_number"] for r in rows}
    for folder in ("nit_period_awarded_dec26", "nit_period_awarded"):
        for k, v in json.loads((HERE.parent / folder / "state.json").read_text()).items():
            if k in want and k not in state and v.get("read") in DONE:
                state[k] = v
    nit.save(state)
    summary()


def cmd_pilot():
    """The first 3 unread tenders of each body."""
    rows, state = nit.load(nit.TARGETS, []), nit.load(nit.STATE, {})
    pick = defaultdict(list)
    for r in rows:
        if state.get(r["tender_number"], {}).get("read") not in DONE and len(pick[r["body"]]) < 3:
            pick[r["body"]].append(r)
    chosen = [r for v in pick.values() for r in v]
    load = nit.load
    nit.load = lambda p, default: chosen if p == nit.TARGETS else load(p, default)
    try:
        nit.cmd_run()
    finally:
        nit.load = load
    summary()


def summary():
    rows, state = nit.load(nit.TARGETS, []), nit.load(nit.STATE, {})
    print(f"\n{'body':9}{'tenders':>9}{'files':>8}{'read':>7}{'to do':>7}  results")
    for b in list(BODIES.values()) + ["All"]:
        rs = [r for r in rows if b in ("All", r["body"])]
        c = Counter(state[r["tender_number"]]["read"] for r in rs if r["tender_number"] in state)
        done = sum(c[k] for k in DONE)
        print(f"{b:9}{len(rs):9}{sum(len(r['files']) for r in rs):8}{done:7}{len(rs) - done:7}  {dict(c)}")


def cmd_run():
    nit.cmd_run()
    summary()


def cmd_reread():
    """Only tenders with no time found. A failed download keeps the old record."""
    rows, state = nit.load(nit.TARGETS, []), nit.load(nit.STATE, {})
    todo = [r for r in rows if state[r["tender_number"]]["read"] == "no_period_found"
            and not state[r["tender_number"]].get("reread")]
    print(f"{len(todo)} tenders to read again", flush=True)
    tally, lock, stop = Counter(), threading.Lock(), threading.Event()

    def work(t):
        if stop.is_set():
            return
        r = one_again(t)
        with lock:
            tally[r["read"]] += 1
            if r["read"] in DONE:
                state[t["tender_number"]] = r
            if r["read"] == "blocked":
                stop.set()
            if sum(tally.values()) % 25 == 0:
                nit.save(state)
                print(f"  {sum(tally.values())}/{len(todo)}  {dict(tally)}", flush=True)

    nit.RAW.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(nit.PARALLEL) as pool:
        list(pool.map(work, todo))
    nit.save(state)
    print(f"  {sum(tally.values())}/{len(todo)}  {dict(tally)}")
    if stop.is_set():
        print("KPPP blocked us; stopping. Wait an hour, then run reread again.")
    cmd_report()


def cmd_report():
    nit.cmd_report()
    summary()


if __name__ == "__main__":
    {"targets": cmd_targets, "pilot": cmd_pilot, "run": cmd_run, "reread": cmd_reread,
     "report": cmd_report}[sys.argv[1]]()
