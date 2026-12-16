"""Pilot: star ratings and photos (14 Dec 2026). The gate in web/middleware.ts,
the back end web/api/pilot.mjs and its rules in web/api/_lib/pilot_store.mjs.
Runs in node with an in-memory database and a fake Vercel Blob."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]

HARNESS = r"""
import mw, { sign } from %(mw)s;
import handler from %(fn)s;
import { publicName } from %(store)s;
const SECRET = 'x'.repeat(40);
Object.assign(process.env, {
  GOOGLE_CLIENT_ID: 'cid', GOOGLE_CLIENT_SECRET: 'cs', PED_SESSION_SECRET: SECRET,
  PED_ALLOWED_EMAILS: 'asha@team.org,ravi@team.org,old@team.org', PED_TRUSTED_EMAILS: 'ravi@team.org',
});
delete process.env.UPSTASH_REDIS_REST_URL; delete process.env.KV_REST_API_URL;
const files = new Map();
globalThis.__pilotBlob = {
  put: async (path, bytes) => { const url = 'https://blob.test/' + path + '-r4nd'; files.set(url, bytes.length); return { url }; },
  del: async (url) => { files.delete(url); },
};
const out = {};
const cookieFor = async (email, exp = Math.floor(Date.now() / 1000) + 3600) =>
  'ped_session=' + await sign(SECRET, 'session', { email, exp });

// --- the gate ---
const B = 'https://site.test';
out.gateNone = (await mw(new Request(B + '/api/pilot?a=me'))).status;
out.gateOk = (await mw(new Request(B + '/api/pilot?a=me', { headers: { cookie: await cookieFor('asha@team.org') } }))) === undefined;
out.gateStranger = (await mw(new Request(B + '/api/pilot?a=me', { headers: { cookie: await cookieFor('x@else.org') } }))).status;
out.gateExpired = (await mw(new Request(B + '/api/pilot?a=me', { headers: { cookie: await cookieFor('asha@team.org', 5) } }))).status;
out.mcpStillToken = (await mw(new Request(B + '/api/mcp', { method: 'POST', headers: { cookie: await cookieFor('asha@team.org') } }))).status;
let r = await mw(new Request(B + '/auth/login?next=/account.html'));
out.loginNext = r.status;
r = await mw(new Request(B + '/auth/logout?next=/account.html'));
out.logout = [r.status, r.headers.get('location')];
r = await mw(new Request(B + '/auth/logout?next=https://evil.test/'));
out.logoutEvil = r.status;
// sign-in problems from the account page come back to its sign-in card
async function signIn(email, next, withCode = true) {
  const start = await mw(new Request(B + '/auth/login?next=' + encodeURIComponent(next)));
  const st = start.headers.getSetCookie().find((c) => c.startsWith('ped_state=')).split(';')[0];
  const nonce = new URL(start.headers.get('location')).searchParams.get('state');
  const b64 = (o) => Buffer.from(JSON.stringify(o)).toString('base64url');
  const keep = globalThis.fetch;
  globalThis.fetch = async () => new Response(JSON.stringify({ id_token: [b64({}), b64({ iss: 'https://accounts.google.com', aud: 'cid', email, email_verified: true }), 's'].join('.') }));
  const res = await mw(new Request(B + '/auth/callback?state=' + nonce + (withCode ? '&code=g' : ''), { headers: { cookie: st } }));
  globalThis.fetch = keep;
  return [res.status, res.headers.get('location')];
}
out.strangerAccount = await signIn('x@else.org', '/account.html');
out.cancelAccount = await signIn('asha@team.org', '/account.html', false);
out.strangerData = (await signIn('x@else.org', '/data/latest/DATA.md'))[0];
out.okAccount = await signIn('asha@team.org', '/account.html');
out.okWork = await signIn('asha@team.org', '/work/040-23-000011');
out.strangerWork = await signIn('x@else.org', '/work/040-23-000011');
out.badWork = await signIn('asha@team.org', '/work/../x');

