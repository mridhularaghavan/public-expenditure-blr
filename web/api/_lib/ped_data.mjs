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
  const acs = read('01_acs.csv');
  const overlap = read('04_old_ward_overlap.csv');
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
  const paidOn = bills.map((b) => b.rtgs_date).filter(Boolean).sort();
  const billsFrom = paidOn[0], billsTo = paidOn.at(-1);
  // Older wards (198, 225, 243 maps): one entry per old ward, with today's wards it overlaps.
  const old = new Map();
  for (const o of overlap) {
    const k = `${o.old_scheme}-${o.old_ward_no}`;
    if (!old.has(k)) old.set(k, { scheme: o.old_scheme, number: +o.old_ward_no, name: o.old_ward_name, parts: [] });
    if (+o.pct_of_old_ward >= 1) old.get(k).parts.push(o);
  }
  // Works with no ward link at all: bills booked to a city-wide office
  // (e.g. "CE Road Infra"). They count in no ward and no corporation.
  const linked = new Set(links.map((l) => l.work_key));
  const cityWide = [...work.values()].filter((w) => !linked.has(w.work_key));
  DB = { wards, ward, work, counted, listed, homeWard, cityWide, billsFrom, billsTo, acs, old: [...old.values()] };
  return DB;
}

// ---------- helpers ----------

// Every answer links to the public site, which shows the same data.
export const SITE = 'https://public-expenditure-blr.vercel.app';
const wardLink = (w) => `${SITE}/#ward-${w.ward_key}`;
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
  Object.assign(t, { method: tenderMethod(w.tender_link_method || ''), confidence });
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
  return { repair_period_ends: end };
}

export const NO_TENDER = 'No tender linked yet. This does not mean the work skipped tendering.';

