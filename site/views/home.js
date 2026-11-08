import { get, esc, icon, money, CORPS, setTitle, niceDate, awardWindow, heading } from '../ui.js';

export const QUESTIONS = [
  { id: 'who-was-paid', q: 'Who was paid for works in my ward?', icon: 'rupee' },
  { id: 'why-built', q: 'Why was this work built? Who asked for it?' },
  { id: 'money-source', q: 'Where does the money for a work come from?', icon: 'stamp' },
  { id: 'amrutha', q: 'What is Amrutha Nagarothana, the ₹6,000 crore grant?' },
  { id: 'who-must-fix', q: 'Which completed works must still be repaired for free?', icon: 'repair' },
  { id: 'what-is-coming', q: 'Which works were awarded recently?', icon: 'future' },
  { id: 'ktpp', q: 'What does the tender law, the KTPP Act, say?' },
  { id: 'skip-tender', q: 'Can a work skip tendering?', icon: 'tender' },
  { id: 'how-tender', q: 'How is a contractor chosen?', icon: 'person' },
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
  const corps = [...new Set(W.wards.map(w => w.corp))];
  main.innerHTML = `
  <section class="page home">
    <header class="home-head">
      <h1>Public works across Bengaluru</h1>
      <p class="lead">Roads, parks, lakes, drains, streetlights and water supply paid for by BBMP and the new city corporations. See what was paid, who was paid, whether completion is recorded, and which works were awarded recently.</p>
    </header>
    <div class="home-grid">
      <form class="finder panel" role="search" autocomplete="off">
        ${heading('h2', 'ward', 'Start with a ward')}
        <label class="hint" for="q">Type a ward name or number. Old ward names from the 198, 225 and 243-ward maps also work.</label>
        <div class="field" style="margin-top:var(--s2)">${icon('search')}<input id="q" type="search" placeholder="For example: Hosahalli, or 85" enterkeyhint="go"></div>
        <ul class="hits" id="hits" role="listbox" aria-label="Matching wards"></ul>
        <div class="finder-row">
          <button class="btn ghost" type="button" id="locate">${icon('pin')}<span>Use my location</span></button>
          <a class="textlink" href="#/wards">Browse all 369 wards</a>
        </div>
        <p class="say" id="say" role="status"></p>
        <details class="fold cityfold" id="mapfold">
          <summary><span>${icon('map')}Find your ward on a map</span><svg class="chev" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.6"/></svg></summary>
          <div class="fold-body">
            <p class="hint">Since 2025 Bengaluru has 369 wards in five corporations. Select a ward to see its name.</p>
            <div class="chips" role="group" aria-label="Show one corporation">
              <button type="button" aria-pressed="true" data-corp="">All</button>
              ${corps.map(c => `<button type="button" aria-pressed="false" data-corp="${c}">${esc(CORPS[c].replace('Bengaluru ', ''))}</button>`).join('')}
            </div>
            <div class="citywrap" id="city"><p class="loading">Drawing the wards…</p></div>
            <div class="pick" id="pick" aria-live="polite"><span class="hint">No ward selected yet.</span></div>
          </div>
        </details>
      </form>
      <section class="asks panel">
        ${heading('h2', 'question', 'Start with a question')}
        <ul class="links">${QUESTIONS.map(q => `<li><a href="#/q/${q.id}">${icon(q.icon)}<span>${esc(q.q)}</span>${icon('next')}</a></li>`).join('')}</ul>
        <p class="facts-line">${total.toLocaleString('en-IN')} works with bills paid, ${money(M.city_paid_rs)} in total, paid ${niceDate(M.bills_from)} to ${niceDate(M.bills_to)}. <span id="ncoming"></span> <a class="textlink" href="#/big">See the big picture</a></p>
      </section>
    </div>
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
      else say.textContent = 'This location is outside the 369 Bengaluru wards. Type a ward name instead.';
    }, () => { say.textContent = 'Location was not shared. Type your ward instead.'; }, { timeout: 10000 });
  });

  get('coming.json').then(C => {
    const n = Object.values(C.corporations).reduce((a, l) => a + l.length, 0);
    main.querySelector('#ncoming').textContent = `${n.toLocaleString('en-IN')} works awarded ${awardWindow(C)}.`;
  }).catch(() => {});

  // The map is optional: drawn only when someone opens it.
  const fold = main.querySelector('#mapfold');
  if (matchMedia('(min-width:960px)').matches) fold.open = true;
  let drawn = false;
  const draw = async () => {
    if (drawn || !fold.open) return;
    drawn = true;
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
      pick.innerHTML = `<span><b>${esc(w.name)}</b><span class="hint">Ward ${w.id}, ${esc(CORPS[w.corp])}. ${n ? `${n} works recorded in this ward or in old wards that overlap it.` : 'No works on record.'}</span></span>
        <a class="btn small" href="#/ward/${k}">Open<span class="sr"> ${esc(w.name)}</span>${icon('next')}</a>`;
    });
    main.querySelectorAll('.chips button').forEach(b => b.addEventListener('click', () => {
      main.querySelectorAll('.chips button').forEach(x => x.setAttribute('aria-pressed', String(x === b)));
      svg.dataset.corp = b.dataset.corp;
    }));
  };
  fold.addEventListener('toggle', draw);
  draw();
}

export async function vWards(p, main) {
  setTitle('All wards');
  const W = await get('wards.json');
  const by = {};
  for (const w of W.wards) (by[w.corp] ||= []).push(w);
  main.innerHTML = `
  <section class="page narrow">
    <a class="backbar" href="#/">${icon('back')}<span>Start</span></a>
    <h1>All 369 wards</h1>
    <p class="lead">Since 2025 Bengaluru has five city corporations. Choose a corporation, then a ward. The count beside each ward includes works recorded in old wards that only partly overlap it.</p>
    ${Object.entries(by).map(([c, ws]) => `
      <details class="fold corp"><summary><span>${esc(CORPS[c])} <small>${ws.length} wards</small></span><svg class="chev" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.6"/></svg></summary>
      <ul class="wardlist">${ws.map(w => {
        const n = Object.values(w.sectors).reduce((a, s) => a + s.works, 0);
        return `<li><a href="#/ward/${w.key}"><span class="wn">${w.id}</span><span class="wname">${esc(w.name)}</span><span class="wc">${n ? `${n} works` : 'no works on record'}</span></a></li>`;
      }).join('')}</ul></details>`).join('')}
  </section>`;
}
