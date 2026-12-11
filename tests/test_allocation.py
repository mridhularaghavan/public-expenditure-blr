"""Expenditure allocation (ped/allocation.py): every rupee lands once, no thresholds."""
import glob
import json
from collections import defaultdict
from pathlib import Path

import pytest

from ped import allocation as al, config, crosswalk as xw

SITE = config.REPO / "data" / "site"


def bill(date, value):
    return {"type": "bill", "date": date, "value": value}


def work(key, scheme, number, bills, sector="roads"):
    return {"key": key, "job": key, "sector": sector, "status": "paid",
            "paid_rs": sum(b["value"] for b in bills), "events": bills,
            "old_ward": {"scheme": scheme, "number": number}}


def xwalk(*parts):
    """A tiny crosswalk: {hist_id: [(ward_key or OUTSIDE, weight)]}."""
    out = defaultdict(list)
    for hid, ward, w in parts:
        out[hid].append(dict(current_ward_id=ward, current_corporation_name=ward.split("-")[0],
                             allocation_weight=w, overlap_band=xw.band(w), mapping_version="test"))
    return dict(out)


# ------------------------------------------------------------------ unit
@pytest.mark.parametrize("amount,weights", [(100, [0.5, 0.5]), (7, [1, 1, 1]), (10**9 + 7, [0.6, 0.3, 0.1]),
                                            (1, [0.001, 0.999]), (0, [0.5, 0.5])])
def test_split_adds_exactly(amount, weights):
    out = al.split(amount, weights)
    assert sum(out) == amount and all(x >= 0 for x in out)


@pytest.mark.parametrize("d,f", [("2023-04-01", "2023-24"), ("2024-03-31", "2023-24"), ("2026-10-31", "2026-27")])
def test_financial_year(d, f):
    assert al.fy(d) == f


def test_small_overlaps_get_money_no_threshold():
    """A 3% overlap gets 3% of the rupees; nothing is dropped or rounded to a 50% rule."""
    cw = xwalk(("198-1", "north-1", 0.97), ("198-1", "north-2", 0.03), ("198-1", xw.OUTSIDE, 0.0))
    rows = al.allocate([work("a", "198", "1", [bill("2024-05-01", 1_000_000)])], cw)
    got = {r["ward_key"]: r["allocated_rs"] for r in rows if r["bucket"] == al.WARD}
    assert got == {"north-1": 970_000, "north-2": 30_000}
    assert al.listed(rows, {"a": 1_000_000}) == {"north-1": ["a"], "north-2": ["a"]}


def test_narrow_overlap_gets_no_money_or_listing():
    """xw-v2: a weight-0 row (narrow overlap) gets no rupees and no listing; its share went to the others."""
    cw = xwalk(("198-1", "north-1", 0.98), ("198-1", "north-2", 0.0), ("198-1", xw.OUTSIDE, 0.02))
    cw["198-1"][1]["hist_overlap_pct"] = 0.5          # the geography is still on the row
    rows = al.allocate([work("a", "198", "1", [bill("2024-05-01", 1_000)])], cw)
    got = {r["ward_key"] or r["reason"]: r["allocated_rs"] for r in rows}
    assert got == {"north-1": 980, "outside_369": 20}
    assert al.listed(rows, {"a": 1_000}) == {"north-1": ["a"]}
    assert sum(r["allocated_rs"] for r in rows) == 1_000


def test_city_wide_office_never_spread():
    rows = al.allocate([work("c", "special", "301", [bill("2024-05-01", 500)])], xwalk())
    assert [(r["bucket"], r["ward_key"]) for r in rows] == [(al.CITY_WIDE, "")]


@pytest.mark.parametrize("scheme,number,reason", [(None, "4", "no_ward_map"), ("", "4", "no_ward_map"),
                                                  ("198", None, "no_ward_number"), ("198", "999", "ward_not_on_map")])
def test_unresolved_goes_to_unallocated(scheme, number, reason):
    rows = al.allocate([work("u", scheme, number, [bill("2024-05-01", 500)])], xwalk(("198-1", "north-1", 1.0)))
    assert [(r["bucket"], r["reason"], r["allocated_rs"]) for r in rows] == [(al.UNALLOCATED, reason, 500)]


