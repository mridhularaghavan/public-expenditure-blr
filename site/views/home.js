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

const ENTRY = [
  ['#map', 'Explore my ward', 'Pick your ward on the map or by name. See the roads, parks and lakes paid for there.',
    '<path d="M4 7l7-3 10 3 7-3v21l-7 3-10-3-7 3z M11 4v21 M21 7v21" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>'],
  ['#/coming', 'See what is coming up', 'Works awarded in the last six months, and the time allowed to build them.',
    '<rect x="5" y="7" width="22" height="20" rx="3" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M5 13h22M11 4v6M21 4v6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/><circle cx="21" cy="20" r="2.2" fill="currentColor"/>'],
  ['#/big', 'Where the money went', 'City totals for roads, parks and lakes. Each work counted once.',
    '<path d="M5 27h22M9 23v-8M16 23V7M23 23v-12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>'],
  ['#/learn', 'How public works run', 'Tenders, approvals, budgets and repair guarantees, in plain words.',
    '<path d="M4 7h9a3 3 0 013 3v17a3 3 0 00-3-3H4zM28 7h-9a3 3 0 00-3 3v17a3 3 0 013-3h9z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>'],
];

export async function vHome(p, main) {
  setTitle('');
  const [W, M] = await Promise.all([get('wards.json'), get('meta.json')]);
  const total = Object.values(M.city).reduce((a, c) => a + c.works, 0);
  const corps = [...new Set(W.wards.map(w => w.corp))];
  main.innerHTML = `
  <section class="band">
    <div class="band-in">
      <h1 class="hero">What public money built near you</h1>
      <p class="lead">Roads, parks and lakes in Bengaluru. See what was paid, who built it, and who must still repair it.</p>
      <form class="finder" role="search" autocomplete="off">
        <label class="sr" for="q">Ward name, number or old ward name</label>
        <div class="field">${icon('search')}<input id="q" type="search" placeholder="Ward name, number or old ward name" enterkeyhint="go"></div>
        <ul class="hits" id="hits" role="listbox" aria-label="Matching wards"></ul>
        <div class="finder-row">
          <button class="btn onband" type="button" id="locate">${icon('pin')}<span>Use my location</span></button>
          <a class="textlink" href="#/wards">Browse all 369 wards</a>
        </div>
        <p class="say" id="say" role="status"></p>
      </form>
    </div>
  </section>

  <section class="page home">
    <dl class="stats">
      <div><dt>Works with bills paid</dt><dd>${total.toLocaleString('en-IN')}</dd></div>
      <div><dt>Paid for them</dt><dd>${money(M.city_paid_rs)}</dd></div>
      <div><dt>Awarded in the last six months</dt><dd id="ncoming">…</dd></div>
    </dl>
    <p class="fine statsnote">Bills from April 2022 to ${niceDate(M.bills_to)}. Awarded tenders to ${niceDate(M.tenders_as_of)}.</p>

    <ul class="entry">${ENTRY.map(([href, t, d, svg]) => `
      <li><a href="${href}"><svg class="entry-ic" viewBox="0 0 32 32" aria-hidden="true">${svg}</svg>
        <span><b>${t}</b><span>${d}</span></span>${icon('next')}</a></li>`).join('')}</ul>

    <h2 class="sec" id="map" tabindex="-1">Find your ward on the map</h2>
    <p class="hint">Bengaluru has 369 wards in five corporations since 2025. Tap a ward to see its name.</p>
    <div class="chips" role="group" aria-label="Show one corporation">
      <button type="button" aria-pressed="true" data-corp="">All</button>
      ${corps.map(c => `<button type="button" aria-pressed="false" data-corp="${c}">${esc(CORPS[c].replace('Bengaluru ', ''))}</button>`).join('')}
    </div>
    <div class="mapcard citycard"><div class="citywrap" id="city"><p class="loading">Drawing the wards…</p></div>
      <div class="pick" id="pick" aria-live="polite"><span class="hint">No ward picked yet.</span></div>
    </div>

    <h2 class="sec">Start with a question</h2>
    <ul class="qlist">${QUESTIONS.map(q => `<li><a href="#/q/${q.id}"><span>${esc(q.q)}</span>${icon('next')}</a></li>`).join('')}</ul>
    <p class="fine">Many works are known only to the ward, not to a street.</p>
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
  main.querySelector('.entry a[href="#map"]').addEventListener('click', e => {
    e.preventDefault();
    const h = main.querySelector('#map');
    h.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
    h.focus({ preventScroll: true });
  });

  get('coming.json').then(C => {
    const n = Object.values(C.corporations).reduce((a, l) => a + l.length, 0);
    main.querySelector('#ncoming').textContent = n.toLocaleString('en-IN');
  }).catch(() => { main.querySelector('#ncoming').textContent = 'not known'; });

  const [shapes, { cityMap }] = await Promise.all([get('wardshapes.json'), import('../svgmap.js')]);
  const city = main.querySelector('#city'), pick = main.querySelector('#pick');
  if (!city.isConnected) return;
  city.innerHTML = cityMap(shapes, W.wards);
  const byKey = Object.fromEntries(W.wards.map(w => [w.key, w]));
  const svg = city.querySelector('svg');
  svg.addEventListener('click', e => {
    const k = e.target.dataset?.key;
    if (!k) return;
    svg.querySelector('.on')?.classList.remove('on');
    e.target.classList.add('on');
    const w = byKey[k];
    const n = Object.values(w.sectors).reduce((a, s) => a + s.works, 0);
    pick.innerHTML = `<span><b>${esc(w.name)}</b><span class="hint">Ward ${w.id}, ${esc(CORPS[w.corp])}. ${n ? `${n} works on record around here.` : 'No works on record.'}</span></span>
      <a class="btn small" href="#/ward/${k}">Open<span class="sr"> ${esc(w.name)}</span>${icon('next')}</a>`;
  });
  main.querySelectorAll('.chips button').forEach(b => b.addEventListener('click', () => {
    main.querySelectorAll('.chips button').forEach(x => x.setAttribute('aria-pressed', String(x === b)));
    svg.dataset.corp = b.dataset.corp;
  }));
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