// --- the back end ---
async function call(email, a, { job = '', method = 'GET', body } = {}) {
  const raw = Buffer.isBuffer(body) ? body : body === undefined ? Buffer.alloc(0) : Buffer.from(JSON.stringify(body));
  const req = {
    method, url: '/api/pilot?a=' + a + (job ? '&job=' + encodeURIComponent(job) : ''),
    headers: { cookie: email ? await cookieFor(email) : '' },
    async *[Symbol.asyncIterator]() { yield raw; },
  };
  const res = { statusCode: 0, headers: {}, body: '', setHeader(k, v) { this.headers[k] = v; }, end(b) { this.body = b || ''; } };
  await handler(req, res);
  return [res.statusCode, res.body ? JSON.parse(res.body) : null];
}
const JPEG = Buffer.from([0xff, 0xd8, 0xff, 0xe0, 1, 2, 3]);
const J = '107-23-000012';

out.noCookie = (await call('', 'me'))[0];
out.badJob = (await call('asha@team.org', 'work', { job: '../x' }))[0];
await call('asha@team.org', 'rate', { job: J, method: 'POST', body: { n: 4, text: '  Drain   overflows near the bus stop. Call 98450 12345 or a@b.org ' } });
let [s, d] = await call('ravi@team.org', 'rate', { job: J, method: 'POST', body: { n: 5 } });
out.avg = [s, d.avg, d.count, d.mine];
out.reviews = d.reviews.map((x) => [x.n, x.text, x.mine]);
out.ashaText = (await call('asha@team.org', 'work', { job: J }))[1].mineText;
out.badStars = (await call('ravi@team.org', 'rate', { job: J, method: 'POST', body: { n: 9 } }))[0];
[s, d] = await call('ravi@team.org', 'rate', { job: J, method: 'POST', body: { n: 0 } });
out.takeBack = [d.avg, d.count, d.mine];

await call('asha@team.org', 'name', { method: 'POST', body: { name: 'Asha  Kumari <b>Rao</b>' } });
// a tester's photo waits; a trusted editor's goes live
[s, d] = await call('asha@team.org', 'photo', { job: J, method: 'POST', body: JPEG });
out.ashaPhoto = [s, d.photo.status, d.photo.by, 'email' in d.photo];
const ashaId = d.photo.id;
out.notJpeg = (await call('asha@team.org', 'photo', { job: J, method: 'POST', body: Buffer.from('<svg>') }))[0];
out.ravisView = (await call('ravi@team.org', 'work', { job: J }))[1].photos.length;
out.ashasView = (await call('asha@team.org', 'work', { job: J }))[1].photos.map((p) => [p.status, p.mine]);
out.queueNotTrusted = (await call('asha@team.org', 'queue'))[0];
[s, d] = await call('ravi@team.org', 'queue');
out.queue = d.items.filter((p) => p.type === 'photo').map((p) => p.id === ashaId);
out.reviewNotTrusted = (await call('asha@team.org', 'review', { method: 'POST', body: { id: ashaId, ok: true } }))[0];
await call('ravi@team.org', 'review', { method: 'POST', body: { id: ashaId, ok: true } });
out.afterApprove = (await call('old@team.org', 'work', { job: J }))[1].photos.map((p) => [p.status, p.by]);
[s, d] = await call('ravi@team.org', 'photo', { job: J, method: 'POST', body: JPEG });
out.raviPhoto = d.photo.status;
// flag hides it from others until reviewed
await call('old@team.org', 'flag', { method: 'POST', body: { id: ashaId } });
out.afterFlag = (await call('old@team.org', 'work', { job: J }))[1].photos.length;
out.queueAfterFlag = (await call('ravi@team.org', 'queue'))[1].items.filter((p) => p.type === 'photo').length;
out.delOther = (await call('old@team.org', 'delete-photo', { method: 'POST', body: { id: ashaId } }))[0];

