#!/usr/bin/env python3
"""
Find the tender for a work, by reading the work's own documents.

    python3 tender_link.py fetch     download WO-9 and WO-4 for the test set
    python3 tender_link.py text      free pass: grep the text layer
    python3 tender_link.py vision    read the scans with a model
    python3 tender_link.py deep      re-read unlinked jobs, 10 pages + last
    python3 tender_link.py report    coverage, and what is left for vision

WHY THESE TWO SLOTS
-------------------
`WORK_INDENT<n>` is the KPPP tender key. A tender number reads
`BBMP/2022-23/OW/WORK_INDENT50376`. It is printed inside two BBMP document
types, both at 19/19 coverage on the test set:

    WO-4   Schedule B / BoQ        confirmed by eye: wORK_INDENT50376
    WO-9   Tender notification     confirmed by eye: WORK_INDENT8194
    WO-6   Agreement               NOT confirmed — included because the
                                   standing rule says the indent comes from
                                   "the contract agreement or BoQ", and the
                                   agreements sampled were scans, so it was
                                   never actually checked. Absence of a text
                                   layer is not absence of the number.

The tender workbook cannot supply this join. Contractor name plus ward plus
date narrows 19 works to zero unique tenders, because `biddersJson` is only
40% populated and names one firm that may bid on dozens of tenders. Filenames
give it for 1 of 19. So it has to be read out of the documents.

ORDER OF WORK
-------------
The text layer is free and instant. Run it first and see what is left. Only
the scans need a model, and every hit is checked against the tender workbook
before it is believed — an indent that matches no known tender is not a link.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import json
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.append(str(Path(__file__).resolve().parents[1]))  # repo, for ped.config
from ped import config  # noqa: E402


def _path(var: str, default: Path) -> Path:
    """Run-path override, as in rh_pilot.py. Unset environment reproduces the
    original pilot run, so a scale run can never overwrite it."""
    import os
    v = os.environ.get(var)
    return Path(v).expanduser().resolve() if v else default


DOCS = _path("DOCS_OUT", ROOT.parent / "data" / "documents.json")
TENDERS = _path("TENDERS", config.DOWNLOADS_DIR / "tenders-filtered-2026-09-17.xlsx")
RAW = _path("TENDER_RAW", ROOT / "tender_raw")
OUT = _path("TENDER_OUT", ROOT / "tender_link")
STATE = OUT / "state.json"

SLOTS = ("WO-9", "WO-4", "WO-6")

# Same manners as the Road History run. accounts.bbmp.gov.in is a plain Apache
# box with no CDN — nothing is absorbing load, and it is paid for with public
# money. Three connections is under what one browser opens per host.
PARALLEL = 3
TIMEOUT = 120
RETRIES = 3
BACKOFF = 4
POLITE_DELAY = 0.4
UA = "ped-tender-link/1.0 (public expenditure research; contact: repo owner)"
STOP_CODES = {429, 503, 502, 403}
MIN_BYTES = 1000

# The hyphen and the line break both get in the way, so allow whitespace
# anywhere inside the token. Seen in the wild as "wORK_INDENT50376" and
# "WORK_INDENT\n9".
INDENT = re.compile(r"W\s*O\s*R\s*K\s*_?\s*I\s*N\s*D\s*E\s*N\s*T\s*(\d{1,6})", re.I)
TENDER_NO = re.compile(r"\b(?:BBMP|BWCC)\s*/\s*20\d\d-\d\d\s*/\s*[A-Z]{1,3}\s*/?\s*"
                       r"W\s*O\s*R\s*K\s*_?\s*I\s*N\s*D\s*E\s*N\s*T\s*(\d{1,6})", re.I)


# ---------------------------------------------------------------- inputs

def load_targets() -> list[dict]:
    d = json.loads(DOCS.read_text())
    out = []
    for job, docs in d["documents"].items():
        for doc in docs:
            if doc["slot"] in SLOTS and not doc["looks_empty"]:
                out.append({"job": job, "slot": doc["slot"], "url": doc["url"],
                            "filename": doc["filename"]})
    return out


def load_known_indents() -> dict[str, list[str]]:
    """Every indent the tender workbook knows, so a hit can be checked.

    An indent read off a page that matches no tender is not a link. It is a
    misread, or a tender outside this export. Either way, do not claim it.
    """
    import pandas as pd
    t = pd.read_excel(TENDERS, dtype=str, usecols=["tenderNumber", "title",
                                                   "estimatedValue", "publishedDate",
                                                   "status"])
    t["ind"] = t.tenderNumber.str.extract(r"WORK_INDENT\s*(\d+)", flags=re.I)[0]
    known = defaultdict(list)
    for r in t[t.ind.notna()].itertuples():
        known[r.ind].append({"tender_number": r.tenderNumber, "title": r.title,
                             "estimated_value": r.estimatedValue,
                             "published": str(r.publishedDate)[:10],
                             "status": r.status})
    return known


def key_of(t: dict) -> str:
    return f"{t['job']}__{t['slot']}__{hashlib.sha1(t['url'].encode()).hexdigest()[:8]}"


def read_state() -> dict:
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def write_state(s: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(s, indent=1))


# ---------------------------------------------------------------- fetch

def fetch_one(t: dict) -> tuple[str, str]:
    k = key_of(t)
    ext = t["filename"].rsplit(".", 1)[-1].lower()[:4] or "pdf"
    dest = RAW / f"{k}.{ext}"
    if dest.exists() and dest.stat().st_size > MIN_BYTES:
        return k, "cached"
    dest.parent.mkdir(parents=True, exist_ok=True)

    delay = BACKOFF
    for attempt in range(RETRIES):
        proc = subprocess.run(
            ["curl", "-ksL", "--max-time", str(TIMEOUT), "-A", UA,
             "-w", "%{http_code}", "-o", str(dest), t["url"]],
            capture_output=True, text=True)
        code = (proc.stdout or "").strip()[-3:]
        try:
            code = int(code)
        except ValueError:
            code = 0
        if code in STOP_CODES:
            return k, "blocked"
        if code == 200 and dest.exists() and dest.stat().st_size > MIN_BYTES:
            time.sleep(POLITE_DELAY)
            return k, "ok"
        if code == 404:
            return k, "missing"
        if attempt < RETRIES - 1:
            time.sleep(delay)
            delay *= 2
    return k, "failed"


def cmd_fetch(_a) -> None:
    targets = load_targets()
    RAW.mkdir(parents=True, exist_ok=True)
    state = read_state()
    print(f"{len(targets)} documents across {len({t['job'] for t in targets})} jobs, "
          f"{PARALLEL} at a time")
    print("ctrl-C is safe — finished files are skipped on the next run\n")

    tally, done, stop = Counter(), 0, False
    with cf.ThreadPoolExecutor(max_workers=PARALLEL) as pool:
        futs = {pool.submit(fetch_one, t): t for t in targets}
        try:
            for f in cf.as_completed(futs):
                k, status = f.result()
                t = futs[f]
                tally[status] += 1
                done += 1
                state.setdefault(k, {}).update(
                    job=t["job"], slot=t["slot"], url=t["url"],
                    filename=t["filename"], download=status)
                if status == "blocked" and not stop:
                    stop = True
                    print("\n!! server asked us to back off. stopping.")
                    print("!! wait a while, then run fetch again.")
                    for x in futs:
                        x.cancel()
                    break
                if done % 10 == 0:
                    print(f"  {done}/{len(targets)}", flush=True)
        except KeyboardInterrupt:
            print("\ninterrupted — progress saved")

    write_state(state)
    print("\nfetch:", dict(tally))
    print(f"files in {RAW}")


# ---------------------------------------------------------------- text pass

def sha_of(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def extract_text(p: Path) -> tuple[str, int]:
    import fitz
    if p.suffix.lower() not in (".pdf",):
        return "", 0
    try:
        d = fitz.open(p)
    except Exception:
        return "", -1
    txt = "".join(pg.get_text() for pg in d)
    n = len(d)
    d.close()
    return txt, n


def cmd_text(_a) -> None:
    state = read_state()
    if not state:
        sys.exit("nothing fetched yet — run: python3 tender_link.py fetch")
    known = load_known_indents()
    print(f"{len(known)} distinct indents known to the tender workbook\n")

    seen_sha: dict[str, str] = {}
    tally = Counter()
    for k, rec in state.items():
        hits = list(RAW.glob(f"{k}.*"))
        if not hits:
            rec["text"] = "no_file"
            continue
        p = hits[0]
        if p.stat().st_size <= MIN_BYTES:
            rec["text"] = "too_small"
            tally["too_small"] += 1
            continue
        sha = sha_of(p)
        rec["sha"] = sha
        if sha in seen_sha and seen_sha[sha] != k:
            rec["text"] = "duplicate"
            rec["duplicate_of"] = seen_sha[sha]
            tally["duplicate"] += 1
            continue
        seen_sha[sha] = k

        txt, pages = extract_text(p)
        rec["pages"] = pages
        rec["text_chars"] = len(txt)
        if pages == -1:
            rec["text"] = "corrupt"; tally["corrupt"] += 1; continue
        if "requested URL was not found" in txt or "Not Found" in txt[:2000]:
            rec["text"] = "404_page"; tally["404_page"] += 1; continue
        if len(txt) < 400:
            rec["text"] = "scanned"; tally["scanned"] += 1; continue

        tally["has_text"] += 1
        found = INDENT.findall(txt)
        # A tender number printed in full is stronger than a bare indent.
        full = TENDER_NO.findall(txt)
        cands = [c for c in dict.fromkeys(full + found) if c in known]
        rec["indents_seen"] = sorted(set(found))[:8]
        rec["indents_known"] = cands
        rec["text"] = "read"
        if cands:
            tally["indent_found"] += 1

    write_state(state)
    print("text pass:", dict(tally))
    cmd_report(None)


# ---------------------------------------------------------------- vision

# The scans. Rendering every page of a 74-page tender document would be
# wasteful: the tender number sits on the cover and in the page header, not
# buried in the schedule of rates. Read the first few pages and stop.
VISION_PAGES = 3
VISION_DPI = 150
PNG = _path("TENDER_PNG", ROOT / "tender_png")

VISION_PROMPT = """You are reading a scanned BBMP tender or contract document.

