import { get, esc, icon, setTitle, cleanTitle } from '../ui.js';

// Where our own data cannot answer the question an explainer raises.
const GAPS = {
  'contractor-selection': 'Our tender data names the winning bidder only. It does not include the other bidders or their prices.',
  'tender-exemptions': 'A work with no tender link on this site may still have been tendered. Most BBMP documents do not print the tender number, so a missing link is not evidence of an exemption.',
  'repair-obligations-dlp': 'For about half of the road works, we do not yet know the repair period dates.',
  'funding-and-approval': 'We show the budget head printed on the bills. We have read the sanction order for about a quarter of road works.',
};

// Records and questions that an explainer helps to read.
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

function backLink(from) {
  if (!from) return null;
  const text = from.startsWith('#/work/') ? 'Back to this work' : from.startsWith('#/ward/') ? 'Back to the ward' : from.startsWith('#/q/') ? 'Back to the question' : 'Back';
  return `<a class="backbar" href="${esc(from)}">${icon('back')}<span>${text}</span></a>`;
}

export async function vLearnList(p, main) {
  setTitle('How it works');
  const M = await get('meta.json');
  main.innerHTML = `
  <section class="page narrow">
    <h1>How public works happen in Karnataka</h1>
    <p class="lead">Short notes on the rules behind the records: who approves a work, how a contractor is chosen, and who must fix it afterwards.</p>
    <p>You do not need to read these first. Each record on this site links to the note it needs.</p>
    <ul class="links">${M.learn.map(l => `<li><a href="#/how/${l.slug}"><span>${esc(cleanTitle(l.title))}</span>${icon('next')}</a></li>`).join('')}</ul>
    <p class="fine" style="margin-top:var(--s5)">How we prepared the data, and its limits, is on the <a class="textlink" href="#/about#method">About page</a>.</p>
  </section>`;
}

export async function vLearn(p, main) {
  const slug = p.parts[1];
  const L = await get(`learn/${slug}.json`);
  const title = cleanTitle(L.title);
  setTitle(title);
  const from = p.query.get('from');
  const back = backLink(from) || `<a class="backbar" href="#/how">${icon('back')}<span>How it works</span></a>`;

  // Contents from the article's own headings.
  const doc = document.createElement('div');
  doc.innerHTML = L.html;
  const heads = [...doc.querySelectorAll('h2')];
  heads.forEach((h, i) => { h.id = `s${i + 1}`; });
  const self = `#/how/${slug}${from ? `?from=${encodeURIComponent(from)}` : ''}`;
  const toc = heads.length > 2 ? `<nav class="toc" aria-label="Contents"><details id="tocfold"><summary><h2>Contents</h2></summary><ol>${heads.map(h => `<li><a href="${self}#${h.id}">${esc(h.textContent)}</a></li>`).join('')}</ol></details></nav>` : '<div></div>';
  const rel = RELATED[slug] || [];

  main.innerHTML = `
  <article class="page learn">
    ${back}
    <div class="article${rel.length ? '' : ' two'}">
      ${toc}
      <div>
        <h1>${esc(title)}</h1>
        ${GAPS[slug] ? `<section class="limits"><h2>What our data can and cannot show</h2><p>${esc(GAPS[slug])}</p></section>` : ''}
        <div class="prose">${doc.innerHTML}</div>
        ${back}
      </div>
      ${rel.length ? `<aside class="related"><h2 class="fine" style="font-weight:600;margin:0 0 var(--s2)">Related records</h2>
        <ul class="links">${rel.map(([h, t]) => `<li><a href="${h}"><span>${esc(t)}</span>${icon('next')}</a></li>`).join('')}
        <li><a href="#/wards"><span>Find your ward</span>${icon('next')}</a></li></ul></aside>` : ''}
    </div>
  </article>`;
  // Contents: open beside the article on a wide screen, folded on a phone.
  const tf = main.querySelector('#tocfold');
  if (tf && matchMedia('(min-width:960px)').matches) tf.open = true;
  // Contents links carry the route, so they work as plain links; keep them in-page.
  main.querySelectorAll('.toc a').forEach(a => a.addEventListener('click', e => {
    e.preventDefault();
    main.querySelector(`#${a.getAttribute('href').split('#').pop()}`)?.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  }));
}
