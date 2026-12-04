#!/usr/bin/env python3
"""Re-read "who asked for this work" on every sanction paper behind the site's
"Who asked for it" (19 Nov 2026).

Why: a hand check of 24 papers found 8 labels wrong (all 4 "citizens", and some
"council", "minister", "corporator"). See pipeline/origin_corrections.json.

    RUN=test python3 pipeline/origin_reread/run_origin_reread.py targets   the 24 papers checked by eye
    RUN=all  python3 pipeline/origin_reread/run_origin_reread.py targets   every paper (963)
    RUN=all  python3 pipeline/origin_reread/run_origin_reread.py run       download, read twice, delete; resumable
    RUN=all  python3 pipeline/origin_reread/run_origin_reread.py csv       origin_reread_all.csv for cross-checking
    RUN=labelled ...                                                       only the 506 papers that give a site label

Run from the ped-map folder. Needs GEMINI_API_KEY. Targets come from
data/lists/extracted/03_sanction.csv and data/site/work/, both in git, so the
other Mac can build them too.

Two passes per paper, so no single model answer is trusted:
  A. extract: copy the sentence that says who asked, word for word, and sort it
     into one fixed group by written rules.
  B. verify: shown A's sentence and group, say whether the sentence is really on
     the page and whether the group follows the rules.
A row is "auto_ok" only when B finds the sentence and agrees with the group.
Everything else is "needs_review". The site is not changed by this script.
"""
import concurrent.futures as cf
import csv
import glob
import hashlib
import json
import os
import shutil
import sys
import threading
import time
from collections import Counter
from pathlib import Path
import sys  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1]))  # repo, for ped
from ped import models  # noqa: E402
from urllib.parse import quote

import pandas as pd

HERE = Path(__file__).resolve().parent            # ped-map/pipeline/origin_reread
PED = HERE.parents[1]                             # ped-map
sys.path.insert(0, str(HERE.parent))
import extract_cc as ec          # noqa: E402
import extract_sanction as es    # noqa: E402

RUN = os.environ.get("RUN", "test")
RAW, PNG = HERE.parent / "origin_reread_raw", HERE.parent / "origin_reread_png"   # .gitignore drops these
TARGETS = HERE / f"targets_{RUN}.json"
STATE = HERE / f"state_{RUN}.json"
CSV_OUT = HERE / f"origin_reread_{RUN}.csv"
MODEL = models.model(models.FLASH)
PARALLEL = int(os.environ.get("PARALLEL", "4"))

# The site's current labels (build_site.py ORIGIN), for the side-by-side.
SITE_LABEL = {
    "engineer inspection": "An engineer inspected the site",
    "council or standing committee resolution": "Council or standing committee",
    "standing committee resolution": "Council or standing committee",
    "standing committee or council resolution": "Council or standing committee",
    "government order": "State government order", "mla": "MLA", "minister": "Minister",
    "corporator": "Corporator", "mayor": "Mayor",
    "citizen or association": "Citizens or residents' association", "other": "Other",
}

