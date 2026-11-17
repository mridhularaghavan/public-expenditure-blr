// FAQs (17 Nov 2026): the kinds of work in each sector, who is responsible
// for what, and how to engage. "Roles and responsibilities" and the budget
// calendar moved here from the ward page, as written.
import { esc, icon, money, CORPS, setTitle, fold } from '../ui.js';

// ---- Kinds of work, by sector ----
// Roads: the ten kinds the site reads from bill titles
// (insights/build_insights_v2.py KIND) and explainers/07_types_of_road_work.md.
// Parks and lakes: no classification in our data. Examples are from the
// 2026-27 budget speeches (pipeline/budget_promises/review_all.csv).
const SECTOR_FAQ = [
  ['roads', 'Roads', 'road', [
    ['Asphalting and resurfacing', `<p>A fresh top layer of tar (bitumen) mix on an old tar road. The road under it stays. For city roads the code suggests a top layer of 30–40 mm.</p>
      <p>Words on a bill: <b>BC</b> (Bituminous Concrete), <b>SDBC</b> (a thinner top layer), <b>DBM</b> (a thicker layer under the top), <b>milling</b> (scraping off the worn top first).</p>
      <p>Fits a tar road that is still sound but worn.</p>`],
    ['White-topping', `<p>A concrete layer, 100 mm or more thick, laid on top of an old tar road. It costs more than asphalting and is meant to last 15–20 years.</p>
      <p>BBMP packages often include footpaths and ducts for cables and pipes in the same cost.</p>`],
    ['Concrete (CC) roads', '<p>A road built as a cement concrete slab, often on narrow residential streets. It is designed for heavy or long-term use.</p>'],
    ['Potholes and patches', '<p>Repair of small damaged spots: hot mix, cold mix or other patching material. It is routine upkeep, not renewal of the road.</p>'],
    ['Restoring dug-up roads', '<p>Making a road good again after a trench was cut for a pipe, cable or drain.</p>'],
    ['Footpaths and kerbs', '<p>Building or relaying footpaths (often with paver blocks) and the kerb stones at their edge.</p>'],
    ['Drains', '<p>Roadside drains that take rainwater off the road, with cover slabs. They often come in the same package as the road.</p>'],
    ['Widening and new roads', '<p>Making a road wider, or building a road where there was none.</p>'],
    ['Comprehensive development', '<p>One package that renews a whole street: road surface, drains, footpaths, and sometimes ducts and streetlights.</p>'],
    ['Maintenance', '<p>Upkeep of roads already built, often under a yearly contract for a set of roads.</p>'],
  ]],
  ['parks', 'Parks', 'park', [
    ['Park development and upgrading', `<p>Building a new park, or upgrading an old one: walking paths, lawns, planting, benches, lighting.</p>
      <p>Examples from the 2026-27 budget speeches: "Development of parks, medians, and lake parks"; "Develop and beautify parks handed over by BDA".</p>`],
    ['Park maintenance', `<p>Upkeep of existing parks: gardening, cleaning, watering and small repairs. Often a yearly contract for a set of parks.</p>
      <p>Example: "Maintenance of 336 parks and 38 road medians".</p>`],
    ['Fencing', '<p>A fence or chain-link boundary to protect a park and keep out encroachment.</p><p>Example: "Erecting chain link fences along boundaries of city corporation parks".</p>'],
    ['Play and exercise equipment', '<p>Children’s play equipment, outdoor gym equipment and walking tracks.</p><p>Example: "Equipping parks with children\'s play equipment, exercise equipment, and walking paths".</p>'],
    ['Toilets and facilities', '<p>Public toilets, seating and other facilities for park visitors.</p><p>Example: "Constructing public toilets in 50 additional parks".</p>'],
    ['Rainwater pits and sponge parks', '<p>Pits and low ground that let rainwater soak into the soil, to recharge groundwater and reduce flooding.</p><p>Examples: "Constructing rainwater harvesting pits in parks"; "Develop sponge parks to absorb excess rainwater and reduce urban flooding".</p>'],
  ]],
  ['lakes', 'Lakes', 'lake', [
    ['Lake development and rejuvenation', `<p>Work to restore a lake: removing silt from the lake bed, strengthening the bund (the raised bank), fixing the channels that bring water in and take it out, and building a walking path around it.</p>
      <p>Examples from the 2026-27 budget speeches: "Comprehensive development project for Ulsoor Lake"; "Development work on Hebbal Lake and Nagawara Lake".</p>`],
    ['Water quality', '<p>Equipment and planting to keep the water clean, and treated water to fill a lake.</p><p>Examples: "Installation of aerators, floating wetlands, and equipment to improve lake water quality"; "Supplying treated water to fill five identified lakes".</p>'],
    ['Fencing', '<p>A boundary fence to protect a lake and its land from encroachment.</p><p>Example: "Installing chain-link wire fencing for boundaries of 4 lakes".</p>'],
    ['Lake maintenance', '<p>Upkeep of lakes already developed: cleaning, removing weeds, guarding, and repairs.</p><p>Example: "Annual lake maintenance works".</p>'],
    ['Facilities for visitors', '<p>Walking paths, seating, toilets and, in some lakes, boating.</p><p>Example: "Implement boating facilities in municipal lakes".</p>'],
  ]],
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

export async function vFaq(p, main) {
  setTitle('FAQs');
  // Coming from a ward page, the budget answer shows that ward's corporation first.
  const corp = SPEECH[p.query.get('corp')] ? p.query.get('corp') : null;
  const speeches = corp ? speechBlock(corp)
    : Object.keys(SPEECH).map(speechBlock).join('');
  const sectors = SECTOR_FAQ.map(([key, name, ic, items]) => `
    <section class="faq-sec" id="${key}" aria-labelledby="h-${key}">
      <h2 id="h-${key}">${icon(ic)}<span>${name}: the kinds of work</span></h2>
      ${items.map(([q, a], i) => item(`${key}-${i + 1}`, q, a)).join('')}
    </section>`).join('');
  main.innerHTML = `
  <article class="v2 faq page narrow">
    <h1>FAQs</h1>
    <nav class="faq-jump" aria-label="Parts of this page">
      <a href="#/faq#roads">Roads</a><a href="#/faq#parks">Parks</a><a href="#/faq#lakes">Lakes</a>
      <a href="#/faq#roles">Roles and responsibilities</a><a href="#/faq#budget">Budget</a>
    </nav>
    ${sectors}
    <section class="faq-sec" id="engage" aria-labelledby="h-engage">
      <h2 id="h-engage">${icon('person')}<span>Who is responsible, and how to engage</span></h2>
      ${item('roles', 'Roles and responsibilities', V1_ROLES)}
      ${item('budget', 'How to get your ward’s needs into GBA’s next year’s budget?', V1_BUDGET(speeches))}
    </section>
  </article>`;
  // A link to one answer (#/faq#budget) opens it.
  const target = p.anchor && main.querySelector(`#${CSS.escape(p.anchor)}`);
  target?.querySelector('details')?.setAttribute('open', '');
}
