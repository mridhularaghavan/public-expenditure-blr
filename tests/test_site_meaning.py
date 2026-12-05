"""Meaning check (ped/checks/site_summary.py).

    pytest tests/test_site_meaning.py        (from ped-map)

The committed data/site must pass every hard check. Planted errors on a tiny
made-up site must each be caught, and a comparison must flag what moved.
"""
import copy
import json
from pathlib import Path

import pytest

from ped.checks.site_summary import compare, hard_checks, load, summary
from ped.config import REPO


def test_committed_site_passes():
    assert hard_checks(load(REPO), REPO) == []


# ---- a tiny site: 2 works in one ward; one counted (60%), one not (30%)
WORKS = {
    "001-23-000001~198": {"sector": "roads", "paid_rs": 1_000_000, "wards": [{"ward": "east-1", "pct": 60.0}]},
    "002-23-000001~243": {"sector": "parks", "paid_rs": 500_000, "wards": [{"ward": "east-1", "pct": 30.0}]},
}


def tiny():
    works = {k: {"key": k, "job": k[:13], "status": "paid", "bills": 1, "tender": None, "documents": [],
                 "events": [], **v} for k, v in WORKS.items()}
    ward = {"key": "east-1", "name": "Test Ward",
            "sectors": {"roads": {"works": 1, "paid_rs": 1_000_000}},
            "partial": {"works": 1, "package_rs": 500_000},
            "works": [{"key": k, "sector": w["sector"], "paid_rs": w["paid_rs"],
                       "majority": w["wards"][0]["pct"] > 50} for k, w in works.items()]}
    meta = {"city_paid_rs": 1_500_000,
            "city": {"roads": {"works": 1, "paid_rs": 1_000_000}, "parks": {"works": 1, "paid_rs": 500_000}}}
    return {"works": works, "ward": ward, "meta": meta, "n12": 0}   # ₹0.15 cr rounds to 0


def write(t, root: Path) -> Path:
    site = root / "data" / "site"
    (site / "work").mkdir(parents=True)
    (site / "ward").mkdir()
    for k, w in t["works"].items():
        (site / "work" / f"{k.replace('~', '_')}.json").write_text(json.dumps(w))
    (site / "ward" / "east-1.json").write_text(json.dumps(t["ward"]))
    (site / "meta.json").write_text(json.dumps(t["meta"]))
    (root / "NUMBERS.md").write_text(f"| ID | n |\n|---|---|\n| N12 | {t['n12']:,} | Rs crore |\n")
    return root


def check(t, tmp_path):
    root = write(t, tmp_path)
    return hard_checks(load(root), root)


def test_tiny_site_passes(tmp_path):
    assert check(tiny(), tmp_path) == []


K1, K2 = list(WORKS)


def _total_off(t): t["meta"]["city_paid_rs"] += 1
def _n12_off(t): t["n12"] = 9
def _sector_off(t): t["meta"]["city"]["parks"]["works"] = 2
def _ward_total_off(t): t["ward"]["sectors"]["roads"]["paid_rs"] = 999
def _ward_count_off(t): t["ward"]["sectors"]["roads"]["works"] = 2
def _row_paid_off(t): t["ward"]["works"][0]["paid_rs"] = 7
def _majority_wrong(t): t["ward"]["works"][1]["majority"] = True
def _listed_twice(t): t["ward"]["works"].append(copy.deepcopy(t["ward"]["works"][0]))
def _no_work_page(t): t["ward"]["works"][0]["key"] = "999-23-000001~198"
def _partial_off(t): t["ward"]["partial"]["works"] = 0
def _field_missing(t): del t["works"][K1]["status"]
def _field_type(t): t["works"][K1]["paid_rs"] = "1000000"
def _ward_not_named(t): t["works"][K2]["wards"] = [{"ward": "west-9", "pct": 30.0}]


@pytest.mark.parametrize("plant", [
    _total_off, _n12_off, _sector_off, _ward_total_off, _ward_count_off, _row_paid_off, _majority_wrong,
    _listed_twice, _no_work_page, _partial_off, _field_missing, _field_type, _ward_not_named,
], ids=lambda f: f.__name__.strip("_"))
def test_planted_error_caught(plant, tmp_path):
    t = tiny()
    plant(t)
    assert check(t, tmp_path), f"{plant.__name__} was not caught"


# ---- comparing two summaries
def summaries(tmp_path, change):
    a = tiny()
    b = tiny()
    change(b)
    sa = summary(load(write(a, tmp_path / "a")))
    sb = summary(load(write(b, tmp_path / "b")))
    return compare(sa, sb)


def test_no_change_no_warning(tmp_path):
    lines, warn = summaries(tmp_path, lambda t: None)
    assert warn == 0 and any("unchanged" in x for x in lines)


def test_work_gone_warns(tmp_path):
    def drop(t):
        del t["works"][K2]
    lines, warn = summaries(tmp_path, drop)
    assert warn >= 1 and any(K2 in x and x.startswith("⚠️") for x in lines)


def test_city_total_change_warns(tmp_path):
    def more(t):
        t["meta"]["city_paid_rs"] += 10_000_000
    lines, warn = summaries(tmp_path, more)
    assert any(x.startswith("⚠️ City total") and "+₹1.0 cr" in x for x in lines)


def test_ward_reassignment_counted(tmp_path):
    def move(t):
        t["works"][K2]["wards"] = [{"ward": "east-1", "pct": 70.0}]
    lines, _ = summaries(tmp_path, move)
    assert any(x.endswith(f"Works counted in a different ward: 1 ({K2})") for x in lines)