# The 24 papers read by eye on 19 Nov 2026: (job, file) -> what the paper says.
EYE = {
    ("054-23-000003", "WO-2--44952678-AS.pdf"): ("engineer", "Standard approval, ward POW grant. Cites the AEE's office note 190/22-23 (found by the re-read; missed by eye at first). No citizens."),
    ("226-23-000002", "WO-1--52983899-Estimate.pdf"): ("engineer", "Engineers' note: needed in the public interest. No one named as asking."),
    ("044-23-000002", "WO-2--92698857-AS.pdf"): ("state_government", "Approval under CM's Amrutha Nagarothana grant. No public demand on page."),
    ("160-23-000002", "WO-2--98940374-P 8---52451---AS.pdf"): ("engineer", "AEEs sought approval under GO 544 MNY 2022(E). No residents mentioned."),
    ("004-23-000023", "WO-1--07477923-estimate attur (1).pdf"): ("engineer", "Certificate: workspot inspected, work necessary."),
    ("205-23-000005", "WO-2--62125828-55439 as.pdf"): ("engineer", "AEE prepared estimate and sought approval. 'Inspected' not stated."),
    ("061-23-000013", "WO-2--27325814-22 AS.pdf"): ("engineer", "AEE submitted plan and estimate with a request. 'Inspected' not stated."),
    ("105-23-000003", "WO-2--32313858-A S.jpg"): ("administrator", "Administrator's action plan 248/2022-23; AEE prepared estimate."),
    ("047-23-000001", "WO-2--53639509-047-23-000001_10as.pdf"): ("engineer", "AEE prepared estimate; Commissioner's delegation order."),
    ("078-23-000003", "WO-2--74989675-078-23-000003_4as.pdf"): ("engineer", "AEE prepared estimate; Commissioner's delegation order."),
    ("075-23-000005", "WO-2--43916264-075-23-000005_2as.pdf"): ("engineer", "AEE prepared estimate; Chief Engineer approved."),
    ("317-23-000033", "WO-2--13578308-AS package 2.pdf"): ("state_government", "Government orders, CM's Amrutha Nagarothana. Correct."),
    ("142-23-000002", "WO-2--58298310-As 3.pdf"): ("state_government", "AEE estimate; sanctioned under GO 631. Correct."),
    ("317-23-000065", "WO-2--27595924-AS vijayanagara.pdf"): ("state_government", "GO 299 MNY 2022 action plan. Correct."),
    ("028-23-000012", "WO-2--31384985-AS - 53213.pdf"): ("administrator", "Administrator exercising council and standing committee powers, 403/2022-23."),
    ("317-25-000050", "WO-2--23278428-AS pkg-2(2).pdf"): ("state_government", "Cabinet meeting 26-09-2024 and GO 90 MNY 2025. No council."),
    ("076-23-000010", "WO-2--32240630-076-23-000010_7 as.pdf"): ("engineer", "AEE prepared estimate; Chief Engineer approved. No council."),
    ("081-23-000001", "WO-2--96045199-AS.pdf"): ("minister_and_mla", "Minister and local MLAs suggested the works. Correct."),
    ("088-23-000013", "WO-2--84900267-as(22).pdf"): ("minister_and_mla", "AEE consulted the Minister and local MLA. Correct."),
    ("165-23-000002", "WO-1--08102073-ESTIMATE-3.pdf"): ("state_government", "CM's Amrutha Nagarothana scheme; engineers' certificate. No minister named."),
    ("087-23-000001", "WO-2--88876550-As.pdf"): ("minister_and_mla", "Minister and local MLAs suggested the works. Correct."),
    ("085-23-000008", "WO-2--18449384-As.pdf"): ("minister_and_mla", "AEE consulted the Minister and local MLA. Correct."),
    ("090-23-000006", "WO-2--09775011-as(16).pdf"): ("minister_and_mla", "AEE consulted the Minister and local MLA. No corporator."),
    ("001-23-000016", "WO-1--39521281-est.pdf"): ("mayor", "Budget head P-2178: works sanctioned by the Deputy Mayor."),
}

GROUPS = """GROUPS. Pick the ONE that names who first asked for or chose this work. Use these rules exactly:
- citizens: the page says residents, the public, a residents' welfare association or a petition from citizens ASKED for or REQUESTED this work. "In the public interest", "for the convenience of the public" or "public demand" without saying the public asked do NOT count.
- corporator: an elected ward member (corporator, ಪಾಲಿಕೆ ಸದಸ್ಯರು) asked for or chose the work.
- mla: an MLA (ಶಾಸಕರು) asked for, suggested or was consulted in choosing the work, and no minister is named.
- minister: a minister (ಸಚಿವರು) asked for, suggested or was consulted in choosing the work, and no MLA is named.
- minister_and_mla: both a minister and an MLA are named as suggesting or being consulted.
- mayor: the Mayor or Deputy Mayor asked for it, or the budget head says works sanctioned by the Mayor or Deputy Mayor.
- council: a resolution of the elected council or a standing committee, with its resolution number, approved or chose the work. NOT the Administrator acting with council powers.
- administrator: the Administrator (ಆಡಳಿತಗಾರರು) approved an action plan or subject, acting with council or standing committee powers.
- state_government: a Government Order (ಸರ್ಕಾರದ ಆದೇಶ, numbers like "ನಅಇ ... ಎಂಎನ್‌ವೈ" or "UDD ... MNY"), a cabinet decision, or a state scheme list (e.g. Chief Minister's Amrutha Nagarothana) chose or funded the work.
- engineer: only an engineer (AE, AEE, EE, Chief Engineer) is named: they prepared the estimate and asked for approval, or certified that the site was inspected and the work is necessary.
- commissioner: only the Commissioner's delegation order is cited, nothing else.
- not_stated: the page does not say who asked for or chose the work.
A Commissioner's delegation of powers (e.g. "B12(1)/PR/394") is procedure, not a requester. Ignore it unless nothing else is named."""

PROMPT_A = f"""You are reading pages of one BBMP (Bengaluru city corporation) document: an administrative sanction order or an estimate for a public work. Text may be Kannada, English or both. Pages may be rotated.

Task: find who asked for, suggested or chose this work.

{GROUPS}

Return JSON only:
{{"group": one of the group names above,
 "also": [other group names that the page ALSO names, or []],
 "quote_as_printed": "the exact sentence or clause from the page that supports the group, copied character for character in its original language; null if group is not_stated",
 "quote_english": "a faithful English translation of that quote; null if none",
 "page": page number (1-based, in the order shown) where the quote is, or null,
 "work_title_on_page": "the name of the work as printed",
 "doc_type": "administrative_sanction" | "estimate" | "other",
 "confidence_note": "one short sentence on anything unclear"}}
Never invent text. If you cannot see the words, use not_stated."""


