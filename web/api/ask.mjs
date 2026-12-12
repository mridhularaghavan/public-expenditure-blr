// POST /api/ask  { q: "typed question" }
// → { status: "ok", question: "A"|"B"|"C"|"D"|"none", place: "…" }
// → { status: "busy" }   daily cap reached, per-person limit, credit used up, or model down
// → { status: "bad" }    empty or too long
// The answer itself is built in the browser from the live page's own ward data, with the
// ward pages' rules (web/fill_ours.py, "Ask about your ward"). Public: no sign-in (web/middleware.ts).
import { route, DEFAULT_MODEL } from './_lib/ask_route.mjs';
import { bump, saveQuestion, personKey, mask } from './_lib/ask_store.mjs';

const DAILY_CAP = +(process.env.CHAT_DAILY_CAP || 300);   // ₹100 credit, spread over a week (12 Nov 2026)
const PER_HOUR = +(process.env.CHAT_PER_HOUR || 20);

function send(res, code, obj) {
  res.statusCode = code;
  res.setHeader('content-type', 'application/json; charset=utf-8');
  res.setHeader('cache-control', 'no-store');
  res.end(JSON.stringify(obj));
}

async function readBody(req) {
  if (req.body && typeof req.body === 'object') return req.body;
  if (typeof req.body === 'string') return JSON.parse(req.body || '{}');
  let raw = '';
  for await (const c of req) { raw += c; if (raw.length > 4000) break; }
  return JSON.parse(raw || '{}');
}

export default async function handler(req, res) {
  if (req.method !== 'POST') return send(res, 405, { status: 'bad' });
  let q;
  try { q = String((await readBody(req)).q || '').trim(); } catch { return send(res, 400, { status: 'bad' }); }
  if (!q || q.length > 300) return send(res, 400, { status: 'bad' });

  const day = new Date().toISOString().slice(0, 10);
  const ip = String(req.headers['x-forwarded-for'] || req.socket?.remoteAddress || '').split(',')[0].trim();
  try {
    if (await bump(personKey(ip), 3600) > PER_HOUR) return send(res, 429, { status: 'busy' });
    if (await bump(`chat:day:${day}`, 2 * 86400) > DAILY_CAP) return send(res, 429, { status: 'busy' });
  } catch (e) {
    console.error('store', e.message);
    return send(res, 503, { status: 'busy' });
  }

  let r;
  try {
    r = await route(q, { key: process.env.GEMINI_API_KEY_SITE, model: process.env.CHAT_MODEL || DEFAULT_MODEL });
  } catch (e) {
    console.error('route', e.message);   // 429 / 403 when the credit is used up
    return send(res, 503, { status: 'busy' });
  }

  // Saved until someone deletes it (pipeline/chat_questions.py). No IP, no name.
  try {
    await saveQuestion({ at: new Date().toISOString(), text: mask(q), question: r.question, place: mask(r.place) });
  } catch (e) { console.error('save', e.message); }

  return send(res, 200, { status: 'ok', question: r.question, place: r.place });
}
