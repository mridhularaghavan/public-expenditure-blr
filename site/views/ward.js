import { SITE, reportHref } from '../config.js';
import { get, workFile, esc, icon, money, niceDate, monthYear, daysWords, CORPS, SECTORS, STATUS, TODAY, repairRunning, sectorOf, fold, learnLink, share, setTitle, backBar, reviewSay, awardWindow, tenderDated, SECTOR_ICON, heading , tenderHead, tenderOfficial } from '../ui.js';
import { saveXlsx } from '../xlsx.js';
import { timelineRows, TIMELINE_HEAD } from './work.js';

// A ward is read by time first, then by sector.
//   past     works with bills: completed, or paid with completion not recorded
//   present  "Ongoing": repair periods running now. A repair duty, not construction.
//   future   "Upcoming": awarded works. Placed in this ward only where the
//            tender's place list allows it (inferred); the rest stay corporation-wide.
const TIMES = {
  past: ['Past', 'paid works', 'past'],
  present: ['Ongoing', 'repair period running', 'repair'],
  future: ['Upcoming', 'awarded works', 'future'],
};
let NONE_OWN = false;   // set per ward page: no work counted in this ward's totals
const SHOW = 20;   // rows per group before "Show all"

const SORTS = {
  paid: ['Largest payment first', (a, b) => b.paid_rs - a.paid_rs],
  recent: ['Most recent completion first', (a, b) => (b.finish || b.dlp_to || '').localeCompare(a.finish || a.dlp_to || '') || b.paid_rs - a.paid_rs],
  name: ['Name of work, A to Z', (a, b) => a.title.localeCompare(b.title)],
};
// Place chips: names printed in work titles (build_places.py). Not mapped locations.
const PLACE_ROWS = [['area', 'Areas'], ['street', 'Streets'], ['park', 'Parks'], ['lake', 'Lakes']];
const PLACE_ICON = {
  area: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true"><path d="M9 4 3 6v14l6-2 6 2 6-2V4l-6 2-6-2Z"/><path d="M9 4v14M15 6v14"/></svg>',
  street: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M8 3 5 21M16 3l3 18M12 4v3M12 11v3M12 18v2"/></svg>',
  park: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true"><path d="M12 3 6 12h3l-4 6h14l-4-6h3l-6-9Z"/><path d="M12 18v3"/></svg>',
  lake: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M3 9c3-2 6 2 9 0s6-2 9 0M3 15c3-2 6 2 9 0s6-2 9 0"/></svg>',
};
const placesOf = w => (w.places || []).filter(([t]) => PLACE_ICON[t]);
const hasPlace = (w, pl) => !pl ? true : pl.t === 'none' ? !placesOf(w).length : placesOf(w).some(([t, n]) => t === pl.t && n === pl.name);
function placeBar(pool, pl) {
  const rows = PLACE_ROWS.map(([t, label]) => {
    const c = {};
    pool.forEach(w => placesOf(w).forEach(([tt, n]) => { if (tt === t) c[n] = (c[n] || 0) + 1; }));
    const g = Object.entries(c).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
    if (!g.length) return '';
    return `<div class="prow"><p class="plabel">${label}</p><div class="pscroll">${g.map(([n, k]) =>
      `<button type="button" class="pchip ${t}" data-t="${t}" data-n="${esc(n)}" aria-pressed="${!!pl && pl.t === t && pl.name === n}">${PLACE_ICON[t]}${esc(n)} <span class="n">${k}</span></button>`).join('')}</div></div>`;
  }).join('');
  if (!rows) return '';
  const none = pool.filter(w => !placesOf(w).length).length;
  const shown = pool.filter(w => hasPlace(w, pl)).length;
  return `<div class="places">${rows}${none ? `<div class="prow"><div class="pscroll"><button type="button" class="pchip none" data-t="none" aria-pressed="${!!pl && pl.t === 'none'}">No place in the title <span class="n">${none}</span></button></div></div>` : ''}
    <p class="fine">Places are as named in each work's title. They are not mapped locations.</p></div>
    <div class="pfilter"><span>${shown} of ${plural(pool.length, 'work')}${pl ? (pl.t === 'none' ? ' with no place in the title' : ` naming <b>${esc(pl.name)}</b>`) : ''}</span>${pl ? '<button type="button" data-clear>Clear</button>' : ''}</div>`;
}

