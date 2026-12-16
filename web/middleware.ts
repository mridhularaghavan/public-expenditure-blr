// Invite-only Google sign-in for the team data files and the PED connector
// (5 Dec 2026). Everything here fails closed.
//
// Data files (browser):
//   /data/...        signed in and invited -> the file; else -> Google sign-in
//   /auth/login      starts Google sign-in (?next=/data/...)
//   /auth/callback   Google sends the person back here (the one redirect URI)
//   /auth/logout     signs out
//
// Connector (MCP, for Claude): standard MCP sign-in (OAuth 2.1 with PKCE).
// This site is its own sign-in server and sends people through the same
// Google sign-in and invite list.
//   /mcp, /api/...                         need "Authorization: Bearer <token>"
//   /api/ask                               public (the Ask page; own limits)
//   /api/report                            public (Report an issue; own limits)
//   /api/waitlist                          public (Join the waitlist on /login; own limits)
//   /api/pilot                             the sign-in cookie, not a token (pilot ratings
//                                          and photos, 14 Dec 2026; api/pilot.mjs)
//   /.well-known/oauth-protected-resource  tells Claude where to sign in
//   /.well-known/oauth-authorization-server
//   /oauth/register   Claude registers itself (only Claude's own return
//                     addresses, or this computer's, are accepted)
//   /oauth/authorize  -> Google sign-in -> back to Claude with a one-time code
//   /oauth/token      code (+ PKCE proof) -> access token (1 hour) and
//                     refresh token (30 days)
//
// Settings, in Vercel (live site project, Environment Variables):
//   GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET   the Google OAuth client
//   PED_SESSION_SECRET   long random text; signs every cookie, code and token
//   PED_ALLOWED_EMAILS   invite list, comma-separated: full emails, or
//                        "@example.org" for a whole domain (never @gmail.com)
//   PED_TRUSTED_EMAILS   pilot: trusted editors, same format (their photos go
//                        live at once; they review everyone else's)
//   PEDBLOB_STORE_ID, PEDBLOB_READ_WRITE_TOKEN  pilot photo files (added by Vercel
//                        when the Blob store was connected, prefix PEDBLOB)
// Remove an email and redeploy to take access away: every request checks the
// list again. Change PED_SESSION_SECRET to end every sign-in at once.

// Vercel's type check does not know Node's `process` (no @types/node here).
declare const process: any;

export const config = {
  matcher: ['/data', '/data/:path*', '/auth/:path*', '/mcp', '/api/:path*', '/oauth/:path*', '/.well-known/:path*'],
};

const SESSION = 'ped_session';
const STATE = 'ped_state';
const SESSION_DAYS = 7;
const ACCESS_SECS = 3600;
const REFRESH_DAYS = 30;
const CODE_SECS = 300;
const GOOGLE_AUTH = 'https://accounts.google.com/o/oauth2/v2/auth';
const GOOGLE_TOKEN = 'https://oauth2.googleapis.com/token';

// Where a connector may send people back to after sign-in.
const CLIENT_RETURNS = [
  /^https:\/\/claude\.ai\/api\/mcp\/auth_callback$/,
  /^https:\/\/claude\.com\/api\/mcp\/auth_callback$/,
  /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?\/[^\s]*$/,
];

// ---------- small helpers ----------

import { now, b64url, fromB64url, sha256url, sameText, sign, unsign, cookie, setCookie, invited } from './api/_lib/session.mjs';
export { sign, unsign, invited };

// Pilot (14 Dec 2026): the account page may be the place to come back to
// after sign-in, as well as the data files. Work pages too (16 Dec 2026): "Sign in
// to rate this work" brings you back to that work. Same job shape as api/pilot.mjs.
const PILOT_PAGES = /^\/(account\.html|work\/[0-9A-Za-z_~-]{3,40})$/;

function safeNext(next) {
  if (typeof next !== 'string' || next.startsWith('//')) return '/data/latest/DATA.md';
  return /^\/data(\/|$)/.test(next) || PILOT_PAGES.test(next) ? next : '/data/latest/DATA.md';
}

const CORS = {
  'access-control-allow-origin': '*',
  'access-control-allow-methods': 'GET, POST, OPTIONS',
  'access-control-allow-headers': 'authorization, content-type, mcp-protocol-version, mcp-session-id',
  'access-control-expose-headers': 'www-authenticate',
};

