"""Sector for a work that shares its job number with another work (16 Nov 2026).

One job number can be two works on different ward maps (e.g. 092-23-000004:
drains on the 198 map, name boards on the 243 map). The road list and the
sector list hold one row per JOB NUMBER, so both works got one sector, read
from both works' descriptions together. 15 of 20 sector mismatches in the
5-AC check were such works (qa_sector_5ac_2026-11-16/).

Fix: read each such work's OWN bills, with the same two readers that built
the lists. Nothing in either list changes; the 2,133 road jobs stay frozen.
  1. Road reader (out/road_job_list, v1): this work's bill descriptions and
     budget lines. Road or Mixed road package -> roads.
  2. Otherwise the sector reader (out/sector_job_list): sector of each bill,
     consultant bills left out, the sector with the most money wins.
  3. No sector word in this work's bills -> keep the job's sector.
A sector the site does not cover (buildings, labour, waste...) -> None:
the work leaves the site, as a hand fix to such a sector already does.
"""
from __future__ import annotations

import sys
from pathlib import Path

from ped import config  # noqa: E402

TOP = config.DATA_DIR  # the frozen list builders live in out/, outside the repo
sys.path.insert(0, str(TOP / "out" / "road_job_list"))
sys.path.insert(0, str(TOP / "out" / "sector_job_list"))
import build_road_job_list as v1  # noqa: E402
import build_sector_job_list as sj  # noqa: E402

TO_SITE = {sj.ROAD: "roads", sj.DRAIN: "drains", sj.WATER: "water", sj.PARK: "parks",
           sj.LAKE: "lakes", sj.LIGHT: "streetlights"}


def _uniq(vals):
    return list(dict.fromkeys(str(v).strip() for v in vals if v is not None and str(v).strip() and str(v) != "nan"))


def work_sector(bills, ward_name, job_sector, in_road_list):
    """(sector or None, method, why) for one work, from its own bills.

    bills: this work's bill rows (work_description, contractor_name, gross, category).
    """
    if bills is None or not len(bills):
        return job_sector, "job sector (no bills on this ward map)", ""
    wn = [ward_name] if ward_name else []
    descs = _uniq(bills.work_description)
    cats = _uniq(bills.category)
    text = " || ".join(descs)
    status = v1.classify(text, cats, wn)[0]
    if status in ("Road", "Mixed road package"):
        return "roads", "road reader on this work's bills", status
    money = {}
    consult = bills.contractor_name.fillna("").astype(str).str.contains(sj.PAYEE_CONSULT)
    use = bills[~consult] if (~consult).any() else bills
    for d, g in zip(use.work_description, use.gross):
        sec, _ = sj.bill_sector(v1.clean(str(d or ""), wn))
        if sec:
            money[sec] = money.get(sec, 0) + int(g or 0)
    if not money:
        return job_sector, "job sector (no sector word in this work's bills)", status
    prim = max(money, key=money.get)
    if prim == sj.ROAD_LATE:
        # Road work the frozen list's words miss. Roads only if the job is on the list.
        return ("roads" if in_road_list else None), "sector reader on this work's bills", prim
    return TO_SITE.get(prim), "sector reader on this work's bills", prim
