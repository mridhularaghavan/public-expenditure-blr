#!/usr/bin/env python3
"""One month of bills: sort them, and list the papers still to read (main Mac only).

    python3 pipeline/bills_month/kit.py 2026-12 sort      payments.json -> sorted.json, jobs.json
    python3 pipeline/bills_month/kit.py 2026-12 files     each bill's papers -> bill_files.json (resumable)
    python3 pipeline/bills_month/kit.py 2026-12 targets   drop papers already read -> targets.json

Rules, all from earlier months (imported where code exists):
- A bill already counted is not added again: BBMP lists a part-paid bill again on
  each later date. Counted = its bill id is in an earlier batch, or Vonter's copy
  dates its first payment before the month being added (16 Dec 2026 rule).
- New work: not on the site, not in the frozen v1 list, job year 2022-23 on
  (17 Dec 2026). Older job numbers are listed, not read, and stay off the site.
- New works get a sector from the v1 rules (ped/lists/v1, imported).
- Ward map: from BBMP's own ward filter (ward_maps.py), else Vonter's copy of the
  same bill or job. Without either it stays blank; it is never guessed. Where both
  speak for the same bill they must agree, or sorting stops.
- Papers are read for all six sectors (Mridhula, 2 Jan 2027). PAN, GST and
  licence papers (WO-11/12/13) are never listed or stored.
Vonter's copy holds contractor phones and emails: those columns are never read.
"""
import glob
import json
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pay_aug_oct26"))
import build_targets as bt  # noqa: E402  (also puts ped/lists/v1 on the path)
import build_job_categories as jc  # noqa: E402
import build_road_job_list as rl  # noqa: E402
from ped.privacy import private_doc  # noqa: E402
from ped.sectors import SECTOR_NEXT, SECTOR_OF, SITE_SECTORS, overrides  # noqa: E402

MONTH = sys.argv[1]
DIR = HERE / MONTH
PAY, SORTED, JOBS = DIR / "payments.json", DIR / "sorted.json", DIR / "jobs.json"
FILES, TARGETS, SUMMARY = DIR / "bill_files.json", DIR / "targets.json", DIR / "summary.json"
VONTER = bt.config.DATA_DIR / "data/vonter_payments_2026-12-05.parquet"
VCOLS = ["work_bill_id", "job_number", "rtgs_date", "ward_scheme", "ward_number", "ward_name",
         "work_description", "work_order_title", "category", "files", "contractor_name", "gross_amount",
         "net_amount", "deduction_amount", "rtgs_number", "common_br_number", "common_br_date"]
EARLIER = ["pay_aug_oct26/payments_aug_oct26.json", "pay_oct_nov26/payments_oct_nov26.json"]
FYS = {"23", "24", "25", "26", "27"}
SECTOR_NAME = {v: k for k, v in {**SECTOR_OF, **SECTOR_NEXT}.items()}   # "roads" -> "Roads and footpaths"
ROAD_SLOTS = ("WO-7", "WO-6", "WO-9", "WB-CC", "WB-RH")
OTHER_SLOTS = ("WO-7", "WO-6", "WO-9", "WO-2", "WB-CC")


def private(name):
    """PAN, GST, licence papers, by slot or by words in the name. Their names are never stored."""
    return bool(bt.PRIVATE.match(name) or private_doc(name))


def uniq(x):
    return " || ".join(dict.fromkeys(str(v).strip() for v in x if pd.notna(v) and str(v).strip()))


def site_works():
    out = defaultdict(list)
    for f in glob.glob(str(bt.config.REPO / "web/work/*.json")):
        d = json.loads(Path(f).read_text())
        out[d["job"]].append({"sector": d.get("sector"), "scheme": str((d.get("ow") or [0, 0, ""])[2] or "")})
    return out


def vonter():
    v = pd.read_parquet(VONTER, columns=VCOLS)
    v["work_bill_id"] = v.work_bill_id.astype(str)
    v["rtgs_date"] = v.rtgs_date.map(lambda d: "" if pd.isna(d) else str(d)[:10])
    return v