// the account page, then delete the account
await call('old@team.org', 'rate', { job: J, method: 'POST', body: { n: 2 } });
[s, d] = await call('asha@team.org', 'me');
out.me = [d.shown_as, d.trusted, d.ratings, d.photos.length];
await call('old@team.org', 'rate', { job: J, method: 'POST', body: { n: 2, text: 'ok' } });
await call('old@team.org', 'rate', { job: J, method: 'POST', body: { n: 0 } });
out.takeBackRemark = (await call('ravi@team.org', 'work', { job: J }))[1].reviews.map((x) => x.text);
await call('old@team.org', 'rate', { job: J, method: 'POST', body: { n: 2 } });
out.meRavi = (await call('ravi@team.org', 'me'))[1].trusted;
const before = files.size;
await call('asha@team.org', 'delete-account', { method: 'POST', body: {} });
out.filesGone = before - files.size;
[s, d] = await call('asha@team.org', 'me');
out.meAfter = [d.shown_as, d.ratings.length, d.photos.length];
[s, d] = await call('old@team.org', 'work', { job: J });
out.workAfter = [d.avg, d.count, d.photos.length];
out.names = [publicName({ name: 'Mridhula Raghavan' }), publicName({ name: 'Priya' }), publicName({ name: 'X Y', anon: true }), publicName(null)];
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_pilot_gate_ratings_photos_account(tmp_path):
    h = tmp_path / "h.mjs"
    web = REPO / "web"
    h.write_text(HARNESS % {
        "mw": json.dumps((web / "middleware.ts").as_uri()),
        "fn": json.dumps((web / "api" / "pilot.mjs").as_uri()),
        "store": json.dumps((web / "api" / "_lib" / "pilot_store.mjs").as_uri()),
    })
    res = subprocess.run(["node", str(h)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    o = json.loads(res.stdout.strip().splitlines()[-1])
    # gate: only invited people with a live sign-in; the connector still needs its token
    assert o["gateNone"] == 401 and o["gateStranger"] == 401 and o["gateExpired"] == 401
    assert o["gateOk"] is True   # passes through to the back end
    assert o["mcpStillToken"] == 401
    assert o["loginNext"] == 302
    assert o["logout"] == [302, "/account.html"]
    assert o["logoutEvil"] == 200
    assert o["strangerAccount"] == [302, "/account.html?e=invite"]
    assert o["cancelAccount"] == [302, "/account.html?e=cancel"]
    assert o["strangerData"] == 403                              # data files: unchanged
    assert o["okAccount"] == [302, "/account.html"]
    # "Sign in to rate this work" comes back to the work; problems still show on the account card
    assert o["okWork"] == [302, "/work/040-23-000011"]
    assert o["strangerWork"] == [302, "/account.html?e=invite"]
    assert o["badWork"] == [302, "/data/latest/DATA.md"]
    # back end
    assert o["noCookie"] == 401 and o["badJob"] == 400
    # moderation (16 Dec 2026): Asha's stars wait with her comment; no average below 3 ratings;
    # no one else's stars show below 3 (tests/test_moderation.py has the full rules)
    assert o["avg"] == [200, None, 1, 5]
    masked = "Drain overflows near the bus stop. Call [phone] or [email]"
    assert o["reviews"] == [[5, "", True]]
    assert o["ashaText"] == masked
    assert o["badStars"] == 400
    assert o["takeBack"] == [None, 0, 0]
    assert o["ashaPhoto"] == [200, "pending", "Asha R.", False]   # email never sent
    assert o["notJpeg"] == 400
    assert o["ravisView"] == 0                                   # waiting: hidden from others
    assert o["ashasView"] == [["pending", True]]
    assert o["queueNotTrusted"] == 403 and o["reviewNotTrusted"] == 403
    assert o["queue"] == [True]
    assert o["afterApprove"] == [["live", "Asha R."]]
    assert o["raviPhoto"] == "live"                              # trusted editor: live at once
    assert o["afterFlag"] == 1 and o["queueAfterFlag"] == 1
    assert o["delOther"] == 400
    mine = o["me"][2]
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT[\d:.]+Z", mine[0].pop("at"))   # each rating carries its date (16 Dec 2026)
    assert o["me"] == ["Asha R.", False, [{"job": "107-23-000012", "n": 4, "text": masked, "state": "pending"}], 1]
    assert o["takeBackRemark"] == []                         # taking back a rating drops its remark
    assert o["meRavi"] is True
    assert o["filesGone"] == 1
    assert o["meAfter"] == ["A member", 0, 0]
    assert o["workAfter"] == [None, 1, 1]
    assert o["names"] == ["Mridhula R.", "Priya", "A member", "A member"]