def prompt_b(a):
    return f"""You are checking another reader's work on pages of one BBMP (Bengaluru city corporation) document.

The other reader said:
- group: {a.get("group")}
- quote from the page: {json.dumps(a.get("quote_as_printed"), ensure_ascii=False)}
- English: {json.dumps(a.get("quote_english"), ensure_ascii=False)}

{GROUPS}

Check two things, by looking at the pages yourself:
1. Is that quote really printed on these pages (allow small OCR-like differences, not different meaning)?
2. Following the rules above, which group is right?

Return JSON only:
{{"quote_found": "yes" | "no" | "partly",
 "what_page_says": "copy the closest matching text from the page, or null",
 "group": your group, one of the group names above,
 "agree_with_group": true | false,
 "why": "one short sentence"}}"""


def load(p, default):
    return json.loads(p.read_text()) if p.exists() else default


def site_works():
    out = {}
    for f in glob.glob(str(PED / "data/site/work/*.json")):
        w = json.load(open(f))
        if w["sector"] == "roads" and w.get("sanction_read"):
            out.setdefault(w["job"], []).append(w)
    return out


def cmd_targets():
    d = pd.read_csv(PED / "data/lists/extracted/03_sanction.csv", dtype=str)
    works = site_works()
    d = d[(d.read_status == "read") & (d.is_this_jobs_work == "yes") & d.job_number.isin(works)]
    if RUN == "test":
        d = d[[(j, f) in EYE for j, f in zip(d.job_number, d.filename)]]
    rows = []
    for r in d.to_dict("records"):
        ws = works[r["job_number"]]
        rows.append(dict(job=r["job_number"], keys=";".join(w["key"] for w in ws), title=ws[0]["title"],
                         slot=r["slot"], document=r.get("document_type") or "", filename=r["filename"],
                         url=r["url"] if str(r.get("url", "")).startswith("http")
                         else "https://accounts.bbmp.gov.in/vssIFMS/Files1/" + quote(r["filename"]),
                         site_label=SITE_LABEL.get(str(r.get("request_source") or "").lower(), ""),
                         old_reason=str(r.get("reason_text") or "")[:500]))
    if RUN == "labelled":   # only papers that give the site a "who asked" label (19 Nov 2026)
        rows = [r for r in rows if r["site_label"]]
    TARGETS.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    print(f"{len(rows)} papers for {len({r['job'] for r in rows})} jobs -> {TARGETS}")


def call(pages, text):
    from google.genai import types
    parts = [types.Part.from_bytes(data=p.read_bytes(), mime_type="image/png") for p in pages]
    parts.append(types.Part.from_text(text=text))
    last = None
    for attempt in range(4):
        try:
            r = ec.client().models.generate_content(
                model=MODEL, contents=parts,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0,
                                                   max_output_tokens=4000,
                                                   http_options=types.HttpOptions(timeout=180_000)))
            u = r.usage_metadata
            rec = json.loads(r.text)
            return (rec if isinstance(rec, dict) else {}), (u.prompt_token_count or 0) + (u.candidates_token_count or 0)
        except json.JSONDecodeError as e:
            last = f"non-JSON: {e}"
        except Exception as e:
            last = str(e)
            if "client has been closed" in last:
                ec._client = None; continue
            if any(c in last for c in ("429", "RESOURCE_EXHAUSTED", "503", "500", "timed out", "Timeout")):
                time.sleep(8 * (attempt + 1)); continue
            break
    raise RuntimeError(last or "unknown failure")