// "Raja Kempegowda ward" -> "Raja Kempegowda". The kicker already says "Ward 1".
export const placeName = n => n.replace(/\s+(ward|ವಾರ್ಡ್)$/i, '');
const plural = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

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
  const name = placeName(W.name);
  setTitle(`${name}, ward ${W.id}`);

  const inSec = s => w => s === 'all' || w.sector === s;
  const tInSec = s => t => s === 'all' || t.sectors.some(x => sectorOf(x) === s);
  const all = W.works;
  const rows = all.filter(inSec(sector));
  const completed = w => w.status === 'guarantee' || w.status === 'finished';
  const awarded = C ? (C.corporations[W.corp] || []) : [];
  // Upcoming here: any awarded tender (any issuer, including BBMP before the split) placed in this ward.
  const share = t => t.wards?.find(x => x.key === W.key)?.share;
  const placedAll = C ? Object.values(C.corporations).flat().filter(t => share(t) != null) : [];
  const placed = placedAll.filter(tInSec(sector));
  const elsewhere = awarded.filter(t => share(t) == null).filter(tInSec(sector));
  const present = rows.filter(repairRunning);
  const count = { past: rows.length, present: present.length, future: C ? placed.length : '–' };
  const sum = a => a.reduce((t, w) => t + w.paid_rs, 0);
  const running = all.filter(repairRunning).length;
  const corpName = esc(CORPS[W.corp]);
  const corpShort = esc(CORPS[W.corp].replace('Bengaluru ', ''));

  // ---- 1. opening: who, four figures, the ward shape ----
  // Totals count only works whose old ward lies mostly (more than half) in this
  // ward. The rest are listed with their full package value, kept out of totals.
  const own = all.filter(w => w.majority), near = all.filter(w => !w.majority);
  // No work counted in this ward's totals, but works are listed: lead with
  // what can be inspected, not with a zero (17 Nov 2026, Mridhula's wording).
  const noneOwn = !own.length && near.length > 0;
  NONE_OWN = noneOwn;
  const n = (list, where) => list.length
    ? `<b>${plural(list.length, 'work')}, ${money(sum(list), { short: true })},</b> ${list.length === 1 ? 'comes' : 'come'} from old wards ${where}`
    : `No work comes from old wards ${where.split(',')[0].replace(/\.$/, '')}.`;
  const admin = [W.ac ? `${esc(W.ac.replace(/^\d+\s*-\s*/, ''))} constituency` : '', W.zone ? `${esc(W.zone)} zone` : '', corpName].filter(Boolean).join(' · ');
  const open = `
  <header class="v2-open" id="part-overview">
    <div class="v2-open-txt">
      <p class="kick"><i class="dot" aria-hidden="true"></i>1 · Ward overview · Ward ${W.id} · ${corpShort}</p>
      <h1>${esc(name)}</h1>
      ${W.name_kn ? `<p class="kn" lang="kn">${esc(placeName(W.name_kn))}</p>` : ''}
      <p class="admin">${admin}</p>
      <a class="pill" href="#/wards">${icon('search')}<span>Change ward</span></a>
      <nav class="v2-parts" aria-label="Parts of this page"><a href="${here}#part-overview">1 · Ward overview</a><a href="${here}#q-records">2 · Recorded works</a><a href="${here}#act">3 · What residents can do</a></nav>
      ${noneOwn ? `<h2 class="v2-may">${plural(near.length, 'recorded work')} may relate to ${esc(name)}</h2>
      <p class="v2-may-p">These works were recorded under older ward boundaries that partly overlap today’s ${esc(name)} ward. None can be confidently counted as spending mainly within the present ward boundary.</p>
      <dl class="v2-stats">
        <div><dd>${near.length}</dd><dt>potentially relevant works</dt></div>
        <div><dd>0</dd><dt>confidently placed mainly in ${esc(name)}</dt></div>
        <div><dd>${money(sum(near), { short: true })}</dd><dt>full package value<small class="v2-not">Not ${esc(name)}’s spending total—the packages cover wider areas.</small></dt></div>
        <div><dd>${running}</dd><dt>ongoing: contractor must still repair</dt></div>
        <div><dd>${C ? placedAll.length : '–'}</dd><dt>upcoming: awarded, placed here</dt></div>
      </dl>
