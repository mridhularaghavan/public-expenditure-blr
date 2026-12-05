"""FINISHED RUN (Oct 2026). Kept as a record of how the work-order register was read.
Not on ped.extract: it retries and counts tokens its own way. A new read
of these documents should be a run script on ped.extract.gemini.ask_json.

50-job vision pilot: official work-order number from WO-7 (Work Order) and WO-6 (Agreement).

    python3 wo_pilot.py fetch     pick 50 jobs, download their WO-6 / WO-7
    python3 wo_pilot.py vision    read first pages with Gemini, log tokens
    python3 wo_pilot.py report    yield, checks, cost
"""
import os
import hashlib, json, re, subprocess, sys, time
from collections import Counter
from pathlib import Path
from urllib.parse import quote
import pandas as pd

# Code lives in the repo; caches and CSVs live outside it (disk, and *.csv is gitignored).
sys.path.append(str(Path(__file__).resolve().parents[2]))  # repo, for ped.config
from ped import config  # noqa: E402
from ped import models  # noqa: E402
HERE = Path(os.environ.get("WO_OUT", config.DATA_DIR / "out/wo_register"))
CODE = Path(__file__).resolve().parent
RAW = HERE / "pilot_raw"; PNG = HERE / "pilot_png"; STATE = HERE / "pilot_state.json"
N_JOBS, SEED = 50, 20261019
PAGES, DPI = 2, 150
UA = "ped-tender-link/1.0 (public expenditure research; contact: repo owner)"
MODEL = models.FLASH_LITE
# Assumed list price, USD per million tokens. Check against the Gemini bill.
PRICE_IN, PRICE_OUT = 0.10, 0.40

sys.path.insert(0, str(CODE.parent))


def load(): return json.loads(STATE.read_text()) if STATE.exists() else {}
def save(s): STATE.write_text(json.dumps(s, indent=1))


def cmd_fetch():
    t = pd.read_csv(HERE / "targets.csv")
    t = t[t.slot.isin(["WO-6", "WO-7"]) & ~t["empty"]]
    jobs = sorted(t.job.unique())
    pick = pd.Series(jobs).sample(N_JOBS, random_state=SEED).tolist()
    t = t[t.job.isin(pick)]
    RAW.mkdir(exist_ok=True)
    s = load(); s.setdefault("_jobs", pick)
    for r in t.to_dict("records"):
        k = f"{r['job']}__{r['slot']}__{hashlib.sha1(r['url'].encode()).hexdigest()[:8]}"
        if s.get(k, {}).get("download") == "ok":
            continue
        dest = RAW / f"{k}.bin"
        p = subprocess.run(["curl", "-ksL", "--max-time", "120", "-A", UA, "-w", "%{http_code}",
                            "-o", str(dest), quote(r["url"], safe=":/")], capture_output=True, text=True)
        code = (p.stdout or "")[-3:]
        ok = code == "200" and dest.exists() and dest.stat().st_size > 1000
        s[k] = dict(job=r["job"], slot=r["slot"], filename=r["filename"], download="ok" if ok else f"fail_{code}")
        if ok:
            b = dest.read_bytes(); s[k]["sha"] = hashlib.sha256(b).hexdigest()[:16]; s[k]["bytes"] = len(b)
        time.sleep(1.0)  # one connection, slow: the text pass is using the server too
    save(s)
    docs = [v for k, v in s.items() if not k.startswith("_")]
    print(len(pick), "jobs;", Counter((d["slot"], d["download"]) for d in docs))


