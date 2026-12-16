#!/usr/bin/env python3
"""New works paid in November 2026 (not yet on the site): sort them, list their papers.

    python3 pipeline/pay_nov26_new/kit.py jobs      sort the new jobs -> jobs.json
    python3 pipeline/pay_nov26_new/kit.py targets   papers still unread -> targets.json

Main Mac only (needs the built site, web/work/, Vonter's payments copy and the
extracted CSVs).

Scope (Mridhula, 17 Dec 2026): November bills on works not yet on the site.
  - A "new job" has a bill paid 1-30 Nov 2026 (our pull, or Vonter's copy for
    the bills our day-by-day pull missed), is not on the site, and is not in the
    frozen v1 list (v1 jobs already have a sector; 3 are off the site by it).
  - Job year 2022-23 onward ("23" to "27"): the v1 rule (FY23-26) plus the
    current year. Older job numbers are listed in jobs.json but not read.
  - Sector: the v1 rules, imported, not copied: the road list's classify(),
    then the category rules (ped/lists/v1/). Papers are read for roads, parks
    and lakes only (24 Nov 2026).
  - Ward scheme: Vonter's ward_scheme (blr-municipal-accounts, 5 Dec 2026).

Papers come from Vonter's per-bill file lists, so BBMP is not called here.
Vonter's copy holds contractor phones and emails: it stays outside the repo
and nothing from those columns is written here. PAN / GST / licence papers
(WO-11/12/13) are never listed.
"""
import glob
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pay_aug_oct26"))
import build_targets as bt  # noqa: E402  (also puts ped/lists/v1 on the path)
import build_job_categories as jc  # noqa: E402
import build_road_job_list as rl  # noqa: E402
from ped.sectors import SECTOR_NEXT, SECTOR_OF  # noqa: E402

VONTER = bt.config.REPO.parent / "everything-else/data/vonter_payments_2026-12-05.parquet"
OURS = HERE.parent / "pay_oct_nov26" / "payments_oct_nov26.json"
OCT_STATE = HERE.parent / "pay_oct_nov26" / "state.json"
JOBS, TARGETS, SUMMARY = HERE / "jobs.json", HERE / "targets.json", HERE / "summary.json"
NOV = ("2026-11-01", "2026-11-30")
FYS = {"23", "24", "25", "26", "27"}
READ = {"roads": bt.ROAD_CAT, "parks": bt.PARKS, "lakes": bt.LAKES}
VCOLS = ["work_bill_id", "job_number", "rtgs_date", "ward_scheme", "ward_number", "ward_name",
         "work_description", "work_order_title", "category", "gross_amount", "files"]


def fy(job):
    return job.lstrip("o").split("-")[1]


def uniq(x):
    return " || ".join(dict.fromkeys(str(v).strip() for v in x if pd.notna(v) and str(v).strip()))


def load():
    site = {json.loads(Path(f).read_text())["job"] for f in glob.glob(str(bt.config.REPO / "web/work/*.json"))}
    v1 = set(pd.read_csv(bt.config.REPO / "data/lists/road_job_list_v1.csv", dtype=str).job_number)
    ours = [r for r in json.loads(OURS.read_text())["rows"] if NOV[0] <= r["rtgs_date"] <= NOV[1]]
    v = pd.read_parquet(VONTER, columns=VCOLS)
    v["work_bill_id"] = v.work_bill_id.astype(str)
    v["rtgs_date"] = v.rtgs_date.astype(str).str[:10]
    have = {r["bill_id"] for r in json.loads(OURS.read_text())["rows"]}
    missed = v[(v.rtgs_date >= NOV[0]) & (v.rtgs_date <= NOV[1]) & ~v.work_bill_id.isin(have)]
    nov_jobs = {r["job_number"] for r in ours} | set(missed.job_number)
    return site, v1, ours, v, missed, nov_jobs


