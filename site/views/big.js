import { get, esc, icon, money, niceDate, SECTORS, STATUS, learnLink, setTitle, awardWindow } from '../ui.js';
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

const ANSWERS = {
  'who-was-paid': async M => ({
    a: `Every work on this site shows the contractor named on BBMP's bills and the amount paid. Pick your ward to see who was paid for works there.`,
    fig: `${money(M.city_paid_rs)} paid across the city, to ${niceDate(M.bills_to)}.`,
    learn: ['contractor-selection', 'How a contractor is chosen'], ward: true }),
  'who-must-fix': async M => {
    const n = Object.values(M.city).reduce((a, c) => a + (c.guarantee || 0), 0);
    return { a: `After a work is completed, the contractor must repair defects at their own cost for a set period, called the defect liability period. We show its end date where a document gives it, or where we can calculate it from the completion date and the agreement.`,
      fig: `${n} completed works have a repair period running, as of ${niceDate(M.built)}. For many more works, we do not know the dates.`,
      learn: ['repair-obligations-dlp', 'Who must fix a work after it is completed'], ward: true };
  },
  'what-is-coming': async () => {
    const C = await get('coming.json');
    const n = Object.values(C.corporations).reduce((a, v) => a + v.length, 0);
    return { a: 'We list works whose tender has been awarded to a contractor, with the time allowed to build them. Open tenders are not included. Start dates are not in the records, so we do not know whether construction has started.',
      fig: `${n} road, park and lake works awarded ${awardWindow(C)}.`,
      learn: ['tendering-process', 'How a tender becomes a contract'], link: ['#/coming', 'See works by corporation'] };
  },
  'skip-tender': async () => ({
    a: 'Karnataka law requires most public works to be tendered, but lists exceptions. On this site, a work with no tender link may still have been tendered. Most BBMP documents do not print the tender number, so we could not link many works.',
    fig: 'A missing tender link is not evidence that a work skipped tendering.',
    learn: ['tender-exemptions', 'When a work need not be tendered'] }),
  'money-source': async () => ({
    a: 'Every BBMP bill names a budget head: the pot of money it is paid from, such as the ward\'s own works budget or a state scheme like Nagarothana. Each work page shows it.',
    fig: 'Each work page shows the budget head printed on its bills.',
    learn: ['funding-and-approval', 'What a budget head is'], ward: true }),
  'how-tender': async () => ({
    a: 'A work above the value limit is put out to tender on the state portal, KPPP. Registered contractors bid. The explainer sets out how the winner is chosen.',
    fig: 'Our dataset includes the winning bidder only. It does not include the other bidders.',
    learn: ['contractor-selection', 'How a contractor is chosen'] }),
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
    <p class="toolbar">${A.ward ? `<a class="btn" href="#/">${icon('pin')}<span>See this in your ward</span></a>` : ''}
    ${A.link ? `<a class="btn" href="${A.link[0]}"><span>${esc(A.link[1])}</span></a>` : ''}</p>
    <p>${learnLink(A.learn[0], A.learn[1], here)}</p>
  </article>`;
}
