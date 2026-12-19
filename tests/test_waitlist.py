"""Join the waitlist on the sign-in page (16 Dec 2026): web/api/waitlist.mjs, rules in
web/api/_lib/pilot_store.mjs (joinWaitlist). Public, with limits; email only, once each.
Runs in node with the in-memory database."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]

HARNESS = r"""
import mw from %(mw)s;
import handler from %(fn)s;
import { waitlist } from %(store)s;
Object.assign(process.env, { GOOGLE_CLIENT_ID: 'cid', GOOGLE_CLIENT_SECRET: 'cs', PED_SESSION_SECRET: 'x'.repeat(40), PED_ALLOWED_EMAILS: 'a@team.org' });
delete process.env.UPSTASH_REDIS_REST_URL; delete process.env.KV_REST_API_URL;
const out = {};
out.publicGate = (await mw(new Request('https://site.test/api/waitlist', { method: 'POST' }))) === undefined;
async function post(body, ip = '1.2.3.4', method = 'POST') {
  const raw = Buffer.from(JSON.stringify(body));
  const req = { method, headers: { 'x-forwarded-for': ip }, async *[Symbol.asyncIterator]() { yield raw; } };
  const res = { statusCode: 0, setHeader() {}, end(b) { this.body = b; } };
  await handler(req, res);
  return [res.statusCode, JSON.parse(res.body)];
}
out.ok = await post({ email: ' New.Person@GMAIL.com ' });
out.again = (await post({ email: 'new.person@gmail.com' }))[0];
out.typo = await post({ email: 'ravi@gmali.com' }, '5.5.5.5');
out.typo2 = await post({ email: 'ravi@gmailcom' }, '5.5.5.5');
out.yahoo = await post({ email: 'ravi@yahoo.com' }, '5.5.5.5');
out.work = await post({ email: 'ravi@janaagraha.org' }, '5.5.5.5');
out.none = (await post({}))[0];
out.bad = (await post({ email: 'not an email' }))[0];
out.get = (await post({}, '1.2.3.4', 'GET'))[0];
out.saved = (await waitlist()).map((r) => r.email);
let last;
for (let i = 0; i < 12; i++) last = await post({ email: `p${i}@gmail.com` }, '9.9.9.9');
out.flood = last[0];
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_join_the_waitlist(tmp_path):
    h = tmp_path / "h.mjs"
    web = REPO / "web"
    h.write_text(HARNESS % {
        "mw": json.dumps((web / "middleware.ts").as_uri()),
        "fn": json.dumps((web / "api" / "waitlist.mjs").as_uri()),
        "store": json.dumps((web / "api" / "_lib" / "pilot_store.mjs").as_uri()),
    })
    res = subprocess.run(["node", str(h)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    o = json.loads(res.stdout.strip().splitlines()[-1])
    assert o["publicGate"] is True                       # no sign-in needed
    assert o["ok"] == [200, {"ok": True}]
    assert o["again"] == 200                             # a second try is fine, saved once
    assert o["none"] == 400 and o["bad"] == 400 and o["get"] == 405
    assert o["saved"] == ["new.person@gmail.com"]         # Gmail only; nothing else saved
    assert o["typo"] == [400, {"error": "Check your email. Did you mean ravi@gmail.com?"}]
    assert o["typo2"] == [400, {"error": "Check your email. Did you mean ravi@gmail.com?"}]
    gm = "Please use a Gmail address. The pilot works with Gmail accounts only."
    assert o["yahoo"] == [400, {"error": gm}] and o["work"] == [400, {"error": gm}]
    assert o["flood"] == 429                             # 10 an hour from one address


def test_login_page_and_header_link():
    web = REPO / "web"
    assert any(r["source"] == "/login" and r["destination"] == "/account.html"
               for r in json.loads((web / "vercel.json").read_text())["rewrites"])
    assert 'id="wait"' in (web / "account.html").read_text(encoding="utf8")
    page = (web / "index.html").read_text(encoding="utf8")
    assert '<a href="/login">Sign in</a>' in page          # was "Login" (16 Dec 2026: one name, as on the page)
    assert 'id="askopen"' not in page                    # footer Ask link removed (16 Dec 2026)