function page(status, text, headers = {}) {
  return new Response(text + '\n', {
    status,
    headers: { 'content-type': 'text/plain; charset=utf-8', 'cache-control': 'no-store', ...headers },
  });
}

function json(status, obj, headers = {}) {
  return new Response(JSON.stringify(obj), {
    status,
    headers: { 'content-type': 'application/json', 'cache-control': 'no-store', ...CORS, ...headers },
  });
}

function redirect(location, cookies = []) {
  const h = new Headers({ location, 'cache-control': 'no-store' });
  for (const c of cookies) h.append('set-cookie', c);
  return new Response(null, { status: 302, headers: h });
}

function settings() {
  const s = {
    clientId: process.env.GOOGLE_CLIENT_ID,
    clientSecret: process.env.GOOGLE_CLIENT_SECRET,
    secret: process.env.PED_SESSION_SECRET,
    allowed: process.env.PED_ALLOWED_EMAILS,
  };
  return s.clientId && s.clientSecret && s.secret && s.secret.length >= 32 && s.allowed ? s : null;
}

async function form(request) {
  try {
    return new URLSearchParams(await request.text());
  } catch {
    return new URLSearchParams();
  }
}

// ---------- Google sign-in (shared by the data files and the connector) ----------

// after: { next: '/data/...' } for the data files, or { oauth: {...} } for a connector.
async function toGoogle(s, url, after) {
  const nonce = b64url(crypto.getRandomValues(new Uint8Array(16)));
  const state = await sign(s.secret, 'state', { nonce, ...after, exp: now() + 600 });
  const q = new URLSearchParams({
    client_id: s.clientId,
    redirect_uri: `${url.origin}/auth/callback`,
    response_type: 'code',
    scope: 'openid email',
    state: nonce,
    prompt: 'select_account',
  });
  return redirect(`${GOOGLE_AUTH}?${q}`, [setCookie(STATE, state, 600)]);
}

async function googleCallback(request, s, url) {
  const st = await unsign(s.secret, 'state', cookie(request, STATE));
  if (!st || !sameText(st.nonce, url.searchParams.get('state') || '')) {
    return page(400, 'Sign-in expired or was started elsewhere. Start again.');
  }
  const code = url.searchParams.get('code');
  // Pilot sign-in from the account page: problems show on that page's sign-in card.
  const toAccount = PILOT_PAGES.test(st.next || '');
  if (!code) return toAccount ? redirect('/account.html?e=cancel', [setCookie(STATE, '', 0)]) : page(400, 'Sign-in was cancelled.');
  const r = await fetch(GOOGLE_TOKEN, {
    method: 'POST',
    headers: { 'content-type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({
      code,
      client_id: s.clientId,
      client_secret: s.clientSecret,
      redirect_uri: `${url.origin}/auth/callback`,
      grant_type: 'authorization_code',
    }),
  });
  if (!r.ok) return page(502, 'Google sign-in failed. Try again.');
  // The ID token comes straight from Google over HTTPS, so its claims can be read
  // without checking its signature (Google's OpenID Connect guide).
  let claims;
  try {
    claims = JSON.parse(new TextDecoder().decode(fromB64url((await r.json()).id_token.split('.')[1])));
  } catch {
    return page(502, 'Google sign-in failed. Try again.');
  }
  const okIssuer = ['accounts.google.com', 'https://accounts.google.com'].includes(claims.iss);
  if (!okIssuer || claims.aud !== s.clientId || claims.email_verified !== true) {
    return page(403, 'This Google account could not be confirmed.');
  }
  const clear = setCookie(STATE, '', 0);
  if (!invited(s.allowed, claims.email)) {
    if (toAccount) return redirect('/account.html?e=invite', [clear]);
    return page(403, `${claims.email} is not on the invite list. Ask the PED team.`, { 'set-cookie': clear });
  }
  const email = claims.email.toLowerCase();
  const session = setCookie(SESSION, await sign(s.secret, 'session', { email, exp: now() + SESSION_DAYS * 86400 }), SESSION_DAYS * 86400);
  if (st.oauth) return redirect(await codeRedirect(s, email, st.oauth), [clear, session]);
  return redirect(safeNext(st.next), [clear, session]);
}

// ---------- connector sign-in (OAuth 2.1) ----------

