// FAQs (19 Nov 2026): one page for every explainer and every FAQ.
// Explainers (data/site/learn/*.json) sit under five groups, named by what the
// reader wants to know. Each answer shows the explainer's "In short", then
// "Read more" opens the rest. #/how and #/how/<slug> open this page at that
// answer (app.js), so links from work and ward pages keep working.
// Kinds of work: roads only, in three groups. Parks and lakes have no
// classification in our data, so they are not listed (19 Nov 2026).
import { get, esc, icon, money, CORPS, setTitle, fold, cleanTitle } from '../ui.js';

// ---- Kinds of road work ----
// The ten kinds the site reads from bill titles (insights/build_insights_v2.py
// KIND), wording as on the site since 17 Nov. Ids k-<key> are linked from the
// work page's "How this surface works" (site/illo.js).
const KINDS = [
  ['Build new', [
    ['widen', 'Widening and new roads', '<p>Making a road wider, or building a road where there was none.</p>'],
    ['foot', 'Footpaths and kerbs', '<p>Building or relaying footpaths (often with paver blocks) and the kerb stones at their edge.</p>'],
    ['drain', 'Drains', '<p>Roadside drains that take rainwater off the road, with cover slabs. They often come in the same package as the road.</p>'],
  ]],
  ['Renew', [
    ['asph', 'Asphalting and resurfacing', `<p>A fresh top layer of tar (bitumen) mix on an old tar road. The road under it stays. For city roads the code suggests a top layer of 30–40 mm.</p>
      <p>Fits a tar road that is still sound but worn.</p>`],
    ['wt', 'White-topping', `<p>A concrete layer, 100 mm or more thick, laid on top of an old tar road. It costs more than asphalting and is meant to last 15–20 years.</p>
      <p>BBMP packages often include footpaths and ducts for cables and pipes in the same cost.</p>`],
    ['conc', 'Concrete (CC) roads', '<p>A road built as a cement concrete slab, often on narrow residential streets. It is designed for heavy or long-term use.</p>'],
    ['comp', 'Comprehensive development', '<p>One package that renews a whole street: road surface, drains, footpaths, and sometimes ducts and streetlights.</p>'],
  ]],
  ['Repair and upkeep', [
    ['pot', 'Potholes and patches', '<p>Repair of small damaged spots: hot mix, cold mix or other patching material. It is routine upkeep, not renewal of the road.</p>'],
    ['dug', 'Restoring dug-up roads', '<p>Making a road good again after a trench was cut for a pipe, cable or drain.</p>'],
    ['maint', 'Maintenance', '<p>Upkeep of roads already built, often under a yearly contract for a set of roads.</p>'],
  ]],
];

// ---- Explainers: where our data cannot answer, and records to read with them ----
// (moved from views/learn.js, 19 Nov 2026)
const GAPS = {
  'contractor-selection': 'Our tender data names the winning bidder only. It does not include the other bidders or their prices.',
  'tender-exemptions': 'A work with no tender link on this site may still have been tendered. Most BBMP documents do not print the tender number, so a missing link is not evidence of an exemption.',
  'repair-obligations-dlp': 'For about half of the road works, we do not yet know the repair period dates.',
  'funding-and-approval': 'We show the budget head printed on the bills. We have read the sanction order for about a quarter of road works.',
};
const RELATED = {
  'repair-obligations-dlp': [['#/q/who-must-fix', 'Which completed works must still be repaired for free?'], ['#/big', 'Repair periods running, by sector']],
  'contractor-selection': [['#/q/how-tender', 'How is a contractor chosen?'], ['#/coming', 'Awarded works by corporation']],
  'tendering-process': [['#/q/ktpp', 'What does the tender law, the KTPP Act, say?'], ['#/coming', 'Awarded works by corporation'], ['#/q/skip-tender', 'Can a work skip tendering?']],
  'tender-exemptions': [['#/q/skip-tender', 'Can a work skip tendering?'], ['#/q/ktpp', 'What does the tender law, the KTPP Act, say?']],
  'funding-and-approval': [['#/q/why-built', 'Why was this work built? Who asked for it?'], ['#/q/money-source', 'Where does the money for a work come from?']],
  'amrutha-nagarothana': [['#/q/amrutha', 'The largest Amrutha Nagarothana works'], ['#/q/money-source', 'Where does the money for a work come from?']],
  'approval-powers': [['#/q/money-source', 'Where does the money for a work come from?']],
  'what-counts-as-road-work': [['#/big', 'Road, park and lake works across Bengaluru']],
  'types-of-road-work': [['#/big', 'Road, park and lake works across Bengaluru']],
};

