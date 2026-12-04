#!/usr/bin/env python3
"""
Build data/site/: the small files the ward-first public site reads.

    python3 build_site.py

Reads existing outputs only. No new extraction, no network, no model.
The shape of every output file is documented in SITE_DATA.md. That file is the
contract between this builder and the site.

WHAT IS FEATURED (settled 31 Oct 2026, see CLAUDE.md)
* Past works: the frozen 2,133 road jobs (data/lists/road_job_list_v1.csv,
  Road + Mixed road package) plus the 518 park and lake jobs
  (data/lists/job_categories_v1.csv). Bills end 31 Oct 2026 (Aug-Oct added 25 Nov 2026, existing works only).
* Added 8 Nov 2026: drains, streetlights and water jobs, by primary sector in
  data/lists/sector_job_list_v1.csv (the list the pipeline/sectors_next run
  read). A job already counted as road, park or lake keeps that sector.
* Coming up: tenders AWARDED in the 6 months to the tender file date, with the
  completion period from the tender files (pipeline/nit_period_awarded/).
  Shown by corporation, never by ward.

RULES
* One primary section per work:
    guarantee  completion evidence AND DLP end date >= today
    finished   completion evidence (a completion-certificate date whose page
               does not name a different job)
    paid       bills, no completion evidence. A final bill is not completion.
  There is no "in progress" section.
* No DLP date -> "not known". Never "expired" without a date.
* Old ward -> 369 ward by AREA overlap (data/ward_overlap.json), never by name.
  A work counts in a 369 ward's totals only when MORE THAN HALF of its old
  ward lies inside it (MAJORITY_PCT = 50; rule agreed 10 Nov 2026).
  Otherwise it is listed on every overlapping 369 ward with the share.
  Ward pages label such money "in old wards that overlap this ward".
  City totals count each work once, from the job list.
* "special" ward scheme is a department (CE Lakes, CE Road Infra ...), not a
  place. Those works have no ward page. They appear in city and corporation
  views only.
* Every timeline event carries a source and a review block:
    ai_extracted   a model read this from a scanned document
    auto_checked   a rule checked it (the check is named)
    human_reviewed a person checked it (false unless a record says so)
* Never publish WO-11/12/13 files, contractor mobile numbers or e-mail.
"""
from __future__ import annotations

import html
import json
import re
import shutil
import urllib.parse
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from pipeline.amount_corrections import apply as apply_amount_corrections
from pipeline.package_check import add_package_notes

from ped import config
from review_gate import held_jobs
from title_clean import display_title

HERE = Path(__file__).resolve().parent
OUT = HERE / "data" / "site"
TODAY = date.today().isoformat()

JOB_LIST = HERE / "data/lists/road_job_list_v1.csv"     # frozen v1, built by ped/lists/v1/
CATEGORIES = HERE / "data/lists/job_categories_v1.csv"  # frozen v1, built by ped/lists/v1/
PAYMENTS = config.DATA_DIR / "data/payments_live.parquet"
TENDERS = config.DATA_DIR / "data/tenders_2026-11-01.parquet"   # Tendersir copy, 1 Nov 2026
# Tender dates shown on the site. Awards are known to the copy's newest award;
# new tenders were checked by hand on KPPP to TENDERS_CHECKED_TO
# (pipeline/tender_refresh/2026-11-10_kppp_check.md).
AWARDS_TO = "2026-10-31"
TENDERS_COPY = "2026-11-01"
TENDERS_CHECKED_TO = "2026-11-08"
EXTRACTED = HERE / "data/lists/extracted"
DELIVERY = HERE / "pipeline/delivery/delivery.json"
PARKS = HERE / "pipeline/parks_lakes"
AUG_OCT = HERE / "pipeline/pay_aug_oct26/site_bills_aug_oct26.json"
SECTORS_NEXT = HERE / "pipeline/sectors_next"
SECTOR_LIST = HERE / "data/lists/sector_job_list_v1.csv"
# Hand-checked sector fixes, by work key (job, or job~scheme for twins).
# The rule lists are frozen; fixes go here. Found 10 Nov 2026: the parks
# rule fired on "garden" in place names.
SECTOR_OVERRIDES = HERE / "data/lists/sector_overrides.csv"
AWARDED = HERE / "pipeline/nit_period_awarded"
OVERLAP = HERE / "data/ward_overlap.json"
WARD369 = HERE / "data/boundaries/opencity_GBA_369_wards.geojson"   # tracked copy; same SHA-256 as data/wards_raw/
EXPLAINERS = config.DATA_DIR / "explainers"

FILES_URL = "https://accounts.bbmp.gov.in/vssIFMS/Files1/"
KPPP_URL = "https://tendersir.bengawalk.com/tender/"
PRIVATE_SLOTS = {"WO-11", "WO-12", "WO-13"}
# A PAN/GST/licence file can be uploaded under another slot; its name still
# carries the private slot, e.g. "WB-RH--38410343-WO-12--57553750-GST Certificate".
# Found 19 Nov 2026 on 11 work pages. Bill attachments write it "-wo-12-l4-".
PRIVATE_IN_NAME = re.compile(r"-WO-1[123]-", re.I)
# Identity and bank papers uploaded under an ordinary slot (WB-Ot, WB-GSTInv,
# WO-10, bill attachments): PAN, Aadhaar, cancelled cheque, GST certificate,
# trade licence. Matched on the part of the file name a person typed. Found
# 5 Dec 2026: 535 links on the work pages. "Mb cheque" is a measurement check.
ID_PAPER = re.compile(
    r"\bpan\b|\bpan\s*-?\s*c[ao]r[dt]|\bpancard"
    r"|\ba{1,2}dh+a{1,2}r"
    r"|cancel+(?:ed)?\s*che(?:que|ck)|(?<!mb\s)\bcheque\b(?!\s*meas)"
    r"|gst(?!inv)\w*[\s_-]*(?:reg|cert)|gst(?!inv)[^.]{0,30}certi|registration\s*cert\w*[^.]*gst"
    r"|trade\s*licen[cs]e",
    re.I)


def private_doc(name) -> bool:
    """True for a file that must not be linked: WO-11/12/13 or an identity paper."""
    name = urllib.parse.unquote(str(name or ""))
    if PRIVATE_IN_NAME.search(name) or any(f"{p}--" in name for p in PRIVATE_SLOTS):
        return True
    typed = re.sub(r"^.*?-\d{7,9}-(?:\d-)?", "", name, count=1)   # after slot and file id
    return bool(ID_PAPER.search(typed))
SINGLE_PCT = 90.0
# Ward totals count a work only when the ward holds more than this share of
# the work's old ward. Agreed 10 Nov 2026 (Austin Town counted a package
# with 4% overlap).
MAJORITY_PCT = 50.0
# The longest repair period in the agreements and tender files is 3 years.
# A read span longer than 5 years is a misread, not a contract term.
MAX_DLP = timedelta(days=5 * 366)
SECTOR_OF = {"Roads and footpaths": "roads", "Parks, trees and landscaping": "parks",
             "Lakes and water bodies": "lakes"}
# 8 Nov sectors, taken from the primary sector in SECTOR_LIST only.
SECTOR_NEXT = {"Drains, SWD and flood control": "drains",
               "Streetlights, electrical works and signs": "streetlights",
               "Water supply and borewells": "water"}
CORP = {"central": "Bengaluru Central", "east": "Bengaluru East", "north": "Bengaluru North",
        "south": "Bengaluru South", "west": "Bengaluru West"}
JOB_RE = re.compile(r"\d{3}-\d{2}-\d{6}")
# A DPR or project-management consultant's completion report and work order
# print the road job's number. They are not evidence about the road work.
# Found 27 Nov 2026 on 131-23-000002. Rules in pipeline/consultant_papers.py.
from pipeline.consultant_papers import is_consultant_report, consultant_work_orders  # noqa: E402

# Plain-words labels for the document slots. Same table as build_documents.py.
from twin_sectors import work_sector  # noqa: E402
from build_documents import SLOTS, PLACEHOLDER, split_budget_head, BUDGET_HEADS  # noqa: E402


# ---------------------------------------------------------------- helpers
def s(v):
    """Clean string or None."""
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    v = str(v).strip()
    return v or None


