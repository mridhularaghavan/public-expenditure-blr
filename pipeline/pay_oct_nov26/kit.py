#!/usr/bin/env python3
"""November 2026 bills for works already on the site: which papers to read.

    python3 pipeline/pay_oct_nov26/kit.py files     list each bill's papers (BBMP, resumable)
    python3 pipeline/pay_oct_nov26/kit.py targets   drop papers already read -> targets.json

Main Mac only (needs the built site, web/work/, and the extracted CSVs).
Scope (Mridhula, 16 Dec 2026): bills paid 1-30 Nov 2026 whose job is already
on the site ("site works only"). New works wait for a v2 works list (25 Nov rule).
Sectors read: Roads, Parks, Lakes only (demo sectors, 24 Nov 2026); bills on
other sectors' works need no paper read.

A job number can be two works. If a bill's job number belongs to more than one
work on the site, the bill is held out (it prints no ward map), as on 25 Nov.

Reuse: bill file listing (LoadWBFiles; PAN/GST/licence names never stored),
placeholder and slot rules, and the "already read" search all come from
pipeline/pay_aug_oct26/build_targets.py.
"""
import glob
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pay_aug_oct26"))
import build_targets as bt  # noqa: E402

PAYMENTS = HERE / "payments_oct_nov26.json"
FILES = HERE / "bill_files.json"
TARGETS = HERE / "targets.json"
SUMMARY = HERE / "summary.json"
NOV = ("2026-11-01", "2026-11-30")
SECTOR = {"roads": bt.ROAD_CAT, "parks": bt.PARKS, "lakes": bt.LAKES}


def site_works():
    """{job: [(sector, ward scheme)]} for every work on the built site."""
    out = {}
    for f in glob.glob(str(bt.config.REPO / "web/work/*.json")):
        d = json.loads(Path(f).read_text())
        out.setdefault(d["job"], []).append((d.get("sector"), str((d.get("ow") or [0, 0, ""])[2] or "")))
    return out


def nov_bills():
    """(kept, held) November bills on site works. Held: job number is two site works."""
    site = site_works()
    rows = [r for r in json.loads(PAYMENTS.read_text())["rows"]
            if NOV[0] <= r["rtgs_date"] <= NOV[1] and r["job_number"] in site]
    kept = [dict(r, sector=site[r["job_number"]][0][0]) for r in rows if len(site[r["job_number"]]) == 1]
    held = [r for r in rows if len(site[r["job_number"]]) > 1]
    return kept, held


def cmd_files():
    kept, _ = nov_bills()
    bills = sorted({r["bill_id"] for r in kept if r["sector"] in SECTOR})
    have = bt.load(FILES, {})
    todo = [b for b in bills if b not in have]
    print(f"{len(bills)} bills on road / park / lake site works, {len(todo)} to list", flush=True)
    for i, b in enumerate(todo, 1):                    # one at a time: the server was slow on 16 Dec
        d = bt.get({"pAction": "LoadWBFiles", "pWorkBillID": b}, method="POST")
        have[b] = [{"type": f.get("rFileType"), "addl": f.get("raddl"), "name": f.get("rFileName")}
                   if not bt.PRIVATE.match(f.get("rFileName") or "") else {"type": "private slot", "name": None}
                   for f in d]
        if i % 10 == 0 or i == len(todo):
            bt.save(FILES, have)
            print(f"  {i}/{len(todo)}", flush=True)
    bt.save(FILES, have)


def already_read():
    """bt.already_read() skips pay_aug_oct26's own reads (it was written for that run); add them back."""
    names, rh_jobs = bt.already_read()
    for k, v in bt.load(HERE.parent / "pay_aug_oct26" / "state.json", {}).items():
        if isinstance(v, dict) and v.get("filename") and v.get("read") == "ok":
            names.add(v["filename"].lower())
    return names, rh_jobs


def cmd_targets():
    kept, held = nov_bills()
    files = bt.load(FILES, {})
    names, rh_jobs = already_read()
    why, seen, targets = Counter(), set(), []
    for r in kept:
        sec = SECTOR.get(r["sector"])
        if not sec:
            why["bill on another sector (no paper read)"] += 1
            continue
        job = r["job_number"]
        for f in files.get(r["bill_id"], []):
            n = (f["name"] or "").strip()
            s = bt.slot_of(n)
            if f.get("type") == "private slot" or bt.PRIVATE.match(n):
                why["private slot (WO-11/12/13)"] += 1
                continue
            if not s or s not in bt.SECTOR_SLOTS[sec]:
                why["other slot"] += 1
                continue
            if bt.EMPTY.search(n):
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
            targets.append({"job": job, "bill_id": r["bill_id"], "sector": sec, "slot": s,
                            "file_type": f["type"], "filename": n,
                            "url": bt.FILE_URL.format(addl=f["addl"], name=quote(n)),
                            "name_of_work": r["name_of_work"]})
    summary = {"built": datetime.now().isoformat(timespec="seconds"),
               "nov_bills_on_site_works": len(kept) + len(held),
               "held_two_works": [r["bill_id"] + " " + r["job_number"] for r in held],
               "bills_by_sector": dict(Counter(r["sector"] for r in kept)),
               "targets": len(targets), "jobs_with_targets": len({t["job"] for t in targets}),
               "targets_by_slot": dict(Counter(t["slot"] for t in targets)),
               "targets_by_sector": dict(Counter(t["sector"] for t in targets)),
               "dropped": dict(sorted(why.items()))}
    bt.save(TARGETS, targets)
    bt.save(SUMMARY, summary)
    print(json.dumps(summary, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    {"files": cmd_files, "targets": cmd_targets}[sys.argv[1]]()
