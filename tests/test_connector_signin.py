"""Connector sign-in (web/middleware.ts, OAuth 2.1 + PKCE) and the web
connector (web/api/mcp.mjs). Runs in node with a fake Google."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]

HARNESS = r"""
import mw from %(mw)s;
import handler from %(fn)s;
import { createHash } from 'node:crypto';
const ENV = {
  GOOGLE_CLIENT_ID: 'cid.apps.googleusercontent.com', GOOGLE_CLIENT_SECRET: 'csecret',
  PED_SESSION_SECRET: 'x'.repeat(40), PED_ALLOWED_EMAILS: 'asha.ped@gmail.com',
};
Object.assign(process.env, ENV);
const B = 'https://site.test';
let googleEmail = 'asha.ped@gmail.com';
globalThis.fetch = async (url, init) => {
  const b64 = (o) => Buffer.from(JSON.stringify(o)).toString('base64url');
  const id = [b64({}), b64({ iss: 'https://accounts.google.com', aud: ENV.GOOGLE_CLIENT_ID,
    email: googleEmail, email_verified: true }), 's'].join('.');
  return new Response(JSON.stringify({ id_token: id }));
};
const req = (path, opts = {}) => new Request(B + path, opts);
const loc = (r) => r.headers.get('location');
const cookieOf = (r, n) => (r.headers.getSetCookie().find((c) => c.startsWith(n + '=')) || '').split(';')[0];
const out = {};

// 1. Claude calls /mcp with no token -> 401 pointing at the metadata
let r = await mw(req('/mcp', { method: 'POST' }));
out.noToken = [r.status, r.headers.get('www-authenticate')];
out.directApi = (await mw(req('/api/mcp', { method: 'POST' }))).status;
r = await mw(req('/.well-known/oauth-protected-resource/mcp'));
out.prm = (await r.json()).authorization_servers;
r = await mw(req('/.well-known/oauth-authorization-server'));
const as = await r.json();
out.as = [as.authorization_endpoint, as.token_endpoint, as.registration_endpoint, as.code_challenge_methods_supported];

// 2. register: Claude's return address ok, a stranger's refused
const CB = 'https://claude.ai/api/mcp/auth_callback';
const reg = (uris) => mw(req('/oauth/register', { method: 'POST', body: JSON.stringify({ redirect_uris: uris, client_name: 'Claude' }) }));
out.regEvil = (await reg(['https://evil.test/cb'])).status;
r = await reg([CB]);
const client = await r.json();
out.reg = [r.status, client.token_endpoint_auth_method];

// 3. authorize -> Google -> back to Claude with a code
const verifier = 'v'.repeat(50);
const challenge = createHash('sha256').update(verifier).digest('base64url');
const q = new URLSearchParams({ response_type: 'code', client_id: client.client_id, redirect_uri: CB,
  code_challenge: challenge, code_challenge_method: 'S256', state: 'claude-state' });
r = await mw(req('/oauth/authorize?' + q));
out.toGoogle = new URL(loc(r)).origin;
const st = cookieOf(r, 'ped_state');
const nonce = new URL(loc(r)).searchParams.get('state');
r = await mw(req(`/auth/callback?code=g&state=${nonce}`, { headers: { cookie: st } }));
const back = new URL(loc(r));
out.backToClaude = [back.origin + back.pathname, back.searchParams.get('state')];
const code = back.searchParams.get('code');
const session = cookieOf(r, 'ped_session');

// already signed in: authorize goes straight back to Claude
r = await mw(req('/oauth/authorize?' + q, { headers: { cookie: session } }));
out.silent = new URL(loc(r)).origin + new URL(loc(r)).pathname;

// wrong return address, missing PKCE
out.badReturn = (await mw(req('/oauth/authorize?' + new URLSearchParams({ ...Object.fromEntries(q), redirect_uri: 'https://evil.test/cb' })))).status;
r = await mw(req('/oauth/authorize?' + new URLSearchParams({ ...Object.fromEntries(q), code_challenge_method: 'plain' })));
out.noPkce = new URL(loc(r)).searchParams.get('error');

