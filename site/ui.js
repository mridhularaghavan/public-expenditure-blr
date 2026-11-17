// Shared helpers: data loading, formatting and small pieces of UI.

const cache = new Map();
export function get(path) {
  if (!cache.has(path)) {
    cache.set(path, fetch(`data/site/${path}`).then(r => {
      if (!r.ok) throw Object.assign(new Error(`${path}: ${r.status}`), { status: r.status });
      return r.json();
    }).catch(e => { cache.delete(path); throw e; }));
  }
  return cache.get(path);
}
// A page that does not exist: say so, never fall back to the start page.
export function notFound(main) {
  document.title = 'Page not found · Public works Bengaluru';
  main.innerHTML = `<section class="page narrow notfound"><h1>Page not found</h1>
    <p class="lead">There is no page at this address. The link may be mistyped, or the page may have moved.</p>
    <ul class="links"><li><a href="#/">Big picture</a></li><li><a href="#/wards">Find a ward</a></li><li><a href="#/coming">Awarded works</a></li><li><a href="#/sitemap">Every page, in one list</a></li></ul></section>`;
}
export const workFile = key => `work/${key.replace('~', '_')}.json`;

export const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

// Indian money words. Integers in rupees in, plain words out.
// Trailing zeros go only after a decimal point: 6060 stays 6060.
const trim = s => (s.includes('.') ? s.replace(/\.?0+$/, '') : s);
export function money(n, { short = false } = {}) {
  if (n == null) return 'not known';
  const a = Math.abs(n);
  if (a >= 1e9) return `₹${Math.round(n / 1e7).toLocaleString('en-IN')} crore`;
  if (a >= 1e7) return `₹${trim((n / 1e7).toFixed(2))} crore`;
  if (a >= 1e5) return `₹${trim((n / 1e5).toFixed(short ? 1 : 2))} lakh`;
  return '₹' + Math.round(n).toLocaleString('en-IN');
}

const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
export function niceDate(iso) {
  if (!iso) return 'date not known';
  const [y, m, d] = iso.split('-').map(Number);
  return `${d} ${MON[m - 1]} ${y}`;
}
export const monthYear = iso => iso ? `${MON[+iso.slice(5, 7) - 1]} ${iso.slice(0, 4)}` : '';

export function daysWords(days) {
  if (!days) return null;
  if (days % 365 === 0) return `${days / 365} year${days === 365 ? '' : 's'}`;
  if (days % 30 === 0) return `${days / 30} month${days === 30 ? '' : 's'}`;
  return `${days} days`;
}

export const SECTORS = { roads: 'Roads', parks: 'Parks', lakes: 'Lakes', drains: 'Drains', streetlights: 'Streetlights', water: 'Water supply' };
// coming.json names sectors in the singular.
export const sectorOf = s => (s === 'water' || s.endsWith('s') ? s : s + 's');
// Explainer titles sometimes carry a file number: "07 — Types of road work".
export const cleanTitle = t => String(t || '').replace(/^\d+\s*[—-]\s*/, '');
export const CORPS = { central: 'Bengaluru Central', east: 'Bengaluru East', north: 'Bengaluru North', south: 'Bengaluru South', west: 'Bengaluru West', bbmp: 'BBMP (before the split)', gba: 'Greater Bengaluru Authority' };

export const STATUS = {
  guarantee: { label: 'Completed, repair period running', cls: 'st-guarantee', icon: 'repair' },
  finished: { label: 'Completed', cls: 'st-finished', icon: 'done' },
  paid: { label: 'Paid, completion not recorded', cls: 'st-paid', icon: 'paid' },
};

// coming.json says "awarded 29 Apr - 29 Oct 2026". Pages say "between 29 Apr and 29 Oct 2026".
// One date treatment for every tender surface. C = coming.json (or meta, which carries the same dates).
export const tenderDated = C => {
  const checked = C?.checked_to || C?.tenders_as_of, awards = C?.as_of || C?.awards_to, copy = C?.copy || C?.tenders_copy;
  return awards ? `<p class="dated"><b>Awarded tenders shown up to ${niceDate(awards)}</b>, from our copy of the state portal taken on ${niceDate(copy)}.</p>` : '';
};
export const awardWindow = C => (C?.window ? `between ${C.window.replace(/^awarded /, '').replace(' - ', ' and ')}` : 'in recent months');

