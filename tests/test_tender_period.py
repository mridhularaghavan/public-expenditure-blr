"""A tender's time to finish must come from its own row (ped/tender_period.py).
Cases are the shapes found in real notices on 2 Jan 2027."""
from ped.tender_period import find_period

LAKE = """Sl no
Name of the Work
EMD
Period of Completion
01
Improvements to Roads & drains at Garden Street Layout, Ramamurthynagara Ward No.90
100.00
2,00,000/-
3 Months
02
Improvements to roads & drains at Banjara Layout Cross roads
30.00
60,000/-
3 Months
03
Annual Maintenance of Horamavu Agara Lake
25.00
50,000/-
11 Months
Calendar of events:
Validity of Tenders : 90 Days""".splitlines()


def days(lines, title):
    got = find_period(lines, title)
    return got and (got[1], got[3])


def test_takes_the_tenders_own_row_not_row_one():
    assert days(LAKE, "Annual Maintenance of Horamavu Agara Lake") == (330, "own row")


def test_no_matching_row_and_different_periods_is_blank():
    assert days(LAKE, "Construction of a school building in Jayanagar") is None


def test_no_matching_row_but_one_period_for_all():
    same = [x.replace("11 Months", "3 Months") for x in LAKE]
    assert days(same, "Construction of a school building in Jayanagar") == (90, "all rows")


def test_ward_numbers_tell_rows_apart():
    t = ["Period of Completion", "1", "Annual Maintenance of roads in ward No 17", "15.00", "90 Days",
         "2", "Annual Maintenance of roads in ward No 18", "15.00", "365 Days"]
    assert days(t, "Annual Maintenance of roads in ward No 18") == (365, "own row")
    assert days(t, "Annual Maintenance of roads in ward No 19") is None      # a tie is not an answer


def test_contract_data_wins():
    assert days(["The Intended Completion Date for the whole", "of the Works is 6 months"] + LAKE,
                "Annual Maintenance of Horamavu Agara Lake") == (180, "contract data")


def test_table_run_into_one_line():
    line = ("Sl. NoName of WorkPeriod of Completion from the date of work orderCategory SC/ ST/ Others"
            "115Desilting of Drains by Silt and Tractor in ward no 15-kammagondanahalli28.4128410As per KPP portal"
            "365 daysSC216Pothole filling and road repair in ward no 16-shettyhalli20.0020000As per KPP portal"
            "90 daysOthers")
    assert days([line], "Pothole filling and road repair in ward no 16 shettyhalli") == (90, "own row")


def test_unrelated_clauses_are_not_read():
    for clause in ("Time for completion (1.1.9)\n14 days",
                   "The price Adjustment shall apply up to the end of original period of completion\n30 days",
                   "Stipulated  period of completion\nfive years"):
        assert days(clause.splitlines(), "Improvements to roads in ward 5") is None
