// "How long it took" on the work page (17 Nov 2026), from the 8 Nov prototype
// (new-8-nov/ihsan-index.html, journeyHtml). Eight steps, with a paper found
// or not for each, and the two waits a resident can judge set against the
// city's typical wait (meta.json "pace", built by build_site.py pace_facts).
// Desktop: one row. Phone (≤640px): one column, the waits written under the steps.
// Arithmetic on recorded dates only. Never set beside the time allowed.
import { esc, money, monthYear, TODAY } from './ui.js';

export const STAGES = [
  ['Need', 'A project report that says why'],
  ['Design', 'Estimate, project report or technical sanction'],
  ['Budget', 'Approval to spend (administrative sanction)'],
  ['Tender', 'Tender papers or a linked tender'],
  ['Work order', 'Work order, agreement or Schedule B'],
  ['Execution', 'Measurement Book, quality report, Road History or photos'],
  ['Payment', 'Bills'],
  ['Repairs', 'Repair period dates or agreement'],
];
const PACE = { ok: 'As quick as most', slow: 'Slower than most', vslow: 'Among the slowest quarter' };
const WORD = { roads: 'road', parks: 'park', lakes: 'lake', drains: 'drain', streetlights: 'streetlight', water: 'water supply' };

const days = (a, b) => Math.round((Date.parse(b) - Date.parse(a)) / 864e5);
const plural = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`;
export function halfYears(d) {
  if (d < 60) return plural(d, 'day');
  const m = d / 30.44;
  if (m < 12) return plural(Math.round(m), 'month');
  const y = Math.round(m / 6) / 2, w = Math.floor(y);
  return `${w}${y % 1 ? '½' : ''} ${y > 1 ? 'years' : 'year'}`;
}

// Which of the eight steps left a paper online, by document slot.
export function trailOf(w) {
  const slots = new Set((w.documents || []).filter(d => !d.looks_empty).map(d => d.slot));
  const has = (...sl) => sl.some(x => slots.has(x));
  const ev = t => w.events.some(e => e.type === t && e.date);
  return [
    has('WO-8'),
    has('WO-8', 'WO-1', 'WO-3'),
    has('WO-2') || ev('sanction'),
    has('WO-9') || !!w.tender,
    has('WO-7', 'WO-6', 'WO-4') || ev('work_order'),
    has('WB-MB', 'WB-QC', 'WB-RH', 'WB-CC', 'WB-photo1', 'WB-photo2', 'WB-photo3'),
    w.events.some(e => e.type === 'bill' && e.date),
    !!w.dlp_to || has('WO-6'),
  ];
}

function benchFor(pace, sector, key) {
  const b = pace?.[sector]?.[key];
  if (b && b.n >= 30) return { ...b, word: WORD[sector] || 'public' };
  const a = pace?.all?.[key];
  return a ? { ...a, word: 'public' } : null;
}
const paceOf = (d, b) => !b ? '' : d <= b.p50 ? 'ok' : d <= b.p75 ? 'slow' : 'vslow';

export function journeyHtml(w, pace) {
  const t = trailOf(w), nP = t.filter(Boolean).length;
  const first = ty => w.events.filter(e => e.type === ty && e.date).map(e => e.date).sort()[0] || '';
  const bills = w.events.filter(e => e.type === 'bill' && e.date).sort((a, b) => a.date.localeCompare(b.date));
  const tp = first('tender'), wod = first('work_order');
  const fin = bills.filter(b => /final/i.test(b.label)).pop(), pay = fin || bills[bills.length - 1];
  const cc = first('completion');
  const sub = [, , , tp && monthYear(tp), wod && monthYear(wod), cc && `Done ${monthYear(cc)}`, pay && monthYear(pay.date),
    w.dlp_to && (w.dlp_to >= TODAY ? `Runs to ${monthYear(w.dlp_to)}` : `Ended ${monthYear(w.dlp_to)}`)];
  const extra = []; extra[6] = bills.length ? `${plural(bills.length, 'bill')} · ${money(bills.reduce((s, b) => s + (b.value || 0), 0), { short: true })}` : '';

  // The two waits: tender to work order, and work order to final bill.
  const gaps = [];
  if (tp && wod && wod >= tp) { const d = days(tp, wod), b = benchFor(pace, w.sector, 'tw'); gaps.push({ a: 3, b: 4, d, bm: b, p: paceOf(d, b), what: 'From tender to work order' }); }
  if (wod && fin && fin.date >= wod) { const d = days(wod, fin.date), b = benchFor(pace, w.sector, 'wf'); gaps.push({ a: 4, b: 6, d, bm: b, p: paceOf(d, b), what: 'From work order to final bill' }); }
  else if (wod && !fin && TODAY > wod) { const d = days(wod, TODAY), b = benchFor(pace, w.sector, 'wf'); gaps.push({ a: 4, b: 6, d, bm: b, p: paceOf(d, b), open: true, what: 'Since the work order, with no final bill yet' }); }
  // Line style of the segment that ends at step i.
  const segP = i => { const g = gaps.find(x => x.a < i && i <= x.b); return i <= 3 ? 'pre' : g ? (g.open ? 'open ' : '') + (g.p || 'nb') : ''; };
  const tipOf = g => `${g.what}: ${halfYears(g.d)}${g.open ? ' so far' : ''}.${g.bm ? ` For ${g.bm.n.toLocaleString('en-IN')} ${g.bm.word} works with both dates, half took under ${halfYears(g.bm.p50)} and three in four under ${halfYears(g.bm.p75)}.` : ''}`;

  const facts = [];
  if (tp && fin && fin.date >= tp) facts.push(`<b>${halfYears(days(tp, fin.date))}</b> from tender to final bill`);
  else if (wod && !fin && TODAY > wod) facts.push(`<b>${halfYears(days(wod, TODAY))}</b> since the work order, no final bill yet`);
  facts.push(`<b>${nP} of 8</b> steps have a paper online`);

  const cls = (pre, s) => s ? ' ' + s.split(' ').map(c => pre + c).join(' ') : '';
  const li = STAGES.map(([nm, what], i) => {
    const g = gaps.find(x => x.b === i), si = segP(i), so = i < 7 ? segP(i + 1) : '';
    const say = `Step ${i + 1}, ${nm}: ${t[i] ? `paper online (${what})` : 'no paper found'}`;
    return `<li class="${t[i] ? 'y' : 'n'}${i < 3 ? ' early' : ''}${cls('in-', si)}${cls('out-', so)}">`
      + `<span class="mk" role="img" aria-label="${esc(say)}" title="${esc(say)}">${i + 1}</span>`
      + `<span class="tx"><b>${esc(nm)}</b>${sub[i] ? `<span class="d">${esc(sub[i])}</span>` : ''}`
      + `${g ? `<span class="gv p-${g.p || 'nb'}" title="${esc(tipOf(g))}">${halfYears(g.d)}${g.open ? ' so far' : ' later'}${g.p ? ` · ${PACE[g.p].toLowerCase()}` : ''}</span>` : ''}`
      + `${extra[i] ? `<span class="x">${esc(extra[i])}</span>` : ''}</span></li>`;
  }).join('');
  // Desktop: each wait sits over the middle of the segment it measures.
  const gl = gaps.map(g => `<span class="p-${g.p || 'nb'}" tabindex="0" role="note" aria-label="${esc(tipOf(g))}" title="${esc(tipOf(g))}" style="left:${(((g.a + g.b) / 2 + 0.5) / 8 * 100).toFixed(2)}%">${halfYears(g.d)}${g.open ? ' so far' : ''}</span>`).join('');
  const used = [...new Set(gaps.map(g => g.p).filter(Boolean))], bw = gaps.find(g => g.bm);
  return `<section class="journey" aria-labelledby="jy-h">
    <div class="jy-h"><h2 id="jy-h">How long it took</h2><p>${facts.join(' · ')}</p></div>
    <div class="jy-gaps" aria-hidden="true">${gl}</div>
    <ol class="jy-route" aria-label="The eight steps of this work, with the time between them">${li}</ol>
    <p class="jy-more"><a class="textlink" href="#/how/how-a-work-gets-done?from=${encodeURIComponent(location.hash)}">What do these steps mean?</a></p>
    <p class="jy-key">${bw ? `<span class="k-f">Each wait is set against ${bw.bm.word} works in the city with the same two dates:</span>${['ok', 'slow', 'vslow'].map(p => `<span class="k-${p}${used.includes(p) ? '' : ' dim'}">${PACE[p]}</span>`).join('')}` : ''}<span class="k-y">Paper online</span><span class="k-n">No paper found</span></p>
  </section>`;
}