` : `<dl class="v2-stats">
        <div><dd>${own.length}</dd><dt>${own.length === 1 ? 'work' : 'works'} from old wards mostly in this ward</dt></div>
        <div><dd>${own.length ? money(sum(own), { short: true }) : '–'}</dd><dt>paid, gross, for those works</dt></div>
        <div><dd>${running}</dd><dt>ongoing: contractor must still repair</dt></div>
        <div><dd>${C ? placedAll.length : '–'}</dd><dt>upcoming: awarded, placed here</dt></div>
      </dl>`}
      ${sectorDonut(own, sector, route)}
      ${own.length ? '' : noneOwn ? `<p class="note">We cannot confidently assign any recorded work mainly to today’s ${esc(name)} boundary. However, ${plural(near.length, 'work')} recorded under older wards may partly cover this area.</p>` : `<p class="note">No work is recorded mostly in this ward.</p>`}
      ${near.length && !noneOwn ? `<p class="fine">Also listed: ${plural(near.length, 'work')} from old wards that only partly overlap ${esc(name)}. Their full package value is ${money(sum(near), { short: true })}. That is not spending in this ward, so it is not in the figures above.</p>` : ''}
    </div>
    <figure class="v2-open-map">
      <div class="wardpic" id="wardpic"><p class="loading">Drawing the ward…</p></div>
      <figcaption><span class="key"><i class="k-own" aria-hidden="true"></i>${esc(name)}</span><span class="key"><i class="k-nb" aria-hidden="true"></i>Neighbouring wards</span>
        <span class="lim">Locations are available at ward level.</span>
        <a class="textlink" href="${here}?view=map">View map larger</a></figcaption>
    </figure>
  </header>
  <div class="v2-caveat">
    <p>A work is listed here when its bills name an old ward that overlaps ${esc(name)}. Some of these works may lie outside this ward.</p>
    <details>
      <summary>How we place works in wards</summary>
      <p>${n(own, 'mostly in this ward.')} ${n(near, 'that only partly overlap it, so some of that money was spent elsewhere.')}</p>
      <ul class="oldwards">${W.old_wards.filter(o => o.pct_of_new >= 2).map(o => `
        <li><span class="ow-name">${esc(o.name)} <small>old ward ${o.number}, ${o.scheme}-ward map</small></span>
        <span class="ow-pct">${Math.round(o.pct_of_new)}% of this ward</span>
        <span class="bar" aria-hidden="true"><i style="width:${Math.min(100, o.pct_of_new)}%"></i></span></li>`).join('')}</ul>
      <p>An old ward counts as "mostly in this ward" when more than half of its area lies here. Only those works count towards this ward's totals. A work in an old ward is listed on every new ward that old ward overlaps. Bills do not say which part of the old ward the work was in. Ward drawn in 2025.</p>
    </details>
  </div>`;

  // ---- 2. the works ----
  const QS = [
    ['records', time === 'future' ? 'What has been awarded next?' : time === 'present' ? 'Who must still fix what they built?' : 'What was paid for, and to whom?'],
  ];
  const nextQ = i => QS[i + 1] ? `<button class="v2-next" type="button" data-jump="${QS[i + 1][0]}"><small>Next question</small><span>${QS[i + 1][1]}</span>${icon('next')}</button>` : '';
  const LEDE = {
    past: 'Completed works first, then works that were paid but have no completion record. Tap a work for its bills, documents and timeline.',
    present: 'Ongoing here means a repair duty, not construction. These works are complete. Until the date shown, the contractor must repair defects at their own cost.',
    future: `Tenders awarded to a contractor. A tender is placed in this ward only where its own place list names a ward we can match. Others are listed for all of ${corpName}.`,
  };
  const timenav = `<nav class="v2-tabs" aria-label="Time">${Object.entries(TIMES).map(([t, [label, sub]]) =>
    `<a href="${route(t)}" ${t === time ? 'aria-current="page"' : ''} title="${sub}"><span>${label}</span><small>${count[t]}</small></a>`).join('')}</nav>`;

  const secCount = s => {
    if (time === 'future') return C ? placedAll.filter(tInSec(s)).length : '–';
    if (time === 'present') return all.filter(inSec(s)).filter(repairRunning).length;
    return all.filter(inSec(s)).length;
  };
  // Sectors with no works in this view are left out, so the row stays short.
  const chips = `<nav class="v2-secs" aria-label="Sector">${[['all', 'All'], ...Object.entries(SECTORS)].map(([s, label]) => {
    const c = secCount(s);
    if (!c && s !== sector && s !== 'all') return '';
    return `<a href="${route(time, s)}${time !== 'future' && sort !== 'paid' ? `?sort=${sort}` : ''}" ${s === sector ? 'aria-current="page"' : ''}>${label} <small>${c}</small></a>`;
  }).join('')}</nav>`;
  // On a phone, seven sector chips wrap to three rows. One select replaces them there.
  const secOpts = [['all', 'All sectors'], ...Object.entries(SECTORS)].filter(([s]) => s === 'all' || s === sector || secCount(s));
  const secSelect = `<label class="v2-secsel">Sector <select id="secsel">${secOpts.map(([s, label]) =>
    `<option value="${s}" ${s === sector ? 'selected' : ''}>${label} (${secCount(s)})</option>`).join('')}</select></label>`;
  const sorter = time === 'future' ? '' : `<label class="v2-sort">Sorted by <select id="sort">${Object.entries(SORTS).map(([k, [t]]) => `<option value="${k}" ${k === sort ? 'selected' : ''}>${t.toLowerCase()}</option>`).join('')}</select></label>`;

  const noun = sector === 'all' ? '' : `${SECTORS[sector].toLowerCase().replace(/s$/, '')} `;
  const none = `<p class="empty">We found no matching recorded ${noun}works for this ward. This does not prove that no work happened here.</p>`;
  const pastBody = list => !list.length ? none
      : group('Completed', 'finished', list.filter(completed), `A completion certificate gives a completion date.`, sort)
      + group('Paid, completion not recorded', 'paid', list.filter(w => !completed(w)),
        `Bills were paid, but we found no completion record. A payment does not show that the work was completed. It does not show that the work was left unfinished either.`, sort)
      + (sector === 'roads' || sector === 'all' ? `<p class="note">Road works here include packages that also cover drains and footpaths.</p>` : '');
  const placeView = pl => placeBar(rows, pl) + pastBody(rows.filter(w => hasPlace(w, pl)));
  let body;
  if (time === 'past') {
    body = (noneOwn ? `<ol class="v2-split"><li>Mostly within today’s ward — <b>0</b></li><li>From older wards that partly overlap — <b>${near.length}</b></li></ol>` : '')
      + `<div id="wpl">${placeView(null)}</div>`;
  } else if (time === 'present') {
    body = `
      <p class="note">${learnLink('repair-obligations-dlp', 'Who must fix a work after it is completed', here)}</p>
      <p class="note"><b>Construction in progress:</b> our records do not show which works are being built now, so we list none as under construction.</p>`
      + (!present.length ? `<p class="empty">No repair period is running for recorded ${noun}works in this ward. This does not prove that no work happened here.</p>`
        : group('Completed, repair period running', 'guarantee', present.filter(completed),
          `Completion is recorded, and the repair period ends today or later.`, sort)
        + group('Repair period recorded, completion not recorded', 'paid', present.filter(w => !completed(w)),
          `A document gives a repair period that ends today or later, but we found no completion record for these works.`, sort, true));
  } else {
    body = C ? futureView(W, name, placed, elsewhere, C, here, noun)
      : '<p class="empty error">The awarded-works data did not load. Reload the page to try again. This does not mean no works were awarded.</p>';
  }
  const actions = `
    <div class="v2-actions">
      <div class="v2-btns">
        <button class="pill" id="xl" type="button">${icon('download')}<span>Download Excel</span></button>
        <button class="pill" id="sh" type="button">${icon('share')}<span>Share</span></button>
      </div>
      <p class="fine">Excel: all sectors, past, ongoing and awarded works, with sources and review status.</p>
      <p class="say" id="say" role="status"></p>
    </div>`;

  // ---- 3. background ----
  const bg = `
    <h3 class="v2-qh">Questions you may have</h3>
    <ul class="v2-qlinks">
      <li><a href="#/how/repair-obligations-dlp?from=${encodeURIComponent(here)}">${icon('repair')}<span>Who must fix a work after it is completed?</span>${icon('next')}</a></li>
      <li><a href="#/how/tendering-process?from=${encodeURIComponent(here)}">${icon('tender')}<span>How is a work tendered?</span>${icon('next')}</a></li>
      <li><a href="#/how/funding-and-approval?from=${encodeURIComponent(here)}">${icon('rupee')}<span>Who paid for a work, and who approved it?</span>${icon('next')}</a></li>
      <li><a href="#/how/what-counts-as-road-work?from=${encodeURIComponent(here)}">${icon('road')}<span>What do we count as a road work?</span>${icon('next')}</a></li>
    </ul>
    <p class="fine">This is not an audit. A missing document does not show wrongdoing. A high cost does not show overpricing.</p>`;
  // ---- 3. what residents can do ----
  const act = `
    <section class="v2-sec paper" id="act" aria-labelledby="h-act"><div class="v2-in">
      <p class="kick"><i class="dot" aria-hidden="true"></i>3 · What residents can do</p>
      <h2 id="h-act">What residents can do</h2>
      <div class="v2-btns">
        ${SITE.sahaaya ? `<a class="pill dark" href="${esc(SITE.sahaaya)}" target="_blank" rel="noopener">${icon('repair')}<span>Report on Sahaaya (1533)</span></a>` : ''}
        <a class="pill" data-report href="${esc(reportHref())}"${SITE.reportForm ? ' target="_blank" rel="noopener"' : ''}>Report an issue</a>
      </div>
      <p class="fine">Report on Sahaaya (1533): problems with a work itself. Report an issue: mistakes on this site.</p>
      ${fold('Roles and responsibilities', V1_ROLES, { cls: 'v2-fold' })}
      ${fold('How to get your ward’s needs into GBA’s next year’s budget?', V1_BUDGET(speechBlock(W.corp)), { cls: 'v2-fold' })}
    </div></section>`;
  const sec = (i, kick, inner, cls = '') => `
    <section class="v2-sec ${cls}" id="q-${QS[i][0]}" aria-labelledby="h-${QS[i][0]}">
      <div class="v2-in">
        <p class="kick"><i class="dot" aria-hidden="true"></i>${kick}</p>
        <h2 id="h-${QS[i][0]}">${noneOwn && time === 'past' ? `Works connected to ${esc(name)}` : QS[i][1]}</h2>
        ${inner}
        ${nextQ(i)}
      </div>
    </section>`;

  const view = p.query.get('view') === 'map';
  main.innerHTML = `
  <article class="v2 ward">
    <div class="v2-in">${open}</div>
    ${sec(0, '2 · Recorded works', `
      <p class="lede">${LEDE[time]}</p>
      <div class="v2-controls">${timenav}${chips}${secSelect}</div>
      ${sorter}
      ${view ? '<div id="wardmap" class="wardmap" aria-label="Zoomable map of this ward"></div><p class="fine">Locations are available at ward level. The map shows the ward, not where each work is.</p>' : ''}
      ${body}
      ${actions}
      <p class="report">Some works have a known location on the <a class="textlink" href="#/map">map of works</a>.</p>
      ${bg}`, 'v2-works')}
    ${act}
  </article>`;

  main.querySelectorAll('[data-jump]').forEach(b => b.addEventListener('click', () => {
    main.querySelector(`#q-${b.dataset.jump}`).scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  }));
  main.querySelector('#secsel')?.addEventListener('change', e => { location.hash = route(time, e.target.value) + (time !== 'future' && sort !== 'paid' ? `?sort=${sort}` : ''); });
  main.querySelector('#sort')?.addEventListener('change', e => { location.hash = `${here}?sort=${e.target.value}`; });
  const bindMore = root => root.querySelectorAll('.more').forEach(b => b.addEventListener('click', () => {
    b.previousElementSibling.querySelectorAll('li[hidden]').forEach(li => { li.hidden = false; });
    b.remove();
  }));
  bindMore(main);
  // Place chips filter the past list in place; the page does not move.
  const wpl = main.querySelector('#wpl');
  let pl = null;
  wpl?.addEventListener('click', e => {
    const c = e.target.closest('.pchip'), clr = e.target.closest('[data-clear]');
    if (!c && !clr) return;
    const nx = clr ? null : c.dataset.t === 'none' ? { t: 'none' } : { t: c.dataset.t, name: c.dataset.n };
    pl = nx && pl && pl.t === nx.t && pl.name === nx.name ? null : nx;
    const sx = [...wpl.querySelectorAll('.pscroll')].map(x => x.scrollLeft);
    wpl.innerHTML = placeView(pl);
    wpl.querySelectorAll('.pscroll').forEach((x, i) => { x.scrollLeft = sx[i] || 0; });
    bindMore(wpl);
  });
  main.querySelector('#sh').onclick = async () => { main.querySelector('#say').textContent = await share(`${name}: public works`); };
  main.querySelector('#xl').onclick = () => wardExcel(W, awarded, placedAll, C, main.querySelector('#say'));
  if (view) import('../map.js').then(m => { m.wardMap(main.querySelector('#wardmap'), W, []); main.querySelector('#wardmap').scrollIntoView(); });

  // The ward shape: polygons only. Work lines are not drawn: most works are known only to the ward.
  Promise.all([get('wardshapes.json'), import('../svgmap.js')]).then(([shapes, { wardCard }]) => {
    const pic = main.querySelector('#wardpic');
    if (!pic?.isConnected) return;
    const { svg } = wardCard(shapes, key, {}, () => null);
    pic.innerHTML = svg || '<p class="hint">The ward outline is not available. The list of works below is complete without it.</p>';
  }).catch(() => {
    const pic = main.querySelector('#wardpic');
    if (pic) pic.innerHTML = '<p class="hint">The map did not load. The list of works below is complete without it.</p>';
  });
}

