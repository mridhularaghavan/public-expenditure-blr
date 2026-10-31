import { get, esc, icon, money, niceDate, daysWords, CORPS, SECTORS, ladder, learnLink, setTitle } from '../ui.js';

const ORDER = ['central', 'east', 'north', 'south', 'west', 'bbmp', 'gba'];

export async function vComing(p, main) {
  const C = await get('coming.json');
  const corp = p.parts[1];
  if (!corp || !C.corporations[corp]) {
    setTitle('Coming up');
    main.innerHTML = `
    <section class="page">
      <a class="backbar" href="#/">${icon('back')}<span>Find your area</span></a>
      <h1>Coming up</h1>
      <p class="lead">Road, park and lake works awarded between 29 Apr and 29 Oct 2026. Open tenders are not included: only works with a chosen contractor.</p>
      <ul class="qlist">${ORDER.filter(c => C.corporations[c]).map(c => `<li><a href="#/coming/${c}"><span>${esc(CORPS[c])}<small>${C.corporations[c].length} works</small></span>${icon('next')}</a></li>`).join('')}</ul>
    </section>`;
    return;
  }
  const list = C.corporations[corp];
  const here = `#/coming/${corp}`;
  setTitle(`Coming up in ${CORPS[corp]}`);
  main.innerHTML = `
  <section class="page">
    <a class="backbar" href="#/coming">${icon('back')}<span>All corporations</span></a>
    <h1>Coming up in ${esc(CORPS[corp])}</h1>
    <p class="lead">${list.length} works awarded in the last six months. Tenders rarely name a ward reliably, so they are listed for the whole corporation.</p>
    ${corp === 'bbmp' ? '<p class="warn">These were issued by BBMP before the five corporations took over.</p>' : ''}
    <ul class="coming-list">${list.map(t => `
      <li>
        <p class="c-sec">${t.sectors.map(s => SECTORS[s + (s.endsWith('s') ? '' : 's')] || s).join(', ')}</p>
        <h2>${esc(t.title)}</h2>
        <dl class="mini">
          <div><dt>Awarded</dt><dd>${niceDate(t.awarded)}</dd></div>
          <div><dt>Contractor</dt><dd>${esc(t.contractor || 'Not named in the record')}</dd></div>
          ${t.value_rs ? `<div><dt>Tender value</dt><dd>${money(t.value_rs)}</dd></div>` : ''}
          <div><dt>Time to build</dt><dd>${t.completion_days ? `${daysWords(t.completion_days)} allowed for completion. Start date not available.` : 'Not found in the tender files. Start date not available.'}</dd></div>
          <div><dt>Repair guarantee</dt><dd>${t.dlp_days ? `${daysWords(t.dlp_days)} after completion` : 'Not found in the tender files'}</dd></div>
        </dl>
        <p class="c-foot">${t.kppp ? `<a href="${esc(t.kppp)}" target="_blank" rel="noopener">Tender ${esc(t.tender)}</a>` : esc(t.tender)} ${t.completion_days ? ladder(t.review) : ''}</p>
      </li>`).join('')}</ul>
    <p class="aside">${learnLink('tendering-process', 'How a tender becomes a contract', here)}</p>
  </section>`;
}
