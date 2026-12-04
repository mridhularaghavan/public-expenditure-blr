#!/usr/bin/env python3
"""
Read the Completion Certificates, and ask one question: did it cost more or less?

    python3 extract_cc.py fetch     download the WB-CC documents
    python3 extract_cc.py read      read them with a model
    python3 extract_cc.py report    excess or saving, per work

WHY THIS DOCUMENT
-----------------
Three money figures already exist for each work:

    sanctioned      from the Road History sheet    what was approved
    agreed          from the Agreement             what the contractor bid
    paid            from the bills                 what left the treasury

The Completion Certificate is the fourth, and the only one written AFTER the
work finished. Where it states a final cost, that is the closing figure, and
the gap against the sanction is the overrun or the saving.

HOW A FIGURE IS ACCEPTED
------------------------
Same discipline as the contract layer. A model reads a scan, then arithmetic
decides. Nothing is believed because the model sounded sure.

  * A stated excess or saving must agree with the difference between the
    final cost and the sanctioned amount. If the document states a saving of
    5 lakh, then sanctioned minus final should be about 5 lakh. Where they
    disagree, the figure is marked `inconsistent` and is not used.
  * A final cost outside 0.4 to 1.6 of the sanctioned amount is rejected.
    Outside that band it is almost always a different work's number, or a
    misread of a scanned table.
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
import sys  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[0]))  # repo, for ped
from ped import models  # noqa: E402

ROOT = Path(__file__).resolve().parent


def _path(var: str, default: Path) -> Path:
    """Run-path override, as in rh_pilot.py. Unset environment reproduces the
    original pilot run, so a scale run can never overwrite it."""
    import os
    v = os.environ.get(var)
    return Path(v).expanduser().resolve() if v else default


DOCS = _path("DOCS_OUT", ROOT.parent / "data" / "documents.json")
CONTRACTS = _path("CONTRACTS_OUT", ROOT.parent / "data" / "contracts.json")
RAW = _path("CC_RAW", ROOT / "cc_raw")
PNG = _path("CC_PNG", ROOT / "cc_png")
OUT = _path("CC_OUT", ROOT / "cc")
STATE = OUT / "state.json"

SLOT = "WB-CC"
PARALLEL = 3
TIMEOUT = 120
RETRIES = 3
POLITE_DELAY = 0.4
UA = "ped-completion-cert/1.0 (public expenditure research; contact: repo owner)"
STOP_CODES = {429, 503, 502, 403}
MIN_BYTES = 1000
PAGES = 4
DPI = 150

# A final cost outside this band is a misread or another work's figure.
FINAL_MIN, FINAL_MAX = 0.40, 1.60
# The stated excess or saving must agree with sanctioned minus final, to
# within this fraction of the sanction.
AGREE_TOL = 0.02


PROMPT = """You are reading a BBMP Completion Certificate or Completion Report
for a road work. It is a scan.

Return ONLY a JSON object. No prose, no markdown fence.

{
  "document_type": "Completion Certificate | Completion Report | other",
  "job_number": "e.g. 131-21-000003, or null",
  "work_name": "string or null",
  "contractor_name": "string or null",
  "work_order_no": "string or null",
  "completion_date": "YYYY-MM-DD or null",
  "commencement_date": "YYYY-MM-DD or null",
  "sanctioned_amount": integer rupees or null,
  "agreement_amount": integer rupees or null,
  "final_cost": integer rupees or null,
  "excess_amount": integer rupees or null,
  "savings_amount": integer rupees or null,
  "excess_or_saving_text": "the sentence that states excess or saving, copied exactly, or null",
  "quality_certified": true/false/null,
  "remarks": "string or null"
}

WHAT TO LOOK FOR

* The certificate usually names several amounts in a small table or in the
  body text. Read them apart carefully:
    - `sanctioned_amount` is the approved or estimate figure.
    - `agreement_amount` is the contract or tendered figure.
    - `final_cost` is what the work actually came to. It may be called
      "actual cost", "final bill amount", "expenditure incurred" or
      "total cost of work".
* Excess and saving. Many certificates state one of these outright, in
  English or in Kannada:
    - excess, over-run, "in excess of the estimate"
    - saving, savings, "less than the estimate", "within the sanctioned
      amount", ಉಳಿತಾಯ (saving), ಹೆಚ್ಚುವರಿ (excess)
  Put the rupee figure in `excess_amount` or `savings_amount`, whichever it
  states. Put the exact sentence in `excess_or_saving_text`.
  If it states neither, set both to null. DO NOT calculate one yourself.

* Amounts are plain integers in rupees: 4000000, not "40,00,000" or "40 lakh".
* Dates printed as DD/MM/YYYY become YYYY-MM-DD.
* Use null for anything not printed. Never guess a value.

