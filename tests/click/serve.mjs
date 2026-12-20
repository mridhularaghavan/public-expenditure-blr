// Serves web/ on this Mac the way Vercel serves it (web/vercel.json), for the click check.
// /api/waitlist answers with the real Gmail-only rule but saves nothing.
// Every other /api/ or /auth/ call answers "signed out".
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { join, dirname, extname, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';

const WEB = normalize(join(dirname(fileURLToPath(import.meta.url)), '..', '..', 'web'));
const PORT = Number(process.env.PORT || 4317);
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript',
  '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg',
  '.svg': 'image/svg+xml', '.ico': 'image/x-icon', '.webmanifest': 'application/manifest+json' };

function rewrite(p) {
  if (p === '/') return '/index.html';
  if (p === '/login') return '/account.html';
  if (p === '/sitemap' || /^\/(central|east|north|south|west)(\/[^/]+)?$/.test(p)) return '/index.html';
  if (/^\/work\/[^/]+$/.test(p) && !p.endsWith('.json')) return '/work.html';
  return p;
}

const { checkWaitlistEmail } = await import(join(WEB, 'api', '_lib', 'pilot_store.mjs'));

createServer(async (req, res) => {
  const p = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  if (p === '/api/waitlist' && req.method === 'POST') {
    let raw = ''; for await (const c of req) raw += c;
    res.setHeader('content-type', 'application/json');
    try { checkWaitlistEmail(JSON.parse(raw || '{}').email); res.end('{"ok":true}'); }
    catch (e) { res.statusCode = 400; res.end(JSON.stringify({ error: e.message })); }
    return;
  }
  if (p.startsWith('/api/') || p.startsWith('/auth/')) {
    res.statusCode = 401; res.setHeader('content-type', 'application/json'); res.end('{"error":"signin"}'); return;
  }
  const f = normalize(join(WEB, rewrite(p)));
  if (!f.startsWith(WEB)) { res.statusCode = 403; res.end(); return; }
  try { const b = await readFile(f); res.setHeader('content-type', TYPES[extname(f)] || 'application/octet-stream'); res.end(b); }
  catch { res.statusCode = 404; res.end('not found'); }
}).listen(PORT, '127.0.0.1', () => console.log(`serving web/ on http://127.0.0.1:${PORT}`));
