// PED connector (MCP): the tools and the data they read.
// Used by the web connector (web/api/mcp.mjs, behind sign-in) and the
// local test version (mcp/server.mjs).
//
// Reads the team data files (web/data/latest/, the same files the site
// serves behind sign-in). Ward money is the site's: each work's paid amount
// is shared out to 2025 wards by the share of its old ward's area in each
// (ped/allocation.py, 11 Dec 2026). 06_work_wards.attributed_rs holds each
// ward's share and 14_allocation.csv holds every rupee's bucket. This file
// only adds those numbers up; it never decides where money goes.
// Old wards come from 15_ward_crosswalk.csv (ped/crosswalk.py), the same
// crosswalk the money uses, 10 m rule included. The rule is applied there
// only: this file reads its result (excluded_reason, allocation_weight) and
// never re-applies it.
// Contractors come from 18_contractors.csv and 19_contractor_works.csv
// (ped/contractors.py): grouped by contractor number. This file never groups
// or merges contractor names itself.

import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const HERE = path.dirname(fileURLToPath(import.meta.url));
// web/data/latest/, found from this file (web/api/_lib/) or, on Vercel, from
// the function's working folder (vercel.json includeFiles).
export const DATA_DIR = process.env.PED_MCP_DATA ||
  [path.join(HERE, '..', '..', 'data', 'latest'), path.join(process.cwd(), 'data', 'latest')]
    .find((d) => existsSync(path.join(d, '05_works.csv'))) ||
  path.join(HERE, '..', '..', 'data', 'latest');

export const STATUS = {
  finished: 'Completed',
  guarantee: 'Completed, repair period running',
  paid: 'Paid, completion not recorded',
};
const CORPS = ['Central', 'East', 'North', 'South', 'West'];

// ---------- CSV ----------

export function parseCsv(text) {
  const rows = [];
  let row = [], field = '', q = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (q) {
      if (c === '"') {
        if (text[i + 1] === '"') { field += '"'; i++; } else q = false;
      } else field += c;
    } else if (c === '"') q = true;
    else if (c === ',') { row.push(field); field = ''; }
    else if (c === '\n') { row.push(field); rows.push(row); row = []; field = ''; }
    else if (c !== '\r') field += c;
  }
  if (field || row.length) { row.push(field); rows.push(row); }
  const [head, ...body] = rows;
  return body.filter((r) => r.length > 1).map((r) => Object.fromEntries(head.map((h, j) => [h, r[j] ?? ''])));
}

const read = (name) => parseCsv(readFileSync(path.join(DATA_DIR, name), 'utf8'));

// ---------- load once ----------

let DB = null;
export function load() {
  if (DB) return DB;
  const wards = read('02_wards.csv');
  const works = read('05_works.csv');
  const links = read('06_work_wards.csv');
  const alloc = read('14_allocation.csv');
  const bills = read('08_bills.csv');
  const acs = read('01_acs.csv');
  const crosswalk = read('15_ward_crosswalk.csv');
  const work = new Map(works.map((w) => [w.work_key, { ...w, paid: Math.round(+w.paid_rs || 0) }]));
  const ward = new Map(wards.map((w) => [w.ward_key, w]));
  // ward_key -> [work with this ward's share]: every work the ward lists (06_work_wards)
  const inWard = new Map();
  const workWards = new Map();   // work_key -> its 06_work_wards rows
  for (const l of links) {
    if (!workWards.has(l.work_key)) workWards.set(l.work_key, []);
    workWards.get(l.work_key).push(l);
    const w = work.get(l.work_key);
    if (!w) continue;
    if (!inWard.has(l.ward_key)) inWard.set(l.ward_key, []);
    inWard.get(l.ward_key).push({ ...w, ward_key: l.ward_key, share: Math.round(+l.attributed_rs || 0),
      pct_of_old_ward: +l.pct_of_old_ward_in_this_ward, primary: l.primary_ward_attribution === 'yes', old_ward: l.hist_ward_id });
  }
  // Every rupee's bucket (14_allocation): ward, city_wide_office or unallocated.
  const bucket = { ward: 0, city_wide_office: 0, unallocated: 0 };
  const cityRs = new Map(), unallocRs = new Map();
  for (const r of alloc) {
    const rs = Math.round(+r.allocated_rs || 0);
    bucket[r.bucket] += rs;
    if (r.bucket === 'city_wide_office') cityRs.set(r.work_key, (cityRs.get(r.work_key) || 0) + rs);
    if (r.bucket === 'unallocated') unallocRs.set(r.work_key, (unallocRs.get(r.work_key) || 0) + rs);
  }
  // First and last payment date of each work (08_bills), for work_record.
  const billDates = new Map();
  for (const b of bills) {
    if (!b.rtgs_date) continue;
    const d = billDates.get(b.work_key);
    if (!d) billDates.set(b.work_key, [b.rtgs_date, b.rtgs_date]);
    else { if (b.rtgs_date < d[0]) d[0] = b.rtgs_date; if (b.rtgs_date > d[1]) d[1] = b.rtgs_date; }
  }
  const paidOn = bills.map((b) => b.rtgs_date).filter(Boolean).sort();
  const billsFrom = paidOn[0], billsTo = paidOn.at(-1);
  // Older wards (198, 225, 243 maps): one entry per old ward, with every piece of the
  // crosswalk (15_ward_crosswalk): today's ward, area share, width, excluded or not, weight.
  const old = new Map();
  let narrowM = null;
  for (const x of crosswalk) {
    const k = x.hist_ward_id;
    if (!old.has(k)) old.set(k, { id: k, scheme: x.hist_boundary_version, number: +x.hist_ward_no, name: x.hist_ward_name,
      version: x.mapping_version, parts: [], outside_pct: 0 });
    const o = old.get(k);
    if (x.current_ward_id === 'OUTSIDE_369') { o.outside_pct = +x.allocation_weight * 100; continue; }
    o.parts.push({ ward_key: x.current_ward_id, area_pct: +x.hist_overlap_pct, ward_pct: +x.current_overlap_pct, weight: +x.allocation_weight,
      width_m: x.mean_width_m === '' ? null : +x.mean_width_m, excluded: x.excluded_reason });
    const m = /^under_(\d+(?:\.\d+)?)m_wide$/.exec(x.excluded_reason);
    if (m) narrowM = +m[1];
  }
  // Bills booked to a city-wide office (e.g. "CE Road Infra"): never shared out to wards.
  const cityWide = [...work.values()].filter((w) => cityRs.has(w.work_key));
  const unallocated = [...work.values()].filter((w) => unallocRs.has(w.work_key)).map((w) => ({ ...w, share: unallocRs.get(w.work_key) }));
  DB = { wards, ward, work, inWard, workWards, bucket, cityWide, unallocated, billsFrom, billsTo, billDates, acs, old: [...old.values()], oldById: old, narrowM };
  return DB;
}

// ---------- awarded tenders and budget promises (loaded when first asked, 15 Dec 2026) ----------

// Awarded tenders: 12_upcoming_tenders.csv, the same file as the site's Upcoming tab.
// One row per tender and ward it is placed in (inferred), or one corporation row
// when it can't be placed. Budget promises: web/data/promises.json, written by
// ped/build/build_promises.py with data/site/promises.json. Each promise keeps the
// tenders the title match found; here we only say which of them are awarded tenders.
export const PROMISES_FILE = process.env.PED_MCP_PROMISES || path.join(DATA_DIR, '..', 'promises.json');
const CORP_KEYS = { central: 'Central', east: 'East', north: 'North', south: 'South', west: 'West', bbmp: 'BBMP (before the split)' };
let PLANS = null;
export function loadPlans() {
  if (PLANS) return PLANS;
  const tender = new Map();   // tender number -> tender, with the wards it is placed in
  for (const r of read('12_upcoming_tenders.csv')) {
    if (!tender.has(r.tender_number)) {
      tender.set(r.tender_number, {
        number: r.tender_number, title: r.title, sectors: r.sectors.split(/\s*\|\s*/).filter(Boolean),
        issuer: r.issuer, corp: CORP_KEYS[r.issuer_corporation] || r.issuer_corporation,
        published: r.published_date || null, awarded: r.awarded_date || null, contractor: r.contractor || null,
        value_rs: r.value_rs ? Math.round(+r.value_rs) : null,
        time_allowed: r.completion_text || null, time_allowed_days: r.completion_days ? +r.completion_days : null,
        repair_period_days: r.dlp_days ? +r.dlp_days : null, link: r.kppp_url || null,
        review: r.review_status, wards: [], why_not_placed: r.why_not_placed || null, promises: [],
      });
    }
    if (r.place_level === 'ward' && r.ward_key) tender.get(r.tender_number).wards.push(r.ward_key);
  }
  const P = JSON.parse(readFileSync(PROMISES_FILE, 'utf8'));
  const promises = [];
  for (const [k, list] of Object.entries(P.corporations)) {
    for (const p of list) {
      const x = { ...p, corp: CORP_KEYS[k] || k };
      promises.push(x);
      for (const t of p.tenders) tender.get(t.number)?.promises.push(x);
    }
  }
  const awardedOn = [...tender.values()].map((t) => t.awarded).filter(Boolean).sort();
  PLANS = { tender, promises, source: P.source, awardedFrom: awardedOn[0], awardedTo: awardedOn.at(-1) };
  return PLANS;
}

// ---------- documents (loaded only when work_record is first called) ----------

