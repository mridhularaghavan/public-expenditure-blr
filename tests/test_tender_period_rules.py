"""Second look for the time allowed in tender papers (pipeline/tender_papers_p1)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline/tender_papers_p1"))
import period_rules as pr  # noqa: E402

TITLE = "Providing Name Boards in Ward No 35 Vishwapriya Nagara"
NOTICE = """Name of the work
Stipulated period of completion
Construction of RCC Drain at Subhash Nagara Main Road
42.35
120 Days
Providing Name Boards in Ward No 35
Vishwapriya Nagara
8.47
60 Days
Calendar of events
"""


def days(text, title=TITLE):
    period, conflict = pr.find_period([("a.doc", text)], title)
    return period and period["days"], conflict


def test_contract_line_with_dots():
    assert days("Intended Completion Date for the whole of the Works is\t………………………… 2 Months…...")[0] == 60


def test_blank_contract_line_is_not_a_time():
    assert days("Intended Completion Date for the whole of the Works is …………..1 [15, 22]")[0] is None


def test_notice_uses_this_tenders_own_row():
    assert days(NOTICE)[0] == 60


def test_notice_without_our_title_needs_equal_rows():
    other = "Some other work that the notice does not list"
    assert days(NOTICE, other)[0] is None
    assert days(NOTICE.replace("60 Days", "120 Days"), other)[0] == 120


def test_experience_table_is_not_a_time():
    assert days("Stipulated period of completion\nreports for the last five years;")[0] is None


def test_disagreement_is_recorded():
    got, conflict = days(NOTICE + "Intended Completion Date for the whole of the Works is 12 Months")
    assert got == 360 and conflict[0]["days"] == 60


def test_12_months_and_365_days_agree():
    text = NOTICE.replace("60 Days", "365 Days") + "Duration of the Tender should be 12 Months"
    assert days(text) == (365, None)
