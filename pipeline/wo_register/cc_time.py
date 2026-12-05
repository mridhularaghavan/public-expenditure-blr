"""FINISHED RUN (Oct 2026). Kept as a record of how the work-order register was read.
Not on ped.extract: it retries and counts tokens its own way. A new read
of these documents should be a run script on ped.extract.gemini.ask_json.

Time on the completion certificate (WB-CC): stipulated days 9(A), delay 9(B), and the dates.

Same table, same pass: the money columns too. Arithmetic decides what is believed:
  stipulated   = scheduled completion - scheduled start   (within 3 days)
  delay        = actual completion - scheduled completion (within 3 days)

    python3 cc_time.py pilot N     N certificates already on disk (no downloads)
    python3 cc_time.py run         every road job's WB-CC; download, read, delete
    python3 cc_time.py build       -> cc_time.csv, one row per certificate, checks applied
"""
import concurrent.futures as cf, hashlib, json, random, re, shutil, subprocess, sys, threading, time
from datetime import date
from pathlib import Path
from urllib.parse import quote
import pandas as pd

CODE = Path(__file__).resolve().parent
sys.path.insert(0, str(CODE)); sys.path.insert(0, str(CODE.parent))
import wo_pilot as P
HERE = P.HERE
sys.path.append(str(Path(__file__).resolve().parents[2]))  # repo, for ped.config
from ped import config  # noqa: E402
STATE = HERE / "cc_time_state.jsonl"; TMP = HERE / "cc_tmp"; PNG = HERE / "cc_png"
P.PNG = PNG
lock = threading.Lock()

PROMPT = """You are reading the pages of a BBMP (Bengaluru) completion document.

BBMP uses several forms, in English or Kannada. Find the completion form on ANY of
these pages, and ignore covering letters and inspection checklists:
  * "Completion Report": rows 9(A) Time stipulated, 9(B) Delay, 10 Schedule date of
    start, 11 Schedule date of completion, 12 Actual date of completion.
  * "PWG-45": Date of Commencement (as per Agreement) = scheduled_start,
    Date of Completion (as per Agreement) = scheduled_completion,
    Actual Date of Completion = actual_completion, Actual Expenditure = amount_claimed,
    Cost of work as tendered rates = accepted_tender_amount.
  * Kannada completion certificates (ಕಾಮಗಾರಿ ಪೂರ್ಣಗೊಂಡ ಪ್ರಮಾಣ ಪತ್ರ) with the same facts.

Return ONLY a JSON object. No prose, no markdown fence.

{
  "document_type": "Completion Report | PWG-45 | Kannada completion certificate | other",
  "form_page": page number (1-based) where the completion form is, or null,
  "job_number": "e.g. 194-23-000001, or null",
  "work_order_no": "as printed, or null",
  "stipulated_time_text": "row 9(A) 'Time stipulated for completion of work', exactly as written, e.g. '180 days', '6 months', or null",
  "stipulated_days": integer days or null,
  "delay_text": "row 9(B) 'Delay in execution of work', exactly as written, e.g. '357 days', 'Nil', or null",
  "delay_days": integer days, 0 if written Nil or No delay, or null if blank,
  "scheduled_start": "row 10, YYYY-MM-DD or null",
  "scheduled_completion": "row 11, YYYY-MM-DD or null",
  "actual_completion": "row 12, YYYY-MM-DD or null",
  "extension_text": "any extension of time granted, as written, or null",
  "sanctioned_amount": integer rupees or null,
  "accepted_tender_amount": integer rupees or null,
  "amount_claimed": integer rupees or null,
  "excess_amount": integer rupees or null,
  "savings_amount": integer rupees or null
}

Rules:
* Copy handwritten numbers and dates exactly as written, even if they look wrong.
  Do not correct a year to make the dates agree. The checking is done later.
* "6 months" -> stipulated_days 180 only if the page says days elsewhere; otherwise
  stipulated_days = months x 30 and keep the text as written.
* Amounts are plain integers in rupees. "1600.00 Lakhs" -> 160000000.
  "16,36,61,432" -> 163661432. Drop paise.
* Dates written DD/MM/YYYY or DD-MM-YYYY or DD.MM.YYYY become YYYY-MM-DD.
* Use null for anything not printed or written."""


def key(job, url): return f"{job}__WB-CC__{hashlib.sha1(url.encode()).hexdigest()[:8]}"


