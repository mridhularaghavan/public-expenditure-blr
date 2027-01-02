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


def test_printed_form_with_dots_and_duration_line():
    t = "Improvements to roads in ward 5"
    assert days(["The Intended Completion Date for the whole of the Works is ........ 6 Months"], t) == (180, "contract data")
    assert days(["Duration of the tender should be 12 months"], t) == (360, "duration")


def test_stipulated_heading_needs_the_tenders_own_title():
    t = ["Stipulated period of completion", "1", "Providing park lights in Jayanagara Constituency", "20.00", "180", "Days"]
    assert days(t, "Providing park lights in Jayanagara Constituency") == (180, "own row")
    assert days(t, "Construction of a school building in Hebbal") is None


def test_row_that_holds_the_whole_title():
    t = ["Period of Completion", "1", "Filling of Potholes using Jet Patcher- call-2", "210.00",
         "3.25 lakhs (Rs. one lakh", "through e-payment &", "remaining as specified in bid document)", "12 months"]
    assert days(t, "FILLING OF POTHOLES USING JET PATCHER CALL-2") == (360, "own row")


def test_number_run_into_the_amount_is_blank_not_the_next_works_time():
    t = ["Period of Completion", "Category148 MathikereConstruction of CC Roads in Ward No - 48, Mathikere 10.00 8.201030090 DaysCat-II(A)2",
         "48 Mathikere Providing Open Gym Equipments at Gowri Apartments in Ward No - 48, Mathikere 15.0013.891740090 DaysSC3",
         "No-54, SubedarpalyaConstruction of New Govt. School Building in Ward No-54, Subedarpalya100.0082.90165900", "365 Days"]
    assert days(t, "Providing Open Gym Equipments at Gowri Apartments in Ward No - 48, Mathikere") is None
    assert days(t, "Construction of New Govt. School Building in Ward No-54, Subedarpalya") == (365, "own row")


def test_old_word_cell_marks_split_the_row():
    t = ["Period of Completion\x07Category\x07\x071\x0748 Mathikere\x07Construction of CC Roads in Ward No 48\x0710.00\x0710300\x0790 Days\x07Cat-II(A)\x07",
         "2\x0748 Mathikere\x07Providing Open Gym Equipments at Gowri Apartments\x0715.00\x0717400\x0760 Days\x07SC\x07"]
    assert days(t, "Providing Open Gym Equipments at Gowri Apartments") == (60, "own row")


def test_unrelated_clauses_are_not_read():
    for clause in ("Time for completion (1.1.9)\n14 days",
                   "The price Adjustment shall apply up to the end of original period of completion\n30 days",
                   "Stipulated  period of completion\nfive years"):
        assert days(clause.splitlines(), "Improvements to roads in ward 5") is None
