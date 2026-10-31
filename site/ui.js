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
export const CORPS = { central: 'Bengaluru Central', east: 'Bengaluru East', north: 'Bengaluru North', south: 'Bengaluru South', west: 'Bengaluru West', bbmp: 'BBMP (before the split)', gba: 'Greater Bengaluru Authority' };

export const STATUS = {
  guarantee: { label: 'Repair guarantee running', cls: 'st-guarantee' },
  finished: { label: 'Finished', cls: 'st-finished' },
  paid: { label: 'Paid, finish not recorded', cls: 'st-paid' },
};

// The trust ladder: three steps, lit by what actually happened to THIS fact.
export function ladder(review, { words = true } = {}) {
  if (!review) return '';
  const steps = [
    ['read', review.ai_extracted ? 'Read by AI from a scan' : 'Taken from an official table'],
    ['checked', review.auto_checked ? `Checked by a rule: ${review.check}` : 'Not checked by a rule'],
    ['reviewed', review.human_reviewed ? 'Checked by a person' : 'Not checked by a person'],
  ];
  const lit = [true, !!review.auto_checked, !!review.human_reviewed];
  const say = review.human_reviewed ? 'Checked by a person'
    : review.auto_checked ? (review.ai_extracted ? 'Read by AI, checked by a rule' : 'From an official table, checked by a rule')
    : review.ai_extracted ? 'Read by AI, not checked' : 'From an official table';
  const title = steps.map(s => s[1]).join('. ');
  return `<span class="ladder" title="${esc(title)}"><span class="rungs" aria-hidden="true">${lit.map((on, i) => `<i class="${on ? 'on' : ''} r${i}"></i>`).join('')}</span>${words ? `<span class="ladder-say">${esc(say)}</span>` : ''}<span class="sr">${esc(title)}</span></span>`;
}

export function fold(summary, body, { open = false, cls = '' } = {}) {
  return `<details class="fold ${cls}"${open ? ' open' : ''}><summary><span>${summary}</span><svg class="chev" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.6"/></svg></summary><div class="fold-body">${body}</div></details>`;
}

// A context link beside the data. It carries the route back.
export function learnLink(slug, text, from) {
  return `<a class="context" href="#/learn/${slug}?from=${encodeURIComponent(from || location.hash)}">${esc(text)}</a>`;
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
