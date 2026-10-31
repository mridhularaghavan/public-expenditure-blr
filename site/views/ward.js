import { get, workFile, esc, icon, money, niceDate, monthYear, CORPS, SECTORS, STATUS, fold, learnLink, share, setTitle, backBar } from '../ui.js';
import { saveXlsx } from '../xlsx.js';
import { timelineRows, TIMELINE_HEAD } from './work.js';

const NOUN = { roads: 'road', parks: 'park', lakes: 'lake' };

const SECTIONS = [
  ['guarantee', 'Repair guarantee still running', 'Finished works the contractor must still repair at their own cost.'],
  ['finished', 'Finished', 'A completion certificate gives the finish date.'],
  ['paid', 'Paid, finish not recorded', 'Bills were paid. We found no completion date. A payment does not show the work was finished.'],
];

export async function vWard(p, main) {
  const key = p.parts[1];
  const W = await get(`ward/${key}.json`);
  const sector = SECTORS[p.parts[2]] ? p.parts[2] : (['roads', 'parks', 'lakes'].find(s => W.sectors[s]) || 'roads');
  const here = `#/ward/${key}/${sector}`;
  setTitle(`${W.name}, ward ${W.id}`);
  const rows = W.works.filter(w => w.sector === sector);
  const own = rows.filter(w => w.in_ward), near = rows.filter(w => !w.in_ward);
  const sum = a => a.reduce((t, w) => t + w.paid_rs, 0);
  const view = p.query.get('view') === 'map' ? 'map' : 'list';

  const head = `
  <header class="wardhead">
    ${backBar('#/', 'Change area')}
    <h1 class="wardname">${esc(W.name)}</h1>
    ${W.name_kn ? `<p class="kn" lang="kn">${esc(W.name_kn)}</p>` : ''}
    <p class="wardmeta">Ward ${W.id} of ${esc(CORPS[W.corp])} corporation${W.ac ? `. Assembly constituency: ${esc(W.ac)}` : ''}.</p>
  </header>`;

  const oldFold = fold(`Where these records come from`, `
    <p>Bills name the ward in use when the work was ordered: an old ward on the 198, 243 or 225-ward map. This ward was drawn in 2025. It takes land from these old wards:</p>
    <ul class="oldwards">${W.old_wards.filter(o => o.pct_of_new >= 2).map(o => `
      <li><span class="ow-name">${esc(o.name)} <small>old ward ${o.number}, ${o.scheme}-ward map</small></span>
      <span class="bar" aria-hidden="true"><i style="width:${Math.min(100, o.pct_of_new)}%"></i></span>
      <span class="ow-pct">${Math.round(o.pct_of_new)}% of this ward</span></li>`).join('')}</ul>
    <p>A work recorded in an old ward that now lies across several wards is listed on each of them, with the share of the old ward that lies here. We cannot say which part of the old ward it was in. Its money is not added to any one ward's total.</p>`);

  const tabs = `<nav class="sectors" aria-label="Sector">${Object.entries(SECTORS).map(([s, label]) => {
    const n = W.sectors[s]?.works || 0;
    return `<a href="#/ward/${key}/${s}" ${s === sector ? 'aria-current="page"' : ''}>${label}<small>${n}</small></a>`;
  }).join('')}</nav>`;

  const list = SECTIONS.map(([st, title, why]) => {
    const a = rows.filter(w => w.status === st);
    const body = a.length ? `<p class="why">${why}</p><ul class="works">${a.map(row).join('')}</ul>`
      : `<p class="why">None recorded for this ward.</p>`;
    return fold(`<span class="sx ${STATUS[st].cls}"></span>${title}<span class="count">${a.length}<small>${a.length ? money(sum(a), { short: true }) : ''}</small></span>`,
      body + (st === 'guarantee' ? `<p>${learnLink('repair-obligations-dlp', 'What a repair guarantee means', here)}</p>` : ''),
      { open: st !== 'paid' && a.length > 0 && a.length <= 8, cls: 'section' });
  }).join('');

  const comingCorp = W.corp;
  main.innerHTML = `
  <section class="page ward">
    ${head}
    ${tabs}
    <div class="totals">
      <p><b>${money(sum(rows))}</b> paid for ${rows.length} ${NOUN[sector]} work${rows.length === 1 ? '' : 's'} recorded in old wards that overlap this ward.</p>
      ${own.length ? `<p>${own.length} of them sit fully in this ward (${money(sum(own))}).</p>` : `<p>None of them can be placed in this ward alone: every old ward here also lies in other wards.</p>`}
    </div>
    ${oldFold}
    <div class="toolbar">
      <div class="seg" role="group" aria-label="Show as">
        <a href="${here}" ${view === 'list' ? 'aria-current="true"' : ''}>${icon('list')}List</a>
        <a href="${here}?view=map" ${view === 'map' ? 'aria-current="true"' : ''}>${icon('map')}Map</a>
      </div>
      <button class="btn ghost small" id="xl" type="button">${icon('download')}<span>Excel</span></button>
      <button class="btn ghost small" id="sh" type="button" aria-label="Share">${icon('share')}</button>
    </div>
    <p class="say" id="say" role="status"></p>
    ${view === 'map' ? '<div id="wardmap" class="wardmap" aria-label="Map of this ward"></div><p class="fine">The outline is the 2025 ward. Works appear on the map only where a Road History sheet gives their line. Most works are known only to the ward.</p>' : ''}
    ${rows.length ? list : `<p class="empty">No ${NOUN[sector]} works are recorded in the old wards that overlap this ward. Try another sector, or look at <a href="#/big">the city</a>.</p>`}
    ${sector === 'roads' ? `<p class="aside">Why do road works include drains? ${learnLink('what-counts-as-road-work', 'What counts as a road work', here)}</p>` : ''}
    <a class="card coming" href="#/coming/${comingCorp}">
      <span><b>Coming up in ${esc(CORPS[comingCorp])}</b><br>Works awarded in the last six months, with the time allowed to build them. Shown for the corporation, because tenders do not reliably name a ward.</span>${icon('next')}</a>
  </section>`;

  main.querySelector('#sh').onclick = async () => { main.querySelector('#say').textContent = await share(`${W.name}: public works`); };
  main.querySelector('#xl').onclick = () => wardExcel(W, main.querySelector('#say'));
  if (view === 'map') import('../map.js').then(m => m.wardMap(main.querySelector('#wardmap'), W, rows));
}