def cmd_jobs():
    site, v1, ours, v, missed, nov_jobs = load()
    new = sorted(j for j in nov_jobs if j not in site and j not in v1)
    nov_rs = Counter()
    for r in ours:
        nov_rs[r["job_number"]] += r["gross_rs"]
    for r in missed.itertuples():
        nov_rs[r.job_number] += int(r.gross_amount)
    out = []
    for job, g in v[v.job_number.isin(new)].groupby("job_number"):
        desc, titles, cats = uniq(g.work_description), uniq(g.work_order_title), uniq(g.category)
        status, method, conf, reason = rl.classify(desc + " || " + titles,
                                                   [c for c in cats.split(" || ") if c],
                                                   uniq(g.ward_name).split(" || "))
        row = pd.Series({"status": status, "descriptions": desc, "work_order_titles": titles,
                         "categories": cats})
        category, cat_method = jc.categorise(row)
        sector = SECTOR_OF.get(category) or SECTOR_NEXT.get(category)
        out.append({"job_number": job, "fy": fy(job), "in_scope": fy(job) in FYS,
                    "ward_scheme": uniq(g.ward_scheme), "ward_number": uniq(g.ward_number.astype(str)),
                    "ward_name": uniq(g.ward_name),
                    "key_warning": "more than one ward scheme; may be 2 works" if g.ward_scheme.nunique() > 1 else "",
                    "road_status": status, "road_reason": reason,
                    "category": category, "category_method": cat_method,
                    "sector": sector or "off the site",
                    "nov_gross_rs": int(nov_rs[job]), "bills_in_vonter": int(len(g)),
                    "descriptions": desc})
    missing = sorted(set(new) - {o["job_number"] for o in out})   # in our pull but not in Vonter
    bt.save(JOBS, {"built": datetime.now().isoformat(timespec="seconds"),
                   "not_in_vonter": missing, "jobs": out})
    d = pd.DataFrame(out)
    s = d[d.in_scope]
    print(f"new jobs: {len(new)} ({len(missing)} not in Vonter); "
          f"bills our pull missed: {len(missed)} (Rs {missed.gross_amount.astype(int).sum()/1e7:.1f} cr)")
    print(f"in scope (job year 23-27): {len(s)}, Rs {s.nov_gross_rs.sum()/1e7:.1f} cr; "
          f"older: {len(d)-len(s)}, Rs {(d.nov_gross_rs.sum()-s.nov_gross_rs.sum())/1e7:.1f} cr")
    print(s.groupby("sector").agg(jobs=("job_number", "size"), cr=("nov_gross_rs", lambda x: round(x.sum()/1e7, 1))))
    print(s.ward_scheme.value_counts().to_dict())


def already_read():
    names, rh_jobs = bt.already_read()
    for st in (bt.HERE / "state.json", OCT_STATE):          # the two bills runs' own reads
        for k, val in bt.load(st, {}).items():
            if isinstance(val, dict) and val.get("filename") and val.get("read") == "ok":
                names.add(val["filename"].lower())
    return names, rh_jobs


def cmd_targets():
    _, _, _, v, _, _ = load()
    jobs = [j for j in bt.load(JOBS, {})["jobs"] if j["in_scope"]]
    names, rh_jobs = already_read()
    why, seen, targets = Counter(), set(), []
    for j in jobs:
        sec = READ.get(j["sector"])
        if not sec:
            why["job on another sector (no paper read)"] += 1
            continue
        g = v[v.job_number == j["job_number"]]
        for files, bill in zip(g.files, g.work_bill_id):
            for f in json.loads(files or "[]"):
                n = (f.get("name") or "").strip()
                s = bt.slot_of(n)
                if bt.PRIVATE.match(n):
                    why["private slot (WO-11/12/13)"] += 1
                    continue
                if not s or s not in bt.SECTOR_SLOTS[sec]:
                    why["other slot"] += 1
                    continue
                if bt.EMPTY.search(n):
                    why[f"{s}: placeholder"] += 1
                    continue
                if (j["job_number"], n.lower()) in seen:
                    why[f"{s}: repeat on same job"] += 1
                    continue
                seen.add((j["job_number"], n.lower()))
                if n.lower() in names:
                    why[f"{s}: already read"] += 1
                    continue
                if s == "WB-RH" and j["job_number"] in rh_jobs:
                    why[f"{s}: job's RH already read"] += 1
                    continue
                targets.append({"job": j["job_number"], "bill_id": bill, "sector": sec, "slot": s,
                                "file_type": f.get("type"), "filename": n,
                                "url": bt.FILE_URL.format(addl=f.get("storage_suffix") or "", name=quote(n)),
                                "name_of_work": j["descriptions"].split(" || ")[0]})
    summary = {"built": datetime.now().isoformat(timespec="seconds"),
               "jobs_in_scope": len(jobs),
               "jobs_by_sector": dict(Counter(j["sector"] for j in jobs)),
               "targets": len(targets), "jobs_with_targets": len({t["job"] for t in targets}),
               "targets_by_slot": dict(Counter(t["slot"] for t in targets)),
               "targets_by_sector": dict(Counter(t["sector"] for t in targets)),
               "dropped": dict(sorted(why.items()))}
    bt.save(TARGETS, targets)
    bt.save(SUMMARY, summary)
    print(json.dumps(summary, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    {"jobs": cmd_jobs, "targets": cmd_targets}[sys.argv[1]]()
