import { SITE, reportHref } from '../config.js';
import { get, workFile, esc, icon, money, niceDate, SECTORS, STATUS, TODAY, review, reviewSay, fold, learnLink, share, setTitle, SECTOR_ICON, EVENT_ICON, heading } from '../ui.js';
import { saveXlsx } from '../xlsx.js';
import { journeyHtml } from '../journey.js';
import { surfaceHtml } from '../illo.js';

export const TIMELINE_HEAD = ['Job number', 'Record key', 'Event', 'Date', 'What it says', 'Amount (₹)', 'Source document', 'Source file', 'Source link',
  'How we know', 'AI-extracted', 'Auto-checked', 'Check applied', 'Human-reviewed', 'Note'];

export function timelineRows(w) {
  const yn = b => (b ? 'Yes' : 'No');
  const rows = w.events.map(e => [w.job, w.key, e.label, e.date || '', e.note || '', e.value ?? '', e.source.document || '', e.source.file || '', e.source.url || '',
    e.method || '', yn(e.review.ai_extracted), yn(e.review.auto_checked), e.review.check || '', yn(e.review.human_reviewed), e.confidence ? `confidence: ${e.confidence}` : '']);
  for (const m of w.missing) rows.push([w.job, w.key, `Not found: ${m.what.replace('_', ' ')}`, '', m.why, '', '', '', '', '', '', '', '', '', '']);
  return rows;
}

// How long between two ISO dates, in plain words: "1 yr 7 mo", "3 mo",
// "12 days". Null when either date is missing or the end comes first.
// The end day counts, as in a contract period: 21 Dec 2023 to 20 Dec 2026 is 3 yr.
export function span(a, b) {
  if (!a || !b || b < a) return null;
  const [y1, m1, d1] = a.split('-').map(Number);
  const e = new Date(Date.UTC(...b.split('-').map((v, i) => +v - (i === 1 ? 1 : 0))) + 864e5);
  const [y2, m2, d2] = [e.getUTCFullYear(), e.getUTCMonth() + 1, e.getUTCDate()];
  const mo = (y2 - y1) * 12 + (m2 - m1) - (d2 < d1 ? 1 : 0);
  if (mo < 1) {
    const days = Math.round((Date.UTC(y2, m2 - 1, d2) - Date.UTC(y1, m1 - 1, d1)) / 864e5);
    return `${days} day${days === 1 ? '' : 's'}`;
  }
  const y = Math.floor(mo / 12), m = mo % 12;
  return [y && `${y} yr`, m && `${m} mo`].filter(Boolean).join(' ');
}

const MISSING_TEXT = {
  sanction: 'Sanction order', tender: 'Tender', work_order: 'Work order', completion: 'Completion certificate', dlp: 'Repair period dates',
};

