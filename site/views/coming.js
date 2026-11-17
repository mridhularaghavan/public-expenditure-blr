import { get, esc, icon, money, niceDate, daysWords, CORPS, SECTORS, sectorOf, reviewSay, learnLink, setTitle, awardWindow, tenderDated, notFound , tenderHead, tenderOfficial } from '../ui.js';

const ORDER = ['central', 'east', 'north', 'south', 'west', 'bbmp', 'gba'];

export async function vComing(p, main) {
  const [C, P] = await Promise.all([get('coming.json'), get('promises.json').catch(() => null)]);
  const corp = p.parts[1];
  if (corp && !C.corporations[corp]) return notFound(main);
  if (!corp) {
    setTitle('Awarded works');
    const count = c => (C.corporations[c] || []).length;
    main.innerHTML = `
    <section class="page narrow">
      <h1>Awarded works</h1>
      ${tenderDated(C)}
      <p class="lead">Road, park and lake works awarded ${esc(awardWindow(C))}. Tender records do not reliably name a ward, so works are shown by city corporation. Tap a corporation on the map.</p>
      <div class="citywrap" id="city"><p class="loading">Drawing the corporations…</p></div>
      <div class="pick" id="pick" aria-live="polite"><span class="hint">No corporation selected yet.</span></div>
      <ul class="links corp-key">${ORDER.filter(c => C.corporations[c]).map(c => `<li><a href="#/coming/${c}"><span><i class="sw sw-${c}" aria-hidden="true"></i>${esc(CORPS[c])}<small>${count(c)} works${P?.corporations[c] ? ` · ${P.corporations[c].length} budget promises` : ''}</small></span>${icon('next')}</a></li>`).join('')}</ul>
      <p>Only works with a chosen contractor are listed. Open tenders are not included. The records give the time allowed to build, not a start date. We do not know whether construction has started.</p>
      <p class="fine">Big projects such as flyovers and corridors are tendered by B-SMILE, a company under the Greater Bengaluru Authority. Its tenders are not yet in these lists. ${learnLink('b-smile', 'What is B-SMILE?', '#/coming')}</p>
    </section>`;
    const [W, shapes, { cityMap }] = await Promise.all([get('wards.json'), get('wardshapes.json'), import('../svgmap.js')]);
    const city = main.querySelector('#city'), pick = main.querySelector('#pick');
    if (!city.isConnected) return;
    city.innerHTML = cityMap(shapes, W.wards);
    const svg = city.querySelector('svg');
    svg.classList.add('bycorp');
    svg.setAttribute('aria-label', 'Map of the five city corporations. Tap one to see its awarded works.');
    svg.addEventListener('click', e => {
      const c = e.target.dataset?.corp;
      if (!c) return;
      svg.dataset.corp = c;
      pick.innerHTML = `<span><b>${esc(CORPS[c])}</b><span class="hint">${count(c)} works awarded ${esc(awardWindow(C))}.</span></span>
        <a class="btn small" href="#/coming/${c}">See the works${icon('next')}</a>`;
    });
    return;
  }
  const list = C.corporations[corp];
  const promises = P?.corporations[corp] || [];
  const here = `#/coming/${corp}`;
  setTitle(`Awarded works in ${CORPS[corp]}`);
  main.innerHTML = `
  <section class="page narrow">
    <a class="backbar" href="#/coming">${icon('back')}<span>All corporations</span></a>
    <h1>Awarded works in ${esc(CORPS[corp])}</h1>
    ${tenderDated(C)}
    <p class="lead">${list.length} works awarded ${esc(awardWindow(C))}. Tender records do not reliably name a ward, so they are listed for the whole corporation.</p>
    <p>The records give the time allowed to build, not a start date. We do not know whether construction has started.</p>
    ${corp === 'bbmp' ? '<p class="warn">These were issued by BBMP before the five corporations took over.</p>' : ''}
    ${promises.length ? `<nav class="faq-jump c-jump" aria-label="Parts of this page"><a href="${here}#awarded">Awarded works (${list.length})</a><a href="${here}#promised">Promised in the 2026-27 budget (${promises.length})</a></nav>` : ''}
    <h2 id="awarded" class="c-h2">Awarded works</h2>
    <ul class="coming-list">${list.map((t, i) => `
      <li${i >= 20 ? ' hidden' : ''}>
        <p class="c-sec">${t.sectors.map(s => SECTORS[sectorOf(s)] || s).join(', ')}</p>
        ${tenderHead(t)}
        <dl class="mini">
          <div><dt>Awarded</dt><dd>${niceDate(t.awarded)}</dd></div>
          <div><dt>Contractor</dt><dd>${esc(t.contractor || 'Not named in the record')}</dd></div>
          ${t.value_rs ? `<div><dt>Tender value</dt><dd>${money(t.value_rs)}</dd></div>` : ''}
          <div><dt>Time allowed</dt><dd>${t.completion_days ? `${daysWords(t.completion_days)} to complete` : t.files_read === false ? 'Tender files not read yet' : 'Not found in the tender files'}</dd></div>
          <div><dt>Start date</dt><dd>Not in the records</dd></div>
          <div><dt>Repair period</dt><dd>${t.dlp_days ? `${daysWords(t.dlp_days)} after completion` : t.files_read === false ? 'Tender files not read yet' : 'Not found in the tender files'}</dd></div>
        </dl>
        ${tenderOfficial(t)}
        <p class="c-foot">${t.kppp ? `<a href="${esc(t.kppp)}" target="_blank" rel="noopener">Tender ${esc(t.tender)}</a>` : esc(t.tender)} ${t.completion_days ? `<span>Time allowed: ${esc(reviewSay(t.review))}</span>` : ''}</p>
      </li>`).join('')}</ul>
    ${list.length > 20 ? `<button class="btn more" type="button">Show all ${list.length}</button>` : ''}
    <p class="aside">${learnLink('tendering-process', 'How a tender becomes a contract', here)}</p>
    ${promises.length ? promiseSection(promises, corp) : ''}
  </section>`;
  bindPromises(main);
  main.querySelector('.coming-list:not(.promise-list) + .more')?.addEventListener('click', e => {
    main.querySelectorAll('.coming-list:not(.promise-list) li[hidden]').forEach(li => { li.hidden = false; });
    e.currentTarget.remove();
  });
}

