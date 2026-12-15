// Pilot: star ratings and photos on work pages (14 Dec 2026, Mridhula).
// Only signed-in people on the invite list use it (web/middleware.ts, pilotGate).
//
// Where things are kept:
//   ratings, names, photo records, review list, history -> Upstash Redis (the
//     database the Ask page and the connector call log already use), "pilot:" keys
//   photo files -> Vercel Blob (PEDBLOB_* settings, see blobAuth), under pilot/<job>/
//
// Trusted editors (PED_TRUSTED_EMAILS, same format as the invite list): their
// photos go live at once, and they review everyone else's (the Wikipedia model,
// draft GitHub issue, 14 Dec 2026). Everyone else's photos wait for review.
//
// Keys:
//   pilot:user:<email>       JSON {name, anon}
//   pilot:rate:<job>         HASH email -> stars (1-5)
//   pilot:myrate:<email>     HASH job -> stars
//   pilot:remark:<job>       HASH email -> JSON {text, at}: "What did you notice?"
//   pilot:photo:<id>         JSON photo record
//   pilot:jobphotos:<job>    LIST photo ids
//   pilot:myphotos:<email>   LIST photo ids
//   pilot:queue              LIST photo ids waiting for review (new or flagged)
//   pilot:log                LIST JSON history rows, newest first, last 10,000
//   pilot:up:<email>:<day>   uploads today (expires)

const URL_ = () => process.env.UPSTASH_REDIS_REST_URL || process.env.KV_REST_API_URL;
const TOKEN = () => process.env.UPSTASH_REDIS_REST_TOKEN || process.env.KV_REST_API_TOKEN;

export const MAX_PHOTO_BYTES = 3 * 1024 * 1024;
export const UPLOADS_PER_DAY = 20;
const LOG_KEEP = 10000;

// ---------- the database ----------

// In-memory stand-in when no Upstash keys are set (tests, this Mac). Only the
// commands used below.
const mem = new Map();
function memCmd(op, k, ...a) {
  const get = (type) => { if (!mem.has(k)) mem.set(k, type === 'hash' ? new Map() : []); return mem.get(k); };
  switch (op) {
    case 'GET': return mem.has(k) ? mem.get(k) : null;
    case 'SET': mem.set(k, a[0]); return 'OK';
    case 'DEL': return mem.delete(k) ? 1 : 0;
    case 'INCR': { const n = (+mem.get(k) || 0) + 1; mem.set(k, String(n)); return n; }
    case 'EXPIRE': return 1;
    case 'HSET': get('hash').set(a[0], String(a[1])); return 1;
    case 'HGET': return mem.has(k) && mem.get(k).has(a[0]) ? mem.get(k).get(a[0]) : null;
    case 'HDEL': return mem.has(k) && mem.get(k).delete(a[0]) ? 1 : 0;
    case 'HGETALL': return mem.has(k) ? [...mem.get(k)].flat() : [];
    case 'LPUSH': get('list').unshift(...a.slice().reverse()); return mem.get(k).length;
    case 'LRANGE': { const l = mem.get(k) || []; const e = +a[1] < 0 ? l.length + +a[1] + 1 : +a[1] + 1; return l.slice(+a[0], e); }
    case 'LREM': { const l = mem.get(k) || []; const n = l.length; mem.set(k, l.filter((x) => x !== a[1])); return n - mem.get(k).length; }
    case 'LTRIM': { const l = mem.get(k) || []; mem.set(k, l.slice(+a[0], +a[1] + 1)); return 'OK'; }
    default: throw new Error('memCmd ' + op);
  }
}
export const _resetMemory = () => mem.clear();

async function db(...cmd) {
  if (!URL_() || !TOKEN()) return memCmd(...cmd.map(String));
  const r = await fetch(URL_(), { method: 'POST', headers: { authorization: `Bearer ${TOKEN()}` }, body: JSON.stringify(cmd) });
  if (!r.ok) throw new Error(`store ${r.status}`);
  return (await r.json()).result;
}
const getJSON = async (k) => { const v = await db('GET', k); return v ? JSON.parse(v) : null; };
const setJSON = (k, v) => db('SET', k, JSON.stringify(v));
const hash = (arr) => { const o = {}; for (let i = 0; i < (arr || []).length; i += 2) o[arr[i]] = arr[i + 1]; return o; };

async function log(row) {
  await db('LPUSH', 'pilot:log', JSON.stringify({ at: new Date().toISOString(), ...row }));
  await db('LTRIM', 'pilot:log', 0, LOG_KEEP - 1);
}

