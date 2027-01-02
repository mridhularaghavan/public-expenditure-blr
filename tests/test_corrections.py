"""Hand corrections (ped/corrections.py): a value read by eye wins, and turns
itself off when the model's read changes.

    pytest tests/test_corrections.py        (from ped-map)
"""
from ped import corrections as c

CC_FIX = {"J1": {"completion_date": "2022-02-28", "was": "2022-09-28", "verified_on": "2026-07-30"}}


def test_completion_fix_reaches_the_rows_the_page_reads():
    cc = {"J1": [{"completion_date": "2022-09-28", "filename": "a.pdf"}]}
    assert c.fix_completion_rows(cc, CC_FIX) == {"J1"}
    row = cc["J1"][0]
    assert row["completion_date"] == "2022-02-28"
    assert c.is_hand(row["read_by"]) and c.hand_date(row["read_by"]) == "2026-07-30"


def test_completion_fix_turns_off_when_the_read_changes():
    cc = {"J1": [{"completion_date": "2022-03-01"}]}
    assert c.fix_completion_rows(cc, CC_FIX) == set()
    assert cc["J1"][0]["completion_date"] == "2022-03-01"


def test_completion_records_for_contracts():
    out = {}
    assert c.completion_records(out, CC_FIX) == 1
    assert out["J1"]["completion_date"] == "2022-02-28"
    assert out["J1"]["corrected"]["was"] == "2022-09-28"


def test_hand_agreement_wins_and_keeps_model_file():
    rows = [{"agreement_date": "2023-01-05", "filename": "wo6.pdf", "agreement_value": "100"},
            {"agreement_date": "2023-01-05", "agreement_value": "90", "filename": None,
             "read_by": "human, 2026-09-24 (wins over model rows)"}]
    got, on = c.prefer_hand_reading(rows, bool)
    assert on == "2026-09-24"
    assert got == [{"agreement_date": "2023-01-05", "filename": "wo6.pdf", "agreement_value": "90",
                    "read_by": "human, 2026-09-24 (wins over model rows)"}]


def test_no_hand_agreement_leaves_rows_alone():
    rows = [{"agreement_date": "2023-01-05"}]
    assert c.prefer_hand_reading(rows, bool) == (rows, None)


def test_origin_fix_clears_only_the_wrong_group():
    sn = {"J1": [{"filename": "s.pdf", "request_source": "minister"},
                 {"filename": "t.pdf", "request_source": "minister"}]}
    c.fix_origin_rows(sn, [{"job": "J1", "file": "s.pdf", "was": "minister"}])
    assert [x["request_source"] for x in sn["J1"]] == [None, "minister"]


def test_amount_fix_applies_only_while_value_is_was():
    pages = {"K": {"events": [{"type": "agreement", "value": 5_000_000_00, "review": {}},
                              {"type": "sanction", "value": 7, "review": {}}]}}
    fx = {"K": {"agreement": {"was": 5_000_000_00, "value": 5_000_000,
                              "why": "agrees with the Road History sheet (Rs 50,00,000)"},
                "sanction": {"was": 8, "value": 1, "why": ""}}}
    assert c.fix_amounts(pages, fx) == {"K"}
    a, s = pages["K"]["events"]
    assert a["value"] == 5_000_000 and a["review"]["auto_checked"] and "Road History" in a["review"]["check"]
    assert s["value"] == 7


def test_amount_fix_can_give_its_own_check_text():
    pages = {"K": {"events": [{"type": "completion", "value": 2595052, "review": {}}]}}
    c.fix_amounts(pages, {"K": {"completion": {"was": 2595052, "value": 25950524, "why": "", "check": "last digit missed"}}})
    e = pages["K"]["events"][0]
    assert e["value"] == 25950524 and e["review"]["check"] == "last digit missed"


def test_every_kind_loads_from_the_repo():
    for kind in c.KINDS:
        assert c.load(kind) is not None


def test_twin_agreement_goes_to_one_work_only():
    rows = [{"filename": "a.pdf", "agreement_value": "15778787", "agreement_date": "2022-12-30"},
            {"filename": "b.pdf", "agreement_value": "88578262", "agreement_date": "2022-09-02"}]
    fx = {"J~243": {"file": "a.pdf", "contract_value": 1578787, "agreement_date": "2022-12-30",
                    "read_on": "2026-12-14", "was": {"agreement_value": 15778787}}}
    own, on = c.twin_agreement(rows, "J", "J~243", fx)
    assert (own[0]["filename"], own[0]["agreement_value"], on) == ("a.pdf", 1578787, "2026-12-14")
    other, on = c.twin_agreement(rows, "J", "J~198", fx)
    assert [x["filename"] for x in other] == ["b.pdf"] and on is None


def test_twin_agreement_off_when_read_changes():
    rows = [{"filename": "a.pdf", "agreement_value": "1578787"}]
    fx = {"J~243": {"file": "a.pdf", "contract_value": 1578787, "was": {"agreement_value": 15778787}}}
    assert c.twin_agreement(rows, "J", "J~198", fx) == (rows, None)