def iso(v):
    v = s(v)
    if not v:
        return None
    m = re.match(r"(\d{4}-\d{2}-\d{2})", v)
    if not m or m.group(1) < "2000-01-01":
        return None
    return m.group(1)


def rupees(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return int(round(f)) if f == f and f > 0 else None


def corp_key(name: str) -> str | None:
    m = re.search(r"(central|east|north|south|west)", str(name or ""), re.I)
    return m.group(1).lower() if m else None


def review(ai=False, check=None, human=False, by=None, on=None):
    return {"ai_extracted": ai, "auto_checked": bool(check), "check": check,
            "human_reviewed": human, "by": by, "on": on}


def event(type_, date_, label, value=None, source=None, method=None,
          confidence=None, rev=None, note=None):
    return {"type": type_, "date": date_, "label": label, "value": value,
            "source": source or {}, "method": method, "confidence": confidence,
            "review": rev or review(), "note": note}


def doc_source(slot, filename=None, url=None):
    label = SLOTS.get(slot, ("Document", ""))[0] if slot else "Document"
    if filename and not url:
        url = FILES_URL + urllib.parse.quote(filename)
    if (url and (any(f"/{p}--" in url for p in PRIVATE_SLOTS) or private_doc(url.rsplit("/", 1)[-1]))) \
            or (filename and private_doc(filename)):
        url = None
        if filename and private_doc(filename):
            filename = None     # the name alone rebuilds the link (FILES_URL + name)
    return {"slot": slot, "document": label, "file": filename, "url": url}


def page_names_other_job(job, on_page) -> bool:
    found = JOB_RE.findall(str(on_page or ""))
    return bool(found) and job[-13:] not in found and job not in found


def first_read(df: pd.DataFrame, job: str, cols: list[str]):
    """Rows of one extracted CSV for one job that were actually read."""
    g = df.get(job)
    if g is None:
        return []
    return [r for r in g if r.get("read_status") == "read" and any(s(r.get(c)) for c in cols)]


def short_title(t: str) -> str:
    # Full text, whitespace tidied. The page wraps it; never cut a title.
    return re.sub(r"\s+", " ", t or "").strip()


# The payment system cuts a contractor name. Bills that carry a vendor code
# ("024133 NAGOOR LOKANADHA RED") keep only 20 or 40 letters of the name.
NAME_CAPS = (20, 40)


def clean_contractor(n):
    n = s(n)
    return re.sub(r"\s+", " ", re.sub(r"^\d{3,}\s+", "", n)).strip() if n else None


def is_cut(raw):
    """True when a raw bill name looks cut at the payment system's limit."""
    m = re.match(r"^\d{3,}\s+(.*)$", s(raw) or "")
    return bool(m) and len(m.group(1)) in NAME_CAPS


def _norm_name(n):
    n = re.sub(r"^(M/?S\.?|MESSRS\.?)\s*", "", (n or "").upper().strip())
    return re.sub(r"[^A-Z0-9]", "", n)


def _tidy(n):
    return re.sub(r"\s+", " ", s(n) or "").strip(" ,.")


def full_contractor(raw, docs, pool):
    """Complete a cut bill name. First from this job's own documents
    (docs = [(name, source)]), then from other bills and documents city-wide, but only
    when exactly one longer name starts with the same letters.
    Returns (name, source, still_cut)."""
    cut = clean_contractor(raw)
    if not cut or not is_cut(raw):
        return cut, None, False
    key = _norm_name(cut)
    for name, src in docs:
        name = _tidy(name)
        if len(_norm_name(name)) > len(key) and _norm_name(name).startswith(key):
            return name, src, False
    longer = {}
    # sorted: the pool is a set, and two spellings can share one key. Pick the same one every run.
    for name in sorted(pool.get(key[:12], ())):
        k = _norm_name(name)
        if len(k) > len(key) and k.startswith(key):
            longer.setdefault(k, name)
    if len(longer) == 1:
        return next(iter(longer.values())), "match", False
    return cut, None, True


# ---------------------------------------------------------------- markdown
def md_to_html(md: str) -> tuple[str, str]:
    """Small Markdown subset used by the explainers: #, ##, bullets, tables,
    **bold**, *italic*, [text](url), bare URLs. Returns (title, html)."""
    def inline(t):
        t = html.escape(t, quote=False)
        t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
        t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", t)
        t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
        t = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2" rel="noopener" target="_blank">\1</a>', t)
        t = re.sub(r'(?<![">])(https?://[^\s<]+)', r'<a href="\1" rel="noopener" target="_blank">source</a>', t)
        return t
    title, out, lines, i = "", [], md.splitlines(), 0
    while i < len(lines):
        ln = lines[i].rstrip()
        if ln.startswith("# "):
            title = ln[2:].strip()
        elif ln.startswith("## "):
            out.append(f"<h2>{inline(ln[3:])}</h2>")
        elif ln.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            i -= 1
            head, body = rows[0], rows[1:]
            out.append('<div class="tablewrap"><table><thead><tr>' + "".join(f"<th>{inline(c)}</th>" for c in head)
                       + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in body)
                       + "</tbody></table></div>")
        elif re.match(r"^\s*(-|\d+\.)\s", ln):
            tag = "ol" if re.match(r"^\s*\d+\.", ln) else "ul"
            items = []
            while i < len(lines) and re.match(r"^\s*(-|\d+\.)\s", lines[i]):
                items.append(inline(re.sub(r"^\s*(-|\d+\.)\s", "", lines[i])))
                i += 1
            i -= 1
            out.append(f"<{tag}>" + "".join(f"<li>{x}</li>" for x in items) + f"</{tag}>")
        elif ln.strip().startswith("*Draft"):
            pass                                   # internal draft note, not for the public page
        elif ln.strip():
            out.append(f"<p>{inline(ln.strip())}</p>")
        i += 1
    return title, "\n".join(out)


# ---------------------------------------------------------------- main
# Who asked for a work, as the sanction order says. The model sorted each
# order into one of these; spelling variants fold into one label.
ORIGIN = {
    "engineer inspection": "An engineer inspected the site",
    "council or standing committee resolution": "Council or standing committee",
    "standing committee resolution": "Council or standing committee",
    "standing committee or council resolution": "Council or standing committee",
    "government order": "State government order",
    "mla": "MLA",
    "minister": "Minister",
    "corporator": "Corporator",
    "mayor": "Mayor",
    "citizen or association": "Citizens or residents' association",
    "other": "Other",
    "minister and mla": ("Minister", "MLA"),
}

# Two-pass re-read of the sanction papers that give a label (20 Nov 2026,
# pipeline/origin_reread/origin_reread_labelled.csv). Re-read group -> the
# request_source value above. Administrator and Commissioner are approvals,
# not requests: shown as not stated (Mridhula, 20 Nov 2026). A paper the two
# passes disagree on also shows nothing.
REREAD_SOURCE = {
    "engineer": "engineer inspection", "state_government": "government order",
    "council": "council or standing committee resolution", "mla": "mla", "minister": "minister",
    "minister_and_mla": "minister and mla", "mayor": "mayor", "corporator": "corporator",
    "citizens": "citizen or association",
    "administrator": None, "commissioner": None, "not_stated": None,
}


def origin_of(rows):
    """Request sources on this job's own sanction orders, as {label, reference, reason, source}."""
    out, seen = [], set()
    for x in rows:
        if x.get("read_status") != "read" or s(x.get("is_this_jobs_work")) != "yes":
            continue
        labels = ORIGIN.get((s(x.get("request_source")) or "").lower())
        first = True                         # one paper naming two sources: quote and link it once
        for label in ([labels] if isinstance(labels, str) else labels or []):
            if label in seen:
                continue
            seen.add(label)
            out.append({"label": label, "reference": s(x.get("request_reference")) if first else None,
                        "reason": s(x.get("reason_text")) if first else None,
                        "source": doc_source(x.get("slot"), x.get("filename"), x.get("url")) if first else None})
            first = False
    return out


