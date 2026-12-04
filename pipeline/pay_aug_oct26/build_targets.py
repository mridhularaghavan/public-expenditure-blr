#!/usr/bin/env python3
"""Phase A (main Mac): payments 1 Aug - 31 Oct 2026, road jobs, files to read.

    python3 pipeline/pay_aug_oct26/build_targets.py payments   pull the payment list
    python3 pipeline/pay_aug_oct26/build_targets.py classify   road / mixed / non-road per job
    python3 pipeline/pay_aug_oct26/build_targets.py files      list each road bill's files (resumable)
    python3 pipeline/pay_aug_oct26/build_targets.py targets    filter to the five slots -> targets.json
    python3 pipeline/pay_aug_oct26/build_targets.py all        the four steps in order

Run from the ped-map folder. Main Mac only: it reads the v1 road-job list in
data/lists/ and ward names from ../data/payments_live.parquet.

Source: the public IFMS citizen page https://accounts.bbmp.gov.in/vssWB/
(no login). Filtered by RTGS (payment) date. Only public fields are kept:
job number, name of work, contractor NAME, BR / RTGS numbers and dates, amounts.
The grid's contractor cell also prints a phone number; it is dropped. The
bill-detail call (LoadDetails) returns phone and email and is never called.

The v1 classifier (ped/lists/v1/build_road_job_list.py) is imported and
not modified. Jobs already on v1 keep their v1 status. New jobs are classified
from the bill descriptions on this page only (no work-order title, no budget
line), so they are marked confidence "low" at best ("method": "description_aug_oct26").
"""
import concurrent.futures as cf
import json
import re
import subprocess
import sys
import time
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote, urlencode

HERE = Path(__file__).resolve().parent              # ped-map/pipeline/pay_aug_oct26
PED = HERE.parents[1]                               # ped-map
sys.path.append(str(Path(__file__).resolve().parents[2]))  # repo, for ped.config
from ped import config  # noqa: E402
ROOT = config.DATA_DIR                              # outside the repo; see ped/config.py
sys.path.insert(0, str(config.REPO / "ped" / "lists" / "v1"))   # frozen v1 builders

BASE = "https://accounts.bbmp.gov.in/vssWB/vss00CvStatusData.php"
FILE_URL = "https://accounts.bbmp.gov.in/vssIFMS/Files{addl}/{name}"
UA = {"User-Agent": "Mozilla/5.0"}
DATE_FROM, DATE_TO = date(2026, 8, 1), date(2026, 10, 31)
MONTHS = [("01-Aug-2026", "31-Aug-2026"), ("01-Sep-2026", "30-Sep-2026"), ("01-Oct-2026", "31-Oct-2026")]
FYS = {"23", "24", "25", "26"}                       # same scope rule as v1
ROAD_STATUSES = {"Road", "Mixed road package"}
SLOTS = ("WO-7", "WO-6", "WO-9", "WB-CC", "WB-RH", "WO-2")
# Demo sectors only (24 Nov 2026): Roads, Parks, Lakes. Sector = the v1 category
# (ped/lists/v1/build_job_categories.py, imported, not modified).
ROAD_CAT, PARKS, LAKES = "Roads and footpaths", "Parks, trees and landscaping", "Lakes and water bodies"
SECTORS = (ROAD_CAT, PARKS, LAKES)
# Road jobs: the road slots. Parks and lakes: the slots pipeline/parks_lakes read.
SECTOR_SLOTS = {ROAD_CAT: ("WO-7", "WO-6", "WO-9", "WB-CC", "WB-RH"),
                PARKS: ("WO-7", "WO-6", "WO-9", "WO-2", "WB-CC"),
                LAKES: ("WO-7", "WO-6", "WO-9", "WO-2", "WB-CC")}
PRIVATE = re.compile(r"^WO-1[123]-")                 # PAN / GST / licence: never fetched
# Same placeholder rule as pipeline/cc_wo6_all, plus "NA" / "N.A" names.
EMPTY = re.compile(r"not ?app|kali|ಖಾಲಿ|lettr|letter|\.gif$|\bnil\b|n\.a|blank|(^|[-_ ])na\.(pdf|jpe?g|png)$", re.I)

PAYMENTS = HERE / "payments_aug_oct26.json"
JOBS = HERE / "road_jobs_aug_oct26.json"
FILES = HERE / "bill_files.json"
TARGETS = HERE / "targets.json"
SUMMARY = HERE / "summary.json"


