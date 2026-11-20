import { get, esc, money, niceDate, setTitle, awardWindow, tenderDated } from '../ui.js';
import { SITE, reportHref } from '../config.js';

// About this site. Every statement here must be supported by the data or a
// decision on record. Facts only Janaagraha can supply (contact, licence,
// terms, correction form) come from site/config.js. A missing one shows as
// "Not yet published", never as invented text.

export async function vAbout(p, main) {
  setTitle('About');
  const [M, C] = await Promise.all([get('meta.json'), get('coming.json').catch(() => null)]);
  const works = Object.values(M.city).reduce((a, c) => a + c.works, 0);
  const form = SITE.reportForm;
  const credits = SITE.credits?.length ? `, with contributions from ${esc(SITE.credits.join(', ').replace(/, ([^,]*)$/, ' and $1'))}` : '';
  const sections = [
    ['do', 'What you can do', `
      <p>Start with a ward or a question. See which works were paid for, who was paid, whether completion is recorded, and which works were awarded recently.</p>
      <ul>
        <li><a class="textlink" href="#/wards">Find your ward</a> and see its recorded works.</li>
        <li>Open a work for its bills, documents and timeline. Download any ward or work as Excel.</li>
        <li>Report a problem with a work itself on BBMP's Sahaaya (1533)${SITE.sahaaya ? `: <a class="textlink" href="${esc(SITE.sahaaya)}" target="_blank" rel="noopener">Report on Sahaaya (1533)</a>` : ''}.</li>
        <li>Report a mistake on this site: see <a class="textlink" href="#/about#corrections">Corrections</a>.</li>
      </ul>`],
    ['who', 'Who made this, and how to contact us', `
      <p>A public-interest project by ${esc(SITE.owner)}, prepared from public records${credits}.</p>
      ${SITE.contact ? `<p>Write to us at <a class="textlink" href="mailto:${esc(SITE.contact)}">${esc(SITE.contact)}</a>.</p>` : ''}`],
    ['credits', 'Sources and credits', `
      <ul>
        <li><b>Bills and payments:</b> <a class="textlink" href="https://github.com/Vonter/blr-municipal-accounts" target="_blank" rel="noopener">blr-municipal-accounts</a>, by Vonter (Vivek Matthew). Source: BBMP IFMS and Works Bill portals.</li>
        <li><b>Tenders:</b> <a class="textlink" href="https://github.com/Vonter/blr-tenders-bids" target="_blank" rel="noopener">blr-tenders-bids</a>, by Vonter (Vivek Matthew), through <a class="textlink" href="https://tendersir.bengawalk.com" target="_blank" rel="noopener">TenderSir</a>. Source: KPPP.</li>
        <li><b>Budget speeches:</b> read from <a class="textlink" href="https://data.opencity.in/dataset/gba-corporation-budgets-2026-27" target="_blank" rel="noopener">GBA corporation budgets 2026-27</a>, on OpenCity.</li>
      </ul>
      <p>This site contains information from these databases, made available under the <a class="textlink" href="https://opendatacommons.org/licenses/odbl/" target="_blank" rel="noopener">Open Database License (ODbL)</a>.</p>`],
    ['coverage', 'What data is covered, and to what date', `
      <ul>
        <li><b>Bills:</b> ${works.toLocaleString('en-IN')} works, ${money(M.city_paid_rs)} paid, ${niceDate(M.bills_from)} to ${niceDate(M.bills_to)}.</li>
        <li><b>Awarded works:</b> tenders awarded to a contractor${C ? ` ${esc(awardWindow(C))}` : ''}, from the state tender portal, KPPP.</li>
        <li><b>Sectors:</b> roads, parks, lakes, drains, streetlights and water supply. Awarded works cover roads, parks and lakes only.</li>
        <li><b>Wards:</b> the 369 wards drawn in 2025. Older records use older ward maps. We match them to the new wards by area, not by name.</li>
        <li><b>Repair periods:</b> read from each work's documents. A repair period is "running" if it ends today or later.</li>
      </ul>
      ${tenderDated(M)}
      ${M.built ? `<p class="dated">Site last updated ${niceDate(M.built)}.</p>` : ''}`],
    ['method', 'How facts are checked', `
      <ul>
        <li><b>Bills</b> come from BBMP's payment system as tables. They are not read by AI.</li>
        <li><b>Documents</b> uploaded with the bills (work orders, agreements, completion certificates, Road History sheets) are mostly scans. An AI model read them and pulled out dates, amounts and tender numbers.</li>
        <li><b>Automatic checks</b> test some of those readings with fixed rules. For example, a completion certificate is used only if it does not name a different job.</li>
        <li><b>Human review:</b> a person has checked only a small number of facts. Each fact on a work page says, in words, whether AI read it, whether a rule checked it, and whether a person checked it. These are three separate things.</li>
        <li><b>Links between records</b>, such as a work and its tender, record how they were made and how confident we are. A missing link is not evidence that something did not happen.</li>
      </ul>`],
    ['limits', 'What the records cannot establish', `
      <ul>
        <li>This is not an audit. A missing document does not show wrongdoing. A high cost does not show overpricing.</li>
        <li>Many works are known only to an old ward that now lies across several new wards. A ward's totals count only works from old wards that lie mostly (more than half) in the ward. Works from old wards that only partly overlap it are listed with their full package value. That value is not this ward's spending. Even in the first group, a work may lie outside the ward.</li>
        <li>A payment does not show that a work was completed. "Completion not recorded" does not show that it was left unfinished.</li>
        <li>For awarded works, the records give the time allowed, not a start date. We do not know whether construction has started.</li>
        <li>AI readings can be wrong. Where it matters, open the source document linked beside the fact.</li>
      </ul>`],
    ['corrections', 'Corrections', `
      <p>If a record looks wrong, tell us. Note the job number shown on the work page: it identifies the record. Say what is wrong and, if you can, where the right information is.</p>
      ${form ? `<p><a class="pill dark" data-report href="${esc(reportHref())}" target="_blank" rel="noopener">Report an issue</a></p>` : ''}
      ${SITE.corrections?.length ? `<h3>What was corrected, and when</h3><ul>${SITE.corrections.map(c => `<li><b>${niceDate(c.date)}:</b> ${esc(c.what)}</li>`).join('')}</ul>` : ''}`],
    ['privacy', 'Terms and location privacy', `
      ${SITE.terms || ''}
      <p><b>Your location.</b> Find a ward asks your browser for your location, to show the wards near you. The location is used on your device only. This site does not store it or send it to us.</p>
      <p>The street map comes from OpenFreeMap or OpenStreetMap, which see the map area your device asks for. An address you search for is sent to OpenStreetMap's Nominatim service.</p>`],
  ];
  main.innerHTML = `
  <article class="page about">
    <header class="about-head">
      <h1>About Public Works Bengaluru</h1>
      <p class="lead">A Janaagraha public-interest project that helps Bengaluru residents find public works, follow recorded payments, inspect source records and report problems.</p>
    </header>
    <div class="article two">
      <nav class="toc" aria-label="Contents"><details><summary><h2>On this page</h2></summary><ol>${sections.map(([id, t]) => `<li><a href="#/about#${id}">${esc(t)}</a></li>`).join('')}</ol></details></nav>
      <div class="prose">
        ${sections.map(([id, t, body]) => `<section id="${id}"><h2>${esc(t)}</h2>${body}</section>`).join('')}
      </div>
    </div>
  </article>`;
  // On a phone the contents start folded, so the page opens on its text.
  if (matchMedia('(min-width: 960px)').matches) main.querySelector('.about .toc details').open = true;
}