// The documents we read: 07_work_timeline rows a model or a person read from a
// BBMP document (the same rows as the site's work timeline). Tender rows are
// left out: the tender link is given on its own, with its method.
const READ_DOCS = new Set(['Work Order', 'Agreement', 'Completion Certificate', 'Road History', 'Administrative Sanction', 'Estimate']);
let DOCS = null;
export function loadDocs() {
  if (DOCS) return DOCS;
  const read_ = new Map();   // work_key -> timeline rows read from a document
  for (const r of read('07_work_timeline.csv')) {
    if (!READ_DOCS.has(r.source_document)) continue;
    if (r.ai_extracted !== 'yes' && r.method !== 'read by a person') continue;
    if (!read_.has(r.work_key)) read_.set(r.work_key, []);
    read_.get(r.work_key).push(r);
  }
  // Every file listed with the bills (10_documents), placeholders left out.
  // Contractor identity papers are not in this file (ped/privacy.py).
  const listed = new Map();   // work_key -> Set of file links
  for (const part of ['10_documents_part01.csv', '10_documents_part02.csv', '10_documents_part03.csv']) {
    if (!existsSync(path.join(DATA_DIR, part))) continue;
    for (const d of read(part)) {
      if (d.looks_empty === 'yes' || !d.url) continue;
      if (!listed.has(d.work_key)) listed.set(d.work_key, new Set());
      listed.get(d.work_key).add(d.url);
    }
  }
  DOCS = { read: read_, listed };
  return DOCS;
}

// ---------- helpers ----------