def test_outside_city_share_is_unallocated():
    cw = xwalk(("225-9", "west-1", 0.9), ("225-9", xw.OUTSIDE, 0.1))
    rows = al.allocate([work("o", "225", "9", [bill("2024-05-01", 1000)])], cw)
    s = al.summarise(rows)
    assert s["buckets"] == {al.WARD: 900, al.UNALLOCATED: 100}


def test_new_records_flow_through_same_rule():
    """A bill ingested later (new year) is allocated by the same weights and still reconciles."""
    cw = xwalk(("243-5", "east-3", 0.6), ("243-5", "east-4", 0.4), ("243-5", xw.OUTSIDE, 0.0))
    w = work("n", "243", "5", [bill("2024-05-01", 1001), bill("2027-01-15", 333)])
    rows = al.allocate([w], cw)
    by_fy = defaultdict(int)
    for r in rows:
        by_fy[r["fy"]] += r["allocated_rs"]
    assert dict(by_fy) == {"2024-25": 1001, "2026-27": 333}


def test_bills_must_match_paid():
    w = work("b", "198", "1", [bill("2024-05-01", 10)])
    w["paid_rs"] = 11
    with pytest.raises(ValueError):
        al.allocate([w], xwalk(("198-1", "north-1", 1.0)))


# ------------------------------------------------------------------ the real data
@pytest.fixture(scope="module")
def real():
    works = [json.loads(Path(f).read_text()) for f in sorted(glob.glob(str(SITE / "work" / "*.json")))]
    if not works:
        pytest.skip("no data/site/work built")
    meta = json.loads((SITE / "meta.json").read_text())
    rows = al.allocate(works, xw.load())
    return works, meta, rows


def test_four_buckets_reconcile_to_city_total(real):
    works, meta, rows = real
    s = al.summarise(rows)
    assert s["total_rs"] == meta["city_paid_rs"] == sum(w["paid_rs"] for w in works)
    assert set(s["buckets"]) <= set(al.BUCKETS)


@pytest.mark.parametrize("dim", ["sector", "fy"])
def test_reconcile_by_dimension(real, dim):
    works, _, rows = real
    want = defaultdict(int)
    for w in works:
        if dim == "sector":
            want[w["sector"]] += w["paid_rs"]
        else:
            for y, v in al.bills_by_fy(w).items():
                want[y] += v
    got = {k: sum(v.values()) for k, v in al.summarise(rows)[dim].items()}
    assert got == dict(want)


def test_no_work_double_counted(real):
    works, _, rows = real
    per = defaultdict(int)
    for r in rows:
        per[r["work_key"]] += r["allocated_rs"]
    assert per == {w["key"]: w["paid_rs"] for w in works if w["paid_rs"]} | {w["key"]: 0 for w in works if not w["paid_rs"]}


def test_ward_total_equals_listed_works(real):
    works, _, rows = real
    paid = {w["key"]: w["paid_rs"] for w in works}
    ww = al.work_ward(rows)
    s = al.summarise(rows)
    for ward, keys in al.listed(rows, paid).items():
        assert sum(ww[(k, ward)]["allocated_rs"] for k in keys) == sum(s["ward"][ward].values())


def test_city_wide_has_no_ward_and_counts_distinct(real):
    works, _, rows = real
    cw = [r for r in rows if r["bucket"] == al.CITY_WIDE]
    assert all(not r["ward_key"] for r in cw)
    special = {w["key"] for w in works if (w["old_ward"] or {}).get("scheme") == "special"}
    assert {r["work_key"] for r in cw} == special
    assert al.summarise(rows)["distinct_works"][al.CITY_WIDE] == len(special)


def test_every_crosswalk_part_carries_money(real):
    """No threshold: every (old ward, 369 ward) part a work touches gets a row."""
    works, _, rows = real
    cw = xw.load()
    have = {(r["work_key"], r["hist_ward_id"], r["ward_key"]) for r in rows if r["bucket"] == al.WARD}
    for w in works:
        hid = xw.hist_id((w["old_ward"] or {}).get("scheme"), (w["old_ward"] or {}).get("number"))
        for p in cw.get(hid, []):
            if p["current_ward_id"] != xw.OUTSIDE and p["allocation_weight"] > 0:
                assert (w["key"], hid, p["current_ward_id"]) in have


def test_band_tags_match_crosswalk(real):
    _, _, rows = real
    for r in rows:
        if r["bucket"] == al.WARD:
            assert r["overlap_band"] == xw.band(r["hist_overlap_pct"] / 100)
