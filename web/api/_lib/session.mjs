// Signed values, cookies and the invite list, shared by the sign-in gate
// (web/middleware.ts) and the pilot back end (web/api/pilot.mjs), so both
// check a sign-in the same way. Moved from middleware.ts, 14 Dec 2026, unchanged.
// Runs in both Vercel's edge (middleware) and Node (functions): Web Crypto only.

const enc = new TextEncoder();
export const now = () => Math.floor(Date.now() / 1000);

export function b64url(bytes) {
  let s = '';
  for (const b of bytes) s += String.fromCharCode(b);
  return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

export function fromB64url(text) {
  const s = atob(text.replace(/-/g, '+').replace(/_/g, '/'));
  return Uint8Array.from(s, (c) => c.charCodeAt(0));
}

async function hmac(secret, text) {
  const key = await crypto.subtle.importKey('raw', enc.encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return b64url(new Uint8Array(await crypto.subtle.sign('HMAC', key, enc.encode(text))));
}

export async function sha256url(text) {
  return b64url(new Uint8Array(await crypto.subtle.digest('SHA-256', enc.encode(text))));
}

export function sameText(a, b) {
  a = String(a); b = String(b);
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

// A signed value: base64url(JSON) + "." + HMAC. Every value carries a type
// ("session", "state", "client", "code", "access", "refresh"), so one kind can
// never be used as another. Returns null if tampered, expired or the wrong type.
export async function sign(secret, typ, obj) {
  const body = b64url(enc.encode(JSON.stringify({ ...obj, typ })));
  return `${body}.${await hmac(secret, body)}`;
}

export async function unsign(secret, typ, value, at = now()) {
  if (!value || typeof value !== 'string' || !value.includes('.')) return null;
  const [body, mac] = value.split('.', 2);
  if (!sameText(mac, await hmac(secret, body))) return null;
  try {
    const obj = JSON.parse(new TextDecoder().decode(fromB64url(body)));
    return obj.typ === typ && obj.exp && obj.exp > at ? obj : null;
  } catch {
    return null;
  }
}

export function cookie(request, name) {
  for (const part of (request.headers.get('cookie') || '').split(';')) {
    const i = part.indexOf('=');
    if (i > 0 && part.slice(0, i).trim() === name) return part.slice(i + 1).trim();
  }
  return '';
}

export function setCookie(name, value, maxAge) {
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

