// Ward-first public site. Plain hash routes, one view per route.
//   #/                      home: find your area, or start with a question
//   #/wards                 every ward, by corporation
//   #/ward/<key>[/<sector>] a ward (key: west-85)
//   #/work/<key>            a work (key: job number, or job~scheme)
//   #/coming[/<corp>]       awarded works by corporation
//   #/big                   city totals
//   #/learn[/<slug>]        explainers; ?from=<route> returns there
//   #/q/<id>                a question
import { esc } from './ui.js';
import { vHome, vWards } from './views/home.js';
import { vWard } from './views/ward.js';
import { vWork } from './views/work.js';
import { vLearnList, vLearn } from './views/learn.js';
import { vComing } from './views/coming.js';
import { vBig, vQuestion } from './views/big.js';

const main = document.getElementById('main');

function parse() {
  const raw = decodeURIComponent(location.hash.replace(/^#\/?/, ''));
  const [path, qs] = raw.split('?');
  const parts = path.split('/').filter(Boolean);
  return { parts, query: new URLSearchParams(qs || '') };
}

const ROUTES = {
  '': [vHome, 'explore'], wards: [vWards, 'explore'], ward: [vWard, 'explore'],
  work: [vWork, 'explore'], coming: [vComing, 'explore'], big: [vBig, 'big'],
  learn: [(p, m) => (p.parts[1] ? vLearn : vLearnList)(p, m), 'learn'], q: [vQuestion, 'explore'],
};

let seq = 0;
async function render() {
  const p = parse();
  const [view, tab] = ROUTES[p.parts[0] || ''] || ROUTES[''];
  document.querySelectorAll('.tabs a').forEach(a => a.toggleAttribute('aria-current', a.dataset.tab === tab));
  const mine = ++seq;
  main.setAttribute('aria-busy', 'true');
  try {
    const out = await view(p, main);
    if (mine !== seq) return;
    if (typeof out === 'string') main.innerHTML = out;
    main.dispatchEvent(new CustomEvent('rendered'));
  } catch (e) {
    if (mine !== seq) return;
    console.error(e);
    main.innerHTML = `<section class="page"><h1>This page could not be loaded</h1><p>${esc(e.message)}</p><p><a class="btn" href="#/">Go to the start</a></p></section>`;
  } finally {
    main.removeAttribute('aria-busy');
  }
  const keep = sessionStorage.getItem('scroll:' + location.hash);
  window.scrollTo(0, keep ? +keep : 0);
  if (!keep) main.focus({ preventScroll: true });
}

// Coming back from an explainer returns to the same place on the page.
window.addEventListener('scroll', () => {
  try { sessionStorage.setItem('scroll:' + location.hash, String(Math.round(window.scrollY))); } catch { /* private mode */ }
}, { passive: true });
window.addEventListener('hashchange', render);
render();
