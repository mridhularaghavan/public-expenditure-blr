"""The 10 m rule reaches every layer: team data, live site, connector (11 Dec 2026).

The rule lives in ped/crosswalk.py (MIN_WIDTH_M) only. tests/test_crosswalk.py
checks the crosswalk itself. This file checks that every layer downstream uses
that crosswalk, so the site and the connector can never drift from the rule
again. Fails if the rule is switched off, changed in one place only, or not
shipped to the connector.

Cases: 090-23-000007 (old ward 243-90, 5 overlaps, none under 10 m: rule
applied, nothing moved) and 001-23-000001~198 (old ward 198-1, one overlap
with north-4 under 10 m: excluded, its money moved).
"""
import csv
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ped import crosswalk as xw

REPO = Path(__file__).resolve().parents[1]
LATEST = REPO / "web" / "data" / "latest"
LIB = REPO / "web" / "api" / "_lib"


def read(p):
    with open(p, newline="", encoding="utf8") as fh:
        return list(csv.DictReader(fh))


@pytest.fixture(scope="module")
def site_xw():
    return read(LATEST / "15_ward_crosswalk.csv")


def test_team_data_uses_the_current_crosswalk(site_xw):
    """The crosswalk the site and connector read is the one ped/crosswalk.py builds, row for row."""
    src = {(r["hist_ward_id"], r["current_ward_id"]): r for r in read(REPO / "data" / "crosswalk" / f"ward_crosswalk_{xw.VERSION}.csv")}
    assert {r["mapping_version"] for r in site_xw} == {xw.VERSION}
    assert len(site_xw) == len(src)
    for r in site_xw:
        s = src[(r["hist_ward_id"], r["current_ward_id"])]
        assert (r["allocation_weight"], r["excluded_reason"]) == (s["allocation_weight"], s["excluded_reason"])


def test_rule_applied_in_team_data(site_xw):
    """Every overlap under MIN_WIDTH_M gets weight 0 and the reason, unless it is the old ward's only kept piece."""
    by_old = {}
    for r in site_xw:
        by_old.setdefault(r["hist_ward_id"], []).append(r)
    excluded = 0
    for r in site_xw:
        if r["current_ward_id"] == "OUTSIDE_369":
            continue
        narrow = float(r["mean_width_m"]) < xw.MIN_WIDTH_M
        all_narrow = all(float(x["mean_width_m"]) < xw.MIN_WIDTH_M
                         for x in by_old[r["hist_ward_id"]] if x["current_ward_id"] != "OUTSIDE_369")
        if r["excluded_reason"]:
            excluded += 1
            assert narrow and float(r["allocation_weight"]) == 0
            assert r["excluded_reason"] == f"under_{xw.MIN_WIDTH_M:g}m_wide"
        else:
            assert not narrow or all_narrow, r
    assert excluded > 0, "no overlap excluded: the 10 m rule is not applied"


def test_excluded_overlaps_get_no_money():
    """No ward gets money from an excluded overlap (06_work_wards and 14_allocation)."""
    out = {(r["hist_ward_id"], r["current_ward_id"]) for r in read(LATEST / "15_ward_crosswalk.csv") if r["excluded_reason"]}
    for name, ward in (("06_work_wards.csv", "ward_key"), ("14_allocation.csv", "ward_key")):
        for r in read(LATEST / name):
            assert (r["hist_ward_id"], r[ward]) not in out, (name, r)


def test_090_23_000007_in_team_data():
    """Rule applied, nothing excluded: 5 wards, each with its area share of the money."""
    xrows = {r["current_ward_id"]: r for r in read(LATEST / "15_ward_crosswalk.csv") if r["hist_ward_id"] == "243-90"}
    pieces = {k: r for k, r in xrows.items() if k != "OUTSIDE_369"}
    assert len(pieces) == 5
    assert all(float(r["mean_width_m"]) >= xw.MIN_WIDTH_M and not r["excluded_reason"] for r in pieces.values())
    rows = {r["ward_key"]: int(r["attributed_rs"]) for r in read(LATEST / "06_work_wards.csv") if r["work_key"] == "090-23-000007"}
    assert set(rows) == set(pieces)
    assert sum(rows.values()) == 3054548
    for k, rs in rows.items():
        assert abs(rs - 3054548 * float(pieces[k]["allocation_weight"])) <= 1, k


def test_site_text_names_the_rule():
    """The live page states the same width as ped/crosswalk.py. Change the rule, change this text."""
    html = (REPO / "web" / "index.html").read_text(encoding="utf8")
    found = set(re.findall(r"overlaps less than (\d+(?:\.\d+)?) metres wide are excluded", html))
    assert found == {f"{xw.MIN_WIDTH_M:g}"}, found


def test_connector_ships_the_crosswalk():
    """Vercel gives the connector only the files it lists. Without the crosswalk the deployed connector cannot know the rule."""
    inc = json.loads((REPO / "web" / "vercel.json").read_text())["functions"]["api/mcp.mjs"]["includeFiles"]
    names = re.search(r"latest/\{([^}]*)\}", inc).group(1).split(",")
    assert "15_ward_crosswalk" in names
    for name in names:
        assert (LATEST / f"{name}.csv").exists(), name
    src = (LIB / "ped_data.mjs").read_text()
    assert "04_old_ward_overlap" not in src           # the old 25 m grid: not the rule's crosswalk
    # reads the rule's result, never re-applies it: no width compared with a number
    assert not re.search(r"width\w*\s*[<>]=?\s*\d", src) and not re.search(r"MIN_WIDTH\w*\s*=", src)


HARNESS = """
import { callTool } from %s;
console.log(JSON.stringify({
  a: callTool('work_wards', { job: '090-23-000007' }),
  b: callTool('work_wards', { job: '001-23-000001~198' }),
}));
"""


@pytest.fixture(scope="module")
def mcp(tmp_path_factory):
    if not shutil.which("node"):
        pytest.skip("node not installed")
    h = tmp_path_factory.mktemp("n") / "h.mjs"
    h.write_text(HARNESS % json.dumps((LIB / "ped_data.mjs").as_uri()))
    res = subprocess.run(["node", str(h)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def test_connector_090_23_000007(mcp):
    """The connector says the rule was applied and changed nothing, with the same money as the site."""
    a = mcp["a"]
    r = a["narrow_overlap_rule"]
    assert r["applied"] is True and r["crosswalk"] == xw.VERSION
    assert r["width_limit_m"] == xw.MIN_WIDTH_M
    assert (r["pieces_checked"], r["pieces_excluded"], r["money_moved"]["rs"]) == (5, 0, 0)
    assert f"The {xw.MIN_WIDTH_M:g} m rule was applied" in a["summary"]
    assert "changed nothing" in a["summary"]
    site = {r["ward_key"]: int(r["attributed_rs"]) for r in read(LATEST / "06_work_wards.csv") if r["work_key"] == "090-23-000007"}
    assert sorted(w["attributed"]["rs"] for w in a["wards"]) == sorted(site.values())


def test_connector_reports_an_exclusion(mcp):
    """001-23-000001 (198-1): one overlap under 10 m excluded, and the money it moved is reported."""
    r = mcp["b"]["narrow_overlap_rule"]
    assert r["applied"] is True and r["pieces_excluded"] == 1
    assert [x["number"] for x in r["excluded"]] == [4] and r["excluded"][0]["mean_width_m"] < xw.MIN_WIDTH_M
    assert r["money_moved"]["rs"] > 0
    assert "Nyayanga Badavane" not in [w["ward"] for w in mcp["b"]["wards"]]
