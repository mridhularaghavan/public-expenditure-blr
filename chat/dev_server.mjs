// Local prototype server: the static site plus /api/ask, as Vercel would run it.
//   node chat/dev_server.mjs [port]        (from ped-map, or any folder)
// Reads ped-map/.env.local (git-ignored) for GEMINI_API_KEY_SITE and optional
// UPSTASH_REDIS_REST_URL / UPSTASH_REDIS_REST_TOKEN, CHAT_MODEL, CHAT_DAILY_CAP.
import http from 'node:http';
import { readFile, stat } from 'node:fs/promises';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
process.chdir(ROOT);
try {
  for (const line of readFileSync(path.join(ROOT, '.env.local'), 'utf8').split('\n')) {
    const m = line.match(/^\s*([A-Z0-9_]+)\s*=\s*(.*?)\s*$/);
    if (m && !process.env[m[1]]) process.env[m[1]] = m[2].replace(/^["']|["']$/g, '');
  }
} catch { /* no .env.local: the bot answers "busy" */ }

const { default: ask } = await import('../api/ask.js');
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.ico': 'image/x-icon', '.woff2': 'font/woff2', '.geojson': 'application/json', '.xlsx': 'application/octet-stream' };

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, 'http://x');
  if (url.pathname === '/api/ask') return ask(req, res);
  let p = path.normalize(decodeURIComponent(url.pathname)).replace(/^(\.\.[/\\])+/, '');
  let file = path.join(ROOT, p);
  if (!file.startsWith(ROOT) || /\/(\.env|api|pipeline|chat)(\/|$)/.test(p)) { res.statusCode = 404; return res.end('not found'); }
  try {
    if ((await stat(file)).isDirectory()) file = path.join(file, 'index.html');
  } catch {
    try { await stat(file + '.html'); file += '.html'; } catch { res.statusCode = 404; return res.end('not found'); }
  }
  try {
    const buf = await readFile(file);
    res.setHeader('content-type', TYPES[path.extname(file)] || 'application/octet-stream');
    res.setHeader('cache-control', 'no-store');
    res.end(buf);
  } catch { res.statusCode = 404; res.end('not found'); }
});
const port = +(process.argv[2] || process.env.PORT || 4180);
server.listen(port, () => console.log(`chat prototype on http://localhost:${port}  key: ${process.env.GEMINI_API_KEY_SITE ? 'set' : 'MISSING'}  store: ${process.env.UPSTASH_REDIS_REST_URL || process.env.KV_REST_API_URL ? 'upstash' : 'local file'}`));