def load(p, default):
    return json.loads(p.read_text()) if p.exists() else default


def save(p, obj):
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1))
    tmp.replace(p)


def get(params, method="GET", tries=4):
    # curl, like extract_cc.py: Python's own TLS check rejects this server's
    # certificate chain; the system curl accepts it (no -k needed).
    url = BASE + "?" + urlencode(params)
    for i in range(tries):
        try:
            p = subprocess.run(["curl", "-sS", "--fail", "--max-time", "180", "-A", UA["User-Agent"],
                                "-X", method, url], capture_output=True, text=True)
            if p.returncode:
                raise RuntimeError(p.stderr.strip()[:200])
            return json.loads(p.stdout)
        except Exception as e:                       # noqa: BLE001
            if i == tries - 1:
                raise
            print(f"  retry {i + 1}: {e}", flush=True)
            time.sleep(5 * (i + 1))


def strip_tags(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")).strip()


def parse_row(r):
    m = re.search(r"vssFillData\((\d+),'([^']*)'\)", r["wodetails"])
    job = m.group(2).strip() if m else None
    name = strip_tags(r["wodetails"].split("<br/>", 1)[1]) if "<br/>" in r["wodetails"] else ""
    contractor = strip_tags((r.get("contractor") or "").split("<br/>")[0])   # name only, never the phone
    br = strip_tags(r.get("brnumber"))
    bm = re.search(r"\bBR - (\S*) / (\d{2}-\w{3}-\d{4})", br)
    br_no, br_dt = (bm.group(1), bm.group(2)) if bm else (None, None)
    rt = re.search(r"Rtgs - (\S*) / (\d{2}-\w{3}-\d{4})", br)
    iso = lambda d: datetime.strptime(d, "%d-%b-%Y").date().isoformat() if d else None  # noqa: E731
    return {
        "bill_id": str(r["id"]), "job_number": job, "name_of_work": name, "contractor": contractor,
        "br_number": br_no, "br_date": iso(br_dt),
        "rtgs_number": rt.group(1) if rt else None, "rtgs_date": iso(rt.group(2)) if rt else None,
        "gross_rs": int(float(r["amount"] or 0)), "deduction_rs": int(float(r["deduction"] or 0)),
        "nett_rs": int(float(r["nett"] or 0)),
    }


def cmd_payments():
    rows = []
    for a, b in MONTHS:
        d = get({"pAction": "LoadPaymentGridData", "pDateFrom": a, "pDateTo": b, "pBudgetHeadID": -1,
                 "pWardIDs": "", "pDDOID": -1, "pDDOIDs": ""})
        print(f"{a} to {b}: {len(d)} rows", flush=True)
        # The grid pads with empty rows (id -1, no job, amount 0). Drop them.
        rows += [parse_row(r) for r in d if str(r.get("id")) != "-1"]
    # The same payment can sit on a month edge only once; dedupe on content.
    seen, out = set(), []
    for r in rows:
        k = (r["bill_id"], r["rtgs_number"], r["rtgs_date"], r["gross_rs"])
        if k not in seen:
            seen.add(k)
            out.append(r)
    bad = [r for r in out if not r["rtgs_date"] or not (DATE_FROM.isoformat() <= r["rtgs_date"] <= DATE_TO.isoformat())]
    save(PAYMENTS, {"_source": "https://accounts.bbmp.gov.in/vssWB/ LoadPaymentGridData, by RTGS date",
                    "_pulled": datetime.now().isoformat(timespec="seconds"),
                    "_range": [DATE_FROM.isoformat(), DATE_TO.isoformat()], "rows": out})
    print(f"{len(out)} payment rows, {len({r['bill_id'] for r in out})} bills, "
          f"{len({r['job_number'] for r in out})} job numbers; {len(bad)} outside range or no RTGS date")


def ward_names():
    import pandas as pd
    import build_road_job_list as v1
    w = pd.read_parquet(ROOT / "data" / "payments_live.parquet", columns=["ward_name"]).ward_name.dropna()
    names = {str(x).strip() for x in w if len(str(x).strip()) > 3}
    # Never strip a ward name that is itself a work word ("Hospital", "Garden" …).
    work = re.compile(v1.ROAD_WORK.pattern + "|" + "|".join(v1.NON_ROAD.values()), re.I)
    return sorted(n for n in names if not work.search(n))


def cmd_classify():
    import pandas as pd
    import build_road_job_list as v1
    pays = load(PAYMENTS, None)["rows"]
    v1df = pd.read_csv(config.REPO / "data" / "lists" / "road_job_list_v1.csv", dtype=str).set_index("job_number")
    wards = ward_names()
    c1 = pd.read_csv(config.REPO / "data" / "lists" / "job_categories_v1.csv", dtype=str, keep_default_na=False)
    v1cat = dict(zip(c1.job_number, c1.category))
    by_job = {}
    for r in pays:
        by_job.setdefault(r["job_number"], []).append(r)
    jobs = []
    for job, rs in sorted(by_job.items(), key=lambda x: x[0] or ""):
        fy = job.split("-")[1] if job and job.count("-") == 2 else None
        descs = list(dict.fromkeys(r["name_of_work"] for r in rs if r["name_of_work"]))
        base = {"job_number": job, "fy": fy, "n_bills": len({r["bill_id"] for r in rs}),
                "bill_ids": sorted({r["bill_id"] for r in rs}),
                "gross_paid_rs": sum(r["gross_rs"] for r in rs),
                "first_rtgs": min(r["rtgs_date"] for r in rs), "last_rtgs": max(r["rtgs_date"] for r in rs),
                "contractors": sorted({r["contractor"] for r in rs if r["contractor"]}),
                "descriptions": descs}
        if fy not in FYS:
            base.update(status="Out of scope (FY)", method="none", confidence="none", reason=f"FY part {fy}", source="none")
        elif job in v1df.index:
            v = v1df.loc[job]
            base.update(status=v.status, method=v.method, confidence=v.confidence, reason=v.reason,
                        source="v1", key_warning=v.key_warning if isinstance(v.key_warning, str) else "")
        else:
            st, _m, conf, why = v1.classify(" || ".join(descs), [], wards)
            # Thinner text than v1 (no work-order title, no budget line): cap at low.
            base.update(status=st, method="description_aug_oct26", confidence="none" if conf == "none" else "low",
                        reason=why, source="new")
        base["sector"], base["sector_method"] = sector_of(base, v1cat)
        jobs.append(base)
    c = Counter((j["source"], j["status"]) for j in jobs)
    road = [j for j in jobs if j["status"] in ROAD_STATUSES]
    save(JOBS, {"_note": "Aug-Oct 2026 jobs. v1 jobs keep v1 status; new jobs classified by v1 rules on "
                         "this page's descriptions only (confidence low). Not the full v2 list.",
                "jobs": jobs})
    for k, n in sorted(c.items()):
        print(f"  {k[0]:5} {k[1]:22} {n}")
    for k, n in Counter(j["sector"] for j in jobs).most_common():
        print(f"  sector {k:42} {n}")
    print(f"{len(jobs)} jobs; road + mixed = {len(road)} "
          f"({sum(j['source'] == 'v1' for j in road)} on v1, {sum(j['source'] == 'new' for j in road)} new); "
          f"{sum(j['n_bills'] for j in road)} bills")


def sector_of(job, v1cat):
    """v1 jobs keep their v1 category. New jobs: the v1 category rules on this
    page's descriptions only (no work-order title, no budget line)."""
    from types import SimpleNamespace
    import build_job_categories as cats
    if job["status"] == "Out of scope (FY)":
        return "Out of scope (FY)", "none"
    if job["source"] == "v1" and job["job_number"] in v1cat:
        return v1cat[job["job_number"]], "v1 category"
    row = SimpleNamespace(status=job["status"], descriptions=" || ".join(job["descriptions"]),
                          work_order_titles="", categories="")
    cat, how = cats.categorise(row)
    return cat, f"{how}_aug_oct26"


def cmd_files():
    jobs = load(JOBS, None)["jobs"]
    bills = sorted({b for j in jobs if j.get("sector") in SECTORS for b in j["bill_ids"]})
    have = load(FILES, {})
    todo = [b for b in bills if b not in have]
    print(f"{len(bills)} road / park / lake bills, {len(todo)} to list", flush=True)

    def one(b):
        return b, get({"pAction": "LoadWBFiles", "pWorkBillID": b}, method="POST")

    done = 0
    with cf.ThreadPoolExecutor(max_workers=3) as ex:     # polite: 3 at a time
        for b, d in ex.map(one, todo):
            # WO-11/12/13 (PAN, GST, licence): keep a count only. Their file
            # names can carry a PAN number, so the names are never stored.
            have[b] = [{"type": f.get("rFileType"), "addl": f.get("raddl"), "name": f.get("rFileName")}
                       if not PRIVATE.match(f.get("rFileName") or "") else {"type": "private slot", "name": None}
                       for f in d]
            done += 1
            if done % 50 == 0:
                save(FILES, have)
                print(f"  {done}/{len(todo)}", flush=True)
    save(FILES, have)
    print(f"listed {len(have)} bills, {sum(len(v) for v in have.values())} file entries")


def already_read():
    """File names read by any earlier run, and jobs whose Road History is already read."""
    import pandas as pd
    names = set()
    for p in (PED / "pipeline").glob("*/state.json"):
        if p.parent == HERE:                         # this run's own reads are not "earlier"
            continue
        for k, v in load(p, {}).items():
            if not k.startswith("_") and isinstance(v, dict) and v.get("filename"):
                names.add(v["filename"].lower())
    jl = ROOT / "out" / "wo_register" / "full_state.jsonl"
    if jl.exists():
        for line in jl.read_text().splitlines():
            try:
                f = json.loads(line).get("filename")
            except json.JSONDecodeError:
                continue
            if f:
                names.add(f.lower())
    ext = PED / "data" / "lists" / "extracted"
    for f in ("02_completion_certificate.csv", "03_sanction.csv", "04_work_order_wo7.csv", "05_agreement_wo6.csv"):
        d = pd.read_csv(ext / f, dtype=str)
        d = d[d.read_status == "read"]
        names |= {x.lower() for x in d.filename.dropna()}
    # Road History reads are keyed job__N, not by file name: skip by job instead.
    rh = pd.read_csv(ext / "01_road_history.csv", dtype=str)
    rh_jobs = set(rh[rh.read_status == "read"].job_number)
    return names, rh_jobs


def slot_of(name):
    for s in SLOTS:
        if name.startswith(s + "-"):
            return s
    return None


def cmd_targets():
    jobs = {j["job_number"]: j for j in load(JOBS, None)["jobs"] if j.get("sector") in SECTORS}
    bill_job = {b: j for j, v in jobs.items() for b in v["bill_ids"]}
    files = {b: fl for b, fl in load(FILES, {}).items() if b in bill_job}
    names, rh_jobs = already_read()
    why = Counter()
    seen, targets = set(), []
    for b, fl in sorted(files.items()):
        job = bill_job.get(b)
        for f in fl:
            n = (f["name"] or "").strip()
            s = slot_of(n)
            if f.get("type") == "private slot" or PRIVATE.match(n):
                why["private slot (WO-11/12/13)"] += 1
                continue
            j = jobs[job]
            if not s or s not in SECTOR_SLOTS[j["sector"]]:
                why["other slot"] += 1
                continue
            if EMPTY.search(n):
                why[f"{s}: placeholder"] += 1
                continue
            if (job, n.lower()) in seen:
                why[f"{s}: repeat on same job"] += 1
                continue
            seen.add((job, n.lower()))
            if n.lower() in names:
                why[f"{s}: already read"] += 1
                continue
            if s == "WB-RH" and job in rh_jobs:
                why[f"{s}: job's RH already read"] += 1
                continue
            targets.append({"job": job, "bill_id": b, "sector": j["sector"], "slot": s, "file_type": f["type"], "filename": n,
                            "url": FILE_URL.format(addl=f["addl"], name=quote(n)),
                            "job_status": j["status"], "job_source": j["source"],
                            "job_confidence": j["confidence"], "key_warning": j.get("key_warning", ""),
                            "name_of_work": (j["descriptions"] or [""])[0]})
    by_slot = Counter(t["slot"] for t in targets)
    summary = {"built": datetime.now().isoformat(timespec="seconds"), "jobs": len(jobs),
               "bills_listed": len(files), "targets": len(targets),
               "targets_by_slot": dict(by_slot),
               "targets_by_sector": dict(Counter(t["sector"] for t in targets)),
               "jobs_by_sector": dict(Counter(j["sector"] for j in jobs.values())), "jobs_with_targets": len({t["job"] for t in targets}),
               "dropped": dict(sorted(why.items()))}
    save(TARGETS, targets)
    save(SUMMARY, summary)
    print(json.dumps(summary, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    steps = {"payments": [cmd_payments], "classify": [cmd_classify], "files": [cmd_files],
             "targets": [cmd_targets], "all": [cmd_payments, cmd_classify, cmd_files, cmd_targets]}
    if cmd not in steps:
        sys.exit(__doc__)
    for fn in steps[cmd]:
        fn()