def ask(pages):
    import tender_link as tl
    from google.genai import types
    parts = [types.Part.from_bytes(data=p.read_bytes(), mime_type="image/png") for p in pages]
    parts.append(types.Part.from_text(text=PROMPT))
    err = None
    for attempt in range(4):
        try:
            r = tl.client().models.generate_content(
                model=P.MODEL, contents=parts,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0,
                                                   max_output_tokens=1500,
                                                   http_options=types.HttpOptions(timeout=180_000)))
            v = json.loads(r.text)
            v = v[0] if isinstance(v, list) and v else v
            u = r.usage_metadata
            return dict(vision=v, tokens_in=u.prompt_token_count or 0,
                        tokens_out=(u.candidates_token_count or 0) + (getattr(u, "thoughts_token_count", 0) or 0))
        except Exception as e:
            err = str(e)[:300]
            time.sleep((30 if "429" in err or "RESOURCE" in err else 5) * (attempt + 1))
    return dict(vision_error=err)


def read_file(src: Path, k: str):
    P.PAGES = 4
    pages = P.render(src, k)
    out = ask(pages); out["pages_read"] = len(pages)
    shutil.rmtree(PNG / k, ignore_errors=True)
    return out


def done():
    s = {}
    if STATE.exists():
        for l in STATE.open():
            if l.strip():
                r = json.loads(l); s[r["key"]] = r
    return s


def cmd_pilot(n):
    raw = list((CODE.parent / "cc_raw").glob("*.pdf")) + list((CODE.parent / "scale_cc_raw").glob("*.pdf"))
    random.Random(7).shuffle(raw)
    have = done(); n = int(n)
    with STATE.open("a") as f:
        for src in raw[:n]:
            job = src.stem.split("__")[0]
            k = f"{job}__WB-CC__disk-{src.stem.split('__')[-1]}"
            if k in have: continue
            rec = dict(key=k, job=job, filename=src.name, source="disk", **read_file(src, k))
            f.write(json.dumps(rec) + "\n"); f.flush()
            print(k, json.dumps(rec.get("vision"))[:150], flush=True)


def targets():
    road = set(pd.read_csv(HERE / "road_jobs.csv").job)
    jc = pd.read_parquet(config.DATA_DIR / "data" / "job_codes.parquet", columns=["WO", "documents_detail"])
    jc = jc[jc.WO.isin(road)]
    empty = re.compile(r"not ?app|kali|ಖಾಲಿ|lettr|\.gif$|nil|n\.a", re.I)
    out, seen = [], set()
    for job, dd in zip(jc.WO, jc.documents_detail):
        for part in str(dd).split(" | "):
            fn = part.split(":", 1)[-1].strip()
            if fn.startswith("WB-CC") and not empty.search(fn) and (job, fn) not in seen:
                seen.add((job, fn))
                out.append(dict(job=job, filename=fn, url="https://accounts.bbmp.gov.in/vssIFMS/Files1/" + fn))
    return out


sha_seen = {}


def one(t):
    k = key(t["job"], t["url"]); rec = dict(key=k, job=t["job"], filename=t["filename"], source="download")
    TMP.mkdir(exist_ok=True); dest = TMP / f"{k}.bin"
    p = subprocess.run(["curl", "-ksL", "--max-time", "120", "-A", P.UA, "-w", "%{http_code}", "-o", str(dest),
                        quote(t["url"], safe=":/")], capture_output=True, text=True)
    time.sleep(0.4)
    code = (p.stdout or "")[-3:]
    if code != "200" or not dest.exists() or dest.stat().st_size < 1000:
        dest.unlink(missing_ok=True); rec["download"] = f"fail_{code}"; return rec
    b = dest.read_bytes(); sha = hashlib.sha256(b).hexdigest()[:16]; rec.update(download="ok", sha=sha)
    with lock:
        dup = sha_seen.get(sha)
        if not dup: sha_seen[sha] = k
    if dup:
        rec["duplicate_of"] = dup
    else:
        try:
            rec.update(read_file(dest, k))
        except Exception as e:
            rec["vision_error"] = f"render: {str(e)[:150]}"
    dest.unlink(missing_ok=True)
    return rec


def cmd_run():
    have = done()
    for r in have.values():
        if r.get("sha") and "vision" in r: sha_seen.setdefault(r["sha"], r["key"])
    todo = [t for t in targets() if key(t["job"], t["url"]) not in have]
    print(f"{len(todo)} certificates to read", flush=True)
    n = 0
    with cf.ThreadPoolExecutor(3) as pool, STATE.open("a") as f:
        for fu in cf.as_completed([pool.submit(one, t) for t in todo]):
            rec = fu.result()
            with lock: f.write(json.dumps(rec) + "\n"); f.flush()
            n += 1
            if n % 100 == 0: print(f"  {n}/{len(todo)}", flush=True)
    cmd_build()


