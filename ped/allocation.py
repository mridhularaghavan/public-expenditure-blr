"""Expenditure allocation: where each recorded rupee lands. The one place for it.

Every work's paid amount lands, to the rupee, in exactly one of:
  ward               a 369 ward, by the crosswalk's allocation_weight (ped/crosswalk.py)
  city_wide_office   billed to a city-wide office (ward map "special"); never spread
  unallocated        no usable location: no ward map, no ward number, ward not on
                     its map, or the part of an old ward outside the 369 outline

Rules (Mridhula, 11 Dec 2026)
* Proportional by area for every overlap. No threshold decides money or listing.
* A ward lists a work when the work gives it rupees (or the work has no
  payments yet and touches the ward). Work counts are never split.
* overlap_band is description only (sort, filter).
* Amounts are split per bill financial year, by largest remainder, so every
  (work, financial year) adds back to its bills exactly. Integers only.

Consumers read allocate()'s rows or summarise(); none computes ward money itself.
"""
from __future__ import annotations

from collections import defaultdict

from ped import crosswalk as xw

WARD, CITY_WIDE, UNALLOCATED = "ward", "city_wide_office", "unallocated"
BUCKETS = (WARD, CITY_WIDE, UNALLOCATED)

ROW_FIELDS = ["work_key", "job", "sector", "status", "fy", "paid_rs_fy", "bucket", "reason",
              "ward_key", "corporation", "hist_ward_id", "allocation_weight", "hist_overlap_pct",
              "overlap_band", "allocated_rs", "mapping_version"]


def fy(date: str) -> str:
    """Indian financial year of an ISO date: '2023-07-01' -> '2023-24'."""
    y, m = int(date[:4]), int(date[5:7])
    start = y if m >= 4 else y - 1
    return f"{start}-{str(start + 1)[2:]}"


