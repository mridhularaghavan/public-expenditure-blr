// Google sign-in for the team data files at /data/ (invite-only, 5 Dec 2026).
//
// /data/...        signed in and on the invite list -> the file
//                  not signed in -> sent to Google sign-in, then back
// /auth/login      starts Google sign-in (?next=/data/...)
// /auth/callback   Google sends the person back here
// /auth/logout     signs out
//
// Settings, in Vercel (live site project, Environment Variables):
//   GOOGLE_CLIENT_ID      from the Google Cloud OAuth client
//   GOOGLE_CLIENT_SECRET  same
//   PED_SESSION_SECRET    any long random text; signs the sign-in cookie
//   PED_ALLOWED_EMAILS    invite list, comma-separated: full emails, or
//                         "@example.org" for a whole domain
// Remove an email and redeploy to take access away (their cookie lasts at
// most SESSION_DAYS; change PED_SESSION_SECRET to end every sign-in now).
//
// Fails closed: a missing setting means nobody gets in.

export const config = { matcher: ['/data', '/data/:path*', '/auth/:path*'] };

const SESSION = 'ped_session';
const STATE = 'ped_state';
const SESSION_DAYS = 7;
const GOOGLE_AUTH = 'https://accounts.google.com/o/oauth2/v2/auth';
const GOOGLE_TOKEN = 'https://oauth2.googleapis.com/token';

// ---------- small helpers ----------

const enc = new TextEncoder();

function b64url(bytes) {
  let s = '';
  for (const b of bytes) s += String.fromCharCode(b);
  return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

function fromB64url(text) {
  const s = atob(text.replace(/-/g, '+').replace(/_/g, '/'));
  return Uint8Array.from(s, (c) => c.charCodeAt(0));
}

async function hmac(secret, text) {
  const key = await crypto.subtle.importKey('raw', enc.encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return b64url(new Uint8Array(await crypto.subtle.sign('HMAC', key, enc.encode(text))));
}

function sameText(a, b) {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

// A signed value: base64url(JSON) + "." + HMAC. Returns null if tampered or expired.
export async function sign(secret, obj) {
  const body = b64url(enc.encode(JSON.stringify(obj)));
  return `${body}.${await hmac(secret, body)}`;
}

export async function unsign(secret, value, now = Date.now()) {
  if (!value || !value.includes('.')) return null;
  const [body, mac] = value.split('.', 2);
  if (!sameText(mac, await hmac(secret, body))) return null;
  try {
    const obj = JSON.parse(new TextDecoder().decode(fromB64url(body)));
    return obj.exp && obj.exp * 1000 > now ? obj : null;
  } catch {
    return null;
  }
}

function cookie(request, name) {
  for (const part of (request.headers.get('cookie') || '').split(';')) {
    const i = part.indexOf('=');
    if (i > 0 && part.slice(0, i).trim() === name) return part.slice(i + 1).trim();
  }
  return '';
}

function setCookie(name, value, maxAge) {
  return `${name}=${value}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=${maxAge}`;
}

// A whole-domain entry for a public mail service would let in anyone with an
// account there. Such entries are ignored: list those people one by one.
const PUBLIC_DOMAINS = new Set(['@gmail.com', '@googlemail.com']);

export function invited(list, email) {
  const e = String(email || '').trim().toLowerCase();
  if (!e.includes('@')) return false;
  return String(list || '')
    .split(',')
    .map((x) => x.trim().toLowerCase())
    .filter((x) => x && !PUBLIC_DOMAINS.has(x))
    .some((x) => (x.startsWith('@') ? e.endsWith(x) : e === x));
}

function safeNext(next) {
  return typeof next === 'string' && /^\/data(\/|$)/.test(next) && !next.startsWith('//') ? next : '/data/latest/DATA.md';
}

function page(status, text, headers = {}) {
  return new Response(text + '\n', {
    status,
    headers: { 'content-type': 'text/plain; charset=utf-8', 'cache-control': 'no-store', ...headers },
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

// ---------- the three routes ----------

async function login(request, s, url) {
  const next = safeNext(url.searchParams.get('next'));
  const nonce = b64url(crypto.getRandomValues(new Uint8Array(16)));
  const state = await sign(s.secret, { nonce, next, exp: Math.floor(Date.now() / 1000) + 600 });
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

async function callback(request, s, url) {
  const st = await unsign(s.secret, cookie(request, STATE));
  if (!st || !sameText(st.nonce, url.searchParams.get('state') || '')) {
    return page(400, 'Sign-in expired or was started elsewhere. Open the data link again.');
  }
  const code = url.searchParams.get('code');
  if (!code) return page(400, 'Sign-in was cancelled.');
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
    return page(403, `${claims.email} is not on the invite list for these files. Ask the PED team.`, { 'set-cookie': clear });
  }
  const exp = Math.floor(Date.now() / 1000) + SESSION_DAYS * 86400;
  const session = await sign(s.secret, { email: claims.email.toLowerCase(), exp });
  return redirect(st.next, [clear, setCookie(SESSION, session, SESSION_DAYS * 86400)]);
}

function logout() {
  return page(200, 'Signed out.', { 'set-cookie': setCookie(SESSION, '', 0) });
}

// ---------- entry ----------

export default async function middleware(request) {
  const url = new URL(request.url);
  const s = settings();
  if (!s) return page(503, 'Sign-in is not set up yet.');

  if (url.pathname === '/auth/login') return login(request, s, url);
  if (url.pathname === '/auth/callback') return callback(request, s, url);
  if (url.pathname === '/auth/logout') return logout();
  if (url.pathname.startsWith('/auth/')) return page(404, 'Not found.');

  const who = await unsign(s.secret, cookie(request, SESSION));
  if (who && invited(s.allowed, who.email)) return undefined;   // let the file through
  return redirect(`/auth/login?${new URLSearchParams({ next: url.pathname })}`);
}
