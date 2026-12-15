"""The bills schema (ped/schemas/bills.py): stops and flags agreed 16 Dec 2026."""
import copy

import pytest

from ped.schemas import SchemaError, bills, require

GOOD = {
    "_source": "test", "_pulled": "2026-12-16T10:00:00", "_range": ["2026-10-01", "2026-11-30"],
    "rows": [{"bill_id": "1", "job_number": "040-23-000011", "name_of_work": "Road work",
              "contractor": "M/s. Sri Sai & Co", "br_number": "000001", "br_date": "2026-09-01",
              "rtgs_number": "000002", "rtgs_date": "2026-10-05",
              "gross_rs": 1000, "deduction_rs": 100, "nett_rs": 900}],
}


def one(**change):
    p = copy.deepcopy(GOOD)
    p["rows"][0].update(change)
    return bills.check(p)


def test_good_pull_passes():
    r = require(bills.check(GOOD))
    assert r.ok and not r.flags


def test_o_prefix_and_missing_bill_date_allowed():
    assert one(job_number="o124-23-000002", br_number=None, br_date=None).ok


@pytest.mark.parametrize("change,field", [
    ({"job_number": "40-23-11"}, "job_number"),
    ({"gross_rs": 1000.5}, "gross_rs"),
    ({"gross_rs": 0, "deduction_rs": 0, "nett_rs": 0}, "gross_rs"),
    ({"deduction_rs": 2000}, "deduction_rs"),
    ({"rtgs_date": "2026-12-01"}, "rtgs_date"),
    ({"rtgs_date": "2026-02-30"}, "rtgs_date"),
    ({"br_date": "2026-10-06"}, "br_date"),
    ({"contractor": "Ravi 9844512345"}, "contractor"),
    ({"contractor": "ravi@example.com"}, "contractor"),
    ({"contractor": " "}, "contractor"),
    ({"name_of_work": ""}, "name_of_work"),
    ({"bill_id": ""}, "bill_id"),
])
def test_stops(change, field):
    r = one(**change)
    assert not r.ok and field in {f for _, f, _ in r.stops}
    with pytest.raises(SchemaError):
        require(r)


def test_column_missing_or_new_stops():
    p = copy.deepcopy(GOOD)
    del p["rows"][0]["contractor"]
    assert not bills.check(p).ok
    p = copy.deepcopy(GOOD)
    p["rows"][0]["phone"] = "x"
    assert not bills.check(p).ok


def test_same_bill_id_twice_stops():
    p = copy.deepcopy(GOOD)
    p["rows"].append(copy.deepcopy(p["rows"][0]))
    assert not bills.check(p).ok


@pytest.mark.parametrize("change,field", [
    ({"gross_rs": 100 * 10**7 + 1, "deduction_rs": 0, "nett_rs": 100 * 10**7 + 1}, "gross_rs"),
    ({"nett_rs": 899}, "nett_rs"),
    ({"br_date": "2014-12-31"}, "br_date"),
    ({"deduction_rs": -100, "nett_rs": 1100}, "deduction_rs"),
])
def test_flags_pass_but_are_listed(change, field):
    r = one(**change)
    assert r.ok and field in {f for _, f, _ in r.flags}
