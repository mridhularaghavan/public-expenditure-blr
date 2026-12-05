// PED connector (MCP): the tools and the data they read.
// Used by the web connector (web/api/mcp.mjs, behind sign-in) and the
// local test version (mcp/server.mjs).
//
// Reads the team data files (web/data/latest/, the same files the site
// serves behind sign-in). Ward totals follow the site's rule: a work counts
// in a ward's total only where the ward holds more than half of the work's
// old ward (06_work_wards.counts_in_ward_total = "yes"). Every work counts in
// at most one ward, so corporation totals add those works without double
// counting. Works that sit across several wards count in no ward total.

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
  const bills = read('08_bills.csv');
  const work = new Map(works.map((w) => [w.work_key, { ...w, paid: Math.round(+w.paid_rs || 0) }]));
  const ward = new Map(wards.map((w) => [w.ward_key, w]));
  const counted = new Map();   // ward_key -> [work]
  const listed = new Map();    // ward_key -> [work] (listed, not counted)
  const homeWard = new Map();  // work_key -> ward_key where it counts
  for (const l of links) {
    const w = work.get(l.work_key);
    if (!w) continue;
    const bucket = l.counts_in_ward_total === 'yes' ? counted : listed;
    if (!bucket.has(l.ward_key)) bucket.set(l.ward_key, []);
    bucket.get(l.ward_key).push(w);
    if (l.counts_in_ward_total === 'yes') homeWard.set(l.work_key, l.ward_key);
  }
  const billsTo = bills.map((b) => b.rtgs_date).filter(Boolean).sort().at(-1);
  DB = { wards, ward, work, counted, listed, homeWard, billsTo };
  return DB;
}

// ---------- helpers ----------

const crore = (rs) => `₹${(rs / 1e7).toFixed(2)} crore`;
const money = (rs) => ({ rs, text: crore(rs) });

function about(db) {
  return {
    data: `Latest bill payment in these files: ${db.billsTo}. Source: the team data files (05_works, 06_work_wards, 02_wards).`,
    rule: 'A ward total counts a work only where the ward holds more than half of the work\'s old ward. Works listed as "not spending in this ward" are outside the total.',
  };
}

function bySector(works) {
  const out = {};
  for (const w of works) {
    const s = (out[w.sector] ||= { works: 0, paid: 0, status: {} });
    s.works += 1;
    s.paid += w.paid;
    const label = STATUS[w.status] || w.status;
    s.status[label] = (s.status[label] || 0) + 1;
  }
  const sectors = Object.fromEntries(
    Object.entries(out)
      .sort((a, b) => b[1].paid - a[1].paid)
      .map(([k, v]) => [k, { works: v.works, paid: money(v.paid), status: v.status }]),
  );
  const total = works.reduce((t, w) => t + w.paid, 0);
  return { works: works.length, paid: money(total), sectors };
}

function wardInfo(w) {
  return {
    ward: w.ward_name, number: +w.ward_no, corporation: w.corporation,
    assembly_constituency: `${w.ac_no} - ${w.ac_name}`, zone: w.zone, area_km2: +w.area_km2,
  };
}

const norm = (s) => String(s || '').toLowerCase().replace(/\bward\b/g, '').replace(/[^a-z0-9ಀ-೿]+/g, ' ').trim();

export function matchWards(query) {
  const db = load();
  const q = norm(query);
  if (!q) return [];
  const key = String(query).trim().toLowerCase();
  if (db.ward.has(key)) return [db.ward.get(key)];
  const m = q.match(/^(central|east|north|south|west)\s+(\d+)$/) || q.match(/^(\d+)\s+(central|east|north|south|west)$/);
  if (m) {
    const [corp, no] = /^\d/.test(m[1]) ? [m[2], m[1]] : [m[1], m[2]];
    const w = db.ward.get(`${corp}-${+no}`);
    return w ? [w] : [];
  }
  const exact = db.wards.filter((w) => norm(w.ward_name) === q || norm(w.ward_name_kn) === q);
  if (exact.length) return exact;
  return db.wards.filter((w) => norm(w.ward_name).includes(q) || norm(w.ward_name_kn).includes(q));
}

