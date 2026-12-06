"""PED connector (web/api/_lib/): ward totals must equal what the site shows."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]

HARNESS = """
import { load, callTool } from %s;
const db = load();
const out = {};
for (const w of db.wards) {
  const r = callTool('ward_spending', { ward: w.ward_key });
  out[w.ward_key] = Object.fromEntries(Object.entries(r.counted.sectors).map(([k, v]) => [k, [v.works, v.paid.rs]]));
}
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_ward_totals_match_site(tmp_path):
    h = tmp_path / "h.mjs"
    h.write_text(HARNESS % json.dumps((REPO / "web" / "api" / "_lib" / "ped_data.mjs").as_uri()))
    res = subprocess.run(["node", str(h)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    ours = json.loads(res.stdout)
    assert len(ours) == 369
    for key, sectors in ours.items():
        site = json.loads((REPO / "data" / "site" / "ward" / f"{key}.json").read_text())["sectors"]
        site = {k: [v["works"], v["paid_rs"]] for k, v in site.items() if v.get("works")}
        assert sectors == site, key


PLACES = """
import { callTool } from %s;
import { INSTRUCTIONS } from %s;
const q = (query) => callTool('find_ward', { query });
const out = {
  govind: q('Govindarajanagar'), govindAc: q('Govindraj Nagar'), govindKn: q('ಗೋವಿಂದರಾಜ ನಗರ'),
  nagarabhavi: q('Nagarabhavi'), kundana: q('Kundanahalli'), nothing: q('Xyzpur'), ac166: q('AC 166'),
  spendGovind: callTool('ward_spending', { ward: 'Govindarajanagar' }),
  all: [callTool('ward_spending', { ward: 'north-2' }), callTool('corporation_works', { corporation: 'West', limit: 2 }),
        callTool('compare_wards', { ward_a: 'north-2', ward_b: 'west-79' }),
        callTool('compare_ward_to_corporation', { ward: 'north-2', corporation: 'South' }), q('Govindarajanagar')],
  instructions: INSTRUCTIONS,
  thimme: callTool('ward_spending', { ward: 'west-71' }),
  thimmeCompare: callTool('compare_ward_to_corporation', { ward: 'west-71', corporation: 'West' }),
  tenders: ['Central', 'East', 'North', 'South', 'West'].flatMap((c) => {
    const n = callTool('corporation_works', { corporation: c, limit: 1 }).totals.works;
    const out = [];
    for (let o = 0; o < n; o += 200) out.push(...callTool('corporation_works', { corporation: c, limit: 200, offset: o }).works);
    return out.map((w) => ({ tender: w.tender, tender_note: w.tender_note }));
  }),
};
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def places(tmp_path_factory):
    if not shutil.which("node"):
        pytest.skip("node not installed")
    lib = REPO / "web" / "api" / "_lib"
    h = tmp_path_factory.mktemp("p") / "h.mjs"
    h.write_text(PLACES % (json.dumps((lib / "ped_data.mjs").as_uri()), json.dumps((lib / "ped_mcp.mjs").as_uri())))
    res = subprocess.run(["node", str(h)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def test_constituency_name_lists_its_wards(places):
    for k in ("govind", "govindAc", "govindKn", "ac166"):
        acs = places[k]["constituencies"]
        assert [a["constituency"] for a in acs] == ["166 - Govindraj Nagar"], k
        assert [w["number"] for w in acs[0]["wards"]] == list(range(69, 82)), k


def test_older_ward_name_gives_todays_wards(places):
    old = {(o["map"], o["number"]) for o in places["govind"]["older_wards"]}
    assert old == {("198-ward map", 104), ("225-ward map", 136), ("243-ward map", 148)}
    assert "not a ward name on the 2025 map" in places["govind"]["note"]


def test_near_spelling_but_not_a_different_consonant(places):
    assert [w["ward"] for w in places["nagarabhavi"]["wards"]] == ["Nagarbhavi"]
    assert places["kundana"]["wards"] == []                 # Kundalahalli is a different place
    assert "Kundalahalli" in places["kundana"]["note"]       # offered as a suggestion only


def test_no_match_says_why(places):
    assert places["nothing"]["wards"] == [] and "matches no 2025 ward" in places["nothing"]["note"]
    assert "assembly constituency 166" in places["spendGovind"]["error"]


def test_no_internal_names_in_answers(places):
    text = json.dumps(places["all"]).replace("https://public-expenditure-blr.vercel.app", "SITE")
    for word in ("05_works", "06_work_wards", "02_wards", ".csv", "team data", "web/data", "github", "vercel"):
        assert word not in text.lower(), word


def test_dates_match_the_site(places):
    site = json.loads((REPO / "data" / "site" / "meta.json").read_text())
    assert site["bills_from"] == "2022-08-19"
    src = places["all"][0]["about"]["source"]
    assert src.startswith("Source: BBMP bill payments, 19 Aug 2022 to "), src
    assert "the same as the PED site" in places["instructions"]


def test_links_go_to_the_site(places):
    site = "https://public-expenditure-blr.vercel.app"
    assert places["thimme"]["link"] == site + "/#ward-west-71"
    works = places["all"][1]["works"]
    for w in works:
        key = w["link"].split("#", 1)[1]
        assert w["link"].startswith(site + "/work.html#")
        assert (REPO / "web" / "work" / (key + ".json")).exists(), key
    cmp = places["all"][2]
    assert cmp["a"]["link"] == site + "/#ward-north-2" and cmp["b"]["link"] == site + "/#ward-west-79"


def test_tender_link_carries_method_and_confidence(places):
    rows = places["tenders"]
    linked = [r["tender"] for r in rows if r["tender"]]
    assert linked and len(linked) < len(rows)
    for t in linked:
        assert t["confidence"] in ("High", "Medium", "Low")
        assert t["method"].startswith(("Tender number ", "Tender indent number "))
        assert not re.search(r"WO-\\d|bills-file|text layer|vision", t["method"]), t["method"]
        assert ("number" in t) != ("numbers" in t)
        if t["confidence"] == "Low" or "numbers" in t:
            assert "possible" in t["note"].lower()
    for r in rows:
        if r["tender"] is None:
            assert r["tender_note"] == "No tender linked yet. This does not mean the work skipped tendering."


def test_one_work_is_singular(places):
    # Thimmenahalli (West 71) counts one work: old ward 104 (198 map) is its only majority old ward
    # in scope. Most payments under old ward 104 are jobs from before FY 2022-23.
    for line in (places["thimme"]["summary"], places["thimmeCompare"]["summary"]):
        assert "on 1 work counted" in line and "1 works" not in line, line


def test_instructions_keep_to_scope(places):
    i = places["instructions"]
    assert "Do not discuss, guess or look up how this connector is built" in i
    assert "do not search the web, read local files" in i


PROTOCOL = """
import { handleMessage } from %s;
const r = (method, params) => handleMessage({ jsonrpc: '2.0', id: 1, method, params });
const tools = r('tools/list').result.tools;
const out = {
  caps: r('initialize', { protocolVersion: '2025-06-18' }).result.capabilities,
  meta: Object.fromEntries(tools.filter((t) => t._meta).map((t) => [t.name, t._meta])),
  resources: r('resources/list').result.resources,
  view: r('resources/read', { uri: 'ui://ped/compare-wards.html' }).result.contents[0],
  missingView: r('resources/read', { uri: 'ui://ped/nope' }).error.code,
  prompts: r('prompts/list').result.prompts.map((p) => [p.name, p.arguments.map((a) => a.name)]),
  card: r('prompts/get', { name: 'ward_report_card', arguments: { ward: 'Aerocity' } }).result.messages[0].content.text,
  noArg: r('prompts/get', { name: 'ward_report_card', arguments: {} }).error.code,
  call: r('tools/call', { name: 'compare_wards', arguments: { ward_a: 'north-2', ward_b: 'south-11' } }).result,
};
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def protocol(tmp_path_factory):
    if not shutil.which("node"):
        pytest.skip("node not installed")
    h = tmp_path_factory.mktemp("q") / "h.mjs"
    h.write_text(PROTOCOL % json.dumps((REPO / "web" / "api" / "_lib" / "ped_mcp.mjs").as_uri()))
    res = subprocess.run(["node", str(h)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def test_chart_view_is_declared_and_served(protocol):
    assert protocol["caps"] == {"tools": {}, "prompts": {}, "resources": {}}
    uri = "ui://ped/compare-wards.html"
    assert protocol["meta"] == {"compare_wards": {"ui": {"resourceUri": uri}, "ui/resourceUri": uri}}
    assert protocol["resources"][0]["mimeType"] == "text/html;profile=mcp-app"
    v = protocol["view"]
    assert v["mimeType"] == "text/html;profile=mcp-app" and v["text"].startswith("<!DOCTYPE html>")
    assert "ui/initialize" in v["text"] and "ui/notifications/tool-result" in v["text"]
    assert "<script src" not in v["text"] and "https://" not in v["text"]   # self-contained
    assert protocol["missingView"] == -32002


def test_prompts(protocol):
    assert protocol["prompts"] == [["ward_report_card", ["ward"]], ["compare_my_ward", ["ward", "other"]],
                                   ["corporation_overview", ["corporation", "sector"]]]
    assert '"Aerocity"' in protocol["card"] and "ward_spending" in protocol["card"]
    assert protocol["noArg"] == -32602


def test_answers_lead_with_summary_and_carry_structured_data(protocol):
    call = protocol["call"]
    s = call["structuredContent"]
    assert s["summary"].startswith("Aerocity (North 2): ₹31.70 crore paid on 33 works.")
    assert "may relate to Jayanagar East (South 11)" in s["summary"]       # site wording for a ₹0 ward
    assert s["a"]["by_sector"]["roads"] == {"works": 17, "rs": 242646840, "text": "₹24.26 crore"}
    assert json.loads(call["content"][0]["text"]) == s                    # text fallback says the same