// ---- From PED_Interface_v1.html (ward page), copied as written: roles, and the budget calendar ----
const V1_ROLES = `
    <div class="v1-sec" id="roles">
      <p class="flowcap">Start at the top. If an issue is not resolved, follow the arrows.</p>
      <div class="org" role="img" aria-label="Flow chart of who is responsible, from residents up to the MLA">
        <span class="lane l1">Elected</span><span class="lane l2">Officials</span>
        <span class="lvl">Street</span>
        <div class="nd you"><b>Residents: you and your neighbours</b>Report on Sahaaya (1533), join ward consultations, send budget suggestions in January, and seek missing records under the RTI Act.</div>
        <span class="lvl">Neighbourhood</span>
        <div class="nd wc"><b>Ward Committee and RWAs</b><span class="nm">Name: Unknown</span>The Ward Committee, chaired by the corporator, holds consultations and prepares the Ward Development Plan; its advice is not binding. Resident welfare associations bring neighbours’ priorities to it and to the AEE.</div>
        <span class="lvl">Ward</span>
        <div class="nd el gh"><b>Corporator</b><span class="nm ne">Not elected since 2020</span>Once elected, raises the ward’s works in the council and follows them up until they are done.</div>
        <div class="nd of"><b>Ward engineer (AEE)</b><span class="nm">Name: Unknown</span>Prepares estimates, supervises works, records the Measurement Book and certifies bills. The first person to ask about any work.</div>
        <span class="lvl">Corporation and zone</span>
        <div class="nd el gh"><b>Council</b><span class="nm ne">Not elected since 2020</span>Until elections, officials and appointed administrators decide what corporators and Ward Committees would otherwise shape.</div>
        <div class="nd of last"><b>Zonal and corporation officials</b><span class="nm">Name: Unknown</span>The Zonal Commissioner and Joint Commissioner oversee works across wards and settle complaints not resolved in the ward.</div>
        <span class="lvl">State and constituency</span>
        <div class="nd el last"><b>MLA</b><span class="nm">Name: Unknown</span>Raises issues with the state, which funds large grants such as Nagarothana. Can issue a <mark>letter of intent</mark> recommending works to ward engineers.</div>
        <div class="nd emp"></div>
      </div>
    </div>`;
