import { get, esc, icon, money, niceDate, daysWords, CORPS, SECTORS, sectorOf, reviewSay, learnLink, setTitle, awardWindow, tenderDated, notFound , tenderHead, tenderOfficial } from '../ui.js';

const ORDER = ['central', 'east', 'north', 'south', 'west', 'bbmp', 'gba'];

export async function vComing(p, main) {
  const C = await get('coming.json');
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
      <ul class="links corp-key">${ORDER.filter(c => C.corporations[c]).map(c => `<li><a href="#/coming/${c}"><span><i class="sw sw-${c}" aria-hidden="true"></i>${esc(CORPS[c])}<small>${count(c)} works</small></span>${icon('next')}</a></li>`).join('')}</ul>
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
  </section>`;
  main.querySelector('.more')?.addEventListener('click', e => {
    main.querySelectorAll('.coming-list li[hidden]').forEach(li => { li.hidden = false; });
    e.currentTarget.remove();
  });
}