def d(s):
    try: return date.fromisoformat(str(s)[:10])
    except Exception: return None


def cmd_build():
    s = done()
    byk = {k: r for k, r in s.items()}
    rows = []
    for r in s.values():
        v = r.get("vision")
        if v is None and r.get("duplicate_of") in byk: v = byk[r["duplicate_of"]].get("vision")
        if not isinstance(v, dict) or v.get("document_type") == "other" and not v.get("stipulated_text"):
            pass
        if not isinstance(v, dict): continue
        st, sc, ac = d(v.get("scheduled_start")), d(v.get("scheduled_completion")), d(v.get("actual_completion"))
        sd, dd = v.get("stipulated_days"), v.get("delay_days")
        span = (sc - st).days if st and sc else None
        late = (ac - sc).days if ac and sc else None
        chk_stip = None if span is None or sd is None else abs(span - sd) <= 3
        chk_delay = None if late is None or dd is None else abs(max(late, 0) - dd) <= 3
        # The year on row 11 is sometimes wrong by one. Test that reading.
        year_slip = None
        if st and sd and ac and dd is not None and chk_stip is False:
            expect = date.fromordinal(st.toordinal() + int(sd))
            year_slip = abs((ac - expect).days - dd) <= 3
        own_delay = (ac - date.fromordinal(st.toordinal() + int(sd))).days if st and ac and sd else None
        # The figures to publish: from the dates where all three exist, else as printed.
        stip_final = span if span is not None and span > 0 else sd
        stip_src = "dates" if span is not None and span > 0 else ("printed" if sd is not None else None)
        delay_final = max(late, 0) if late is not None and span is not None and span > 0 else dd
        delay_src = "dates" if late is not None and span is not None and span > 0 else ("printed" if dd is not None else None)
        rows.append(dict(job=r["job"], file=r["filename"], doc_type=v.get("document_type"),
                         job_on_page=v.get("job_number"), stipulated_text=v.get("stipulated_time_text"),
                         stipulated_days=sd, delay_text=v.get("delay_text"), delay_days=dd,
                         scheduled_start=v.get("scheduled_start"), scheduled_completion=v.get("scheduled_completion"),
                         actual_completion=v.get("actual_completion"), extension=v.get("extension_text"),
                         span_days=span, late_days=late, delay_from_start_plus_stipulated=own_delay,
                         stipulated_final=stip_final, stipulated_source=stip_src,
                         delay_final=delay_final, delay_source=delay_src, form_page=v.get("form_page"),
                         stipulated_checks=chk_stip, delay_checks=chk_delay, row11_year_slip=year_slip,
                         sanctioned=v.get("sanctioned_amount"), accepted_tender=v.get("accepted_tender_amount"),
                         claimed=v.get("amount_claimed"), excess=v.get("excess_amount"), savings=v.get("savings_amount"),
                         duplicate=bool(r.get("duplicate_of")),
                         tokens_in=r.get("tokens_in", 0), tokens_out=r.get("tokens_out", 0)))
    R = pd.DataFrame(rows); R.to_csv(HERE / "cc_time.csv", index=False)
    print(f"certificates read: {len(R)} ({R.job.nunique()} jobs)")
    print("forms:", R.doc_type.value_counts().to_dict())
    print(f"9(A) printed: {R.stipulated_days.notna().sum()}; 9(B) printed: {R.delay_days.notna().sum()}")
    print(f"all three dates: {(R.span_days.notna() & R.late_days.notna()).sum()}")
    print(f"stipulated time known (any source): {R.stipulated_final.notna().sum()} certs, "
          f"{R[R.stipulated_final.notna()].job.nunique()} jobs; delay known: {R.delay_final.notna().sum()} certs, "
          f"{R[R.delay_final.notna()].job.nunique()} jobs")
    print("stipulated = completion - start:", R.stipulated_checks.value_counts(dropna=False).to_dict())
    print("delay = actual - scheduled:", R.delay_checks.value_counts(dropna=False).to_dict())
    print("row 11 year slip explains a mismatch:", int((R.row11_year_slip == True).sum()))
    ti, to = R.tokens_in.sum(), R.tokens_out.sum()
    print(f"cost ~${ti/1e6*P.PRICE_IN + to/1e6*P.PRICE_OUT:.3f}")


if __name__ == "__main__":
    a = sys.argv[1:]
    {"pilot": lambda: cmd_pilot(a[1] if len(a) > 1 else 30), "run": cmd_run, "build": cmd_build}[a[0]]()
