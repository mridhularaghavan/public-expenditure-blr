import { get, workFile, esc, icon, money, niceDate, monthYear, daysWords, CORPS, SECTORS, STATUS, TODAY, repairRunning, sectorOf, fold, learnLink, share, setTitle, backBar, reviewSay, awardWindow, SECTOR_ICON, heading } from '../ui.js';
import { saveXlsx } from '../xlsx.js';
import { timelineRows, TIMELINE_HEAD } from './work.js';

// A ward is read by time first, then by sector.
//   past     works with bills: completed, or paid with completion not recorded
//   present  repair obligations running now. Not construction.
//   future   awarded works, shown for the whole corporation
const TIMES = {
  past: ['Past', 'Paid works', 'past'],
  present: ['Present', 'Repair periods running', 'repair'],
  future: ['Future', 'Awarded, whole corporation', 'future'],
};
const SHOW = 20;   // rows per group before "Show all"

const SORTS = {
  paid: ['Largest payment first', (a, b) => b.paid_rs - a.paid_rs],
  recent: ['Most recent completion first', (a, b) => (b.finish || b.dlp_to || '').localeCompare(a.finish || a.dlp_to || '') || b.paid_rs - a.paid_rs],
  name: ['Name of work, A to Z', (a, b) => a.title.localeCompare(b.title)],
};
const ending = (until, from = TODAY) => until && until >= from;