function about(db) {
  return {
    source: `Source: BBMP bill payments, ${day(db.billsFrom)} to ${day(db.billsTo)}, as on the PED site: ${SITE}`,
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
      .sort((a, b) => b.pct_of_old_ward - a.pct_of_old_ward)
      .map((p) => ({ ...shortWard(db.ward.get(p.ward_key)), share_of_old_ward_pct: +p.pct_of_old_ward })),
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

export function findPlace(query) {
  if (!norm(query)) return { error: EMPTY };
  const wards = matchWards(query);
  const constituencies = matchConstituencies(query);
  const oldWards = wards.length ? [] : matchOldWards(query);
  const out = { wards: wards.slice(0, 15).map(wardInfo) };
  if (wards.length > 15) out.more_wards = wards.length - 15;
  if (constituencies.length) out.constituencies = constituencies.map(constituencyInfo);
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

function oneWard(query) {
  if (!norm(query)) return { error: EMPTY };
  const found = matchWards(query);
  if (found.length === 1) return { ward: found[0] };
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

// One plain line that leads each answer. Wording reuses the site's own
// ("may relate to", "confidently placed mainly in the ward", "not spending in this ward").
const place = (w) => `${w.ward_name} (${w.corporation} ${+w.ward_no})`;

function wardLine(w, s) {
  const c = s.counted, l = s.listed_not_counted;
  if (c.works) {
    const [top, v] = Object.entries(c.sectors)[0];
    return `${place(w)}: ${c.paid.text} paid on ${nWorks(c.works)} counted in this ward. Largest sector: ${top}, ${v.paid.text}.` +
      (l.works ? ` From older wards that partly overlap: ${nWorks(l.works)}, full package value ${l.package_value.text}, not spending in this ward.` : '');
  }
  if (l.works) {
    return `${l.works} recorded ${l.works === 1 ? 'work' : 'works'} may relate to ${place(w)}. 0 are confidently placed mainly in the ward, so its spending total is ₹0. ` +
      `Their full package value, ${l.package_value.text}, is not ${w.ward_name}'s spending total.`;
  }
  return `No works are recorded for ${place(w)}.`;
}

// Works linked to the corporation's wards that count in no ward (spread over
// several wards). A work that crosses corporations is listed under each.
function corpSpread(db, corp) {
  const keys = new Set();
  for (const w of db.wards) {
    if (w.corporation !== corp) continue;
    for (const x of db.listed.get(w.ward_key) || []) if (!db.homeWard.has(x.work_key)) keys.add(x.work_key);
  }
  return [...keys].map((k) => db.work.get(k));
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
    description: 'What was paid for public works in one ward, by sector (roads, drains, water, streetlights, lakes, parks), with work counts and status. Also lists works from older wards that only partly overlap, which are NOT part of the ward total.',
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
    description: 'All works counted in a city corporation (Central, East, North, South or West): totals by sector, then the works, largest payment first. Filter by sector or status. Works spread across several wards count in no ward, so they are not here.',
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
      rows.sort((a, b) => b.paid - a.paid);
      const nWards = db.wards.filter((w) => w.corporation === c.corp).length;
      const totals = bySector(rows);
      const filter = [sector, status && STATUS[status]].filter(Boolean).join(', ');
      const keep = (w) => (!sector || w.sector === sector) && (!status || w.status === status);
      const spread = corpSpread(db, c.corp).filter(keep);
      const city = db.cityWide.filter(keep);
      const spreadRs = money(spread.reduce((t, x) => t + x.paid, 0));
      const cityRs = money(city.reduce((t, x) => t + x.paid, 0));
      return {
        summary: `${c.corp} corporation${filter ? ` (${filter})` : ''}: ${totals.paid.text} paid on ${nWorks(totals.works)} counted in its ${nWards} wards. ` +
          `Not in this total: ${nWorks(spread.length)} from older wards that partly overlap, full package value ${spreadRs.text}, not spending in any one ward. ` +
          `${cityRs.text} on ${nWorks(city.length)} is billed to city-wide offices (for example CE Road Infra) and counts in no corporation.`,
        corporation: c.corp,
        wards: nWards,
        totals,
        not_in_this_total: {
          from_older_wards_that_partly_overlap: { works: spread.length, package_value: spreadRs, label: 'not spending in any one ward' },
          billed_to_city_wide_offices: { works: city.length, paid: cityRs, label: 'counts in no corporation' },
        },
        works: rows.slice(from, from + n).map((w) => ({
          job: w.job_number, title: w.title, sector: w.sector, status: STATUS[w.status] || w.status,
          contractor: w.contractor, paid: money(w.paid), ward: db.ward.get(w.ward_key).ward_name,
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
    name: 'compare_wards',
    title: 'Compare two wards',
    description: 'Compare two wards side by side: total paid, paid by sector, number of works, and area. Shows a bar chart in the chat where the app supports it.',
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
        return { ...wardInfo(w), paid: s.counted.paid, works: s.counted.works,
          by_sector: Object.fromEntries(Object.entries(s.counted.sectors).map(([k, v]) => [k, { works: v.works, rs: v.paid.rs, text: v.paid.text }])),
          listed_not_counted: s.listed_not_counted.works, line: wardLine(w, s) };
      };
      const A = side(a.ward), B = side(b.ward);
      const one = (x, w) => (x.works ? `${place(w)}: ${x.paid.text} paid on ${nWorks(x.works)}.` : x.line);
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
      const avg = money(Math.round(corp.paid.rs / corpWards.length));
      return {
        summary: `${place(w.ward)}: ${mine.paid.text} paid on ${nWorks(mine.works)} counted in the ward. ` +
          `${c.corp} corporation: ${corp.paid.text} on ${nWorks(corp.works)} across ${corpWards.length} wards, an average of ${avg.text} per ward.` +
          (rank >= 0 ? ` ${w.ward.ward_name} ranks ${rank + 1} of ${corpWards.length} in ${c.corp} by total paid.` : ''),
        ward: { ...wardInfo(w.ward), paid: mine.paid, works: mine.works,
          by_sector: Object.fromEntries(Object.entries(mine.sectors).map(([k, v]) => [k, v.paid.text])) },
        corporation: { name: c.corp, wards: corpWards.length, paid: corp.paid, works: corp.works,
          by_sector: Object.fromEntries(Object.entries(corp.sectors).map(([k, v]) => [k, v.paid.text])),
          average_per_ward: avg,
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
