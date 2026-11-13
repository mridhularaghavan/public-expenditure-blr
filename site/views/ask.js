// #/wards[?q=A|B|C|D][&ward=<key>]  Find a ward, as one sentence (13 Nov 2026).
// #/ask is the same page.
// One sentence with two pills: "I want to know [question] in [ward]".
// Tap a pill, choose, and the answer appears under the sentence.
// No AI: the answer is built by site/chat.js from the same ward files the
// ward page reads. The choice is kept in the address, so it can be shared.
import { get, esc, icon, setTitle, backBar, CORPS } from '../ui.js';
import { answer, searchWards, wardLine, matchWard } from '../chat.js';

// Agreed wording, 13 Nov 2026. Each reads as "I want to know … in <ward>".
const ASK = {
  A: 'how much was spent',
  B: 'who was paid',
  C: 'which works must still be repaired for free',
  D: 'which works were awarded recently',
};

// Point in polygon (ray casting), for "Use my location".
function inRing(pt, ring) {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i], [xj, yj] = ring[j];
    if ((yi > pt[1]) !== (yj > pt[1]) && pt[0] < (xj - xi) * (pt[1] - yi) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

const chev = '<svg class="ask-chev" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>';

export async function vAsk(p, main) {
  setTitle('Find a ward');
  const base = p.parts[0] === 'ask' ? 'ask' : 'wards';
  const W = await get('wards.json');
  let qid = ASK[p.query.get('q')] ? p.query.get('q') : 'A';
  let ward = W.wards.find(w => w.key === p.query.get('ward')) || null;
  // Old links: #/wards?q=<ward name> was a search.
  if (!ward && p.query.get('q') && !ASK[p.query.get('q')]) {
    const m = matchWard(p.query.get('q'), W);
    if (m.kind === 'one') ward = m.ward;
  }

  main.innerHTML = `
  <article class="v2 ask">
    <div class="v2-in ask-in">
      ${backBar('#/', 'Big picture')}
      <h1 class="kick"><i class="dot" aria-hidden="true"></i>Ask about your ward</h1>
      <div class="ask-s">
        <span>I want to know</span>
        <button type="button" class="ask-pill" id="pq" aria-expanded="false" aria-controls="ask-panel"></button>
        <span>in</span>
        <button type="button" class="ask-pill" id="pw" aria-expanded="false" aria-controls="ask-panel"></button>
      </div>
      <div class="ask-panel" id="ask-panel" hidden></div>
      <div class="ask-out" aria-live="polite"></div>
    </div>
  </article>`;

  const pq = main.querySelector('#pq'), pw = main.querySelector('#pw');
  const panel = main.querySelector('#ask-panel'), out = main.querySelector('.ask-out');
  let open = null;   // which pill's panel is open

  const paint = () => {
    pq.innerHTML = `<span>${esc(ASK[qid])}</span>${chev}`;
    pw.innerHTML = `<span>${ward ? esc(ward.name.replace(/\s+ward$/i, '')) : 'your ward'}</span>${chev}`;
    pw.classList.toggle('unset', !ward);
  };

  // Keep the choice in the address without adding a history step for each tap.
  const remember = () => {
    const qs = new URLSearchParams({ q: qid });
    if (ward) qs.set('ward', ward.key);
    history.replaceState(null, '', `#/${base}?${qs}`);
  };

  async function show() {
    remember();
    if (!ward) { out.innerHTML = ''; return; }
    const [F, C, M] = await Promise.all([get(`ward/${ward.key}.json`), qid === 'D' ? get('coming.json').catch(() => null) : null, get('meta.json')]);
    if (!out.isConnected) return;
    out.innerHTML = `<p class="ask-where">${wardLine(F)}</p>${answer(qid, F, { C, M, kick: false }).html}`;
  }

  function close(focus = true) {
    if (!open) return;
    const pill = open;
    open = null;
    panel.hidden = true;
    panel.innerHTML = '';
    pill.setAttribute('aria-expanded', 'false');
    if (focus) pill.focus();
  }

  function openQuestion() {
    panel.innerHTML = `<ul class="ask-opts" role="listbox" aria-label="What do you want to know?">${Object.entries(ASK).map(([k, t]) =>
      `<li><button type="button" role="option" aria-selected="${k === qid}" data-q="${k}">${k === qid ? '<i class="dot" aria-hidden="true"></i>' : '<i class="nodot" aria-hidden="true"></i>'}<span>${esc(t)}</span></button></li>`).join('')}</ul>`;
    panel.querySelectorAll('[data-q]').forEach(b => b.addEventListener('click', () => { qid = b.dataset.q; paint(); close(); show(); }));
    panel.querySelector('[aria-selected="true"]').focus();
  }

  function openWard() {
    panel.innerHTML = `
      <label class="ask-lab" for="ask-wq">Type a ward, a locality or an old ward name</label>
      <input id="ask-wq" type="search" autocomplete="off" placeholder="For example: Austin Town, Jayanagar, 85">
      <ul class="ask-wards"></ul>
      <p class="fine ask-none" hidden>No ward found. Try another spelling.</p>
      <p class="ask-tools"><button type="button" class="ask-tool" id="ask-loc">${icon('pin')}<span>Use my location</span></button><button type="button" class="ask-tool" id="ask-map" aria-expanded="false">${icon('map')}<span>Pick on the map</span></button></p>
      <p class="fine ask-say" aria-live="polite"></p>
      <div class="ask-mapbox"></div>`;
    const input = panel.querySelector('input'), list = panel.querySelector('.ask-wards'), none = panel.querySelector('.ask-none');
    const run = () => {
      const hits = searchWards(input.value, W);
      none.hidden = !input.value.trim() || hits.length > 0;
      list.innerHTML = hits.map(h => `<li><button type="button" data-key="${h.ward.key}">
        <b>${esc(h.ward.name)}</b><small>${h.via ? `overlaps old ward ${esc(h.via)}` : `ward ${h.ward.id}, ${esc(CORPS[h.ward.corp])}`}</small></button></li>`).join('');
      list.querySelectorAll('[data-key]').forEach(b => b.addEventListener('click', () => pick(b.dataset.key)));
    };
    input.addEventListener('input', run);
    const pick = key => { ward = W.wards.find(w => w.key === key); paint(); close(); show(); };
    const say = panel.querySelector('.ask-say');
    // Use my location: the ward whose shape holds the point. Same words as before.
    panel.querySelector('#ask-loc').addEventListener('click', () => {
      if (!navigator.geolocation) { say.textContent = 'This browser cannot share a location. Type your ward instead.'; return; }
      say.textContent = 'Finding your ward…';
      navigator.geolocation.getCurrentPosition(async pos => {
        const pt = [pos.coords.longitude, pos.coords.latitude];
        const shapes = await get('wardshapes.json');
        const key = Object.keys(shapes).find(k => shapes[k].some(poly => inRing(pt, poly[0])));
        if (key) pick(key);
        else say.textContent = 'This location is outside the 369 wards. Type a ward name instead.';
      }, () => { say.textContent = 'Location was not shared. Type your ward instead.'; }, { timeout: 10000 });
    });
    // Pick on the map: the 369-ward map; a tap fills the pill.
    const mapBtn = panel.querySelector('#ask-map'), box = panel.querySelector('.ask-mapbox');
    mapBtn.addEventListener('click', async () => {
      if (box.innerHTML) { box.innerHTML = ''; mapBtn.setAttribute('aria-expanded', 'false'); return; }
      mapBtn.setAttribute('aria-expanded', 'true');
      box.innerHTML = '<p class="loading">Drawing the wards…</p>';
      const [shapes, { cityMap }] = await Promise.all([get('wardshapes.json'), import('../svgmap.js')]);
      if (!box.isConnected) return;
      box.innerHTML = cityMap(shapes, W.wards);
      box.querySelector('svg').addEventListener('click', e => { const k = e.target.dataset?.key; if (k) pick(k); });
    });
    input.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); list.querySelector('button')?.click(); } });
    input.focus();
  }

  const toggle = (pill, fill) => {
    if (open === pill) return close();
    close(false);
    open = pill;
    pill.setAttribute('aria-expanded', 'true');
    panel.hidden = false;
    fill();
  };
  pq.addEventListener('click', () => toggle(pq, openQuestion));
  pw.addEventListener('click', () => toggle(pw, openWard));
  main.querySelector('.ask').addEventListener('keydown', e => { if (e.key === 'Escape') close(); });

  paint();
  show();
}