export async function vWard(p, main) {
  const key = p.parts[1];
  // Award data failing to load must read as an error, never as zero awards.
  const [W, C] = await Promise.all([get(`ward/${key}.json`), get('coming.json').catch(() => null)]);
  // Old links: #/ward/<key>/<sector> meant the past view of that sector.
  let [time, sector] = [p.parts[2], p.parts[3]];
  if (SECTORS[time]) [time, sector] = ['past', time];
  if (!TIMES[time]) time = 'past';
  if (!SECTORS[sector]) sector = 'all';
  const sort = SORTS[p.query.get('sort')] ? p.query.get('sort') : 'paid';
  const route = (t = time, s = sector) => `#/ward/${key}/${t}/${s}`;
  const here = route();
  setTitle(`${W.name}, ward ${W.id}`);

  const inSector = w => sector === 'all' || w.sector === sector;
  const all = W.works;
  const rows = all.filter(inSector);
  const completed = w => w.status === 'guarantee' || w.status === 'finished';
  const awarded = C ? (C.corporations[W.corp] || []) : [];
  const future = awarded.filter(t => sector === 'all' || t.sectors.some(s => sectorOf(s) === sector));
  const present = rows.filter(repairRunning);
  const count = { past: rows.length, present: present.length, future: C ? future.length : 'not loaded' };
  const sum = a => a.reduce((t, w) => t + w.paid_rs, 0);

  // ---- head and cross-sector summary ----
  const own = all.filter(w => w.in_ward), near = all.filter(w => !w.in_ward);
  const n = (list, where) => list.length
    ? `<b>${list.length} work${list.length === 1 ? '' : 's'}, ${money(sum(list), { short: true })},</b> ${list.length === 1 ? 'comes' : 'come'} from old wards ${where}`
    : `No work comes from old wards ${where.split(',')[0].replace(/\.$/, '')}.`;
  const oldList = `
    <ul class="oldwards">${W.old_wards.filter(o => o.pct_of_new >= 2).map(o => `
      <li><span class="ow-name">${esc(o.name)} <small>old ward ${o.number}, ${o.scheme}-ward map</small></span>
      <span class="ow-pct">${Math.round(o.pct_of_new)}% of this ward</span>
      <span class="bar" aria-hidden="true"><i style="width:${Math.min(100, o.pct_of_new)}%"></i></span></li>`).join('')}</ul>
    <p>An old ward counts as "mostly in this ward" when 90% or more of its area lies here. A work in an old ward is listed on every new ward that old ward overlaps. Bills do not say which part of the old ward the work was in.</p>`;
  const head = `
  <header class="wardhead">
    ${backBar('#/', 'Change ward')}
    <h1 class="wardname">${esc(W.name)}</h1>
    ${W.name_kn ? `<p class="kn" lang="kn">${esc(W.name_kn)}</p>` : ''}
    <p class="wardmeta">Ward ${W.id}, ${esc(CORPS[W.corp])}${W.ac ? `. Assembly constituency ${esc(W.ac)}` : ''}. Drawn in 2025.</p>
    <dl class="stats">
      <div><dt>${icon('list')}Works on record</dt><dd>${all.length}</dd></div>
      <div><dt>${icon('rupee')}Paid</dt><dd>${money(sum(all), { short: true })}</dd></div>
      <div><dt>${icon('repair')}Repair periods running</dt><dd>${all.filter(repairRunning).length}</dd></div>
      <div><dt>${icon('future')}Awarded in ${esc(CORPS[W.corp].replace('Bengaluru ', ''))}</dt><dd>${C ? awarded.length : '–'}</dd></div>
    </dl>
    <p class="wardlede">Bills name an old ward, not this one. ${n(own, 'mostly in this ward.')} ${n(near, 'that only partly overlap it, so some of that money was spent elsewhere.')}</p>
    <details class="fold oldfold"><summary><span>${icon('ward')}Which old wards make up this ward</span><svg class="chev" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.6"/></svg></summary>
      <div class="fold-body">${oldList}</div></details>
    <div class="toolbar wardacts">
      <button class="btn ghost small" id="xl" type="button">${icon('download')}<span>Download Excel</span></button>
      <button class="btn ghost small" id="sh" type="button">${icon('share')}<span>Share</span></button>
      <span class="fine">Excel: all sectors, past, present and awarded works.</span>
    </div>
    <p class="say" id="say" role="status"></p>
  </header>`;

  const timenav = `<nav class="timenav pills" aria-label="Time">${Object.entries(TIMES).map(([t, [label, sub, ic]]) =>
    `<a href="${route(t)}" ${t === time ? 'aria-current="page"' : ''}>${icon(ic)}<b>${label}</b><span class="sub">${sub.toLowerCase()}</span><small>${count[t]}</small></a>`).join('')}</nav>`;

  const secCount = s => {
    const f = w => s === 'all' || w.sector === s;
    if (time === 'future' && !C) return '–';
    if (time === 'future') return awarded.filter(t => s === 'all' || t.sectors.some(x => sectorOf(x) === s)).length;
    if (time === 'present') return all.filter(f).filter(repairRunning).length;
    return all.filter(f).length;
  };
  const chips = `<nav class="chips" aria-label="Sector">${[['all', 'All sectors'], ...Object.entries(SECTORS)].map(([s, label]) => {
    const n = secCount(s);
    return `<a href="${route(time, s)}${time !== 'future' && sort !== 'paid' ? `?sort=${sort}` : ''}" ${s === sector ? 'aria-current="page"' : ''} class="${n ? '' : 'off'}">${SECTOR_ICON[s] ? icon(SECTOR_ICON[s]) : ''}${label} <small>${n}</small></a>`;
  }).join('')}</nav>`;
  const sorter = time === 'future' ? '' : `<label class="sort">Sort <select id="sort">${Object.entries(SORTS).map(([k, [t]]) => `<option value="${k}" ${k === sort ? 'selected' : ''}>${t}</option>`).join('')}</select></label>`;

  // ---- the selected view ----
  const noun = sector === 'all' ? '' : `${SECTORS[sector].toLowerCase().replace(/s$/, '')} `;
  let body;
  if (time === 'past') {
    body = group('Completed', 'finished', rows.filter(completed),
      `A completion certificate gives a completion date.`, sort)
      + group('Paid, completion not recorded', 'paid', rows.filter(w => !completed(w)),
        `Bills were paid, but we found no completion record. A payment does not show that the work was completed. It does not show that the work was left unfinished either.`, sort)
      + (sector === 'roads' || sector === 'all' ? `<p class="note">Road works here include packages that also cover drains and footpaths. ${learnLink('what-counts-as-road-work', 'What we count as a road work', here)}</p>` : '');
  } else if (time === 'present') {
    body = `
      <p class="note">A repair period (defect liability period) is not construction. The work has been completed and handed over. Until the date shown, the contractor must repair defects at their own cost. ${learnLink('repair-obligations-dlp', 'Who must fix a work after it is completed', here)}</p>
      <p class="note"><b>Construction in progress:</b> our records do not show which works are being built now, so we list none as under construction.</p>`
      + group('Completed, repair period running', 'guarantee', present.filter(completed),
        `Completion is recorded, and the repair period ends today or later.`, sort)
      + group('Repair period recorded, completion not recorded', 'paid', present.filter(w => !completed(w)),
        `A document gives a repair period that ends today or later, but we found no completion record for these works.`, sort, true);
  } else {
    body = C ? futureView(W, future, C, here, noun)
      : '<p class="empty error">The awarded-works data did not load. Reload the page to try again. This does not mean no works were awarded.</p>';
  }

  // ---- supporting context: map and explainers ----
  const side = `
  <aside class="side">
    <section>
      <details class="fold mapfold" id="mapfold">
        <summary><span>${icon('map')} Map of this ward</span><svg class="chev" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.6"/></svg></summary>
        <div class="wardpic" id="wardpic"><p class="loading">Drawing the ward…</p></div>
        <p class="mapsay" id="mapsay">The 2025 ward outline, with neighbouring wards.</p>
        <a class="textlink" href="${here}?view=map">Open a zoomable map</a>
      </details>
    </section>
  </aside>`;
  const background = `
  <aside class="side wardbg">
    <section>
      ${heading('h3', 'book', 'Background')}
      <ul class="links">
        <li><a href="#/how/repair-obligations-dlp?from=${encodeURIComponent(here)}">${icon('repair')}<span>Who must fix a work after it is completed</span>${icon('next')}</a></li>
        <li><a href="#/how/tendering-process?from=${encodeURIComponent(here)}">${icon('tender')}<span>How a work is tendered</span>${icon('next')}</a></li>
        <li><a href="#/how/funding-and-approval?from=${encodeURIComponent(here)}">${icon('rupee')}<span>Who paid for a work, and who approved it</span>${icon('next')}</a></li>
      </ul>
    </section>
  </aside>`;

  const view = p.query.get('view') === 'map';
  main.innerHTML = `
  <section class="page ward">
    <div class="cols wardtop">
      ${head}
      ${side}
    </div>
    <div class="records">
      ${timenav}
      <div class="filters">${chips}${sorter}</div>
      ${view ? '<div id="wardmap" class="wardmap" aria-label="Zoomable map of this ward"></div><p class="fine">A work appears on this map only where its Road History sheet gives its line. Most works are known only to the ward.</p>' : ''}
      ${body}
    </div>
    ${background}
  </section>`;

  main.querySelector('#sort')?.addEventListener('change', e => { location.hash = `${here}?sort=${e.target.value}`; });
  main.querySelectorAll('.more').forEach(b => b.addEventListener('click', () => {
    b.previousElementSibling.querySelectorAll('li[hidden]').forEach(li => { li.hidden = false; });
    b.remove();
  }));
  main.querySelector('#sh').onclick = async () => { main.querySelector('#say').textContent = await share(`${W.name}: public works`); };
  main.querySelector('#xl').onclick = () => wardExcel(W, awarded, C, main.querySelector('#say'));
  if (view) import('../map.js').then(m => { m.wardMap(main.querySelector('#wardmap'), W, rows); main.querySelector('#wardmap').scrollIntoView(); });

  // The map is supporting detail: open beside the records on a wide screen,
  // one tap away on a phone.
  const mf = main.querySelector('#mapfold');
  if (matchMedia('(min-width:960px)').matches) mf.open = true;
  let drawn = false;
  const draw = async () => {
    if (drawn || !mf.open) return;
    drawn = true;
    const [shapes, lines, { wardCard }] = await Promise.all([get('wardshapes.json'), get(`lines/${key}.json`).catch(() => ({})), import('../svgmap.js')]);
    const pic = main.querySelector('#wardpic');
    if (!pic?.isConnected) return;
    const byJob = Object.fromEntries(rows.map(r => [r.job, r]));
    const { svg, drawn: n } = wardCard(shapes, key, lines, job => byJob[job] ? (repairRunning(byJob[job]) ? 'guarantee' : 'road') : null);
    pic.innerHTML = svg || '<p class="hint">No outline for this ward.</p>';
    main.querySelector('#mapsay').innerHTML = n
      ? `<span class="key"><i class="k-road"></i>${n} of ${rows.length} works drawn from their Road History sheet</span>${rows.some(r => repairRunning(r) && lines[r.job]) ? '<span class="key"><i class="k-guarantee"></i>repair period running</span>' : ''}`
      : `The 2025 ward outline. None of these works has a mapped line. They are known only to the ward.`;
  };
  mf.addEventListener('toggle', draw);
  draw();
}

