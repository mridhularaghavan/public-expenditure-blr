// POST /api/waitlist  { email }   "Join the waitlist" on the sign-in page (/login), 16 Dec 2026.
// Public: no sign-in (web/middleware.ts). Limits per address and per day, like Report an issue.
// Saves the email only. The team approves people by hand (PED_ALLOWED_EMAILS in Vercel).
// Rules and storage: api/_lib/pilot_store.mjs (joinWaitlist).
import { createHash } from 'node:crypto';
import { joinWaitlist, countUp, Bad, WAITLIST_PER_HOUR, WAITLIST_PER_DAY } from './_lib/pilot_store.mjs';

function send(res, code, obj) {
  res.statusCode = code;
  res.setHeader('content-type', 'application/json; charset=utf-8');
  res.setHeader('cache-control', 'no-store');
  res.end(JSON.stringify(obj));
}

async function readBody(req) {
  if (req.body && typeof req.body === 'object' && !Buffer.isBuffer(req.body)) return req.body;
  if (typeof req.body === 'string') return JSON.parse(req.body || '{}');
  let raw = '';
  for await (const c of req) { raw += c; if (raw.length > 2000) throw new Bad('Too long.'); }
  return JSON.parse(raw || '{}');
}

export default async function handler(req, res) {
  if (req.method !== 'POST') return send(res, 405, { error: 'Use POST.' });
  let b;
  try { b = await readBody(req); } catch { return send(res, 400, { error: 'Something went wrong. Try again.' }); }
  const ip = String(req.headers['x-forwarded-for'] || req.socket?.remoteAddress || '').split(',')[0].trim();
  // The address is kept only as a one-way hash, for an hour, to stop floods.
  const who = 'waitlist:who:' + createHash('sha256').update('ped-waitlist:' + ip).digest('hex').slice(0, 16);
  const day = 'waitlist:day:' + new Date().toISOString().slice(0, 10);
  try {
    if (await countUp(who, 3600) > WAITLIST_PER_HOUR) return send(res, 429, { error: 'Too many tries from here. Try again in an hour.' });
    if (await countUp(day, 2 * 86400) > WAITLIST_PER_DAY) return send(res, 429, { error: 'Too many tries today. Try again tomorrow.' });
    await joinWaitlist(b.email);
    return send(res, 200, { ok: true });
  } catch (e) {
    if (e instanceof Bad) return send(res, 400, { error: e.message });
    console.error('waitlist', e.message);
    return send(res, 503, { error: 'Something went wrong. Try again.' });
  }
}
