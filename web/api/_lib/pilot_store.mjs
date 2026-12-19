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
//   pilot:rateat:<job>       HASH email -> ISO time the stars were last saved (from 16 Dec 2026;
//                            older ratings have none)
//   pilot:remark:<job>       HASH email -> JSON {text, at, status, check}: "What did you notice?"
//                            status pending | live | rejected (none = live: saved before 16 Dec 2026)
//   pilot:rqueue             LIST "<job>\t<email>": comments waiting for review
//   pilot:photo:<id>         JSON photo record
//   pilot:jobphotos:<job>    LIST photo ids
//   pilot:myphotos:<email>   LIST photo ids
//   pilot:queue              LIST photo ids waiting for review (new or flagged)
//   pilot:log                LIST JSON history rows, newest first, last 10,000
//   pilot:up:<email>:<day>   uploads today (expires)

import { checkRemark } from './remark_check.mjs';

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

// Moderation (Mridhula, 16 Dec 2026):
// - A comment waits for a trusted editor. Its stars wait with it: stars with a comment are
//   counted once the comment is approved. Stars with no comment count at once.
// - A rejected comment takes its stars with it. The writer sees "Not approved".
// - A trusted editor's own comment shows at once, like their photos.
// - A work shows its average only once MIN_RATINGS people's stars count.
export const MIN_RATINGS = 3;
const RQ = 'pilot:rqueue';
const rqKey = (job, email) => `${job}\t${email}`;
const note = (v) => { try { const x = JSON.parse(v || 'null'); return x && { ...x, status: x.status || 'live' }; } catch { return null; } };
const counts = (x) => !x || x.status === 'live';   // no comment, or an approved one

export async function workSummary(job, email) {
  const all = hash(await db('HGETALL', `pilot:rate:${job}`));
  const notes = hash(await db('HGETALL', `pilot:remark:${job}`));
  const ats = hash(await db('HGETALL', `pilot:rateat:${job}`));
  const rows = Object.entries(all).map(([who, n]) => ({ who, n: +n, x: note(notes[who]), at: ats[who] || '' })).filter((r) => r.n >= 1 && r.n <= 5);
  const counted = rows.filter((r) => counts(r.x));
  const count = counted.length;
  const avg = count >= MIN_RATINGS ? Math.round((counted.reduce((a, r) => a + r.n, 0) / count) * 10) / 10 : null;
  // Below MIN_RATINGS no one else's stars show; your own always do, with its review state.
  const shown = rows.filter((r) => r.who === email || (count >= MIN_RATINGS && counts(r.x)));
  const reviews = await Promise.all(shown.map(async (r) => ({
    by: publicName(await getUser(r.who)), n: r.n, text: r.x ? r.x.text : '', at: r.at || (r.x ? r.x.at : ''),
    mine: r.who === email, state: r.x ? r.x.status : '',
  })));
  reviews.sort((a, b) => (b.mine - a.mine) || String(b.at).localeCompare(String(a.at)));
  const own = rows.find((r) => r.who === email);
  return { job, avg, count, need: MIN_RATINGS, mine: own ? own.n : 0, mineText: own && own.x ? own.x.text : '',
    mineState: own && own.x ? own.x.status : '', reviews, photos: await jobPhotos(job, email) };
}

export async function rate(email, job, n, text, trusted = false, check = checkRemark) {
  n = Math.round(+n);
  if (!(n >= 0 && n <= 5)) throw new Bad('Stars must be 1 to 5.');
  const remark = cleanRemark(text);
  let status = '';
  if (n === 0) {
    await db('HDEL', `pilot:rate:${job}`, email);
    await db('HDEL', `pilot:myrate:${email}`, job);
    await db('HDEL', `pilot:rateat:${job}`, email);
    await db('HDEL', `pilot:remark:${job}`, email);
    await db('LREM', RQ, 0, rqKey(job, email));
  } else {
    await db('HSET', `pilot:rate:${job}`, email, n);
    await db('HSET', `pilot:myrate:${email}`, job, n);
    await db('HSET', `pilot:rateat:${job}`, email, new Date().toISOString());
    const prev = note(await db('HGET', `pilot:remark:${job}`, email));
    if (!remark) {
      await db('HDEL', `pilot:remark:${job}`, email);
      await db('LREM', RQ, 0, rqKey(job, email));
    } else if (prev && prev.text === remark && prev.status !== 'rejected') {
      status = prev.status;                          // same words: keeps its review state
    } else {
      status = trusted ? 'live' : 'pending';
      const x = { text: remark, at: new Date().toISOString(), status, check: trusted ? null : await check(remark) };
      await db('HSET', `pilot:remark:${job}`, email, JSON.stringify(x));
      await db('LREM', RQ, 0, rqKey(job, email));
      if (!trusted) await db('LPUSH', RQ, rqKey(job, email));
    }
  }
  await log({ email, act: n ? 'rate' : 'unrate', job, n, remark: !!remark, ...(status ? { status } : {}) });
}