function row(w) {
  const where = w.in_ward ? 'In this ward' : `Old ward ${esc(w.old_ward.name || w.old_ward.number)}: ${Math.round(w.share)}% of it lies here`;
  const when = w.status === 'guarantee' ? `Repair guarantee to ${niceDate(w.dlp_to)}${w.dlp_source === 'calculated' ? ' (calculated)' : ''}`
    : w.finish ? `Finished ${monthYear(w.finish)}` : '';
  return `<li><a href="#/work/${encodeURIComponent(w.key)}">
    <span class="w-title">${esc(w.lake ? `${w.lake}: ` : '')}${esc(w.title)}</span>
    <span class="w-money">${money(w.paid_rs, { short: true })}</span>
    <span class="w-sub">${esc(w.contractor || 'Contractor not named')}${when ? `. ${when}` : ''}</span>
    <span class="w-where">${where}</span></a></li>`;
}

async function wardExcel(W, say) {
  say.textContent = 'Preparing the file…';
  const works = [];
  for (let i = 0; i < W.works.length; i += 12) {
    works.push(...await Promise.all(W.works.slice(i, i + 12).map(w => get(workFile(w.key)).catch(() => null))));
    say.textContent = `Preparing the file… ${Math.min(i + 12, W.works.length)} of ${W.works.length} works`;
  }
  const byKey = Object.fromEntries(works.filter(Boolean).map(w => [w.key, w]));
  const head = ['Job number', 'Record key', 'Sector', 'Name of work', 'Status', 'Contractor', 'Paid (₹, gross)', 'Bills paid', 'Bills not yet paid',
    'Completion date', 'Repair guarantee ends', 'Guarantee date source', 'Tender number', 'Tender link method', 'Tender link confidence',
    'Recorded ward (on the bills)', 'Ward map of the record', 'In this ward', 'Share of the old ward in this ward (%)', 'Not found in our records', 'Link'];
  const base = location.href.split('#')[0];
  const rows = W.works.map(r => {
    const w = byKey[r.key] || {};
    return [r.job, r.key, SECTORS[r.sector], w.title || r.title, STATUS[r.status].label, r.contractor || '', r.paid_rs, w.bills ?? '', w.unpaid_bills ?? '',
      r.finish || '', r.dlp_to || '', r.dlp_source || '', w.tender?.number || '', w.tender?.method || '', w.tender?.confidence || '',
      r.old_ward.name || r.old_ward.number || '', r.old_ward.scheme === 'special' ? 'Department' : `${r.old_ward.scheme}-ward map`,
      r.in_ward ? 'Yes' : 'Partly', r.share, (w.missing || []).map(m => m.why).join('; '), `${base}#/work/${encodeURIComponent(r.key)}`];
  });
  const tl = W.works.flatMap(r => byKey[r.key] ? timelineRows(byKey[r.key]) : []);
  saveXlsx([
    { name: 'Works', rows: [head, ...rows], widths: [15, 18, 8, 60, 22, 30, 14, 8, 8, 12, 12, 12, 34, 40, 10, 24, 14, 8, 10, 50, 50] },
    { name: 'Timeline', rows: [TIMELINE_HEAD, ...tl], widths: [15, 18, 22, 12, 34, 14, 26, 30, 50, 40, 12, 12, 30, 12, 50] },
    { name: 'About', freeze: false, widths: [26, 110], rows: [
      ['Public works in Bengaluru'], [`${W.name}, ward ${W.id}, ${CORPS[W.corp]}`], [`Downloaded ${new Date().toISOString().slice(0, 10)}.`], [''],
      ['Works', 'Works recorded in old wards that overlap this 2025 ward. A work in an old ward that lies across several wards appears in each of their files. Do not add ward files together.'],
      ['Paid', 'Gross amount of bills with a payment date, in rupees. Bills run to 31 Jul 2026.'],
      ['Status', 'Repair guarantee running: completion date and a guarantee end date on or after the download date. Finished: a completion certificate date. Paid, finish not recorded: bills only. A payment does not show the work was finished.'],
      ['Review columns', 'Each timeline row says whether a model read it from a scan (AI-extracted), whether a rule checked it (Auto-checked, with the rule), and whether a person checked it (Human-reviewed). These apply to that row only.'],
      ['Tender', 'A blank tender number means we did not link one. It does not mean the work skipped tendering.'],
      ['Sources', 'BBMP IFMS bills and uploaded documents; KPPP tenders (Tendersir copy); ward maps from OpenCity and DataMeet.'],
      ['Not an audit', 'A missing paper is not evidence of wrongdoing.']] },
  ], `ward-${W.key}-${new Date().toISOString().slice(0, 10)}.xlsx`);
  say.textContent = 'Excel file saved.';
}
