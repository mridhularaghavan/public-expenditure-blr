"""PED connector (web/api/_lib/): ward figures must equal what the site and the team files show."""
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
  out[w.ward_key] = [r.primary_ward_attribution.rs, r.additional_estimated_expenditure.rs, r.works_associated.works];
}
console.log(JSON.stringify(out));
"""


def site_wards():
    """{ward key: [primary rs, additional rs, works]} from the live page's own data (web/index.html)."""
    html = (REPO / "web" / "index.html").read_text(encoding="utf8")
    d = json.loads(re.search(r'<script id="pdata" type="application/json">(.*?)</script>', html, re.S).group(1).replace("<\\/", "</"))
    return {u.lower(): [sum(r[1] for r in rows if r[3]), sum(r[1] for r in rows if not r[3]), len(rows)]
            for u, rows in d["ww"].items()}


def allocation_wards():
    """The same from ped/allocation.py on the built works (the one rule)."""
    import glob
    from ped import allocation as al, crosswalk as xw
    works = [json.loads(Path(f).read_text()) for f in sorted(glob.glob(str(REPO / "data" / "site" / "work" / "*.json")))]
    rows = al.allocate(works, xw.load())
    ww, lst = al.work_ward(rows), al.listed(rows, {w["key"]: w["paid_rs"] for w in works})
    out = {}
    for ward, keys in lst.items():
        p = sum(ww[(k, ward)]["allocated_rs"] for k in keys if ww[(k, ward)]["overlap_band"] != "secondary")
        a = sum(ww[(k, ward)]["allocated_rs"] for k in keys if ww[(k, ward)]["overlap_band"] == "secondary")
        out[ward] = [p, a, len(keys)]
    return out


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_ward_totals_match_site(tmp_path):
    h = tmp_path / "h.mjs"
    h.write_text(HARNESS % json.dumps((REPO / "web" / "api" / "_lib" / "ped_data.mjs").as_uri()))
    res = subprocess.run(["node", str(h)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    ours = json.loads(res.stdout)
    assert len(ours) == 369
    site, rule = site_wards(), allocation_wards()
    for key, v in ours.items():
        assert v == site[key] == rule.get(key, [0, 0, 0]), key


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
    assert places["thimme"]["link"] == site + "/west/thimmenahalli"
    works = places["all"][1]["works"]
    for w in works:
        key = w["link"].split("#", 1)[1]
        assert w["link"].startswith(site + "/work.html#")
        assert (REPO / "web" / "work" / (key + ".json")).exists(), key
    cmp = places["all"][2]
    assert cmp["a"]["link"] == site + "/north/aerocity" and cmp["b"]["link"] == site + "/west/nagarbhavi"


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
    for line in (places["thimme"]["summary"], places["thimmeCompare"]["summary"]):
        assert not re.search(r"\b1 works\b", line), line
    assert re.search(r"on 9 works associated", places["thimme"]["summary"])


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
    assert s["summary"].startswith("Aerocity (North 2): combined estimated expenditure ₹29.36 crore on 71 works.")  # 27.14 / 68 until the Dec 2026 works, 2 Jan 2027
    assert "Jayanagar East (South 11): combined estimated expenditure ₹5.38 crore on 81 works." in s["summary"]  # 3.72 / 69 until 17 Dec 2026
    assert s["a"]["by_sector"]["roads"] == {"works": 32, "rs": 234661771, "text": "₹23.47 crore"}  # 29 / 21.25 until 2 Jan 2027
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
        assert w["repair_period_ends"] is None
        assert w["repair_period_note"].startswith(("Date in record looks wrong", "Not shown: no completion"))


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


# Every rupee the connector holds lands once: in ward shares, city-wide offices or unallocated,
# and the three add up to N12 to the rupee (QA round 3, 10 Dec 2026; allocation rule 11 Dec 2026).
RECONCILE = """
import { load } from %s;
const db = load();
const per = {};
for (const ws of db.inWard.values()) for (const w of ws) per[w.work_key] = (per[w.work_key] || 0) + w.share;
for (const w of db.cityWide) per[w.work_key] = (per[w.work_key] || 0) + w.paid;
for (const w of db.unallocated) per[w.work_key] = (per[w.work_key] || 0) + w.share;
console.log(JSON.stringify({ works: [...db.work.values()].map((w) => [w.work_key, w.paid, per[w.work_key] || 0]), bucket: db.bucket }));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_every_rupee_lands_in_one_bucket(tmp_path):
    h = tmp_path / "h.mjs"
    h.write_text(RECONCILE % json.dumps((REPO / "web" / "api" / "_lib" / "ped_data.mjs").as_uri()))
    res = subprocess.run(["node", str(h)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    r = json.loads(res.stdout)
    meta = json.loads((REPO / "data" / "site" / "meta.json").read_text())
    off = [k for k, paid, placed in r["works"] if paid != placed]
    assert not off, f"works whose rupees do not add back: {off[:5]}"
    assert sum(r["bucket"].values()) == meta["city_paid_rs"]
    assert len(r["works"]) == sum(v["works"] for v in meta["city"].values())  # N12a


# Replies say what is not in their total; corporation totals add up to the ward bucket.
NOT_IN_TOTAL = """
import { load, callTool } from %s;
const db = load();
const corps = ['Central', 'East', 'North', 'South', 'West'].map((c) => callTool('corporation_works', { corporation: c, limit: 1 }));
console.log(JSON.stringify({
  corps: corps.map((r) => [r.summary, r.totals.paid.rs, r.not_in_this_total]),
  bucket: db.bucket, cityWide: [db.cityWide.length, db.cityWide.reduce((t, w) => t + w.paid, 0)],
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
    assert sum(paid for _, paid, _ in r["corps"]) == r["bucket"]["ward"]
    for summary, _, nit in r["corps"]:
        city = nit["billed_to_city_wide_offices"]
        assert [city["works"], city["paid"]["rs"]] == r["cityWide"]
        assert city["paid"]["rs"] == r["bucket"]["city_wide_office"]
        assert nit["no_usable_ward_location"]["amount"]["rs"] == r["bucket"]["unallocated"]
        assert "Not in this total:" in summary and "city-wide offices" in summary
    assert "estimates" in r["ward"] and "don't show where a single work was done" in r["ward"]
    assert "Primary ward attribution" in r["ward"] and "additional estimated expenditure" in r["ward"]


# QA round 3 (10 Dec 2026): items 3a-3d, and known answers (item 5).
# Known answers are pinned to the data as built for bills to 31 Oct 2026.
# A data rebuild that moves them must be checked, then the values updated.
QA3 = """
import { load, callTool } from %s;
const db = load();
const corp = (c) => { const n = callTool('corporation_works', { corporation: c, limit: 1 }).totals.works, out = [];
  for (let o = 0; o < n; o += 200) out.push(...callTool('corporation_works', { corporation: c, limit: 200, offset: o }).works); return out; };
const works = ['Central', 'East', 'North', 'South', 'West'].flatMap(corp);
const job = (j) => [...db.work.values()].filter((w) => w.job_number === j).map((w) => [w.work_key, w.paid]).sort();
console.log(JSON.stringify({
  yelahanka: callTool('ward_spending', { ward: 'Yelahanka' }),
  yst: callTool('ward_spending', { ward: 'Yelahanka Satellite Town' }),
  a: callTool('find_ward', { query: 'a' }), ab: callTool('ward_spending', { ward: 'ab' }),
  ana: JSON.stringify(callTool('find_ward', { query: 'ana' })).length,
  n2: callTool('find_ward', { query: 'North 2' }).wards.length, n72: callTool('find_ward', { query: '72' }).wards.length,
  works: works.map((w) => [w.job, w.completion_date, w.repair_period_ends, w.repair_period_note || null, w.tender && w.tender.method, w.tender && w.tender.confidence]),
  thimme: callTool('ward_spending', { ward: 'west-71' }),
  j044: job('044-23-000002'), j088: job('088-23-000003'),
}));
"""


@pytest.fixture(scope="module")
def qa3(tmp_path_factory):
    if not shutil.which("node"):
        pytest.skip("node not installed")
    h = tmp_path_factory.mktemp("q") / "h.mjs"
    h.write_text(QA3 % json.dumps((REPO / "web" / "api" / "_lib" / "ped_data.mjs").as_uri()))
    res = subprocess.run(["node", str(h)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def test_part_name_that_is_also_a_constituency_or_zone_asks(qa3):
    r = qa3["yelahanka"]
    assert "error" in r and r["choices"][0]["ward"] == "Yelahanka Satellite Town"
    assert r["constituencies"] and r["zones"]
    assert "summary" in qa3["yst"]  # the full ward name still answers


def test_name_search_needs_three_letters(qa3):
    assert "at least 3 letters" in qa3["a"]["error"]
    assert "at least 3 letters" in qa3["ab"]["error"]
    assert qa3["n2"] == 1 and qa3["n72"] > 1  # numbers are exempt
    assert qa3["ana"] < 60_000


def test_no_repair_end_without_completion(qa3):
    for job, done, end, note, _, _ in qa3["works"]:
        if end:
            assert done, job
    hidden = {w[0] for w in qa3["works"] if w[3] and w[3].startswith("Not shown: no completion")}
    assert {"135-23-000006", "132-23-000009", "142-23-000002", "128-23-000006", "120-24-000005", "118-24-000009"} <= hidden


def test_work_order_link_says_why_high_or_medium(qa3):
    by_job = {w[0]: w for w in qa3["works"]}
    assert by_job["132-23-000009"][5] == "High" and by_job["132-23-000009"][4].endswith("matches this work")
    assert by_job["135-23-000006"][5] == "Medium" and by_job["135-23-000006"][4].endswith("found on the work order")
    for _, _, _, _, method, conf in qa3["works"]:
        if method and method.startswith("Tender number printed on the work order") and ";" not in method:
            pytest.fail(f"work-order link with no reason: {conf}")


def test_known_answers(qa3):
    assert qa3["j044"] == [["044-23-000002", 354145206]]                      # gross billed, Rs 35.41 cr
    assert qa3["j088"] == [["088-23-000003~198", 382315255], ["088-23-000003~243", 2470264]]  # two works, Rs 38.48 cr
    t = qa3["thimme"]   # was ₹14.92 cr: the whole GRN-2 package under the >50% rule
    assert (t["primary_ward_attribution"]["rs"], t["additional_estimated_expenditure"]["rs"]) == (82205054, 57407933)
    assert t["works_associated"]["works"] == 9
    y = qa3["yst"]      # was ₹0: no old ward lies mostly in it
    assert y["primary_ward_attribution"]["rs"] == 0 and y["works_associated"]["works"] == 63  # 62 until the Dec 2026 works, 2 Jan 2027
    assert y["combined_estimated_expenditure"]["text"] == "₹31.74 crore"  # 30.60 until the Dec 2026 bills, 2 Jan 2027


TABLE = """
import { load, callTool } from %s;
const db = load();
const rows = [];
let off = 0, r;
do { r = callTool('all_wards_table', { offset: off }); rows.push(...r.rows); off = r.next_offset; } while (off !== null);
const one = {};
for (const w of db.wards) {
  const s = callTool('ward_spending', { ward: w.ward_key });
  one[w.ward_name + '|' + w.corporation] = [s.primary_ward_attribution.rs, s.additional_estimated_expenditure.rs];
}
console.log(JSON.stringify({ columns: r.columns, rows, one, totals: r.totals }));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_all_wards_table(tmp_path):
    """all_wards_table: 369 rows, five columns, the same rupees as ward_spending, every ward with its former wards."""
    h = tmp_path / "t.mjs"
    h.write_text(TABLE % json.dumps((REPO / "web" / "api" / "_lib" / "ped_data.mjs").as_uri()))
    res = subprocess.run(["node", str(h)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    d = json.loads(res.stdout)
    assert len(d["columns"]) == 5 and len(d["rows"]) == 369
    assert len({(r[0], r[4]) for r in d["rows"]}) == 369
    for name, former, p, a, corp in d["rows"]:
        assert d["one"][f"{name}|{corp}"] == [p, a], name
        assert former, name
    assert d["totals"]["primary_ward_attribution"]["rs"] == sum(r[2] for r in d["rows"])
    assert d["totals"]["additional_estimated_expenditure"]["rs"] == sum(r[3] for r in d["rows"])


WORK = """
import { handleMessage } from %s;
const r = (method, params) => handleMessage({ jsonrpc: '2.0', id: 1, method, params });
const call = (name, args) => r('tools/call', { name, arguments: args }).result;
const out = {
  tools: r('tools/list').result.tools.map((t) => [t.name, Object.keys(t.inputSchema.properties), t.inputSchema.required || []]),
  one: call('work_record', { job: '090-23-000007', question: 'What happened with job 090-23-000007?' }).structuredContent,
  two: call('work_record', { job: '001-23-000001' }).structuredContent,
  none: call('work_record', { job: 'nope' }),
  same: [call('ward_spending', { ward: 'north-2' }).structuredContent,
         call('ward_spending', { ward: 'north-2', question: 'How much in Aerocity?' }).structuredContent],
};
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def work(tmp_path_factory):
    if not shutil.which("node"):
        pytest.skip("node not installed")
    h = tmp_path_factory.mktemp("w") / "h.mjs"
    h.write_text(WORK % json.dumps((REPO / "web" / "api" / "_lib" / "ped_mcp.mjs").as_uri()))
    res = subprocess.run(["node", str(h)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def test_every_tool_takes_the_question_but_never_needs_it(work):
    for name, props, required in work["tools"]:
        assert "question" in props, name
        assert "question" not in required, name
    assert work["same"][0] == work["same"][1]        # the question never changes the answer


def test_work_record_matches_the_team_files(work):
    import csv
    w = work["one"]
    rows = {r["work_key"]: r for r in csv.DictReader(open(REPO / "web" / "data" / "latest" / "05_works.csv"))}
    src = next(r for r in rows.values() if r["job_number"] == "090-23-000007")
    assert w["paid"]["rs"] == round(float(src["paid_rs"]))
    assert w["link"].startswith("https://public-expenditure-blr.vercel.app/work.html#")
    assert w["summary"].startswith("Job 090-23-000007: ")


def test_work_record_lists_only_documents_we_read(work):
    import csv
    tl = [r for r in csv.DictReader(open(REPO / "web" / "data" / "latest" / "07_work_timeline.csv"))
          if r["job_number" if "job_number" in r else "work_key"].startswith("001-23-000001")]
    # read = read by a model or by a person (a hand reading has ai_extracted "no")
    read_links = {r["source_url"] for r in tl if "yes" in (r["ai_extracted"], r["human_reviewed"]) and r["source_url"]
                  and r["source_document"] not in ("KPPP tender record", "BBMP IFMS payment record")}
    assert work["two"]["summary"].startswith("Job number 001-23-000001 is 2 different works")
    got = {d["link"] for w in work["two"]["works"] for d in w["documents_read"] if d["link"]}
    assert got == read_links
    for w in work["two"]["works"]:
        for d in w["documents_read"]:
            assert d["what_we_read"] and all(f["status"] for f in d["what_we_read"])
            assert d["link"] or d["link_note"]
        assert w["other_files_listed"] >= 0
        for word in ("WO-11", "WO-12", "WO-13", ".csv"):
            assert word not in json.dumps(w), word
    assert "No work with job number" in work["none"]["content"][0]["text"]


def test_vercel_ships_the_document_files():
    inc = json.loads((REPO / "web" / "vercel.json").read_text())["functions"]["api/mcp.mjs"]["includeFiles"]
    for name in ("07_work_timeline", "10_documents_part01", "10_documents_part02", "10_documents_part03"):
        assert name in inc, name
