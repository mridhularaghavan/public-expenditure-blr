// One small store for the daily cap, the per-person limit and the saved questions.
// On Vercel: Upstash Redis (REST), added from the Vercel Marketplace.
// Locally, with no Upstash keys: a file, chat/local_store.json (git-ignored).
// Copied from api/_store.js (older site), 12 Dec 2026. Same keys, so the daily cap and
// the saved questions are shared with the older site's Ask page while both run.
import { createHash } from 'node:crypto';

const URL_ = process.env.UPSTASH_REDIS_REST_URL || process.env.KV_REST_API_URL;
const TOKEN = process.env.UPSTASH_REDIS_REST_TOKEN || process.env.KV_REST_API_TOKEN;
export const LIST = 'chat:questions';

async function redis(...cmd) {
  const r = await fetch(URL_, { method: 'POST', headers: { authorization: `Bearer ${TOKEN}` }, body: JSON.stringify(cmd) });
  if (!r.ok) throw new Error(`store ${r.status}`);
  return (await r.json()).result;
}

// Local stand-in, for the prototype only.
let localPath;
async function local() {
  const { readFile, writeFile } = await import('node:fs/promises');
  const path = (await import('node:path')).default;
  localPath ||= path.join(process.cwd(), 'chat', 'local_store.json');
  let s = { counts: {}, list: [] };
  try { s = JSON.parse(await readFile(localPath, 'utf8')); } catch { /* first run */ }
  return { s, save: () => writeFile(localPath, JSON.stringify(s, null, 1)) };
}

export const usingUpstash = () => !!(URL_ && TOKEN);

// Count one use of a key that expires after ttl seconds. Returns the new count.
export async function bump(key, ttl) {
  if (usingUpstash()) {
    const n = await redis('INCR', key);
    if (n === 1) await redis('EXPIRE', key, ttl);
    return n;
  }
  const { s, save } = await local();
  const now = Date.now(), c = s.counts[key];
  const n = c && c.until > now ? c.n + 1 : 1;
  s.counts[key] = { n, until: c && c.until > now ? c.until : now + ttl * 1000 };
  await save();
  return n;
}

export async function saveQuestion(row) {
  const v = JSON.stringify(row);
  if (usingUpstash()) return redis('LPUSH', LIST, v);
  const { s, save } = await local();
  s.list.unshift(v);
  await save();
}

// The per-person limit uses a one-way hash of the address, kept only for an hour,
// and never saved with the question.
export const personKey = ip => 'chat:who:' + createHash('sha256').update(`ped-chat:${ip}`).digest('hex').slice(0, 16);

// Phone numbers and emails are masked before anything is saved.
export function mask(t) {
  return String(t)
    .replace(/[\w.+-]+@[\w-]+(\.[\w-]+)+/g, '[email]')
    .replace(/(\+?\d[\d\s-]{8,}\d)/g, m => (m.replace(/\D/g, '').length >= 10 ? '[phone]' : m));
}