# Who signed a sanction order, grouped. The order prints a title, in English or
# Kannada. First match wins, so the more specific titles come first. Rank:
# lower = more senior; a work with several orders counts under its most
# senior signer.
SIGNERS = [
    ("Council or Standing Committee", r"standing\s*committee|council|\u0cb8\u0ccd\u0ca5\u0cbe\u0caf\u0cbf \u0cb8\u0cae\u0cbf\u0ca4\u0cbf|\u0c95\u0ccc\u0ca8\u0ccd\u0cb8\u0cbf\u0cb2\u0ccd"),
    ("State government", r"government|secretary|empowered|cabinet|urban development|\bUDD\b|\u0cb8\u0cb0\u0ccd\u0c95\u0cbe\u0cb0|\u0c95\u0cbe\u0cb0\u0ccd\u0caf\u0ca6\u0cb0\u0ccd\u0cb6\u0cbf|\u0c85\u0ca7\u0cbf\u0c95\u0cbe\u0cb0\u0caf\u0cc1\u0c95\u0ccd\u0ca4"),
    ("Administrator", r"administrator|\u0c86\u0ca1\u0cb3\u0cbf\u0ca4\u0c97\u0cbe\u0cb0"),
    ("Chief Commissioner", r"chief\s*commissioner|\u0cae\u0cc1\u0c96\u0ccd\u0caf \u0c86\u0caf\u0cc1\u0c95\u0ccd\u0ca4"),
    ("Commissioner", r"commissioner|\u0c86\u0caf\u0cc1\u0c95\u0ccd\u0ca4"),
    ("Chief Engineer", r"chief\s*engineer|engineer.in.chief|\bC\.?\s?E\b|\u0cae\u0cc1\u0c96\u0ccd\u0caf \u0c85\u0cad\u0cbf\u0caf\u0c82\u0ca4"),
    ("Superintending Engineer", r"superintend|\bS\.?\s?E\b|\u0c85\u0ca7\u0cc0\u0c95\u0ccd\u0cb7\u0c95 \u0c85\u0cad\u0cbf\u0caf\u0c82\u0ca4"),
    ("Executive Engineer", r"executive\s*engineer|exe\.?\s*engineer|\bE\.?\s?E\b|\u0c95\u0cbe\u0cb0\u0ccd\u0caf\u0caa\u0cbe\u0cb2\u0c95 \u0c85\u0cad\u0cbf\u0caf\u0c82\u0ca4"),
]
SIGNER_OTHER = "Not printed, or not readable"


def signer_of(texts):
    """Most senior signer named in a work's own sanction orders, or SIGNER_OTHER."""
    best = len(SIGNERS)
    for x in texts:
        for i, (_, rx) in enumerate(SIGNERS):
            if x and re.search(rx, x, re.I):
                best = min(best, i)
                break
    return SIGNERS[best][0] if best < len(SIGNERS) else SIGNER_OTHER


def top_rest(rows, key, n=6):
    """Group (label, rs) rows: the n largest by rupees, then one 'rest' row. Totals add up."""
    agg = defaultdict(lambda: {"paid_rs": 0, "works": set()})
    for r in rows:
        a = agg[r[key]]
        a["paid_rs"] += r["rs"]
        a["works"].add(r["work"])
    ranked = sorted(agg.items(), key=lambda kv: -kv[1]["paid_rs"])
    out = [{"label": k, "paid_rs": v["paid_rs"], "works": len(v["works"])} for k, v in ranked[:n]]
    rest = ranked[n:]
    if rest:
        out.append({"label": f"{len(rest)} other", "rest": True, "paid_rs": sum(v["paid_rs"] for _, v in rest),
                    "works": len(set().union(*(v["works"] for _, v in rest)))})
    return {"total_rs": sum(r["rs"] for r in rows), "kinds": len(agg), "rows": out}


def story_facts(works, money_rows, signed):
    """The start page's money story: where it came from, and who approved it."""
    ws = list(works.values())
    seen = [w for w in ws if w["key"] in signed]
    return {
        "categories": top_rest(money_rows, "category"),
        "heads": top_rest(money_rows, "head"),
        # Parks only, by budget head (N17). fy: the FY parts of each head's job numbers.
        "park_heads": {**top_rest([r for r in money_rows if r["sector"] == "parks"], "head", n=3),
                       "fy": {h: sorted({works[r["work"]]["job"][4:6] for r in money_rows
                                         if r["sector"] == "parks" and r["head"].split(":")[0] == h})
                              for h in ("P3877", "P3918")}},
        "signed_by": {"works": len(ws), "read": len(seen),
                      "by": Counter(signed[w["key"]] for w in seen).most_common(),
                      "by_sector": {s_: sum(1 for w in seen if w["sector"] == s_) for s_ in sorted({w["sector"] for w in ws})}},
    }