export async function vWork(p, main) {
  const key = p.parts.slice(1).join('/');
  const w = await get(workFile(key));
  const here = `#/work/${encodeURIComponent(key)}`;
  const from = p.query.get('from');
  setTitle(w.title);
  const [WL, M] = await Promise.all([get('wards.json'), get('meta.json').catch(() => ({}))]);
  const wname = k => WL.wards.find(x => x.key === k)?.name || k;
  const W = w.in_ward ? { name: wname(w.in_ward) } : null;
  const backWard = sessionStorage.getItem('lastWard');
  const back = backWard ? `<a class="backbar" href="${esc(backWard)}">${icon('back')}<span>Back to ward</span></a>` : `<a class="backbar" href="#/wards">${icon('back')}<span>Find your ward</span></a>`;

  const paidBills = w.events.filter(e => e.type === 'bill' && e.date);
  const maxBill = Math.max(1, ...paidBills.map(e => e.value || 0));
  const st = STATUS[w.status];

  // A repair period end date in the future is "runs to", whatever we know
  // about completion. "Ended" only for a date that has passed.
  // English gloss where the model gave one: "<Kannada> [<English>]".
  const gloss = x => { const m = /\[([^\]]+)\]?\s*$/.exec(x || ''); return m ? m[1] : x; };
  const originWhy = w => {
    if (w.sector !== 'roads') return 'We have not yet read who asked for works in this sector.';
    if (!w.origin.length) return w.sanction_read ? 'The sanction order we read does not say who asked for the work.' : 'We have not read a sanction order for this work.';
    return 'An AI reading of the sanction order; a person has not checked it. ' + w.origin.map(o => [o.reference && `The order cites: ${esc(gloss(o.reference))}.`, o.reason && `Reason given: "${esc(gloss(o.reason))}"`,
      o.source?.url ? `<a href="${esc(o.source.url)}" target="_blank" rel="noopener">${icon('doc')}${esc(o.source.document)}</a>` : ''].filter(Boolean).join(' ')).join(' ');
  };
  const dlpRuns = w.dlp_to && w.dlp_to >= TODAY;
  const dlpSay = !w.dlp_to ? 'Not known' : dlpRuns ? `Runs to ${niceDate(w.dlp_to)}` : `Ended ${niceDate(w.dlp_to)}`;
  const dlpWhy = !w.dlp_to ? (w.missing.some(m => m.what === 'dlp' && /not plausible/.test(m.why)) ? 'The dates read from the Road History sheet are not plausible, so we do not use them.' : 'No repair period dates found.')
    : `${w.dlp_source === 'calculated' ? 'Calculated from the completion date and the period in the agreement. Not printed on any document.' : 'Printed on the Road History sheet.'}${!w.finish ? ' We have no completion record for this work, so we cannot confirm when the period started.' : ''}`;
  const facts = `
  <dl class="facts">
    <div><dt>${icon('rupee')}Amount paid</dt><dd><b>${money(w.paid_rs)}</b><span>In ${w.bills} bill${w.bills === 1 ? '' : 's'}${w.unpaid_bills ? `, plus ${w.unpaid_bills} raised but not yet paid` : ''}. From BBMP payment records.</span></dd></div>
    <div><dt>${icon('person')}Contractor</dt><dd><b>${esc(w.contractor ? w.contractor + (w.contractor_cut ? '…' : '') : 'Not named on the bills')}</b><span>${
      w.contractor_from === 'match' ? 'The payment records cut this name. The full name is from other BBMP bills or documents that begin with the same letters.'
      : w.contractor_from ? `The payment records cut this name. Full name from this work's ${esc(w.contractor_from)}.`
      : w.contractor_cut ? 'The payment records cut this name. The full name is not in the documents we read.'
      : 'From BBMP payment records.'}</span></dd></div>
    <div><dt>${icon('tender')}Tender</dt><dd><b>${w.tender ? esc(w.tender.number) : 'Not linked'}</b><span>${w.tender
      ? `How we linked it: ${esc(w.tender.method || 'not recorded')}${w.tender.confidence ? ` (${esc(w.tender.confidence)} confidence)` : ''}. Our dataset names the winning bidder only, not the other bidders or their prices.`
      : 'We could not link this work to a tender. That does not show a tender was skipped: most BBMP documents do not print the tender number.'}
      ${learnLink(w.tender ? 'contractor-selection' : 'tender-exemptions', w.tender ? 'How a contractor is chosen' : 'When a work need not be tendered', here)}</span></dd></div>
    <div><dt>${icon('stamp')}Who asked for it</dt><dd><b>${w.origin.length ? esc(w.origin.map(o => o.label).join('; ')) : 'Not known'}</b><span>${originWhy(w)} ${learnLink('funding-and-approval', 'Who approves a work, and why', here)}</span></dd></div>
    <div><dt>${icon('done')}Completion</dt><dd><b>${w.finish ? niceDate(w.finish) : 'Not recorded'}</b><span>${w.finish ? 'From the completion certificate.' : 'We found no completion certificate date. Bills alone do not show whether the work was completed.'}</span></dd></div>
    <div><dt>${icon('repair')}Repair period</dt><dd><b>${dlpSay}</b><span>${dlpWhy} ${learnLink('repair-obligations-dlp', 'What a repair period means', here)}</span></dd></div>
  </dl>`;

  // Durations beside the end dates: arithmetic on the two dates shown, nothing more.
  const firstDate = t => w.events.find(e => e.type === t && e.date)?.date;
  const begun = firstDate('start'), dlpFrom = firstDate('dlp_from');
  const took = e => {
    const d = e.type === 'completion' ? span(begun, e.date) : e.type === 'dlp_to' ? span(dlpFrom, e.date) : null;
    if (!d) return '';
    return ` <span class="ev-dur">${e.type === 'completion' ? `${d} after work started` : `${d} after the repair period started`}</span>`;
  };
  const timeline = `
  <ol class="timeline">${w.events.map(e => {
    const bar = e.type === 'bill' && e.date && e.value ? `<span class="billbar" style="--w:${Math.max(2, Math.round(100 * e.value / maxBill))}%"></span>` : '';
    const src = e.source.url ? `<a href="${esc(e.source.url)}" target="_blank" rel="noopener">${icon('doc')}${esc(e.source.document)}</a>` : `<span>${esc(e.source.document || '')}</span>`;
    const future = e.date && e.date > TODAY ? ' (a future date)' : '';
    return `<li class="ev ev-${e.type}${e.date ? '' : ' nodate'}">
      <span class="ev-dot">${icon(EVENT_ICON[e.type] || 'calendar')}</span>
      <span class="ev-date">${e.date ? niceDate(e.date) + future + took(e) : e.type === 'bill' ? 'Not paid yet' : 'Date not known'}</span>
      <span class="ev-label">${esc(e.label)}${e.value ? ` <b>${money(e.value)}</b>` : ''}${e.package ? ' <span class="ev-pkg">Full package value</span>' : ''}</span>
      ${e.package ? `<span class="ev-note">This document covers ${e.package.works} works. The amount is not this work's spending. This work was paid ${money(w.paid_rs)}.</span>
      <span class="ev-note">Other works in this package:</span>
      <ul class="ev-pkg-list">${e.package.others.map(o => `<li><a href="#/work/${encodeURIComponent(o.key)}">${esc(o.job)}</a> ${esc(o.title || '')} · paid ${money(o.paid_rs)}</li>`).join('')}</ul>` : ''}
      ${bar}
      ${e.note ? `<span class="ev-note">${esc(e.note)}</span>` : ''}
      ${e.type === 'bill' ? '' : `<span class="ev-src">${src}</span>${review(e.review)}`}
    </li>`;
  }).join('')}</ol>
  ${w.missing.length ? `<section class="missing">${heading('h3', 'search', 'Looked for, not found')}<ul>${w.missing.map(m => `<li><b>${esc(MISSING_TEXT[m.what] || m.what)}</b>: ${esc(m.why)}.</li>`).join('')}</ul></section>` : ''}`;

  // Context beside the data.
  const ctx = [];
  const heads = w.budget_heads || [];
  if (heads.length) {
    const nag = heads.some(h => h.nagarothana);
    ctx.push(`<section>${heading('h3', 'rupee', 'Where the money came from')}<ul class="heads">${heads.map(h => `<li><b>${esc(h.code || '')}</b> ${esc(h.official || '')}${h.plain ? `<span>${esc(h.plain)}</span>` : ''}</li>`).join('')}</ul>
      ${learnLink('funding-and-approval', 'What a budget head is', here)}${nag ? ` ${learnLink('amrutha-nagarothana', 'About the Nagarothana scheme', here)}` : ''}</section>`);
  }

  const docs = (w.documents || []).filter(d => !d.looks_empty);
  const empties = (w.documents || []).length - docs.length;
  const byType = {};
  for (const d of docs) (byType[d.type] ||= []).push(d);
  const papers = docs.length ? `<ul class="docs">${Object.entries(byType).map(([t, ds]) => `<li><b>${esc(t)}</b> ${ds.slice(0, 6).map((d, i) => `<a href="${esc(d.url)}" target="_blank" rel="noopener" aria-label="${esc(t)}, ${ds.length > 1 ? `file ${i + 1} of ${ds.length}` : 'open the file'} (opens on BBMP's server)">${ds.length > 1 ? `file ${i + 1}` : 'open'}</a>`).join(' ')}${ds.length > 6 ? ` <small>and ${ds.length - 6} more</small>` : ''}</li>`).join('')}</ul>
    <p class="fine">Files open on BBMP's accounts server. Contractor identity papers (PAN, GST, licences) are not linked.</p>
    <p class="fine">If a file does not open, BBMP's server may be down or the file may be missing there.</p>${empties ? `<p class="fine">${empties} more ${empties === 1 ? 'file was' : 'files were'} listed but empty (a blank or placeholder upload), so ${empties === 1 ? 'it is' : 'they are'} not linked.</p>` : ''}` : `<p>No documents listed with the bills.</p>${empties ? `<p class="fine">${empties} ${empties === 1 ? 'file was' : 'files were'} listed but empty (a blank or placeholder upload), so ${empties === 1 ? 'it is' : 'they are'} not linked.</p>` : ''}`;

  const where = w.department ? `Recorded against a department (${esc(w.old_ward.name || 'not named')}), not a ward. It has no ward page.`
    : w.wards.length ? `Recorded in old ward ${esc(w.old_ward.name || w.old_ward.number)} (${w.old_ward.scheme}-ward map). ${w.in_ward && W ? `Most of that old ward (${Math.round(w.wards.find(x => x.ward === w.in_ward)?.pct ?? 90)}%) lies in ${esc(W.name)}. The work itself may be outside it.` : `That old ward now lies across ${w.wards.length} wards. We cannot tell which part of it the work was in.`}`
    : 'Ward not recorded.';
  const wardLinks = w.wards.length > 1 ? `<ul class="wardshare">${w.wards.map(x => `<li><a href="#/ward/${x.ward}">${esc(wname(x.ward))} <span>${Math.round(x.pct)}% of the old ward</span></a></li>`).join('')}</ul>` : '';

  // Three actions for a reader at the work: report a problem with the work to
  // BBMP Sahaaya, see photos (not yet), and send a photo (reviewed before use).
  const photoHref = SITE.photoForm && `${SITE.photoForm}${SITE.photoForm.includes('?') ? '&' : '?'}job=${encodeURIComponent(w.job)}&page=${encodeURIComponent(location.href)}`;
  const cta = `
      <div class="w-cta">
        ${SITE.sahaaya ? `<a class="btn" href="${esc(SITE.sahaaya)}" target="_blank" rel="noopener">${icon('repair')}<span>Report on Sahaaya (1533)</span></a>` : ''}
        ${photoHref ? `<a class="btn ghost" href="${esc(photoHref)}" target="_blank" rel="noopener">${icon('pin')}<span>Add a photo</span></a>`
          : `<button class="btn ghost" type="button" disabled>${icon('pin')}<span>Add a photo</span></button>`}
        <div class="w-photos"><b>Photos coming soon</b><span>Photos of completed work will be added.</span></div>
      </div>`;
  main.innerHTML = `
  <article class="page work-page">
    <header class="work-head">
      ${back}
      <p class="kicker"><span class="tag ${st.cls}">${icon(st.icon)}${st.label}</span><span class="tag">${icon(SECTOR_ICON[w.sector])}${SECTORS[w.sector]}</span></p>
      <h1>${esc(w.lake ? `${w.lake}: ` : '')}${esc(w.title)}</h1>
      <p class="jobline">Job number ${esc(w.job)}</p>
      <p class="place">${icon('pin')}<span><b>Where:</b> ${where}</span></p>
      ${wardLinks}
      ${w.key_warning ? `<p class="warn"><b>Note:</b> ${esc(w.key_warning)}</p>` : ''}
      <div class="toolbar">
        <button class="btn ghost small" id="xl" type="button">${icon('download')}<span>Download Excel</span></button>
        <button class="btn ghost small" id="sh" type="button">${icon('share')}<span>Share</span></button>
        <span class="fine">Excel: this work's timeline, with sources and review status.</span>
      </div>
      <p class="say" id="say" role="status"></p>
      ${cta}
    </header>
    ${journeyHtml(w, M.pace)}
    <div class="side">
      <section class="w-facts">${facts}</section>
      <section class="w-ctx">
        ${ctx.join('')}
      </section>
    </div>
    <section class="w-main">
      ${surfaceHtml(w)}
      ${heading('h2', 'calendar', 'What happened, in order')}
      <p class="hint">Under each step: where it comes from, and whether AI read it, a rule checked it, or a person checked it.${paidBills.length ? ` Bills come from BBMP payment records (${esc(reviewSay(w.events.find(e => e.type === 'bill').review).replace(/\.$/, ''))}). The bar under each bill shows its size against the largest.` : ''}</p>
      ${timeline}
      ${fold(`${icon('doc')}Source documents`, papers)}
      ${fold(`${icon('book')}About these sources`, `<p>Payments: BBMP IFMS bills. Bill data to 31 Oct 2026, as pulled 16 Nov. Documents: uploaded with the bills and read by an AI model. A person has checked a step only where the step says so. Tenders: KPPP, from the Tendersir copy.</p><p>This is not an audit. A missing document does not show wrongdoing.</p>`)}
      <p class="report">Something wrong on this page? <a class="textlink" data-report href="${esc(reportHref())}"${SITE.reportForm ? ' target="_blank" rel="noopener"' : ''}>Report an issue</a>. Quote job number ${esc(w.job)}.</p>
    </section>
  </article>`;

  main.querySelector('#sh').onclick = async () => { main.querySelector('#say').textContent = await share(w.title); };
  main.querySelector('#xl').onclick = () => {
    saveXlsx([{ name: 'Timeline', rows: [TIMELINE_HEAD, ...timelineRows(w)], widths: [15, 18, 22, 12, 34, 14, 26, 30, 50, 40, 12, 12, 30, 12, 50] }],
      `work-${w.key.replace('~', '_')}-${new Date().toISOString().slice(0, 10)}.xlsx`);
    main.querySelector('#say').textContent = 'Excel file saved.';
  };
}

// Remember the ward the reader came from, so "Back to ward" returns there.
window.addEventListener('hashchange', () => {
  if (location.hash.startsWith('#/ward/')) sessionStorage.setItem('lastWard', location.hash);
});
if (location.hash.startsWith('#/ward/')) sessionStorage.setItem('lastWard', location.hash);