const V1_BUDGET = speech => `
    <div class="v1-sec" id="budget">
      <p class="pk">Under the Greater Bengaluru Governance Act, 2024, a city corporation’s budget cannot be prepared without consulting Ward Committees, and Ward Committees must first hold public consultations (Section 181).</p>
      <p class="mand">However, the law sets no dates for public consultation, does not require the draft budget to be shown to the public, and treats Ward Committee recommendations as advice, not decisions. Until corporation elections bring Ward Committees and Ward Sabhas to life, residents can still speak up directly: in January 2026, all five corporations invited suggestions from citizens, RWAs, and civil society groups for their 2026-27 budgets.</p>
      ${speech}
      <div class="tline">
        <div class="ph"><span class="p1">Before the budget is decided</span><span class="p2">After the budget is announced</span></div>
        <ol class="tl">
          <li data-m="10,11"><b class="mo">November–December</b><span class="dot"></span><h3>Review your AEE’s work</h3><p class="apl">Action points</p>
            <ul><li>Talk to your ward engineer (AEE).</li><li>Ask which works were approved for the ward, which have started and how much is spent.</li><li>Ask what can still be finished before March.</li></ul></li>
          <li data-m="11"><b class="mo">December</b><span class="dot"></span><h3>Make a plan with your ward committee</h3><p class="apl">Action points</p>
            <ul><li>Meet neighbours, RWAs, traders and local groups.</li><li>Agree one short, prioritised Neighbourhood Investment Plan.</li><li>Note the problem each work will solve.</li></ul></li>
          <li data-m="0"><b class="mo">January</b><span class="dot"></span><h3>Submit your asks to the city corporation</h3><p class="apl">Action points</p>
            <ul><li>Send them to your corporation’s call for budget suggestions.</li><li>Give the exact location, who benefits, photos and earlier complaint numbers.</li><li>Mark each ask urgent, important or desirable, with residents’ support.</li></ul></li>
          <li data-m="2" class="aft"><b class="mo">March</b><span class="dot"></span><h3>Check the budget for your corporation</h3><p class="apl">Action points</p>
            <ul><li>Read your corporation’s budget book; ask your AEE.</li><li>Find the budget head, amount and year for your ward’s works.</li><li>Ask whether the money has been released.</li></ul></li>
        </ol>
      </div>
    </div>`;
