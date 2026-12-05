// Key check for the team data files at /data/ (invite-only, 5 Dec 2026).
//
// Every request to /data/... must carry a personal key, in one of:
//   header  x-ped-key: <key>
//   header  Authorization: Bearer <key>
//   URL     ?key=<key>          (for Power BI / Excel "From Web")
//
// Vercel holds only the SHA-256 of each key, in the environment variable
// PED_DATA_KEYS: "name:hash,name:hash". Make a key with
// `python3 -m ped.data_keys new <name>`. Remove a person's entry and
// redeploy to switch their key off.
//
// Fails closed: no PED_DATA_KEYS, no key or a wrong key -> 401.
// A correct key returns nothing, and Vercel serves the static file.

export const config = { matcher: ['/data', '/data/:path*'] };

export function allowedHashes(raw) {
  return String(raw || '')
    .split(',')
    .map((entry) => entry.trim())
    .filter(Boolean)
    .map((entry) => entry.slice(entry.lastIndexOf(':') + 1).trim().toLowerCase())
    .filter((hash) => /^[0-9a-f]{64}$/.test(hash));
}

export function keyFrom(request) {
  const header = request.headers.get('x-ped-key');
  if (header) return header.trim();
  const auth = request.headers.get('authorization') || '';
  const m = auth.match(/^Bearer\s+(.+)$/i);
  if (m) return m[1].trim();
  return (new URL(request.url).searchParams.get('key') || '').trim();
}

async function sha256hex(text) {
  const bytes = new TextEncoder().encode(text);
  const digest = await crypto.subtle.digest('SHA-256', bytes);
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, '0')).join('');
}

function deny() {
  return new Response('A personal key is needed for these files. Ask the PED team.\n', {
    status: 401,
    headers: { 'content-type': 'text/plain; charset=utf-8', 'cache-control': 'no-store' },
  });
}

export default async function middleware(request) {
  const allowed = allowedHashes(process.env.PED_DATA_KEYS);
  const key = keyFrom(request);
  if (!allowed.length || !key) return deny();
  if (!allowed.includes(await sha256hex(key))) return deny();
  return undefined;   // let the request through to the file
}
