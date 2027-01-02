"""A month of bills (pipeline/bills_month/): which ward map BBMP's own ward list means."""
import importlib.util
import json
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "pipeline/bills_month/ward_maps.py"


def test_ward_map_from_bbmp_ward_name():
    spec = importlib.util.spec_from_file_location("ward_maps", SRC)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.scheme_of("001 Kempegowda") == "225"
    assert m.scheme_of("225 Anything") == "225"
    assert m.scheme_of("o187 Adugodi") == "243"
    assert m.scheme_of("oo193 Arakere") == "198"
    assert m.scheme_of("000 Common") == "special"
    assert m.scheme_of("307 CE SWD") == "special"


def test_new_works_carry_their_ward_and_match_their_bills():
    """2 Jan 2027: 137 of 169 new works first landed in no ward, because jobs.json had no ward number."""
    for d in SRC.parent.glob("20??-??"):
        if not (d / "site_bills.json").exists():
            continue
        jobs = {j["job_number"]: j for j in json.loads((d / "jobs.json").read_text())["jobs"] if j["in_scope"]}
        bills = [b for b in json.loads((d / "site_bills.json").read_text()) if b["new_work"]]
        assert bills
        for b in bills:
            assert b["ward_number"] and b["ward_number"] == jobs[b["job_number"]]["ward_number"], b["job_number"]