def missed(v, pulled):
    """Bills Vonter's copy dates in this month that BBMP's page did not list (28 in Nov 2026, 3 in Dec)."""
    g = v[(v.rtgs_date.str[:7] == MONTH) & ~v.work_bill_id.isin(pulled)]
    return [{"bill_id": r.work_bill_id, "job_number": r.job_number, "name_of_work": r.work_description,
             "contractor": r.contractor_name, "br_number": r.common_br_number,
             "br_date": str(r.common_br_date)[:10] if pd.notna(r.common_br_date) else None,
             "rtgs_number": r.rtgs_number, "rtgs_date": r.rtgs_date, "gross_rs": int(r.gross_amount),
             "deduction_rs": int(r.deduction_amount), "nett_rs": int(r.net_amount),
             "from": "Vonter's copy; BBMP's page did not list it"} for r in g.itertuples()]


def ward_names(v):
    """{(ward map, number): ward name}, from every bill in Vonter's copy."""
    n = v.assign(s=v.ward_scheme.astype(str), n=pd.to_numeric(v.ward_number, errors="coerce"))
    return {k: g.ward_name.mode().iloc[0] for k, g in n.dropna(subset=["n", "ward_name"]).groupby(["s", "n"])}


def ward_of(job, scheme, names):
    """(number, name) from the job number's first part, only where that ward map has the ward.
    On the 225 and 243 maps this always agrees with the bills; on 198 in 99.4% (not office code 314)."""
    first = job.lstrip("o").split("-")[0]
    k = (scheme, float(first)) if first.isdigit() else None
    return (str(k[1]), names[k]) if k in names else ("", "")