// 4. token: wrong verifier refused, right one gives tokens
const tok = (body) => mw(req('/oauth/token', { method: 'POST', headers: { 'content-type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams(body) }));
out.badVerifier = (await tok({ grant_type: 'authorization_code', code, client_id: client.client_id, redirect_uri: CB, code_verifier: 'w'.repeat(50) })).status;
r = await tok({ grant_type: 'authorization_code', code, client_id: client.client_id, redirect_uri: CB, code_verifier: verifier });
const t = await r.json();
out.token = [r.status, t.token_type, t.expires_in];
out.codeAsToken = (await mw(req('/mcp', { method: 'POST', headers: { authorization: 'Bearer ' + code } }))).status;
out.sessionAsToken = (await mw(req('/mcp', { method: 'POST', headers: { authorization: 'Bearer ' + session.split('=')[1] } }))).status;

// 5. /mcp with the token passes through to the connector
out.withToken = (await mw(req('/mcp', { method: 'POST', headers: { authorization: 'Bearer ' + t.access_token } }))) === undefined;

// 6. refresh works; removed from the list -> token and refresh stop working
r = await tok({ grant_type: 'refresh_token', refresh_token: t.refresh_token, client_id: client.client_id });
out.refresh = r.status;
process.env.PED_ALLOWED_EMAILS = 'someone.else@gmail.com';
out.removedToken = (await mw(req('/mcp', { method: 'POST', headers: { authorization: 'Bearer ' + t.access_token } }))).status;
out.removedRefresh = (await tok({ grant_type: 'refresh_token', refresh_token: t.refresh_token, client_id: client.client_id })).status;
process.env.PED_ALLOWED_EMAILS = ENV.PED_ALLOWED_EMAILS;

// 7. not invited at Google -> no code
r = await mw(req('/oauth/authorize?' + q));
const st2 = cookieOf(r, 'ped_state'), n2 = new URL(loc(r)).searchParams.get('state');
googleEmail = 'stranger@gmail.com';
out.strangerAtGoogle = (await mw(req(`/auth/callback?code=g&state=${n2}`, { headers: { cookie: st2 } }))).status;

// 8. the web connector answers MCP messages
async function call(body) {
  const res = { statusCode: 0, headers: {}, body: '', setHeader(k, v) { this.headers[k] = v; }, end(b) { this.body = b || ''; } };
  await handler({ method: 'POST', body }, res);
  return [res.statusCode, res.body ? JSON.parse(res.body) : null];
}
let [s1, b1] = await call({ jsonrpc: '2.0', id: 1, method: 'initialize', params: { protocolVersion: '2025-06-18' } });
out.init = [s1, b1.result.serverInfo.name];
out.notify = (await call({ jsonrpc: '2.0', method: 'notifications/initialized' }))[0];
[s1, b1] = await call({ jsonrpc: '2.0', id: 2, method: 'tools/list' });
out.tools = b1.result.tools.map((x) => x.name);
[s1, b1] = await call({ jsonrpc: '2.0', id: 3, method: 'tools/call', params: { name: 'ward_spending', arguments: { ward: 'north-2' } } });
out.ward = JSON.parse(b1.result.content[0].text).ward;
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_connector_signin_and_answers(tmp_path):
    h = tmp_path / "h.mjs"
    h.write_text(HARNESS % {
        "mw": json.dumps((REPO / "web" / "middleware.ts").as_uri()),
        "fn": json.dumps((REPO / "web" / "api" / "mcp.mjs").as_uri()),
    })
    res = subprocess.run(["node", str(h)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    o = json.loads(res.stdout.strip().splitlines()[-1])   # earlier lines: call log
    assert o["noToken"] == [401, 'Bearer resource_metadata="https://site.test/.well-known/oauth-protected-resource"']
    assert o["directApi"] == 401
    assert o["prm"] == ["https://site.test"]
    assert o["as"] == ["https://site.test/oauth/authorize", "https://site.test/oauth/token",
                       "https://site.test/oauth/register", ["S256"]]
    assert o["regEvil"] == 400
    assert o["reg"] == [201, "none"]
    assert o["toGoogle"] == "https://accounts.google.com"
    assert o["backToClaude"] == ["https://claude.ai/api/mcp/auth_callback", "claude-state"]
    assert o["silent"] == "https://claude.ai/api/mcp/auth_callback"
    assert o["badReturn"] == 400
    assert o["noPkce"] == "invalid_request"
    assert o["badVerifier"] == 400
    assert o["token"] == [200, "Bearer", 3600]
    assert o["codeAsToken"] == 401
    assert o["sessionAsToken"] == 401
    assert o["withToken"] is True
    assert o["refresh"] == 200
    assert o["removedToken"] == 401
    assert o["removedRefresh"] == 400
    assert o["strangerAtGoogle"] == 403
    assert o["init"] == [200, "ped"]
    assert o["notify"] == 202
    assert o["tools"] == ["find_ward", "ward_spending", "corporation_works", "work_wards", "work_record",
                          "contractors_table", "contractor_works", "compare_wards",
                          "compare_ward_to_corporation", "all_wards_table", "awarded_tenders", "budget_promises", "all_promises_table"]
    assert o["ward"] == "Aerocity"
