#!/usr/bin/env python3
"""Upcoming road tenders: how long the contractor gets, and the repair guarantee.

    python3 pipeline/nit_period/run_nit_period.py targets   main Mac only; rebuilds targets.json
    python3 pipeline/nit_period/run_nit_period.py run       download, read, delete; resumable
    python3 pipeline/nit_period/run_nit_period.py report    counts

Run from the ped-map folder. No API key, no model: the tender files are mostly
Word documents with a text layer. macOS `textutil` turns .doc/.docx/.rtf into
text; PyMuPDF reads PDFs that have a text layer. Each file is deleted once read.

WHAT IT LOOKS FOR
-----------------
  period of completion   the KW-1 / KW-4 tender notice prints a table:
                         "Period of Completion (Months / Days)" ... "3 Months"
  or, failing that, the Contract Data line "The Intended Completion Date for
                         the whole of the Works is ... 6 Months"
  defect liability       only from a sentence that states it, e.g. the Contract
                         Data line "The Defects Liability Period is __365___ days."

A value is taken only from the lines just after its heading, and the snippet is
kept so a person can check it. Lines about bid validity or EMD validity are
skipped: they also say "90 days" and are not the work period.

Files are tried in a fixed order (tender notification, tender document, others)
and the run stops for a tender once a completion period is found.

WHERE THE FILES ARE
-------------------
  https://kppp.karnataka.gov.in/supplier-registration-service/v1/api/
      portal-service/{nitId}/works-tender-file/{uuid}/download-file
  The new KPPP portal serves these anonymously. The old eProc FileViewer
  route does not hold them.
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import re
import subprocess
import sys
import threading
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent            # ped-map/pipeline/nit_period
PED = HERE.parents[1]
sys.path.append(str(Path(__file__).resolve().parents[2]))  # repo, for ped.config
from ped import config  # noqa: E402
ROOT = config.DATA_DIR                            # outside the repo; see ped/config.py
RAW = HERE.parent / "nit_period_raw"              # ignored by git
STATE = HERE / "state.json"
TARGETS = HERE / "targets.json"
URL = ("https://kppp.karnataka.gov.in/supplier-registration-service/v1/api/"
       "portal-service/{nit}/works-tender-file/{uuid}/download-file")
UA = "ped-tender-research/1.0 (public expenditure research)"
PARALLEL, TIMEOUT = 3, 90
TEXT_EXT = {".doc", ".docx", ".rtf", ".odt", ".txt"}

NUM = (r"(\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
       r"eighteen|twenty four)")
VALUE = re.compile(NUM + r"\s*(?:\(\s*[a-z ]+\s*\)\s*)?(?:calendar\s+)?(day|week|month|year)s?\b", re.I)
SKIP = re.compile(r"validit|valid for|beyond|earnest|EMD|deadline|bid security|"
                  r"advertis|pre.?bid|submission|last|preceding|previous|during the", re.I)
# "Stipulated period of completion" is left out: it heads the bidder-experience
# table (works done in the "last five years") and gave 162 false "five years".
HEAD_PERIOD = re.compile(r"(?<!stipulated )period\s+of\s+completion|time\s+(allowed|for)\s+completion|"
                         r"completion\s+period", re.I)
# DLP is read only from a sentence that states it, e.g. the Contract Data line
# "The Defects Liability Period is __365___ days." A heading-then-look-ahead
# rule picked up unrelated "7 days" clauses in the pilot.
DLP_SENTENCE = re.compile(
    r"defects?\s+liability\s+period\s*(?:\(\s*DLP\s*\)\s*)?(?:is|shall\s+be|of|will\s+be|:|-|–)\s*[_\s]*"
    + NUM + r"[_\s]*(?:\(\s*[a-z ]+\s*\)\s*)?(?:calendar\s+)?(day|week|month|year)s?\b", re.I)
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
         "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "eighteen": 18,
         "twenty four": 24}
UNIT_DAYS = {"day": 1, "week": 7, "month": 30, "year": 365}
ORDER = ["notification", "tender document", "instructions", "technical", "others"]


def load(p, default):
    return json.loads(p.read_text()) if p.exists() else default


def save(s):
    STATE.write_text(json.dumps(s, indent=1, ensure_ascii=False))


def rank(f: dict) -> int:
    t = f"{f.get('documentType') or ''} {f.get('fileName') or ''}".lower()
    return next((i for i, w in enumerate(ORDER) if w in t), len(ORDER))


def cmd_targets():
    import pandas as pd
    up = load(PED / "data/upcoming_tenders.json", {})
    nums = {t["tender_number"] for t in up["tenders"]}
    t = pd.read_parquet(ROOT / "data/tenders_2026-10-29.parquet",
                        columns=["tenderNumber", "nitId", "documentsJson", "title", "publishedDate"])
    t = t[t.tenderNumber.isin(nums)].drop_duplicates("tenderNumber")
    rows = []
    for x in t.itertuples():
        files = [f for f in json.loads(x.documentsJson or "[]") if f.get("uuid")]
        files = [f for f in files if "corrigendum" not in f"{f.get('documentType')} {f.get('fileName')}".lower()]
        files.sort(key=rank)
        rows.append(dict(tender_number=x.tenderNumber, nit_id=int(x.nitId), title=x.title,
                         published=str(x.publishedDate)[:10],
                         files=[dict(uuid=f["uuid"], name=f.get("fileName"),
                                     type=f.get("documentType")) for f in files]))
    rows.sort(key=lambda r: r["tender_number"])
    TARGETS.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    print(f"{len(rows)} tenders, {sum(len(r['files']) for r in rows)} files -> {TARGETS}")


def to_text(p: Path) -> str:
    ext = p.suffix.lower()
    if ext in TEXT_EXT:
        r = subprocess.run(["textutil", "-convert", "txt", "-stdout", str(p)],
                           capture_output=True, text=True, timeout=60)
        return r.stdout
    if ext == ".pdf":
        import fitz
        with fitz.open(p) as d:
            return "\n".join(pg.get_text() for pg in d)
    return ""


def find(lines: list[str], head: re.Pattern, look: int = 25):
    """First value in the lines after a heading. Returns (text, days, snippet)."""
    for i, line in enumerate(lines):
        if not head.search(line):
            continue
        for j in range(i, min(i + look, len(lines))):
            ln = lines[j]
            if SKIP.search(ln):
                continue
            m = VALUE.search(ln)
            if m:
                n = m.group(1).lower()
                n = int(n) if n.isdigit() else WORDS[n]
                if 0 < n <= 1000:
                    snip = " | ".join(s.strip() for s in lines[i:j + 1] if s.strip())[:300]
                    return m.group(0), n * UNIT_DAYS[m.group(2).lower()], snip
    return None


INTENDED = re.compile(r"intended\s+completion\s+date\s+for\s+the\s+whole\s+of\s+the\s+works\s+is", re.I)


def find_intended(lines: list[str]):
    """Contract Data: 'The Intended Completion Date for the whole of the Works is ... 6 Months'."""
    for i, ln in enumerate(lines):
        if INTENDED.search(ln):
            for j in range(i, min(i + 3, len(lines))):
                tail = lines[j][INTENDED.search(lines[j]).end():] if j == i else lines[j]
                m = VALUE.search(tail)
                if m:
                    n = m.group(1).lower()
                    n = int(n) if n.isdigit() else WORDS[n]
                    if 0 < n <= 1000:
                        return m.group(0), n * UNIT_DAYS[m.group(2).lower()], " | ".join(
                            x.strip() for x in lines[i:j + 1])[:300]
    return None


def find_dlp(lines: list[str]):
    for ln in lines:
        m = DLP_SENTENCE.search(ln)
        if m:
            n = m.group(1).lower()
            n = int(n) if n.isdigit() else WORDS[n]
            days = n * UNIT_DAYS[m.group(2).lower()]
            if 30 <= days <= 3650:
                return f"{n} {m.group(2).lower()}s", days, ln.strip()[:300]
    return None


def download(url: str, dest: Path) -> int:
    r = subprocess.run(["curl", "-skL", "--max-time", str(TIMEOUT), "-A", UA,
                        "-w", "%{http_code}", "-o", str(dest), url],
                       capture_output=True, text=True)
    try:
        return int((r.stdout or "")[-3:])
    except ValueError:
        return 0


def one(t: dict) -> dict:
    rec = dict(tender_number=t["tender_number"], files_tried=[], period=None, dlp=None)
    for f in t["files"]:
        ext = Path(f["name"] or "").suffix.lower() or ".bin"
        dest = RAW / f"{f['uuid']}{ext}"
        code = 0
        for attempt in range(3):
            code = download(URL.format(nit=t["nit_id"], uuid=f["uuid"]), dest)
            if code in (200, 404):
                break
            time.sleep(4 * (attempt + 1))
        tried = dict(name=f["name"], http=code)
        try:
            if code in (403, 429):
                rec["read"] = "blocked"
                rec["files_tried"].append(tried)
                return rec
            if code != 200 or not dest.exists() or dest.stat().st_size < 500:
                tried["result"] = "no_file"
            else:
                text = to_text(dest)
                tried["chars"] = len(text)
                if len(text) < 200:
                    tried["result"] = "no_text_layer" if ext == ".pdf" else "unreadable"
                else:
                    lines = text.splitlines()
                    p = rec["period"] or find(lines, HEAD_PERIOD) or find_intended(lines)
                    d = rec["dlp"] or find_dlp(lines)
                    if p and not rec["period"]:
                        rec["period"] = dict(text=p[0], days=p[1], snippet=p[2], file=f["name"])
                    if d and not rec["dlp"]:
                        rec["dlp"] = dict(text=d[0], days=d[1], snippet=d[2], file=f["name"])
                    tried["result"] = "read"
        finally:
            dest.unlink(missing_ok=True)
        rec["files_tried"].append(tried)
        if rec["period"] and rec["dlp"]:
            break
    rec["read"] = "ok" if rec["period"] else "no_period_found"
    return rec


def cmd_run():
    import os
    RAW.mkdir(parents=True, exist_ok=True)
    state, tally, lock = load(STATE, {}), Counter(), threading.Lock()
    todo = [t for t in load(TARGETS, []) if state.get(t["tender_number"], {}).get("read") not in ("ok", "no_period_found")]
    if os.environ.get("LIMIT"):
        todo = todo[:int(os.environ["LIMIT"])]
    print(f"{len(todo)} tenders to do, {len(state)} in state", flush=True)
    stop = threading.Event()

    def work(t):
        if stop.is_set():
            return "skipped"
        r = one(t)
        with lock:
            state[t["tender_number"]] = r
            tally[r["read"]] += 1
            done = sum(tally.values())
            if done % 25 == 0 or done == len(todo):
                save(state)
                print(f"  {done}/{len(todo)}  {dict(tally)}", flush=True)
        if r["read"] == "blocked":
            stop.set()
        return r["read"]

    with cf.ThreadPoolExecutor(max_workers=PARALLEL) as pool:
        list(pool.map(work, todo))
    save(state)
    if stop.is_set():
        print("KPPP blocked us; stopping. Wait an hour, then run again.")
    cmd_report()


def usable_period(r) -> bool:
    """Drop misreads seen in the full run: DLP or shift clauses, and periods
    under 2 weeks."""
    p = r.get("period")
    return bool(p) and p["days"] >= 14 and not re.search(r"liabil|shift", p["snippet"], re.I)


def write_output(state):
    out = []
    for k, r in sorted(state.items()):
        p = r.get("period") if usable_period(r) else None
        out.append(dict(tender_number=k,
                        completion_days=p["days"] if p else None,
                        completion_text=p["text"] if p else None,
                        completion_source=p["snippet"] if p else None,
                        dlp_days=(r.get("dlp") or {}).get("days"),
                        dlp_source=(r.get("dlp") or {}).get("snippet"),
                        method="text search of KPPP tender files", confidence="medium"))
    (HERE / "tender_periods.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    return out


def cmd_report():
    state = load(STATE, {})
    out = write_output(state)
    print(f"tender_periods.json: completion period {sum(1 for o in out if o['completion_days'])}, "
          f"DLP {sum(1 for o in out if o['dlp_days'])}, of {len(out)}")
    n = len(load(TARGETS, []))
    c = Counter(r.get("read") for r in state.values())
    per = Counter(r["period"]["days"] for r in state.values() if r.get("period"))
    dlp = sum(1 for r in state.values() if r.get("dlp"))
    print(f"\n{n} target tenders, {len(state)} done: {dict(c)}")
    print(f"completion period found: {c['ok']}   defect liability found: {dlp}")
    print("most common periods (days):", per.most_common(8))


if __name__ == "__main__":
    {"targets": cmd_targets, "run": cmd_run, "report": cmd_report}[sys.argv[1]]()