def cmd_sort():
    site, v = site_works(), vonter()
    v1 = set(pd.read_csv(bt.config.REPO / "data/lists/road_job_list_v1.csv", dtype=str).job_number)
    first = dict(zip(v.work_bill_id, v.rtgs_date))
    counted = {}
    for p in EARLIER:
        for r in json.loads((HERE.parent / p).read_text())["rows"]:
            counted.setdefault(r["bill_id"], r["rtgs_date"])
    vb = v.drop_duplicates("work_bill_id").set_index("work_bill_id")
    vj = v[v.ward_scheme.notna()].groupby("job_number").ward_scheme.agg(lambda x: sorted({str(y) for y in x}))
    bbmp = {b: k.split()[1] for k, ids in bt.load(DIR / "ward_maps.json", {}).items() for b in ids}
    both = [b for b in bbmp if b in vb.index and pd.notna(vb.loc[b].ward_scheme)]
    clash = [b for b in both if str(vb.loc[b].ward_scheme) != bbmp[b]]
    print(f"ward map: BBMP gives {len(bbmp)} bills; {len(both)} also in Vonter's copy, {len(clash)} disagree")
    if clash:
        sys.exit(f"ward maps disagree, look first: {clash[:20]}")
    rows, seen = [], set()
    pulled = json.loads(PAY.read_text())["rows"]
    extra = missed(v, {r["bill_id"] for r in pulled})
    print(f"bills BBMP's page missed, from Vonter's copy: {len(extra)}")
    for r in sorted(pulled + extra, key=lambda r: r["rtgs_date"]):
        job, b = r["job_number"], r["bill_id"]
        in_month = r["rtgs_date"][:7] == MONTH
        f = first.get(b) or counted.get(b)
        scheme = ""
        if b in bbmp:
            scheme = bbmp[b]
        elif b in vb.index and pd.notna(vb.loc[b].ward_scheme):
            scheme = str(vb.loc[b].ward_scheme)
        elif job in vj.index and len(vj[job]) == 1:
            scheme = vj[job][0]
        maps = {w["scheme"] for w in site.get(job, [])}
        if b in seen:
            group = "counted already"
        elif not in_month and (b in counted or f):
            group = "counted already"
        elif in_month and f and f < MONTH:
            group = "counted already"
        elif job in site:
            if len(site[job]) == 1 and (not scheme or scheme in maps or maps == {""}):
                group = "site work"
            elif scheme in maps:
                group = "site work"
            else:
                group = "held: shares a job number"
        elif job in v1:
            group = "off the site (v1 list)"
        elif job.lstrip("o").split("-")[1] not in FYS:
            group = "older job number"
        else:
            group = "new work"
        seen.add(b)
        sec = next((w["sector"] for w in site.get(job, []) if len(site[job]) == 1 or w["scheme"] == scheme), None)
        rows.append(dict(r, group=group, ward_scheme=scheme, sector=sec,
                         in_vonter=b in vb.index, late=not in_month))
    jobs, fixes, names = [], overrides(), ward_names(v)
    for job in sorted({r["job_number"] for r in rows if r["group"] in ("new work", "older job number")}):
        mine = [r for r in rows if r["job_number"] == job]
        g = v[v.job_number == job]
        desc = uniq(list(g.work_description) + [r["name_of_work"] for r in mine])
        titles, cats = uniq(g.work_order_title), uniq(g.category)
        status, _m, _c, reason = rl.classify(desc + " || " + titles, [c for c in cats.split(" || ") if c],
                                             [w for w in uniq(g.ward_name).split(" || ") if w])
        category, how = jc.categorise(pd.Series({"status": status, "descriptions": desc,
                                                 "work_order_titles": titles, "categories": cats}))
        by_rules = SECTOR_OF.get(category) or SECTOR_NEXT.get(category) or "off the site"
        fix = fixes.get(job, by_rules)                       # a person's answer wins (rule 6, ped/sectors.py)
        sector = fix if fix in SITE_SECTORS else "off the site"
        schemes = sorted({r["ward_scheme"] for r in mine if r["ward_scheme"]})
        number, name = uniq(g.ward_number.astype(str)), uniq(g.ward_name)
        if not number and len(schemes) == 1:                 # BBMP's page prints no ward; see ward_of()
            number, name = ward_of(job, schemes[0], names)
        jobs.append({"job_number": job, "fy": job.lstrip("o").split("-")[1],
                     "in_scope": mine[0]["group"] == "new work", "ward_scheme": " || ".join(schemes),
                     "ward_number": number, "ward_name": name,
                     "key_warning": "more than one ward scheme; may be 2 works" if len(schemes) > 1 else "",
                     "road_status": status, "road_reason": reason, "category": category,
                     "category_method": how, "sector": sector, "sector_by_rules": by_rules,
                     "month_gross_rs": sum(r["gross_rs"] for r in mine if r["group"] in ("new work", "older job number")),
                     "bills_in_vonter": int(len(g)), "descriptions": desc})
    js = {j["job_number"]: j["sector"] for j in jobs}
    for r in rows:
        if r["group"] == "new work":
            r["sector"] = js[r["job_number"]]
    bt.save(SORTED, rows)
    bt.save(JOBS, {"built": datetime.now().isoformat(timespec="seconds"), "jobs": jobs})
    d = pd.DataFrame(rows)
    print(d.groupby(["late", "group"]).agg(bills=("bill_id", "size"), jobs=("job_number", "nunique"),
                                            cr=("gross_rs", lambda x: round(x.sum() / 1e7, 2))).to_string())
    n = d[d.group == "new work"]
    print(n.groupby("sector").agg(jobs=("job_number", "nunique"), cr=("gross_rs", lambda x: round(x.sum() / 1e7, 2)),
                                  no_ward_map=("ward_scheme", lambda x: int((x == "").sum()))).to_string())
    assert len(rows) == len(pulled) + len(extra)


def to_read():
    """Bills whose papers we need: added to the site this month, any of the six sectors."""
    return [r for r in json.loads(SORTED.read_text())
            if r["group"] in ("site work", "new work") and r["sector"] in SITE_SECTORS]


def cmd_files():
    want = sorted({r["bill_id"] for r in to_read()})
    have = bt.load(FILES, {})
    todo = [b for b in want if b not in have]
    print(f"{len(want)} bills, {len(todo)} to list", flush=True)

    def one(b):
        return b, bt.get({"pAction": "LoadWBFiles", "pWorkBillID": b}, method="POST")
    with ThreadPoolExecutor(max_workers=3) as ex:                 # polite: 3 at a time, as in Aug-Oct
        for i, (b, d) in enumerate(ex.map(one, todo), 1):
            have[b] = [{"type": f.get("rFileType"), "addl": f.get("raddl"), "name": f.get("rFileName")}
                       if not private(f.get("rFileName") or "") else {"type": "private slot", "name": None}
                       for f in d]
            if i % 25 == 0:
                bt.save(FILES, have)
                print(f"  {i}/{len(todo)}", flush=True)
    bt.save(FILES, have)
    print(f"listed {len(have)} bills", flush=True)


