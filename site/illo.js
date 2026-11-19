// "How this surface works" on the work page (17 Nov 2026). The layers of a
// road, drawn as a stack: each layer's thickness, its name in plain words with
// the code from the bill in brackets, and one line on what it does. HTML, not
// SVG text, so it reads at phone width. Street, drain, footpath and pothole
// drawings are SVG, from the 8 Nov prototype (new-8-nov/ihsan-index.html, IL).
// Sources: explainers/07_types_of_road_work.md (IRC:37-2018, IRC:SP:76-2015,
// IRC:58-2015, IRC:82-2015).
import { esc, fold } from './ui.js';

// Kind of work from the title. Same words as the road kinds on the city page
// (insights/build_insights_v2.py KIND); the first match wins.
const KINDS = [
  ['wt', /white.?topp/i],
  ['conc', /\bcc\b|c\.c\.?\s*road|cement concrete/i],
  ['asph', /asphalt|resurfac|bituminous|re-?carpet|tarring|milling/i],
  ['pot', /pothole|patch/i],
  ['foot', /footpath|foot path|pedestrian|kerb|curb/i],
  ['drain', /drain|swd|culvert/i],
  ['rd', /comprehensive|road/i],
];
export const surfaceKind = w => w.sector === 'roads' ? (KINDS.find(([, rx]) => rx.test(w.title || ''))?.[0] || null) : null;

const NAME = {
  asph: 'Asphalting and resurfacing', wt: 'White-topping', conc: 'Concrete (CC) road', pot: 'Potholes and patches',
  foot: 'Footpaths and kerbs', drain: 'Drains', rd: 'Road, drains and footpaths',
};

// The matching kind of work on the FAQs page (#/faq#k-<id>).
const KIND_ID = { asph: 'asph', wt: 'wt', conc: 'conc', pot: 'pot', foot: 'foot', drain: 'drain', rd: 'comp' };

// Layers, top to bottom: [fill class, height px, name, what it does, note]
const STACK = {
  asph: [
    ['asph', 16, 'Top coat (BC, Bituminous Concrete)', 'The surface you drive on. Tar and fine stone. It seals out rain.', 'Resurfacing renews this layer'],
    ['dbm', 26, 'Binder course (DBM, Dense Bituminous Macadam)', 'A thicker layer of tar and stone. It spreads the weight of traffic.'],
    ['base', 34, 'Stone base (WMM, Wet Mix Macadam)', 'Crushed stone, mixed with water and rolled. It carries the load.'],
    ['gsb', 30, 'Sub-base (GSB, Granular Sub-Base)', 'Gravel and sand. It lets water drain away and spreads the load further.'],
    ['soil', 28, 'Compacted soil', 'The ground, rolled hard. Every layer rests on it.'],
  ],
  wt: [
    ['conc', 32, 'Concrete, 100 to 200 mm', 'The new surface. Cut into panels of about 1 m so it does not crack at random.', 'Laid by white-topping'],
    ['asph', 18, 'Old asphalt, milled', 'The old tar road, scraped down. At least 75 mm is left as a base.'],
    ['base', 34, 'Existing base', 'The old road’s stone layers. It must be sound, with no sinking.'],
    ['soil', 30, 'Compacted soil', 'The ground, rolled hard.'],
  ],
  conc: [
    ['conc', 36, 'Concrete slab (PQC, Pavement Quality Concrete)', 'The surface. Cast as slabs, with joints so it can expand in heat.'],
    ['kerb', 20, 'Lean concrete base (DLC, Dry Lean Concrete)', 'A weaker concrete layer. It gives the slab an even, firm bed.'],
    ['gsb', 30, 'Sub-base (GSB, Granular Sub-Base)', 'Gravel and sand. It lets water drain away.'],
    ['soil', 30, 'Compacted soil', 'The ground, rolled hard.'],
  ],
};
const CAPT = {
  asph: 'An asphalt road, layers as named in IRC:37-2018. Not to scale.',
  wt: 'Thin white-topping, as in IRC:SP:76-2015. Not to scale.',
  conc: 'A jointed concrete road, simplified (IRC:58-2015). Not to scale.',
  rd: 'Road works often include drains and footpaths, so their cost is not the road surface alone. Not to scale.',
  drain: 'A roadside drain. Ward upkeep often means desilting drains and resetting slabs. Not to scale.',
  foot: 'A footpath with paver blocks and a kerb. Not to scale.',
  pot: 'How a pothole should be patched. Not to scale.',
};