function oneWard(query) {
  const found = matchWards(query);
  if (found.length === 1) return { ward: found[0] };
  if (!found.length) return { error: `No ward matches "${query}". Try find_ward.` };
  return { error: `"${query}" matches ${found.length} wards. Ask which one.`, choices: found.slice(0, 10).map(wardInfo) };
}

function oneCorp(query) {
  const q = norm(query);
  const c = CORPS.find((x) => q === x.toLowerCase() || q.split(' ').includes(x.toLowerCase()));
  return c ? { corp: c } : { error: `No corporation matches "${query}". Use one of: ${CORPS.join(', ')}.` };
}

function wardSpend(db, w) {
  const own = db.counted.get(w.ward_key) || [];
  const other = db.listed.get(w.ward_key) || [];
  return {
    ...wardInfo(w),
    counted: bySector(own),
    listed_not_counted: {
      works: other.length,
      package_value: money(other.reduce((t, x) => t + x.paid, 0)),
      label: 'not spending in this ward',
      why: 'From older wards that only partly overlap this ward. Their full package value is shown; it is not this ward\'s spending.',
    },
  };
}

function corpWorks(db, corp) {
  return [...db.homeWard.entries()]
    .filter(([, wk]) => db.ward.get(wk)?.corporation === corp)
    .map(([key, wk]) => ({ ...db.work.get(key), ward_key: wk }));
}

// ---------- tools ----------

