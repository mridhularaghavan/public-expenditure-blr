"""The data rules in ped/rules.py, one group of tests per rule in CONTEXT.md.

    pytest tests/test_rules.py        (from ped-map)
"""
import json

import pandas as pd
import pytest

from ped.rules import (BILL_KEY, MAJORITY_PCT, counts_in_ward, dedupe_bills, iso_text, length_ok,
                       parse_iso_dates, repair_json, rupee_col, not_rateable)


# ---- JSON hyphen repair ("The hyphen between latitude and longitude breaks JSON two ways")
@pytest.mark.parametrize("raw, want", [
    ('{"start": [13.04093905488-, 77.5]}', [13.04093905488, 77.5]),             # trailing hyphen
    ('{"start": [13.04093905488- , 77.5]}', [13.04093905488, 77.5]),
    ('{"start": [12.9491863-77.5219331, 77.5219331]}', [12.9491863, 77.5219331]),  # fused pair
    ('{"start": [12.9491863-\n77.5219331, 77.5219331]}', [12.9491863, 77.5219331]),
    ('{"start": [13.006216890261877.54953309593613, 77.54953309593613]}',          # fused, no hyphen
     [13.0062168902618, 77.54953309593613]),
])
def test_repair_json_fixes_damage(raw, want):
    assert json.loads(repair_json(raw))["start"] == want


@pytest.mark.parametrize("good", [
    '{"start": [12.9491863, 77.5219331], "n": -3}',      # a real minus sign
    '{"dates": ["2023-01-05", "2024-12-31"]}',           # hyphens inside strings
    '{"segment_no": "103/S-W0316/S12667"}',
    '{"pair": [12.5, 12.5]}',                            # equal values, not fused
])
def test_repair_json_leaves_good_json_alone(good):
    assert repair_json(good) == good


# ---- coordinates vs printed length (ratio band 0.30–1.20)
@pytest.mark.parametrize("ratio, want", [
    (None, None), (0.30, True), (0.85, True), (1.0, True), (1.20, True),
    (0.299, False), (1.201, False), (0.0, False), (12.0, False),
])
def test_length_ok(ratio, want):
    assert length_ok(ratio) is want


# ---- ward majority (MORE than half; 10 Nov 2026)
def test_majority_threshold_is_50():
    assert MAJORITY_PCT == 50.0


@pytest.mark.parametrize("pct, want", [(100, True), (50.01, True), (50, False), (50.0, False), (4, False), (0, False)])
def test_counts_in_ward(pct, want):
    assert counts_in_ward(pct) is want


# ---- ISO dates, never day-first
@pytest.mark.parametrize("v, want", [
    ("2023-03-04", "2023-03-04"),
    (" 2023-03-04 ", "2023-03-04"),
    ("2023-03-04T00:00:00", "2023-03-04"),
    ("2023-03-04 10:30", "2023-03-04"),
    (pd.Timestamp("2023-03-04"), "2023-03-04"),
    ("04-03-2023", None),          # day-first text is not guessed
    ("04/03/2023", None),
    ("1999-12-31", None),          # before 2000: a misread
    ("", None), (None, None), (float("nan"), None), (pd.NaT, None),
])
def test_iso_text(v, want):
    assert iso_text(v) == want


def test_parse_iso_dates_never_swaps_day_and_month():
    out = parse_iso_dates(pd.Series(["2023-03-04", "04-03-2023", "", None]))
    assert out.iloc[0] == pd.Timestamp(2023, 3, 4)         # 4 March, not 3 April
    assert out.iloc[1:].isna().all()


# ---- amounts are whole rupees
def test_rupee_col_casts_to_integers():
    out = rupee_col(pd.Series(["29764118.0", 29764118, 1234.5, "1234.6", None, "n/a"]))
    assert str(out.dtype) == "int64"
    assert out.tolist() == [29764118, 29764118, 1234, 1235, 0, 0]   # 1234.5 rounds to even


# ---- bills deduplicated by content, after the integer cast
def _bills(rows):
    pay = pd.DataFrame(rows, columns=["job_number", "bill_type", "gross_amount", "paid_on", "rtgs_number"])
    pay["gross"] = rupee_col(pay.gross_amount)
    return pay


def test_dedupe_bills_float_and_int_amounts_are_one_bill():
    pay = _bills([
        ("115-23-000014", "Part", "29764118.0", "2024-01-05", "R1"),
        ("115-23-000014", "Part", 29764118, "2024-01-05", "R1"),
    ])
    assert len(dedupe_bills(pay)) == 1


def test_dedupe_bills_keeps_different_bills():
    pay = _bills([
        ("115-23-000014", "Part", 100, "2024-01-05", "R1"),
        ("115-23-000014", "Part", 100, "2024-01-05", "R2"),     # other RTGS
        ("115-23-000014", "Final", 100, "2024-01-05", "R1"),    # other bill type
        ("115-23-000014", "Part", 100, None, None),             # billed, not yet paid
        ("149-23-000001", "Part", 100, "2024-01-05", "R1"),     # other job
    ])
    assert len(dedupe_bills(pay)) == 5


def test_bill_key():
    assert BILL_KEY == ["job_number", "bill_type", "gross", "paid_on", "rtgs_number"]



# ---- ward keys (ped/wards.py): one spelling for every source
@pytest.mark.parametrize("corp, n", [("North", "12"), ("North", 12.0), ("Bengaluru North City Corporation", "12")])
def test_ward_key_one_spelling(corp, n):
    from ped.wards import ward_key
    assert ward_key(corp, n) == "north-12"


def test_ward_key_from_overlap():
    from ped.wards import ward_key_from_overlap
    assert ward_key_from_overlap("West|86") == "west-86"


# ---- Ratings: no rating for hired labour, vehicles, machinery or tanker water
@pytest.mark.parametrize("title, want", [
    ("Providing Tractor & Labour for maintenance Roads & drains in ward No-100", True),
    ("Engaging tractor and labour for maintenance of roads and drains in Ward No.100, Garudacharpalya", True),
    ("Providing and engaging tractor and gang mans for maintenance of roads and drains", True),
    ("Engaging Tipper JCB and Labour for Ward Maintenance work in ward no 167", True),
    ("Supply of Water Through Tractor And Tanker at water Scarcity Area in Summer Season", True),
    ("Providing RCC Drain in 18th Main road upto storm water drain in ward no.88", False),
    ("Drilling of 03 Nos Borewells and Erection of Pump, Motor, Electrification and Providing New Pipeline", False),
    ("Supplying and laying of various bituminous mixes for repair of potholes", False),
    ("Maintenance of Begur Lake", False),
    ("", False),
])
def test_not_rateable(title, want):
    assert not_rateable(title) is want
