import { get, esc, money, niceDate, setTitle, awardWindow, tenderDated } from '../ui.js';
import { SITE, reportHref } from '../config.js';

// About this site. Every statement here must be supported by the data or a
// decision on record. Facts only Janaagraha can supply (contact, licence,
// terms, correction form) come from site/config.js. A missing one shows as
// "Not yet published", never as invented text.
const GAP = what => `<p class="gap">Not yet published: ${esc(what)}.</p>`;

export async function vAbout(p, main) {
  setTitle('About');
  const [M, C] = await Promise.all([get('meta.json'), get('coming.json').catch(() => null)]);
  const works = Object.values(M.city).reduce((a, c) => a + c.works, 0);
  const form = SITE.reportForm;
  const sections = [
    ['purpose', 'What this site is for', `
      <p>This site follows public money spent on roads, parks, lakes, drains, streetlights and water supply in Bengaluru. Start with a ward or a question. See which works were paid for, who was paid, whether completion is recorded, and which works were awarded recently.</p>
      <p>It is prepared by ${esc(SITE.owner)} from public records${SITE.credits?.length ? `, with contributions from ${esc(SITE.credits.join(', ').replace(/, ([^,]*)$/, ' and $1'))}` : ''}.${SITE.contact ? ` Write to us at <a class="textlink" href="mailto:${esc(SITE.contact)}">${esc(SITE.contact)}</a>.` : ''}</p>
      ${SITE.contact ? '' : GAP('a contact address for the team')}`],
    ['coverage', 'What it covers', `
      <ul>
        <li><b>Bills:</b> ${works.toLocaleString('en-IN')} works, ${money(M.city_paid_rs)} paid, ${niceDate(M.bills_from)} to ${niceDate(M.bills_to)}.</li>
        <li><b>Awarded works:</b> tenders awarded to a contractor${C ? ` ${esc(awardWindow(C))}` : ''}, from the state tender portal, KPPP.</li>
        <li><b>Sectors:</b> roads, parks, lakes, drains, streetlights and water supply. Awarded works cover roads, parks and lakes only.</li>
        <li><b>Wards:</b> the 369 wards drawn in 2025. Older records use older ward maps. We match them to the new wards by area, not by name.</li>
        <li><b>Repair periods:</b> read from each work's documents. A repair period is "running" if it ends today or later.</li>
      </ul>
      ${tenderDated(M)}`],
    ['method', 'How the data was prepared', `
      <ul>
        <li><b>Bills</b> come from BBMP's payment system as tables. They are not read by AI.</li>
        <li><b>Documents</b> uploaded with the bills (work orders, agreements, completion certificates, Road History sheets) are mostly scans. An AI model read them and pulled out dates, amounts and tender numbers.</li>
        <li><b>Automatic checks</b> test some of those readings with fixed rules. For example, a completion certificate is used only if it does not name a different job.</li>
        <li><b>Human review:</b> a person has checked only a small number of facts. Each fact on a work page says, in words, whether AI read it, whether a rule checked it, and whether a person checked it. These are three separate things.</li>
        <li><b>Links between records</b>, such as a work and its tender, record how they were made and how confident we are. A missing link is not evidence that something did not happen.</li>
      </ul>`],
    ['limits', 'Limits', `
      <ul>
        <li>This is not an audit. A missing document does not show wrongdoing. A high cost does not show overpricing.</li>
        <li>Many works are known only to an old ward that now lies across several new wards. A ward's totals count only works from old wards that lie mostly (more than half) in the ward. Works from old wards that only partly overlap it are listed with their full package value. That value is not this ward's spending. Even in the first group, a work may lie outside the ward.</li>
        <li>A payment does not show that a work was completed. "Completion not recorded" does not show that it was left unfinished.</li>
        <li>For awarded works, the records give the time allowed, not a start date. We do not know whether construction has started.</li>
        <li>AI readings can be wrong. Where it matters, open the source document linked beside the fact.</li>
      </ul>
      ${SITE.terms || GAP('terms of use, as agreed with Janaagraha')}`],
    ['corrections', 'Corrections and feedback', `
      <p>If a record looks wrong, tell us. Note the job number shown on the work page: it identifies the record. Say what is wrong and, if you can, where the right information is.</p>
      ${form ? `<p><a class="pill dark" href="${esc(reportHref())}" target="_blank" rel="noopener">Report an issue</a></p>` : GAP('the correction form')}`],
  ];
  main.innerHTML = `
  <article class="page about">
    <div class="article two">
      <nav class="toc" aria-label="Contents"><details><summary><h2>On this page</h2></summary><ol>${sections.map(([id, t]) => `<li><a href="#/about#${id}">${esc(t)}</a></li>`).join('')}</ol></details></nav>
      <div class="prose">
        <h1>About this site</h1>
        ${sections.map(([id, t, body]) => `<section id="${id}"><h2>${esc(t)}</h2>${body}</section>`).join('')}
      </div>
    </div>
  </article>`;
  // On a phone the contents start folded, so the page opens on its text.
  if (matchMedia('(min-width: 960px)').matches) main.querySelector('.about .toc details').open = true;
}