def cmd_targets():
    files, why, seen, targets = bt.load(FILES, {}), Counter(), set(), []
    names, rh_jobs = bt.already_read()
    for k, s in bt.load(bt.HERE / "state.json", {}).items():      # bt.already_read() skips its own run
        if isinstance(s, dict) and s.get("filename") and s.get("read") == "ok":
            names.add(s["filename"].lower())
    bills = to_read()
    unlisted = [r["bill_id"] for r in bills if r["bill_id"] not in files]
    for r in bills:
        job, sec = r["job_number"], r["sector"]
        for f in files.get(r["bill_id"], []):
            n = (f["name"] or "").strip()
            s = bt.slot_of(n)
            if f.get("type") == "private slot" or private(n):
                why["private (never read)"] += 1
            elif not s or s not in (ROAD_SLOTS if sec == "roads" else OTHER_SLOTS):
                why["other kind of paper"] += 1
            elif bt.EMPTY.search(n):
                why["blank placeholder"] += 1
            elif (job, n.lower()) in seen:
                why["repeat on the same job"] += 1
            elif n.lower() in names or (s == "WB-RH" and job in rh_jobs):
                why["already read"] += 1
            else:
                targets.append({"job": job, "bill_id": r["bill_id"], "sector": SECTOR_NAME[sec], "slot": s,
                                "file_type": f["type"], "filename": n,
                                "url": bt.FILE_URL.format(addl=f["addl"] or "", name=quote(n)),
                                "name_of_work": r["name_of_work"]})
            seen.add((job, n.lower()))
    summary = {"built": datetime.now().isoformat(timespec="seconds"), "bills": len(bills),
               "bills_not_listed": unlisted, "bills_with_no_papers": sum(not files.get(r["bill_id"]) for r in bills),
               "targets": len(targets), "works_with_targets": len({t["job"] for t in targets}),
               "targets_by_slot": dict(Counter(t["slot"] for t in targets)),
               "targets_by_sector": dict(Counter(t["sector"] for t in targets)),
               "dropped": dict(sorted(why.items()))}
    bt.save(TARGETS, targets)
    bt.save(SUMMARY, summary)
    print(json.dumps(summary, indent=1, ensure_ascii=False))


def cmd_extra():
    """Add papers of bills in site_bills.json that BBMP's page did not list (they came from Vonter's copy)."""
    files, targets = bt.load(FILES, {}), bt.load(TARGETS, [])
    names, rh_jobs = bt.already_read()
    sec = {r["job_number"]: r["sector"] for r in json.loads(SORTED.read_text()) if r["sector"]}
    seen, n = {(t["job"], t["filename"].lower()) for t in targets}, 0
    for r in json.loads((DIR / "site_bills.json").read_text()):
        if r["bill_id"] in files:
            continue
        for f in json.loads(r["files"] or "[]"):
            name, job = f["name"], r["job_number"]
            s, key = bt.slot_of(name), (job, name.lower())
            if s in (ROAD_SLOTS if sec[job] == "roads" else OTHER_SLOTS) and not private(name) \
                    and not bt.EMPTY.search(name) and key not in seen and name.lower() not in names \
                    and not (s == "WB-RH" and job in rh_jobs):
                n += 1
                targets.append({"job": job, "bill_id": r["bill_id"], "sector": SECTOR_NAME[sec[job]], "slot": s,
                                "file_type": f["type"], "filename": name,
                                "url": bt.FILE_URL.format(addl="1", name=quote(name)),
                                "name_of_work": r["work_description"]})
            seen.add(key)
    bt.save(TARGETS, targets)
    print(f"{n} papers added, {len(targets)} on the list")


if __name__ == "__main__":
    {"extra": cmd_extra, "sort": cmd_sort, "files": cmd_files, "targets": cmd_targets}[sys.argv[2]]()
