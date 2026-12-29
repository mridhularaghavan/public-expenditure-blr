"""Contractors are grouped by number, never by name (ped/contractors.py), and the connector says the same."""
import csv
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ped import contractors as ct

REPO = Path(__file__).resolve().parents[1]
LATEST = REPO / "web" / "data" / "latest"
LIB = REPO / "web" / "api" / "_lib"


def read(name):
    with open(LATEST / name, newline="", encoding="utf8") as fh:
        return list(csv.DictReader(fh))


def work(key, contractor, cut="no"):
    return {"work_key": key, "contractor": contractor, "contractor_name_cut_in_source": cut}


def bill(key, payee, rs):
    return {"work_key": key, "payee": payee, "gross_rs": rs, "paid": "yes"}


def test_split_payee():
    assert ct.split_payee("023672 NIKSHEP INFRA PROJEC") == ("023672", "NIKSHEP INFRA PROJEC")
    assert ct.split_payee("RAJU M S  ") == ("", "RAJU M S")


def test_spellings_join_by_number_and_consultants_stay_out():
    rows, links = ct.build(
        [work("a", "CGC INFRA PROJECTS P", "yes"), work("b", "M/s. CGC Infra Projects Pvt Ltd")],
        [bill("a", "023238 CGC INFRA PROJECTS P", 100), bill("a", "023421 A CONSULTANT", 5),
         bill("b", "023238 CGC INFRA PROJECTS P", 50), bill("b", "CGC INFRA PROJECTS P", 7)])
    assert [(r["contractor_number"], r["name"], r["works"], r["paid_rs"], r["name_status"]) for r in rows] == [
        ("023238", "M/s. CGC Infra Projects Pvt Ltd", 2, 157, "looks_complete")]
    assert len(links) == 2


def test_same_name_two_numbers_is_never_merged():
    rows, _ = ct.build([work("a", "LOKESH R"), work("b", "LOKESH R")],
                       [bill("a", "022698 LOKESH R", 10), bill("b", "000250 LOKESH R", 20)])
    assert [(r["contractor_number"], r["same_name_numbers"]) for r in rows] == [("000250", "022698"), ("022698", "000250")]


def test_missing_number_is_borrowed_only_when_one_fits():
    bills = [bill("a", "022674 RAJU M S", 10), bill("b", "RAJU M S", 20)]
    works = [work("a", "RAJU M S"), work("b", "RAJU M S")]
    rows, links = ct.build(works, bills)
    assert [(r["works"], r["paid_rs"]) for r in rows] == [(2, 30)]
    assert [x["number_from"] for x in links] == ["bill", "same_name"]
    rows, _ = ct.build(works + [work("c", "RAJU M S")], bills + [bill("c", "011111 RAJU M S", 1)])
    assert {r["contractor_id"] for r in rows} == {"022674", "011111", "name:RAJUMS"}


def names(bills, papers=None):
    return ct.FullNames(bills, papers or {})


def test_cut_name_is_completed_by_its_own_number():
    cut = "SRI LAKSHMI VENKATES"                     # 20 letters: where the payment system cuts
    full = "Sri Lakshmi Venkateshwara Constructions"
    f = names([("j1", f"000001 {cut}"), ("j2", f"000001 {cut}"), ("j3", f"000002 {cut}")], {"j1": [(full, "agreement")]})
    assert f.complete(f"000001 {cut}", [(full, "agreement")]) == (full, "agreement", False)
    assert f.complete(f"000001 {cut}") == (full, "match", False)      # another work, same number
    assert f.complete(f"000002 {cut}") == (cut, None, True)           # another number: never guessed
    assert f.complete(cut) == (cut, None, True)                       # no number, two could fit


def test_spelling_match_stays_when_one_number_and_one_longer_name():
    f = names([("j1", "022692 J C PRAKASH INFRASTR"), ("j2", "J C PRAKASH INFRASTRUCTURES PVT LTD")])
    assert f.complete("022692 J C PRAKASH INFRASTR") == ("J C PRAKASH INFRASTRUCTURES PVT LTD", "match", False)
    assert f.complete("J C PRAKASH INFRASTR")[0] == "J C PRAKASH INFRASTRUCTURES PVT LTD"   # no number on the bill


def test_name_from_a_paper_never_carries_an_address():
    cut = "KAVITHACONSTRUCTIONS"
    f = names([("j1", f"024675 {cut}")], {"j1": [("Kavitha Constructions, No.05, 1st Main, Bangalore-560 026", "agreement"),
                                                  ("Kavitha Constructions Prop K M Suresh", "work order")]})
    assert f.complete(f"024675 {cut}")[0] == "Kavitha Constructions Prop K M Suresh"