Return ONLY a JSON object. No prose, no markdown fence.

{
  "document_type": "Tender Notification | Schedule B / BoQ | Agreement | other",
  "tender_number": "the full tender number exactly as printed, or null",
  "work_indent": "just the digits after WORK_INDENT, or null",
  "tender_notification_number": "a BBMP internal number like EE/BD/Tend-09/2022-23, or null",
  "job_number": "e.g. 131-21-000003, or null",
  "work_name": "the name of the work as printed, or null",
  "agreement_value": integer rupees or null,
  "agreement_date": "YYYY-MM-DD or null",
  "contractor_name": "string or null"
}

WHAT YOU ARE LOOKING FOR, and how to tell them apart:

* `tender_number` is the e-procurement key. It looks like
  BBMP/2022-23/OW/WORK_INDENT50376 or BWCC/2025-26/OW/WORK_INDENT9.
  Put the digits after WORK_INDENT into `work_indent` as well.
  The letters may be broken by spaces or line breaks in a scan. Join them.

* `tender_notification_number` is a DIFFERENT, BBMP-internal number, like
  EE(GRN)/TN/GL-10-01/2022-23 or BBMP/EE/BD/Tend-09/2022-23. It does NOT
  contain WORK_INDENT. Never put it in `tender_number`, and never invent a
  WORK_INDENT from it.

