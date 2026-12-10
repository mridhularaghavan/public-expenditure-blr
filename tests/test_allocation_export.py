"""The allocation team files (15-18) agree with ped/allocation.py and with each other."""
import csv
import glob
import json
from collections import defaultdict
from pathlib import Path

import pytest

from ped import allocation as al, config, crosswalk as xw

SITE = config.REPO / "data" / "site"


def read(p):
    with open(p, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    works = [json.loads(Path(f).read_text()) for f in sorted(glob.glob(str(SITE / "work" / "*.json")))]
    if not works:
        pytest.skip("no data/site/work built")
    out = tmp_path_factory.mktemp("alloc")
    cw = xw.load()
    al.export(works, cw, out)
    meta = json.loads((SITE / "meta.json").read_text())
    return works, cw, out, meta


def test_reconciliation_file_adds_to_city_total(built):
    _, _, out, meta = built
    assert sum(int(r["rs"]) for r in read(out / "18_allocation_reconciliation.csv")) == meta["city_paid_rs"]


def test_detail_rows_add_to_each_bill_year(built):
    works, _, out, _ = built
    got = defaultdict(int)
    for r in read(out / "15_allocation.csv"):
        got[(r["work_key"], r["fy"])] += int(r["allocated_rs"])
    want = {(w["key"], y): v for w in works for y, v in (al.bills_by_fy(w) or {"": 0}).items()}
    assert dict(got) == want


def test_ward_file_matches_detail(built):
    _, _, out, _ = built
    det = defaultdict(int)
    for r in read(out / "15_allocation.csv"):
        if r["bucket"] == al.WARD:
            det[r["ward_key"]] += int(r["allocated_rs"])
    ward = defaultdict(int)
    for r in read(out / "17_ward_allocation.csv"):
        ward[r["ward_key"]] += int(r["attributed_rs"])
    assert ward == det
    assert len(ward) == 369


def test_city_wide_never_in_a_ward(built):
    _, _, out, _ = built
    for r in read(out / "15_allocation.csv"):
        if r["bucket"] == al.CITY_WIDE:
            assert r["ward_key"] == "" and r["hist_ward_id"] == ""


def test_crosswalk_file_is_the_crosswalk(built):
    _, cw, out, _ = built
    rows = read(out / "16_ward_crosswalk.csv")
    assert len(rows) == sum(len(v) for v in cw.values())
    w = {(r["hist_ward_id"], r["current_ward_id"]): float(r["allocation_weight"]) for r in rows}
    for hid, parts in cw.items():
        for p in parts:
            assert abs(w[(hid, p["current_ward_id"])] - p["allocation_weight"]) < 1e-9


def test_package_describes_every_column(built):
    """datapackage.json lists exactly the columns the files carry."""
    _, _, out, _ = built
    pkg = json.loads((config.REPO / "data" / "datapackage.json").read_text())
    by = {Path(r["path"]).name: [f["name"] for f in r["schema"]["fields"]] for r in pkg["resources"]
          if isinstance(r["path"], str)}
    for name in ("15_allocation.csv", "16_ward_crosswalk.csv", "17_ward_allocation.csv",
                 "18_allocation_reconciliation.csv"):
        with open(out / name, newline="") as fh:
            assert next(csv.reader(fh)) == by[name], name
