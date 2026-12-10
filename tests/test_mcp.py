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
  qa2: {
    past: callTool('corporation_works', { corporation: 'East', offset: 5000 }),
    neg: callTool('corporation_works', { corporation: 'East', offset: -5 }),
    zero: callTool('corporation_works', { corporation: 'East', limit: 0 }),
    big: callTool('corporation_works', { corporation: 'East', limit: 201 }),
    empty: callTool('find_ward', { query: '' }), emptySpend: callTool('ward_spending', { ward: ' ' }),
    n72: callTool('find_ward', { query: '72' }),
    same: callTool('compare_wards', { ward_a: 'west-71', ward_b: 'Thimmenahalli' }),
    repair: ['Central', 'East', 'North', 'South', 'West'].flatMap((c) => {
      const n = callTool('corporation_works', { corporation: c, limit: 1 }).totals.works, out = [];
      for (let o = 0; o < n; o += 200) out.push(...callTool('corporation_works', { corporation: c, limit: 200, offset: o }).works);
      return out;
    }),
  },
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


def test_paging_limits(places):
    q = places["qa2"]
    assert q["past"]["works"] == [] and q["past"]["shown"].startswith("0 of ")
    for k in ("neg", "zero", "big"):
        assert "error" in q[k] and "works" not in q[k], k


def test_input_checks(places):
    q = places["qa2"]
    assert "error" in q["empty"] and "error" in q["emptySpend"]
    assert {w["number"] for w in q["n72"]["wards"]} == {72} and len(q["n72"]["wards"]) > 1
    assert "Ask which corporation" in q["n72"]["note"]
    assert q["same"]["warning"].startswith("Both names give the same ward")


def test_repair_end_never_before_completion(places):
    works = places["qa2"]["repair"]
    hidden = [w for w in works if w.get("repair_period_note")]
    assert hidden                                        # e.g. 088-23-000003, 145-23-000003
    for w in works:
        if w["repair_period_ends"] and w["completion_date"]:
            assert w["repair_period_ends"] > w["completion_date"], w["job"]
    for w in hidden:
        assert w["repair_period_ends"] is None and w["repair_period_note"].startswith("Date in record looks wrong")


def test_tender_numbers_have_one_spelling(places):
    canon = re.compile(r"^(?:[A-Z]+/\d{4}-\d{2}/(?:[A-Z]+/)?)?WORK_INDENT\d+(?:/CALL-\d+)?$")
    linked = [w["tender"] for w in places["qa2"]["repair"] if w["tender"]]
    for t in linked:
        for n in t.get("numbers") or [t["number"]]:
            assert canon.match(n), n
    assert any("as_printed" in t for t in linked)


SHOWN = """
import { handleMessage } from %s;
const init = handleMessage({ jsonrpc: '2.0', id: 1, method: 'initialize', params: {} }).result.serverInfo;
const tools = handleMessage({ jsonrpc: '2.0', id: 2, method: 'tools/list' }).result.tools;
console.log(JSON.stringify({ init, titles: tools.map((t) => [t.name, t.title]) }));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_connector_shows_titles_and_icon(tmp_path):
    """What Claude shows beside the connector: a plain title per tool, the site's icon."""
    h = tmp_path / "s.mjs"
    h.write_text(SHOWN % json.dumps((REPO / "web" / "api" / "_lib" / "ped_mcp.mjs").as_uri()))
    res = subprocess.run(["node", str(h)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    assert all(title and title != name for name, title in out["titles"]), out["titles"]
    site = "https://public-expenditure-blr.vercel.app"
    assert out["init"]["websiteUrl"] == site
    icon = out["init"]["icons"][0]
    assert icon["src"] == site + "/img/favicon-512.png"
    assert (REPO / "web" / "img" / "favicon-512.png").exists()


# QA round 3 (10 Dec 2026), item 1: every rupee the connector holds must land
# in exactly one bucket, and the buckets must add up to N12 to the rupee.
# Buckets: (1) counted in one ward's total; (2) linked to wards but counted in
# none (spread over several wards); (3) no ward link (bills booked to a
# city-wide office, e.g. "CE Road Infra"). A work in two ward totals breaks it.
RECONCILE = """
import { load } from %s;
const db = load();
const where = {};
for (const [ward, ws] of db.counted) for (const w of ws) (where[w.work_key] ||= []).push(ward);
const linked = new Set([...db.counted.values(), ...db.listed.values()].flat().map((w) => w.work_key));
console.log(JSON.stringify([...db.work.values()].map((w) => [w.work_key, w.paid, where[w.work_key] || [], linked.has(w.work_key)])));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_every_rupee_lands_in_one_bucket(tmp_path):
    h = tmp_path / "h.mjs"
    h.write_text(RECONCILE % json.dumps((REPO / "web" / "api" / "_lib" / "ped_data.mjs").as_uri()))
    res = subprocess.run(["node", str(h)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    works = json.loads(res.stdout)
    meta = json.loads((REPO / "data" / "site" / "meta.json").read_text())

    twice = [k for k, _, wards, _ in works if len(wards) > 1]
    assert not twice, f"works counted in more than one ward: {twice[:5]}"

    in_a_ward = sum(p for _, p, wards, _ in works if wards)
    spread = sum(p for _, p, wards, linked in works if not wards and linked)
    city_wide = sum(p for _, p, wards, linked in works if not linked)
    buckets = (in_a_ward, spread, city_wide)
    assert sum(buckets) == meta["city_paid_rs"], (buckets, meta["city_paid_rs"])
    assert len(works) == sum(v["works"] for v in meta["city"].values())  # N12a


# QA round 3, item 1 (option A, approved 10 Dec 2026): replies say what is
# not in their total, and those figures tie back to the three buckets above.
NOT_IN_TOTAL = """
import { load, callTool } from %s;
const db = load();
const corps = ['Central', 'East', 'North', 'South', 'West'].map((c) => callTool('corporation_works', { corporation: c, limit: 1 }));
const sum = (ws) => ws.reduce((t, w) => t + w.paid, 0);
console.log(JSON.stringify({
  corps: corps.map((r) => [r.summary, r.totals.paid.rs, r.not_in_this_total]),
  inAWard: sum([...db.homeWard.keys()].map((k) => db.work.get(k))),
  cityWide: [db.cityWide.length, sum(db.cityWide)],
  ward: callTool('ward_spending', { ward: 'west-71' }).summary,
}));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_replies_say_what_is_not_in_the_total(tmp_path):
    h = tmp_path / "h.mjs"
    h.write_text(NOT_IN_TOTAL % json.dumps((REPO / "web" / "api" / "_lib" / "ped_data.mjs").as_uri()))
    res = subprocess.run(["node", str(h)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    r = json.loads(res.stdout)
    assert sum(paid for _, paid, _ in r["corps"]) == r["inAWard"]
    for summary, _, nit in r["corps"]:
        city = nit["billed_to_city_wide_offices"]
        assert [city["works"], city["paid"]["rs"]] == r["cityWide"]
        assert "Not in this total:" in summary and "city-wide offices" in summary
        assert nit["from_older_wards_that_partly_overlap"]["works"] > 0
    assert "full package value" in r["ward"] and "not spending in this ward" in r["ward"]
