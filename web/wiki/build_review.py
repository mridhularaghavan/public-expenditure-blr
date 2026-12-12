#!/usr/bin/env python3
"""Internal review page: everything extracted for the 2,133 road jobs.

    python3 web/wiki/build_review.py

Run from public-expenditure. Writes web/wiki/review.html, one file, data
embedded. The live site serves it at /wiki/review (moved 12 Dec 2026).

Open to anyone with the link (agreed 30 Oct 2026); noindex, no password.
The page shows raw, unverified extraction. Do not link it from the site.

Reads:
    ped-map/data/lists/road_job_list_v1.csv     frozen v1 list (Road + Mixed)
    ped-map/data/lists/extracted/0*.csv          one CSV per document type,
                                                 from pipeline/export_doc_csvs.py

Flags are computed here, not stored. A flag means "look at this", not "wrong".
Nothing from WO-11/12/13 is read; export_doc_csvs.py does not export it.
"""
from __future__ import annotations

import csv
import difflib
import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path

import sys  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[2]))  # repo, for ped.config
from ped import config  # noqa: E402
from ped.privacy import mobile_only  # noqa: E402
TOP = config.DATA_DIR  # outside the repo; see ped/config.py
LISTS = config.REPO / "data" / "lists"
EXTRACTED = LISTS / "extracted"
OUT = config.REPO / "web" / "wiki" / "review.html"
TEMPLATE = config.REPO / "web" / "wiki" / "template.html"
WO_REG = TOP / "out" / "wo_register" / "work_order_register.csv"
WO7_LINKS = TOP / "out" / "wo_register" / "tender_links_wo7.csv"
# Road tenders by latest status, FY 2023-24 to 2025-26 (build_insights_v2.py).
TENDER_STATUS = config.REPO / "insights" / "data" / "breakdowns_v2.csv"

ROAD_STATUSES = {"Road", "Mixed road package"}
JOB_RE = re.compile(r"\d{3}-\d{2}-\d{6}")

# Key columns repeated on every row of every doc CSV. Held once per job.
KEYS = {"job_number", "work_name", "work_order_number",
        "tender_number", "tender_method", "tender_confidence", "read_status"}

DOCS = [
    ("rh", "Road History", "01_road_history.csv"),
    ("cc", "Completion certificate", "02_completion_certificate.csv"),
    ("san", "Sanction", "03_sanction.csv"),
    ("wo7", "Work order (WO-7)", "04_work_order_wo7.csv"),
    ("wo6", "Agreement (WO-6)", "05_agreement_wo6.csv"),
]

FLAGS = {
    "tender_low": "Tender link: low confidence",
    "tender_medium": "Tender link: medium confidence",
    "tender_multi": "More than one tender number",
    "page_job_differs": "Job number on page differs",
    "road_key_conflict": "Road key: sources conflict",
    "road_key_none": "Road key: none found",
    "key_warning": "Job has >1 office or ward scheme",
}


def read_rows(path: Path) -> tuple[list[str], list[list[str]]]:
    # csv.reader, not DictReader: 04_work_order_wo7.csv has work_order_number twice.
    with open(path, newline="", encoding="utf-8") as f:
        r = csv.reader(f)
        header = next(r)
        # A name seen twice is the document's own copy of a key column
        # (WO-6 prints tender_number; the key column is the job's link).
        seen = set()
        for i, h in enumerate(header):
            if h in seen:
                header[i] = h + "_on_page"
            seen.add(h)
        rows = list(r)
    # Never publish a phone number read into a contractor field.
    for i, h in enumerate(header):
        if h.startswith("contractor"):
            for row in rows:
                if i < len(row) and mobile_only(row[i]):
                    row[i] = ""
    return header, rows


def page_job_differs(job: str, printed: str) -> bool:
    found = JOB_RE.findall(printed or "")
    return bool(found) and job not in found


def to_int(v: str) -> int | None:
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


# --- Work orders inside a job --------------------------------------------
#
# One job number can hold several contracts. The WO is the contract, so the
# panel groups a job's documents under the WO each one prints. Money stays on
# the job: bills carry the job number, never the real WO.
#
# WO numbers are printed a dozen ways for one order:
#     BBMP/EE/YNK.D/EPMT-12/W.O/54/2022-23   (WO-7)
#     BBMP/EE/YNK-D/EFMT-12/WO-54/2022       (Road History, same order)
# The serial and the year survive; the prefix does not. So a WO is matched on
# (serial, FY start), the serial being the last number before the year.