// Every answer links to the public site, which shows the same data.
export const SITE = 'https://public-expenditure-blr.vercel.app';
// A ward's page: /<corporation>/<ward-name>, the same rule as ped/wards.py ward_path.
const slug = (s) => String(s || '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
const wardLink = (w) => `${SITE}/${w.ward_key.split('-')[0]}/${slug(w.ward_name)}`;
const workLink = (w) => `${SITE}/work.html#${encodeURIComponent(w.work_key.replace('~', '_'))}`;

const crore = (rs) => `₹${(rs / 1e7).toFixed(2)} crore`;
const money = (rs) => ({ rs, text: crore(rs) });

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const day = (iso) => { const [y, m, d] = String(iso).split('-'); return `${+d} ${MONTHS[+m - 1]} ${y}`; };

// "1 work", "2 works".
export const nWorks = (n) => `${n} ${n === 1 ? 'work' : 'works'}`;

// A tender link is derived, never a fact: say how it was made and how sure it is.
// The method in 05_works names document slots (WO-7 ...); say the document instead.
const DOC = { 'WO-4': 'bill of quantities', 'WO-6': 'agreement', 'WO-7': 'work order', 'WO-9': 'tender notification' };
const CONF = { high: 'High', medium: 'Medium', low: 'Low' };

export function tenderMethod(raw) {
  const [found, check = ''] = String(raw).split(/;\s*/);
  const slot = found.match(/WO-\d+/)?.[0];
  const doc = DOC[slot] || 'work papers';
  const what = /indent/.test(found) ? 'Tender indent number' : 'Tender number';
  const where = /^text layer/.test(found) ? `found in the ${doc}'s text` : `printed on the ${doc}`;
  const how = check
    .replace(/^no KPPP bidder data$/, 'KPPP lists no winner to check against')
    .replace(/\bsigner\b/, 'the contractor who signed')
    .replace(/\bcontractor\b(?! who)/, 'the contractor')
    .replace(/\bbill\b/, 'the bill description');
  return how ? `${what} ${where}; ${how}` : `${what} ${where}`;
}

// One spelling for a KPPP tender number: "BBMP/2022-23/OW/WORK_INDENT52439",
// with "/CALL-2" for a re-call. The text as printed is kept beside it.
export function tenderNumber(raw) {
  return String(raw).trim()
    .replace(/WORK_INDENT\s*-?\s*(\d+)/i, 'WORK_INDENT$1')
    .replace(/^(\w+)\/(\d{4})[\s-]+(\d{2})\//, '$1/$2-$3/')
    .replace(/\/\s*call\s*-?\s*(\d+)/i, '/CALL-$1')
    .replace(/^(.*?WORK_INDENT\d+(?:\/CALL-\d+)?)\s+\S.*$/, '$1');
}

export function tenderLink(w) {
  if (!w.tender_number) {
    return null;
  }
  const confidence = CONF[w.tender_link_confidence] || 'Not stated';
  const raw = w.tender_number.split(/\s*\|\s*/).filter(Boolean);
  const numbers = raw.map(tenderNumber);
  const t = numbers.length > 1 ? { numbers } : { number: numbers[0] };
  if (numbers.some((n, i) => n !== raw[i])) t.as_printed = raw.length > 1 ? raw : raw[0];
  if (numbers.some((n) => /^WORK_INDENT/.test(n))) t.number_note = 'Printed without the department part (BBMP/year/office). The indent number alone can match tenders of other offices or years.';
  let method = tenderMethod(w.tender_link_method || '');
  // Work-order (WO-7) reads: High = the work order prints this job number;
  // Medium = no matching job number was found on it (checked 10 Dec 2026
  // against out/wo_register/tender_links_wo7.csv, 191 High and 48 Medium).
  if (/^WO-7 work order, printed tender number, vision$/.test(w.tender_link_method || '')) {
    if (confidence === 'High') method += '; the job number printed on the work order matches this work';
    if (confidence === 'Medium') method += '; no matching job number was found on the work order';
  }
  Object.assign(t, { method, confidence });
  const notes = [];
  if (numbers.length > 1) notes.push(`${numbers.length} tender numbers are linked. The papers read do not show which one this work came from; treat each as possible.`);
  if (confidence === 'Low') notes.push('Possible link only. The KPPP winner or title differs from this work\'s record.');
  if (notes.length) t.note = notes.join(' ');
  return t;
}

// A repair period runs after completion. An end date on or before the
// completion date cannot be right, so it is not shown.
export function repairEnd(w) {
  const end = w.dlp_end_date || null;
  if (end && w.completion_date && end <= w.completion_date) {
    return { repair_period_ends: null, repair_period_note: 'Date in record looks wrong: it is not after the completion date.' };
  }
  if (end && !w.completion_date) {
    return { repair_period_ends: null, repair_period_note: 'Not shown: no completion is recorded, and a repair period runs only after completion.' };
  }
  return { repair_period_ends: end };
}

export const NO_TENDER = 'No tender linked yet. This does not mean the work skipped tendering.';

function about(db) {
  return {
    source: `Source: BBMP bill payments, ${day(db.billsFrom)} to ${day(db.billsTo)}, as on the PED site: ${SITE}`,
    rule: 'Ward figures are estimates. Most bills name an old ward. Old wards don\'t line up with today\'s wards, so we split each work\'s money by area. Primary: money from old wards that lie mostly in this ward. Additional: money from old wards that lie mostly in other wards. This does not show where a single work was done. Bills paid by city-wide offices are not split between wards.',
  };
}

// Works and rupees by sector. "amount" picks the rupees: a ward's or corporation's share, or the full paid amount.
function bySector(works, amount = (w) => w.paid) {
  const out = {};
  for (const w of works) {
    const s = (out[w.sector] ||= { works: 0, paid: 0, status: {} });
    s.works += 1;
    s.paid += amount(w);
    const label = STATUS[w.status] || w.status;
    s.status[label] = (s.status[label] || 0) + 1;
  }
  const sectors = Object.fromEntries(
    Object.entries(out)
      .sort((a, b) => b[1].paid - a[1].paid)
      .map(([k, v]) => [k, { works: v.works, paid: money(v.paid), status: v.status }]),
  );
  const total = works.reduce((t, w) => t + amount(w), 0);
  return { works: works.length, paid: money(total), sectors };
}

function wardInfo(w) {
  return {
    ward: w.ward_name, number: +w.ward_no, corporation: w.corporation,
    assembly_constituency: `${w.ac_no} - ${w.ac_name}`, zone: w.zone, area_km2: +w.area_km2,
    link: wardLink(w),
  };
}

const norm = (s) => String(s || '').toLowerCase().replace(/\bward\b/g, '').replace(/[^a-z0-9\u0c80-\u0cff]+/g, ' ').trim();

// Near spelling: the consonants in order, vowels and doubled letters dropped.
// "Nagarabhavi" = "Nagarbhavi", "Govindaraja Nagar" = "Govindraj Nagar".
// A different consonant is a different place ("Kundalahalli" is not
// "Kundanahalli"), as in CONTEXT.md's place-name rule.
export function skeleton(s) {
  return String(s || '').toLowerCase()
    .replace(/\bward\b/g, '')
    .replace(/[aeiou]/g, '')
    .replace(/[\u0c82\u0c83\u0cbe-\u0ccd\u0cd5\u0cd6]/g, '')   // Kannada vowel signs, anusvara, virama
    .replace(/[^a-z0-9\u0c80-\u0cff]/g, '')
    .replace(/(.)\1+/g, '$1');
}

// Rank names against a query: exact, then contains, then near spelling.
function byName(items, names, query) {
  const q = norm(query), qs = skeleton(query);
  if (!q) return [];
  const tiers = [
    (n) => norm(n) === q,
    (n) => norm(n).includes(q),
    (n) => qs.length >= 3 && skeleton(n) === qs,
    (n) => qs.length >= 5 && skeleton(n).includes(qs),
  ];
  for (const test of tiers) {
    const hit = items.filter((it) => names(it).some((n) => n && test(n)));
    if (hit.length) return hit;
  }
  return [];
}

export function matchWards(query) {
  const db = load();
  const q = norm(query);
  if (!q) return [];
  const key = String(query).trim().toLowerCase();
  if (db.ward.has(key)) return [db.ward.get(key)];
  if (/^\d+$/.test(q)) return db.wards.filter((w) => +w.ward_no === +q);   // "72": ward 72 in each corporation
  const m = q.match(/^(central|east|north|south|west)\s+(\d+)$/) || q.match(/^(\d+)\s+(central|east|north|south|west)$/);
  if (m) {
    const [corp, no] = /^\d/.test(m[1]) ? [m[2], m[1]] : [m[1], m[2]];
    const w = db.ward.get(`${corp}-${+no}`);
    return w ? [w] : [];
  }
  return byName(db.wards, (w) => [w.ward_name, w.ward_name_kn], query);
}

function matchConstituencies(query) {
  const db = load();
  const n = norm(query).match(/^(?:ac|constituency|assembly constituency)\s*(\d+)$/);
  if (n) return db.acs.filter((a) => +a.ac_no === +n[1]);
  return byName(db.acs, (a) => [a.ac_name, a.ac_name_kn], norm(query).replace(/\b(ac|constituency)\b/g, ''));
}

function matchOldWards(query) {
  return byName(load().old, (o) => [o.name], query);
}

const SCHEMES = { 198: '198-ward map', 225: '225-ward map', 243: '243-ward map' };

function shortWard(w) {
  return { ward: w.ward_name, number: +w.ward_no, corporation: w.corporation };
}

function constituencyInfo(a) {
  const db = load();
  return {
    constituency: `${a.ac_no} - ${a.ac_name}`, corporation: a.corporation,
    wards: a.ward_keys.split('|').map((k) => db.ward.get(k.trim())).filter(Boolean).map(shortWard),
  };
}

function oldWardInfo(o) {
  const db = load();
  return {
    old_ward: o.name, number: o.number, map: SCHEMES[o.scheme] || `${o.scheme}-ward map`,
    now_in: o.parts
      .filter((p) => p.weight > 0 && p.area_pct >= 1)
      .sort((a, b) => b.area_pct - a.area_pct)
      .map((p) => ({ ...shortWard(db.ward.get(p.ward_key)), share_of_old_ward_pct: round1(p.area_pct) })),
    narrow_overlap_rule: narrowRule(o),
  };
}

const round1 = (x) => Math.round(x * 10) / 10;
const ruleName = () => (load().narrowM == null ? 'The narrow-overlap rule' : `The ${load().narrowM} m rule`);

// What the narrow-overlap rule (ped/crosswalk.py, MIN_WIDTH_M) did to one old ward, read from
// the crosswalk. A piece it excluded has weight 0; its area share went to the other pieces.
// "base" = the old ward's money that goes to wards, to say how much each excluded piece moved.
function narrowRule(o, base = null) {
  const db = load();
  const out = o.parts.filter((p) => p.excluded);
  const r = {
    crosswalk: o.version,
    applied: true,
    width_limit_m: db.narrowM,
    pieces_checked: o.parts.length,
    pieces_excluded: out.length,
    excluded: out.map((p) => ({ ...shortWard(db.ward.get(p.ward_key)), area_share_pct: round1(p.area_pct),
      mean_width_m: p.width_m == null ? null : round1(p.width_m),
      ...(base == null ? {} : { money_moved_away: money(Math.round((base * p.area_pct) / 100)) }) })),
  };
  if (base != null) r.money_moved = money(r.excluded.reduce((t, x) => t + x.money_moved_away.rs, 0));
  return r;
}

// One work: which 2025 wards its money is attributed to, and what the narrow-overlap rule changed.
// One work's full record, and what we read from its documents.
function workRecord(db, docs, w) {
  const status = STATUS[w.status] || w.status;
  const dates = db.billDates.get(w.work_key);
  const byFile = new Map();
  for (const r of docs.read.get(w.work_key) || []) {
    const k = r.source_url || `none:${r.source_document}`;
    if (!byFile.has(k)) byFile.set(k, { document: r.source_document, link: r.source_url || null, what_we_read: [] });
    byFile.get(k).what_we_read.push({
      fact: r.label,
      date: r.date ? day(r.date) : null,
      ...(r.value_rs ? { amount: money(Math.round(+r.value_rs)) } : {}),
      ...(r.note ? { note: r.note } : {}),
      how_read: r.method,
      check: r.auto_check || 'none',
      status: r.review_status,
    });
  }
  // A fact read with no file recorded joins the one file of that document we read, if there is one.
  const groups = [...byFile.values()];
  for (const d of groups.filter((g) => !g.link)) {
    const same = groups.filter((g) => g.link && g.document === d.document);
    if (same.length === 1) { same[0].what_we_read.push(...d.what_we_read); d.merged = true; }
  }
  const read_ = groups.filter((d) => !d.merged).map((d) => d.link ? d
    : { ...d, link_note: 'The file this was read from is not recorded.' });
  const readLinks = new Set(read_.map((d) => d.link).filter(Boolean));
  const other = [...(docs.listed.get(w.work_key) || [])].filter((u) => !readLinks.has(u)).length;
  const tender = tenderLink(w);
  const contractor = w.contractor || null;
  return {
    summary: `Job ${w.job_number}: ${status}. Paid ${crore(w.paid)}${contractor ? ` to ${contractor}` : ''}. ${read_.length} ${read_.length === 1 ? 'document' : 'documents'} read.`,
    job: w.job_number, title: w.title, sector: w.sector, status,
    contractor: contractor || 'Not named on the bills',
    ...(w.contractor_name_cut_in_source === 'yes' ? { contractor_note: 'The payment records cut this name.' } : {}),
    paid: money(w.paid),
    bills: { paid: +w.bills_paid || 0, not_yet_paid: +w.bills_unpaid || 0,
      ...(dates ? { first_paid: day(dates[0]), last_paid: day(dates[1]) } : {}) },
    completion_date: w.completion_date ? day(w.completion_date) : null,
    ...(() => { const r = repairEnd(w); return { ...r, repair_period_ends: r.repair_period_ends ? day(r.repair_period_ends) : null }; })(),
    ...(tender ? { tender } : { tender: null, tender_note: NO_TENDER }),
    ...(w.key_warning ? { warning: w.key_warning } : {}),
    documents_read: read_,
    documents_note: 'Links open the file we read, on BBMP\'s accounts server. If one does not open, that server may be down. Status says whether a model read it, a rule checked it, or a person reviewed it.',
    other_files_listed: other,
    other_files_note: `${other} other ${other === 1 ? 'file is' : 'files are'} listed with this work's bills and not read by us. Contractor identity papers are never listed.`,
    link: workLink(w),
  };
}

function workWardsInfo(db, w) {
  const rows = db.workWards.get(w.work_key) || [];
  const head = { job: w.job_number, title: w.title, sector: w.sector, paid_in_full: money(w.paid), link: workLink(w) };
  if (!rows.length) {
    const why = db.cityWide.some((x) => x.work_key === w.work_key)
      ? 'its bills were paid by a city-wide office, so its money is not split between wards'
      : 'its old ward has no usable 2025 ward';
    return { ...head, summary: `Work ${w.job_number}: no ward gets its money, because ${why}. ${ruleName()} does not apply.`,
      wards: [], narrow_overlap_rule: { applied: false, reason: why } };
  }
  const o = db.oldById.get(rows[0].hist_ward_id);
  const weight = new Map(o.parts.map((p) => [p.ward_key, p]));
  const attributed = rows.reduce((t, l) => t + Math.round(+l.attributed_rs || 0), 0);
  const kept = rows.reduce((t, l) => t + (weight.get(l.ward_key)?.weight || 0), 0);
  const rule = narrowRule(o, kept ? attributed / kept : 0);
  const wards = rows
    .map((l) => ({ ...shortWard(db.ward.get(l.ward_key)), share_of_old_ward_area_pct: round1(weight.get(l.ward_key).area_pct),
      money_share_pct: round1(weight.get(l.ward_key).weight * 100), attributed: money(Math.round(+l.attributed_rs || 0)) }))
    .sort((a, b) => b.attributed.rs - a.attributed.rs);
  const map = SCHEMES[o.scheme] || `${o.scheme}-ward map`;
  const n = rule.pieces_checked;
  const did = rule.pieces_excluded
    ? `It excluded ${rule.pieces_excluded} of ${n} overlaps (${rule.excluded.map((x) => `${x.ward}, ${x.mean_width_m} m wide`).join('; ')}). ` +
      `${rule.money_moved.text} of this work's money moved from ${rule.pieces_excluded === 1 ? 'it' : 'them'} to the other wards, in proportion to their area.`
    : `No overlap is under ${db.narrowM} m wide, so it changed nothing.`;
  return {
    ...head,
    summary: `Work ${w.job_number} (old ward ${o.name}, ${map}): its money is split between ${wards.length} wards by area. ` +
      `${ruleName()} was applied to all ${n} overlaps. ${did}`,
    old_ward: { name: o.name, number: o.number, map },
    wards,
    narrow_overlap_rule: rule,
  };
}

function lev(a, b) {
  const d = Array.from({ length: a.length + 1 }, (_, i) => [i]);
  for (let j = 1; j <= b.length; j++) d[0][j] = j;
  for (let i = 1; i <= a.length; i++) {
    for (let j = 1; j <= b.length; j++) {
      d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    }
  }
  return d[a.length][b.length];
}

// Close names to suggest when nothing matches (by the consonant outline).
function suggestions(query) {
  const db = load();
  const qs = skeleton(query);
  if (qs.length < 3) return [];
  const names = new Set([...db.wards.map((w) => w.ward_name), ...db.acs.map((a) => a.ac_name), ...db.old.map((o) => o.name)]);
  return [...names]
    .map((n) => [n, lev(qs, skeleton(n))])
    .filter(([, d]) => d <= Math.max(1, Math.floor(qs.length / 4)))
    .sort((a, b) => a[1] - b[1])
    .slice(0, 5)
    .map(([n]) => n);
}

// Everything a place name can mean: today's wards, constituencies, older wards.
const EMPTY = 'Give a ward name, a locality, an assembly constituency or a ward number such as "North 2".';
const SHORT = 'Give at least 3 letters of a name, or a ward number such as "North 2".';
// A name search needs 3 letters; ward keys, numbers, "North 2" and "AC 166" are exempt.
const tooShort = (query) => {
  const q = norm(query);
  if (/\d/.test(q) || load().ward.has(String(query).trim().toLowerCase())) return false;
  return q.replace(/\s/g, '').length < 3;
};

export function findPlace(query) {
  if (!norm(query)) return { error: EMPTY };
  if (tooShort(query)) return { error: SHORT };
  const wards = matchWards(query);
  const constituencies = matchConstituencies(query);
  const oldWards = wards.length ? [] : matchOldWards(query);
  const out = { wards: wards.slice(0, 15).map(wardInfo) };
  if (wards.length > 15) out.more_wards = wards.length - 15;
  if (constituencies.length) out.constituencies = constituencies.slice(0, 10).map(constituencyInfo);
  if (constituencies.length > 10) out.more_constituencies = constituencies.length - 10;
  if (oldWards.length) out.older_wards = oldWards.slice(0, 6).map(oldWardInfo);
  if (wards.length > 1 && /^\d+$/.test(norm(query))) {
    out.note = `Each city corporation has its own ward ${+norm(query)}. Ask which corporation the person means.`;
  }
  if (!wards.length) {
    const what = [];
    if (constituencies.length) what.push(`assembly constituency ${constituencies.map((a) => `${a.ac_no} - ${a.ac_name}`).join(', ')}`);
    if (oldWards.length) what.push('a ward on an older ward map');
    if (what.length) {
      out.note = `"${query}" is not a ward name on the 2025 map (369 wards). It matches ${what.join(' and ')}. Its 2025 wards are listed; ask which ward the person means, or answer ward by ward.`;
    } else {
      const s = suggestions(query);
      out.note = `"${query}" matches no 2025 ward, assembly constituency or older ward name.` + (s.length ? ` Did you mean: ${s.join(', ')}?` : ' Ask for a nearby ward or locality name.');
    }
  }
  return out;
}

function matchZones(query) {
  const q = norm(query);
  const zones = [...new Set(load().wards.map((w) => w.zone).filter(Boolean))];
  return zones.filter((z) => norm(z) === q || norm(z).includes(q));
}

function zoneInfo(z) {
  return { zone: z, wards: load().wards.filter((w) => w.zone === z).map(shortWard) };
}

function oneWard(query) {
  if (!norm(query)) return { error: EMPTY };
  if (tooShort(query)) return { error: SHORT };
  const found = matchWards(query);
  if (found.length === 1) {
    // "Yelahanka" is part of one ward name, and also a constituency and a zone.
    // Answer directly only for a full ward name, a ward number or a ward key.
    const exact = norm(found[0].ward_name) === norm(query) || norm(found[0].ward_name_kn) === norm(query) || /\d/.test(norm(query));
    const acs = exact ? [] : matchConstituencies(query);
    const zones = exact ? [] : matchZones(query);
    if (acs.length || zones.length) {
      return {
        error: `"${query}" can mean a ward, an assembly constituency or a zone. Ask which one the person means.`,
        choices: [wardInfo(found[0])],
        ...(acs.length ? { constituencies: acs.slice(0, 10).map(constituencyInfo) } : {}),
        ...(zones.length ? { zones: zones.map(zoneInfo) } : {}),
      };
    }
    return { ward: found[0] };
  }
  if (found.length > 1) return { error: `"${query}" matches ${found.length} wards. Ask which one.`, choices: found.slice(0, 10).map(wardInfo) };
  const place = findPlace(query);
  return { error: place.note, constituencies: place.constituencies, older_wards: place.older_wards };
}

function oneCorp(query) {
  const q = norm(query);
  const c = CORPS.find((x) => q === x.toLowerCase() || q.split(' ').includes(x.toLowerCase()));
  return c ? { corp: c } : { error: `No corporation matches "${query}". Use one of: ${CORPS.join(', ')}.` };
}

function wardSpend(db, w) {
  const ws = (db.inWard.get(w.ward_key) || []).slice().sort((x, y) => y.share - x.share);
  const p = ws.filter((x) => x.primary).reduce((t, x) => t + x.share, 0);
  const a = ws.filter((x) => !x.primary).reduce((t, x) => t + x.share, 0);
  const pct = p + a ? Math.round((100 * p) / (p + a)) : 0;
  return {
    ...wardInfo(w),
    former_wards: formerWards(db, w.ward_key),
    primary_ward_attribution: money(p),
    additional_estimated_expenditure: money(a),
    combined_estimated_expenditure: money(p + a),
    percent_primary_by_value: pct,
    works_associated: bySector(ws, (x) => x.share),
    largest_shares: ws.slice(0, 10).map((x) => ({ job: x.job_number, title: x.title, sector: x.sector,
      this_wards_share: money(x.share), paid_in_full: money(x.paid), pct_of_old_ward_here: x.pct_of_old_ward,
      old_ward: x.old_ward, primary: x.primary, link: workLink(x) })),
  };
}

// One plain line that leads each answer, in the site's words (design A, 11 Dec 2026).
const place = (w) => `${w.ward_name} (${w.corporation} ${+w.ward_no})`;

function wardLine(w, s) {
  const n = s.works_associated.works;
  if (!n) return `No works are recorded for ${place(w)}.`;
  return `${place(w)}: combined estimated expenditure ${s.combined_estimated_expenditure.text} on ${nWorks(n)} associated with this ward. ` +
    `Primary ward attribution ${s.primary_ward_attribution.text} (${s.percent_primary_by_value}% by value); additional estimated expenditure ${s.additional_estimated_expenditure.text}. ` +
    'Both are estimates, split by area. They don\'t show where a single work was done.';
}

// A corporation's works: every work that gives money to one of its wards, with the corporation's share
// (the sum of its wards' shares). A work across two corporations appears in each, with each one's share.
function corpWorks(db, corp) {
  const by = new Map();
  for (const w of db.wards) {
    if (w.corporation !== corp) continue;
    for (const x of db.inWard.get(w.ward_key) || []) {
      const e = by.get(x.work_key) || { ...x, share: 0, wards: [] };
      e.share += x.share;
      e.wards.push(w.ward_name);
      by.set(x.work_key, e);
    }
  }
  return [...by.values()];
}

const wardTotal = (db, key) => (db.inWard.get(key) || []).reduce((t, x) => t + x.share, 0);

// The older wards that make up a 2025 ward, as the live site's ward page lists them
// ("Made up of these older wards", web/fill_ours.py POW): per old map, newest first;
// pieces of 0.1% or more of the old ward, or any piece that gives this ward a work.
const MAP_ORDER = { 225: 0, 243: 1, 198: 2 };
function formerWards(db, key) {
  const works = new Map();
  for (const x of db.inWard.get(key) || []) works.set(x.old_ward, (works.get(x.old_ward) || 0) + 1);
  const rows = [];
  for (const o of db.old) {
    for (const p of o.parts) {
      if (p.ward_key !== key) continue;
      const n = works.get(o.id) || 0;
      if (Math.round(p.area_pct * 10) / 10 >= 0.1 || n) rows.push({ scheme: o.scheme, number: o.number, name: o.name, ward_pct: Math.round(p.ward_pct * 10) / 10, works: n });
    }
  }
  rows.sort((a, b) => (MAP_ORDER[a.scheme] ?? 3) - (MAP_ORDER[b.scheme] ?? 3) || b.ward_pct - a.ward_pct);
  const by = new Map();
  for (const r of rows) { if (!by.has(r.scheme)) by.set(r.scheme, []); by.get(r.scheme).push(r); }
  return [...by.entries()].map(([m, rs]) =>
    `${m}-ward map: ` + rs.map((r) => `${r.number} ${r.name} ${r.ward_pct}%`).join(', ')).join('; ');
}

// ---------- awarded tenders and budget promises: shared pieces ----------

const NOT_CHECKED = 'Not yet checked by a person';
const PROMISE_RULE = 'Each promise was read from the English budget speech by an AI model (Gemini). Its tenders were found by matching titles, also by the model. ' +
  'No tender found means no matching title; the work may sit inside a broader package, or be tendered later. A link is possible, not proven.';
const TENDER_RULE = 'A tender is placed in a ward only when it names a ward number and a place that matches that ward. This is an inference, not a recorded location. ' +
  'Tenders that cannot be placed stay with their corporation; some may be in any of its wards.';

function plansAbout(pl) {
  return {
    source: `Awarded tenders: KPPP via TenderSir, awarded ${day(pl.awardedFrom)} to ${day(pl.awardedTo)}, the same list as the PED site's Upcoming tab. ` +
      `Budget promises: ${pl.source}.`,
    rule: `${TENDER_RULE} ${PROMISE_RULE}`,
  };
}

// Connected to a tender: the check named who tendered it (p.connected, from
// ped/build/build_promises.py), the same test as NUMBERS.md N11l. Close match:
// the check's own words "named work" or "same kind of work" (N11a + N11b).
const CLOSE = new Set(['Tendered: named work', 'Tendered: same kind of work']);
const NO_NUMBER = 'Tender found by the check, number not recorded';
const STRENGTH = { strong: 'Strong', medium: 'Medium', programme: 'Part of a programme' };
function connectedLine(list) {
  const n = list.filter((p) => p.connected).length, close = list.filter((p) => CLOSE.has(p.verdict)).length;
  return `${n} of ${list.length} ${list.length === 1 ? 'promise is' : 'promises are'} connected to a tender of some kind; ` +
    `${close} match the named work or the same kind of work. ${NOT_CHECKED}.`;
}

const promiseBrief = (p) => ({ id: p.id, corporation: p.corp, promise: p.what, tender_check: p.verdict,
  status: p.human_reviewed ? 'Checked by a person' : NOT_CHECKED });

function tenderOut(t, wardName) {
  return {
    tender: t.number, title: t.title, sectors: t.sectors, issued_by: t.issuer,
    awarded: t.awarded, contractor: t.contractor || 'Not named in the record',
    ...(t.value_rs ? { value: money(t.value_rs) } : {}),
    ...(t.time_allowed ? { time_allowed: t.time_allowed } : {}),
    ...(t.repair_period_days ? { repair_period_days: t.repair_period_days } : {}),
    placed_in_wards: t.wards.map(wardName),
    ...(t.wards.length ? { placement: 'inferred' } : { why_not_placed: t.why_not_placed }),
    budget_promises_linked: t.promises.map(promiseBrief),
    link: t.link,
  };
}

function promiseOut(p, pl) {
  return {
    id: p.id, corporation: p.corp, page: p.page, promise: p.what, places: p.places, sector: p.sector, kind: p.kind,
    amount: p.amount_rs == null ? null : money(p.amount_rs), quote: p.quote,
    connected_to_a_tender: p.connected, tender_check: p.verdict, tendered_by: p.tendered_by,
    ...(p.connected && !p.tenders.length ? { tender_note: NO_NUMBER } : {}),
    tenders: p.tenders.map((x) => {
      const a = pl.tender.get(x.number);
      return { tender: x.number, published: x.published, kppp_status_8_nov_2026: x.status,
        match_strength: STRENGTH[x.match_strength] || 'Not stated', on_awarded_list: Boolean(a),
        ...(a ? { awarded: a.awarded, contractor: a.contractor || 'Not named in the record', link: a.link } : {}) };
    }),
    status: p.human_reviewed ? 'Checked by a person' : NOT_CHECKED,
  };
}

const PROMISE_SECTORS = ['roads', 'drains', 'footpaths', 'flyovers_bridges', 'streetlights', 'traffic_mobility', 'lakes', 'parks',
  'playgrounds', 'trees_greening', 'water_supply', 'waste', 'buildings', 'other'];

// ---------- contractors (loaded when first asked, 29 Dec 2026) ----------

// 18_contractors.csv: one row per contractor; 19_contractor_works.csv: one row per
// contractor and work. Written by ped/contractors.py, which owns the grouping rule.
let CONTRACTORS = null;
export function loadContractors() {
  if (CONTRACTORS) return CONTRACTORS;
  const db = load();
  const byId = new Map(read('18_contractors.csv').map((c) => [c.contractor_id, { ...c, jobs: [] }]));
  for (const l of read('19_contractor_works.csv')) {
    const work = db.work.get(l.work_key);
    if (work) byId.get(l.contractor_id)?.jobs.push({ work, main: l.main_contractor === 'yes', paid: Math.round(+l.paid_to_contractor_rs || 0), from: l.number_from });
  }
  CONTRACTORS = byId;
  return CONTRACTORS;
}

const list = (s) => String(s || '').split(' | ').filter(Boolean);
const CONTRACTOR_RULE = 'Contractors are grouped by the six-digit number the bills print before the name, not by spelling. A work counts once, for its main contractor: the one paid the most on it. ' +
  'Amounts are what the bills paid to that contractor, before deductions. Two numbers with the same name are kept apart: they may be one contractor or two.';
const contractorAbout = (db) => ({ source: about(db).source, rule: CONTRACTOR_RULE });

function contractorNotes(c) {
  const out = [];
  const same = list(c.same_name_numbers);
  if (!c.contractor_number) out.push('No contractor number was found on the bills.');
  if (c.name_status === 'may_be_cut') out.push('The payment records may have cut this name.');
  if (same.length) out.push(`The same name is also under number ${same.join(', ')}. It may be the same contractor or a different one.`);
  return out;
}

// By number, or by any spelling we hold.
function matchContractors(query) {
  const all = [...loadContractors().values()];
  const q = String(query || '').trim();
  if (/^\d{1,6}$/.test(q)) return all.filter((c) => c.contractor_number === q.padStart(6, '0'));
  const bare = (n) => String(n || '').replace(/^\s*m\s*\/\s*s\b\.?/i, '').replace(/\./g, ' ');
  return byName(all, (c) => [c.name, ...list(c.other_spellings)].map(bare), bare(q));
}

// ---------- tools ----------

export const TOOLS = [
  {
    name: 'find_ward',
    title: 'Find a ward',
    description: 'Find a place in Bengaluru: a 2025 ward (369 wards) by name, Kannada name or "corporation number" such as "North 2"; an assembly constituency by name or "AC 166" (returns its wards); or a ward name from an older ward map (returns the 2025 wards it overlaps, with the share). Close spellings match. If nothing matches, the note says why.',
    inputSchema: { type: 'object', properties: { query: { type: 'string' } }, required: ['query'] },
    run({ query }) {
      return findPlace(query);
    },
  },
  {
    name: 'ward_spending',
    title: 'Spending in a ward',
    description: 'Estimated spending on public works in one ward: primary ward attribution, additional estimated expenditure and the combined estimate, by sector (roads, drains, water, streetlights, lakes, parks), with the works associated with the ward and each work\'s share. All ward figures are estimates by area share of older wards.',
    inputSchema: { type: 'object', properties: { ward: { type: 'string', description: 'Ward name or "North 2"' } }, required: ['ward'] },
    run({ ward }) {
      const db = load();
      const r = oneWard(ward);
      if (r.error) return r;
      const s = wardSpend(db, r.ward);
      return { summary: wardLine(r.ward, s), ...s, about: about(db) };
    },
  },
  {
    name: 'corporation_works',
    title: 'Works in a corporation',
    description: 'Estimated spending in a city corporation (Central, East, North, South or West): the sum of its wards\' estimated shares, by sector, then the works with the corporation\'s share, largest first. Filter by sector or status. Bills booked to city-wide offices are not in any corporation.',
    inputSchema: {
      type: 'object',
      properties: {
        corporation: { type: 'string' },
        sector: { type: 'string', enum: ['roads', 'drains', 'water', 'streetlights', 'lakes', 'parks'] },
        status: { type: 'string', enum: Object.keys(STATUS), description: 'finished = Completed; guarantee = Completed, repair period running; paid = Paid, completion not recorded' },
        limit: { type: 'integer', default: 25, minimum: 1, maximum: 200 },
        offset: { type: 'integer', default: 0, minimum: 0 },
      },
      required: ['corporation'],
    },
    run({ corporation, sector, status, limit = 25, offset = 0 }) {
      const db = load();
      const c = oneCorp(corporation);
      if (c.error) return c;
      const n = +limit, from = +offset;
      if (!Number.isInteger(n) || n < 1 || n > 200) return { error: `limit must be a whole number from 1 to 200 (got ${JSON.stringify(limit)}).` };
      if (!Number.isInteger(from) || from < 0) return { error: `offset must be a whole number, 0 or more (got ${JSON.stringify(offset)}).` };
      const all = corpWorks(db, c.corp);
      const rows = all.filter((w) => (!sector || w.sector === sector) && (!status || w.status === status));
      rows.sort((a, b) => b.share - a.share);
      const nWards = db.wards.filter((w) => w.corporation === c.corp).length;
      const totals = bySector(rows, (w) => w.share);
      const filter = [sector, status && STATUS[status]].filter(Boolean).join(', ');
      const keep = (w) => (!sector || w.sector === sector) && (!status || w.status === status);
      const city = db.cityWide.filter(keep);
      const cityRs = money(city.reduce((t, x) => t + x.paid, 0));
      const un = db.unallocated.filter(keep);
      const unRs = money(un.reduce((t, x) => t + x.share, 0));
      return {
        summary: `${c.corp} corporation${filter ? ` (${filter})` : ''}: combined estimated expenditure ${totals.paid.text} across its ${nWards} wards, from ${nWorks(totals.works)}. ` +
          `Not in this total: ${cityRs.text} on ${nWorks(city.length)} paid by city-wide offices (such as CE Road Infra), so no ward gets it; ` +
          `and ${unRs.text} with no ward we can use.`,
        corporation: c.corp,
        wards: nWards,
        totals,
        not_in_this_total: {
          billed_to_city_wide_offices: { works: city.length, paid: cityRs, label: 'not shared out to wards' },
          no_usable_ward_location: { works: un.length, amount: unRs },
        },
        works: rows.slice(from, from + n).map((w) => ({
          job: w.job_number, title: w.title, sector: w.sector, status: STATUS[w.status] || w.status,
          contractor: w.contractor, corporations_share: money(w.share), paid_in_full: money(w.paid), wards: w.wards,
          completion_date: w.completion_date || null, ...repairEnd(w),
          link: workLink(w),
          tender: tenderLink(w),
          ...(w.tender_number ? {} : { tender_note: NO_TENDER }),
        })),
        shown: `${Math.max(0, Math.min(rows.length, from + n) - from)} of ${rows.length}, from ${from}`,
        about: about(db),
      };
    },
  },
  {
    name: 'work_wards',
    title: 'Where a work\'s money is attributed',
    description: 'One work by its job number (such as 090-23-000007): the 2025 wards its money is attributed to, each ward\'s area share and amount, and whether the narrow-overlap rule (overlaps under 10 m wide get no money) was applied and what it changed. All ward figures are estimates by area share of the work\'s older ward.',
    inputSchema: { type: 'object', properties: { job: { type: 'string', description: 'Job number, such as 090-23-000007' } }, required: ['job'] },
    run({ job }) {
      const db = load();
      const q = String(job || '').trim();
      if (!q) return { error: 'Give a job number, such as 090-23-000007.' };
      const found = [...db.work.values()].filter((w) => w.job_number === q || w.work_key === q);
      if (!found.length) return { error: `No work with job number "${q}" is on the PED site.` };
      const works = found.map((w) => workWardsInfo(db, w));
      if (works.length === 1) return { ...works[0], about: about(db) };
      return {
        summary: `Job number ${q} is ${works.length} different works. Each is shown separately.`,
        works, about: about(db),
      };
    },
  },
  {
    name: 'work_record',
    title: 'One work in full, with the documents we read',
    description: 'One work by its job number (such as 001-23-000001): title, sector, status, contractor, amount paid, bills, completion and repair-period dates, the tender link with how it was made, and each document we read, with what we read from it, how it was read and checked, and a link to that file. Use work_wards for where its money is attributed.',
    inputSchema: { type: 'object', properties: { job: { type: 'string', description: 'Job number, such as 001-23-000001' } }, required: ['job'] },
    run({ job }) {
      const db = load();
      const q = String(job || '').trim();
      if (!q) return { error: 'Give a job number, such as 001-23-000001.' };
      const found = [...db.work.values()].filter((w) => w.job_number === q || w.work_key === q);
      if (!found.length) return { error: `No work with job number "${q}" is on the PED site.` };
      const docs = loadDocs();
      const works = found.map((w) => workRecord(db, docs, w));
      if (works.length === 1) return { ...works[0], about: about(db) };
      return {
        summary: `Job number ${q} is ${works.length} different works. Each is shown separately.`,
        works, about: about(db),
      };
    },
  },
  {
    name: 'contractors_table',
    title: 'Contractors, by works or amount paid',
    description: 'Contractors ranked by number of works or by amount paid: for the whole city, or for one sector, one status, one ward or one city corporation. Use this for "which contractor has the most works" or "who was paid the most". Each row: rank, name, contractor number, works, amount paid to the contractor, and notes on doubtful names. Returns 25 rows per call: call again with next_offset for more. Use contractor_works for one contractor\'s works.',
    inputSchema: {
      type: 'object',
      properties: {
        sort: { type: 'string', enum: ['works', 'paid'], default: 'works', description: 'works = number of works; paid = amount paid to the contractor' },
        sector: { type: 'string', enum: ['roads', 'drains', 'water', 'streetlights', 'lakes', 'parks'] },
        status: { type: 'string', enum: Object.keys(STATUS), description: 'finished = Completed; guarantee = Completed, repair period running; paid = Paid, completion not recorded' },
        ward: { type: 'string', description: 'Optional: ward name or "North 2". Counts works associated with the ward.' },
        corporation: { type: 'string', description: 'Optional: Central, East, North, South or West' },
        limit: { type: 'integer', default: 25, minimum: 1, maximum: 200 },
        offset: { type: 'integer', default: 0, minimum: 0 },
      },
    },
    run({ sort = 'works', sector, status, ward, corporation, limit = 25, offset = 0 } = {}) {
      const n = +limit, from = +offset;
      if (!Number.isInteger(n) || n < 1 || n > 200) return { error: `limit must be a whole number from 1 to 200 (got ${JSON.stringify(limit)}).` };
      if (!Number.isInteger(from) || from < 0) return { error: `offset must be a whole number, 0 or more (got ${JSON.stringify(offset)}).` };
      if (!['works', 'paid'].includes(sort)) return { error: `sort must be "works" or "paid" (got ${JSON.stringify(sort)}).` };
      const SECTORS = ['roads', 'drains', 'water', 'streetlights', 'lakes', 'parks'];
      if (sector && !SECTORS.includes(sector)) return { error: `sector must be one of: ${SECTORS.join(', ')} (got ${JSON.stringify(sector)}).` };
      if (status && !STATUS[status]) return { error: `status must be one of: ${Object.keys(STATUS).join(', ')} (got ${JSON.stringify(status)}).` };
      if (ward && corporation) return { error: 'Give a ward or a corporation, not both.' };
      const db = load();
      let inPlace = null, where = 'Whole city';
      if (ward) {
        const r = oneWard(ward);
        if (r.error) return r;
        inPlace = new Set((db.inWard.get(r.ward.ward_key) || []).map((w) => w.work_key));
        where = place(r.ward);
      } else if (corporation) {
        const c = oneCorp(corporation);
        if (c.error) return c;
        inPlace = new Set(corpWorks(db, c.corp).map((w) => w.work_key));
        where = `${c.corp} corporation`;
      }
      const keep = (j) => j.main && (!sector || j.work.sector === sector) && (!status || j.work.status === status) && (!inPlace || inPlace.has(j.work.work_key));
      const rows = [];
      for (const c of loadContractors().values()) {
        const jobs = c.jobs.filter(keep);
        if (jobs.length) rows.push({ c, works: jobs.length, paid: jobs.reduce((t, j) => t + j.paid, 0) });
      }
      const other = sort === 'works' ? 'paid' : 'works';
      rows.sort((a, b) => b[sort] - a[sort] || b[other] - a[other] || a.c.contractor_id.localeCompare(b.c.contractor_id));
      rows.forEach((r, i) => { r.rank = i && r[sort] === rows[i - 1][sort] ? rows[i - 1].rank : i + 1; });   // equal values share a rank
      const scope = [where, sector, status && STATUS[status]].filter(Boolean).join(', ');
      const works = rows.reduce((t, r) => t + r.works, 0), paid = rows.reduce((t, r) => t + r.paid, 0);
      const page = rows.slice(from, from + n), next = from + n < rows.length ? from + n : null;
      const first = rows.filter((r) => r.rank === 1);
      const lead = !rows.length ? 'No works match.'
        : `${rows.length} main ${rows.length === 1 ? 'contractor' : 'contractors'} on ${nWorks(works)}. ${sort === 'works' ? 'Most works' : 'Most paid'}: ` +
          (first.length > 3 ? `${first.length} contractors, with ${sort === 'works' ? nWorks(first[0].works) : crore(first[0].paid)} each.`
            : first.map((r) => `${r.c.name}, ${nWorks(r.works)}, paid ${crore(r.paid)}`).join('; ') + '.');
      return {
        summary: `${scope}: ${lead}`,
        sorted_by: sort === 'works' ? 'number of works' : 'amount paid to the contractor',
        contractors: page.map((r) => {
          const notes = contractorNotes(r.c);
          return { rank: r.rank, contractor: r.c.name, contractor_number: r.c.contractor_number || null, works: r.works,
            paid_to_contractor: money(r.paid), ...(notes.length ? { notes } : {}) };
        }),
        shown: `rows ${page.length ? from + 1 : 0} to ${from + page.length} of ${rows.length}`,
        next_offset: next,
        totals: { contractors: rows.length, works, paid_to_these_contractors: money(paid) },
        ...(inPlace ? { place_note: `Amounts are for whole works, not ${ward ? 'the ward' : 'the corporation'}'s share. A work can be associated with more than one ward or corporation. Do not call these amounts spending in ${where}.` } : {}),
        about: contractorAbout(db),
      };
    },
  },
  {
    name: 'contractor_works',
    title: 'One contractor\'s works',
    description: 'One contractor by name or six-digit contractor number (such as 023672): works as main contractor, amount paid, split by sector and status, other spellings, and the list of works with links. If a name matches several contractors, it lists them to choose from.',
    inputSchema: {
      type: 'object',
      properties: {
        contractor: { type: 'string', description: 'Contractor name, or number such as 023672' },
        limit: { type: 'integer', default: 25, minimum: 1, maximum: 200 },
        offset: { type: 'integer', default: 0, minimum: 0 },
      },
      required: ['contractor'],
    },
    run({ contractor, limit = 25, offset = 0 }) {
      const n = +limit, from = +offset;
      if (!Number.isInteger(n) || n < 1 || n > 200) return { error: `limit must be a whole number from 1 to 200 (got ${JSON.stringify(limit)}).` };
      if (!Number.isInteger(from) || from < 0) return { error: `offset must be a whole number, 0 or more (got ${JSON.stringify(offset)}).` };
      const q = String(contractor || '').trim();
      if (!/^\d{1,6}$/.test(q) && norm(q).replace(/ /g, '').length < 3) return { error: 'Give a contractor number, or at least 3 letters of the name.' };
      const db = load();
      const found = matchContractors(q).sort((a, b) => +b.works - +a.works || a.contractor_id.localeCompare(b.contractor_id));
      if (!found.length) return { error: `No main contractor matches "${q}". Consultants and others paid smaller amounts on a work are not listed.` };
      if (found.length > 1) {
        return {
          summary: `"${q}" matches ${found.length} contractors. Ask which one, then call again with its number.`,
          matches: found.slice(0, 25).map((c) => ({ contractor: c.name, contractor_number: c.contractor_number || null, works: +c.works, paid_to_contractor: money(+c.paid_rs) })),
          ...(found.length > 25 ? { not_shown: found.length - 25 } : {}),
          about: contractorAbout(db),
        };
      }
      const c = found[0];
      // An exact name can hide longer ones ("KRISHNAPPA" and "KRISHNAPPA S"): name them, never merge them.
      const near = /^\d+$/.test(q) ? [] : [...loadContractors().values()].filter((x) => x !== c && norm(x.name).includes(norm(q)));
      const main = c.jobs.filter((j) => j.main).sort((a, b) => b.paid - a.paid || a.work.work_key.localeCompare(b.work.work_key));
      const paidOn = new Map(main.map((j) => [j.work.work_key, j.paid]));
      const totals = bySector(main.map((j) => j.work), (w) => paidOn.get(w.work_key));
      const page = main.slice(from, from + n), notes = contractorNotes(c);
      const guessed = main.filter((j) => j.from === 'same_name').length;
      if (guessed) notes.push(`${nWorks(guessed)} matched by name only: the bills there print no number.`);
      return {
        summary: `${c.name}${c.contractor_number ? ` (contractor number ${c.contractor_number})` : ''}: main contractor on ${nWorks(main.length)}, paid ${totals.paid.text}.`,
        contractor: c.name, contractor_number: c.contractor_number || null,
        other_spellings: list(c.other_spellings),
        ...(notes.length ? { notes } : {}),
        ...(near.length ? { similar_names: near.slice(0, 10).map((x) => ({ contractor: x.name, contractor_number: x.contractor_number || null, works: +x.works })) } : {}),
        totals,
        ...(+c.other_works ? { also_paid_on: { works: +c.other_works, paid_to_contractor: money(+c.other_works_paid_rs), label: 'works where another contractor was paid the most; not in the totals' } } : {}),
        works: page.map(({ work: w, paid, from: how }) => ({
          job: w.job_number, title: w.title, sector: w.sector, status: STATUS[w.status] || w.status,
          paid_to_contractor: money(paid), paid_on_work_in_full: money(w.paid),
          completion_date: w.completion_date || null, ...repairEnd(w), link: workLink(w),
          ...(how === 'same_name' ? { note: 'Matched by name only.' } : {}),
        })),
        shown: `${page.length} of ${main.length}, from ${from}`,
        next_offset: from + n < main.length ? from + n : null,
        about: contractorAbout(db),
      };
    },
  },
  {
    name: 'compare_wards',
    title: 'Compare two wards',
    description: 'Compare two wards side by side: combined estimated expenditure, by sector, works associated, and area. Shows a bar chart in the chat where the app supports it.',
    ui: 'ui://ped/compare-wards.html',
    inputSchema: { type: 'object', properties: { ward_a: { type: 'string' }, ward_b: { type: 'string' } }, required: ['ward_a', 'ward_b'] },
    run({ ward_a, ward_b }) {
      const db = load();
      const a = oneWard(ward_a), b = oneWard(ward_b);
      if (a.error) return { ward_a: a };
      if (b.error) return { ward_b: b };
      const same = a.ward.ward_key === b.ward.ward_key;
      const side = (w) => {
        const s = wardSpend(db, w);
        return { ...wardInfo(w), paid: s.combined_estimated_expenditure, works: s.works_associated.works,
          primary_ward_attribution: s.primary_ward_attribution, additional_estimated_expenditure: s.additional_estimated_expenditure,
          by_sector: Object.fromEntries(Object.entries(s.works_associated.sectors).map(([k, v]) => [k, { works: v.works, rs: v.paid.rs, text: v.paid.text }])),
          line: wardLine(w, s) };
      };
      const A = side(a.ward), B = side(b.ward);
      const one = (x, w) => (x.works ? `${place(w)}: combined estimated expenditure ${x.paid.text} on ${nWorks(x.works)}.` : x.line);
      if (same) {
        const warning = `Both names give the same ward, ${place(a.ward)}. Ask which other ward to compare it with.`;
        return { summary: `${warning} ${one(A, a.ward)}`, warning, a: A, b: B, about: about(db) };
      }
      return { summary: `${one(A, a.ward)} ${one(B, b.ward)}`, a: A, b: B, about: about(db) };
    },
  },
  {
    name: 'compare_ward_to_corporation',
    title: 'Compare a ward with a corporation',
    description: 'Set one ward beside a city corporation: the ward\'s combined estimated expenditure and sectors, the corporation\'s, the corporation\'s average per ward, and the ward\'s rank if it is in that corporation. All are estimates by area share.',
    inputSchema: { type: 'object', properties: { ward: { type: 'string' }, corporation: { type: 'string' } }, required: ['ward', 'corporation'] },
    run({ ward, corporation }) {
      const db = load();
      const w = oneWard(ward);
      if (w.error) return w;
      const c = oneCorp(corporation);
      if (c.error) return c;
      const corpWards = db.wards.filter((x) => x.corporation === c.corp);
      const totals = corpWards
        .map((x) => ({ key: x.ward_key, paid: wardTotal(db, x.ward_key) }))
        .sort((p, q) => q.paid - p.paid);
      const corp = bySector(corpWorks(db, c.corp), (x) => x.share);
      const mine = wardSpend(db, w.ward).works_associated;
      const rank = totals.findIndex((t) => t.key === w.ward.ward_key);
      const avg = money(Math.round(corp.paid.rs / corpWards.length));
      return {
        summary: `${place(w.ward)}: combined estimated expenditure ${mine.paid.text} on ${nWorks(mine.works)} associated with the ward. ` +
          `${c.corp} corporation: ${corp.paid.text} across ${corpWards.length} wards, an average of ${avg.text} per ward.` +
          (rank >= 0 ? ` ${w.ward.ward_name} ranks ${rank + 1} of ${corpWards.length} in ${c.corp} by combined estimated expenditure.` : '') +
          ' All are estimates, split by area.',
        ward: { ...wardInfo(w.ward), paid: mine.paid, works: mine.works,
          by_sector: Object.fromEntries(Object.entries(mine.sectors).map(([k, v]) => [k, v.paid.text])) },
        corporation: { name: c.corp, wards: corpWards.length, paid: corp.paid, works: corp.works,
          by_sector: Object.fromEntries(Object.entries(corp.sectors).map(([k, v]) => [k, v.paid.text])),
          average_per_ward: avg,
          wards_with_no_estimated_expenditure: totals.filter((t) => t.paid === 0).length },
        rank_in_corporation: rank >= 0 ? `${rank + 1} of ${corpWards.length} by combined estimated expenditure` : `not in ${c.corp}`,
        about: about(db),
      };
    },
  },
  {
    name: 'all_wards_table',
    title: 'Table of all 369 wards',
    description: 'One row for every 2025 ward (369 wards), or every ward in one corporation: ward name, the former wards that make up the ward (per older ward map, with each one\'s share of this ward\'s area), primary ward attribution (₹), additional estimated expenditure (₹) and corporation. Use this for a table or ranking of many wards; ward_spending gives one ward in detail. Returns 100 rows per call: call again with next_offset until it is null, then join the pages. Totals cover every row, not just the page. All ward figures are estimates by area share of older wards.',
    inputSchema: {
      type: 'object',
      properties: {
        corporation: { type: 'string', description: 'Optional: Central, East, North, South or West. Leave out for all 369 wards.' },
        limit: { type: 'integer', default: 100, minimum: 1, maximum: 369, description: 'Rows per page. Keep calling with next_offset until it is null.' },
        offset: { type: 'integer', default: 0, minimum: 0 },
      },
    },
    run({ corporation, limit = 100, offset = 0 } = {}) {
      const n = +limit, from = +offset;
      if (!Number.isInteger(n) || n < 1 || n > 369) return { error: `limit must be a whole number from 1 to 369 (got ${JSON.stringify(limit)}).` };
      if (!Number.isInteger(from) || from < 0) return { error: `offset must be a whole number, 0 or more (got ${JSON.stringify(offset)}).` };
      const db = load();
      let wards = db.wards;
      if (corporation) {
        const c = oneCorp(corporation);
        if (c.error) return c;
        wards = wards.filter((w) => w.corporation === c.corp);
      }
      wards = wards.slice().sort((a, b) => CORPS.indexOf(a.corporation) - CORPS.indexOf(b.corporation) || +a.ward_no - +b.ward_no);
      let P = 0, A = 0;
      const rows = wards.map((w, i) => {
        const ws = db.inWard.get(w.ward_key) || [];
        const p = ws.filter((x) => x.primary).reduce((t, x) => t + x.share, 0);
        const a = ws.filter((x) => !x.primary).reduce((t, x) => t + x.share, 0);
        P += p; A += a;
        return [w.ward_name, from <= i && i < from + n ? formerWards(db, w.ward_key) : '', p, a, w.corporation];
      });
      const page = rows.slice(from, from + n), next = from + n < rows.length ? from + n : null;
      const scope = corporation ? `${wards.length} wards of ${wards[0]?.corporation ?? corporation} corporation` : `all ${wards.length} wards`;
      return {
        summary: `Table of ${scope}. Primary ward attribution adds up to ${crore(P)}; additional estimated expenditure to ${crore(A)}. ` +
          'Both are estimates, split by area. They don\'t show where a single work was done. ' +
          'Bills paid by city-wide offices are in no ward, so the wards add up to less than the city total.',
        columns: ['Ward name', 'Former wards that make up the current ward', 'Primary ward attribution amount (₹)', 'Additional estimated expenditure amount (₹)', 'Corporation'],
        rows: page,
        shown: `rows ${page.length ? from + 1 : 0} to ${from + page.length} of ${rows.length}`,
        next_offset: next,
        totals: { wards: rows.length, primary_ward_attribution: money(P), additional_estimated_expenditure: money(A), combined_estimated_expenditure: money(P + A) },
        notes: 'Amounts are whole rupees. Former wards: per older ward map (225 = 2023, 243 = 2022, 198 = 2010), newest first. Each entry is the old ward\'s number, name and the share of this ward\'s area it covers.',
        about: about(db),
      };
    },
  },
  {
    name: 'awarded_tenders',
    title: 'Awarded tenders (upcoming works)',
    description: 'Tenders awarded recently (the PED site\'s Upcoming tab), for one ward or one city corporation: title, contractor, date awarded, time allowed, and the budget-speech promises each tender is linked to. A tender is placed in a ward only by inference; the rest stay with their corporation. Give a ward or a corporation.',
    inputSchema: {
      type: 'object',
      properties: {
        ward: { type: 'string', description: 'Ward name or "North 2"' },
        corporation: { type: 'string', description: 'Central, East, North, South or West' },
      },
    },
    run({ ward, corporation } = {}) {
      const db = load(), pl = loadPlans();
      const wardName = (k) => { const w = db.ward.get(k); return w ? place(w) : k; };
      const all = [...pl.tender.values()].sort((a, b) => String(b.awarded).localeCompare(String(a.awarded)));
      const linked = (ts) => ts.filter((t) => t.promises.length).length;
      if (ward) {
        const r = oneWard(ward);
        if (r.error) return r;
        const w = r.ward;
        const here = all.filter((t) => t.wards.includes(w.ward_key));
        const more = all.filter((t) => t.corp === w.corporation).length - here.filter((t) => t.corp === w.corporation).length;
        return {
          summary: (here.length
            ? `${here.length} awarded ${here.length === 1 ? 'tender is' : 'tenders are'} placed in ${place(w)} (inferred). ${linked(here)} of them ${linked(here) === 1 ? 'is' : 'are'} linked to a budget-speech promise.`
            : `No awarded tender could be placed in ${place(w)}. This does not prove that none was awarded here.`) +
            ` ${more} more awarded by ${w.corporation} City Corporation could not be placed in this ward. Some may be in this ward.`,
          ward: wardInfo(w),
          tenders: here.map((t) => tenderOut(t, wardName)),
          not_placed_in_this_ward: more,
          about: plansAbout(pl),
        };
      }
      if (!corporation) return { error: 'Give a ward or a corporation (Central, East, North, South or West).' };
      const c = oneCorp(corporation);
      if (c.error) return c;
      const ts = all.filter((t) => t.corp === c.corp);
      const placed = ts.filter((t) => t.wards.length).length;
      return {
        summary: `${ts.length} tenders awarded by ${c.corp} City Corporation. ${placed} could be placed in a ward (inferred); ${ts.length - placed} could not. ` +
          `${linked(ts)} ${linked(ts) === 1 ? 'is' : 'are'} linked to a budget-speech promise.`,
        corporation: c.corp,
        tenders: ts.map((t) => tenderOut(t, wardName)),
        about: plansAbout(pl),
      };
    },
  },
  {
    name: 'budget_promises',
    title: 'Budget promises and their tenders',
    description: 'Works promised in a city corporation\'s 2026-27 budget speech (Central, East, North, South or West), with the tender check for each: the tenders found by title, their status on KPPP, and whether each is on the awarded list (the PED site\'s Upcoming tab). Filter by sector, or to promises linked to an awarded tender. No promise has been checked by a person yet.',
    inputSchema: {
      type: 'object',
      properties: {
        corporation: { type: 'string' },
        sector: { type: 'string', enum: PROMISE_SECTORS },
        only_linked_to_awarded_tender: { type: 'boolean', default: false, description: 'Only promises with a tender on the awarded list' },
        limit: { type: 'integer', default: 25, minimum: 1, maximum: 100 },
        offset: { type: 'integer', default: 0, minimum: 0 },
      },
      required: ['corporation'],
    },
    run({ corporation, sector, only_linked_to_awarded_tender = false, limit = 25, offset = 0 }) {
      const pl = loadPlans();
      const c = oneCorp(corporation);
      if (c.error) return c;
      const n = +limit, from = +offset;
      if (!Number.isInteger(n) || n < 1 || n > 100) return { error: `limit must be a whole number from 1 to 100 (got ${JSON.stringify(limit)}).` };
      if (!Number.isInteger(from) || from < 0) return { error: `offset must be a whole number, 0 or more (got ${JSON.stringify(offset)}).` };
      const awarded = (p) => p.tenders.some((x) => pl.tender.has(x.number));
      const corp = pl.promises.filter((p) => p.corp === c.corp);
      const inSector = corp.filter((p) => !sector || p.sector === sector);
      const rows = inSector.filter((p) => !only_linked_to_awarded_tender || awarded(p));
      const checks = {};
      for (const p of inSector) checks[p.verdict] = (checks[p.verdict] || 0) + 1;
      const nA = inSector.filter(awarded).length;
      return {
        summary: `${c.corp} City Corporation's 2026-27 budget speech${sector ? `, ${sector.replace(/_/g, ' ')}` : ''}: ${connectedLine(inSector)} ` +
          `${nA} ${nA === 1 ? 'has' : 'have'} a tender on the awarded list (the PED site's Upcoming tab).`,
        connected_to_a_tender: inSector.filter((p) => p.connected).length,
        corporation: c.corp,
        promises_total: inSector.length,
        linked_to_awarded_tender: nA,
        tender_check_counts: checks,
        promises: rows.slice(from, from + n).map((p) => promiseOut(p, pl)),
        shown: `${Math.max(0, Math.min(rows.length, from + n) - from)} of ${rows.length}, from ${from}`,
        about: plansAbout(pl),
      };
    },
  },
  {
    name: 'all_promises_table',
    title: 'Table of all budget promises and their tenders',
    description: 'One row for every works promise in the five city corporations\' 2026-27 budget speeches (369), or one corporation\'s: corporation, promise, tender number(s), tender status on KPPP (8 Nov 2026), match type, match strength, and whether a person has checked it. The summary says how many promises are connected to a tender. Returns 100 rows per call: call again with next_offset until it is null, then join the pages. Counts cover every row, not just the page.',
    inputSchema: {
      type: 'object',
      properties: {
        corporation: { type: 'string', description: 'Optional: Central, East, North, South or West. Leave out for all 369 promises.' },
        only_connected: { type: 'boolean', default: false, description: 'Only promises connected to a tender' },
        limit: { type: 'integer', default: 100, minimum: 1, maximum: 369, description: 'Rows per page. Keep calling with next_offset until it is null.' },
        offset: { type: 'integer', default: 0, minimum: 0 },
      },
    },
    run({ corporation, only_connected = false, limit = 100, offset = 0 } = {}) {
      const n = +limit, from = +offset;
      if (!Number.isInteger(n) || n < 1 || n > 369) return { error: `limit must be a whole number from 1 to 369 (got ${JSON.stringify(limit)}).` };
      if (!Number.isInteger(from) || from < 0) return { error: `offset must be a whole number, 0 or more (got ${JSON.stringify(offset)}).` };
      const pl = loadPlans();
      let list = pl.promises;
      if (corporation) {
        const c = oneCorp(corporation);
        if (c.error) return c;
        list = list.filter((p) => p.corp === c.corp);
      }
      const rows = list.filter((p) => !only_connected || p.connected).map((p) => {
        const ts = p.tenders;
        const none = p.connected ? NO_NUMBER : 'No tender connected';
        return [p.corp, p.what, ts.length ? ts.map((t) => t.number).join('; ') : none,
          ts.map((t) => t.status).join('; '), p.verdict,
          ts.map((t) => STRENGTH[t.match_strength] || 'Not stated').join('; '),
          p.human_reviewed ? 'Yes' : 'No'];
      });
      const page = rows.slice(from, from + n), next = from + n < rows.length ? from + n : null;
      const checks = {};
      for (const p of list) checks[p.verdict] = (checks[p.verdict] || 0) + 1;
      const scope = corporation ? `${list[0]?.corp ?? corporation} City Corporation's 2026-27 budget speech` : 'The five city corporations\' 2026-27 budget speeches';
      return {
        summary: `${scope}: ${connectedLine(list)}`,
        columns: ['Corporation', 'Budget promise', 'Tender', 'Tender status on KPPP (8 Nov 2026)', 'Match type', 'Match strength', 'Checked by a person'],
        rows: page,
        shown: `rows ${page.length ? from + 1 : 0} to ${from + page.length} of ${rows.length}`,
        next_offset: next,
        totals: { promises: list.length, connected_to_a_tender: list.filter((p) => p.connected).length,
          close_match: list.filter((p) => CLOSE.has(p.verdict)).length, match_types: checks },
        notes: 'One row per promise. A promise with several tenders lists them in the same order in the Tender, status and strength columns, separated by "; ". ' +
          'Match type is the check\'s verdict for the promise. Match strength is the model\'s for each tender: Strong, Medium, or Part of a programme (the tender is one piece of a wider programme).',
        about: plansAbout(pl),
      };
    },
  },
];

export function callTool(name, args) {
  const t = TOOLS.find((x) => x.name === name);
  if (!t) throw new Error(`Unknown tool: ${name}`);
  // "question" is for the call log only (ped_mcp.mjs QUESTION), never for the answer.
  const { question, ...rest } = args || {};
  return t.run(rest);
}