def cmd_run():
    """Download, read twice, then DELETE the file and its pages. Resumable."""
    ec.RAW, es.PNG = RAW, PNG
    RAW.mkdir(parents=True, exist_ok=True); PNG.mkdir(parents=True, exist_ok=True)
    ts = json.loads(TARGETS.read_text())
    state = load(STATE, {})
    lock, tally = threading.Lock(), Counter()
    todo = [t for t in ts if state.get(ec.key_of(t), {}).get("status") not in ("ok", "no_file", "404_page")]
    ec.client()   # make the client once, before the threads start
    print(f"{len(todo)} of {len(ts)} papers to read, model {MODEL}")

    def one(t):
        k = ec.key_of(t)
        rec = dict(t)
        try:
            _, st = ec.fetch_one(t)
            if st in ("missing", "failed"):
                alt = dict(t, url=t["url"].replace("/Files1/", "/Files/"))
                _, st = ec.fetch_one(alt)
            f = next(iter(RAW.glob(f"{k}.*")), None)
            if not f or f.stat().st_size <= ec.MIN_BYTES:
                rec["status"] = "no_file"
            elif es.is_404(f):
                rec["status"] = "404_page"
            else:
                rec["sha"] = hashlib.sha256(f.read_bytes()).hexdigest()[:16]
                pages, n = es.render(f, k)
                a, ta = call(pages, PROMPT_A)
                b, tb = call(pages, prompt_b(a))
                rec.update(status="ok", pages_total=n, pages_read=len(pages), a=a, b=b, tokens=ta + tb)
            if f:
                f.unlink(missing_ok=True)
            shutil.rmtree(PNG / k, ignore_errors=True)
        except Exception as e:
            rec.update(status="error", error=str(e)[:300])
        with lock:
            state[k] = rec
            tally[rec["status"]] += 1
            n = sum(tally.values())
            if n % 20 == 0 or n == len(todo):
                STATE.write_text(json.dumps(state, indent=1, ensure_ascii=False))
                print(f"  {n}/{len(todo)} {dict(tally)}", flush=True)

    with cf.ThreadPoolExecutor(max_workers=PARALLEL) as pool:
        list(pool.map(one, todo))
    STATE.write_text(json.dumps(state, indent=1, ensure_ascii=False))
    print("run:", dict(tally))
    cmd_csv()


def verdict(r):
    if r.get("status") != "ok":
        return "needs_review", f"not read: {r.get('status')}"
    a, b = r.get("a") or {}, r.get("b") or {}
    if "group" not in a:
        return "needs_review", "no answer from pass A"
    if a["group"] == "not_stated" and b.get("group") == "not_stated":
        return "auto_ok", "both passes: not stated"
    if b.get("quote_found") != "yes":
        return "needs_review", f"pass B did not find the quote ({b.get('quote_found')})"
    if not b.get("agree_with_group") or b.get("group") != a["group"]:
        return "needs_review", f"groups differ: A {a['group']}, B {b.get('group')}"
    return "auto_ok", "quote found and group agreed"


COLS = ["work_keys", "job", "title", "slot", "document", "filename", "url",
        "site_label_now", "reread_group", "reread_also", "quote_as_printed", "quote_english", "page",
        "check_quote_found", "check_group", "check_why", "status", "status_why",
        "eye_checked_group", "eye_checked_note", "eye_matches_reread",
        "human_group", "human_notes"]


def cmd_csv():
    state = load(STATE, {})
    rows = []
    for r in state.values():
        a, b = r.get("a") or {}, r.get("b") or {}
        st, why = verdict(r)
        eye = EYE.get((r["job"], r["filename"]))
        rows.append({
            "work_keys": r["keys"], "job": r["job"], "title": r["title"], "slot": r["slot"],
            "document": r["document"], "filename": r["filename"], "url": r["url"],
            "site_label_now": r["site_label"], "reread_group": a.get("group", ""),
            "reread_also": ";".join(a.get("also") or []), "quote_as_printed": a.get("quote_as_printed") or "",
            "quote_english": a.get("quote_english") or "", "page": a.get("page") or "",
            "check_quote_found": b.get("quote_found", ""), "check_group": b.get("group", ""),
            "check_why": b.get("why", ""), "status": st, "status_why": why,
            "eye_checked_group": eye[0] if eye else "", "eye_checked_note": eye[1] if eye else "",
            "eye_matches_reread": ("yes" if eye[0] == a.get("group") else "no") if eye else "",
            "human_group": "", "human_notes": ""})
    rows.sort(key=lambda x: (x["status"] != "needs_review", x["job"]))
    with open(CSV_OUT, "w", newline="", encoding="utf-8-sig") as fh:   # BOM: Excel reads Kannada
        w = csv.DictWriter(fh, fieldnames=COLS); w.writeheader(); w.writerows(rows)
    c = Counter(x["status"] for x in rows)
    eye = [x for x in rows if x["eye_checked_group"]]
    print(f"{len(rows)} rows -> {CSV_OUT}  {dict(c)}")
    print("groups:", dict(Counter(x["reread_group"] for x in rows).most_common()))
    if eye:
        print(f"eye-checked papers: re-read matches {sum(x['eye_matches_reread'] == 'yes' for x in eye)} of {len(eye)}")
        for x in eye:
            if x["eye_matches_reread"] != "yes":
                print(f"   {x['job']}  eye {x['eye_checked_group']}  re-read {x['reread_group']}  ({x['status']})")


if __name__ == "__main__":
    {"targets": cmd_targets, "run": cmd_run, "csv": cmd_csv}[sys.argv[1]]()
