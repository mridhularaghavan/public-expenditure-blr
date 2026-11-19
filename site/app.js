// Ward-first public site. Plain hash routes, one view per route.
//   #/                      home: find your area, or start with a question
//   #/wards                 every ward, by corporation
//   #/ward/<key>[/<time>][/<sector>]
//                           a ward (key: west-85). time: past|present|future;
//                           sector: all|roads|parks|lakes
//   #/work/<key>            a work (key: job number, or job~scheme)
//   #/coming[/<corp>]       awarded works by corporation
//   #/map                   works near a place: a list beside a map
//   #/big                   city totals
//   #/how[/<slug>]          an explainer: opens the FAQs page at that answer;
//                           ?from=<route> returns there (#/learn/... also works)
//   #/about                 About this site (footer link)
//   #/faq                   FAQs: every explainer and FAQ, in five groups
//   #/ask[?q=A-D&ward=<key>] Ask about your ward: one sentence, two pills (no AI)
//   #/q/<id>                a question
//   #/sitemap               every page, in one list
import { esc, notFound } from './ui.js';
import { SITE, reportHref } from './config.js';
import { vWards } from './views/home.js';
import { vWard } from './views/ward.js';
import { vWork } from './views/work.js';
import { vAbout } from './views/about.js';
import { vComing } from './views/coming.js';
import { vBig, vQuestion } from './views/big.js';
import { vSitemap } from './views/sitemap.js';
import { vMap } from './views/map.js';
import { vFaq } from './views/faq.js';
import { vAsk } from './views/ask.js';

const main = document.getElementById('main');
const howToFaq = (p, m) => { if (p.parts[1]) p.anchor = p.parts[1]; return vFaq(p, m); };

function parse() {
  // Split before decoding: an encoded return route (?from=%23%2Fward%2F…)
  // holds a "#" that must not be read as a section anchor.
  const raw = location.hash.replace(/^#\/?/, '');
  const cut = raw.indexOf('#');   // #/about#method: a section of a page
  const route = cut < 0 ? raw : raw.slice(0, cut);
  const anchor = cut < 0 ? undefined : decodeURIComponent(raw.slice(cut + 1));
  const [path, qs] = route.split('?');
  const parts = path.split('/').filter(Boolean).map(decodeURIComponent);
  return { parts, query: new URLSearchParams(qs || ''), anchor };
}

const ROUTES = {
  // Menu (10 Nov 2026): Big picture (the start page), Find a ward, Awarded
  // works, FAQs (17 Nov 2026; About moved to the footer). The map is a secondary tool, linked from the footer and the
  // ward pages. The old Explore start page is on branch
  // archive/homepage-explore-2026-11-10.
  '': [vBig, 'big'], big: [vBig, 'big'], map: [vMap, ''], about: [vAbout, 'about'],
  wards: [vWards, 'wards'], ward: [vWard, 'wards'], work: [vWork, ''], coming: [vComing, 'coming'],
  // Explainers live on the FAQs page (19 Nov 2026). #/how/<slug> opens it at that answer.
  how: [howToFaq, 'faq'], learn: [howToFaq, 'faq'],
  q: [vQuestion, ''], sitemap: [vSitemap, ''], faq: [vFaq, 'faq'], ask: [vAsk, ''],
};

let seq = 0;
async function render() {
  const p = parse();
  const [view, tab] = ROUTES[p.parts[0] || ''] || [(_, m) => notFound(m), ''];
  // "Report an issue" carries the page the reader is on.
  document.querySelectorAll('a[data-report]').forEach(a => {
    a.href = reportHref();
    if (SITE.reportForm) { a.target = '_blank'; a.rel = 'noopener'; }
  });
  document.querySelectorAll('.tabs a, .topnav a').forEach(a => a.toggleAttribute('aria-current', a.dataset.tab === tab));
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
    if (e.status === 404) { notFound(main); return; }
    main.innerHTML = `<section class="page"><h1>This page could not be loaded</h1><p>${esc(e.message)}</p><p><a class="btn" href="#/">Go to the start</a></p></section>`;
  } finally {
    main.removeAttribute('aria-busy');
  }
  const target = p.anchor && document.getElementById(p.anchor);
  if (target) { target.scrollIntoView(); return; }
  const keep = sessionStorage.getItem('scroll:' + location.hash);
  window.scrollTo(0, keep ? +keep : 0);
  if (!keep) main.focus({ preventScroll: true });
}

// "Report an issue" always carries the page the reader is on at the moment
// of the tap, never the page that was open when the link was drawn.
document.addEventListener('click', e => {
  const a = e.target.closest?.('a[data-report]');
  if (!a || !SITE.reportForm) return;
  a.href = reportHref(); a.target = '_blank'; a.rel = 'noopener';
}, true);

// Freshness, in the footer: when the site was last rebuilt, and how far the bills go.
import('./ui.js').then(({ get, niceDate }) => get('meta.json').then(M => {
  const f = document.getElementById('fresh');
  if (f && M.built) f.textContent = `Site last updated ${niceDate(M.built)}.`;
})).catch(() => {});

// Coming back from an explainer returns to the same place on the page.
window.addEventListener('scroll', () => {
  try { sessionStorage.setItem('scroll:' + location.hash, String(Math.round(window.scrollY))); } catch { /* private mode */ }
}, { passive: true });
window.addEventListener('hashchange', render);
render();
