"""PED connector: awarded tenders and budget promises (15 Dec 2026).

The connector must give the same awarded tenders as the site's Upcoming tab,
the same promises as data/site/promises.json, and mark every unchecked promise.
"""
import csv
import json
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
LIB = REPO / "web" / "api" / "_lib" / "ped_data.mjs"
CSV = REPO / "web" / "data" / "latest" / "12_upcoming_tenders.csv"

HARNESS = """
import { load, callTool } from %s;
const db = load();
const corps = {};
for (const c of ['Central', 'East', 'North', 'South', 'West'])
  corps[c] = { tenders: callTool('awarded_tenders', { corporation: c }), promises: callTool('budget_promises', { corporation: c, limit: 100 }),
    linked: callTool('budget_promises', { corporation: c, only_linked_to_awarded_tender: true, limit: 100 }) };
const wards = {};
for (const w of db.wards) wards[w.ward_key] = callTool('awarded_tenders', { ward: w.ward_key }).tenders.map((t) => t.tender);
const table = [];
for (let off = 0; off !== null; ) { const r = callTool('all_promises_table', { offset: off }); table.push(r); off = r.next_offset; }
console.log(JSON.stringify({ corps, wards, none: callTool('awarded_tenders', {}), table }));
"""


@pytest.fixture(scope="module")
def out(tmp_path_factory):
    if not shutil.which("node"):
        pytest.skip("node not installed")
    h = tmp_path_factory.mktemp("plans") / "h.mjs"
    h.write_text(HARNESS % json.dumps(LIB.as_uri()))
    res = subprocess.run(["node", str(h)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def test_connector_copy_of_promises_is_the_site_file():
    assert (REPO / "web" / "data" / "promises.json").read_bytes() == (REPO / "data" / "site" / "promises.json").read_bytes()


def test_vercel_ships_tenders_and_promises():
    inc = json.loads((REPO / "web" / "vercel.json").read_text())["functions"]["api/mcp.mjs"]["includeFiles"]
    assert "12_upcoming_tenders" in inc and "promises.json" in inc


def test_tenders_per_corporation_match_the_site(out):
    """Same counts as the site's Upcoming tab (data/site/coming.json, AW in web/fill_ours.py)."""
    coming = json.loads((REPO / "data" / "site" / "coming.json").read_text())["corporations"]
    for c, v in out["corps"].items():
        assert len(v["tenders"]["tenders"]) == len(coming[c.lower()]), c
    assert "error" in out["none"]


def test_ward_tenders_match_the_team_file(out):
    want = {}
    for r in csv.DictReader(open(CSV, encoding="utf8")):
        if r["place_level"] == "ward":
            want.setdefault(r["ward_key"], set()).add(r["tender_number"])
    got = {k: set(v) for k, v in out["wards"].items() if v}
    assert got == want


def test_every_promise_once_and_marked_unchecked(out):
    src = json.loads((REPO / "data" / "site" / "promises.json").read_text())
    rows = [p for c in out["corps"].values() for p in c["promises"]["promises"]]
    assert len(rows) == src["count"] == sum(c["promises"]["promises_total"] for c in out["corps"].values())
    assert len({p["id"] for p in rows}) == len(rows)
    for p in rows:
        assert p["status"] == "Not yet checked by a person"   # no row has your_verdict yet
    for c in out["corps"].values():
        assert sum(c["promises"]["tender_check_counts"].values()) == c["promises"]["promises_total"]


def test_on_awarded_list_means_in_the_tenders_file(out):
    awarded = {r["tender_number"] for r in csv.DictReader(open(CSV, encoding="utf8"))}
    for c in out["corps"].values():
        for p in c["promises"]["promises"]:
            for t in p["tenders"]:
                assert t["on_awarded_list"] == (t["tender"] in awarded)
        linked = c["linked"]["promises"]
        assert len(linked) == c["promises"]["linked_to_awarded_tender"]
        assert all(any(t["on_awarded_list"] for t in p["tenders"]) for p in linked)


def test_tender_and_promise_links_agree(out):
    """A tender lists a promise exactly when that promise lists the tender."""
    from_tenders = Counter((t["tender"], p["id"]) for c in out["corps"].values()
                           for t in c["tenders"]["tenders"] for p in t["budget_promises_linked"])
    from_promises = Counter((t["tender"], p["id"]) for c in out["corps"].values()
                            for p in c["promises"]["promises"] for t in p["tenders"] if t["on_awarded_list"])
    # tenders issued by BBMP before the split are in no corporation's list
    bbmp = {r["tender_number"] for r in csv.DictReader(open(CSV, encoding="utf8")) if r["issuer_corporation"] == "bbmp"}
    assert from_tenders == Counter({k: v for k, v in from_promises.items() if k[0] not in bbmp})


def fact_sheet(key):
    """The figure as written in pipeline/check_numbers.py (the NUMBERS.md check)."""
    m = re.search(r'"%s": ([\d_]+)' % re.escape(key), (REPO / "pipeline" / "check_numbers.py").read_text())
    return int(m.group(1))


def test_table_has_every_promise_and_the_fact_sheet_counts(out):
    """all_promises_table: 369 rows over its pages; connected = N11l (165); close match = N11a + N11b."""
    pages = out["table"]
    rows = [r for pg in pages for r in pg["rows"]]
    t = pages[0]["totals"]
    assert len(rows) == t["promises"] == 369
    assert t["connected_to_a_tender"] == fact_sheet("N11l promises with a tender of some kind")
    assert t["close_match"] == t["match_types"]["Tendered: named work"] + t["match_types"]["Tendered: same kind of work"]
    assert pages[0]["summary"].startswith("The five city corporations' 2026-27 budget speeches: 165 of 369 promises are connected")
    for r in rows:
        assert len(r) == len(pages[0]["columns"])
        assert r[6] == "No"
        if r[2] == "No tender connected":
            assert r[3] == r[5] == ""
        else:
            n = len(r[2].split("; "))
            assert r[3] == "" or len(r[3].split("; ")) == n == len(r[5].split("; "))
    assert sum(c["promises"]["connected_to_a_tender"] for c in out["corps"].values()) == t["connected_to_a_tender"]
