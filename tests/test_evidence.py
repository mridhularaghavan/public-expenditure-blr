"""Which paper wins for each event (ped/evidence.py).

    pytest tests/test_evidence.py        (from ped-map)
"""
from ped import evidence as ev

J = "131-23-000002"


def row(**kw):
    return {"read_status": "read", **kw}


def test_consultant_report_and_other_job_lose_to_the_contractors_certificate():
    cc = {J: [row(completion_date="2024-05-01", work_name_on_page="DPR consultancy for roads"),
              row(completion_date="2024-06-01", job_number_on_page="999-23-000001"),
              row(completion_date="2024-03-01", work_name_on_page="Improvement of roads")]}
    assert ev.completion(cc, J)["completion_date"] == "2024-03-01"


def test_latest_good_completion_wins():
    cc = {J: [row(completion_date="2024-03-01"), row(completion_date="2024-04-01"),
              {"read_status": "failed", "completion_date": "2025-01-01"}]}
    assert ev.completion(cc, J)["completion_date"] == "2024-04-01"


def test_sanction_marked_this_job_first_and_never_another_works():
    sn = {J: [row(sanction_date="2023-01-01", is_this_jobs_work="no"),
              row(sanction_date="2023-02-01", is_this_jobs_work="unclear"),
              row(sanction_date="2023-03-01", is_this_jobs_work="yes")]}
    assert ev.sanction(sn, J)["sanction_date"] == "2023-03-01"
    assert ev.sanction({J: [sn[J][0]]}, J) is None


def test_tender_follows_tender_order():
    empty = {}
    papers = (empty, {J: [{"tender_number": "T-CC"}]}, empty, {J: [{"tender_number": "T-WO"}]}, empty)
    assert ev.tender(J, papers)[0] == "T-CC"
    assert ev.tender(J, (empty,) * 5) == (None, None, None)


def test_consultant_work_order_skipped():
    wo = {J: [row(wo_date="2023-01-01", filename="dpr.pdf"), row(wo_date="2023-02-01", filename="wo.pdf")]}
    assert ev.work_order(wo, J, {(J, "dpr.pdf")})["filename"] == "wo.pdf"


def test_agreement_hand_reading_wins():
    ag = {J: [row(agreement_date="2023-01-05", filename="wo6.pdf", agreement_value="100"),
              row(agreement_date="2023-01-05", agreement_value="90",
                  read_by="human, 2026-09-24 (wins over model rows)")]}
    x, on = ev.agreement(ag, J)
    assert (x["agreement_value"], x["filename"], on) == ("90", "wo6.pdf", "2026-09-24")


def test_state_reads_need_a_date():
    ps = {J: [{"slot": "WB-CC", "doc": {"completion_date": None}},
              {"slot": "WB-CC", "doc": {"completion_date": "2024-01-02"}}]}
    assert ev.from_state(ps, J, "WB-CC", "completion_date")["doc"]["completion_date"] == "2024-01-02"
    assert ev.from_state(ps, J, "WO-7", "work_order_date") is None


def test_field_reads_every_spelling():
    from ped.reads import field
    assert field({"sanction_ing_authority": "Commissioner"}, "sanctioning_authority") == "Commissioner"
    assert field({"sanctioning_authority": "", "sanction_authority": "EE"}, "sanctioning_authority") == "EE"
    assert field({}, "sanctioning_authority") is None


def test_own_sanction_one_definition():
    import pandas as pd
    rows = [{"read_status": "read", "is_this_jobs_work": "yes"}, {"read_status": "read", "is_this_jobs_work": "no"},
            {"read_status": "failed", "is_this_jobs_work": "yes"}]
    assert [ev.is_own_sanction(r) for r in rows] == [True, False, False]
    assert len(ev.own_sanctions(pd.DataFrame(rows))) == 1