// One group of works, split by how sure we are that they lie in this ward.
function group(title, st, list, why, sort, quiet = false) {
  if (!list.length && quiet) return '';
  const sorted = [...list].sort(SORTS[sort][1]);
  const inW = sorted.filter(w => w.in_ward), out = sorted.filter(w => !w.in_ward);
  const part = (h, a) => a.length ? `<p class="where-h">${h} (${a.length})</p>
    <ul class="works wtable">${HEAD}${a.map((w, i) => row(w, i >= SHOW)).join('')}</ul>${a.length > SHOW ? `<button class="btn ghost small more" type="button">Show all ${a.length}</button>` : ''}` : '';
  return `<section class="group">
    <h3 class="sh"><span class="tile ${STATUS[st].cls}">${icon(STATUS[st].icon)}</span><span>${esc(title)}</span><span class="n">${list.length} works${list.length ? `, ${money(list.reduce((t, w) => t + w.paid_rs, 0), { short: true })} paid` : ''}</span></h3>
    <p>${why}</p>
    ${list.length ? part('From old wards mostly in this ward', inW) + part('From old wards that partly overlap this ward', out) : '<p class="empty">None recorded.</p>'}
  </section>`;
}

// Column heads for the works table. Hidden on a phone, where each row is a card.
const HEAD = `<li class="wt-head" aria-hidden="true"><span>Job number</span><span>Work</span><span>Contractor</span><span>Status</span><span class="r">Paid</span></li>`;