def test_short_names_are_left_alone():
    assert names([]).complete("022698 LOKESH  R") == ("LOKESH R", None, False)


def test_team_files_are_what_the_rule_builds():
    rows, links = ct.build(read("05_works.csv"), read("08_bills.csv"))
    for name, recs in (("18_contractors.csv", rows), ("19_contractor_works.csv", links)):
        assert read(name) == [{**{k: str(v) for k, v in r.items()}, "review_status": "derived by rule"} for r in recs], name


def test_every_work_once_and_no_rupee_twice():
    works, rows, links = read("05_works.csv"), read("18_contractors.csv"), read("19_contractor_works.csv")
    assert sorted(x["work_key"] for x in links if x["main_contractor"] == "yes") == sorted(w["work_key"] for w in works)
    assert sum(int(r["works"]) for r in rows) == len(works)
    paid = {w["work_key"]: int(w["paid_rs"] or 0) for w in works}
    got = dict.fromkeys(paid, 0)
    for x in links:
        got[x["work_key"]] += int(x["paid_to_contractor_rs"])
    assert all(got[k] <= paid[k] for k in paid)


HARNESS = """
import { callTool } from %s;
const all = [];
for (let o = 0; o !== null;) { const r = callTool('contractors_table', { limit: 200, offset: o }); all.push(...r.contractors); o = r.next_offset; }
const T = (a) => callTool('contractors_table', a), W = (contractor, a = {}) => callTool('contractor_works', { contractor, ...a });
console.log(JSON.stringify({ all, paid: T({ sort: 'paid' }), ward: T({ ward: 'north-2' }), both: T({ ward: 'north-2', corporation: 'West' }),
  badSector: T({ sector: 'footpaths' }), badLimit: T({ limit: 0 }), parks: T({ sector: 'parks', limit: 200 }),
  cut: W('NIKSHEP INFRA PROJEC'), num: W('23672'), twin: W('LOKESH R'), near: W('Krishnappa'), none: W('zzzz'), short: W('ab'), wardWorks: callTool('ward_spending', { ward: 'north-2' }).works_associated.works }));
"""


@pytest.fixture(scope="module")
def tool(tmp_path_factory):
    if not shutil.which("node"):
        pytest.skip("node not installed")
    h = tmp_path_factory.mktemp("c") / "h.mjs"
    h.write_text(HARNESS % json.dumps((LIB / "ped_data.mjs").as_uri()))
    res = subprocess.run(["node", str(h)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def test_table_equals_the_team_file(tool):
    want = {(r["contractor_number"] or None, r["name"], int(r["works"]), int(r["paid_rs"])) for r in read("18_contractors.csv")}
    assert {(r["contractor_number"], r["contractor"], r["works"], r["paid_to_contractor"]["rs"]) for r in tool["all"]} == want
    works = [r["works"] for r in tool["all"]]
    assert works == sorted(works, reverse=True)
    assert all((a["rank"] == b["rank"]) == (a["works"] == b["works"]) for a, b in zip(tool["all"], tool["all"][1:]))
    paid = [r["paid_to_contractor"]["rs"] for r in tool["paid"]["contractors"]]
    assert paid == sorted(paid, reverse=True) and paid[0] == max(x[3] for x in want)


def test_filters(tool):
    assert tool["parks"]["totals"]["works"] == sum(w["sector"] == "parks" for w in read("05_works.csv"))
    assert tool["ward"]["totals"]["works"] == tool["wardWorks"]
    assert "not the ward's share" in tool["ward"]["place_note"]
    for k in ("both", "badSector", "badLimit", "none", "short"):
        assert tool[k].get("error"), k


def test_one_contractor(tool):
    assert tool["cut"]["contractor_number"] == tool["num"]["contractor_number"] == "023672"
    assert {m["contractor_number"] for m in tool["twin"]["matches"]} == {"022698", "000250"}
    assert any(x["contractor"].startswith("KRISHNAPPA ") for x in tool["near"]["similar_names"])


def test_connector_ships_the_files_and_never_suggests_wrongdoing():
    inc = json.loads((REPO / "web" / "vercel.json").read_text())["functions"]["api/mcp.mjs"]["includeFiles"]
    names = re.search(r"latest/\{([^}]*)\}", inc).group(1).split(",")
    assert {"18_contractors", "19_contractor_works"} <= set(names)
    assert "not a sign of wrongdoing" in (LIB / "ped_mcp.mjs").read_text()
