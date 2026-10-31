import { get, esc, icon, money, niceDate, SECTORS, STATUS, learnLink, setTitle } from '../ui.js';
import { QUESTIONS } from './home.js';

export async function vBig(p, main) {
  setTitle('Big picture');
  const [M, C] = await Promise.all([get('meta.json'), get('coming.json')]);
  const coming = Object.values(C.corporations).reduce((a, v) => a + v.length, 0);
  const max = Math.max(...Object.values(M.city).map(c => c.paid_rs));
  main.innerHTML = `
  <section class="page big">
    <h1>The city, counted once</h1>
    <p class="lead">${money(M.city_paid_rs)} paid for road, park and lake works, with bills up to ${niceDate(M.bills_to)}. Each work is counted once here, even where it shows on several ward pages.</p>
    <ul class="sectorbars">${Object.entries(SECTORS).map(([s, label]) => {
      const c = M.city[s] || {};
      return `<li><span class="sb-name">${label}</span><span class="sb-bar"><i style="width:${Math.round(100 * (c.paid_rs || 0) / max)}%"></i></span>
        <span class="sb-fig"><b>${money(c.paid_rs, { short: true })}</b> for ${(c.works || 0).toLocaleString('en-IN')} works</span>
        <span class="sb-split">${['guarantee', 'finished', 'paid'].map(st => `<span><i class="sx ${STATUS[st].cls}"></i>${(c[st] || 0).toLocaleString('en-IN')} ${STATUS[st].label.toLowerCase()}</span>`).join('')}</span></li>`;
    }).join('')}</ul>
    <p class="fine">${M.works_without_ward.toLocaleString('en-IN')} of these works are recorded against a department, such as the lakes division, not a ward. They appear here but on no ward page.</p>
    <a class="card coming" href="#/coming"><span><b>${coming} works awarded in the last six months</b><br>By corporation, with the time allowed to build each one.</span>${icon('next')}</a>
    <h2 class="sec">Questions</h2>
    <ul class="qlist">${QUESTIONS.map(q => `<li><a href="#/q/${q.id}"><span>${esc(q.q)}</span>${icon('next')}</a></li>`).join('')}</ul>
  </section>`;
}

const ANSWERS = {
  'who-was-paid': async M => ({
    a: `Every work on this site shows the contractor named on BBMP's bills and the amount paid. Pick your ward to see who was paid for works there.`,
    fig: `${money(M.city_paid_rs)} paid across the city, to ${niceDate(M.bills_to)}.`,
    learn: ['contractor-selection', 'How a contractor is chosen'], ward: true }),
  'who-must-fix': async M => {
    const n = Object.values(M.city).reduce((a, c) => a + (c.guarantee || 0), 0);
    return { a: `After a work is finished, the contractor must repair defects at their own cost for a set period, usually one to three years. We show the end date where a document gives it.`,
      fig: `${n} finished works still have a repair guarantee running. For many more, the dates are not yet known.`,
      learn: ['repair-obligations-dlp', 'What a repair guarantee means'], ward: true };
  },
  'what-is-coming': async () => {
    const C = await get('coming.json');
    const n = Object.values(C.corporations).reduce((a, v) => a + v.length, 0);
    return { a: 'We list works whose tender has been awarded, with the time allowed to build them. Open tenders are not included. Start dates are not in the records.',
      fig: `${n} road, park and lake works awarded between 29 Apr and 29 Oct 2026.`,
      learn: ['tendering-process', 'How a tender becomes a contract'], link: ['#/coming', 'See works by corporation'] };
  },
  'skip-tender': async () => ({
    a: 'Karnataka law requires most public works to be tendered, but lists exceptions. On this site, a work with no tender link may still have been tendered: most BBMP documents do not print the tender number.',
    fig: 'A missing tender link is not evidence that a work skipped tendering.',
    learn: ['tender-exemptions', 'When a work need not be tendered'] }),
  'money-source': async () => ({
    a: 'Every BBMP bill names a budget head: the pot of money it is paid from, such as the ward\'s own works budget or a state scheme like Nagarothana. Each work page shows it.',
    fig: 'The budget head is printed on every bill we hold.',
    learn: ['funding-and-approval', 'What a budget head is'], ward: true }),
  'how-tender': async () => ({
    a: 'A work above the value limit is put out to tender on the state portal, KPPP. Registered contractors bid, and the lowest qualified bid usually wins.',
    fig: 'Our tender records name the winner only, not every bidder.',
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
  <article class="page question">
    <a class="backbar" href="#/">${icon('back')}<span>Start</span></a>
    <h1>${esc(q.q)}</h1>
    <p class="lead">${esc(A.a)}</p>
    <p class="figure">${esc(A.fig)}</p>
    ${A.ward ? `<a class="btn wide" href="#/">${icon('pin')}<span>See this in your ward</span></a>` : ''}
    ${A.link ? `<a class="btn wide" href="${A.link[0]}"><span>${esc(A.link[1])}</span></a>` : ''}
    <p class="aside">${learnLink(A.learn[0], A.learn[1], here)}</p>
  </article>`;
}