* If you see no WORK_INDENT anywhere, set both `tender_number` and
  `work_indent` to null. Do not guess a number from a date, a page number,
  an estimate, a ward number or a job number.

Amounts are plain integers in rupees: 4000000, not "40,00,000".
Dates printed as DD/MM/YYYY become YYYY-MM-DD.
Use null for anything not printed."""


def load_key() -> str:
    """Prefer pilot/.env.docs, fall back to the environment."""
    env = ROOT / ".env.docs"
    if env.exists():
        for line in env.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                if k.strip() in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
                    v = v.strip().strip("'\"")
                    if v:
                        print("key: .env.docs")
                        return v
    import os
    k = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not k:
        sys.exit("No key. Put one in pilot/.env.docs as GEMINI_API_KEY=...")
    print("key: environment")
    return k


_client = None


def client():
    global _client
    if _client is None:
        from google import genai
        _client = genai.Client(api_key=load_key())
    return _client


def render_pages(src: Path, key: str) -> list[Path]:
    target = PNG / key
    target.mkdir(parents=True, exist_ok=True)
    done = sorted(target.glob("p*.png"), key=lambda p: int(p.stem[1:]))
    if done:
        return done
    if src.suffix.lower() in (".jpg", ".jpeg", ".png", ".gif"):
        from PIL import Image
        with Image.open(src) as im:
            im.convert("RGB").save(target / "p1.png")
        return [target / "p1.png"]
    import fitz
    d = fitz.open(src)
    out = []
    for i in range(min(len(d), VISION_PAGES)):
        q = target / f"p{i + 1}.png"
        d[i].get_pixmap(dpi=VISION_DPI).save(q)
        out.append(q)
    d.close()
    return out


def ask(pages: list[Path]) -> dict:
    import os
    from google.genai import types
    model = os.environ.get("GEMINI_MODEL", "gemini-flash-lite-latest")
    parts = [types.Part.from_bytes(data=p.read_bytes(), mime_type="image/png")
             for p in pages]
    parts.append(types.Part.from_text(text=VISION_PROMPT))
    # Without a timeout one hung request stalls the whole run silently. The
    # first attempt of this pass did exactly that: 0% CPU for an hour.
    cfg = dict(response_mime_type="application/json",
               temperature=0, max_output_tokens=2000)
    try:
        cfg["http_options"] = types.HttpOptions(timeout=180_000)
    except AttributeError:
        pass                      # older SDK: no per-request timeout to set

    last = None
    for attempt in range(3):
        try:
            r = client().models.generate_content(
                model=model, contents=parts,
                config=types.GenerateContentConfig(**cfg))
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


def cmd_vision(_a) -> None:
    state = read_state()
    if not state:
        sys.exit("nothing fetched — run: python3 tender_link.py fetch")
    known = load_known_indents()
    PNG.mkdir(parents=True, exist_ok=True)

    todo = [k for k, r in state.items()
            if r.get("text") in ("scanned", "read")
            and not r.get("vision")
            and not r.get("indents_known")]
    print(f"{len(todo)} documents to read\n")

    tally = Counter()
    for i, k in enumerate(todo, 1):
        rec = state[k]
        files = list(RAW.glob(f"{k}.*"))
        if not files:
            rec["vision"] = {"error": "no file"}
            continue
        try:
            pages = render_pages(files[0], k)
            got = ask(pages)
        except Exception as e:
            rec["vision"] = {"error": str(e)[:200]}
            tally["error"] += 1
            print(f"  {i}/{len(todo)}  {rec['job']} {rec['slot']}  ERROR {str(e)[:50]}")
            continue

        ind = str(got.get("work_indent") or "").strip() or None
        if not ind and got.get("tender_number"):
            m = INDENT.search(str(got["tender_number"]))
            ind = m.group(1) if m else None
        # The guard: a number that matches no tender in the workbook is a
        # misread, not a link. Record it, never promote it.
        rec["vision"] = got
        rec["vision_indent"] = ind
        rec["indents_known"] = [ind] if ind and ind in known else []
        if rec["indents_known"]:
            tally["linked"] += 1
        elif ind:
            tally["indent_unknown"] += 1
        else:
            tally["no_indent"] += 1

        tag = ("-> " + known[ind][0]["tender_number"][:38]) if rec["indents_known"] \
            else (f"indent {ind} NOT in workbook" if ind else "no indent printed")
        print(f"  {i}/{len(todo)}  {rec['job']} {rec['slot']:<5} {tag}")
        if i % 10 == 0:
            write_state(state)

    write_state(state)
    print("\nvision:", dict(tally))
    cmd_report(None)


# ---------------------------------------------------------------- deep pass

# The first pass read 3 pages and linked 2 of 19. That cap was the main
# suspect, not the documents: one Agreement DID print an indent, so the
# others may print it on a page never looked at. This pass reads the first
# ten pages plus the LAST page, where signature and reference blocks sit.
DEEP_FIRST = 10
DEEP_PNG = _path("TENDER_PNG_DEEP", ROOT / "tender_png_deep")


def render_deep(src: Path, key: str) -> list[Path]:
    target = DEEP_PNG / key
    target.mkdir(parents=True, exist_ok=True)
    done = sorted(target.glob("p*.png"), key=lambda p: int(p.stem[1:]))
    if done:
        return done
    if src.suffix.lower() in (".jpg", ".jpeg", ".png", ".gif"):
        from PIL import Image
        with Image.open(src) as im:
            im.convert("RGB").save(target / "p1.png")
        return [target / "p1.png"]
    import fitz
    d = fitz.open(src)
    n = len(d)
    want = list(range(min(n, DEEP_FIRST)))
    if n - 1 not in want:
        want.append(n - 1)          # the last page, wherever it is
    out = []
    for i in want:
        q = target / f"p{i + 1}.png"
        d[i].get_pixmap(dpi=VISION_DPI).save(q)
        out.append(q)
    d.close()
    return out


def cmd_deep(_a) -> None:
    state = read_state()
    known = load_known_indents()
    DEEP_PNG.mkdir(parents=True, exist_ok=True)

    linked_jobs = {r["job"] for r in state.values() if r.get("indents_known")}
    todo = [k for k, r in state.items()
            if r["job"] not in linked_jobs
            and r.get("text") in ("scanned", "read")
            and not r.get("deep")]
    jobs = {state[k]["job"] for k in todo}
    print(f"{len(todo)} documents across {len(jobs)} unlinked jobs")
    print(f"reading first {DEEP_FIRST} pages plus the last page\n")

    tally = Counter()
    for i, k in enumerate(todo, 1):
        rec = state[k]
        files = list(RAW.glob(f"{k}.*"))
        if not files:
            rec["deep"] = {"error": "no file"}
            continue
        try:
            pages = render_deep(files[0], k)
            got = ask(pages)
        except Exception as e:
            rec["deep"] = {"error": str(e)[:200]}
            tally["error"] += 1
            print(f"  {i}/{len(todo)}  {rec['job']} {rec['slot']}  ERROR {str(e)[:46]}")
            continue

        ind = str(got.get("work_indent") or "").strip() or None
        if not ind and got.get("tender_number"):
            m = INDENT.search(str(got["tender_number"]))
            ind = m.group(1) if m else None
        rec["deep"] = got
        rec["deep_pages"] = len(pages)
        rec["deep_indent"] = ind
        if ind and ind in known:
            rec["indents_known"] = [ind]
            rec["link_source"] = "deep"
            tally["linked"] += 1
        elif ind:
            tally["indent_unknown"] += 1
        else:
            tally["no_indent"] += 1

        tag = ("-> " + known[ind][0]["tender_number"][:38]) if (ind and ind in known) \
            else (f"indent {ind} NOT in workbook" if ind else "no indent")
        print(f"  {i}/{len(todo)}  {rec['job']} {rec['slot']:<5} {len(pages):>2}pp  {tag}")
        if i % 10 == 0:
            write_state(state)

    write_state(state)
    print("\ndeep:", dict(tally))
    cmd_report(None)


# ---------------------------------------------------------------- report

def cmd_report(_a) -> None:
    state = read_state()
    if not state:
        sys.exit("no state yet")
    known = load_known_indents()

    by_job: dict[str, dict] = defaultdict(lambda: {"docs": 0, "read": 0,
                                                   "scanned": 0, "indents": set()})
    for rec in state.values():
        j = by_job[rec["job"]]
        j["docs"] += 1
        if rec.get("text") == "read":
            j["read"] += 1
        if rec.get("text") == "scanned":
            j["scanned"] += 1
        for c in rec.get("indents_known") or []:
            j["indents"].add(c)

    print("\n" + "=" * 74)
    print("TENDER LINK — WO-9 and WO-4, text layer only")
    print("=" * 74)
    print(f"{'job':<16}{'docs':>5}{'text':>6}{'scan':>6}  indent -> tender")
    linked = 0
    for job in sorted(by_job):
        j = by_job[job]
        inds = sorted(j["indents"])
        if inds:
            linked += 1
        label = ""
        if len(inds) == 1:
            t = known[inds[0]][0]
            label = f"{inds[0]} -> {t['tender_number'][:34]}"
        elif len(inds) > 1:
            label = "AMBIGUOUS: " + ", ".join(inds[:4])
        print(f"{job:<16}{j['docs']:>5}{j['read']:>6}{j['scanned']:>6}  {label}")

    n = len(by_job)
    print("-" * 74)
    print(f"{linked} of {n} jobs linked from the text layer "
          f"({100 * linked / n:.0f}%)")
    left = [j for j, v in by_job.items() if not v["indents"] and v["scanned"]]
    print(f"{len(left)} jobs have only scans left — those need a vision pass")

    out = {}
    for job, v in by_job.items():
        inds = sorted(v["indents"])
        if len(inds) != 1:
            continue
        out[job] = {"indent": inds[0], "method": "text_layer_of_WO4_WO9",
                    "confidence": "high", "tenders": known[inds[0]]}
    (OUT / "links.json").write_text(json.dumps(out, indent=1))
    print(f"\nwrote {OUT / 'links.json'} — {len(out)} unambiguous links")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in [("fetch", cmd_fetch), ("text", cmd_text),
                     ("vision", cmd_vision), ("deep", cmd_deep),
                     ("report", cmd_report)]:
        sub.add_parser(name).set_defaults(fn=fn)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