// ---- Budget promises 2026-27 (17 Nov 2026) ----
// From data/site/promises.json (build_promises.py). The tender check is by a
// rule or by Claude; no person has checked it yet. Each row says so.
const P_SECTOR = {
  roads: 'Roads', footpaths: 'Footpaths', drains: 'Drains', flyovers_bridges: 'Flyovers and bridges', streetlights: 'Streetlights',
  traffic_mobility: 'Traffic and mobility', parks: 'Parks', lakes: 'Lakes', trees_greening: 'Trees and greening', playgrounds: 'Playgrounds',
  water_supply: 'Water supply', waste: 'Waste', buildings: 'Buildings', other: 'Other',
};
const P_SHOW = 20;
function promiseRow(r) {
  const checked = r.human_reviewed ? 'Checked by a person.' : 'Not yet checked by a person.';
  return `<li data-sector="${esc(r.sector)}">
    <p class="c-sec">${esc(P_SECTOR[r.sector] || r.sector)}</p>
    <h3>${esc(r.what)}</h3>
    <dl class="mini">
      ${r.places ? `<div><dt>Places named</dt><dd>${esc(r.places)}</dd></div>` : ''}
      ${r.amount_rs ? `<div><dt>Amount in the speech</dt><dd>${money(r.amount_rs)}</dd></div>` : ''}
      <div><dt>Tender check</dt><dd>${esc(r.verdict)}${r.tendered_by ? ` (${esc(r.tendered_by)})` : ''}</dd></div>
      ${r.tenders.length ? `<div><dt>Tenders found</dt><dd>${r.tenders.map(t => `${esc(t.number)} <small>${esc(t.status)}, ${niceDate(t.published)}</small>`).join('<br>')}</dd></div>` : ''}
    </dl>
    ${r.quote ? `<blockquote class="p-quote">“${esc(r.quote)}”<cite>Budget speech 2026-27, page ${r.page}</cite></blockquote>` : ''}
    <p class="c-foot"><span>${checked}</span></p>
  </li>`;
}
function promiseSection(rows, corp) {
  const secs = [...new Set(rows.map(r => r.sector))].sort((a, b) => (P_SECTOR[a] || a).localeCompare(P_SECTOR[b] || b));
  return `
    <h2 id="promised" class="c-h2">Promised in the 2026-27 budget</h2>
    <p>Works that ${esc(CORPS[corp])}’s 2026-27 budget speech promised, and whether we found a tender for each. A promise in the speech does not show the money was released or spent. A missing tender does not show the work will not happen.</p>
    <p class="warn">Not yet checked by a person. The promises were read from the speech by AI, and the tender check was done by a rule or by Claude.</p>
    <label class="p-filter">Sector <select id="psec"><option value="">All (${rows.length})</option>${secs.map(s => `<option value="${esc(s)}">${esc(P_SECTOR[s] || s)} (${rows.filter(r => r.sector === s).length})</option>`).join('')}</select></label>
    <ul class="coming-list promise-list">${rows.map(promiseRow).join('')}</ul>
    <button class="btn more p-more" type="button" hidden>Show all</button>`;
}
function bindPromises(main) {
  const ul = main.querySelector('.promise-list');
  if (!ul) return;
  const sel = main.querySelector('#psec'), more = main.querySelector('.p-more');
  let all = false;
  const apply = () => {
    const pick = [...ul.children].filter(li => !sel.value || li.dataset.sector === sel.value);
    [...ul.children].forEach(li => { li.hidden = true; });
    pick.forEach((li, i) => { li.hidden = !all && i >= P_SHOW; });
    more.hidden = all || pick.length <= P_SHOW;
    more.textContent = `Show all ${pick.length}`;
  };
  sel.addEventListener('change', () => { all = false; apply(); });
  more.addEventListener('click', () => { all = true; apply(); });
  apply();
}