PROMPT = """You are reading a scanned BBMP (Bengaluru) Work Order or Agreement.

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


def render(src: Path, key: str):
    out = PNG / key; out.mkdir(parents=True, exist_ok=True)
    have = sorted(out.glob("p*.png"))
    if have: return have
    b = src.read_bytes()
    if b[:4] != b"%PDF":
        from PIL import Image
        with Image.open(src) as im: im.convert("RGB").save(out / "p1.png")
        return [out / "p1.png"]
    import fitz
    d = fitz.open(src)
    for i in range(min(len(d), PAGES)):
        d[i].get_pixmap(dpi=DPI).save(out / f"p{i + 1}.png")
    d.close()
    return sorted(out.glob("p*.png"))


def cmd_vision():
    import tender_link as tl
    from google.genai import types
    s = load(); seen = {}
    for k, v in s.items():
        if k.startswith("_") or v.get("download") != "ok" or "vision" in v:
            if not k.startswith("_") and v.get("sha"): seen.setdefault(v["sha"], k)
            continue
        if v["sha"] in seen:
            v["duplicate_of"] = seen[v["sha"]]; continue
        seen[v["sha"]] = k
        try:
            pages = render(RAW / f"{k}.bin", k)
        except Exception as e:
            v["vision_error"] = f"render: {e}"; continue
        parts = [types.Part.from_bytes(data=p.read_bytes(), mime_type="image/png") for p in pages]
        parts.append(types.Part.from_text(text=PROMPT))
        for attempt in range(3):
            try:
                r = tl.client().models.generate_content(
                    model=MODEL, contents=parts,
                    config=types.GenerateContentConfig(response_mime_type="application/json",
                                                       temperature=0, max_output_tokens=2000))
                u = r.usage_metadata
                v["tokens_in"] = u.prompt_token_count or 0
                v["tokens_out"] = (u.candidates_token_count or 0) + (getattr(u, "thoughts_token_count", 0) or 0)
                v["pages_read"] = len(pages)
                v["vision"] = json.loads(r.text)
                break
            except Exception as e:
                v["vision_error"] = str(e)[:300]; time.sleep(5 * (attempt + 1))
        save(s)
        print(k, (v.get("vision") or {}).get("work_order_number"), flush=True)
    save(s)


YEAR = re.compile(r"(20\d\d)\s*[-–]\s*(\d{2,4})")


def cmd_report():
    s = load(); jobs = s["_jobs"]
    docs = {k: v for k, v in s.items() if not k.startswith("_")}
    read = {k: v for k, v in docs.items() if "vision" in v}
    print("docs:", Counter(v["slot"] for v in docs.values()), "| read:", Counter(v["slot"] for v in read.values()),
          "| duplicates:", sum("duplicate_of" in v for v in docs.values()),
          "| errors:", sum("vision_error" in v and "vision" not in v for v in docs.values()))
    rows = []
    for k, v in read.items():
        x = v["vision"] if isinstance(v["vision"], dict) else {}
        won = (x.get("work_order_number") or "").strip() or None
        y = YEAR.search(won or "")
        jn = (x.get("job_number") or "").replace(" ", "")
        rows.append(dict(job=v["job"], slot=v["slot"], filename=v["filename"], wo_number=won,
                         wo_date=x.get("work_order_date"), office=x.get("issuing_office"),
                         wo_fy=f"{y.group(1)}-{y.group(2)[-2:]}" if y else None,
                         job_on_page=jn or None, job_matches=(jn == v["job"]) if jn else None,
                         agreement_number=x.get("agreement_number"), tender_number=x.get("tender_number"),
                         notification=x.get("tender_notification_number"),
                         approved_amount=x.get("tender_approved_amount"),
                         tokens_in=v.get("tokens_in", 0), tokens_out=v.get("tokens_out", 0)))
    d = pd.DataFrame(rows); d.to_csv(HERE / "pilot_results.csv", index=False)
    has = d[d.wo_number.notna()]
    print(f"\njobs in pilot: {len(jobs)}")
    for slot in ["WO-7", "WO-6"]:
        ds = d[d.slot == slot]
        print(f"{slot}: {ds.job.nunique()} jobs read, {ds[ds.wo_number.notna()].job.nunique()} with a WO number")
    print(f"ANY slot: {has.job.nunique()} / {len(jobs)} jobs have a WO number")
    full = has[has.office.notna() & has.wo_fy.notna()]
    print(f"  with office AND year: {full.job.nunique()}")
    print(f"  job number on page matches: {(d.job_matches == True).sum()}, mismatches: {(d.job_matches == False).sum()}")
    conf = has.groupby("job").wo_number.agg(lambda x: x.str.replace(r'\s', '', regex=True).str.upper().nunique())
    print(f"  jobs with >1 different WO number: {(conf > 1).sum()}")
    print(f"  WORK_INDENT seen: {d.tender_number.notna().sum()} docs; notification no.: {d.notification.notna().sum()} docs")
    ti, to = d.tokens_in.sum(), d.tokens_out.sum()
    cost = ti / 1e6 * PRICE_IN + to / 1e6 * PRICE_OUT
    print(f"\ntokens in {ti:,}, out {to:,}; cost ${cost:.3f} at assumed ${PRICE_IN}/${PRICE_OUT} per M")
    print(f"per doc ${cost / max(len(d), 1):.5f}")


if __name__ == "__main__":
    {"fetch": cmd_fetch, "vision": cmd_vision, "report": cmd_report}[sys.argv[1]]()