export const TODAY = new Date().toISOString().slice(0, 10);
// A repair period is "running" only when its end date is today or later.
export const repairRunning = w => !!w.dlp_to && w.dlp_to >= TODAY;

// How far one fact has been checked, in plain words. Three separate things:
// read by AI, checked by a rule, checked by a person. Never merged into one.
export function reviewSay(r) {
  if (!r) return '';
  const read = r.ai_extracted ? 'Read by AI from a document' : 'Taken from an official table';
  const rule = r.auto_checked ? 'checked by a rule' : 'not checked by a rule';
  const person = r.human_reviewed ? 'checked by a person' : 'not checked by a person';
  return `${read}; ${rule}; ${person}.`;
}
export function review(r) {
  if (!r) return '';
  return `<details class="rv"><summary>${esc(reviewSay(r))}</summary><ul>
    <li>${r.ai_extracted ? 'An AI model read this from a scanned document.' : 'This comes from an official table, not read by AI.'}</li>
    <li>${r.auto_checked ? `A rule checked it: ${esc(r.check || 'rule not named')}.` : 'No automatic check was applied.'}</li>
    <li>${r.human_reviewed ? `A person checked it${r.by ? ` (${esc(r.by)})` : ''}${r.on ? ` on ${esc(r.on)}` : ''}.` : 'No person has checked it yet.'}</li></ul></details>`;
}

export function fold(summary, body, { open = false, cls = '' } = {}) {
  return `<details class="fold ${cls}"${open ? ' open' : ''}><summary><span>${summary}</span><svg class="chev" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.6"/></svg></summary><div class="fold-body">${body}</div></details>`;
}

// A context link beside the data. It carries the route back.
export function learnLink(slug, text, from) {
  return `<a class="context" href="#/how/${slug}?from=${encodeURIComponent(from || location.hash)}">${esc(text)}</a>`;
}

export async function share(title, url = location.href) {
  if (navigator.share) {
    try { await navigator.share({ title, url }); return 'Shared'; } catch (e) { if (e.name === 'AbortError') return ''; }
  }
  try { await navigator.clipboard.writeText(url); return 'Link copied'; }
  catch { window.open(`https://wa.me/?text=${encodeURIComponent(title + ' ' + url)}`, '_blank', 'noopener'); return ''; }
}

export function setTitle(t) { document.title = t ? `${t} | Public works, Bengaluru` : 'Public works, Bengaluru'; }

