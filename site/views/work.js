import { get, workFile, esc, icon, money, niceDate, SECTORS, STATUS, ladder, fold, learnLink, share, setTitle } from '../ui.js';
import { saveXlsx } from '../xlsx.js';

export const TIMELINE_HEAD = ['Job number', 'Record key', 'Event', 'Date', 'What it says', 'Amount (₹)', 'Source document', 'Source file', 'Source link',
  'How we know', 'AI-extracted', 'Auto-checked', 'Check applied', 'Human-reviewed', 'Note'];

export function timelineRows(w) {
  const yn = b => (b ? 'Yes' : 'No');
  const rows = w.events.map(e => [w.job, w.key, e.label, e.date || '', e.note || '', e.value ?? '', e.source.document || '', e.source.file || '', e.source.url || '',
    e.method || '', yn(e.review.ai_extracted), yn(e.review.auto_checked), e.review.check || '', yn(e.review.human_reviewed), e.confidence ? `confidence: ${e.confidence}` : '']);
  for (const m of w.missing) rows.push([w.job, w.key, `Not found: ${m.what.replace('_', ' ')}`, '', m.why, '', '', '', '', '', '', '', '', '', '']);
  return rows;
}

const MISSING_TEXT = {
  sanction: 'Sanction order', tender: 'Tender', work_order: 'Work order', completion: 'Completion certificate', dlp: 'Repair-guarantee dates',
};

