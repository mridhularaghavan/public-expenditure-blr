"""Report an issue on the work page (14 Dec 2026): web/api/report.mjs, rules in
web/api/_lib/pilot_store.mjs (saveReport). Public, with limits; contact details
masked in the text; the sender's email is required. Runs in node with the in-memory database."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]

HARNESS = r"""
import mw from %(mw)s;
import handler from %(fn)s;
import { reports } from %(store)s;
Object.assign(process.env, { GOOGLE_CLIENT_ID: 'cid', GOOGLE_CLIENT_SECRET: 'cs', PED_SESSION_SECRET: 'x'.repeat(40), PED_ALLOWED_EMAILS: 'a@team.org' });
delete process.env.UPSTASH_REDIS_REST_URL; delete process.env.KV_REST_API_URL;
const out = {};
out.publicGate = (await mw(new Request('https://site.test/api/report', { method: 'POST' }))) === undefined;
async function post(body, ip = '1.2.3.4', method = 'POST') {
  const raw = Buffer.from(JSON.stringify(body));
  const req = { method, headers: { 'x-forwarded-for': ip }, async *[Symbol.asyncIterator]() { yield raw; } };
  const res = { statusCode: 0, setHeader() {}, end(b) { this.body = b; } };
  await handler(req, res);
  return [res.statusCode, JSON.parse(res.body)];
}
const J = '107-23-000012';
out.ok = await post({ job: J, kind: 'number', text: 'Bill date wrong. Call me on 98450 12345 or me@x.org', email: ' Me@X.org ', page: '/work.html#' + J });
out.noEmail = (await post({ job: J, kind: 'other', text: 'something is off here' }))[0];
out.badEmail = (await post({ job: J, kind: 'other', text: 'something is off here', email: 'not an email' }))[0];
const E = 'a@b.in';
out.noKind = (await post({ job: J, kind: '', text: 'something is off here', email: E }))[0];
out.badKind = (await post({ job: J, kind: 'spam', text: 'something is off here', email: E }))[0];
out.short = (await post({ job: J, kind: 'other', text: 'x', email: E }))[0];
out.badJob = (await post({ job: '../etc', kind: 'other', text: 'something is off here', email: E }))[0];
out.noJob = (await post({ job: '', kind: 'other', text: 'The ward map is blank on my phone', page: '/', email: E }))[0];
out.get = (await post({}, '1.2.3.4', 'GET'))[0];
const saved = await reports(10);
out.saved = saved.map((r) => [r.job, r.kind, r.text, r.page, r.email]);
out.noIp = JSON.stringify(saved).includes('1.2.3.4');
let last;
for (let i = 0; i < 12; i++) last = await post({ job: J, kind: 'other', text: 'flood test ' + i, email: E }, '9.9.9.9');
out.flood = last[0];
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_report_an_issue(tmp_path):
    h = tmp_path / "h.mjs"
    web = REPO / "web"
    h.write_text(HARNESS % {
        "mw": json.dumps((web / "middleware.ts").as_uri()),
        "fn": json.dumps((web / "api" / "report.mjs").as_uri()),
        "store": json.dumps((web / "api" / "_lib" / "pilot_store.mjs").as_uri()),
    })
    res = subprocess.run(["node", str(h)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    o = json.loads(res.stdout.strip().splitlines()[-1])
    assert o["publicGate"] is True                       # no sign-in needed
    assert o["ok"] == [200, {"ok": True}]
    assert o["noKind"] == 400 and o["badKind"] == 400 and o["short"] == 400 and o["badJob"] == 400
    assert o["noEmail"] == 400 and o["badEmail"] == 400   # email required (16 Dec 2026)
    assert o["get"] == 405
    assert o["noJob"] == 200                             # footer and ward pages: no job number
    assert o["saved"] == [["", "other", "The ward map is blank on my phone", "/", "a@b.in"],
                          ["107-23-000012", "number", "Bill date wrong. Call me on [phone] or [email]", "/work.html#107-23-000012", "me@x.org"]]
    assert o["noIp"] is False                            # the address is never saved
    assert o["flood"] == 429                             # 10 an hour from one address


def test_no_tally_links_on_the_live_site():
    """Every "Report an issue" opens the site's own form (14 Dec 2026). No Tally."""
    web = REPO / "web"
    for name in ("index.html", "work.html", "privacy.html", "account.html"):
        page = (web / name).read_text(encoding="utf8")
        assert "tally.so" not in page, name
    for name in ("index.html", "work.html"):
        page = (web / name).read_text(encoding="utf8")
        assert page.count('id="pedrep"') == 1, name      # the shared report form, once
        assert 'data-report=""' in page, name
