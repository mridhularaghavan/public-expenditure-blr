#!/usr/bin/env python3
"""
Read the Estimate (WO-1) and Administrative Sanction (WO-2) for the pilot works,
and ask one question: does the paper say WHY the road needed work?

    python3 extract_sanction.py fetch     download WO-1 and WO-2 for the pilot jobs
    python3 extract_sanction.py read      read them with a model
    python3 extract_sanction.py report    one row per job

Add --live to any step to run on every work on the live map instead.

WHY THESE DOCUMENTS
-------------------
The citizen-facing step list starts with "money pot chosen" (budget head, from
the bills) and then "say why the road needs work". Nothing in the bills says
why. The estimate is mostly a cost sheet; the sanction order is more likely to
cite a request, a council decision or an inspection. This run measures which,
if either, actually prints a reason.

It also collects three figures that need no reason to be useful:
    estimate amount        what the work was expected to cost
    sanction date          approval must come before the work order
    budget head            cross-check against the bill's budget head

Same discipline as extract_cc.py: download once, dedupe by SHA-256, render
with fitz, read with vision, never ask the model for confidence.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import difflib
import hashlib
import json
import os
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.append(str(Path(__file__).resolve().parents[1]))  # repo, for ped.config
from ped import config  # noqa: E402
sys.path.insert(0, str(ROOT))
import extract_cc as ec  # noqa: E402  reuse key loading and the download loop

DOCS = ROOT.parent / "data" / "documents.json"
TESTSET = ROOT / "testset"
RAW = ROOT / "sanction_raw"
PNG = ROOT / "sanction_png"
OUT = ROOT / "sanction"
STATE = OUT / "state.json"

# --live: every work on the live map, not just the pilot. documents.json only
# indexes the pilot's 113 jobs, so the file list comes from the job-codes
# workbook instead. Separate folders, so the pilot result is never overwritten.
ROADS = ROOT.parent / "data" / "roads.json"
JOB_CODES = config.DATA_DIR / "data" / "job_codes.parquet"
FILES_BASE = "https://accounts.bbmp.gov.in/vssIFMS/Files1/"
LIVE = False

SLOTS = ("WO-1", "WO-2")
FIRST_PAGES = 4     # the reason, if any, sits on the covering note or order
LAST_PAGE = True    # an estimate's abstract total is often on the last page
DPI = 150

PROMPT = """You are reading a BBMP (Bengaluru city corporation) document for a
road work. It should be an Estimate or an Administrative Sanction order. It may
be a scan, in English or Kannada.

Return ONLY a JSON object. No prose, no markdown fence.

{
  "document_type": "Estimate | Administrative Sanction | Technical Sanction | other",
  "job_number": "e.g. 131-21-000003, or null",
  "work_name": "the name of work, copied exactly, or null",
  "ward": "ward name or number as printed, or null",
  "estimate_amount": integer rupees or null,
  "sanctioned_amount": integer rupees or null,
  "budget_head": "code and/or text as printed, e.g. P3726 ..., or null",
  "sanction_order_number": "string or null",
  "sanction_date": "YYYY-MM-DD or null",
  "sanctioning_authority": "designation that approved, e.g. Commissioner, Chief Engineer, Standing Committee, or null",
  "reason_stated": true/false,
  "reason_text": "the sentence(s) that say WHY the work is needed, copied exactly (translate Kannada to English in brackets), or null",
  "request_source": "who asked for the work: corporator | MLA | minister | mayor | council or standing committee resolution | citizen or association | engineer inspection | government order | other | null",
  "request_reference": "letter, resolution or order number and date that the request cites, or null",
  "main_items": ["up to 6 short names of the main work items, e.g. 'bituminous concrete 40mm', 'milling', 'kerb', 'footpath'"],
  "remarks": "anything else notable, or null"
}

