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
    ['FAQs', [['#/faq#roads', 'Roads: the kinds of work'], ['#/faq#parks', 'Parks: the kinds of work'], ['#/faq#lakes', 'Lakes: the kinds of work'], ['#/faq#roles', 'Roles and responsibilities'], ['#/faq#budget', 'How to get your ward’s needs into GBA’s next year’s budget?']]],
    ['How it works', [['#/how', 'All explainers'], ...M.learn.map(l => [`#/how/${l.slug}`, cleanTitle(l.title)])]],
    ['About', [['#/about', 'About this site'], ...ABOUT.map(([id, t]) => [`#/about#${id}`, t])]],
  ];
  main.innerHTML = `
  <section class="page narrow sitemap">
    <h1>Sitemap</h1>
    <p class="lead">Every page on this site. Ward and work pages are listed under All wards.</p>
    ${sections.map(([h, items]) => `<section><h2>${esc(h)}</h2>${list(items)}</section>`).join('')}
  </section>`;
}