// A trusted editor approves or rejects a waiting comment. key = "<job>\t<email>".
export async function reviewComment(editor, key, ok) {
  const [job, email] = String(key).split('\t');
  const x = job && email ? note(await db('HGET', `pilot:remark:${job}`, email)) : null;
  await db('LREM', RQ, 0, String(key));
  if (!x || x.status !== 'pending') throw new Bad('That comment is no longer waiting.');
  x.status = ok ? 'live' : 'rejected';
  x.reviewed_at = new Date().toISOString();
  await db('HSET', `pilot:remark:${job}`, email, JSON.stringify(x));
  await log({ email: editor, act: ok ? 'approve-comment' : 'reject-comment', job, of: email });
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

// The moderator queue: waiting comments and photos, oldest first. Trusted editors only,
// so it carries the writer's email beside their public name.
export async function queue(email) {
  const ps = (await photos(await db('LRANGE', 'pilot:queue', 0, 199))).filter((p) => p.status === 'pending' || p.status === 'flagged');
  const items = await Promise.all(ps.map(async (p) => ({ type: 'photo', ...(await view(p, email)), email: p.email })));
  for (const key of await db('LRANGE', RQ, 0, 199)) {
    const [job, who] = String(key).split('\t');
    const x = note(await db('HGET', `pilot:remark:${job}`, who));
    if (!x || x.status !== 'pending') continue;
    items.push({ type: 'comment', key, job, email: who, by: publicName(await getUser(who)),
      n: +(await db('HGET', `pilot:rate:${job}`, who)) || 0, text: x.text, at: x.at, check: x.check || null });
  }
  return items.sort((a, b) => String(a.at).localeCompare(String(b.at)));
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
    const x = note(await db('HGET', `pilot:remark:${job}`, email));
    const at = (await db('HGET', `pilot:rateat:${job}`, email)) || (x ? x.at : '') || '';
    return { job, n: +n, text: x ? x.text : '', state: x ? x.status : '', at };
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
  for (const job of Object.keys(ratings)) {
    await db('HDEL', `pilot:rate:${job}`, email); await db('HDEL', `pilot:rateat:${job}`, email); await db('HDEL', `pilot:remark:${job}`, email); await db('LREM', RQ, 0, rqKey(job, email));
  }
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

// Gmail only (Mridhula, 19 Dec 2026): the pilot signs people in with Google. A domain one
// or two letters from gmail.com (gmali.com, gamil.com, gmail.con, gmailcom) gets
// "Did you mean …@gmail.com?"; any other domain (yahoo, hotmail, a work address) is refused.
const GMAIL_OK = ['gmail.com', 'googlemail.com'];
// Real services a letter or two from gmail.com: never "corrected" to Gmail.
const NOT_GMAIL_TYPO = ['mail.com', 'email.com', 'ymail.com', 'gmx.com', 'hmail.com', 'kmail.com'];

function typoDistance(a, b) {   // letters added, dropped, changed or swapped
  const d = [];
  for (let i = 0; i <= a.length; i++) { d[i] = [i]; }
  for (let j = 0; j <= b.length; j++) d[0][j] = j;
  for (let i = 1; i <= a.length; i++) {
    for (let j = 1; j <= b.length; j++) {
      const c = a[i - 1] === b[j - 1] ? 0 : 1;
      d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + c);
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) d[i][j] = Math.min(d[i][j], d[i - 2][j - 2] + 1);
    }
  }
  return d[a.length][b.length];
}

export function checkWaitlistEmail(email) {
  email = String(email || '').trim().toLowerCase();
  // Only one @ with text both sides here; "ravi@gmail" or "ravi@gmailcom" still get the Gmail hint.
  if (email.length > 200 || !/^[^\s@]+@[^\s@]+$/.test(email)) throw new Bad('Enter your email address.');
  const at = email.lastIndexOf('@'), name = email.slice(0, at), dom = email.slice(at + 1);
  if (GMAIL_OK.includes(dom)) return email;
  const first = dom.split('.')[0];
  const typo = !NOT_GMAIL_TYPO.includes(dom) &&
    (typoDistance(dom, 'gmail.com') <= 2 || typoDistance(first, 'gmail') <= 1 || first === 'gmail');
  if (typo) throw new Bad('Check your email. Did you mean ' + name + '@gmail.com?');
  throw new Bad('Please use a Gmail address. The pilot works with Gmail accounts only.');
}

export async function joinWaitlist(email) {
  email = checkWaitlistEmail(email);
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