RULES
* A reason is a statement of NEED: the road is damaged, full of potholes,
  not asphalted for N years, requested by residents, needed for a new layout,
  as per council resolution no. X. The name of work alone ("Improvements to
  roads in ward 131") is NOT a reason. A list of items is NOT a reason.
  If no such statement is printed, set reason_stated false and reason_text null.
* Amounts are plain integers in rupees: 4000000, not "40,00,000" or "40 lakh".
  If printed in lakhs, convert: 40.00 lakhs = 4000000.
* Dates printed as DD/MM/YYYY or DD-MM-YYYY become YYYY-MM-DD.
* Use null for anything not printed. Never guess a value.
* If the page is blank, says "not applicable", ಖಾಲಿ, ಅನ್ವಯಿಸುವುದಿಲ್ಲ, or is
  a web error page, set document_type to "other" and remarks to "placeholder".
"""


def read_state() -> dict:
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def write_state(s) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(s, indent=1, ensure_ascii=False))


def use_live() -> None:
    global LIVE, RAW, PNG, OUT, STATE
    LIVE = True
    RAW = ROOT / "sanction_live_raw"
    PNG = ROOT / "sanction_live_png"
    OUT = ROOT / "sanction_live"
    STATE = OUT / "state.json"


def job_list() -> list[str]:
    if LIVE:
        roads = json.loads(ROADS.read_text())["roads"]
        return sorted({w["job_number"] for r in roads for w in r["works"]})
    return sorted({p.stem for p in TESTSET.glob("*.json")})


def live_targets() -> list[dict]:
    import urllib.parse
    import pandas as pd
    sys.path.insert(0, str(ROOT.parent))
    from build_documents import PLACEHOLDER, tail_of
    jobs = set(job_list())
    jc = pd.read_parquet(JOB_CODES, columns=["WO", "documents_detail"])
    jc = jc[jc.WO.isin(jobs)]
    out, seen = [], set()
    for job, detail in zip(jc.WO, jc.documents_detail):
        for part in str(detail).split(" | "):
            fn = part.split(": ", 1)[-1].strip()
            slot = fn.split("--", 1)[0]
            if slot not in SLOTS or (job, fn) in seen:
                continue
            seen.add((job, fn))
            if PLACEHOLDER.search(tail_of(fn)):
                continue
            out.append({"job": job, "slot": slot, "filename": fn,
                        "url": FILES_BASE + urllib.parse.quote(fn)})
    return out


def targets() -> list[dict]:
    if LIVE:
        return live_targets()
    jobs = set(job_list())
    d = json.loads(DOCS.read_text())["documents"]
    out = []
    for job in sorted(jobs):
        for doc in d.get(job, []):
            if doc["slot"] in SLOTS and not doc["looks_empty"]:
                out.append({"job": job, "slot": doc["slot"], "url": doc["url"],
                            "filename": doc["filename"]})
    return out


# ---------------------------------------------------------------- fetch

def cmd_fetch(_a):
    ec.RAW = RAW  # fetch_one writes into ec.RAW
    ts = targets()
    RAW.mkdir(parents=True, exist_ok=True)
    state = read_state()
    print(f"{len(ts)} files across {len({t['job'] for t in ts})} jobs\n")
    tally = Counter()
    with cf.ThreadPoolExecutor(max_workers=ec.PARALLEL) as pool:
        futs = {pool.submit(ec.fetch_one, t): t for t in ts}
        for f in cf.as_completed(futs):
            k, st = f.result()
            t = futs[f]
            tally[st] += 1
            state.setdefault(k, {}).update(job=t["job"], slot=t["slot"],
                                           url=t["url"], filename=t["filename"],
                                           download=st)
    write_state(state)
    print("fetch:", dict(tally))


# ---------------------------------------------------------------- read

def is_404(src: Path) -> bool:
    head = src.read_bytes()[:2000].lower()
    return b"<html" in head and b"not found" in head


def render(src: Path, key: str) -> tuple[list[Path], int]:
    target = PNG / key
    target.mkdir(parents=True, exist_ok=True)
    if src.suffix.lower() in (".jpg", ".jpeg", ".png", ".gif"):
        from PIL import Image
        q = target / "p1.png"
        if not q.exists():
            with Image.open(src) as im:
                im.convert("RGB").save(q)
        return [q], 1
    import fitz
    d = fitz.open(src)
    n = len(d)
    idx = list(range(min(n, FIRST_PAGES)))
    if LAST_PAGE and n > FIRST_PAGES:
        idx.append(n - 1)
    out = []
    for i in idx:
        q = target / f"p{i + 1}.png"
        if not q.exists():
            d[i].get_pixmap(dpi=DPI).save(q)
        out.append(q)
    d.close()
    return out, n


def ask(pages):
    from google.genai import types
    model = os.environ.get("GEMINI_MODEL", "gemini-flash-lite-latest")
    parts = [types.Part.from_bytes(data=p.read_bytes(), mime_type="image/png")
             for p in pages]
    parts.append(types.Part.from_text(text=PROMPT))
    last = None
    for attempt in range(3):
        try:
            r = ec.client().models.generate_content(
                model=model, contents=parts,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0, max_output_tokens=4000))
            rec = json.loads(r.text)
            return rec if isinstance(rec, dict) else {}
        except json.JSONDecodeError as e:
            last = f"non-JSON: {e}"
        except Exception as e:
            last = str(e)
            if any(t in last for t in ("429", "RESOURCE_EXHAUSTED", "503", "500")):
                time.sleep(5 * (attempt + 1))
                continue
            break
    raise RuntimeError(last or "unknown failure")


def cmd_read(_a):
    state = read_state()
    if not state:
        sys.exit("nothing fetched — run: python3 extract_sanction.py fetch")
    PNG.mkdir(parents=True, exist_ok=True)
    seen, todo = {}, []
    for k, r in state.items():
        f = list(RAW.glob(f"{k}.*"))
        if not f or f[0].stat().st_size <= ec.MIN_BYTES:
            r["read"] = "no_file"
            continue
        if is_404(f[0]):
            r["read"] = "404_page"
            continue
        sha = hashlib.sha256(f[0].read_bytes()).hexdigest()[:16]
        r["sha"] = sha
        if sha in seen:
            r["read"] = "duplicate"
            r["duplicate_of"] = seen[sha]
            continue
        seen[sha] = k
        if not r.get("doc") or "error" in r["doc"]:
            todo.append(k)

    print(f"{len(todo)} to read, {len(state) - len(todo)} skipped\n")
    tally = Counter()
    for i, k in enumerate(todo, 1):
        r = state[k]
        try:
            pages, n = render(list(RAW.glob(f"{k}.*"))[0], k)
            got = ask(pages)
        except Exception as e:
            r["doc"] = {"error": str(e)[:200]}
            tally["error"] += 1
            print(f"  {i}/{len(todo)}  {r['job']} {r['slot']}  ERROR {str(e)[:60]}")
            continue
        r["doc"], r["pages_total"], r["pages_read"] = got, n, len(pages)
        r["read"] = "ok"
        st = "reason" if got.get("reason_stated") else "no reason"
        tally[st] += 1
        print(f"  {i}/{len(todo)}  {r['job']} {r['slot']}  "
              f"{str(got.get('document_type'))[:24]:<24} {n:>3}p  {st}")
        if i % 8 == 0:
            write_state(state)
    write_state(state)
    print("\nread:", dict(tally))
    cmd_report(None)


# ---------------------------------------------------------------- report

# A job's document list can hold files for several works (178 of 597 live
# jobs). Taking the first estimate and the first sanction then pairs figures
# from two different works. So: group the documents into works, pick the group
# that is this job's work, and read every field from that group only.
FILE_ID = re.compile(r"^WO-\d+--(\d+)")


def _norm(s) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())[:80]


def _sim(a, b) -> float:
    a, b = _norm(a), _norm(b)
    return difflib.SequenceMatcher(None, a, b).ratio() if a and b else 0.0


def _pow10(a, b) -> bool:
    """True when a and b differ by 10x, 100x or 1000x: a lakh/crore slip."""
    if not a or not b:
        return False
    ratio = max(a, b) / min(a, b)
    return any(abs(ratio / 10 ** k - 1) < 0.02 for k in (1, 2, 3))


def _near(a, b, tol=0.10) -> bool:
    return bool(a and b) and abs(a - b) <= tol * max(a, b)


def group_works(docs: list[dict]) -> list[list[dict]]:
    """Same file id (WO-1--41910358 / WO-2--41910358) or a similar work name
    means the same work."""
    parent = list(range(len(docs)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    ids = [(FILE_ID.match(d.get("filename") or "") or [None, None])[1] for d in docs]
    for i in range(len(docs)):
        for j in range(i):
            if (ids[i] and ids[i] == ids[j]) or _sim(
                    docs[i]["doc"].get("work_name"), docs[j]["doc"].get("work_name")) >= 0.6:
                parent[find(i)] = find(j)
    groups = defaultdict(list)
    for i, d in enumerate(docs):
        groups[find(i)].append(d)
    return list(groups.values())


def road_history_refs() -> dict[str, dict]:
    """Work name and sanctioned amount from the Road History sheet, per job."""
    if not ROADS.exists():
        return {}
    refs = defaultdict(lambda: {"names": set(), "amounts": set()})
    for road in json.loads(ROADS.read_text())["roads"]:
        for w in road["works"]:
            ref = refs[w["job_number"]]
            if w.get("work_name"):
                ref["names"].add(w["work_name"])
            if w.get("sanctioned"):
                ref["amounts"].add(int(w["sanctioned"]))
    return refs


def pick_work(groups, ref) -> tuple[list[dict] | None, str, str]:
    """Return (group, method, confidence)."""
    if len(groups) == 1:
        return groups[0], "only work in the document list", "high"
    names, amounts = ref.get("names", ()), ref.get("amounts", ())
    scored = sorted(((max((_sim(d["doc"].get("work_name"), n)
                           for d in g for n in names), default=0), i)
                     for i, g in enumerate(groups)), reverse=True)
    best, i = scored[0] if scored else (0, None)
    runner_up = scored[1][0] if len(scored) > 1 else 0
    if best >= 0.5 and best - runner_up >= 0.1:
        return (groups[i], "work name matches the Road History sheet",
                "high" if best >= 0.75 else "medium")
    hits = [g for g in groups
            if any(_near(d["doc"].get(f), a) for d in g for a in amounts
                   for f in ("sanctioned_amount", "estimate_amount"))]
    if len(hits) == 1:
        return hits[0], "amount matches the Road History sheet", "medium"
    return None, "several works in the document list; could not tell which", "none"


def check_amount(value, other, amounts, label, flags):
    """Drop a figure that is a lakh/crore slip away from the Road History
    sanction, or from the other figure on the same work when there is none."""
    if not value:
        return value
    if amounts:
        if any(_near(value, a) for a in amounts):
            return value
        if any(_pow10(value, a) for a in amounts):
            flags.append(f"{label}: off by a power of ten from the Road History sanction; dropped")
            return None
    elif _pow10(value, other):
        flags.append(f"{label}: off by a power of ten from the other figure; unresolved")
    return value


def cmd_report(_a):
    state = read_state()
    by_job = defaultdict(list)
    for r in state.values():
        by_job[r["job"]].append(r)
    refs = road_history_refs()

    rows = []
    for job in job_list():
        all_docs = [r for r in by_job.get(job, [])
                    if isinstance(r.get("doc"), dict) and "error" not in r["doc"]
                    and (r["doc"].get("remarks") or "") != "placeholder"]
        groups = group_works(all_docs)
        ref = refs.get(job, {})
        docs, method, confidence = pick_work(groups, ref) if groups else ([], None, None)
        docs = docs or []

        def first(field, prefer=None):
            order = sorted(docs, key=lambda r: r["slot"] != prefer)
            for r in order:
                v = r["doc"].get(field)
                if v not in (None, "", []):
                    return v
            return None
        reasons = [r for r in docs if r["doc"].get("reason_stated")]
        est, sanc = first("estimate_amount", "WO-1"), first("sanctioned_amount", "WO-2")
        flags = []
        amounts = ref.get("amounts", ())
        est2 = check_amount(est, sanc, amounts, "estimate", flags)
        sanc2 = check_amount(sanc, est, amounts, "sanction", flags)
        if _pow10(est2, sanc2) and not flags:
            flags.append("estimate and sanction differ by a power of ten; unresolved")
        rows.append({
            "job": job,
            "files": len(by_job.get(job, [])),
            "real_docs": len(all_docs),
            "works_in_list": len(groups),
            "work_name": first("work_name", "WO-2"),
            "method": method,
            "confidence": confidence,
            "amount_flags": flags,
            "doc_types": sorted({str(r["doc"].get("document_type")) for r in docs}),
            "reason_stated": bool(reasons),
            "reason_in": sorted({r["slot"] for r in reasons}),
            "reason_text": reasons[0]["doc"].get("reason_text") if reasons else None,
            "request_source": first("request_source", "WO-2"),
            "request_reference": first("request_reference", "WO-2"),
            "estimate_amount": est2,
            "sanctioned_amount": sanc2,
            "sanction_date": first("sanction_date", "WO-2"),
            "sanctioning_authority": first("sanctioning_authority", "WO-2"),
            "budget_head": first("budget_head", "WO-2"),
            "main_items": first("main_items", "WO-1"),
        })

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "sanction.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False))

    reads = Counter(r.get("read", "not read") for r in state.values())
    print("\nfiles:", dict(reads))
    have = [r for r in rows if r["real_docs"]]
    print(f"jobs with a readable WO-1/WO-2: {len(have)} of {len(rows)}")
    for f in ("reason_stated", "request_source", "estimate_amount",
              "sanctioned_amount", "sanction_date", "sanctioning_authority",
              "budget_head", "main_items"):
        print(f"  {f:<22} {sum(1 for r in have if r[f])}")
    print("\nwork picked by:", dict(Counter(r["method"] for r in have)))
    print("amount flags:", sum(1 for r in have if r["amount_flags"]))
    print(f"\nwrote {OUT / 'sanction.json'}")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n, f in [("fetch", cmd_fetch), ("read", cmd_read), ("report", cmd_report)]:
        p = sub.add_parser(n)
        p.add_argument("--live", action="store_true",
                       help="all works on the live map, not the pilot")
        p.set_defaults(fn=f)
    a = ap.parse_args()
    if a.live:
        use_live()
    a.fn(a)


if __name__ == "__main__":
    main()