export async function vWork(p, main) {
  const key = p.parts.slice(1).join('/');
  const w = await get(workFile(key));
  const here = `#/work/${encodeURIComponent(key)}`;
  const from = p.query.get('from');
  setTitle(w.title);
  const WL = await get('wards.json');
  const wname = k => WL.wards.find(x => x.key === k)?.name || k;
  const W = w.in_ward ? { name: wname(w.in_ward) } : null;
  const backWard = sessionStorage.getItem('lastWard');
  const back = backWard ? `<a class="backbar" href="${esc(backWard)}">${icon('back')}<span>Back to ward</span></a>` : `<a class="backbar" href="#/">${icon('back')}<span>Find your area</span></a>`;

  const paidBills = w.events.filter(e => e.type === 'bill' && e.date);
  const maxBill = Math.max(1, ...paidBills.map(e => e.value || 0));
  const st = STATUS[w.status];

  const facts = `
  <dl class="facts">
    <div><dt>Amount paid</dt><dd><b>${money(w.paid_rs)}</b><span>in ${w.bills} bill${w.bills === 1 ? '' : 's'}${w.unpaid_bills ? `, and ${w.unpaid_bills} raised but not yet paid` : ''}. From the payment records.</span></dd></div>
    <div><dt>Contractor</dt><dd><b>${esc(w.contractor || 'Not named on the bills')}</b><span>From the payment records.</span></dd></div>
    <div><dt>Completion</dt><dd><b>${w.finish ? niceDate(w.finish) : 'Not known'}</b><span>${w.finish ? 'From the completion certificate.' : 'We found no completion certificate date. Bills alone do not show the work was finished.'}</span></dd></div>
    <div><dt>Repair guarantee</dt><dd><b>${w.dlp_to ? (w.status === 'guarantee' ? `Runs to ${niceDate(w.dlp_to)}` : `Ended ${niceDate(w.dlp_to)}`) : 'Not known'}</b><span>${w.dlp_to ? (w.dlp_source === 'calculated' ? 'Calculated from the completion date and the agreement. Not printed on any document.' : 'Printed on the Road History sheet.') : 'No guarantee dates found.'} ${learnLink('repair-obligations-dlp', 'What this means', here)}</span></dd></div>
  </dl>`;

  const timeline = `
  <ol class="timeline">${w.events.map(e => {
    const bar = e.type === 'bill' && e.date && e.value ? `<span class="billbar" style="--w:${Math.max(2, Math.round(100 * e.value / maxBill))}%"></span>` : '';
    const src = e.source.url ? `<a href="${esc(e.source.url)}" target="_blank" rel="noopener">${icon('doc')}${esc(e.source.document)}</a>` : `<span>${esc(e.source.document || '')}</span>`;
    return `<li class="ev ev-${e.type}${e.date ? '' : ' nodate'}">
      <span class="ev-date">${e.date ? niceDate(e.date) : 'Not paid yet'}</span>
      <span class="ev-label">${esc(e.label)}${e.value ? ` <b>${money(e.value)}</b>` : ''}</span>
      ${bar}
      ${e.note ? `<span class="ev-note">${esc(e.note)}</span>` : ''}
      ${e.type === 'bill' ? '' : `<span class="ev-src">${src}${ladder(e.review)}</span>`}
    </li>`;
  }).join('')}</ol>
  ${w.missing.length ? `<div class="missing"><h3>Not found in our records</h3><ul>${w.missing.map(m => `<li><b>${esc(MISSING_TEXT[m.what] || m.what)}</b>: ${esc(m.why)}.</li>`).join('')}</ul></div>` : ''}`;

  // Context beside the data.
  const ctx = [];
  ctx.push(`<div class="ctx"><h3>Who else bid?</h3><p>${w.tender ? 'The KPPP record names the winning bidder only. It does not list the other bidders or their prices.' : 'We have not linked this work to a tender, so we cannot say who bid.'}</p>${learnLink('contractor-selection', 'How a contractor is chosen', here)}</div>`);
  ctx.push(`<div class="ctx"><h3>${w.tender ? 'The tender' : 'Can a work skip tendering?'}</h3><p>${w.tender
    ? `Linked to tender <b>${esc(w.tender.number)}</b>. How we linked it: ${esc(w.tender.method || 'not recorded')}${w.tender.confidence ? ` (${esc(w.tender.confidence)} confidence)` : ''}.`
    : 'We could not link this work to a tender. That does not show a tender was skipped: most BBMP documents do not print the tender number.'}</p>${learnLink(w.tender ? 'tendering-process' : 'tender-exemptions', w.tender ? 'How tendering works' : 'When a work need not be tendered', here)}</div>`);
  const heads = w.budget_heads || [];
  if (heads.length) {
    const nag = heads.some(h => h.nagarothana);
    ctx.push(`<div class="ctx"><h3>Where the money came from</h3><ul class="heads">${heads.map(h => `<li><b>${esc(h.code || '')}</b> ${esc(h.official || '')}${h.plain ? `<span>${esc(h.plain)}</span>` : ''}</li>`).join('')}</ul>
      ${learnLink('funding-and-approval', 'What a budget head is', here)}${nag ? ` ${learnLink('amrutha-nagarothana', 'About the Nagarothana scheme', here)}` : ''}</div>`);
  }

  const docs = (w.documents || []).filter(d => !d.looks_empty);
  const byType = {};
  for (const d of docs) (byType[d.type] ||= []).push(d);
  const papers = docs.length ? `<ul class="docs">${Object.entries(byType).map(([t, ds]) => `<li><b>${esc(t)}</b> ${ds.slice(0, 6).map((d, i) => `<a href="${esc(d.url)}" target="_blank" rel="noopener">${ds.length > 1 ? `file ${i + 1}` : 'open'}</a>`).join(' ')}${ds.length > 6 ? ` <small>and ${ds.length - 6} more</small>` : ''}</li>`).join('')}</ul>
    <p class="fine">Files open on BBMP's accounts server. Contractor identity papers (PAN, GST, licences) are not linked.</p>` : '<p>No papers listed with the bills.</p>';

  const where = w.department ? `Recorded against a department (${esc(w.old_ward.name || 'not named')}), not a ward.`
    : w.wards.length ? `Recorded in old ward ${esc(w.old_ward.name || w.old_ward.number)} (${w.old_ward.scheme}-ward map). ${w.in_ward && W ? `It lies in ${esc(W.name)}.` : `That old ward now lies in ${w.wards.length} wards.`}`
    : 'Ward not recorded.';
  const wardLinks = w.wards.length > 1 ? `<ul class="wardshare">${w.wards.map(x => `<li><a href="#/ward/${x.ward}">${esc(wname(x.ward))} <span>${Math.round(x.pct)}%</span></a></li>`).join('')}</ul>` : '';

  main.innerHTML = `
  <article class="page work">
    ${back}
    <p class="kicker"><span class="sx ${st.cls}"></span>${st.label}. ${SECTORS[w.sector]}.</p>
    <h1>${esc(w.lake ? `${w.lake}: ` : '')}${esc(w.title)}</h1>
    <p class="jobline">Job ${esc(w.job)}. ${where}</p>
    ${wardLinks}
    ${w.key_warning ? `<p class="warn">${esc(w.key_warning)}</p>` : ''}
    ${facts}
    <h2 class="sec">What happened, in order</h2>
    <p class="hint">Each line shows where it comes from and how far it has been checked: <span class="ladder-key">${ladder({ ai_extracted: true }, { words: false })} read</span> <span class="ladder-key">${ladder({ ai_extracted: true, auto_checked: true, check: 'a rule' }, { words: false })} rule-checked</span> <span class="ladder-key">${ladder({ ai_extracted: true, auto_checked: true, human_reviewed: true }, { words: false })} person-checked</span></p>
    ${paidBills.length ? `<p class="hint">Bills come from BBMP's payment records ${ladder(w.events.find(e => e.type === 'bill').review)}. The bar under each bill shows its size against the largest.</p>` : ''}
    ${timeline}
    <h2 class="sec">Questions about this work</h2>
    ${ctx.join('')}
    ${fold('Payments and source papers', papers)}
    ${fold('Sources and review status', `<p>Payments: BBMP IFMS bills, to 31 Jul 2026. Documents: uploaded with the bills and read by a model; nothing on this page has been checked by a person unless its line says so. Tenders: KPPP, via the Tendersir copy.</p><p>This is not an audit. A missing paper is not evidence of wrongdoing.</p>`)}
    <div class="toolbar">
      <button class="btn" id="sh" type="button">${icon('share')}<span>Share this work</span></button>
      <button class="btn ghost" id="xl" type="button">${icon('download')}<span>Excel</span></button>
    </div>
    <p class="say" id="say" role="status"></p>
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
