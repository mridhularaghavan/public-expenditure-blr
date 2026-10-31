import { get, esc, icon, money, CORPS, setTitle, niceDate } from '../ui.js';

export const QUESTIONS = [
  { id: 'who-was-paid', q: 'Who was paid for works in my ward?' },
  { id: 'who-must-fix', q: 'Which finished works must still be repaired for free?' },
  { id: 'what-is-coming', q: 'What has been awarded to be built next?' },
  { id: 'skip-tender', q: 'Can a work skip tendering?' },
  { id: 'money-source', q: 'Where does the money for a work come from?' },
  { id: 'how-tender', q: 'How is a contractor chosen?' },
];

const norm = s => String(s || '').toLowerCase().replace(/ward/g, '').replace(/[^a-z0-9]/g, '');

function search(term, W) {
  const t = norm(term);
  if (!t) return [];
  const num = /^\d+$/.test(t) ? +t : null;
  const hits = [];
  for (const w of W.wards) {
    const n = norm(w.name);
    const score = num != null ? (w.id === num ? 3 : 0) : n === t ? 3 : n.startsWith(t) ? 2 : n.includes(t) ? 1 : 0;
    if (score) hits.push({ score, html: wardHit(w), href: `#/ward/${w.key}` });
  }
  if (num == null && t.length >= 3) {
    const seen = new Set();
    for (const o of W.old) {
      const n = norm(o.name);
      if (!(n.startsWith(t) || (t.length >= 4 && n.includes(t)))) continue;
      const k = `${o.name}|${o.wards.join()}`;
      if (seen.has(k)) continue;
      seen.add(k);
      const now = o.wards.map(k2 => W.wards.find(w => w.key === k2)).filter(Boolean);
      hits.push({ score: 0.5, old: true, html: `<b>${esc(o.name)}</b><span class="hit-sub">Old ward ${o.number} on the ${o.scheme}-ward map. It is now split across:</span>
        <span class="hit-wards">${now.map(w => `<a href="#/ward/${w.key}">${esc(w.name)}</a>`).join('')}</span>`, href: now.length ? `#/ward/${now[0].key}` : '#/wards' });
    }
  }
  return hits.sort((a, b) => b.score - a.score).slice(0, 12);
}

const wardHit = w => `<b>${esc(w.name)}</b><span class="hit-sub">Ward ${w.id}, ${esc(CORPS[w.corp])}</span>`;

function inRing(pt, ring) {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i], [xj, yj] = ring[j];
    if ((yi > pt[1]) !== (yj > pt[1]) && pt[0] < (xj - xi) * (pt[1] - yi) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

export async function vHome(p, main) {
  setTitle('');
  const [W, M] = await Promise.all([get('wards.json'), get('meta.json')]);
  const total = Object.values(M.city).reduce((a, c) => a + c.works, 0);
  main.innerHTML = `
  <section class="page home">
    <h1 class="hero">What public money built near you</h1>
    <p class="lead">Roads, parks and lakes in Bengaluru. See what was paid, who built it, and who must still repair it.</p>
    <form class="finder" role="search" autocomplete="off">
      <label class="sr" for="q">Ward name, number or old ward name</label>
      <div class="field">${icon('search')}<input id="q" type="search" placeholder="Ward name, number or old ward name" enterkeyhint="go"></div>
      <ul class="hits" id="hits" role="listbox" aria-label="Matching wards"></ul>
      <button class="btn wide" type="button" id="locate">${icon('pin')}<span>Use my location</span></button>
      <p class="say" id="say" role="status"></p>
      <a class="textlink" href="#/wards">Browse all 369 wards</a>
    </form>

    <h2 class="sec">Start with a question</h2>
    <ul class="qlist">${QUESTIONS.map(q => `<li><a href="#/q/${q.id}"><span>${esc(q.q)}</span>${icon('next')}</a></li>`).join('')}</ul>

    <p class="fine">${total.toLocaleString('en-IN')} works with bills paid from April 2022 to ${niceDate(M.bills_to)}, totalling ${money(M.city_paid_rs)}. Awarded tenders to ${niceDate(M.tenders_as_of)}. Many works are known only to the ward, not to a street.</p>
  </section>`;

  const q = main.querySelector('#q'), hits = main.querySelector('#hits'), say = main.querySelector('#say');
  const show = () => {
    const h = search(q.value, W);
    hits.innerHTML = h.map(x => x.old ? `<li class="oldhit">${x.html}</li>` : `<li role="option"><a href="${x.href}">${x.html}</a></li>`).join('')
      || (q.value.trim().length > 1 ? '<li class="nohit">No ward by that name. Try a nearby area, or browse all wards.</li>' : '');
  };
  q.addEventListener('input', show);
  main.querySelector('.finder').addEventListener('submit', e => {
    e.preventDefault();
    const first = hits.querySelector('a');
    if (first) location.hash = first.getAttribute('href');
  });
  main.querySelector('#locate').addEventListener('click', () => {
    if (!navigator.geolocation) { say.textContent = 'This browser cannot share a location. Type your ward instead.'; return; }
    say.textContent = 'Finding your ward…';
    navigator.geolocation.getCurrentPosition(async pos => {
      const pt = [pos.coords.longitude, pos.coords.latitude];
      const shapes = await get('wardshapes.json');
      const key = Object.keys(shapes).find(k => shapes[k].some(poly => inRing(pt, poly[0])));
      if (key) location.hash = `#/ward/${key}`;
      else say.textContent = 'You seem to be outside the 369 Bengaluru wards. Type a ward name instead.';
    }, () => { say.textContent = 'Location was not shared. Type your ward instead.'; }, { timeout: 10000 });
  });
}

export async function vWards(p, main) {
  setTitle('All wards');
  const W = await get('wards.json');
  const by = {};
  for (const w of W.wards) (by[w.corp] ||= []).push(w);
  main.innerHTML = `
  <section class="page">
    <a class="backbar" href="#/">${icon('back')}<span>Find your area</span></a>
    <h1>All 369 wards</h1>
    <p class="lead">Since 2025 Bengaluru has five city corporations. Pick yours, then your ward.</p>
    ${Object.entries(by).map(([c, ws]) => `
      <details class="fold corp"><summary><span>${esc(CORPS[c])} <small>${ws.length} wards</small></span><svg class="chev" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.6"/></svg></summary>
      <ul class="wardlist">${ws.map(w => {
        const n = Object.values(w.sectors).reduce((a, s) => a + s.works, 0);
        return `<li><a href="#/ward/${w.key}"><span class="wn">${w.id}</span><span class="wname">${esc(w.name)}</span><span class="wc">${n ? `${n} works` : 'no works on record'}</span></a></li>`;
      }).join('')}</ul></details>`).join('')}
  </section>`;
}
