import { get, esc, money, niceDate, setTitle, awardWindow } from '../ui.js';

// About this site. Every statement here must be supported by the data or a
// decision on record. Where an input is still missing (contact details,
// legal wording, commitments), the page says so with a .todo note instead of
// inventing it.
const TODO = text => `<p class="todo">${esc(text)}</p>`;

export async function vAbout(p, main) {
  setTitle('About');
  const [M, C] = await Promise.all([get('meta.json'), get('coming.json').catch(() => null)]);
  const works = Object.values(M.city).reduce((a, c) => a + c.works, 0);
  const sections = [
    ['purpose', 'What this site is for', `
      <p>This site follows public money spent on roads, parks, lakes, drains, streetlights and water supply in Bengaluru. Start with a ward or a question. See which works were paid for, who was paid, whether completion is recorded, and which works were awarded recently.</p>
      <p>It is prepared by Janaagraha from public records.</p>
      ${TODO('Who maintains the site day to day, and how to reach them.')}`],
    ['coverage', 'What it covers, and how current it is', `
      <ul>
        <li><b>Past works:</b> ${works.toLocaleString('en-IN')} road, park and lake works with BBMP bills, ${money(M.city_paid_rs)} in total. Bills run from ${niceDate(M.bills_from)} to ${niceDate(M.bills_to)}. This part is fixed: no newer bills are included.</li>
        <li><b>Repair periods:</b> worked out from completion certificates, Road History sheets and agreements read for these works. "Running" means the end date is today or later.</li>
        <li><b>Awarded works:</b> tenders awarded to a contractor${C ? ` ${esc(awardWindow(C))}` : ''}. Source: the Tendersir copy of the state portal KPPP, and the tender files. Latest update: ${niceDate(M.tenders_as_of)}.</li>
        <li><b>Sectors:</b> roads (including packages that also cover drains and footpaths), parks, lakes, drains, streetlights and water supply. Playgrounds are not included: we have no playground records yet. Awarded works cover roads, parks and lakes only so far.</li>
        <li><b>Wards:</b> the 369 wards drawn in 2025. Older records name a ward on the 198, 225 or 243-ward map. We place them by the area each old ward shares with each new ward, never by name.</li>
      </ul>
      ${TODO('How often awarded works will be updated.')}`],
    ['method', 'How the data was prepared', `
      <ul>
        <li><b>Bills</b> come from BBMP's payment system as tables. They are not read by AI.</li>
        <li><b>Documents</b> uploaded with the bills (work orders, agreements, completion certificates, Road History sheets) are mostly scans. An AI model read them and pulled out dates, amounts and tender numbers.</li>
        <li><b>Automatic checks</b> test some of those readings with fixed rules. For example, a completion certificate is used only if it does not name a different job.</li>
        <li><b>Human review:</b> a person has checked only a small number of facts. Each fact on a work page says, in words, whether AI read it, whether a rule checked it, and whether a person checked it. These are three separate things.</li>
        <li><b>Links between records</b>, such as a work and its tender, record how they were made and how confident we are. A missing link is not evidence that something did not happen.</li>
      </ul>`],
    ['limits', 'Limits and disclaimers', `
      <ul>
        <li>This is not an audit. A missing document does not show wrongdoing. A high cost does not show overpricing.</li>
        <li>Many works are known only to an old ward that now lies across several new wards. Ward pages separate works from old wards that lie mostly (90% or more) in the ward from works in old wards that only partly overlap it. Even in the first group, a work may lie outside the ward. Money in the second group is not this ward's spending.</li>
        <li>A payment does not show that a work was completed. "Completion not recorded" does not show that it was left unfinished.</li>
        <li>For awarded works, the records give the time allowed, not a start date. We do not know whether construction has started.</li>
        <li>AI readings can be wrong. Where it matters, open the source document linked beside the fact.</li>
      </ul>
      ${TODO('Legal disclaimer and terms of use, as agreed with Janaagraha.')}`],
    ['privacy', 'Privacy', `
      <ul>
        <li>We publish contractor names, which are public. We do not publish contractor identity papers (PAN cards, GST certificates, trade licences), phone numbers or e-mail addresses.</li>
        <li>"Use my location" runs in your browser to find your ward. The location is not sent to us.</li>
      </ul>
      ${TODO('Privacy notice for site visitors (hosting logs, any analytics), and the data licence for downloads.')}`],
    ['roadmap', 'What may come next', `
      <p><b>Commitments:</b> none announced yet.</p>
      <p><b>Ideas we are considering</b> (not commitments):</p>
      <ul>
        <li>A review step, so a person checks records before they are published.</li>
        <li>Placing more works on a road map, not only in a ward.</li>
        <li>Awarded works by ward, where the tender records allow it.</li>
      </ul>
      ${TODO('Public roadmap: which of these are commitments, and by when.')}`],
    ['corrections', 'Corrections and feedback', `
      <p>If a record looks wrong, note the job number shown on the work page. It identifies the record.</p>
      ${TODO('How to report a correction or send feedback (address or form), and how to contribute.')}`],
  ];
  main.innerHTML = `
  <article class="page about">
    <div class="article two">
      <nav class="toc" aria-label="Contents"><h2>On this page</h2><ol>${sections.map(([id, t]) => `<li><a href="#/about#${id}">${esc(t)}</a></li>`).join('')}</ol></nav>
      <div class="prose">
        <h1>About this site</h1>
        ${sections.map(([id, t, body]) => `<section id="${id}"><h2>${esc(t)}</h2>${body}</section>`).join('')}
      </div>
    </div>
  </article>`;
}