def promise_facts():
    """Budget promises vs tenders, as published in NUMBERS.md (N11). Not human-reviewed."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("check_numbers", HERE / "pipeline" / "check_numbers.py")
    cn = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cn)
    E = cn.EXPECTED
    v = {i: n for i, _, n in cn.N11_VERDICTS}
    return {"promises": E["N11 budget works promises, five speeches"],
            "tendered": E["N11l promises with a tender of some kind"],
            "named_or_same_kind": v["N11a"] + v["N11b"],
            "before_speech_only": v["N11d"], "recalled": v["N11f"],
            "none_found": v["N11h"], "not_tender_item": v["N11i"], "too_broad": v["N11j"],
            "by_gba_bsmile_bbmp": E["N11m of which tendered by GBA, B-SMILE or BBMP"],
            "cr_before_speech_only": E["N11n Rs crore promised, tendered before the speech only"],
            "cr_recalled": E["N11o Rs crore promised, tendered then recalled"],
            "cr_none_found": E["N11p Rs crore promised, no tender found"],
            "park_tenders_recalled": E["N11q park-maintenance tenders since 1 Apr 2026, recalled"],
            "reviewed_by_person": False, "ids": "N11, N11a-q"}


def bsmile_facts(tn):
    """B-SMILE (Bengaluru Smart Infrastructure Limited) tenders on KPPP, from the Tendersir copy."""
    b = tn[tn.department == "Bengaluru Smart Infrastructure Limited"]
    st = b.status.astype(str).str.upper()
    return {"tenders": len(b), "awarded": int((st == "AWARDED").sum()),
            "recalled": int((st == "RECALLED").sum()),
            "first": str(b.publishedDate.min())[:10], "last": str(b.publishedDate.max())[:10],
            "as_of": AWARDS_TO, "ids": "N13, N13a, N13b"}


def pace_facts(works):
    """Typical waits for the work page's "How long it took" (17 Nov 2026).
    Two waits, per sector, from every work with both dates: tender published
    to work order ("tw"), and work order to final bill ("wf"). p50 and p75 in
    days. The page uses a sector's figures only when n >= 30, else all works.
    Arithmetic on recorded dates only; never set beside the time allowed."""
    from datetime import date as _d
    def days(a, b):
        try:
            return (_d.fromisoformat(b) - _d.fromisoformat(a)).days
        except ValueError:   # an impossible date read from a scan (e.g. 30 Feb)
            return None
    acc = defaultdict(lambda: {"tw": [], "wf": []})
    for w in works.values():
        ev = w["events"]
        first = lambda t: min((e["date"] for e in ev if e["type"] == t and e["date"]), default=None)
        tp, wo = first("tender"), first("work_order")
        fin = max((e["date"] for e in ev if e["type"] == "bill" and e["date"] and "final" in e["label"].lower()), default=None)
        for g in (w["sector"], "all"):
            if tp and wo and wo >= tp and days(tp, wo) is not None:
                acc[g]["tw"].append(days(tp, wo))
            if wo and fin and fin >= wo and days(wo, fin) is not None:
                acc[g]["wf"].append(days(wo, fin))
    q = lambda a, p: a[min(len(a) - 1, int(p * len(a)))]
    out = {}
    for g, o in acc.items():
        out[g] = {}
        for k, a in o.items():
            a.sort()
            out[g][k] = {"n": len(a), "p50": q(a, .5), "p75": q(a, .75)} if a else None
    return out


def answer_facts(works):
    """City-wide figures that the question pages quote."""
    ws = list(works.values())
    paid_on = [e["date"] for w in ws for e in w["events"] if e["type"] == "bill" and e["date"]]
    heads = defaultdict(lambda: {"works": 0, "paid_rs": 0})
    for w in ws:
        for h in w["budget_heads"] or []:
            if not h.get("code"):
                continue
            x = heads[h["code"]]
            x.update(code=h["code"], official=h["official"], plain=h.get("plain"))
            x["works"] += 1
            x["paid_rs"] += w["paid_rs"]
    # Amrutha Nagarothana is head P3877. Other "Nagarothana" heads (CM Nava
    # Nagarothana) are a different allocation and are counted apart.
    amr = [w for w in ws if any(h.get("code") == "P3877" for h in w["budget_heads"] or [])]
    nava = [w for w in ws if w not in amr and any(h.get("nagarothana") for h in w["budget_heads"] or [])]
    return {
        "bills_from": min(paid_on),
        "contractor_names": len({w["contractor"] for w in ws if w["contractor"]}),
        "tender_linked": sum(1 for w in ws if w["tender"]),
        "dlp_known": sum(1 for w in ws if w["dlp_to"]),
        # Works whose repair period ends on or after the build date. The
        # browser keeps only those still running on the day it is opened.
        "repair": sorted(({"key": w["key"], "title": w["title"], "sector": w["sector"],
                           "contractor": w["contractor"], "dlp_to": w["dlp_to"], "finish": w["finish"]}
                          for w in ws if w["dlp_to"] and w["dlp_to"] >= TODAY), key=lambda x: x["dlp_to"]),
        "budget_heads": sorted(heads.values(), key=lambda x: -x["paid_rs"])[:6],
        "origin": {
            "read": sum(1 for w in ws if w["sector"] == "roads" and w["sanction_read"]),
            "roads": sum(1 for w in ws if w["sector"] == "roads"),
            "by": Counter(o["label"] for w in ws for o in w["origin"]).most_common(),
            "stated": sum(1 for w in ws if w["origin"]),
        },
        "nagarothana": {
            "works": sum(1 for w in amr), "paid_rs": sum(w["paid_rs"] for w in amr),
            "by_sector": Counter(w["sector"] for w in amr),
            "top": [{"key": w["key"], "title": w["title"], "sector": w["sector"], "paid_rs": w["paid_rs"],
                     "contractor": w["contractor"], "contractor_cut": w["contractor_cut"]}
                    for w in sorted(amr, key=lambda w: -w["paid_rs"])[:10]],
            "nava_works": len(nava), "nava_paid_rs": sum(w["paid_rs"] for w in nava),
        },
    }

def main():
    held = set(held_jobs())
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "ward").mkdir(parents=True)
    (OUT / "work").mkdir()
    (OUT / "learn").mkdir()

    # --- which jobs, which sector -------------------------------------
    jl = pd.read_csv(JOB_LIST, dtype=str)
    cats = pd.read_csv(CATEGORIES, dtype=str).set_index("job_number")
    jl["category"] = jl.job_number.map(cats.category)
    jl["sector"] = jl.category.map(SECTOR_OF)
    roads_mask = jl.status.isin(["Road", "Mixed road package"])
    jl.loc[roads_mask, "sector"] = "roads"
    nxt = pd.read_csv(SECTOR_LIST, dtype=str).set_index("job_number").primary_sector.map(SECTOR_NEXT)
    fill = jl.sector.isna()
    jl.loc[fill, "sector"] = jl.loc[fill, "job_number"].map(nxt)
    # Jobs the 31 Oct list puts outside the site's sectors but the 8 Nov list
    # calls parks or lakes fell between the two lists (26 jobs, found 20 Nov 2026).
    # Take parks and lakes from the 8 Nov list for those. Hand fixes still apply.
    late = pd.read_csv(SECTOR_LIST, dtype=str).set_index("job_number").primary_sector.map(SECTOR_OF)
    fill = jl.sector.isna()
    jl.loc[fill, "sector"] = jl.loc[fill, "job_number"].map(late.where(late.isin(["parks", "lakes"])))
    # A job number shared by two works keeps its place even when the job's
    # sector is off the site: each work is read on its own below (twin_sectors.py).
    twin = jl.ward_scheme.fillna("").str.contains(r"\|\|")
    on_road_list = set(jl.job_number[roads_mask])
    jl = jl[(jl.sector.notna() | twin) & ~jl.job_number.isin(held)].copy()
    n_by_sector = jl.sector.value_counts().to_dict()
    print("jobs:", n_by_sector)
    assert n_by_sector.get("roads", 0) + len(held & set(jl.job_number)) >= 2133 - len(held), n_by_sector
    jobs = set(jl.job_number)

    # --- bills -----------------------------------------------------------
    pay = pd.read_parquet(PAYMENTS, columns=[
        "job_number", "work_description", "contractor_name", "gross_amount", "rtgs_date",
        "rtgs_number", "bill_type", "budget_head", "category", "approver_name", "approval_date",
        "ward_scheme", "ward_number", "ward_name", "zone", "files", "work_order_date"])
    # Aug-Oct 2026 bills for works already on the site (24 Nov 2026, Mridhula:
    # existing works only). Built by pipeline/pay_aug_oct26/site_bills.py.
    if AUG_OCT.exists():
        extra = pd.DataFrame(json.loads(AUG_OCT.read_text()))
        pay = pd.concat([pay, extra[[c for c in pay.columns if c in extra.columns]]], ignore_index=True)
    pay = pay[pay.job_number.isin(jobs)].copy()
    pay["gross"] = pd.to_numeric(pay.gross_amount, errors="coerce").fillna(0).round().astype("int64")
    pay["paid_on"] = pay.rtgs_date.map(iso)
    pay = pay.drop_duplicates(["job_number", "bill_type", "gross", "paid_on", "rtgs_number"])
    bills_by = {j: g.sort_values("paid_on", na_position="last") for j, g in pay.groupby("job_number")}

    # --- extracted documents (roads) -------------------------------------
    def load_csv(name):
        d = pd.read_csv(EXTRACTED / f"{name}.csv", dtype=str)
        out = defaultdict(list)
        for r in d.to_dict("records"):
            out[r["job_number"]].append(r)
        return out
    rh, cc, sn, wo, ag = (load_csv(n) for n in ["01_road_history", "02_completion_certificate",
                                                 "03_sanction", "04_work_order_wo7", "05_agreement_wo6"])
    # Work orders that are the DPR / PMC consultant's, not the road contractor's.
    wo_consult = consultant_work_orders(
        *(pd.read_csv(EXTRACTED / f"{n}.csv", dtype=str)
          for n in ["04_work_order_wo7", "02_completion_certificate", "05_agreement_wo6"]),
        pay.groupby("job_number").gross.sum())
    # Hand fixes to "who asked for it", read by eye (pipeline/origin_corrections.json, 19 Nov 2026).
    for fx in json.loads((HERE / "pipeline" / "origin_corrections.json").read_text())["corrections"]:
        for x in sn.get(fx["job"], []):
            if x.get("filename") == fx["file"] and s(x.get("request_source")) == fx["was"]:
                x["request_source"] = None
    # The two-pass re-read replaces the first read on every paper it covers:
    # its group, and its quote from the page as the reason. A paper counts only
    # when both passes agree (same rule as verdict() in run_origin_reread.py).
    reread = {(r["job"], r["filename"]): r for r in json.loads(
        (HERE / "pipeline/origin_reread/state_labelled.json").read_text()).values()}
    for rows in sn.values():
        for x in rows:
            r = reread.get((x.get("job_number"), x.get("filename")))
            if r is None:
                continue
            a, b = r.get("a") or {}, r.get("b") or {}
            ok = r.get("status") == "ok" and "group" in a and (
                (a["group"] == "not_stated" and b.get("group") == "not_stated")
                or (b.get("quote_found") == "yes" and b.get("agree_with_group") and b.get("group") == a["group"]))
            x["request_source"] = REREAD_SOURCE[a["group"]] if ok else None
            x["request_reference"] = None
            x["reason_text"] = (a.get("quote_english") or None) if ok and x["request_source"] else None
    delivery = {r["job_number"]: r for r in json.loads(DELIVERY.read_text())}

    # Every contractor name we hold, uncut where possible, to complete names
    # the payment system cut. Indexed by the first 12 letters.
    name_pool = defaultdict(set)
    names = [clean_contractor(n) for n in pay.contractor_name.dropna().unique() if not is_cut(n)]
    names += [x.get(c) for d, c in ((ag, "contractor_name"), (wo, "contractor"), (cc, "contractor_name"))
              for rows in d.values() for x in rows]
    for n in names:
        n = _tidy(n)
        if len(_norm_name(n)) > NAME_CAPS[0]:
            name_pool[_norm_name(n)[:12]].add(n)

    # --- parks and lakes reads ----------------------------------------------
    pstate = defaultdict(list)
    # Drains, streetlights and water (pipeline/sectors_next) use the same
    # prompts, loop and file shapes as parks and lakes, so they merge here.
    for src in (PARKS, SECTORS_NEXT):
        for v in json.loads((src / "state.json").read_text()).values():
            if v.get("read") == "ok" and v.get("doc"):
                pstate[v["job"]].append(v)
    plinks = {**json.loads((SECTORS_NEXT / "tender_links.json").read_text()),
              **json.loads((PARKS / "tender_links.json").read_text())}
    lakes = json.loads((PARKS / "lakes.json").read_text())
    lake_of = {j: L["name"] for L in lakes["lakes"] for j in L["jobs"]}

    # --- tenders (published / awarded dates, KPPP slug) ----------------------
    tn = pd.read_parquet(TENDERS, columns=["tenderNumber", "slug", "publishedDate", "awardedDate",
                                           "status", "biddersJson", "title", "department",
                                           "value", "estimatedValue"])
    tn["base"] = tn.tenderNumber.str.replace(r"/CALL-?\d+$", "", regex=True)
    tlast = tn.sort_values("publishedDate").groupby("base").tail(1).set_index("base")
    tfirst = tn.sort_values("publishedDate").groupby("base").head(1).set_index("base")

    # --- wards -------------------------------------------------------------
    ov = json.loads(OVERLAP.read_text())
    g369 = json.loads(WARD369.read_text())["features"]

    def wkey(p):
        return f"{corp_key(p['Corporation'])}-{int(p['ward_id'])}"
    # ward_overlap.json keys new wards as "Corporation|ward_id"
    ovkey_to_w = {f"{p['Corporation']}|{p['ward_id']}": wkey(p) for p in (f["properties"] for f in g369)}

    def places(scheme, number):
        """[(ward_key, pct_of_old)] for an old ward, or [] for none/special."""
        if scheme not in ("198", "243", "225"):
            return []
        try:
            n = str(int(float(number)))
        except (TypeError, ValueError):
            return []
        row = ov["old_wards"].get(scheme, {}).get(n)
        return [(ovkey_to_w[p["new"]], p["pct_of_old"]) for p in row["parts"]] if row else []

    # ---------------------------------------------------------------- works
    works, rows_by_ward = {}, defaultdict(list)
    money_rows, signed = [], {}     # for the start page's money story
    city = defaultdict(lambda: Counter())
    expanded = []
    for r in jl.to_dict("records"):
        sch = s(r.get("ward_scheme")) or ""
        if "||" not in sch:
            expanded.append((r["job_number"], r, bills_by.get(r["job_number"])))
            continue
        # One job number, two works on different ward maps. The bills say
        # which map each belongs to, so split them into one record each.
        parts = [x.strip() for x in sch.split("||")]
        names = [x.strip() for x in (s(r.get("ward_name")) or "").split("||")]
        zones = [x.strip() for x in (s(r.get("zone")) or "").split("||")]
        b_all = bills_by.get(r["job_number"])
        for i, sc in enumerate(parts):
            rr = dict(r, ward_scheme=sc, ward_name=names[i] if i < len(names) else None,
                      zone=zones[i] if i < len(zones) else zones[0] if zones else None,
                      key_warning=f"This job number is used by {len(parts)} works on different ward maps "
                                  f"({', '.join(parts)}). Bills are split by the ward map printed on each bill. "
                                  "Documents may belong to either work.")
            bb = b_all[b_all.ward_scheme.astype(str) == sc] if b_all is not None else None
            expanded.append((f"{r['job_number']}~{sc}", rr, bb if bb is not None and len(bb) else None))
    fix = pd.read_csv(SECTOR_OVERRIDES, dtype=str).set_index("key").sector.to_dict()
    site_sectors = {"roads", "parks", "lakes", "drains", "streetlights", "water"}
    off_site, twin_log = [], []
    for key, r, b in expanded:
        j, sector = r["job_number"], r["sector"] if isinstance(r["sector"], str) else None
        if "~" in key:
            # Two works, one job number: each gets the sector of its own bills.
            was = sector
            sector, how, why = work_sector(b, s(r.get("ward_name")), sector, j in on_road_list)
            twin_log.append({"key": key, "job_sector": was or "", "work_sector": sector or "(off the site)",
                             "method": how, "reader_said": why, "hand_fix": fix.get(key, "")})
        sector = fix.get(key, sector)
        # A hand fix can move a work to a sector the site does not cover yet
        # (e.g. buildings). Such a work leaves the site.
        if sector not in site_sectors:
            off_site.append(key)
            continue
        paid = b[b.paid_on.notna()] if b is not None else None
        title_recorded = short_title(s(b.work_description.dropna().iloc[0]) if b is not None and b.work_description.notna().any() else "")
        title = display_title(title_recorded)  # typos and case only; title_clean.py
        # The main payee: the one paid the most. A job's first bill is often a
        # small one, to a consultant or a side contractor.
        raw_c = b.groupby("contractor_name").gross.sum().idxmax() if b is not None and b.contractor_name.notna().any() else None
        contractor, contractor_from, contractor_cut = full_contractor(raw_c, (
            [(x.get("contractor_name"), "agreement") for x in ag.get(j, [])]
            + [(x.get("contractor"), "work order") for x in wo.get(j, [])]
            + [(x.get("contractor_name"), "completion certificate") for x in cc.get(j, [])]), name_pool)
        ev, missing = [], []

        # sanction
        if sector == "roads":
            got = [x for x in first_read(sn, j, ["sanction_date"]) if s(x.get("is_this_jobs_work")) != "no"]
            got.sort(key=lambda x: s(x.get("is_this_jobs_work")) != "yes")
            if got:
                x = got[0]
                ev.append(event("sanction", iso(x.get("sanction_date")), "Sanctioned (permission to spend)",
                                value=None, source=doc_source(x.get("slot"), x.get("filename"), x.get("url")),
                                method="read by a model from the sanction order",
                                confidence=s(x.get("pick_confidence")),
                                rev=review(ai=True, check="document is this job's work" if s(x.get("is_this_jobs_work")) == "yes" else None),
                                note=s(x.get("sanctioning_authority"))))
            else:
                missing.append(("sanction", "no sanction order read"))
        else:
            got = [v for v in pstate.get(j, []) if v["slot"] == "WO-2" and iso(v["doc"].get("sanction_date"))]
            if got:
                v = got[0]
                ev.append(event("sanction", iso(v["doc"]["sanction_date"]), "Sanctioned (permission to spend)",
                                value=rupees(v["doc"].get("sanctioned_amount")),
                                source=doc_source("WO-2", v.get("filename"), v.get("url")),
                                method="read by a model from the administrative sanction", rev=review(ai=True)))
            else:
                missing.append(("sanction", "no sanction date read"))

        # tender
        tender_no, tmeth, tconf = None, None, None
        if sector == "roads":
            for src in (rh, cc, sn, wo, ag):
                for x in src.get(j, []):
                    if s(x.get("tender_number")):
                        tender_no, tmeth, tconf = s(x["tender_number"]), s(x.get("tender_method")), s(x.get("tender_confidence"))
                        break
                if tender_no:
                    break
        elif plinks.get(j):
            t0 = plinks[j][0]
            tender_no, tmeth, tconf = t0["tender_number"], t0.get("method"), t0.get("confidence")
        if tender_no:
            base = re.sub(r"/CALL-?\d+$", "", tender_no)
            tf = tfirst.loc[base] if base in tfirst.index else None
            tl = tlast.loc[base] if base in tlast.index else None
            src = {"slot": None, "document": "KPPP tender record", "file": tender_no,
                   "url": KPPP_URL + tl.slug if tl is not None and s(tl.slug) else None}
            if tf is not None and iso(tf.publishedDate):
                ev.append(event("tender", iso(tf.publishedDate), "Tender published", source=src,
                                method=tmeth, confidence=tconf,
                                rev=review(ai="model" in (tmeth or "").lower() or "WO-" in (tmeth or ""),
                                           check="tender number found in KPPP"),
                                note=tender_no))
            if tl is not None and iso(tl.awardedDate):
                ev.append(event("award", iso(tl.awardedDate), "Tender awarded", source=src,
                                method="KPPP award date", confidence=tconf,
                                rev=review(check="tender number found in KPPP"), note=tender_no))
        else:
            missing.append(("tender", "no tender linked; this does not mean the work skipped tendering"))

        # work order
        wo_date = None
        if sector == "roads":
            got = [x for x in first_read(wo, j, ["wo_date"]) if (j, x.get("filename")) not in wo_consult]
            if got:
                x = got[0]
                wo_date = iso(x.get("wo_date"))
                ok = s(x.get("job_on_page_matches")) == "True"
                ev.append(event("work_order", wo_date, "Work order issued",
                                value=rupees(x.get("approved_amount_rs")),
                                source=doc_source("WO-7", x.get("filename")),
                                method="read by a model from the work order",
                                rev=review(ai=True, check="job number on the page matches" if ok else None),
                                note=s(x.get("work_order_number.1"))))
        else:
            got = [v for v in pstate.get(j, []) if v["slot"] == "WO-7" and iso(v["doc"].get("work_order_date"))]
            if got:
                v = got[0]
                wo_date = iso(v["doc"]["work_order_date"])
                ev.append(event("work_order", wo_date, "Work order issued",
                                value=rupees(v["doc"].get("tender_approved_amount")),
                                source=doc_source("WO-7", v.get("filename"), v.get("url")),
                                method="read by a model from the work order", rev=review(ai=True),
                                note=s(v["doc"].get("work_order_number"))))
        if not wo_date:
            missing.append(("work_order", "no work order read"))

        # agreement
        period, dlp_len = None, None
        if sector == "roads":
            # A DPR / PMC consultant's agreement is not the road contract.
            got = [x for x in first_read(ag, j, ["agreement_date"])
                   if not is_consultant_report(x.get("work_name_on_page"))]
            # A hand reading (pipeline/agreement_corrections.json, read_by
            # "human, <date> (wins over model rows)") wins over model rows.
            # It carries no file name or periods, so take those from the model
            # read of the same paper (same agreement date), when there is one.
            hand = [x for x in got if s(x.get("read_by") or "").startswith("human")]
            human_on = None
            if hand:
                h = hand[0]
                same = [x for x in got if x is not h and x.get("agreement_date") == h.get("agreement_date")]
                x = {**(same[0] if same else {}), **{k: v for k, v in h.items() if s(v)}}
                m = re.search(r"\d{4}-\d{2}-\d{2}", s(h.get("read_by")) or "")
                human_on = m.group(0) if m else None
                got = [x]
            if got:
                x = got[0]
                human = s(x.get("read_by") or "").startswith("human")
                period, dlp_len = s(x.get("completion_period")), s(x.get("defect_liability_period"))
                other = page_names_other_job(j, x.get("job_number_on_page"))
                ev.append(event("agreement", iso(x.get("agreement_date")), "Agreement signed",
                                value=rupees(x.get("agreement_value")),
                                source=doc_source("WO-6", x.get("filename"), x.get("url")),
                                method="read by a person" if human else "read by a model from the agreement",
                                rev=review(ai=not human, check=None if other else "page does not name another job",
                                           human=human, on=human_on if human else None),
                                note="; ".join(p for p in [f"time allowed: {period}" if period else None,
                                                           f"repair period: {dlp_len}" if dlp_len else None,
                                                           "the page names a different job number" if other else None] if p) or None))
        else:
            got = [v for v in pstate.get(j, []) if v["slot"] == "WO-6" and iso(v["doc"].get("agreement_date"))]
            if got:
                v = got[0]
                ev.append(event("agreement", iso(v["doc"]["agreement_date"]), "Agreement signed",
                                value=rupees(v["doc"].get("agreement_value")),
                                source=doc_source("WO-6", v.get("filename"), v.get("url")),
                                method="read by a model from the agreement", rev=review(ai=True)))

        # start and completion
        finish, finish_src = None, None
        if sector == "roads":
            good = [x for x in first_read(cc, j, ["completion_date"])
                    if not page_names_other_job(j, x.get("job_number_on_page"))
                    and not is_consultant_report(x.get("work_name_on_page"))]
            if good:
                x = max(good, key=lambda x: iso(x.get("completion_date")) or "")
                finish, finish_src = iso(x.get("completion_date")), x
            d = delivery.get(j, {})
            if d.get("start"):
                ev.append(event("start", d["start"], "Work started",
                                source=doc_source("WB-CC" if d.get("start_source") == "completion_certificate" else "WO-7"),
                                method=f"from the {str(d.get('start_source', '')).replace('_', ' ')}",
                                rev=review(ai=True, check="start is before finish")))
        else:
            good = [v for v in pstate.get(j, []) if v["slot"] == "WB-CC" and iso(v["doc"].get("completion_date"))]
            if good:
                v = good[0]
                finish = iso(v["doc"]["completion_date"])
                finish_src = {"filename": v.get("filename"), "url": v.get("url"),
                              "final_cost": v["doc"].get("final_cost")}
                if iso(v["doc"].get("commencement_date")):
                    ev.append(event("start", iso(v["doc"]["commencement_date"]), "Work started",
                                    source=doc_source("WB-CC", v.get("filename"), v.get("url")),
                                    method="read by a model from the completion certificate", rev=review(ai=True)))
        if finish:
            ev.append(event("completion", finish, "Completion certified",
                            value=rupees(finish_src.get("final_cost")),
                            source=doc_source("WB-CC", finish_src.get("filename"), finish_src.get("url")),
                            method="read by a model from the completion certificate",
                            rev=review(ai=True, check="page does not name another job")))
        else:
            missing.append(("completion", "no completion certificate date read"))

        # bills
        gross_paid = 0
        heads = {}
        if b is not None:
            for x in b.to_dict("records"):
                code, official = split_budget_head(x.get("budget_head"))
                if code or official:
                    heads.setdefault(code or official, {"code": code, "official": official,
                                                        "plain": BUDGET_HEADS.get(code),
                                                        "nagarothana": bool(re.search(r"nagarothana|nagarotthana", official or "", re.I))})
                if x["paid_on"]:
                    gross_paid += int(x["gross"])
                    money_rows.append({"work": key, "sector": sector, "rs": int(x["gross"]),
                                       "category": re.sub(r"\s+", " ", s(x.get("category")) or "") or "Category not printed",
                                       "head": (f"{code}: {BUDGET_HEADS[code]}" if code in BUDGET_HEADS else
                                                f"{code}: {official}" if code and official else code or official or "Head not printed")})
                ev.append(event("bill", x["paid_on"], f"Bill paid ({s(x.get('bill_type')) or 'bill'})" if x["paid_on"]
                                else f"Bill raised, not yet paid ({s(x.get('bill_type')) or 'bill'})",
                                value=int(x["gross"]) or None,
                                source={"slot": None, "document": "BBMP IFMS payment record", "file": s(x.get("rtgs_number")), "url": None},
                                method="payment record", rev=review(check="amount and date from the payments table")))

        # DLP
        dlp_to, dlp_src, dlp_from = None, None, None
        if sector == "roads":
            got = first_read(rh, j, ["dlp_to"])
            if got:
                dlp_from, dlp_to, dlp_src = iso(got[0].get("dlp_from")), iso(got[0].get("dlp_to")), "documented"
                rhx = got[0]
            d = delivery.get(j, {})
            if not dlp_to and d.get("dlp_to") and d.get("dlp_source") == "estimated":
                dlp_to, dlp_src = d["dlp_to"], "calculated"
        dlp_note = None
        if dlp_to:
            start = dlp_from or finish
            bad = (date.fromisoformat(dlp_to) - date.fromisoformat(start) > MAX_DLP or dlp_to < start) if start and dlp_from \
                else date.fromisoformat(dlp_to) - date.fromisoformat(start or TODAY) > MAX_DLP
            if bad:
                missing.append(("dlp", f"repair period dates read from the document are not plausible "
                                       f"({dlp_from or '?'} to {dlp_to}), so we do not use them"))
                dlp_to = dlp_from = dlp_src = None
            elif finish and dlp_to < finish:
                dlp_note = "This end date is before the completion date on the certificate. The documents disagree."
        if dlp_to:
            rh_file = s(rhx.get("source_file")) if dlp_src == "documented" else None
            # source_file is a sheet id (job__n) unless it carries a BBMP slot prefix
            rh_file = rh_file if rh_file and rh_file.startswith("WB-RH") else None
            src = ({"slot": "WB-RH", "document": "Road History", "file": rh_file,
                    "url": FILES_URL + urllib.parse.quote(rh_file) if rh_file else None} if dlp_src == "documented"
                   else {"slot": None, "document": "Calculated: completion date + agreement's repair period", "file": None, "url": None})
            if dlp_from:
                ev.append(event("dlp_from", dlp_from, "Repair period starts", source=src,
                                method="printed on the Road History sheet, read by a model", rev=review(ai=True)))
            ev.append(event("dlp_to", dlp_to, "Repair period ends", source=src,
                            method="printed on the Road History sheet, read by a model" if dlp_src == "documented"
                            else "calculated, not printed", rev=review(ai=True, check="date arithmetic" if dlp_src == "calculated" else None),
                            note=dlp_note))
        elif not any(m[0] == "dlp" for m in missing):
            missing.append(("dlp", "repair period dates not known"))

        # status
        if finish and dlp_to and dlp_to >= TODAY:
            status = "guarantee"
        elif finish:
            status = "finished"
        else:
            status = "paid"

        # place
        scheme, number = s(r.get("ward_scheme")), s(r.get("ward_number"))
        pl = places(scheme, number)
        single = pl[0][0] if pl and pl[0][1] >= SINGLE_PCT else None
        ev = [e for e in ev if e["date"] or e["type"] == "bill"]
        ev.sort(key=lambda e: (e["date"] or "9999", e["type"]))

        rec = {
            "key": key, "job": j, "sector": sector, "title": title or "(no description on the bill)",
            **({"title_recorded": title_recorded} if title != title_recorded else {}),
            "category": r.get("category"), "status": status, "contractor": contractor,
            "contractor_from": contractor_from, "contractor_cut": contractor_cut,
            "paid_rs": gross_paid, "bills": int(b.paid_on.notna().sum()) if b is not None else 0,
            "unpaid_bills": int(b.paid_on.isna().sum()) if b is not None else 0,
            "finish": finish, "dlp_to": dlp_to, "dlp_source": dlp_src,
            "time_allowed": period, "repair_period": dlp_len,
            "tender": {"number": tender_no, "method": tmeth, "confidence": tconf} if tender_no else None,
            "budget_heads": list(heads.values()),
            "origin": origin_of(sn.get(j, [])) if sector == "roads" else [],
            "sanction_read": sector == "roads" and any(x.get("read_status") == "read" and s(x.get("is_this_jobs_work")) == "yes" for x in sn.get(j, [])),
            "old_ward": {"scheme": scheme, "number": number, "name": s(r.get("ward_name")), "zone": s(r.get("zone"))},
            "wards": [{"ward": k, "pct": p} for k, p in pl], "in_ward": single,
            "department": scheme == "special",
            "lake": lake_of.get(j) if sector == "lakes" else None,
            "key_warning": s(r.get("key_warning")),
            "events": ev, "missing": [{"what": a, "why": b_} for a, b_ in missing],
            "documents": documents_for(b),
        }
        works[key] = rec
        if sector == "roads":
            sig = [s(x.get("sanctioning_authority")) for x in sn.get(j, [])
                   if x.get("read_status") == "read" and s(x.get("is_this_jobs_work")) == "yes"]
            if rec["sanction_read"]:
                signed[key] = signer_of(sig)
        else:
            docs = [v["doc"] for v in pstate.get(j, []) if v["slot"] == "WO-2" and v["doc"].get("document_type") != "other"]
            if docs:
                signed[key] = signer_of([s(d.get("sanctioning_authority") or d.get("sanction_authority") or d.get("sanction_ing_authority")) for d in docs])
        city[sector]["works"] += 1
        city[sector]["paid_rs"] += gross_paid
        city[sector][status] += 1
        city[sector][f"paid_rs_{status}"] += gross_paid      # for the /big sankey
        for k, p in pl:
            rows_by_ward[k].append(key)

    # ---------------------------------------------------------------- write works
    # Document amounts that cover a package of several works: note them on
    # the timeline event, with the other works (pipeline/package_check.py).
    # Amounts read 100x too high (decimal point dropped) first, so the
    # package check sees the corrected amounts (pipeline/amount_corrections.json).
    apply_amount_corrections(works)
    add_package_notes(works)
    for k, w in works.items():
        dump(OUT / "work" / f"{fname(k)}.json", w)

    # ---------------------------------------------------------------- wards
    wards = []
    for f in g369:
        p = f["properties"]
        k = wkey(p)
        ids = rows_by_ward.get(k, [])
        rows, sect, partial = [], defaultdict(lambda: Counter()), Counter()
        for j in ids:
            w = works[j]
            share = next(x["pct"] for x in w["wards"] if x["ward"] == k)
            # A work's old ward is placed by area. Its money counts towards this
            # ward's totals only when this ward holds most of the old ward
            # (MAJORITY_PCT). Otherwise it is listed with its full package value
            # and kept out of the totals: that value is not this ward's spending.
            majority = share > MAJORITY_PCT
            rows.append({"key": j, "job": w["job"], "sector": w["sector"], "title": w["title"], "status": w["status"],
                         "contractor": w["contractor"], "contractor_cut": w["contractor_cut"], "paid_rs": w["paid_rs"], "finish": w["finish"],
                         "dlp_to": w["dlp_to"], "dlp_source": w["dlp_source"], "in_ward": w["in_ward"] == k,
                         "share": share, "majority": majority, "old_ward": w["old_ward"], "lake": w["lake"]})
            if not majority:
                partial["works"] += 1
                partial["paid_rs"] += w["paid_rs"]
                continue
            sect[w["sector"]]["works"] += 1
            sect[w["sector"]]["paid_rs"] += w["paid_rs"]
            sect[w["sector"]][w["status"]] += 1
        rows.sort(key=lambda x: (-x["paid_rs"]))
        ovk = f"{p['Corporation']}|{p['ward_id']}"
        old = []
        for scheme, ws in ov["old_wards"].items():
            for n, row in ws.items():
                for part in row["parts"]:
                    if part["new"] == ovk:
                        old.append({"scheme": scheme, "number": n, "name": row["ward_name"],
                                    "pct_of_old": part["pct_of_old"], "pct_of_new": part["pct_of_new"]})
        old.sort(key=lambda x: (x["scheme"], -x["pct_of_new"]))
        name = re.sub(r"^\d+\s*-\s*", "", p["ward_name"]).strip()
        info = {"key": k, "corp": corp_key(p["Corporation"]), "id": int(p["ward_id"]), "name": name,
                "name_kn": re.sub(r"^\d+\s*-\s*", "", p.get("ward_name_kn") or "").strip() or None,
                "ac": p.get("Assembly") or p.get("ac"), "zone": p.get("zone_name"),
                "area_km2": ov["new_wards"].get(ovk, {}).get("area_km2"),
                "sectors": {sc: dict(c) for sc, c in sect.items()},
                "partial": {"works": partial["works"], "package_rs": partial["paid_rs"]}, "old_wards": old}
        dump(OUT / "ward" / f"{k}.json", {**info, "works": rows})
        wards.append(info)
    wards.sort(key=lambda w: (w["corp"], w["id"]))

    # old ward names for search
    oldidx = [{"scheme": sc, "number": n, "name": row["ward_name"],
               "wards": [ovkey_to_w[p["new"]] for p in row["parts"]]}
              for sc, ws in ov["old_wards"].items() for n, row in ws.items()]
    dump(OUT / "wards.json", {"wards": wards, "old": oldidx})

    # map lines: Road History segments, only for works that have them
    seg_by_job = defaultdict(list)
    for road in json.loads((HERE / "data/roads.json").read_text())["roads"]:
        for g in road.get("geometry") or []:
            seg = [[round(g["a"][0], 5), round(g["a"][1], 5)], [round(g["b"][0], 5), round(g["b"][1], 5)]]
            if seg not in seg_by_job[g["job"]]:
                seg_by_job[g["job"]].append(seg)
    (OUT / "lines").mkdir()
    for k, ids in rows_by_ward.items():
        lines = {works[i]["job"]: seg_by_job[works[i]["job"]] for i in ids if seg_by_job.get(works[i]["job"])}
        if lines:
            dump(OUT / "lines" / f"{k}.json", lines)

    # simplified outlines
    shapes = {}
    for f in g369:
        polys = f["geometry"]["coordinates"] if f["geometry"]["type"] == "MultiPolygon" else [f["geometry"]["coordinates"]]
        shapes[wkey(f["properties"])] = [[[[round(x, 4), round(y, 4)] for x, y, *_ in ring[::max(1, len(ring) // 60)] + [ring[-1]]]
                                          for ring in poly[:1]] for poly in polys]
    dump(OUT / "wardshapes.json", shapes)

    # ---------------------------------------------------------------- coming up
    tg = {t["tender_number"]: t for t in json.loads((AWARDED / "targets.json").read_text())}
    per = {t["tender_number"]: t for t in json.loads((AWARDED / "tender_periods.json").read_text())}
    coming = defaultdict(list)
    # Ward per tender, inferred from its own place list. See place_awarded.py.
    from place_awarded import Placer, load_places, place_tender, METHOD as WARD_METHOD
    placer, tplaces = Placer(ovkey_to_w), load_places()
    for tno, t in tg.items():
        p_ = per.get(tno, {})
        base = re.sub(r"/CALL-?\d+$", "", tno)
        tl = tlast.loc[base] if base in tlast.index else None
        try:
            winner = json.loads(tl.biddersJson)[0] if tl is not None and s(tl.biddersJson) else None
        except (ValueError, IndexError):
            winner = None
        ck = corp_key(t["department"]) or ("bbmp" if "Mahanagara" in t["department"] else "gba")
        coming[ck].append({
            "tender": tno, "title": short_title(t["title"]), "sectors": t["sectors"],
            "issuer": t["department"], "published": t["published"], "awarded": t["awarded"],
            "contractor": winner, "value_rs": rupees(tl.value) if tl is not None else None,
            "files_read": tno in per,
            "completion_days": p_.get("completion_days"), "completion_text": p_.get("completion_text"),
            "completion_source": p_.get("completion_source"),
            "dlp_days": p_.get("dlp_days"), "kppp": KPPP_URL + tl.slug if tl is not None and s(tl.slug) else None,
            "start": None,
            "review": review(check="read by text search of KPPP tender files" if p_.get("completion_days") else None),
            **place_tender(placer, tplaces, tno, ck)})
    for v in coming.values():
        v.sort(key=lambda x: x["awarded"], reverse=True)
    dump(OUT / "coming.json", {"as_of": AWARDS_TO, "checked_to": TENDERS_CHECKED_TO, "copy": TENDERS_COPY, "window": "awarded 1 May - 31 Oct 2026",
                               "ward_method": WARD_METHOD, "corporations": coming})

    # ---------------------------------------------------------------- explainers
    learn = []
    for mdf in sorted(EXPLAINERS.glob("[0-9][0-9]_*.md")):
        slug = re.sub(r"^\d+_", "", mdf.stem).replace("_", "-")
        title, body = md_to_html(mdf.read_text())
        dump(OUT / "learn" / f"{slug}.json", {"slug": slug, "title": title, "html": body, "file": mdf.name})
        learn.append({"slug": slug, "title": title})

    # ---------------------------------------------------------------- meta + checks
    city_paid = sum(c["paid_rs"] for c in city.values())
    assert city_paid == sum(w["paid_rs"] for w in works.values())
    no_place = sum(1 for w in works.values() if not w["wards"])
    meta = {"built": TODAY, "bills_to": "2026-10-31", "tenders_as_of": TENDERS_CHECKED_TO, "awards_to": AWARDS_TO, "tenders_copy": TENDERS_COPY,
            "city": {k: dict(v) for k, v in city.items()}, "city_paid_rs": city_paid,
            "works_without_ward": no_place, "held_back_by_review": len(held),
            "learn": learn, **answer_facts(works), "pace": pace_facts(works),
            "story": {**story_facts(works, money_rows, signed),
                      "promises": promise_facts(), "bsmile": bsmile_facts(tn)},
            "sources": {"bills": "BBMP IFMS payments, bills to 31 Jul 2026; IFMS citizen page, bills 1 Aug - 31 Oct 2026 (pulled 16 Nov 2026), existing works only",
                        "job list": "road_job_list_v1 (frozen 28 Oct 2026) + job_categories_v1",
                        "documents": "BBMP IFMS uploaded documents, read by a model",
                        "tenders": "Tendersir copy of KPPP, 1 Nov 2026 (awards to 31 Oct); new tenders checked on KPPP to 8 Nov 2026; tender files from KPPP",
                        "wards": "GBA 369 wards (OpenCity 2025); old wards 198/243/225 by area overlap"}}
    assert meta["story"]["categories"]["total_rs"] == city_paid == meta["story"]["heads"]["total_rs"], "money story must add up to city paid"
    dump(OUT / "meta.json", meta)

    # privacy and shape checks over everything written
    bad = []
    for f in OUT.rglob("*.json"):
        t = f.read_text()
        if re.search(r"contractor_(mobile|email)|/WO-1[123]--|@[a-z0-9-]+\.(com|in)\b", t, re.I):
            bad.append(f.name)
    assert not bad, f"private data in {bad}"
    for w in works.values():
        for e in w["events"]:
            assert e["source"] is not None and "human_reviewed" in e["review"], (w["job"], e)

    sizes = sorted(((f.stat().st_size, f.relative_to(OUT)) for f in OUT.rglob("*.json")), reverse=True)
    print(f"works {len(works)}  by sector {dict(Counter(w['sector'] for w in works.values()))}")
    print(f"left the site (sector not on the site): {off_site}")
    tl = pd.DataFrame(twin_log)
    tl.to_csv(HERE / "data/lists/twin_work_sectors.csv", index=False)
    ch = tl[tl.job_sector != tl.work_sector]
    print(f"shared job numbers: {len(tl)} works, sector changed for {len(ch)}: "
          f"{dict(Counter(zip(ch.job_sector, ch.work_sector)).most_common(12))}")
    print(f"status {dict(Counter(w['status'] for w in works.values()))}")
    print(f"city paid Rs {city_paid:,}  works with no ward page {no_place}")
    print(f"coming up {sum(len(v) for v in coming.values())} in {dict((k, len(v)) for k, v in coming.items())}")
    print(f"files {len(sizes)}, total {sum(x for x, _ in sizes) // 1024} KB, largest {[(str(p), x // 1024) for x, p in sizes[:4]]}")

    import build_places  # place names from titles, for the ward page's place chips
    build_places.main()


def documents_for(b):
    """Document list from the bills' file names. Private slots dropped."""
    if b is None:
        return []
    seen, out = set(), []
    for raw in b.files.dropna():
        try:
            items = json.loads(raw)
        except ValueError:
            continue
        for it in items:
            name = it.get("name") or ""
            m = re.match(r"^(W[BO]|BA|Pmc)-([A-Za-z0-9]{0,9})-", name)
            slot = f"{m.group(1)}-{m.group(2)}".rstrip("-") if m else None
            if slot in PRIVATE_SLOTS or private_doc(name) or name in seen:
                continue
            seen.add(name)
            tail = re.sub(r"^[^-]+-[^-]*--?\d+-", "", name)
            out.append({"slot": slot, "type": SLOTS.get(slot, ("Other", ""))[0],
                        "file": name, "url": FILES_URL + urllib.parse.quote(name),
                        "looks_empty": bool(PLACEHOLDER.search(tail.rsplit(".", 1)[0]))})
    return out


def fname(key: str) -> str:
    """job~scheme -> file name. '~' is kept out of URLs."""
    return key.replace("~", "_")


def dump(path: Path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