export const TOOLS = [
  {
    name: 'find_ward',
    description: 'Find a Bengaluru ward (2025 map, 369 wards) by name, Kannada name, or "corporation number" such as "North 2". Returns ward, number, corporation, assembly constituency and zone.',
    inputSchema: { type: 'object', properties: { query: { type: 'string' } }, required: ['query'] },
    run({ query }) {
      const found = matchWards(query);
      return { matches: found.slice(0, 10).map(wardInfo), more: Math.max(0, found.length - 10) };
    },
  },
  {
    name: 'ward_spending',
    description: 'What was paid for public works in one ward, by sector (roads, drains, water, streetlights, lakes, parks), with work counts and status. Also lists works from older wards that only partly overlap, which are NOT part of the ward total.',
    inputSchema: { type: 'object', properties: { ward: { type: 'string', description: 'Ward name or "North 2"' } }, required: ['ward'] },
    run({ ward }) {
      const db = load();
      const r = oneWard(ward);
      if (r.error) return r;
      return { ...wardSpend(db, r.ward), about: about(db) };
    },
  },
  {
    name: 'corporation_works',
    description: 'All works counted in a city corporation (Central, East, North, South or West): totals by sector, then the works, largest payment first. Filter by sector or status. Works spread across several wards count in no ward, so they are not here.',
    inputSchema: {
      type: 'object',
      properties: {
        corporation: { type: 'string' },
        sector: { type: 'string', enum: ['roads', 'drains', 'water', 'streetlights', 'lakes', 'parks'] },
        status: { type: 'string', enum: Object.keys(STATUS), description: 'finished = Completed; guarantee = Completed, repair period running; paid = Paid, completion not recorded' },
        limit: { type: 'integer', default: 25, maximum: 200 },
        offset: { type: 'integer', default: 0 },
      },
      required: ['corporation'],
    },
    run({ corporation, sector, status, limit = 25, offset = 0 }) {
      const db = load();
      const c = oneCorp(corporation);
      if (c.error) return c;
      const all = corpWorks(db, c.corp);
      const rows = all.filter((w) => (!sector || w.sector === sector) && (!status || w.status === status));
      rows.sort((a, b) => b.paid - a.paid);
      const n = Math.min(Math.max(+limit || 25, 1), 200);
      return {
        corporation: c.corp,
        wards: db.wards.filter((w) => w.corporation === c.corp).length,
        summary: bySector(rows),
        works: rows.slice(+offset || 0, (+offset || 0) + n).map((w) => ({
          job: w.job_number, title: w.title, sector: w.sector, status: STATUS[w.status] || w.status,
          contractor: w.contractor, paid: money(w.paid), ward: db.ward.get(w.ward_key).ward_name,
          completion_date: w.completion_date || null, repair_period_ends: w.dlp_end_date || null,
          tender: w.tender_number || 'not linked (unknown, not "no tender")',
        })),
        shown: `${Math.min(rows.length, (+offset || 0) + n) - (+offset || 0)} of ${rows.length}, from ${+offset || 0}`,
        about: about(db),
      };
    },
  },
  {
    name: 'compare_wards',
    description: 'Compare two wards side by side: total paid, paid by sector, number of works, and area.',
    inputSchema: { type: 'object', properties: { ward_a: { type: 'string' }, ward_b: { type: 'string' } }, required: ['ward_a', 'ward_b'] },
    run({ ward_a, ward_b }) {
      const db = load();
      const a = oneWard(ward_a), b = oneWard(ward_b);
      if (a.error) return { ward_a: a };
      if (b.error) return { ward_b: b };
      const side = (w) => {
        const s = wardSpend(db, w);
        return { ...wardInfo(w), paid: s.counted.paid, works: s.counted.works,
          by_sector: Object.fromEntries(Object.entries(s.counted.sectors).map(([k, v]) => [k, v.paid.text])),
          listed_not_counted: s.listed_not_counted.works };
      };
      return { a: side(a.ward), b: side(b.ward), about: about(db) };
    },
  },
  {
    name: 'compare_ward_to_corporation',
    description: 'Set one ward beside a city corporation: the ward\'s total and sectors, the corporation\'s total and sectors, the corporation\'s average per ward, and the ward\'s rank if it is in that corporation.',
    inputSchema: { type: 'object', properties: { ward: { type: 'string' }, corporation: { type: 'string' } }, required: ['ward', 'corporation'] },
    run({ ward, corporation }) {
      const db = load();
      const w = oneWard(ward);
      if (w.error) return w;
      const c = oneCorp(corporation);
      if (c.error) return c;
      const corpWards = db.wards.filter((x) => x.corporation === c.corp);
      const totals = corpWards
        .map((x) => ({ key: x.ward_key, paid: (db.counted.get(x.ward_key) || []).reduce((t, y) => t + y.paid, 0) }))
        .sort((p, q) => q.paid - p.paid);
      const corp = bySector(corpWorks(db, c.corp));
      const mine = wardSpend(db, w.ward).counted;
      const rank = totals.findIndex((t) => t.key === w.ward.ward_key);
      return {
        ward: { ...wardInfo(w.ward), paid: mine.paid, works: mine.works,
          by_sector: Object.fromEntries(Object.entries(mine.sectors).map(([k, v]) => [k, v.paid.text])) },
        corporation: { name: c.corp, wards: corpWards.length, paid: corp.paid, works: corp.works,
          by_sector: Object.fromEntries(Object.entries(corp.sectors).map(([k, v]) => [k, v.paid.text])),
          average_per_ward: money(Math.round(corp.paid.rs / corpWards.length)),
          wards_with_nothing_counted: totals.filter((t) => t.paid === 0).length },
        rank_in_corporation: rank >= 0 ? `${rank + 1} of ${corpWards.length} by total paid` : `not in ${c.corp}`,
        about: about(db),
      };
    },
  },
];

export function callTool(name, args) {
  const t = TOOLS.find((x) => x.name === name);
  if (!t) throw new Error(`Unknown tool: ${name}`);
  return t.run(args || {});
}
