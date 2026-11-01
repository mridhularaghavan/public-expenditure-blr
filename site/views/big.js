import { get, esc, icon, money, niceDate, SECTORS, STATUS, CORPS, TODAY, learnLink, setTitle, awardWindow } from '../ui.js';
import { QUESTIONS } from './home.js';

export async function vBig(p, main) {
  setTitle('Big picture');
  const [M, C] = await Promise.all([get('meta.json'), get('coming.json')]);
  const coming = Object.values(C.corporations).reduce((a, v) => a + v.length, 0);
  const max = Math.max(...Object.values(M.city).map(c => c.paid_rs));
  main.innerHTML = `
  <section class="page big">
    <h1>Public works across Bengaluru</h1>
    <p class="lead">${money(M.city_paid_rs)} paid for ${Object.values(M.city).reduce((a, c) => a + c.works, 0).toLocaleString('en-IN')} road, park and lake works, with bills up to ${niceDate(M.bills_to)}. Each work is counted once here, even where it appears on several ward pages.</p>
    <div class="cols">
      <div>
        <ul class="sectorbars">${Object.entries(SECTORS).map(([s, label]) => {
          const c = M.city[s] || {};
          return `<li><span class="sb-name">${label}</span>
            <span class="sb-fig"><b>${money(c.paid_rs, { short: true })}</b> paid for ${(c.works || 0).toLocaleString('en-IN')} works</span>
            <span class="sb-bar" aria-hidden="true"><i style="width:${Math.round(100 * (c.paid_rs || 0) / max)}%"></i></span>
            <span class="sb-split">${['finished', 'guarantee', 'paid'].map(st => `<span><i class="sx ${STATUS[st].cls}" aria-hidden="true"></i>${(c[st] || 0).toLocaleString('en-IN')} ${STATUS[st].label.toLowerCase()}</span>`).join('')}</span></li>`;
        }).join('')}</ul>
        <p>"Completed" means a completion certificate gives a date. "Paid, completion not recorded" means we found bills but no completion record. It does not mean the work was left unfinished.</p>
        <p>${M.works_without_ward.toLocaleString('en-IN')} of these works are recorded against a department, such as the lakes division, not a ward. They are counted here but appear on no ward page.</p>
        <p>Playgrounds are not included. We have no playground records yet.</p>
        <h2>Awarded works</h2>
        <p>${coming} road, park and lake works were awarded ${esc(awardWindow(C))}. The records give the time allowed to build each one, not a start date. <a class="textlink" href="#/coming">See awarded works by corporation</a></p>
      </div>
      <aside class="side">
        <section>
          <h3>Questions</h3>
          <ul class="links">${QUESTIONS.map(q => `<li><a href="#/q/${q.id}"><span>${esc(q.q)}</span>${icon('next')}</a></li>`).join('')}</ul>
        </section>
      </aside>
    </div>
  </section>`;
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
    a: 'Every BBMP bill names a budget head: the line in the city budget that pays for the work. Each work page shows its heads. These are the most common:',
    fig: 'A work can be paid from more than one head, so the counts overlap.',
    body: `<table class="qtable"><thead><tr><th>Budget head</th><th>Works</th></tr></thead><tbody>${M.budget_heads.map(h =>
      `<tr><td>${esc(h.plain || h.official)}<span class="fine">${esc(h.code)}${h.plain ? `: ${esc(h.official)}` : ''}</span></td><td>${n(h.works)}</td></tr>`).join('')}</tbody></table>`,
    learn: ['funding-and-approval', 'What a budget head is'], ward: true }),

  'how-tender': async () => ({
    a: 'A contractor must first be registered with the city in a class. The class sets the largest work they may bid for. The work is then tendered on the state portal, KPPP. The office checks the bids and usually awards the work to the lowest valid bid. It may negotiate with the lowest bidder before it accepts.',
    fig: 'Our dataset names the winning bidder only. It does not include the other bidders or their prices.',
    learn: ['contractor-selection', 'How a contractor is chosen'], link: ['#/coming', 'See awarded works'] }),
};

export async function vQuestion(p, main) {
  const id = p.parts[1];
  const q = QUESTIONS.find(x => x.id === id);
  if (!q) { location.hash = '#/'; return; }
  setTitle(q.q);
  const M = await get('meta.json');
  const A = await ANSWERS[id](M);
  const here = `#/q/${id}`;
  main.innerHTML = `
  <article class="page narrow question">
    <a class="backbar" href="#/">${icon('back')}<span>Start</span></a>
    <h1>${esc(q.q)}</h1>
    <p class="lead">${esc(A.a)}</p>
    <p class="figure">${esc(A.fig)}</p>
    ${A.body || ''}
    <p class="toolbar">${A.ward ? `<a class="btn" href="#/">${icon('pin')}<span>See this in your ward</span></a>` : ''}
    ${A.link ? `<a class="btn" href="${A.link[0]}"><span>${esc(A.link[1])}</span></a>` : ''}</p>
    <p>${learnLink(A.learn[0], A.learn[1], here)}</p>
  </article>`;
}
