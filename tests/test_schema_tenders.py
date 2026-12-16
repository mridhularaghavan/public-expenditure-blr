"""The tenders schema (ped/schemas/tenders.py): stops and flags agreed 16 Dec 2026."""
import json

import pandas as pd
import pytest

from ped.schemas import SchemaError, require, tenders

ROW = {c: None for c in tenders.COLUMNS}
ROW.update(id=0, source="kppp", tenderNumber="BBMP/2026-27/RD/WORK_INDENT1", slug="s",
           title="Road work", department="Bruhat Bengaluru Mahanagara Palike",
           category="WORKS", status="AWARDED", value=1_000_000.0, tenderFee=500.0, emd=20_000.0,
           estimatedValue=1_000_000.0, noOfCalls=1, bidValidityPeriod=90, nitId=100, tenderId=100,
           numCorrigendums=0, numAddendums=0, numDocuments=1, numBidders=1,
           contactPerson="Anjanappa",
           publishedDate="2026-10-01T11:00:00+05:30", closingDate="2026-10-15T16:00:00+05:30",
           awardedDate="2026-11-20T12:00:00+05:30",
           biddersJson=json.dumps(["ABC Constructions"]), topicsJson=json.dumps(["Road"]),
           documentsJson=json.dumps([{"uuid": "u1", "fileName": "a.doc"}]))
DATE = "2026-12-16"


def frame(*changes):
    rows = []
    for i, ch in enumerate(changes or ({},)):
        r = dict(ROW, id=i, tenderNumber=f"T{i}")
        r.update(ch)
        rows.append(r)
    return pd.DataFrame(rows, columns=list(tenders.COLUMNS))


def test_good_copy_passes():
    r = require(tenders.check(frame(), DATE))
    assert r.ok and not r.flags


def test_blanks_allowed():
    assert tenders.check(frame({"awardedDate": None, "status": "PUBLISHED", "closingDate": None,
                                "value": None, "biddersJson": None}), DATE).ok


def test_eproc_needs_no_nit_id():
    assert tenders.check(frame({"source": "eproc", "nitId": None}), DATE).ok


def test_column_missing_or_new_stops():
    assert not tenders.check(frame().drop(columns="awardedDate"), DATE).ok
    assert not tenders.check(frame().assign(extra=1), DATE).ok


def test_repeated_tender_number_stops():
    r = tenders.check(frame({"tenderNumber": "X"}, {"tenderNumber": "X"}), DATE)
    assert [f for _, f, _ in r.stops] == ["tenderNumber"]


@pytest.mark.parametrize("change,field", [
    ({"tenderNumber": ""}, "tenderNumber"),
    ({"source": "gem"}, "source"),
    ({"category": "WORK"}, "category"),
    ({"status": None}, "status"),
    ({"department": " "}, "department"),
    ({"title": None}, "title"),
    ({"nitId": None}, "nitId"),
    ({"publishedDate": None}, "publishedDate"),
    ({"publishedDate": "2026-02-30T10:00:00+05:30"}, "publishedDate"),
    ({"publishedDate": "2026-12-17T09:00:00+05:30", "closingDate": None, "awardedDate": None},
     "publishedDate"),
    ({"closingDate": "2026-09-01T10:00:00+05:30"}, "closingDate"),
    ({"awardedDate": "2026-09-01T10:00:00+05:30"}, "awardedDate"),
    ({"awardedDate": "2026-12-17T00:30:00+05:30"}, "awardedDate"),
    ({"awardedDate": "soon"}, "awardedDate"),
    ({"value": -1.0}, "value"),
    ({"emd": "lots"}, "emd"),
    ({"numBidders": -1}, "numBidders"),
    ({"placesJson": "[Ward 12"}, "placesJson"),
    ({"topicsJson": json.dumps({"a": 1})}, "topicsJson"),
])
def test_stops(change, field):
    r = tenders.check(frame(change), DATE)
    assert field in {f for _, f, _ in r.stops}
    with pytest.raises(SchemaError):
        require(r)


def test_late_on_file_date_is_fine():
    # 23:30 IST on the file date is still that date
    assert tenders.check(frame({"awardedDate": "2026-12-16T23:30:00+05:30"}), DATE).ok


@pytest.mark.parametrize("change,field", [
    ({"status": "CANCELLED"}, "status"),
    ({"status": "UNDER_EVALUATION"}, "awardedDate"),
    ({"estimatedValue": 2_000 * 10**7}, "estimatedValue"),
    ({"contactPerson": "Ravi 9844512345"}, "contactPerson"),
    ({"contactPerson": "ravi@bbmp.gov.in"}, "contactPerson"),
])
def test_flags_not_stops(change, field):
    r = tenders.check(frame(change), DATE)
    assert r.ok and field in {f for _, f, _ in r.flags}


def test_flags_only_new_or_changed_rows():
    old = frame({"contactPerson": "Ravi 9844512345"}, {})
    new = frame({"contactPerson": "Ravi 9844512345"}, {"contactPerson": "Ravi 9844512345",
                                                       "status": "AWARDED"})
    old.loc[1, "status"] = "UNDER_EVALUATION"
    old.loc[1, "awardedDate"] = None
    r = tenders.check(new, DATE, old)
    assert [(i, f) for i, f, _ in r.flags] == [(1, "contactPerson")]   # row 0 unchanged: no flag


def test_gone_and_changed_award_flagged():
    old = frame({}, {})
    new = frame({"awardedDate": "2026-11-25T12:00:00+05:30"})
    r = tenders.check(new, DATE, old)
    msgs = {f: m for _, f, m in r.flags}
    assert r.ok and "T1" in msgs["tenderNumber"] and "was" in msgs["awardedDate"]