If the page is not a completion certificate or report, set document_type to
"other" and leave the amounts null."""


def load_key() -> str:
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


def read_state() -> dict:
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def write_state(s) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(s, indent=1))


def targets() -> list[dict]:
    d = json.loads(DOCS.read_text())
    out = []
    for job, docs in d["documents"].items():
        for doc in docs:
            if doc["slot"] == SLOT and not doc["looks_empty"]:
                out.append({"job": job, "url": doc["url"],
                            "filename": doc["filename"]})
    return out


def key_of(t) -> str:
    return f"{t['job']}__{hashlib.sha1(t['url'].encode()).hexdigest()[:8]}"


# ---------------------------------------------------------------- fetch

def fetch_one(t):
    k = key_of(t)
    ext = t["filename"].rsplit(".", 1)[-1].lower()[:4] or "pdf"
    dest = RAW / f"{k}.{ext}"
    if dest.exists() and dest.stat().st_size > MIN_BYTES:
        return k, "cached"
    dest.parent.mkdir(parents=True, exist_ok=True)
    delay = 4
    for attempt in range(RETRIES):
        p = subprocess.run(["curl", "-ksL", "--max-time", str(TIMEOUT), "-A", UA,
                            "-w", "%{http_code}", "-o", str(dest), t["url"]],
                           capture_output=True, text=True)
        code = (p.stdout or "").strip()[-3:]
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


def cmd_fetch(_a):
    ts = targets()
    RAW.mkdir(parents=True, exist_ok=True)
    state = read_state()
    print(f"{len(ts)} completion certificates across "
          f"{len({t['job'] for t in ts})} jobs\n")
    tally = Counter()
    with cf.ThreadPoolExecutor(max_workers=PARALLEL) as pool:
        futs = {pool.submit(fetch_one, t): t for t in ts}
        for f in cf.as_completed(futs):
            k, st = f.result()
            t = futs[f]
            tally[st] += 1
            state.setdefault(k, {}).update(job=t["job"], url=t["url"],
                                           filename=t["filename"], download=st)
    write_state(state)
    print("fetch:", dict(tally))


# ---------------------------------------------------------------- read

def render(src: Path, key: str) -> list[Path]:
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
    for i in range(min(len(d), PAGES)):
        q = target / f"p{i + 1}.png"
        d[i].get_pixmap(dpi=DPI).save(q)
        out.append(q)
    d.close()
    return out


def ask(pages):
    import os
    from google.genai import types
    model = models.model()
    parts = [types.Part.from_bytes(data=p.read_bytes(), mime_type="image/png")
             for p in pages]
    parts.append(types.Part.from_text(text=PROMPT))
    last = None
    for attempt in range(3):
        try:
            r = client().models.generate_content(
                model=model, contents=parts,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0, max_output_tokens=2000))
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
        sys.exit("nothing fetched — run: python3 extract_cc.py fetch")
    PNG.mkdir(parents=True, exist_ok=True)
    seen = {}
    todo = []
    for k, r in state.items():
        f = list(RAW.glob(f"{k}.*"))
        if not f or f[0].stat().st_size <= MIN_BYTES:
            r["read"] = "no_file"
            continue
        sha = hashlib.sha256(f[0].read_bytes()).hexdigest()[:16]
        r["sha"] = sha
        if sha in seen:
            r["read"] = "duplicate"
            r["duplicate_of"] = seen[sha]
            continue
        seen[sha] = k
        if not r.get("cc"):
            todo.append(k)

    print(f"{len(todo)} to read, {len(state) - len(todo)} skipped\n")
    tally = Counter()
    for i, k in enumerate(todo, 1):
        r = state[k]
        try:
            got = ask(render(list(RAW.glob(f"{k}.*"))[0], k))
        except Exception as e:
            r["cc"] = {"error": str(e)[:200]}
            tally["error"] += 1
            print(f"  {i}/{len(todo)}  {r['job']}  ERROR {str(e)[:44]}")
            continue
        r["cc"] = got
        st = "excess" if got.get("excess_amount") else \
             "saving" if got.get("savings_amount") else \
             "final_only" if got.get("final_cost") else "no_money"
        tally[st] += 1
        print(f"  {i}/{len(todo)}  {r['job']}  {str(got.get('document_type'))[:22]:<22} {st}")
        if i % 8 == 0:
            write_state(state)
    write_state(state)
    print("\nread:", dict(tally))
    cmd_report(None)


# ---------------------------------------------------------------- report

def cmd_report(_a):
    state = read_state()
    contracts = json.loads(CONTRACTS.read_text())["contracts"] \
        if CONTRACTS.exists() else {}

    # A job can carry several WB-CC files — a package-level PMC certificate
    # bundled with 5-9 other works, a part bill, the job's own certificate.
    # Taking the first non-null value per FIELD (the old approach) stitches
    # together numbers from different documents, e.g. a package's small
    # final_cost against this job's own much larger sanctioned_amount. Score
    # each document instead and use ONE document's numbers together.
    by_job = defaultdict(list)
    for r in state.values():
        cc = r.get("cc")
        if not isinstance(cc, dict) or "error" in cc:
            continue
        by_job[r["job"]].append((cc, r.get("filename") or ""))

    def filename_matches(job, filename):
        # BBMP filenames often carry the job number stripped of leading
        # zeros, e.g. job 054-23-000004 as "54-23-04". A weak but useful
        # tiebreaker when nothing inside the document self-identifies it.
        ward, fy, serial = job.split("-")
        ward = re.sub(r"\D", "", ward)    # some job numbers carry a letter: o017-23-000001
        if not ward or not serial.isdigit():
            return False
        pat = rf"{int(ward)}[-_ ]?{fy}[-_ ]?0*{int(serial)}\b"
        return re.search(pat, filename, re.IGNORECASE) is not None

    def score(job, cc, filename):
        s = 0
        if cc.get("job_number") == job:
            s += 100
        if filename_matches(job, filename):
            s += 50
        dt = (cc.get("document_type") or "").lower()
        if "certificate" in dt or "report" in dt:
            s += 10
        final, sanc = cc.get("final_cost"), cc.get("sanctioned_amount")
        if final and sanc:
            ratio = final / sanc
            if FINAL_MIN <= ratio <= FINAL_MAX:
                s += 20
                stated = cc.get("excess_amount") or cc.get("savings_amount")
                if stated:
                    gap = sanc - final
                    want = gap if cc.get("savings_amount") else -gap
                    if abs(want - stated) <= AGREE_TOL * sanc:
                        s += 20
        # A final_cost with no sanctioned_amount alongside it cannot be
        # checked, and is often a package-level figure from an unrelated
        # work sharing this job's WB-CC slot — no bonus, so a document
        # that states nothing verifiable never outranks one that does.
        return s

    per = {}
    for job, docs in by_job.items():
        best = max(docs, key=lambda d: score(job, d[0], d[1]))[0]
        p = {}
        for f in ("final_cost", "excess_amount", "savings_amount",
                  "completion_date", "excess_or_saving_text", "sanctioned_amount",
                  "agreement_amount", "quality_certified"):
            if best.get(f) not in (None, "", []):
                p[f] = best[f]
        per[job] = p

    rows, tally = [], Counter()
    for job in sorted(per):
        p = per[job]
        c = contracts.get(job, {})
        sanc = c.get("sanctioned") or p.get("sanctioned_amount")
        final = p.get("final_cost")
        verdict, note = "not stated", ""

        if final and sanc:
            ratio = final / sanc
            if not (FINAL_MIN <= ratio <= FINAL_MAX):
                verdict, note = "rejected", f"final is {ratio:.2f}x sanction — misread"
                final = None
            else:
                verdict = "overran" if final > sanc else "under sanction"

        stated = p.get("excess_amount") or p.get("savings_amount")
        if stated and final and sanc:
            # The independent check: a stated saving must equal
            # sanctioned minus final, near enough.
            gap = sanc - final
            want = gap if p.get("savings_amount") else -gap
            if abs(want - stated) > AGREE_TOL * sanc:
                note = (note + "; " if note else "") + \
                       "stated figure does not match sanctioned minus final"
                verdict += " (inconsistent)"

        tally[verdict.split(" (")[0]] += 1
        rows.append({"job": job, "sanctioned": sanc, "agreed": c.get("contract_value"),
                     "final_cost": final, "paid_net": c.get("paid_net"),
                     "excess": p.get("excess_amount"),
                     "saving": p.get("savings_amount"),
                     "completion_date": p.get("completion_date"),
                     "statement": p.get("excess_or_saving_text"),
                     "verdict": verdict, "note": note})

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "completion.json").write_text(json.dumps(
        {"counts": dict(tally), "works": rows}, indent=2))

    print("\n" + "=" * 84)
    print("COMPLETION CERTIFICATES — did it cost more, or less?")
    print("=" * 84)
    print(f"{'job':<16}{'sanctioned':>13}{'agreed':>13}{'final':>13}"
          f"{'vs sanction':>13}  verdict")
    for r in rows:
        v = ""
        if r["final_cost"] and r["sanctioned"]:
            d = 100 * (r["final_cost"] / r["sanctioned"] - 1)
            v = f"{d:+.1f}%"
        print(f"{r['job']:<16}{r['sanctioned'] or 0:>13,}"
              f"{r['agreed'] or 0:>13,.0f}{r['final_cost'] or 0:>13,.0f}"
              f"{v:>13}  {r['verdict']}")
        if r["note"]:
            print(f"{'':16}   ! {r['note']}")
    print("-" * 84)
    print(dict(tally))
    print(f"\nwrote {OUT / 'completion.json'}")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n, f in [("fetch", cmd_fetch), ("read", cmd_read), ("report", cmd_report)]:
        sub.add_parser(n).set_defaults(fn=f)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
