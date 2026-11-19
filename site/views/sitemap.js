import { get, esc, CORPS, setTitle, cleanTitle } from '../ui.js';
import { QUESTIONS } from './home.js';

// Every page on the site, in one list. Ward and work pages are reached
// through "All wards", so they are not listed one by one.
const ABOUT = [['purpose', 'What this site is for'], ['coverage', 'What it covers, and how current it is'],
  ['method', 'How the data was prepared'], ['limits', 'Limits and disclaimers'], ['privacy', 'Privacy'],
  ['roadmap', 'What may come next'], ['corrections', 'Corrections and feedback']];
const ORDER = ['central', 'east', 'north', 'south', 'west', 'bbmp', 'gba'];

const list = items => `<ul>${items.map(([h, t]) => `<li><a class="textlink" href="${h}">${esc(t)}</a></li>`).join('')}</ul>`;

export async function vSitemap(p, main) {
  setTitle('Sitemap');
  const [M, C] = await Promise.all([get('meta.json'), get('coming.json').catch(() => null)]);
  const corps = C ? ORDER.filter(k => C.corporations[k]?.length) : [];
  const sections = [
    ['Explore', [['#/', 'Big picture: where the money came from, who approved it, how it was spent'], ['#/wards', 'All 369 wards, by corporation'],
      ['#/coming', 'Awarded works'], ...corps.map(k => [`#/coming/${k}`, `Awarded works: ${CORPS[k] || k}`])]],
    ['Questions', QUESTIONS.map(q => [`#/q/${q.id}`, q.q])],
    ['Big picture', [['#/big', 'Public works across Bengaluru']]],
    ['FAQs', [['#/faq#money', 'Where the money comes from'], ['#/faq#contractor', 'How a contractor is chosen'], ['#/faq#after', 'After the work is done'], ['#/faq#kinds', 'What kind of work it was'], ['#/faq#engage', 'How to get involved'],
      ...M.learn.map(l => [`#/faq#${l.slug}`, cleanTitle(l.title)])]],
    ['About', [['#/about', 'About this site'], ...ABOUT.map(([id, t]) => [`#/about#${id}`, t])]],
  ];
  main.innerHTML = `
  <section class="page narrow sitemap">
    <h1>Sitemap</h1>
    <p class="lead">Every page on this site. Ward and work pages are listed under All wards.</p>
    ${sections.map(([h, items]) => `<section><h2>${esc(h)}</h2>${list(items)}</section>`).join('')}
  </section>`;
}