function row(w, hidden) {
  const ow = w.old_ward.scheme === 'special' ? esc(w.old_ward.name || 'Department')
    : `${esc(w.old_ward.name || w.old_ward.number)} <span class="dim">(${esc(w.old_ward.scheme)}-ward map, ${Math.round(w.share)}% in this ward)</span>`;
  const src = w.dlp_source === 'calculated' ? ' (calculated)' : '';
  const running = repairRunning(w);
  const [cls, label] = running ? ['st-guarantee', 'Repair period running']
    : w.finish ? ['st-finished', 'Completed'] : ['st-paid', 'Completion not recorded'];
  const when = running ? [w.finish ? `Completed ${monthYear(w.finish)}` : '', `Repair to ${niceDate(w.dlp_to)}${src}`].filter(Boolean).join('. ') : monthYear(w.finish);
  return `<li${hidden ? ' hidden' : ''}><a class="wt" href="#/work/${encodeURIComponent(w.key)}">
    <span class="wt-job">${esc(w.job)}</span>
    <span class="wt-work">
      <span class="w-title">${esc(w.lake ? `${w.lake}: ` : '')}${esc(w.title)}</span>
      <span class="wt-meta"><span class="wt-sec">${icon(SECTOR_ICON[w.sector])}${SECTORS[w.sector]}</span><span>Old ward: ${ow}</span></span>
    </span>
    <span class="wt-con"><span class="lbl">Contractor </span>${esc(w.contractor ? w.contractor + (w.contractor_cut ? '…' : '') : 'Not named')}</span>
    <span class="wt-st"><span class="stdot ${cls}"><i aria-hidden="true"></i>${label}</span>${when ? `<small>${when}</small>` : ''}</span>
    <span class="wt-paid">${money(w.paid_rs, { short: true })}</span></a></li>`;
}