// ---------- people ----------

export const JOB_RE = /^[0-9A-Za-z_~-]{3,40}$/;

// The public name: first name and last initial ("Mridhula R."). Never the email.
export function publicName(user) {
  if (!user || user.anon || !user.name) return 'A member';
  const parts = String(user.name).trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return 'A member';
  const first = parts[0].slice(0, 30);
  return parts.length > 1 ? `${first} ${parts[parts.length - 1][0].toUpperCase()}.` : first;
}

export async function getUser(email) {
  return (await getJSON(`pilot:user:${email}`)) || { name: '', anon: false };
}

export async function setName(email, name, anon) {
  const clean = String(name || '').replace(/<[^>]*>/g, '').replace(/[<>"]/g, '').replace(/\s+/g, ' ').trim().slice(0, 60);
  const user = { name: clean, anon: !!anon };
  await setJSON(`pilot:user:${email}`, user);
  await log({ email, act: 'name' });
  return user;
}

// ---------- ratings and remarks (the 28 Nov 2026 review box) ----------

export const MAX_REMARK = 500;

// Phone numbers and emails are masked before a remark is saved.
export function cleanRemark(t) {
  return String(t || '').replace(/\s+/g, ' ').trim().slice(0, MAX_REMARK)
    .replace(/[\w.+-]+@[\w-]+(\.[\w-]+)+/g, '[email]')
    .replace(/(\+?\d[\d\s-]{8,}\d)/g, (m) => (m.replace(/\D/g, '').length >= 10 ? '[phone]' : m));
}

export async function workSummary(job, email) {
  const all = hash(await db('HGETALL', `pilot:rate:${job}`));
  const notes = hash(await db('HGETALL', `pilot:remark:${job}`));
  const vals = Object.values(all).map(Number).filter((n) => n >= 1 && n <= 5);
  const avg = vals.length ? Math.round((vals.reduce((a, b) => a + b, 0) / vals.length) * 10) / 10 : null;
  const reviews = await Promise.all(Object.entries(all).map(async ([who, n]) => {
    let note = {}; try { note = JSON.parse(notes[who] || '{}'); } catch { /* keep empty */ }
    return { by: publicName(await getUser(who)), n: +n, text: note.text || '', at: note.at || '', mine: who === email };
  }));
  reviews.sort((a, b) => (b.mine - a.mine) || String(b.at).localeCompare(String(a.at)));
  const mineNote = reviews.find((x) => x.mine);
  return { job, avg, count: vals.length, mine: +all[email] || 0, mineText: mineNote ? mineNote.text : '',
    reviews, photos: await jobPhotos(job, email) };
}

export async function rate(email, job, n, text) {
  n = Math.round(+n);
  if (!(n >= 0 && n <= 5)) throw new Bad('Stars must be 1 to 5.');
  const remark = cleanRemark(text);
  if (n === 0) {
    await db('HDEL', `pilot:rate:${job}`, email);
    await db('HDEL', `pilot:myrate:${email}`, job);
    await db('HDEL', `pilot:remark:${job}`, email);
  } else {
    await db('HSET', `pilot:rate:${job}`, email, n);
    await db('HSET', `pilot:myrate:${email}`, job, n);
    if (remark) await db('HSET', `pilot:remark:${job}`, email, JSON.stringify({ text: remark, at: new Date().toISOString() }));
    else await db('HDEL', `pilot:remark:${job}`, email);
  }
  await log({ email, act: n ? 'rate' : 'unrate', job, n, remark: !!remark });
}

// ---------- photos ----------

export class Bad extends Error {}

// The live site's Blob store was connected with the prefix PEDBLOB (14 Dec 2026),
// so Vercel names its settings PEDBLOB_STORE_ID and PEDBLOB_READ_WRITE_TOKEN.
// The library looks only for BLOB_..., so pass them in.
function blobAuth() {
  const o = {};
  const id = process.env.PEDBLOB_STORE_ID, token = process.env.PEDBLOB_READ_WRITE_TOKEN;
  if (id) o.storeId = id;
  if (token) o.token = token;
  return o;
}

async function blobApi() {
  return globalThis.__pilotBlob || (await import('@vercel/blob'));
}

const isJpeg = (b) => b.length > 3 && b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff;

// The browser shrinks the photo and saves it again as a JPEG before upload,
// which drops its hidden details (camera, time and the place it was taken).
export async function addPhoto(email, job, bytes, trusted) {
  if (!bytes || !bytes.length) throw new Bad('No photo received.');
  if (bytes.length > MAX_PHOTO_BYTES) throw new Bad('The photo is too large.');
  if (!isJpeg(bytes)) throw new Bad('Only photos (JPEG) can be added.');
  const day = new Date().toISOString().slice(0, 10);
  const n = await db('INCR', `pilot:up:${email}:${day}`);
  if (n === 1) await db('EXPIRE', `pilot:up:${email}:${day}`, 2 * 86400);
  if (n > UPLOADS_PER_DAY) throw new Bad(`You can add ${UPLOADS_PER_DAY} photos a day.`);
  const id = Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
  const { put } = await blobApi();
  const blob = await put(`pilot/${job}/${id}.jpg`, bytes, { access: 'public', contentType: 'image/jpeg', addRandomSuffix: true, ...blobAuth() });
  const photo = { id, job, email, url: blob.url, status: trusted ? 'live' : 'pending', at: new Date().toISOString() };
  await setJSON(`pilot:photo:${id}`, photo);
  await db('LPUSH', `pilot:jobphotos:${job}`, id);
  await db('LPUSH', `pilot:myphotos:${email}`, id);
  if (!trusted) await db('LPUSH', 'pilot:queue', id);
  await log({ email, act: 'photo', job, id, status: photo.status });
  return view(photo, email);
}

// What a page may see of a photo. The uploader's email is never sent.
async function view(p, email) {
  return { id: p.id, job: p.job, url: p.status === 'removed' ? '' : p.url, status: p.status, at: p.at, by: publicName(await getUser(p.email)), mine: p.email === email };
}

async function photos(ids) {
  return (await Promise.all((ids || []).map((id) => getJSON(`pilot:photo:${id}`)))).filter(Boolean);
}

// Live photos for everyone; your own waiting or flagged ones for you only.
export async function jobPhotos(job, email) {
  const all = await photos(await db('LRANGE', `pilot:jobphotos:${job}`, 0, 199));
  return Promise.all(all.filter((p) => p.status === 'live' || (p.email === email && p.status !== 'removed')).map((p) => view(p, email)));
}

export async function flag(email, id) {
  const p = await getJSON(`pilot:photo:${id}`);
  if (!p || p.status !== 'live') throw new Bad('That photo is not showing.');
  p.status = 'flagged';
  await setJSON(`pilot:photo:${id}`, p);
  await db('LREM', 'pilot:queue', 0, id);
  await db('LPUSH', 'pilot:queue', id);
  await log({ email, act: 'flag', job: p.job, id });
}

export async function queue(email) {
  const ids = await db('LRANGE', 'pilot:queue', 0, 199);
  return Promise.all((await photos(ids)).filter((p) => p.status === 'pending' || p.status === 'flagged').map((p) => view(p, email)));
}

async function removeFile(p) {
  try { const { del } = await blobApi(); await del(p.url, blobAuth()); } catch (e) { console.error('blob del', e.message); }
}

// A trusted editor approves (live) or removes a waiting or flagged photo.
export async function review(email, id, ok) {
  const p = await getJSON(`pilot:photo:${id}`);
  if (!p || p.status === 'removed') throw new Bad('That photo is gone.');
  if (ok) p.status = 'live';
  else { await removeFile(p); p.status = 'removed'; p.url = ''; }
  await setJSON(`pilot:photo:${id}`, p);
  await db('LREM', 'pilot:queue', 0, id);
  await log({ email, act: ok ? 'approve' : 'remove', job: p.job, id });
}

// Your own photo, or any photo for a trusted editor.
export async function deletePhoto(email, id, trusted) {
  const p = await getJSON(`pilot:photo:${id}`);
  if (!p) throw new Bad('That photo is gone.');
  if (p.email !== email && !trusted) throw new Bad('You can delete only your own photos.');
  if (p.status !== 'removed') await removeFile(p);
  p.status = 'removed'; p.url = '';
  await setJSON(`pilot:photo:${id}`, p);
  await db('LREM', 'pilot:queue', 0, id);
  await log({ email, act: 'delete', job: p.job, id });
}

// ---------- the account page ----------

export async function me(email, trusted) {
  const user = await getUser(email);
  const ratings = await Promise.all(Object.entries(hash(await db('HGETALL', `pilot:myrate:${email}`))).map(async ([job, n]) => {
    let note = {}; try { note = JSON.parse((await db('HGET', `pilot:remark:${job}`, email)) || '{}'); } catch { /* none */ }
    return { job, n: +n, text: note.text || '' };
  }));
  const mine = await photos(await db('LRANGE', `pilot:myphotos:${email}`, 0, 199));
  return {
    email, name: user.name, anon: user.anon, shown_as: publicName(user), trusted,
    ratings, photos: await Promise.all(mine.filter((p) => p.status !== 'removed').map((p) => view(p, email))),
  };
}

// Removes the person's name, ratings and photos, and their email from the history.
export async function deleteAccount(email) {
  const ratings = hash(await db('HGETALL', `pilot:myrate:${email}`));
  for (const job of Object.keys(ratings)) { await db('HDEL', `pilot:rate:${job}`, email); await db('HDEL', `pilot:remark:${job}`, email); }
  await db('DEL', `pilot:myrate:${email}`);
  for (const p of await photos(await db('LRANGE', `pilot:myphotos:${email}`, 0, 9999))) {
    if (p.status !== 'removed') await removeFile(p);
    await setJSON(`pilot:photo:${p.id}`, { ...p, email: '', url: '', status: 'removed' });
    await db('LREM', 'pilot:queue', 0, p.id);
  }
  await db('DEL', `pilot:myphotos:${email}`);
  await db('DEL', `pilot:user:${email}`);
  const rows = await db('LRANGE', 'pilot:log', 0, LOG_KEEP - 1);
  const kept = (rows || []).filter((r) => { try { return JSON.parse(r).email !== email; } catch { return true; } });
  await db('DEL', 'pilot:log');
  if (kept.length) await db('LPUSH', 'pilot:log', ...kept.slice().reverse());
  await log({ email: '', act: 'account deleted' });
}

// ---------- "Report an issue" on the work page (14 Dec 2026) ----------
// Open to everyone (no sign-in), so it has limits like the Ask page. Replaces the
// Tally form on the work page. Saved as a list the team reads:
//   report:issues           LIST JSON {at, job, kind, text, page}, newest first, last 10,000
//   report:who:<hash>       reports from one address this hour (expires)
//   report:day:<date>       reports today (expires)

export const REPORT_KINDS = ['number', 'place', 'contractor', 'document', 'other'];
export const REPORTS_PER_HOUR = 10;
export const REPORTS_PER_DAY = 300;

export async function countUp(key, ttl) {
  const n = await db('INCR', key);
  if (n === 1) await db('EXPIRE', key, ttl);
  return n;
}

// Every report carries the sender's email, so the team can reply (Mridhula, 16 Dec 2026).
export const REPORT_EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export async function saveReport({ job, kind, text, page, email }) {
  job = String(job || '');
  email = String(email || '').trim().toLowerCase();
  if (email.length > 200 || !REPORT_EMAIL_RE.test(email)) throw new Bad('Enter your email address.');
  if (job && !JOB_RE.test(job)) throw new Bad('Unknown work.');   // no job: a report about another page
  if (!REPORT_KINDS.includes(kind)) throw new Bad('Choose what is wrong.');
  const t = cleanRemark(text).slice(0, MAX_REMARK);
  if (t.length < 5) throw new Bad('Tell us a little more.');
  const row = { at: new Date().toISOString(), job, kind, text: t, email, page: String(page || '').slice(0, 200) };
  await db('LPUSH', 'report:issues', JSON.stringify(row));
  await db('LTRIM', 'report:issues', 0, LOG_KEEP - 1);
  return row;
}

// Waitlist (16 Dec 2026): people who are not invited leave an email. The team approves
// them by hand (adds them to PED_ALLOWED_EMAILS in Vercel). One row per email.
export const WAITLIST_PER_HOUR = 10;
export const WAITLIST_PER_DAY = 500;

export async function joinWaitlist(email) {
  email = String(email || '').trim().toLowerCase();
  if (email.length > 200 || !REPORT_EMAIL_RE.test(email)) throw new Bad('Enter your email address.');
  if (await db('HGET', 'waitlist:emails', email)) return { email, already: true };
  await db('HSET', 'waitlist:emails', email, new Date().toISOString());
  return { email, already: false };
}

export async function waitlist() {
  const h = hash(await db('HGETALL', 'waitlist:emails'));
  return Object.entries(h).map(([email, at]) => ({ email, at })).sort((a, b) => a.at.localeCompare(b.at));
}

export async function reports(n = 50) {
  return (await db('LRANGE', 'report:issues', 0, n - 1)).map((r) => JSON.parse(r));
}