// The trade-off against other surfaces (prototype WHY; it was written but not shown there).
const WHY = {
  asph: ['When is asphalt the right choice?', 'Asphalt is the cheapest surface to lay and opens to traffic the same day. It suits streets that are often dug up for pipes and cables.',
    ['Lowest cost to build', 'No curing time', 'Easy to cut and patch for pipes and cables'], ['Standing water starts potholes', 'Heavy, slow buses and lorries can rut it', 'The top coat has to be renewed'],
    'Indian guidance designs the layers of city roads for 20 years of traffic (IRC:37-2018). The top coat is renewed when worn (IRC:82-2015).'],
  wt: ['Why choose this instead of asphalt?', 'White-topping lays a layer of concrete on an old asphalt road. Concrete does not rut under heavy, slow traffic, so it is aimed at busy roads where asphalt keeps failing.',
    ['Resists rutting under buses and lorries', 'Fewer potholes', 'Design life of 15 to 20 years (IRC:SP:76-2015)'], ['Costs more to build', 'About two weeks of curing', 'Needs a sound base, ducts for pipes and redesigned drains', 'Hard to cut and restore for repairs'],
    'Thin white-topping: 15 to 20 years design life (IRC:SP:76-2015).'],
  conc: ['Why choose this instead of asphalt?', 'A concrete (CC) road is cast as slabs on a prepared base. It lasts long and needs little routine repair, which is why it is used on narrow lanes and on roads rebuilt from the base.',
    ['Designed for about 30 years', 'Little routine upkeep', 'Does not soften in heat or rut'], ['Usually the highest cost to build', 'About two weeks of curing', 'Hard to dig up; restored trenches often fail', 'Joints need care'],
    'About 30 years design life (IRC:58-2015).'],
  pot: ['Repair or rebuild?', 'This is repair work. It keeps a road usable but does not change it.',
    ['Routine: fill potholes, seal cracks, clean drains', 'Periodic: a fresh top coat when the surface wears out'], ['Rehabilitation: strengthen with a thicker layer', 'Reconstruction: rebuild every layer when the base has failed'],
    'IRC:82-2015 groups the upkeep of asphalt roads into routine, preventive and periodic maintenance.'],
  drain: ['Why drains matter for roads', 'Good drains protect every road surface, asphalt above all.',
    ['Rain leaves the road quickly', 'The base stays dry and strong'], ['Blocked or broken drains flood the road edge', 'Standing water strips asphalt and starts potholes'], ''],
};

