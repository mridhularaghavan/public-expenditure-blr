import { get, esc, icon, money, niceDate, SECTORS, CORPS, TODAY, learnLink, setTitle, awardWindow, notFound } from '../ui.js';
import { QUESTIONS } from './home.js';

export async function vBig(p, main) {
  setTitle('');
  const M = await get('meta.json');
  const S = M.story, P = S.promises, O = M.origin, G = S.signed_by;
  const secs = Object.keys(SECTORS).filter(s => M.city[s]).sort((a, b) => M.city[b].paid_rs - M.city[a].paid_rs);
  const works = secs.reduce((a, s) => a + M.city[s].works, 0);
  const sumOf = k => secs.reduce((a, s) => a + (M.city[s][k] || 0), 0);
  const cr = rs => `₹${Math.round(rs / 1e7).toLocaleString('en-IN')} cr`;
  const crore = Math.round(M.city_paid_rs / 1e7).toLocaleString('en-IN');
  const doneRs = sumOf('paid_rs_finished') + sumOf('paid_rs_guarantee');
  const n = x => x.toLocaleString('en-IN');
  const here = '#/';
  const sec = (id, kick, h, body, cls = '') => `
    <section class="v2-sec ${cls}" id="${id}" aria-labelledby="h-${id}"><div class="v2-in">
      <p class="kick"><i class="dot" aria-hidden="true"></i>${kick}</p>
      <h2 id="h-${id}">${h}</h2>
      ${body}
    </div></section>`;
  // A bar list. Bars are scaled to the largest row; the figure carries the meaning.
  const bars = (rows, val, fig, sub) => {
    const max = Math.max(...rows.map(val));
    return `<ul class="bars">${rows.map(r => `<li${r.rest ? ' class="rest"' : ''}>
      <span class="b-l">${r.html || esc(r.label)}${sub(r) ? `<small>${sub(r)}</small>` : ''}</span>
      <span class="b-v num">${fig(r)}</span>
      <span class="b-t" aria-hidden="true"><i style="width:${Math.max(1, 100 * val(r) / max).toFixed(1)}%"></i></span></li>`).join('')}</ul>`;
  };
  const restLabel = (r, what) => r.rest ? `${r.label} ${what}` : null;
    const heads = S.heads.rows.map(r => {
    if (r.rest) return { ...r, label: restLabel(r, 'heads') };
    const [code, ...rest] = r.label.split(': ');
    const name = rest.join(': ').replace(/\.$/, '');
    return { ...r, label: name, html: `${code === 'P3877' ? `<a class="textlink" href="#/q/amrutha">${esc(name)}</a>` : esc(name)}`, code };
  });

  main.innerHTML = `
  <article class="v2 big">
    <header class="v2-in v2-hero">
      <div class="v2-hero-map" aria-hidden="true"></div>
      <p class="v2-owner">A public-interest project by <b>Janaagraha</b>.</p>
      <h1>Where is Bengaluru's public money going?</h1>
      <dl class="v2-stats two">
        <div><dd>₹${crore} crore</dd><dt>paid in bills for public works: roads, drains, water supply, streetlights, lakes and parks, ${niceDate(M.bills_from)} to ${niceDate(M.bills_to)}</dt></div>
        <div><dd>${n(works)}</dd><dt>public works with bills in that time</dt></div>
      </dl>
      <p class="fine">Gross amounts, as BBMP's payment records (IFMS) show them. Bill data to ${niceDate(M.bills_to)}.</p>
      <p class="v2-say wide-only">Roads are being white-topped. Lakes are being restored. Parks are being renovated.</p>
      <p class="lede"><span class="wide-only">But what is actually happening on the ground? </span>Who is doing the work, how much does it cost, and how do we know whether it is being done well?</p>
      <p class="v2-say">Follow the money. Explore the work behind the numbers.</p>
      <div class="v2-btns"><a class="pill dark" href="#/wards">Find your ward</a><a class="pill" href="#spent">Start the story ↓</a></div>
    </header>

    ${sec('spent', '1 · Where it went', `Where ₹${crore} crore of public works bills went`, `
      <p class="lede">Roads took most of it. The second split shows how much of the money went to works with a completion record.</p>
      <div class="sk" id="sk"></div>
      <div class="cap"><span class="fine"><span class="wide">Tap, hover or tab to a flow to follow it. </span>₹ crore, gross bills paid, ${niceDate(M.bills_from)} to ${niceDate(M.bills_to)}.</span><span class="fine">Source: BBMP payment records (IFMS) and completion documents read by AI.</span></div>
      <div class="facts">
        <div><b>${Math.round(100 * doneRs / M.city_paid_rs)}%</b><span>of the money went to works with a completion record</span></div>
        <div><b>${n(sumOf('paid'))}</b><span>works paid with no completion record. That does not mean they were left unfinished.</span></div>
        <div><b>${n(M.works_without_ward)}</b><span>works recorded against a department, such as the lakes division, not a ward. They appear on no ward page.</span></div>
      </div>
      <h3>Each sector, in a table</h3>
      <table class="gapt stack">
        <thead><tr><th>Sector</th><th class="r">Works</th><th class="r">Paid</th><th class="r">Completed</th><th class="r">Repair running</th><th class="r">No completion record</th></tr></thead>
        <tbody>${secs.map(s => { const c = M.city[s]; return `<tr><td><b>${SECTORS[s]}</b></td><td class="r num" data-l="Works">${n(c.works)}</td><td class="r num" data-l="Paid">${cr(c.paid_rs)}</td>
          <td class="r num" data-l="Completed">${n(c.finished || 0)}</td><td class="r num" data-l="Repair running">${n(c.guarantee || 0)}</td><td class="r num" data-l="No completion record">${n(c.paid || 0)}</td></tr>`; }).join('')}</tbody>
      </table>
      <p class="fine">"Completed" means a completion document gives a date. A repair period running means the contractor must still fix defects at their own cost. Playgrounds are not included: we have no playground records yet. ${n(M.contractor_names)} contractor names appear on these bills.</p>`)}

    ${sec('money', '2 · Who paid and who asked', 'Which budget lines paid, and who asked for the works', `
      <p class="lede">Each bill is charged to a <b>budget head</b>: a line in the city budget. Before a work starts, a <b>sanction order</b> approves it and its cost. Some orders also say who asked for the work.</p>
      <div class="two">
        <div><h3>By budget head</h3>${bars(heads, r => r.paid_rs, r => cr(r.paid_rs), r => `${r.code ? esc(r.code) + ' · ' : ''}${n(r.works)} works`)}
          <p class="fine">${n(S.heads.kinds)} budget heads appear on the bills. A work paid from two heads is split between them, so the list adds up to ₹${crore} crore.</p></div>
        <div><h3>Who asked for it</h3>${bars(O.by.map(([label, v]) => ({ label, v })), r => r.v, r => `${n(r.v)} works`, () => '')}
          <p class="fine">We read a sanction order for ${n(O.read)} of ${n(O.roads)} road works. ${n(O.stated)} of those orders say who asked. One work can name more than one source. "Other" means the order names a source outside these groups. An order that does not say who asked does not mean there was no reason. We have not read these orders for the other sectors yet.</p></div>
      </div>
      <p class="note">One state grant, <a class="textlink" href="#/q/amrutha">Amrutha Nagarothana</a> (head P3877), paid ${cr(S.heads.rows[0].paid_rs)} of the ₹${crore} crore here. The ward's own road budget (P3726) paid for the most works, but in small amounts.</p>
      ${(() => { const P = S.park_heads; if (!P) return ''; const h = c => P.rows.find(r => !r.rest && r.label.startsWith(c + ':'));
        const a = h('P3877'), b = h('P3918'), crr = rs => `₹${Math.round(rs / 1e7).toLocaleString('en-IN')} crore`;
        return a && b ? `<p class="note">For parks, <a class="textlink" href="#/q/amrutha">Amrutha Nagarothana</a> (head P3877) paid ${crr(a.paid_rs)} of ${crr(P.total_rs)}. Brand Bengaluru – Green Bengaluru (head P3918) paid ${crr(b.paid_rs)}, on ${n(b.works)} works${P.fy.P3918.join() === '25' ? ', all from 2024-25' : ''}.</p>` : ''; })()}
      <p class="note">This shows where requests came from, as the orders state them. It is not a full measure of who was involved in a work.</p>
      <p class="fine">Names are as BBMP prints them. An AI model read each sanction order and sorted it into a group; a person has not checked them. BBMP has had no elected council since September 2020. Source: BBMP payment records (IFMS) and sanction orders.</p>
      <ul class="v2-qlinks">
        <li><a href="#/q/money-source">${icon('stamp')}<span>Where does the money for a work come from?</span>${icon('next')}</a></li>
        <li><a href="#/q/why-built">${icon('question')}<span>Why was this work built? More on who asked</span>${icon('next')}</a></li>
      </ul>`, 'paper')}

    ${sec('promises', '3 · Promises and tenders', 'Did this year\'s budget promises reach a tender?', `
      <p class="draft"><b>Early finding, being checked.</b> A model and a set of rules matched each promise to tenders. A person has not checked every match yet.</p>
      <p class="lede">In the 2026-27 budget speeches, the five city corporations promised <b>${n(P.promises)}</b> works. We looked for a tender for each one on the state portal, KPPP, up to ${niceDate(M.tenders_as_of)}.</p>
      <p class="fine">Tenders published up to 8 Nov 2026. Tenders from 2 to 8 Nov were checked by hand on the state portal. Earlier ones come from our copy taken on 1 Nov 2026.</p>
      <ol class="funnel">
        <li><b class="num">${n(P.promises)}</b><span>works promised</span></li>
        <li><b class="num">${n(P.tendered)}</b><span>have a tender of some kind</span></li>
        <li><b class="num">${n(P.named_or_same_kind)}</b><span>match the named work, or the same kind of work</span></li>
      </ol>
      <div class="facts">
        <div><b>₹${n(P.cr_before_speech_only)} cr</b><span>promised for works whose only tender came <em>before</em> the speech.</span></div>
        <div><b>₹${n(P.cr_recalled)} cr</b><span>promised for works that were tendered, then recalled.</span></div>
        <div><b>₹${n(P.cr_none_found)} cr</b><span>promised for works with no tender found. ${n(P.none_found)} promises in all.</span></div>
      </div>
      <p class="note">${n(P.park_tenders_recalled)} park-maintenance tenders that the corporations published from 9 Jun to 16 Jul 2026 now show as recalled. ${n(P.by_gba_bsmile_bbmp)} of the ${n(P.tendered)} tendered promises were tendered by GBA, <a class="textlink" href="#/how/b-smile?from=%23%2F">B-SMILE</a> or BBMP, not by the corporation that made the promise.</p>
      <p class="fine">"No tender found" does not prove there is no tender. A work can sit inside a broad ward package. ${n(P.not_tender_item)} promises are not tender items (staff, training, grants, land) and ${n(P.too_broad)} are too broad to match. Rupee figures add the amounts each speech prints. Sources: the five 2026-27 budget speeches; KPPP tender records (Tendersir copy).</p>`, 'paper')}

    <p class="v2-in fine endnote">This is not an audit. A missing document does not show wrongdoing. A high cost does not show overpricing.</p>
  </article>`;

  // Hero background: the 369 ward outlines, no figures. Hover shows the ward name; a click opens the ward page.
  Promise.all([get('wardshapes.json'), get('wards.json'), import('../svgmap.js')]).then(([shapes, W, { cityMap }]) => {
    const box = main.querySelector('.v2-hero-map'), hero = main.querySelector('.v2-hero');
    if (!box || !hero) return;
    box.innerHTML = cityMap(shapes, W.wards);
    const svg = box.querySelector('svg');
    svg.querySelectorAll('title').forEach(t => t.remove());
    const names = Object.fromEntries(W.wards.map(w => [w.key, w.name]));
    const tip = document.createElement('div'); tip.className = 'v2-hero-tip'; tip.hidden = true; tip.setAttribute('aria-hidden', 'true'); hero.appendChild(tip);
    svg.addEventListener('pointermove', e => {
      const k = e.target.dataset?.key;
      if (!k || e.pointerType !== 'mouse') { tip.hidden = true; return; }
      tip.textContent = names[k] || ''; tip.hidden = false;
      const r = hero.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight;
      let x = e.clientX - r.left + 14, y = e.clientY - r.top - h - 12;
      if (x + w > r.width) x = e.clientX - r.left - w - 14; if (y < 0) y = e.clientY - r.top + 18;
      tip.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`;
    });
    svg.addEventListener('pointerleave', () => { tip.hidden = true; });
    svg.addEventListener('click', e => { const k = e.target.dataset?.key; if (k) location.hash = `#/ward/${k}`; });
  }).catch(() => {});
  const { sankey } = await import('../sankey.js');
  const ST = [['finished', 'Completed'], ['guarantee', 'Completed, repair period running'], ['paid', 'Paid, completion not recorded']];
  sankey(main.querySelector('#sk'), {
    label: `Bills paid for public works, ₹${crore} crore, by sector and by whether completion is recorded.`,
    mid: { n: 'All bills paid', v: M.city_paid_rs },
    left: secs.map((s, i) => ({ n: SECTORS[s], v: M.city[s].paid_rs, y: i === 0 })),
    right: ST.map(([k, label]) => ({ n: label, v: sumOf(`paid_rs_${k}`), y: k === 'paid' })).filter(x => x.v > 0),
    leftTitle: 'Paid, by sector', rightTitle: 'Paid, by completion record',
    fmt: cr,
  });
  main.querySelectorAll('a[href^="#"]:not([href^="#/"])').forEach(a => a.addEventListener('click', e => {
    const t = main.querySelector(a.getAttribute('href'));
    if (t) { e.preventDefault(); t.scrollIntoView({ behavior: 'smooth' }); }
  }));
}

const total = M => Object.values(M.city).reduce((a, c) => a + c.works, 0);
const n = x => x.toLocaleString('en-IN');
const name = w => w.contractor ? w.contractor + (w.contractor_cut ? '…' : '') : 'Contractor not named';

// Each answer: a = the direct answer; fig = the figure behind it, with its
// limits; body = records that answer it (HTML), when the site has them.
const ANSWERS = {
  'who-was-paid': async M => ({
    a: 'Each work page names the contractor on BBMP\'s bills and the amount paid. Open your ward to see who was paid for the works there.',
    fig: `${money(M.city_paid_rs)} was paid for ${n(total(M))} works, to ${n(M.contractor_names)} contractor names, between ${niceDate(M.bills_from)} and ${niceDate(M.bills_to)}.`,
    body: '<p>We do not rank contractors across the city. One name on the bills can stand for more than one firm, and one firm can appear under several spellings.</p>',
    learn: ['contractor-selection', 'How a contractor is chosen'], ward: true }),

  'who-must-fix': async M => {
    const run = M.repair.filter(w => w.dlp_to >= TODAY);
    const done = run.filter(w => w.finish), open = run.filter(w => !w.finish);
    const li = w => `<li><a href="#/work/${encodeURIComponent(w.key)}"><span class="w-title">${esc(w.title)}</span>
      <span class="w-sub">${SECTORS[w.sector]}. Repair period to ${niceDate(w.dlp_to)}. ${esc(name(w))}.</span></a></li>`;
    const grp = (h, note, ws) => ws.length ? `<section class="group"><h3>${h} <span class="n">${ws.length}</span></h3><p>${note}</p><ul class="works">${ws.map(li).join('')}</ul></section>` : '';
    return {
      a: 'When a work is completed, the contractor must repair defects at their own cost for a set time, the defect liability period. These works have a repair period running today.',
      fig: `${n(run.length)} works. We know the repair period dates for only ${n(M.dlp_known)} of ${n(total(M))} works. Works with unknown dates are not listed.`,
      body: grp('Completion recorded', 'Listed by the date the repair period ends.', done)
        + grp('Completion not recorded', 'A document gives a repair period that ends today or later, but we found no completion record.', open),
      learn: ['repair-obligations-dlp', 'Who must fix a work after it is completed'], ward: true };
  },

  'what-is-coming': async () => {
    const C = await get('coming.json');
    const by = Object.entries(C.corporations).filter(([, v]) => v.length);
    const count = by.reduce((a, [, v]) => a + v.length, 0);
    return {
      a: 'These are works whose tender was awarded to a contractor. Open tenders are not included. The records give the time allowed to build each work, not a start date, so we do not know whether construction has started.',
      fig: `${n(count)} road, park and lake works awarded ${awardWindow(C)}.`,
      body: `<ul class="links">${by.map(([k, v]) => `<li><a href="#/coming/${k}"><span>${esc(CORPS[k] || k)}: ${v.length} works</span>${icon('next')}</a></li>`).join('')}</ul>`,
      learn: ['tendering-process', 'How a tender becomes a contract'] };
  },

  'skip-tender': async M => ({
    a: 'Only in some cases. Karnataka\'s procurement law, the KTPP Act, says public works must be tendered on the state portal, KPPP. It lists exceptions. Examples: construction works up to ₹5 lakh, a declared emergency, works up to ₹2 crore given to KRIDL (a state-owned builder), and works the government exempts one by one under Section 4(g).',
    fig: `${n(M.tender_linked)} of ${n(total(M))} works on this site are linked to a KPPP tender. For the others, we did not find the tender number in the documents we read. That does not show they skipped tendering.`,
    learn: ['tender-exemptions', 'When a work need not be tendered'] }),

  'money-source': async M => ({
    a: 'Every BBMP bill names a budget head: the line in the city budget that pays for the work. Each work page shows its head. One state grant, Amrutha Nagarothana, paid for more than all the other heads together.',
    fig: 'The six heads that paid the most, for road, park and lake works on this site.',
    body: `<table class="qtable"><thead><tr><th>Budget head</th><th>Works</th><th>Paid</th></tr></thead><tbody>${M.budget_heads.map(h =>
      `<tr><td>${h.code === 'P3877' ? `<a class="textlink" href="#/q/amrutha">${esc(h.plain || h.official)}</a>` : esc(h.plain || h.official)}<span class="fine">${esc(h.code)}${h.plain ? `: ${esc(h.official)}` : ''}</span></td><td>${n(h.works)}</td><td>${money(h.paid_rs, { short: true })}</td></tr>`).join('')}</tbody></table>`,
    learn: ['funding-and-approval', 'What a budget head is'], ward: true }),

  'amrutha': async M => {
    const N = M.nagarothana, ward = M.budget_heads.find(h => h.code === 'P3726');
    const pct = Math.round(100 * N.paid_rs / M.city_paid_rs);
    return {
      a: 'Amrutha Nagarothana is a grant from the Karnataka government to Bengaluru. The Chief Minister announced ₹6,000 crore on 15 August 2021, for roads, drains, lakes, schools, hospitals and flyovers, to be spent from 2022-23 to 2024-25. ₹3,698 crore of it was shared across the city\'s 28 assembly constituencies. BBMP bills pay it from budget head P-3877.',
      fig: `It is the largest budget head on this site: ${money(N.paid_rs, { short: true })} paid for ${n(N.works)} works, ${pct}% of all the money on this site.${ward ? ` For comparison, the ward's own road budget paid ${money(ward.paid_rs, { short: true })} for ${n(ward.works)} works.` : ''}`,
      body: `<p>${Object.entries(N.by_sector).map(([s, k]) => `${n(k)} ${{ roads: 'road', parks: 'park', lakes: 'lake', drains: 'drain', streetlights: 'streetlight', water: 'water supply' }[s] || s} works`).join(', ')}. Most are large packages that cover many roads and drains in one contract.</p>
        <section class="group"><h3>The ten largest Amrutha Nagarothana works</h3><p>By amount paid.</p><ul class="works">${N.top.map(w => `<li><a href="#/work/${encodeURIComponent(w.key)}"><span class="w-title">${esc(w.title)}</span>
          <span class="w-sub">${money(w.paid_rs, { short: true })} paid. ${esc(name(w))}.</span></a></li>`).join('')}</ul></section>
        <p class="fine">${n(N.nava_works)} further works (${money(N.nava_paid_rs, { short: true })}) are paid from "CM Nava Nagarothana" heads. These are a separate allocation and are not counted above.</p>`,
      learn: ['amrutha-nagarothana', 'Amrutha Nagarothana: the full note, with the government orders'], ward: true };
  },

  'why-built': async M => {
    const O = M.origin;
    return {
      a: 'The sanction order is the letter that approves a work and its cost. It sometimes says who asked for the work: an engineer who inspected the site, the council or its standing committee, a state government order, an MLA, a minister or a corporator. Each road work page shows what its order says.',
      fig: `We read a sanction order for ${n(O.read)} of ${n(O.roads)} road works. ${n(O.stated)} of those orders say who asked for the work. We have not read these orders for the other sectors yet.`,
      body: `<table class="qtable"><thead><tr><th>Who asked, as the order says</th><th>Road works</th></tr></thead><tbody>${O.by.map(([k, v]) => `<tr><td>${esc(k)}</td><td>${n(v)}</td></tr>`).join('')}</tbody></table>
        <p class="fine">A work can name more than one source. "Other" means the order names a source outside these groups. An AI model read each order and sorted it into a group; a person has not checked them. An order that does not say who asked does not mean there was no reason.</p>
        <p>BBMP has had no elected council since September 2020. In that time, an administrator appointed by the state took the council's decisions.</p>
        <p>Several orders that name an MLA or a minister cite the government order that shared <a class="textlink" href="#/q/amrutha">Amrutha Nagarothana</a> money across the city's assembly constituencies.</p>`,
      learn: ['funding-and-approval', 'Who paid for a work, who approved it, and why'], ward: true };
  },

  'who-signed': async M => {
    const G = M.story.signed_by;
    return {
      a: 'Before a work starts, a sanction order approves it and its cost. The more a work costs, the more senior the office that must sign. The table shows the most senior office that signed each work\'s order.',
      fig: `We read this order for ${n(G.read)} of ${n(G.works)} works on this site. For the others, we have not read a sanction order. That does not mean there was none.`,
      body: `<table class="qtable"><thead><tr><th>Most senior office that signed</th><th>Works</th></tr></thead><tbody>${G.by.map(([k, v]) => `<tr><td>${esc(k)}</td><td>${n(v)}</td></tr>`).join('')}</tbody></table>
        <p class="fine">An AI model read each order. We grouped the titles it read; a person has not checked them.</p>
        <p>BBMP has had no elected council since September 2020. In that time, an administrator appointed by the state took the council's decisions. Some Standing Committee orders say the administrator used the committee's powers.</p>`,
      learn: ['funding-and-approval', 'Who approves a work, and why'], ward: true };
  },

  'ktpp': async M => {
    const rows = [
      ['Section 5', 'An office may not buy works except by inviting tenders, unless an exception in Section 4 applies.', `Partly. We link ${n(M.tender_linked)} of ${n(total(M))} works to a tender. A missing link is not evidence of a skipped tender.`],
      ['Since 2019', 'Every tender must run on the state portal, KPPP.', 'Yes, for the tenders we link.'],
      ['Rule 17', 'Bidders get at least 15 days for works up to ₹2 crore, 30 days above. A senior officer may shorten this, with written reasons, but never below 7 days.', 'Not yet.'],
      ['Rule 28', 'Works over ₹50 lakh use two covers. The price cover opens only for bidders who pass the technical cover.', 'No.'],
      ['Rules 18–19', 'Bids are opened at the stated time. Bidder names and prices are read out, and minutes are kept.', 'No. Our tender data names the winning bidder only.'],
      ['Rule 25', 'The lowest valid price wins, after arithmetic errors are corrected.', 'No. We do not have the other bids.'],
      ['Section 13', 'The office may negotiate with the lowest bidder only. It must publish a comparison of bids and its reasons for the award.', 'No.'],
    ];
    return {
      a: 'The Karnataka Transparency in Public Procurements (KTPP) Act, 1999, says public works must go to open tender, so any qualified contractor can bid. The KTPP Rules, 2000, set the steps. The law also lists exceptions, such as works up to ₹5 lakh and declared emergencies.',
      fig: 'What the law requires, and whether the records on this site can check it.',
      body: `<table class="qtable text"><thead><tr><th>Where</th><th>What it says</th><th>Can this site check it?</th></tr></thead><tbody>${rows.map(r => `<tr>${r.map(c => `<td>${esc(c)}</td>`).join('')}</tr>`).join('')}</tbody></table>
        <p>For the exceptions, see <a class="textlink" href="#/q/skip-tender">Can a work skip tendering?</a></p>`,
      learn: ['tendering-process', 'How a work is tendered, step by step'], link: ['#/coming', 'See awarded works'] };
  },

  'how-tender': async () => ({
    a: 'A contractor must first be registered with the city in a class. The class sets the largest work they may bid for. The work is then tendered on the state portal, KPPP. The office checks the bids and usually awards the work to the lowest valid bid. It may negotiate with the lowest bidder before it accepts.',
    fig: 'Our dataset names the winning bidder only. It does not include the other bidders or their prices.',
    learn: ['contractor-selection', 'How a contractor is chosen'], link: ['#/coming', 'See awarded works'] }),
};

export async function vQuestion(p, main) {
  const id = p.parts[1];
  const q = QUESTIONS.find(x => x.id === id);
  if (!q) return notFound(main);
  setTitle(q.q);
  const M = await get('meta.json');
  const A = await ANSWERS[id](M);
  const here = `#/q/${id}`;
  main.innerHTML = `
  <article class="page narrow question">
    <h1>${esc(q.q)}</h1>
    <p class="lead">${esc(A.a)}</p>
    <p class="figure">${esc(A.fig)}</p>
    ${A.body || ''}
    <p class="toolbar">${A.ward ? `<a class="btn" href="#/wards">${icon('pin')}<span>See this in your ward</span></a>` : ''}
    ${A.link ? `<a class="btn" href="${A.link[0]}"><span>${esc(A.link[1])}</span></a>` : ''}</p>
    <p>${learnLink(A.learn[0], A.learn[1], here)}</p>
  </article>`;
}