function metadata(url) {
  const o = url.origin;
  if (url.pathname.startsWith('/.well-known/oauth-protected-resource')) {
    return json(200, {
      resource: `${o}/mcp`,
      authorization_servers: [o],
      bearer_methods_supported: ['header'],
      scopes_supported: ['ped'],
      resource_name: 'Public Works Bengaluru (PED)',
    });
  }
  if (url.pathname.startsWith('/.well-known/oauth-authorization-server') || url.pathname.startsWith('/.well-known/openid-configuration')) {
    return json(200, {
      issuer: o,
      authorization_endpoint: `${o}/oauth/authorize`,
      token_endpoint: `${o}/oauth/token`,
      registration_endpoint: `${o}/oauth/register`,
      response_types_supported: ['code'],
      grant_types_supported: ['authorization_code', 'refresh_token'],
      code_challenge_methods_supported: ['S256'],
      token_endpoint_auth_methods_supported: ['none'],
      scopes_supported: ['ped'],
    });
  }
  return page(404, 'Not found.');
}

const returnAllowed = (uri) => typeof uri === 'string' && CLIENT_RETURNS.some((re) => re.test(uri));

async function register(request, s) {
  let body;
  try { body = await request.json(); } catch { return json(400, { error: 'invalid_client_metadata' }); }
  const uris = Array.isArray(body?.redirect_uris) ? body.redirect_uris : [];
  if (!uris.length || !uris.every(returnAllowed)) {
    return json(400, { error: 'invalid_redirect_uri', error_description: 'Only Claude, or this computer, may connect.' });
  }
  const name = String(body.client_name || 'connector').slice(0, 80);
  const issued = now();
  const clientId = await sign(s.secret, 'client', { uris, name, exp: issued + 5 * 365 * 86400 });
  return json(201, {
    client_id: clientId,
    client_id_issued_at: issued,
    client_name: name,
    redirect_uris: uris,
    grant_types: ['authorization_code', 'refresh_token'],
    response_types: ['code'],
    token_endpoint_auth_method: 'none',
  });
}

async function codeRedirect(s, email, o) {
  const code = await sign(s.secret, 'code', {
    email, client: await sha256url(o.client_id), redirect_uri: o.redirect_uri,
    challenge: o.code_challenge, exp: now() + CODE_SECS,
  });
  const to = new URL(o.redirect_uri);
  to.searchParams.set('code', code);
  if (o.state) to.searchParams.set('state', o.state);
  return to.toString();
}

async function authorize(request, s, url) {
  const p = url.searchParams;
  const client = await unsign(s.secret, 'client', p.get('client_id'));
  const redirectUri = p.get('redirect_uri');
  if (!client) return page(400, 'Unknown connector. Remove it in Claude and add it again.');
  if (!redirectUri || !client.uris.includes(redirectUri)) return page(400, 'This return address is not registered.');
  const back = (error) => {
    const to = new URL(redirectUri);
    to.searchParams.set('error', error);
    if (p.get('state')) to.searchParams.set('state', p.get('state'));
    return redirect(to.toString());
  };
  if (p.get('response_type') !== 'code') return back('unsupported_response_type');
  if (!p.get('code_challenge') || p.get('code_challenge_method') !== 'S256') return back('invalid_request');
  const o = { client_id: p.get('client_id'), redirect_uri: redirectUri, code_challenge: p.get('code_challenge'), state: p.get('state') || '' };
  // Already signed in on this browser, and still invited: no need to ask Google again.
  const who = await unsign(s.secret, 'session', cookie(request, SESSION));
  if (who && invited(s.allowed, who.email)) return redirect(await codeRedirect(s, who.email, o));
  return toGoogle(s, url, { oauth: o });
}