CONSULTANT = re.compile(r"consult|\bpmc\b|\btpi\b|third\s*party|project\s*management", re.I)
FY_RE = re.compile(r"(?:20)?(\d\d)\s*[-–]\s*(?:20)?\d\d(?!\d)")


def wo_sig(s: str) -> tuple[int | None, str | None]:
    s = re.split(r"\b(?:dt|dated|date)\b", s or "", flags=re.I)[0]
    fy, head = None, s
    m = list(FY_RE.finditer(s))
    if m:
        fy, head = m[-1].group(1), s[:m[-1].start()]
    else:
        y = re.findall(r"20(\d\d)", s)
        if y:
            fy, head = y[-1], s[:s.rfind("20" + y[-1])]
    nums = re.findall(r"\d+", head)
    serial = int(nums[-1]) if nums else None
    if JOB_RE.search(s):  # a job number printed in the WO box is not a WO
        serial = None
    return serial, fy


def norm_name(s: str) -> str:
    s = re.sub(r"\b(m/?s|sri|smt|shri|prop|pro|mr|the|and|pvt|private|ltd|limited)\b\.?", " ",
               (s or "").lower())
    return re.sub(r"[^a-z]", "", s)


def same_name(a: str, b: str) -> bool:
    a, b = norm_name(a), norm_name(b)
    if not a or not b:
        return False
    if len(a) >= 5 and len(b) >= 5 and (a in b or b in a):
        return True
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.75