const SVG = {
  rd: `<svg viewBox="0 0 460 160" role="img" aria-label="A street with footpaths, drains and the carriageway"><rect class="il-paver" x="10" y="58" width="58" height="12"/><rect class="il-base" x="10" y="70" width="58" height="18"/><rect class="il-kerb" x="68" y="52" width="8" height="44"/><rect class="il-conc" x="76" y="62" width="44" height="7"/><path class="il-conc" d="M76 69h44v50H76z M82 69v44h32V69z"/><rect class="il-water" x="82" y="100" width="32" height="13"/><rect class="il-asph" x="120" y="70" width="220" height="12"/><rect class="il-base" x="120" y="82" width="220" height="22"/><rect class="il-soil" x="10" y="119" width="440" height="30"/><rect class="il-soil" x="120" y="104" width="220" height="15"/><rect class="il-conc" x="340" y="62" width="44" height="7"/><path class="il-conc" d="M340 69h44v50h-44z M346 69v44h32V69z"/><rect class="il-water" x="346" y="100" width="32" height="13"/><rect class="il-kerb" x="384" y="52" width="8" height="44"/><rect class="il-paver" x="392" y="58" width="58" height="12"/><rect class="il-base" x="392" y="70" width="58" height="18"/>
    <text class="il-t" x="39" y="42" text-anchor="middle">Footpath</text><text class="il-t" x="98" y="42" text-anchor="middle">Drain</text><text class="il-t" x="230" y="60" text-anchor="middle">Carriageway</text><text class="il-t" x="362" y="42" text-anchor="middle">Drain</text><text class="il-t" x="421" y="42" text-anchor="middle">Footpath</text><path class="il-ln" d="M98 47V60M362 47V60"/></svg>`,
  drain: `<svg viewBox="0 0 460 160" role="img" aria-label="A roadside drain with a cover slab"><rect class="il-paver" x="16" y="54" width="110" height="12"/><rect class="il-base" x="16" y="66" width="110" height="20"/><rect class="il-conc" x="126" y="48" width="96" height="10"/><path class="il-conc" d="M126 58h96v76h-96z M136 58v66h76V58z"/><rect class="il-water" x="136" y="104" width="76" height="20"/><rect class="il-asph" x="222" y="60" width="222" height="14"/><rect class="il-base" x="222" y="74" width="222" height="30"/><rect class="il-soil" x="16" y="104" width="428" height="46"/><rect class="il-soil" x="16" y="86" width="110" height="18"/>
    <text class="il-t" x="174" y="40" text-anchor="middle">Cover slab</text><text class="il-t" x="174" y="150" text-anchor="middle">RCC drain</text><text class="il-t" x="333" y="52" text-anchor="middle">Road</text><text class="il-t" x="70" y="46" text-anchor="middle">Footpath</text></svg>`,
  foot: `<svg viewBox="0 0 460 160" role="img" aria-label="A footpath with paver blocks and a kerb"><rect class="il-paver" x="16" y="52" width="270" height="14"/>${[46, 76, 106, 136, 166, 196, 226, 256].map(x => `<path class="il-joint" d="M${x} 52V66"/>`).join('')}<rect class="il-base" x="16" y="66" width="270" height="26"/><rect class="il-soil" x="16" y="92" width="428" height="56"/><rect class="il-kerb" x="286" y="44" width="14" height="60"/><rect class="il-asph" x="300" y="78" width="144" height="14"/>
    <text class="il-t" x="150" y="38" text-anchor="middle">Paver blocks on a sand bed</text><text class="il-t" x="300" y="30" text-anchor="middle">Kerb</text><text class="il-t" x="372" y="68" text-anchor="middle">Road</text></svg>`,
  pot: `<svg viewBox="0 0 460 160" role="img" aria-label="Three steps of a pothole repair">${[0, 1, 2].map(i => { const x = 14 + i * 150; return `<rect class="il-asph" x="${x}" y="30" width="132" height="22"/><rect class="il-base" x="${x}" y="52" width="132" height="34"/>${i === 0 ? `<path class="il-base" d="M${x + 42} 30q24 22 48 0z"/><rect class="il-cut" x="${x + 34}" y="28" width="64" height="26"/>` : i === 1 ? `<rect class="il-base" x="${x + 36}" y="30" width="60" height="22"/><path d="M${x + 36} 52h60" stroke="#2a2b28" stroke-width="3"/>` : `<rect class="il-dbm" x="${x + 36}" y="28" width="60" height="24"/>`}`; }).join('')}
    <text class="il-t" x="80" y="110" text-anchor="middle">1 Cut square edges</text><text class="il-t" x="230" y="110" text-anchor="middle">2 Clean, tack coat</text><text class="il-t" x="380" y="110" text-anchor="middle">3 Fill and compact</text><text class="il-s" x="230" y="140" text-anchor="middle">A good patch sits level with the road and seals its edges.</text></svg>`,
};

function stackHtml(kind) {
  const L = STACK[kind];
  const joints = kind === 'wt' || kind === 'conc';
  return `<ol class="lay-stack" aria-label="Layers of the road, top to bottom">${L.map(([fill, h, name, what, note], i) =>
    `<li><span class="lay-sw il-${fill}${joints && i === 0 ? ' joints' : ''}" style="height:${h}px" aria-hidden="true"></span>
      <span class="lay-tx"><b>${esc(name)}</b>${note ? ` <em>${esc(note)}</em>` : ''}<span>${esc(what)}</span></span></li>`).join('')}</ol>`;
}

export function surfaceHtml(w) {
  const k = surfaceKind(w);
  if (!k) return '';
  const pic = STACK[k] ? stackHtml(k) : SVG[k] ? `<div class="lay-svg">${SVG[k]}</div>` : '';
  const why = WHY[k];
  const whyBody = why ? `<p>${esc(why[1])}</p><div class="lay-pm"><div><h4>For</h4><ul>${why[2].map(x => `<li>${esc(x)}</li>`).join('')}</ul></div><div><h4>Against</h4><ul>${why[3].map(x => `<li>${esc(x)}</li>`).join('')}</ul></div></div>${why[4] ? `<p class="fine">${esc(why[4])}</p>` : ''}` : '';
  return `<section class="surface" aria-labelledby="sf-h">
    <h2 id="sf-h">How this surface works</h2>
    <p class="hint"><a class="textlink" href="#/how/k-${KIND_ID[k]}?from=${encodeURIComponent(location.hash)}"><b>${esc(NAME[k])}</b></a>, going by the name of the work. What was actually built, how much and in which layers is in the work’s Schedule B and Measurement Book.</p>
    <figure class="lay-fig">${pic}<figcaption>${esc(CAPT[k])}</figcaption></figure>
    ${why ? fold(esc(why[0]), whyBody) : ''}
  </section>`;
}
