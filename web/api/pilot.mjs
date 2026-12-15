// Pilot: star ratings and photos on work pages (14 Dec 2026). Rules and storage:
// api/_lib/pilot_store.mjs. Only signed-in, invited people reach this
// (web/middleware.ts, pilotGate); this file reads the same cookie to learn who.
//
//   GET  /api/pilot?a=me                     the account page
//   POST /api/pilot?a=name    {name, anon}   set the public name
//   POST /api/pilot?a=delete-account
//   GET  /api/pilot?a=work&job=J             average stars, your stars, photos
//   POST /api/pilot?a=rate&job=J  {n, text}  1-5 stars and an optional remark; 0 takes both back
//   POST /api/pilot?a=photo&job=J            body: the JPEG itself
//   POST /api/pilot?a=flag        {id}       hide a live photo until reviewed
//   POST /api/pilot?a=delete-photo {id}      your own (trusted editors: any)
//   GET  /api/pilot?a=queue                  trusted editors: comments and photos waiting
//   POST /api/pilot?a=review   {id, ok}      trusted editors: approve or remove a photo
//   POST /api/pilot?a=review   {key, ok}     trusted editors: approve or reject a comment
import { unsign, cookie, invited } from './_lib/session.mjs';
import * as S from './_lib/pilot_store.mjs';

function send(res, code, obj) {
  res.statusCode = code;
  res.setHeader('content-type', 'application/json; charset=utf-8');
  res.setHeader('cache-control', 'no-store');
  res.end(JSON.stringify(obj));
}

async function rawBody(req, limit) {
  if (Buffer.isBuffer(req.body)) return req.body;
  if (typeof req.body === 'string') return Buffer.from(req.body);
  const chunks = []; let n = 0;
  for await (const c of req) { n += c.length; if (n > limit) throw new S.Bad('The photo is too large.'); chunks.push(c); }
  return Buffer.concat(chunks);
}

async function jsonBody(req) {
  if (req.body && typeof req.body === 'object' && !Buffer.isBuffer(req.body)) return req.body;
  const b = await rawBody(req, 4000);
  return JSON.parse(b.toString('utf8') || '{}');
}

async function whoIs(req) {
  const secret = process.env.PED_SESSION_SECRET;
  if (!secret) return null;
  const headers = new Headers({ cookie: String(req.headers.cookie || '') });
  const who = await unsign(secret, 'session', cookie({ headers }, 'ped_session'));
  return who && invited(process.env.PED_ALLOWED_EMAILS, who.email) ? who.email : null;
}

export default async function handler(req, res) {
  const email = await whoIs(req);
  if (!email) return send(res, 401, { error: 'signin' });
  const trusted = invited(process.env.PED_TRUSTED_EMAILS, email);
  const url = new URL(req.url, 'https://x');
  const a = url.searchParams.get('a') || '';
  const job = url.searchParams.get('job') || '';
  const post = req.method === 'POST';
  const needJob = () => { if (!S.JOB_RE.test(job)) throw new S.Bad('Unknown work.'); };
  try {
    if (a === 'me' && !post) return send(res, 200, await S.me(email, trusted));
    if (a === 'work' && !post) { needJob(); return send(res, 200, await S.workSummary(job, email)); }
    if (a === 'queue' && !post) {
      if (!trusted) return send(res, 403, { error: 'Only trusted editors review.' });
      return send(res, 200, { items: await S.queue(email) });
    }
    if (!post) return send(res, 405, { error: 'Use POST.' });
    if (a === 'photo') {
      needJob();
      const photo = await S.addPhoto(email, job, await rawBody(req, S.MAX_PHOTO_BYTES), trusted);
      return send(res, 200, { photo, ...(await S.workSummary(job, email)) });
    }
    const b = await jsonBody(req);
    if (a === 'rate') { needJob(); await S.rate(email, job, b.n, b.text, trusted); return send(res, 200, await S.workSummary(job, email)); }
    if (a === 'name') { await S.setName(email, b.name, b.anon); return send(res, 200, await S.me(email, trusted)); }
    if (a === 'flag') { await S.flag(email, String(b.id || '')); return send(res, 200, { ok: true }); }
    if (a === 'delete-photo') { await S.deletePhoto(email, String(b.id || ''), trusted); return send(res, 200, { ok: true }); }
    if (a === 'review') {
      if (!trusted) return send(res, 403, { error: 'Only trusted editors review.' });
      if (b.key) await S.reviewComment(email, String(b.key), !!b.ok);
      else await S.review(email, String(b.id || ''), !!b.ok);
      return send(res, 200, { items: await S.queue(email) });
    }
    if (a === 'delete-account') { await S.deleteAccount(email); return send(res, 200, { ok: true }); }
    return send(res, 404, { error: 'Unknown action.' });
  } catch (e) {
    if (e instanceof S.Bad || e instanceof SyntaxError) return send(res, 400, { error: e.message });
    console.error('pilot', a, e.message);
    return send(res, 500, { error: 'Something went wrong. Try again.' });
  }
}