function futureView(W, list, C, here, noun) {
  const corp = esc(CORPS[W.corp]);
  return `
  <p class="scope">${icon('ward')}<span><b>All of ${corp}, not only this ward.</b> Tender records do not reliably name a ward.</span></p>
  <p class="note">Works whose tender was awarded to a contractor ${esc(awardWindow(C))}.</p>
  <p class="note">The tender files give the time allowed to build, not a start date. We do not know whether construction has started.</p>
  ${list.length ? `<ul class="coming-list">${list.map(t => `
    <li>
      <p class="c-sec">${t.sectors.map(s => `${SECTOR_ICON[sectorOf(s)] ? icon(SECTOR_ICON[sectorOf(s)]) : ''}${SECTORS[sectorOf(s)] || s}`).join(', ')}. ${icon('award')}Awarded ${niceDate(t.awarded)}.</p>
      <h3>${esc(t.title)}</h3>
      <dl class="mini">
        <div><dt>Contractor</dt><dd>${esc(t.contractor || 'Not named in the record')}</dd></div>
        ${t.value_rs ? `<div><dt>Tender value</dt><dd>${money(t.value_rs)}</dd></div>` : ''}
        <div><dt>Time allowed</dt><dd>${t.completion_days ? `${daysWords(t.completion_days)} to complete` : 'Not found in the tender files'}</dd></div>
        <div><dt>Start date</dt><dd>Not in the records</dd></div>
        <div><dt>Repair period</dt><dd>${t.dlp_days ? `${daysWords(t.dlp_days)} after completion` : 'Not found in the tender files'}</dd></div>
      </dl>
      <p class="c-foot">${t.kppp ? `<a href="${esc(t.kppp)}" target="_blank" rel="noopener">Tender ${esc(t.tender)}</a>` : esc(t.tender)}${t.completion_days ? `<span>Time allowed: ${esc(reviewSay(t.review))}</span>` : ''}</p>
    </li>`).join('')}</ul>`
    : `<p class="empty">No ${noun}works awarded in ${corp} in this period.</p>`}
  <p class="note">${learnLink('tendering-process', 'How a tender becomes a contract', here)}</p>
  <p class="note"><a class="textlink" href="#/coming/bbmp">Works awarded by BBMP before the five corporations</a></p>`;
}

