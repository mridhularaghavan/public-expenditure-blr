// Shared helpers: data loading, formatting and small pieces of UI.

const cache = new Map();
export function get(path) {
  if (!cache.has(path)) {
    cache.set(path, fetch(`data/site/${path}`).then(r => {
      if (!r.ok) throw new Error(`${path}: ${r.status}`);
      return r.json();
    }).catch(e => { cache.delete(path); throw e; }));
  }
  return cache.get(path);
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

export const SECTORS = { roads: 'Roads', parks: 'Parks', lakes: 'Lakes' };
// coming.json names sectors in the singular.
export const sectorOf = s => (s.endsWith('s') ? s : s + 's');
// Explainer titles sometimes carry a file number: "07 — Types of road work".
export const cleanTitle = t => String(t || '').replace(/^\d+\s*[—-]\s*/, '');
export const CORPS = { central: 'Bengaluru Central', east: 'Bengaluru East', north: 'Bengaluru North', south: 'Bengaluru South', west: 'Bengaluru West', bbmp: 'BBMP (before the split)', gba: 'Greater Bengaluru Authority' };

export const STATUS = {
  guarantee: { label: 'Completed, repair period running', cls: 'st-guarantee' },
  finished: { label: 'Completed', cls: 'st-finished' },
  paid: { label: 'Paid, completion not recorded', cls: 'st-paid' },
};

// coming.json says "awarded 29 Apr - 29 Oct 2026". Pages say "between 29 Apr and 29 Oct 2026".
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

export function icon(name) {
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
  };
  return `<svg class="ic" viewBox="0 0 16 16" aria-hidden="true">${P[name] || ''}</svg>`;
}

export function backBar(href, text) {
  return `<a class="backbar" href="${href}">${icon('back')}<span>${esc(text)}</span></a>`;
}

export function shortJob(key) { return key.replace('~', ' (') + (key.includes('~') ? ' map)' : ''); }
