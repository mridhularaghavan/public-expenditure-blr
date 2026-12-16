"""A bill paid in parts is counted once (Mridhula, 16 Dec 2026).

BBMP paid 12 bills in two parts (75%, then the rest later). The Aug-Oct 2026
additions listed each again at its full amount on the later date, so 11 works
counted them twice (Rs 8.80 cr). pipeline/pay_aug_oct26/site_bills.py now holds
them out; each work's History box says so.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AO = ROOT / "pipeline/pay_aug_oct26"
TWICE = {"567830", "571349", "542867", "725877", "616496", "648612", "648606",
         "569516", "594642", "605145", "719574", "580631"}


def test_part_payments_not_on_the_site():
    kept = {b["bill_id"] for b in json.loads((AO / "site_bills_aug_oct26.json").read_text())}
    assert not kept & TWICE


def test_part_payments_held_with_reason():
    held = {b["bill_id"]: b["reason"] for b in json.loads((AO / "site_bills_held.json").read_text())}
    assert TWICE <= set(held)
    assert all(held[b].startswith("later part-payment of a bill already counted") for b in TWICE)


def test_each_work_says_so_in_its_history():
    hist = json.loads((ROOT / "data/work_history.json").read_text())["history"]
    works = {"197-23-000001", "038-23-000001", "040-23-000008", "020-23-000002", "317-25-000047",
             "317-25-000003", "067-23-000001", "043-23-000001", "202-23-000015", "205-23-000010",
             "072-23-000006"}
    for w in works:
        assert any(d == "2026-12-16" and "counted twice" in t for d, t in hist.get(w, [])), w