async function wardExcel(W, awarded, C, say) {
  say.textContent = 'Preparing the file…';
  const load = r => get(workFile(r.key)).catch(() => null);
  const works = [];
  for (let i = 0; i < W.works.length; i += 12) {
    works.push(...await Promise.all(W.works.slice(i, i + 12).map(load)));
    say.textContent = `Preparing the file… ${Math.min(i + 12, W.works.length)} of ${W.works.length} works`;
  }
  // One retry for anything that failed, then report what is still missing.
  for (let i = 0; i < works.length; i++) if (!works[i]) works[i] = await load(W.works[i]);
  const failed = W.works.filter((r, i) => !works[i]);
  const byKey = Object.fromEntries(works.filter(Boolean).map(w => [w.key, w]));
  const head = ['Job number', 'Record key', 'Sector', 'Name of work', 'Status', 'Contractor', 'Paid (₹, gross)', 'Bills paid', 'Bills not yet paid',
    'Completion date', 'Repair period ends', 'Repair period end: source', 'Repair period running on download date', 'Tender number', 'Tender link method', 'Tender link confidence',
    'Recorded ward (on the bills)', 'Ward map of the record', 'Old ward mostly in this ward (90% or more)', 'Share of the old ward in this ward (%)', 'Not found in our records', 'Detail loaded', 'Link'];
  const base = location.href.split('#')[0];
  const rows = W.works.map(r => {
    const w = byKey[r.key] || {};
    return [r.job, r.key, SECTORS[r.sector], w.title || r.title, STATUS[r.status].label, r.contractor || '', r.paid_rs, w.bills ?? '', w.unpaid_bills ?? '',
      r.finish || '', r.dlp_to || '', r.dlp_source || '', r.dlp_to ? (repairRunning(r) ? 'Yes' : 'No') : 'Not known',
      w.tender?.number || '', w.tender?.method || '', w.tender?.confidence || '',
      r.old_ward.name || r.old_ward.number || '', r.old_ward.scheme === 'special' ? 'Department' : `${r.old_ward.scheme}-ward map`,
      r.in_ward ? 'Yes' : 'No, partly', r.share, (w.missing || []).map(m => m.why).join('; '), byKey[r.key] ? 'Yes' : 'No: could not load', `${base}#/work/${encodeURIComponent(r.key)}`];
  });
  const tl = W.works.flatMap(r => byKey[r.key] ? timelineRows(byKey[r.key]) : []);
  const fut = awarded.map(t => [t.tender, t.title, t.sectors.map(s => SECTORS[sectorOf(s)] || s).join(', '), t.awarded || '', t.contractor || '', t.value_rs ?? '',
    t.completion_days ?? '', 'Not in the records', t.dlp_days ?? '', t.review?.ai_extracted ? 'Yes' : 'No', t.review?.auto_checked ? 'Yes' : 'No', t.review?.check || '', t.review?.human_reviewed ? 'Yes' : 'No', t.kppp || '']);
  saveXlsx([
    { name: 'Works', rows: [head, ...rows], widths: [15, 18, 8, 60, 26, 30, 14, 8, 8, 12, 12, 14, 12, 34, 40, 10, 24, 14, 10, 10, 50, 16, 50] },
    { name: 'Timeline', rows: [TIMELINE_HEAD, ...tl], widths: [15, 18, 22, 12, 34, 14, 26, 30, 50, 40, 12, 12, 30, 12, 50] },
    { name: 'Awarded (corporation)', rows: [['Tender number', 'Name of work', 'Sector', 'Awarded', 'Contractor', 'Tender value (₹)', 'Days allowed to complete', 'Start date', 'Repair period (days)', 'AI-extracted', 'Auto-checked', 'Check applied', 'Human-reviewed', 'Tender link'], ...fut],
      widths: [34, 60, 12, 12, 30, 14, 10, 14, 10, 10, 10, 34, 10, 50] },
    { name: 'About', freeze: false, widths: [26, 110], rows: [
      ['Public works in Bengaluru'], [`${W.name}, ward ${W.id}, ${CORPS[W.corp]}`], [`Downloaded ${TODAY}.`], [''],
      ['What this file covers', `All sectors (roads, parks, lakes). ${W.works.length} past and present works recorded in old wards that overlap this 2025 ward, whatever filter was selected on the page. ${C ? `Awarded works: all ${awarded.length} for ${CORPS[W.corp]}, awarded ${awardWindow(C)}, not only this ward.` : 'Awarded works: NOT INCLUDED. The awarded-works data did not load. Download again to retry.'}`],
      ...(failed.length ? [['Incomplete', `${failed.length} of ${W.works.length} works could not be loaded in full. Their Works row has summary fields only and they have no Timeline rows. See the "Detail loaded" column. Download again to retry.`]] : []),
      ['Location', 'Bills name an old ward. "Old ward mostly in this ward" is Yes when 90% or more of the old ward lies in this ward. Even then, the work itself may be outside this ward. Do not add ward files together: a work can appear in several.'],
      ['Paid', 'Gross amount of bills with a payment date, in rupees. Bills run to 31 Jul 2026.'],
      ['Status', 'Completed: a completion certificate date. Completed, repair period running: also a repair period ending on or after the build date. Repair dates that are not plausible (for example, an end date decades away) are not used. Paid, completion not recorded: bills only. A payment does not show the work was completed.'],
      ['Review columns', 'Three separate things, for each timeline row: AI-extracted (a model read it from a scan), Auto-checked (a named rule checked it), Human-reviewed (a person checked it). They apply to that row only.'],
      ['Tender', 'A blank tender number means we did not link one. It does not mean the work skipped tendering.'],
      ['Awarded works', 'Start dates are not in the records. We do not know whether construction has started.'],
      ['Sources', 'BBMP IFMS bills and uploaded documents; KPPP tenders (Tendersir copy); ward maps from OpenCity and DataMeet.'],
      ['Not an audit', 'A missing document does not show wrongdoing.']] },
  ], `ward-${W.key}-all-sectors-${TODAY}.xlsx`);
  say.textContent = failed.length
    ? `Excel file saved, but ${failed.length} of ${W.works.length} works could not be loaded in full. Their rows have summary fields only. Download again to retry.`
    : `Excel file saved: ${W.works.length} works, all sectors, and ${C ? `${awarded.length} awarded works` : 'no awarded works, because that data did not load'}.`;
}