// What each corporation's 2026-27 budget speech sets aside per ward, in its own words.
// Figures and words: NUMBERS.md N16a–N16k (checked by pipeline/check_numbers.py). Never add them up.
const SPEECH = {
  central: ['page 22, para 40', [[15000000, 'for development programs'], [7500000, 'for maintenance works such as filling potholes and desilting drains']]],
  east: ['page 63, para 61', [[22500000, 'for development and annual maintenance of all roads and drainage systems']]],
  north: ['page 72, paras 122–123', [[15000000, 'for development works including ward-level roads and major road repairs and maintenance'], [2000000, 'for desilting drains'], [1000000, 'for filling potholes'], [2000000, 'for repair and maintenance of traffic engineering works'], [2500000, 'for pedestrian path repair and reconstruction']]],
  south: ['page 53, para 37', [[22500000, 'for capital and maintenance works, emergency repair works and infrastructure']]],
  west: ['page 36, para 95', [[15000000, 'for capital works'], [7500000, 'for maintenance works']]],
};
function speechBlock(corp) {
  const S = SPEECH[corp];
  if (!S) return '';
  return `<div class="speech">
        <h3>What ${esc(CORPS[corp])}’s 2026-27 budget speech sets aside per ward</h3>
        <ul>${S[1].map(([rs, what]) => `<li><b>${money(rs, { short: true })}</b> ${esc(what)}</li>`).join('')}</ul>
        <p class="fine">Budget speech 2026-27, ${S[0]}. A promise in the speech; it does not show the money was released or spent.</p>
      </div>`;
}
// Sector wise expenditure (V1 donut): works counted in this ward's totals, by sector.
const V1_COL = { roads: '#FEDA0A', drains: '#2ACAD9', lakes: '#138f9b', parks: '#49B171', streetlights: '#F6A424', water: '#7FDDE7' };
function sectorDonut(own, sector, route) {
  const by = {}; let tot = 0;
  own.forEach(w => { by[w.sector] = (by[w.sector] || 0) + w.paid_rs; tot += w.paid_rs; });
  if (!tot) return '';
  const items = Object.keys(SECTORS).map(k => [k, by[k] || 0]);
  const top = items.slice().sort((a, b) => b[1] - a[1])[0];
  let a0 = -Math.PI / 2, h = '';
  const R = 100, r = 60;
  items.forEach(([k, val]) => {
    if (!val) return;
    const f = val / tot; let a1 = a0 + f * 2 * Math.PI; if (f >= 0.9999) a1 = a0 + 2 * Math.PI - 1e-4;
    const lg = f > 0.5 ? 1 : 0, q = [Math.cos(a0) * R, Math.sin(a0) * R, Math.cos(a1) * R, Math.sin(a1) * R, Math.cos(a1) * r, Math.sin(a1) * r, Math.cos(a0) * r, Math.sin(a0) * r].map(x => x.toFixed(2));
    h += `<a href="${route('past', k)}"><path data-s="${k}" fill="${V1_COL[k]}"${sector !== 'all' && sector !== k ? ' opacity=".25"' : ''} d="M${q[0]},${q[1]} A${R},${R} 0 ${lg} 1 ${q[2]},${q[3]} L${q[4]},${q[5]} A${r},${r} 0 ${lg} 0 ${q[6]},${q[7]}Z"><title>${SECTORS[k]}: ${money(val, { short: true })}</title></path></a>`;
    a0 = a1;
  });
  h += `<text x="0" y="-4" text-anchor="middle" font-size="12" fill="#5C5F57">Paid</text><text x="0" y="16" text-anchor="middle" font-size="19" font-weight="800" fill="#0E0F0F">${money(tot, { short: true })}</text>`;
  const n = k => own.filter(w => w.sector === k).length;
  const key = items.map(([k, val]) => val
    ? `<li${k === sector ? ' class="sel"' : ''}><a href="${route('past', k)}"><i style="background:${V1_COL[k]}"></i><span>${SECTORS[k]} <small>${n(k)}</small></span><b>${money(val, { short: true })}</b><span class="p">${Math.round(val / tot * 100)}%</span></a></li>`
    : `<li class="z"><span class="a"><i style="background:${V1_COL[k]}"></i><span>${SECTORS[k]}</span><b>—</b><span class="p"></span></span></li>`).join('');
  return `
      <div class="sexp">
        <h3>Sector wise expenditure</h3>
        <p class="sub">Of ${money(tot, { short: true })} paid for works in this ward, ${SECTORS[top[0]].toLowerCase()} took the largest share.</p>
        <div class="donut"><svg viewBox="-110 -110 220 220" role="img" aria-label="Donut chart of spending by sector">${h}</svg><ul class="dkey">${key}</ul></div>
        <p class="fine">Tap a sector to filter the works. Sorted from each work’s description; a work that combines roads and drains is counted under roads.</p>
      </div>`;
}