export function icon(name, cls = '') {
  const P = {
    back: '<path d="M10 3L5 8l5 5" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>',
    next: '<path d="M6 3l5 5-5 5" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>',
    search: '<circle cx="7" cy="7" r="4.5" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M10.5 10.5L14 14" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>',
    pin: '<path d="M8 14s4.5-4.2 4.5-7.5a4.5 4.5 0 10-9 0C3.5 9.8 8 14 8 14z" fill="none" stroke="currentColor" stroke-width="1.5"/><circle cx="8" cy="6.5" r="1.6" fill="currentColor"/>',
    download: '<path d="M8 2.5v8M4.5 7.5L8 11l3.5-3.5M3 13.5h10" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>',
    share: '<path d="M8 10V2.5M5 5.5l3-3 3 3M3.5 8.5v4.5h9V8.5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>',
    doc: '<path d="M4 2h5l3 3v9H4z M9 2v3h3" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round"/>',
    map: '<path d="M2 4l4-1.5 4 1.5 4-1.5v9.5L10 13 6 11.5 2 13z M6 2.5v9 M10 4v9" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round"/>',
    calendar: '<rect x="2.5" y="3.5" width="11" height="10" rx="1.5" fill="none" stroke="currentColor" stroke-width="1.4"/><path d="M2.5 6.5h11M5.5 2v3M10.5 2v3" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>',
    chart: '<path d="M2.5 13.5h11M4.5 11V8M8 11V3.5M11.5 11V6" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>',
    list: '<path d="M2.5 4h11M2.5 8h11M2.5 12h11" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>',
    // Work types
    road: '<path d="M2.5 14.5L6 1.5M13.5 14.5L10 1.5"/><path d="M8 2.5v2M8 7v2M8 11.5v2.5" stroke-width="1.4"/>',
    park: '<circle cx="8" cy="6" r="3.8"/><path d="M8 9.8v4.7M5.5 14.5h5"/>',
    lake: '<path d="M2 6c1.5-1.3 2.5-1.3 4 0s2.5 1.3 4 0 2.5-1.3 4 0M2 10c1.5-1.3 2.5-1.3 4 0s2.5 1.3 4 0 2.5-1.3 4 0"/>',
    drain: '<path d="M2 4h12M3.5 4v6.5a1.5 1.5 0 0 0 1.5 1.5h6a1.5 1.5 0 0 0 1.5-1.5V4"/><path d="M6 8.5c.7-.6 1.3-.6 2 0s1.3.6 2 0"/>',
    light: '<path d="M5 14.5V5.5a3 3 0 0 1 6 0"/><path d="M11 5.5l2 1.5h-4z"/><path d="M3.5 14.5h3"/>',
    water: '<path d="M8 1.8C6 4.8 4.2 7 4.2 9.6a3.8 3.8 0 0 0 7.6 0C11.8 7 10 4.8 8 1.8z"/>',
    // Time and status
    past: '<path d="M2.8 8a5.2 5.2 0 101.6-3.7"/><path d="M3.8 2.2v2.6h2.6M8 5.2V8l2 1.4"/>',
    done: '<circle cx="8" cy="8" r="6"/><path d="M5.3 8.2l1.8 1.8 3.6-3.8"/>',
    repair: '<path d="M10.6 2.4a3 3 0 00-3.2 4L2.9 10.9a1.4 1.4 0 002 2l4.5-4.5a3 3 0 003.9-3.4l-1.8 1.8-1.7-.3-.3-1.7z"/>',
    future: '<path d="M3.5 14.5V2.5M3.5 3h8.5l-2 3 2 3H3.5"/>',
    paid: '<circle cx="8" cy="8" r="6" stroke-dasharray="2.2 1.8"/><path d="M6 5.5h4M6 7.5h4M7 5.5c2 0 2 4 0 4H6l3 2"/>',
    // Facts and timeline events
    rupee: '<path d="M4.5 2.5h7M4.5 5.5h7M6.5 2.5c3.5 0 3.5 6 0 6h-2l5.5 5"/>',
    person: '<circle cx="8" cy="5" r="2.6"/><path d="M3 14c.6-3 2.6-4.5 5-4.5s4.4 1.5 5 4.5"/>',
    tender: '<path d="M2.5 6.5v3h2l5.5 3.5v-10L4.5 6.5z M12.2 6a2.6 2.6 0 010 4"/>',
    stamp: '<path d="M6.2 2.5h3.6v3.6L12.5 8v1.8h-9V8l2.7-1.9z M3 13h10"/>',
    sign: '<path d="M3 13l.9-3.3 7-7 2.4 2.4-7 7z M9.4 4.1l2.4 2.4"/>',
    start: '<path d="M5 3l8 5-8 5z"/>',
    award: '<circle cx="8" cy="6" r="3.6"/><path d="M6 9.2L5 14.2l3-1.6 3 1.6-1-5"/>',
    question: '<circle cx="8" cy="8" r="6"/><path d="M6.3 6.3a1.8 1.8 0 113 1.4c-.8.5-1.3.9-1.3 1.8"/><circle cx="8" cy="11.6" r=".8" fill="currentColor" stroke="none"/>',
    book: '<path d="M2 3.5h4.5A1.5 1.5 0 018 5v8.5a1.3 1.3 0 00-1.3-1.3H2zM14 3.5H9.5A1.5 1.5 0 008 5v8.5a1.3 1.3 0 011.3-1.3H14z"/>',
    ward: '<path d="M2.5 4.5l4-2 3 1.5 4-1.5v9l-4 2-3-1.5-4 1.5z"/><circle cx="8" cy="7.5" r="1.4" fill="currentColor" stroke="none"/>',
  };
  return `<svg class="ic${cls ? ' ' + cls : ''}" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${P[name] || ''}</svg>`;
}
export const SECTOR_ICON = { roads: 'road', parks: 'park', lakes: 'lake', drains: 'drain', streetlights: 'light', water: 'water' };
export const EVENT_ICON = { bill: 'rupee', work_order: 'doc', agreement: 'sign', start: 'start', dlp_from: 'repair', dlp_to: 'repair',
  sanction: 'stamp', completion: 'done', tender: 'tender', award: 'award' };
