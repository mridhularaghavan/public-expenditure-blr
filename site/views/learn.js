import { get, esc, icon, setTitle } from '../ui.js';

// Where our own data cannot answer the question an explainer raises.
const GAPS = {
  'contractor-selection': 'Our tender data names the winning bidder only. Whether the full list of bidders and their prices is public still needs checking.',
  'tender-exemptions': 'A work with no tender link on this site may still have been tendered. Most BBMP documents do not print the tender number, so a missing link is not evidence of an exemption.',
  'repair-obligations-dlp': 'For about half of the road works, we do not yet know the repair-guarantee dates.',
  'funding-and-approval': 'We show the budget head printed on the bills. We have read the sanction order for about a quarter of road works.',
};

function backLink(from) {
  if (!from) return null;
  const text = from.startsWith('#/work/') ? 'Back to this work' : from.startsWith('#/ward/') ? 'Back to the ward' : from.startsWith('#/q/') ? 'Back to the question' : 'Back';
  return `<a class="backbar" href="${esc(from)}">${icon('back')}<span>${text}</span></a>`;
}

export async function vLearnList(p, main) {
  setTitle('Learn');
  const M = await get('meta.json');
  main.innerHTML = `
  <section class="page">
    <h1>How public works happen in Karnataka</h1>
    <p class="lead">Short notes on the rules behind the records: who approves a work, how a contractor is chosen, and who must fix it afterwards.</p>
    <ul class="qlist">${M.learn.map(l => `<li><a href="#/learn/${l.slug}"><span>${esc(l.title)}</span>${icon('next')}</a></li>`).join('')}</ul>
  </section>`;
}

export async function vLearn(p, main) {
  const slug = p.parts[1];
  const L = await get(`learn/${slug}.json`);
  setTitle(L.title);
  const from = p.query.get('from');
  const back = backLink(from) || `<a class="backbar" href="#/learn">${icon('back')}<span>All explainers</span></a>`;
  main.innerHTML = `
  <article class="page learn">
    ${back}
    <h1>${esc(L.title)}</h1>
    ${GAPS[slug] ? `<aside class="gap"><h2>What our data can and cannot show</h2><p>${esc(GAPS[slug])}</p></aside>` : ''}
    <div class="prose">${L.html}</div>
    ${back}
  </article>`;
}
