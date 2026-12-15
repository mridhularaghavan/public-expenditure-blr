// POST /api/report  { job, kind, text, page, email }   "Report an issue", on every page (job only on work pages).
// Public: no sign-in (web/middleware.ts). Limits per address and per day, like the
// Ask page. The sender's email is required and saved, to reply (16 Dec 2026).
// Phones and emails typed in the text are masked. No name, no address kept.
// Rules and storage: api/_lib/pilot_store.mjs (saveReport).
import { createHash } from 'node:crypto';
import { saveReport, countUp, Bad, REPORTS_PER_HOUR, REPORTS_PER_DAY } from './_lib/pilot_store.mjs';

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
  for await (const c of req) { raw += c; if (raw.length > 6000) throw new Bad('Too long.'); }
  return JSON.parse(raw || '{}');
}

export default async function handler(req, res) {
  if (req.method !== 'POST') return send(res, 405, { error: 'Use POST.' });
  let b;
  try { b = await readBody(req); } catch { return send(res, 400, { error: 'Something went wrong. Try again.' }); }
  const ip = String(req.headers['x-forwarded-for'] || req.socket?.remoteAddress || '').split(',')[0].trim();
  // The address is kept only as a one-way hash, for an hour, to stop floods.
  const who = 'report:who:' + createHash('sha256').update('ped-report:' + ip).digest('hex').slice(0, 16);
  const day = 'report:day:' + new Date().toISOString().slice(0, 10);
  try {
    if (await countUp(who, 3600) > REPORTS_PER_HOUR) return send(res, 429, { error: 'Too many reports from here. Try again in an hour.' });
    if (await countUp(day, 2 * 86400) > REPORTS_PER_DAY) return send(res, 429, { error: 'We have too many reports today. Try again tomorrow.' });
    await saveReport({ job: b.job, kind: b.kind, text: b.text, page: b.page, email: b.email });
    return send(res, 200, { ok: true });
  } catch (e) {
    if (e instanceof Bad) return send(res, 400, { error: e.message });
    console.error('report', e.message);
    return send(res, 503, { error: 'Your report could not be saved. Try again.' });
  }
}