// One group of works, split by how sure we are that they lie in this ward.
function group(title, st, list, why, sort, quiet = false) {
  if (!list.length && quiet) return '';
  const sorted = [...list].sort(SORTS[sort][1]);
  const inW = sorted.filter(w => w.majority), out = sorted.filter(w => !w.majority);
  const part = (h, a) => a.length ? `<h4 class="where-h">${h}&nbsp;<span>${a.length}</span></h4>
    <ul class="works wtable">${HEAD}${a.map((w, i) => row(w, i >= SHOW)).join('')}</ul>${a.length > SHOW ? `<button class="pill more" type="button">Show all ${a.length}</button>` : ''}` : '';
  return `<section class="group">
    <h3>${esc(title)}</h3>
    <p class="gn">${plural(list.length, 'work')}${inW.length ? ` · ${money(inW.reduce((t, w) => t + w.paid_rs, 0), { short: true })} paid for works mostly in this ward` : ''}${out.length ? ` · ${money(out.reduce((t, w) => t + w.paid_rs, 0), { short: true })} full package value of works that partly overlap, not spending in this ward` : ''}</p>
    <p class="why">${why}</p>
    ${list.length ? part('From old wards mostly in this ward', inW) + part(NONE_OWN ? 'From older wards that partly overlap' : 'From old wards that partly overlap this ward', out) : '<p class="empty">None recorded.</p>'}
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
    <span class="wt-paid"><span class="lbl">${w.majority ? 'Paid ' : 'Full package value '}</span>${money(w.paid_rs, { short: true })}${w.majority ? '' : '<small>Full package, not this ward\'s spending</small>'}</span></a></li>`;
}