def split(amount: int, weights: list[float]) -> list[int]:
    """Integers adding to amount, in proportion to weights (largest remainder).

    Ties go to the earlier weight, so the result is deterministic.
    """
    tot = sum(weights)
    if amount == 0 or tot <= 0:
        return [0] * len(weights)
    raw = [amount * w / tot for w in weights]
    out = [int(r // 1) for r in raw]
    left = amount - sum(out)
    order = sorted(range(len(raw)), key=lambda i: (-(raw[i] - out[i]), i))
    for i in order[:left]:
        out[i] += 1
    return out


def targets(work: dict, crosswalk: dict) -> list[dict]:
    """Where a work's money goes: [{bucket, reason, ward_key, ..., weight}]."""
    ow = work.get("old_ward") or {}
    scheme, number = ow.get("scheme"), ow.get("number")
    if scheme == "special":
        return [dict(bucket=CITY_WIDE, reason="city_wide_office", weight=1.0)]
    if scheme not in xw.HIST:
        return [dict(bucket=UNALLOCATED, reason="no_ward_map", weight=1.0)]
    hid = xw.hist_id(scheme, number)
    if hid is None:
        return [dict(bucket=UNALLOCATED, reason="no_ward_number", weight=1.0)]
    rows = crosswalk.get(hid)
    if not rows:
        return [dict(bucket=UNALLOCATED, reason="ward_not_on_map", hist_ward_id=hid, weight=1.0)]
    out = []
    for r in rows:
        w = r["allocation_weight"]
        if w <= 0:
            continue
        if r["current_ward_id"] == xw.OUTSIDE:
            out.append(dict(bucket=UNALLOCATED, reason="outside_369", hist_ward_id=hid, weight=w))
        else:
            out.append(dict(bucket=WARD, reason="", ward_key=r["current_ward_id"],
                            corporation=r["current_corporation_name"], hist_ward_id=hid, weight=w,
                            hist_overlap_pct=r.get("hist_overlap_pct", 100 * w),
                            overlap_band=r["overlap_band"], mapping_version=r["mapping_version"]))
    return out


def bills_by_fy(work: dict) -> dict[str, int]:
    """{financial year: rupees} from the work's bill events; adds to paid_rs."""
    out: dict[str, int] = defaultdict(int)
    for e in work.get("events") or []:
        if e.get("type") == "bill" and e.get("value"):
            out[fy(e["date"])] += int(e["value"])
    if sum(out.values()) != int(work.get("paid_rs") or 0):
        raise ValueError(f"{work['key']}: bills add to {sum(out.values())}, paid_rs is {work.get('paid_rs')}")
    return dict(sorted(out.items()))


def allocate(works, crosswalk: dict) -> list[dict]:
    """One row per (work, financial year, target). allocated_rs adds to each bill year."""
    rows = []
    for w in works:
        tg = targets(w, crosswalk)
        by_fy = bills_by_fy(w) or {"": 0}
        for year, amount in by_fy.items():
            parts = split(amount, [t["weight"] for t in tg])
            for t, rs in zip(tg, parts):
                rows.append(dict(
                    work_key=w["key"], job=w.get("job"), sector=w.get("sector"), status=w.get("status"),
                    fy=year, paid_rs_fy=amount, bucket=t["bucket"], reason=t["reason"],
                    ward_key=t.get("ward_key", ""), corporation=t.get("corporation", ""),
                    hist_ward_id=t.get("hist_ward_id", ""), allocation_weight=t["weight"],
                    hist_overlap_pct=t.get("hist_overlap_pct", 100 * t["weight"]), overlap_band=t.get("overlap_band", ""),
                    allocated_rs=rs, mapping_version=t.get("mapping_version", xw.VERSION)))
    return rows


def work_ward(rows) -> dict[tuple[str, str], dict]:
    """{(work_key, ward_key): {allocated_rs, weight, band}} over all years."""
    out: dict[tuple[str, str], dict] = {}
    for r in rows:
        if r["bucket"] != WARD:
            continue
        k = (r["work_key"], r["ward_key"])
        d = out.setdefault(k, dict(allocated_rs=0, allocation_weight=r["allocation_weight"],
                                   hist_overlap_pct=r["hist_overlap_pct"], overlap_band=r["overlap_band"],
                                   hist_ward_id=r["hist_ward_id"]))
        d["allocated_rs"] += r["allocated_rs"]
    return out


def listed(rows, works_paid: dict[str, int]) -> dict[str, list[str]]:
    """{ward_key: [work_key, ...]}: works a ward lists (gives it rupees, or not yet paid)."""
    out: dict[str, list[str]] = defaultdict(list)
    for (wk, ward), d in work_ward(rows).items():
        if d["allocated_rs"] > 0 or works_paid.get(wk, 0) == 0:
            out[ward].append(wk)
    return dict(out)


def summarise(rows) -> dict:
    """Totals by bucket, and by ward / corporation / sector / fy / band within buckets."""
    tot = defaultdict(int)
    by = {k: defaultdict(lambda: defaultdict(int)) for k in ("ward", "corporation", "sector", "fy", "band", "reason")}
    works = defaultdict(set)
    for r in rows:
        b, rs = r["bucket"], r["allocated_rs"]
        tot[b] += rs
        if rs > 0 or r["paid_rs_fy"] == 0:
            works[b].add(r["work_key"])
        by["sector"][r["sector"]][b] += rs
        by["fy"][r["fy"]][b] += rs
        by["reason"][r["reason"] or b][b] += rs
        if b == WARD:
            by["ward"][r["ward_key"]][r["overlap_band"]] += rs
            by["corporation"][r["corporation"]][r["overlap_band"]] += rs
            by["band"][r["overlap_band"]][b] += rs
    return dict(total_rs=sum(tot.values()), buckets=dict(tot),
                distinct_works={b: len(s) for b, s in works.items()},
                all_works=len({r["work_key"] for r in rows}),
                **{k: {kk: dict(vv) for kk, vv in v.items()} for k, v in by.items()})


# -------------------------------------------------------------------- export
def export(works, crosswalk: dict, out_dir, ward_names: dict[str, str] | None = None) -> dict[str, int]:
    """Write the team data files for the allocation. Returns {file: rows}.

    14_allocation.csv               one row per (work, bill financial year, target)
    15_ward_crosswalk.csv           the crosswalk itself (ped/crosswalk.py)
    16_ward_allocation.csv          per 369 ward x sector x overlap band: rupees, works
    17_allocation_reconciliation.csv per bucket x reason x sector x financial year: rupees
    """
    import csv
    from pathlib import Path

    out_dir = Path(out_dir)
    works = list(works)
    rows = allocate(works, crosswalk)
    paid = {w["key"]: int(w.get("paid_rs") or 0) for w in works}
    sector = {w["key"]: w.get("sector") for w in works}

    def write(name, recs, fields):
        # every team file carries review_status (pipeline/build_processed.py)
        with (out_dir / name).open("w", newline="", encoding="utf-8") as fh:
            wr = csv.DictWriter(fh, fieldnames=fields + ["review_status"], lineterminator="\n",
                                extrasaction="ignore")
            wr.writeheader()
            for r in recs:
                wr.writerow({**{k: (f"{v:.12g}" if isinstance(v, float) else v) for k, v in r.items()},
                             "review_status": "derived by rule"})
        return len(recs)

    n = {}
    n["14_allocation.csv"] = write("14_allocation.csv", rows, ROW_FIELDS)
    xrows = sorted((r for rs in crosswalk.values() for r in rs),
                   key=lambda r: (r["hist_boundary_version"], int(r["hist_ward_no"]), r["current_ward_id"]))
    n["15_ward_crosswalk.csv"] = write("15_ward_crosswalk.csv", xrows, xw.FIELDS)

    ww = work_ward(rows)
    shown = listed(rows, paid)
    agg: dict[tuple, dict] = {}
    for ward, keys in shown.items():
        for k in keys:
            d = ww[(k, ward)]
            a = agg.setdefault((ward, sector[k], d["overlap_band"]),
                               dict(ward_key=ward, ward_name=(ward_names or {}).get(ward, ""),
                                    corporation=ward.split("-")[0], sector=sector[k],
                                    overlap_band=d["overlap_band"], works_listed=0, attributed_rs=0,
                                    paid_rs_full=0))
            a["works_listed"] += 1
            a["attributed_rs"] += d["allocated_rs"]
            a["paid_rs_full"] += paid[k]
    n["16_ward_allocation.csv"] = write("16_ward_allocation.csv", [agg[k] for k in sorted(agg)],
                                        ["ward_key", "ward_name", "corporation", "sector", "overlap_band",
                                         "works_listed", "attributed_rs", "paid_rs_full"])
    rec: dict[tuple, int] = defaultdict(int)
    for r in rows:
        rec[(r["bucket"], r["reason"] or r["bucket"], r["sector"], r["fy"])] += r["allocated_rs"]
    n["17_allocation_reconciliation.csv"] = write(
        "17_allocation_reconciliation.csv",
        [dict(bucket=b, reason=re_, sector=s, fy=f, rs=v) for (b, re_, s, f), v in sorted(rec.items())],
        ["bucket", "reason", "sector", "fy", "rs"])
    return n