// ---- The groups (five approved 19 Nov 2026; "steps" added at the top the same day) ----
// Each entry: an explainer slug, 'kinds' (the types-of-road-work explainer
// with the kinds of work), or 'roles' / 'budget'.
const GROUPS = [
  ['steps', 'How a public work gets done', 'list', ['how-a-work-gets-done']],
  ['money', 'Where the money comes from', 'rupee', ['funding-and-approval', 'amrutha-nagarothana', 'brand-bengaluru', 'b-smile', 'approval-powers']],
  ['contractor', 'How a contractor is chosen', 'tender', ['tendering-process', 'tender-exemptions', 'contractor-selection']],
  ['after', 'After the work is done', 'repair', ['repair-obligations-dlp']],
  ['kinds', 'What kind of work it was', 'road', ['kinds', 'what-counts-as-road-work']],
  ['engage', 'How to get involved', 'person', ['roles', 'budget']],
];

// ---- From PED_Interface_v1.html (was on the ward page), copied as written ----
const V1_ROLES = `
    <div class="v1-sec" id="roles-chart">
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
    <div class="v1-sec" id="budget-cal">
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

const item = (id, q, body) => `<div class="faq-item" id="${id}">${fold(esc(q), body, { cls: 'v2-fold' })}</div>`;

function backLink(from) {
  if (!from) return '';
  const text = from.startsWith('#/work/') ? 'Back to this work' : from.startsWith('#/ward/') ? 'Back to the ward' : from.startsWith('#/q/') ? 'Back to the question' : 'Back';
  return `<a class="backbar" href="${esc(from)}">${icon('back')}<span>${text}</span></a>`;
}

// Split an explainer into its "In short" part and the rest. Headings drop two
// levels (h2 -> h4), because the page uses h2 for groups and h3 for answers.
function split(html) {
  const doc = document.createElement('div');
  doc.innerHTML = html;
  doc.querySelectorAll('h3').forEach(h => { const n = document.createElement('h5'); n.innerHTML = h.innerHTML; h.replaceWith(n); });
  doc.querySelectorAll('h2').forEach(h => { const n = document.createElement('h4'); n.innerHTML = h.innerHTML; h.replaceWith(n); });
  const nodes = [...doc.children];
  const label = nodes.findIndex(n => /^in short$/i.test(n.textContent.trim()));
  const firstHead = nodes.findIndex(n => n.tagName === 'H4');
  const end = firstHead < 0 ? nodes.length : firstHead;
  const short = [], rest = [];
  nodes.forEach((n, i) => {
    if (i === label) return;
    // The note on source types belongs with the sources, not the short answer.
    if (i > label && i < end && !/^Source type in brackets/.test(n.textContent.trim())) short.push(n.outerHTML);
    else if (i >= end || /^Source type in brackets/.test(n.textContent.trim())) rest.push(n);
  });
  return { short: short.join(''), rest };
}

// "The words on a bill": the glossary part of the types-of-road-work explainer.
function takeSection(rest, title) {
  const i = rest.findIndex(n => n.tagName === 'H4' && n.textContent.trim() === title);
  if (i < 0) return { section: '', rest };
  let j = i + 1;
  while (j < rest.length && rest[j].tagName !== 'H4') j++;
  return { section: rest.slice(i + 1, j).map(n => n.outerHTML).join(''), heading: rest[i].textContent.trim(), rest: [...rest.slice(0, i), ...rest.slice(j)] };
}

function answer(slug, L, extra = '') {
  const { short, rest: r0 } = split(L.html);
  let rest = r0, words = '';
  if (slug === 'types-of-road-work') {
    const t = takeSection(rest, 'The words on a bill');
    rest = t.rest;
    if (t.section) words = `<div class="faq-words" id="bill-words"><h4>${esc(t.heading)}</h4><div class="prose">${t.section}</div></div>`;
  }
  const rel = RELATED[slug] || [];
  return `<div class="faq-ans" id="${slug}">
      <h3>${esc(cleanTitle(L.title))}</h3>
      <div class="prose faq-short">${short}</div>
      ${GAPS[slug] ? `<div class="limits"><h4>What our data can and cannot show</h4><p>${esc(GAPS[slug])}</p></div>` : ''}
      ${extra}${words}
      ${rest.length ? fold('Read more', `<div class="prose">${rest.map(n => n.outerHTML).join('')}</div>`, { cls: 'v2-fold faq-more' }) : ''}
      ${rel.length ? `<div class="faq-rel"><h4>Related records</h4><ul class="links">${rel.map(([h, t]) => `<li><a href="${h}"><span>${esc(t)}</span>${icon('next')}</a></li>`).join('')}</ul></div>` : ''}
    </div>`;
}

const kindsHtml = () => `<div class="faq-kinds">${KINDS.map(([g, items]) => `
      <h4>${esc(g)}</h4>
      ${items.map(([k, name, body]) => item(`k-${k}`, name, body)).join('')}`).join('')}
    </div>`;

export async function vFaq(p, main) {
  setTitle('FAQs');
  // Coming from a ward page, the budget answer shows that ward's corporation first.
  const corp = SPEECH[p.query.get('corp')] ? p.query.get('corp') : null;
  const speeches = corp ? speechBlock(corp) : Object.keys(SPEECH).map(speechBlock).join('');
  const slugs = GROUPS.flatMap(g => g[3]).map(s => (s === 'kinds' ? 'types-of-road-work' : s)).filter(s => s !== 'roles' && s !== 'budget');
  const L = Object.fromEntries(await Promise.all(slugs.map(s => get(`learn/${s}.json`).then(d => [s, d]).catch(() => [s, null]))));
  const part = s => {
    if (s === 'roles') return item('roles', 'Roles and responsibilities', V1_ROLES);
    if (s === 'budget') return item('budget', 'How to get your ward’s needs into GBA’s next year’s budget?', V1_BUDGET(speeches));
    if (s === 'kinds') return L['types-of-road-work'] ? answer('types-of-road-work', L['types-of-road-work'], kindsHtml()) : '';
    return L[s] ? answer(s, L[s]) : '';
  };
  main.innerHTML = `
  <article class="v2 faq page narrow">
    ${backLink(p.query.get('from'))}
    <h1>FAQs</h1>
    <nav class="faq-jump" aria-label="Parts of this page">
      ${GROUPS.map(([id, name]) => `<a href="#/faq#${id}">${esc(name)}</a>`).join('')}
    </nav>
    ${GROUPS.map(([id, name, ic, items]) => `
    <section class="faq-sec" id="${id}" aria-labelledby="h-${id}">
      <h2 id="h-${id}">${icon(ic)}<span>${esc(name)}</span></h2>
      ${items.map(part).join('')}
    </section>`).join('')}
  </article>`;
  // A link to one answer (#/faq#budget, #/faq#k-wt) opens it.
  const target = p.anchor && main.querySelector(`#${CSS.escape(p.anchor)}`);
  (target?.tagName === 'DETAILS' ? target : target?.querySelector(':scope > details'))?.setAttribute('open', '');
}
