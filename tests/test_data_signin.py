"""Google sign-in for /data/ on the live site (web/middleware.ts).

Runs the middleware in node with a fake Google token endpoint.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]

HARNESS = r"""
import mw from %(mw)s;
const ENV = {
  GOOGLE_CLIENT_ID: 'cid.apps.googleusercontent.com',
  GOOGLE_CLIENT_SECRET: 'csecret',
  PED_SESSION_SECRET: 'x'.repeat(40),
  PED_ALLOWED_EMAILS: 'asha@team.org, @janaagraha.org',
};
const B = 'https://site.test';
let googleEmail = 'asha@team.org', googleAud = ENV.GOOGLE_CLIENT_ID, googleVerified = true;
globalThis.fetch = async (url, init) => {
  if (!String(url).startsWith('https://oauth2.googleapis.com/token')) throw new Error('unexpected fetch ' + url);
  const form = new URLSearchParams(init.body);
  if (form.get('client_secret') !== 'csecret') return new Response('{}', { status: 400 });
  const b64 = (o) => Buffer.from(JSON.stringify(o)).toString('base64url');
  const id = [b64({ alg: 'RS256' }), b64({ iss: 'https://accounts.google.com', aud: googleAud,
    email: googleEmail, email_verified: googleVerified }), 'sig'].join('.');
  return new Response(JSON.stringify({ id_token: id }), { status: 200 });
};
const call = (path, cookie) => mw(new Request(B + path, { headers: cookie ? { cookie } : {} }));
const cookieOf = (r, name) => (r.headers.getSetCookie().find((c) => c.startsWith(name + '=')) || '').split(';')[0];
const out = {};

// settings missing -> closed
for (const k of Object.keys(ENV)) delete process.env[k];
out.unset = (await call('/data/latest/05_works.csv')).status;
Object.assign(process.env, ENV);

// no cookie -> to login, keeping the file
let r = await call('/data/latest/05_works.csv');
out.noCookie = [r.status, r.headers.get('location')];

// login -> Google, with a state cookie
r = await call('/auth/login?next=/data/latest/05_works.csv');
const g = new URL(r.headers.get('location'));
out.login = [r.status, g.origin + g.pathname, g.searchParams.get('client_id'), g.searchParams.get('redirect_uri')];
const stateCookie = cookieOf(r, 'ped_state');
const nonce = g.searchParams.get('state');

async function signIn(email, opts = {}) {
  googleEmail = email; googleAud = opts.aud || ENV.GOOGLE_CLIENT_ID; googleVerified = opts.verified ?? true;
  return call(`/auth/callback?code=abc&state=${opts.nonce || nonce}`, stateCookie);
}

r = await signIn('asha@team.org');
const session = cookieOf(r, 'ped_session');
out.callback = [r.status, r.headers.get('location'), session.length > 20];
out.withSession = (await call('/data/latest/05_works.csv', session)) === undefined ? 200 : 'blocked';
out.domainMember = (await signIn('ravi@janaagraha.org')).status;
out.notInvited = (await signIn('stranger@gmail.com')).status;
out.lookalike = (await signIn('x@evil-janaagraha.org')).status;
out.unverified = (await signIn('asha@team.org', { verified: false })).status;
out.wrongAud = (await signIn('asha@team.org', { aud: 'other' })).status;
out.badState = (await signIn('asha@team.org', { nonce: 'forged' })).status;

// tampered cookie -> back to login
const [body, mac] = session.slice('ped_session='.length).split('.');
const forged = Buffer.from(JSON.stringify({ email: 'asha@team.org', exp: 9999999999 })).toString('base64url');
out.tampered = (await call('/data/latest/05_works.csv', `ped_session=${forged}.${mac}`)).status;

// removed from the invite list -> cookie no longer works
process.env.PED_ALLOWED_EMAILS = '@janaagraha.org';
out.removed = (await call('/data/latest/05_works.csv', session)).status;
process.env.PED_ALLOWED_EMAILS = ENV.PED_ALLOWED_EMAILS;

// next must stay inside /data
r = await call('/auth/login?next=https://evil.test/');
const st = cookieOf(r, 'ped_state');
const n2 = new URL(r.headers.get('location')).searchParams.get('state');
googleEmail = 'asha@team.org'; googleVerified = true; googleAud = ENV.GOOGLE_CLIENT_ID;
out.offsiteNext = (await call(`/auth/callback?code=abc&state=${n2}`, st)).headers.get('location');

// "@gmail.com" as a whole domain is ignored; a listed Gmail address still works
process.env.PED_ALLOWED_EMAILS = '@gmail.com, asha.ped@gmail.com';
out.gmailDomain = (await signIn('stranger@gmail.com')).status;
out.gmailListed = (await signIn('asha.ped@gmail.com')).status;
process.env.PED_ALLOWED_EMAILS = ENV.PED_ALLOWED_EMAILS;

out.logout = cookieOf(await call('/auth/logout'), 'ped_session');
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_google_signin_flow(tmp_path):
    h = tmp_path / "h.mjs"
    h.write_text(HARNESS % {"mw": json.dumps((REPO / "web" / "middleware.ts").as_uri())})
    res = subprocess.run(["node", str(h)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    assert out["unset"] == 503
    assert out["noCookie"] == [302, "/auth/login?next=%2Fdata%2Flatest%2F05_works.csv"]
    assert out["login"] == [302, "https://accounts.google.com/o/oauth2/v2/auth",
                            "cid.apps.googleusercontent.com", "https://site.test/auth/callback"]
    assert out["callback"] == [302, "/data/latest/05_works.csv", True]
    assert out["withSession"] == 200
    assert out["domainMember"] == 302
    assert out["notInvited"] == 403
    assert out["lookalike"] == 403
    assert out["unverified"] == 403
    assert out["wrongAud"] == 403
    assert out["badState"] == 400
    assert out["tampered"] == 302
    assert out["removed"] == 302
    assert out["offsiteNext"] == "/data/latest/DATA.md"
    assert out["gmailDomain"] == 403
    assert out["gmailListed"] == 302
    assert out["logout"] == "ped_session="