def load_register() -> tuple[dict, dict]:
    reg = defaultdict(list)
    with open(WO_REG, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            reg[r["job"]].append(r)
    tender = {}
    with open(WO7_LINKS, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            tender[r["filename"]] = r
    return reg, tender


def iso(v: str) -> str:
    v = (v or "").strip()
    m = re.match(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})$", v)
    return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m else v[:10]


def group_work_orders(j: dict, cols: dict, reg_rows: list[dict], wo7_tender: dict) -> None:
    """Fill j["wos"], j["loose"] and j["other_job"].

    Every document reference is [doc_type, index into j["docs"][doc_type]].
    Each assignment carries how it was made, so the panel can say so.
    """
    def col(k, row, name):
        c = cols[k]
        return row[c.index(name)] if name in c else ""

    groups: list[dict] = []

    def new_group(number, sig, source):
        g = {"number": number, "sig": list(sig), "source": source, "contractor": "",
             "kind": "contract", "docs": [], "facts": defaultdict(list)}
        groups.append(g)
        return g

    def find(sig):
        serial, fy = sig
        if serial is None:
            return None
        hits = [g for g in groups if g["sig"][0] == serial
                and (fy is None or g["sig"][1] is None or g["sig"][1] == fy)]
        return hits[0] if len(hits) == 1 else None

    # 1. The register: one group per distinct WO read from a WO-7 letter.
    by_file = {}
    for r in reg_rows:
        sig = wo_sig(r["work_order_number"])
        g = next((g for g in groups if g["number"] == r["work_order_number"]), None)
        if g is None:
            # Two WO-7 files of one order can print it slightly differently.
            g = find(sig) if sig[0] is not None else None
        if g is None:
            g = new_group(r["work_order_number"], sig, "WO-7 work order letter")
            g["contractor"] = r["contractor"]
            if CONSULTANT.search(r["contractor"] or ""):
                g["kind"] = "consultant"
        by_file[r["filename"]] = (g, r)

    other_job, loose = [], []

    def page_job(k, row):
        field = {"rh": "job_no", "cc": "job_number_on_page",
                 "wo6": "job_number_on_page", "wo7": "job_on_page"}.get(k)
        return col(k, row, field) if field else ""

    def add(g, k, i, how):
        g["docs"].append([k, i, how])

    # 2. WO-7 files: by filename into the register.
    for i, row in enumerate(j["docs"]["wo7"]):
        if page_job_differs(j["job"], page_job("wo7", row)):
            other_job.append(["wo7", i, page_job("wo7", row)])
            continue
        hit = by_file.get(col("wo7", row, "filename"))
        if hit:
            g, r = hit
            add(g, "wo7", i, "is the WO-7 letter")
            src = ["wo7", i]
            for field, val in (("contractor", r["contractor"]), ("wo_date", r["wo_date"]),
                               ("approved_amount", r["approved_amount_rs"])):
                if val:
                    g["facts"][field].append([val, src])
            t = wo7_tender.get(r["filename"])
            if t and t.get("in_kppp") == "True":
                g["facts"]["tender"].append([t["tender_number_printed"], src, t["confidence"]])
        else:
            loose.append(["wo7", i, "not in the WO register"])

    # 3. Documents that print a WO number: Road History and Completion.
    #    A WO printed on them that the register lacks starts its own group.
    wo_field = {"rh": "work_order_no", "cc": "work_order_no", "wo6": "work_order_no"}
    pending = []
    for k in ("rh", "cc", "wo6"):
        for i, row in enumerate(j["docs"][k]):
            if page_job_differs(j["job"], page_job(k, row)):
                other_job.append([k, i, page_job(k, row)])
                continue
            printed = col(k, row, wo_field[k])
            sig = wo_sig(printed)
            g = find(sig)
            if g is None and sig[0] is not None and k != "wo6":
                g = new_group(printed, sig, "printed on documents; no WO-7 letter read")
            if g is not None:
                add(g, k, i, f"prints WO {printed}")
            else:
                pending.append((k, i, row))

    # 4. No usable WO number: match on contractor name, or the only contract.
    contracts = [g for g in groups if g["kind"] == "contract"]
    for k, i, row in pending:
        name = col(k, row, "contractor_name")
        named = [g for g in groups if name and (
            same_name(name, g["contractor"]) or
            any(same_name(name, v[0]) for v in g["facts"].get("contractor", [])))]
        if len(named) == 1:
            add(named[0], k, i, "contractor name matches")
        elif len(contracts) == 1 and not name:
            add(contracts[0], k, i, "only contract on this job; no WO or name printed")
        elif len(contracts) == 1 and name and not contracts[0]["contractor"]:
            add(contracts[0], k, i, "only contract on this job")
        else:
            loose.append([k, i, "no WO number printed" if not name
                          else f"contractor “{name}” matches no WO"])
    for i, _ in enumerate(j["docs"]["san"]):
        loose.append(["san", i, "sanctions are per job, not per WO"])

    # 5. Facts, grouped by question. Every value keeps its document.
    FACTS = {
        "rh": [("contractor", "contractor_name"), ("wo_date", "work_order_date"),
               ("sanctioned", "sanctioned_amount"), ("dlp_from", "dlp_from"),
               ("dlp_to", "dlp_to"), ("street_id", "road_key"),
               ("length_m", "total_length_m"), ("ward", "ward_name"),
               ("street_names", "street_name")],
        "cc": [("contractor", "contractor_name"), ("sanctioned", "sanctioned_amount"),
               ("agreement_value", "agreement_amount"), ("final_cost", "final_cost"),
               ("started", "commencement_date"), ("completed", "completion_date")],
        "wo6": [("contractor", "contractor_name"), ("agreement_value", "agreement_value"),
                ("agreement_date", "agreement_date"), ("tender", "tender_number_on_page")],
    }
    for g in groups:
        for k, i, _ in g["docs"]:
            for fact, field in FACTS.get(k, []):
                v = col(k, j["docs"][k][i], field)
                if v:
                    g["facts"][fact].append([v, [k, i]])
        g["facts"] = dict(g["facts"])
        if not g["contractor"] and g["facts"].get("contractor"):
            g["contractor"] = g["facts"]["contractor"][0][0]
            if CONSULTANT.search(g["contractor"]):
                g["kind"] = "consultant"

    # Largest contract first. The size is the first figure the documents give,
    # in this order: what the WO approved, then the agreement, then the final
    # cost, then the sanction. Cards with no figure go last.
    for g in groups:
        g["amount"], g["amount_label"] = None, ""
        for fact, label in (("approved_amount", "approved"), ("agreement_value", "agreement"),
                            ("final_cost", "final cost"), ("sanctioned", "sanctioned")):
            vals = [to_int(v[0]) for v in g["facts"].get(fact, []) if to_int(v[0])]
            if vals:
                g["amount"], g["amount_label"] = max(vals), label
                break
    groups.sort(key=lambda g: -(g["amount"] or -1))
    j["wos"] = groups
    j["loose"] = loose
    j["other_job"] = other_job


def main() -> None:
    with open(LISTS / "road_job_list_v1.csv", newline="", encoding="utf-8") as f:
        road = [r for r in csv.DictReader(f) if r["status"] in ROAD_STATUSES]

    jobs: dict[str, dict] = {}
    for r in road:
        jobs[r["job_number"]] = {
            "job": r["job_number"],
            "status": r["status"],
            "fy": r["fy"],
            "ward": r["ward_name"],
            "ward_no": r["ward_number"].removesuffix(".0"),
            "scheme": r["ward_scheme"],
            "zone": r["zone"],
            "contractors": r["contractors"],
            "paid": to_int(r["gross_paid_rs"]),
            "n_bills": to_int(r["n_bills"]),
            "first_rtgs": r["first_rtgs"],
            "last_rtgs": r["last_rtgs"],
            "desc": r["descriptions"],
            "key_warning": r["key_warning"],
            "class_reason": r["reason"],
            "class_conf": r["confidence"],
            "wo": "", "tender": "", "tender_method": "", "tender_conf": "",
            "docs": {k: [] for k, _, _ in DOCS},
            "flags": [],
            "road_key": "", "dlp_to": "",
        }

    cols: dict[str, list[str]] = {}
    for key, _, fname in DOCS:
        header, rows = read_rows(EXTRACTED / fname)
        # WO-7's second work_order_number is the job's joined list again, not
        # this file's. The register gives the file's own number, by filename.
        keep = [i for i, h in enumerate(header)
                if h not in KEYS and h != "work_order_number_on_page"]
        cols[key] = [header[i] for i in keep]
        ix = {h: i for i, h in enumerate(header)}
        for row in rows:
            j = jobs.get(row[ix["job_number"]])
            if j is None:
                continue
            if not j["tender"]:
                j["wo"] = row[ix["work_order_number"]]
                j["tender"] = row[ix["tender_number"]]
                j["tender_method"] = row[ix["tender_method"]]
                j["tender_conf"] = row[ix["tender_confidence"]]
            if row[ix["read_status"]] != "read":
                continue
            j["docs"][key].append([row[i] for i in keep])

    # Flags and a few summary fields.
    for j in jobs.values():
        f = j["flags"]
        if j["tender_conf"] == "low":
            f.append("tender_low")
        if j["tender_conf"] == "medium":
            f.append("tender_medium")
        if "|" in j["tender"]:
            f.append("tender_multi")
        if j["key_warning"]:
            f.append("key_warning")

        differs = False
        for key, field in (("cc", "job_number_on_page"),
                           ("wo6", "job_number_on_page"),
                           ("wo7", "job_on_page")):
            i = cols[key].index(field)
            if any(page_job_differs(j["job"], d[i]) for d in j["docs"][key]):
                differs = True
        if differs:
            f.append("page_job_differs")

        c = cols["rh"]
        rk, rkc, dlp = c.index("road_key"), c.index("road_key_confidence"), c.index("dlp_to")
        confs = {d[rkc] for d in j["docs"]["rh"]}
        if j["docs"]["rh"]:
            if "conflict" in confs:
                f.append("road_key_conflict")
            elif confs <= {"none", ""}:
                f.append("road_key_none")
        keys = sorted({d[rk] for d in j["docs"]["rh"] if d[rk]})
        j["road_key"] = ", ".join(keys)
        dlps = sorted(d[dlp] for d in j["docs"]["rh"] if d[dlp])
        j["dlp_to"] = dlps[-1] if dlps else ""

    register, wo7_tender = load_register()
    for j in jobs.values():
        group_work_orders(j, cols, register.get(j["job"], []), wo7_tender)

    with TENDER_STATUS.open(encoding="utf-8") as fh:
        status = {r["label"]: int(float(r["count"])) for r in csv.DictReader(fh)
                  if r["chart"] == "tender_status"}

    payload = {
        "built": date.today().isoformat(),
        "tenders": {"awarded": status["Awarded"],
                    "evaluated": status["Evaluation completed"],
                    "total": sum(status.values())},
        "docs": [[k, label] for k, label, _ in DOCS],
        "cols": cols,
        "flags": FLAGS,
        "jobs": sorted(jobs.values(), key=lambda j: j["job"]),
    }
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    data = data.replace("</", "<\\/")  # keep </script> inside strings harmless
    html = TEMPLATE.read_text(encoding="utf-8").replace("/*__DATA__*/null", data)
    OUT.write_text(html, encoding="utf-8")

    n = len(jobs)
    flagged = sum(1 for j in jobs.values() if j["flags"])
    print(f"{n} road jobs, {flagged} with at least one flag -> {OUT} "
          f"({OUT.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