function futureView(W, name, placed, elsewhere, C, here, noun) {
  const corp = esc(CORPS[W.corp]);
  const item = (t, inWard) => `
    <li>
      <p class="c-sec">${t.sectors.map(s => `${SECTOR_ICON[sectorOf(s)] ? icon(SECTOR_ICON[sectorOf(s)]) : ''}${SECTORS[sectorOf(s)] || s}`).join(', ')}. ${icon('award')}Awarded ${niceDate(t.awarded)}.</p>
      ${tenderHead(t)}
      <dl class="mini">
        <div><dt>Contractor</dt><dd>${esc(t.contractor || 'Not named in the record')}</dd></div>
        ${t.value_rs ? `<div><dt>Tender value</dt><dd>${money(t.value_rs)}</dd></div>` : ''}
        <div><dt>Time allowed</dt><dd>${t.completion_days ? `${daysWords(t.completion_days)} to complete` : t.files_read === false ? 'Tender files not read yet' : 'Not found in the tender files'}</dd></div>
        <div><dt>Start date</dt><dd>Not in the records</dd></div>
        <div><dt>Repair period</dt><dd>${t.dlp_days ? `${daysWords(t.dlp_days)} after completion` : t.files_read === false ? 'Tender files not read yet' : 'Not found in the tender files'}</dd></div>
        ${inWard ? `<div><dt>Location</dt><dd>Ward inferred from the tender's place list. ${t.wards.length > 1 ? `The old ward it names covers ${t.wards.length} current wards; ${t.wards.find(x => x.key === W.key).share}% of it lies in ${esc(name)}.` : ''}</dd></div>` : ''}
      </dl>
        ${tenderOfficial(t)}
      <p class="c-foot">${t.kppp ? `<a href="${esc(t.kppp)}" target="_blank" rel="noopener">Tender ${esc(t.tender)}</a>` : esc(t.tender)}${t.completion_days ? `<span>Time allowed: ${esc(reviewSay(t.review))}</span>` : ''}</p>
    </li>`;
  return `
  ${tenderDated(C)}
  <p class="note">Works whose tender was awarded to a contractor ${esc(awardWindow(C))}. The tender files give the time allowed to build, not a start date. We do not know whether construction has started.</p>
  <section class="group">
    <h3>Placed in this ward (inferred)</h3>
    <p class="gn">${plural(placed.length, 'work')}</p>
    <p class="why">The tender names a ward number and a place that matches that ward. This is an inference, not a recorded location.</p>
    ${placed.length ? `<ul class="coming-list">${placed.map(t => item(t, true)).join('')}</ul>`
      : `<p class="empty">No awarded ${noun}tender could be placed in this ward. This does not prove that none was awarded here.</p>`}
  </section>
  <details class="group elsewhere">
    <summary><span>Elsewhere in ${corp}, or ward not known</span><span class="n">${plural(elsewhere.length, 'work')}</span></summary>
    <p>Tenders awarded by ${corp} that we could not place in this ward. Some may be in this ward.</p>
    ${elsewhere.length ? `<ul class="coming-list">${elsewhere.map(t => item(t, false)).join('')}</ul>` : `<p class="empty">None in this period.</p>`}
  </details>
  <p class="note">${learnLink('tendering-process', 'How a tender becomes a contract', here)}</p>
  <p class="note"><a class="textlink" href="#/coming/bbmp">Works awarded by BBMP before the five corporations</a></p>`;
}

async function wardExcel(W, awarded, placedAll, C, say) {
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
    'Recorded ward (on the bills)', 'Ward map of the record', 'Old ward mostly in this ward (more than half)', 'Share of the old ward in this ward (%)', 'Not found in our records', 'Detail loaded', 'Link'];
  const base = location.href.split('#')[0];
  const rows = W.works.map(r => {
    const w = byKey[r.key] || {};
    return [r.job, r.key, SECTORS[r.sector], w.title || r.title, STATUS[r.status].label, r.contractor || '', r.paid_rs, w.bills ?? '', w.unpaid_bills ?? '',
      r.finish || '', r.dlp_to || '', r.dlp_source || '', r.dlp_to ? (repairRunning(r) ? 'Yes' : 'No') : 'Not known',
      w.tender?.number || '', w.tender?.method || '', w.tender?.confidence || '',
      r.old_ward.name || r.old_ward.number || '', r.old_ward.scheme === 'special' ? 'Department' : `${r.old_ward.scheme}-ward map`,
      r.majority ? 'Yes, mostly' : 'No, partly: package value not counted in ward totals', r.share, (w.missing || []).map(m => m.why).join('; '), byKey[r.key] ? 'Yes' : 'No: could not load', `${base}#/work/${encodeURIComponent(r.key)}`];
  });
  const tl = W.works.flatMap(r => byKey[r.key] ? timelineRows(byKey[r.key]) : []);
  // Every tender of this corporation, plus tenders from other issuers (e.g. BBMP) placed in this ward.
  const futList = [...awarded, ...placedAll.filter(t => !awarded.includes(t))];
  const inW = t => t.wards?.find(x => x.key === W.key);
  const fut = futList.map(t => [t.tender, t.title, t.sectors.map(s => SECTORS[sectorOf(s)] || s).join(', '), t.awarded || '', t.contractor || '', t.value_rs ?? '',
    t.completion_days ?? '', 'Not in the records', t.dlp_days ?? '', t.review?.ai_extracted ? 'Yes' : 'No', t.review?.auto_checked ? 'Yes' : 'No', t.review?.check || '', t.review?.human_reviewed ? 'Yes' : 'No',
    inW(t) ? 'Yes (inferred)' : 'No', inW(t)?.share ?? '', (t.wards || []).map(x => x.key).join(', '), t.ward_method || '', t.ward_why || '', t.kppp || '']);
  saveXlsx([
    { name: 'Works', rows: [head, ...rows], widths: [15, 18, 8, 60, 26, 30, 14, 8, 8, 12, 12, 14, 12, 34, 40, 10, 24, 14, 10, 10, 50, 16, 50] },
    { name: 'Timeline', rows: [TIMELINE_HEAD, ...tl], widths: [15, 18, 22, 12, 34, 14, 26, 30, 50, 40, 12, 12, 30, 12, 50] },
    { name: 'Awarded', rows: [['Tender number', 'Name of work', 'Sector', 'Awarded', 'Contractor', 'Tender value (₹)', 'Days allowed to complete', 'Start date', 'Repair period (days)', 'AI-extracted', 'Auto-checked', 'Check applied', 'Human-reviewed',
      'Placed in this ward', 'Share of the named old ward in this ward (%)', 'All current wards inferred', 'Ward method', 'Why not placed', 'Tender link'], ...fut],
      widths: [34, 60, 12, 12, 30, 14, 10, 14, 10, 10, 10, 34, 10, 14, 12, 30, 60, 40, 50] },
    { name: 'About', freeze: false, widths: [26, 110], rows: [
      ['Public works in Bengaluru'], [`${placeName(W.name)}, ward ${W.id}, ${CORPS[W.corp]}`], [`Downloaded ${TODAY}.`], [''],
      ['What this file covers', `All sectors (roads, parks, lakes, drains, streetlights, water supply). ${W.works.length} past and present works recorded in old wards that overlap this 2025 ward, whatever filter was selected on the page. ${C ? `Awarded works: all ${awarded.length} for ${CORPS[W.corp]}, awarded ${awardWindow(C)}, plus any from other issuers placed in this ward. ${placedAll.length} are placed in this ward.` : 'Awarded works: NOT INCLUDED. The awarded-works data did not load. Download again to retry.'}`],
      ...(failed.length ? [['Incomplete', `${failed.length} of ${W.works.length} works could not be loaded in full. Their Works row has summary fields only and they have no Timeline rows. See the "Detail loaded" column. Download again to retry.`]] : []),
      ['Location', 'Bills name an old ward. "Old ward mostly in this ward" is Yes when more than half of the old ward lies in this ward. Only those works count towards the ward totals on the page. For the others, the amount is the full package value, not spending in this ward. Even a "Yes" work may lie outside this ward. Do not add ward files together: a work can appear in several.'],
      ['Paid', 'Gross amount of bills with a payment date, in rupees. Bill data to 31 Jul 2026.'],
      ['Status', 'Completed: a completion certificate date. Completed, repair period running: also a repair period ending on or after the build date. Repair dates that are not plausible (for example, an end date decades away) are not used. Paid, completion not recorded: bills only. A payment does not show the work was completed.'],
      ['Review columns', 'Three separate things, for each timeline row: AI-extracted (a model read it from a scan), Auto-checked (a named rule checked it), Human-reviewed (a person checked it). They apply to that row only.'],
      ['Tender', 'A blank tender number means we did not link one. It does not mean the work skipped tendering.'],
      ['Awarded works', 'Start dates are not in the records. We do not know whether construction has started.'],
      ['Awarded: ward', 'Inferred, not recorded. The tender place list (KPPP placesJson) names a ward number with no ward map. We use it only when the ward name on one map matches another place in the same list, then convert the old ward to current wards by area overlap. "Why not placed" gives the reason when we could not.'],
      ['Sources', 'BBMP IFMS bills and uploaded documents; KPPP tenders (Tendersir copy); ward maps from OpenCity and DataMeet.'],
      ['Not an audit', 'A missing document does not show wrongdoing.']] },
  ], `ward-${W.key}-all-sectors-${TODAY}.xlsx`);
  say.textContent = failed.length
    ? `Excel file saved, but ${failed.length} of ${W.works.length} works could not be loaded in full. Their rows have summary fields only. Download again to retry.`
    : `Excel file saved: ${W.works.length} works, all sectors, and ${C ? `${futList.length} awarded works` : 'no awarded works, because that data did not load'}.`;
}