async function token(request, s) {
  const f = await form(request);
  const bad = (error, why) => json(400, { error, error_description: why });
  const issue = async (email, client) => json(200, {
    access_token: await sign(s.secret, 'access', { email, exp: now() + ACCESS_SECS }),
    token_type: 'Bearer',
    expires_in: ACCESS_SECS,
    refresh_token: await sign(s.secret, 'refresh', { email, client, exp: now() + REFRESH_DAYS * 86400 }),
    scope: 'ped',
  });
  const clientId = f.get('client_id') || '';
  if (!(await unsign(s.secret, 'client', clientId))) return json(401, { error: 'invalid_client' });
  const client = await sha256url(clientId);
  if (f.get('grant_type') === 'authorization_code') {
    const c = await unsign(s.secret, 'code', f.get('code'));
    if (!c || c.client !== client || c.redirect_uri !== f.get('redirect_uri')) return bad('invalid_grant', 'Code expired or not for this connector.');
    if (!sameText(await sha256url(f.get('code_verifier') || ''), c.challenge)) return bad('invalid_grant', 'PKCE check failed.');
    if (!invited(s.allowed, c.email)) return bad('invalid_grant', 'Not on the invite list.');
    return issue(c.email, client);
  }
  if (f.get('grant_type') === 'refresh_token') {
    const r = await unsign(s.secret, 'refresh', f.get('refresh_token'));
    if (!r || r.client !== client) return bad('invalid_grant', 'Sign-in expired. Connect again.');
    if (!invited(s.allowed, r.email)) return bad('invalid_grant', 'Not on the invite list.');
    return issue(r.email, client);
  }
  return bad('unsupported_grant_type', 'Use authorization_code or refresh_token.');
}

async function connectorGate(request, s, url) {
  const auth = request.headers.get('authorization') || '';
  const m = auth.match(/^Bearer\s+(.+)$/i);
  const t = m ? await unsign(s.secret, 'access', m[1].trim()) : null;
  if (t && invited(s.allowed, t.email)) return undefined;   // on to the connector
  return json(401, { error: 'invalid_token' }, {
    'www-authenticate': `Bearer resource_metadata="${url.origin}/.well-known/oauth-protected-resource"`,
  });
}

// ---------- pilot: ratings and photos (14 Dec 2026) ----------

// The browser pages send the sign-in cookie, not a connector token. Only people
// on the invite list get through; api/pilot.mjs checks the cookie again to learn who.
async function pilotGate(request, s) {
  const who = await unsign(s.secret, 'session', cookie(request, SESSION));
  if (who && invited(s.allowed, who.email)) return undefined;
  return json(401, { error: 'signin' });
}

// ---------- entry ----------

export default async function middleware(request) {
  const url = new URL(request.url);
  const path = url.pathname;
  // "Ask about your ward" (12 Dec 2026) is public: it only sorts a typed question, with its own
  // daily cap and per-person limit (api/ask.mjs). Every other /api path still needs a token.
  if (path === '/api/ask') return undefined;
  // "Report an issue" on the work page (14 Dec 2026) is public too, with its own limits (api/report.mjs).
  if (path === '/api/report') return undefined;
  // "Join the waitlist" on the sign-in page (16 Dec 2026) is public, with its own limits (api/waitlist.mjs).
  if (path === '/api/waitlist') return undefined;
  if (request.method === 'OPTIONS' && !path.startsWith('/data') && !path.startsWith('/auth/')) {
    return new Response(null, { status: 204, headers: CORS });
  }
  const s = settings();
  if (!s) return page(503, 'Sign-in is not set up yet.');

  if (path.startsWith('/.well-known/')) return metadata(url);
  if (path === '/api/pilot') return pilotGate(request, s);
  if (path === '/mcp' || path.startsWith('/api/')) return connectorGate(request, s, url);
  if (path === '/oauth/register' && request.method === 'POST') return register(request, s);
  if (path === '/oauth/authorize') return authorize(request, s, url);
  if (path === '/oauth/token' && request.method === 'POST') return token(request, s);
  if (path.startsWith('/oauth/')) return page(404, 'Not found.');

  if (path === '/auth/login') return toGoogle(s, url, { next: safeNext(url.searchParams.get('next')) });
  if (path === '/auth/callback') return googleCallback(request, s, url);
  if (path === '/auth/logout') {
    const next = url.searchParams.get('next') || '';
    if (PILOT_PAGES.test(next)) return redirect(next, [setCookie(SESSION, '', 0)]);
    return page(200, 'Signed out.', { 'set-cookie': setCookie(SESSION, '', 0) });
  }
  if (path.startsWith('/auth/')) return page(404, 'Not found.');

  const who = await unsign(s.secret, 'session', cookie(request, SESSION));
  if (who && invited(s.allowed, who.email)) return undefined;   // let the file through
  return redirect(`/auth/login?${new URLSearchParams({ next: path })}`);
}