// A heading with its icon in a small tile. Same shape on every page.
export const heading = (tag, name, text, extra = '') =>
  `<${tag} class="sh"><span class="tile">${icon(name)}</span><span>${text}</span>${extra}</${tag}>`;

export function backBar(href, text) {
  return `<a class="backbar" href="${href}">${icon('back')}<span>${esc(text)}</span></a>`;
}

export function shortJob(key) { return key.replace('~', ' (') + (key.includes('~') ? ' map)' : ''); }

// Awarded works: a plain headline from the official tender title. Rules only,
// no model. It names only an action and the assets the title itself names,
// plus a ward number or year the title states. "Mysore Road" as an address is
// not road work, and a park or lake counts only on a park or lake tender.
// Anything it cannot read returns null; the page then shows the official
// title as the headline.
const ASSETS = [
  ['road', /\broads\b|\b(?:cc|concrete|asphalt|bt|wbm|of|to|and)\s+roads?\b|,\s*roads?\b/i],
  ['footpath', /\bfoot\s*paths?\b/i], ['drain', /\bdrains?\b|\bdesil/i], ['culvert', /\bculverts?\b/i]];
// A park or lake counts only when the title opens with work on it.
const SITE_WORK = /^(?:annual\s+)?(?:maint\w*|improve\w*|comprehensive\s+develop\w*)(?:\s+works?)?\s+(?:of|to)\s+[\w .'-]{0,40}?\b(park|lake)\b/i;
const VERBS = [['Improve', /improv|develop|upgrad|rehabilit|renovat|restor/i], ['Maintain', /maint(?:e|ai)n|\bAMC\b/i]];
export function plainTender(t) {
  const s = String(t?.title || '').trim();
  // One ward, named once, with no second ward or old number beside it.
  const many = /\bward\s*(?:no\.?|nos?\.?)?\s*[-:.]?\s*\d{1,3}\s*(?:\(|&|,\s*\d|and\s+\d)/i.test(s);
  const wards = [...new Set([...s.matchAll(/\bward\s*(?:no\.?|number|nos?\.?)?\s*[-:.]?\s*(\d{1,3})\b/gi)].map(m => String(+m[1])))];
  const where = !many && wards.length === 1 ? ` in ward ${wards[0]}` : '';
  const fy = s.match(/\b(20\d\d)\s*[-–/]\s*(\d\d)\b/);
  const year = fy ? `${fy[1]}–${fy[2]}` : null;
  if (/pot\s*holes?/i.test(s)) return { head: `Fill potholes${where}`, year };
  const sw = s.match(SITE_WORK);
  if (sw) return { head: `${/maint/i.test(s.slice(0, 20)) ? 'Maintain' : 'Improve'} ${sw[1].toLowerCase()}${where}`, year };
  if (/re-?\s*surfac/i.test(s) && !/comprehensive/i.test(s)) return { head: `Resurface roads${where}`, year };
  const hit = VERBS.map(([v, rx]) => [v, s.search(rx)]).filter(([, at]) => at >= 0).sort((a, b) => a[1] - b[1])[0];
  const got = ASSETS.filter(([, rx]) => rx.test(s)).map(([a]) => a + 's');
  if (!hit || !got.length) return null;
  const things = got.length > 1 ? `${got.slice(0, -1).join(', ')} and ${got.at(-1)}` : got[0];
  return { head: `${hit[0]} ${things}${where}`, year };
}

// Two levels: the plain headline (and the year the title states), then the
// official wording, kept in full as the evidence.
export function tenderHead(t) {
  const P = plainTender(t);
  if (!P) return `<h3>${esc(t.title)}</h3>`;
  return `<h3>${esc(P.head)}</h3>${P.year ? `<p class="c-when">Awarded for ${esc(P.year)}</p>` : ''}`;
}
export const tenderOfficial = t => plainTender(t) ? `<p class="c-off"><span>Official description</span>${esc(t.title)}</p>` : '';
