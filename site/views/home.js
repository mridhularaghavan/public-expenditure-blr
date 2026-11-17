import { get, esc, icon, CORPS, setTitle } from '../ui.js';
import { loadLeaflet, streetLayer } from '../map.js';

export const QUESTIONS = [
  { id: 'who-was-paid', q: 'Who was paid for works in my ward?', icon: 'rupee' },
  { id: 'why-built', q: 'Why was this work built? Who asked for it?' },
  { id: 'who-signed', q: 'Who signed the order that approved each work?' },
  { id: 'money-source', q: 'Where does the money for a work come from?', icon: 'stamp' },
  { id: 'amrutha', q: 'What is Amrutha Nagarothana, the ₹6,000 crore grant?' },
  { id: 'who-must-fix', q: 'Which completed works must still be repaired for free?', icon: 'repair' },
  { id: 'what-is-coming', q: 'Which works were awarded recently?', icon: 'future' },
  { id: 'ktpp', q: 'What does the tender law, the KTPP Act, say?' },
  { id: 'skip-tender', q: 'Can a work skip tendering?', icon: 'tender' },
  { id: 'how-tender', q: 'How is a contractor chosen?', icon: 'person' },
];

// Point in polygon (ray casting), for "Use my location".
function inRing(pt, ring) {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i], [xj, yj] = ring[j];
    if ((yi > pt[1]) !== (yj > pt[1]) && pt[0] < (xj - xi) * (pt[1] - yi) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

// Find a ward, location first (17 Nov 2026; full-screen rebuild the same day).
// A full-screen street map is the page, held to the 369-ward outline of
// Bengaluru. The page asks for the reader's location on load, centres on it,
// and lists the wards a circle around it touches: 200 m, 800 m, 2 km, 5 km.
// Each step zooms the map out. Ward and corporation outlines are optional
// layers. A search bar on the map takes a ward, a locality or an address
// (OpenStreetMap Nominatim, only on Search) for when location is not shared.
// The reader's location is never written to the URL or stored.
const STEPS = [[200, '200 m'], [800, '800 m'], [2000, '2 km'], [5000, '5 km']];
const CORP_FILL = { central: '#C9D3EC', east: '#DCCDE6', north: '#CBE0CF', south: '#EED9BE', west: '#EBCBCB' };
// Bengaluru, for the address search: west, north, east, south.
const BOX = '77.30,13.25,77.90,12.70';

// Metres from a point to the nearest edge of a ward, on a flat local
// projection. Good to a few metres across the city.
function edgeMetres([lng, lat], polys) {
  const kx = 111320 * Math.cos(lat * Math.PI / 180), ky = 110540;
  let best = Infinity;
  for (const poly of polys) for (const r of poly) for (let i = 0; i < r.length - 1; i++) {
    const ax = (r[i][0] - lng) * kx, ay = (r[i][1] - lat) * ky;
    const bx = (r[i + 1][0] - lng) * kx, by = (r[i + 1][1] - lat) * ky;
    const dx = bx - ax, dy = by - ay, L = dx * dx + dy * dy;
    const t = L ? Math.max(0, Math.min(1, -(ax * dx + ay * dy) / L)) : 0;
    best = Math.min(best, Math.hypot(ax + t * dx, ay + t * dy));
  }
  return best;
}

// The map fills the screen between the site header and the phone tab bar.
function fullScreen(main) {
  const fit = () => {
    const top = document.querySelector('.top')?.getBoundingClientRect().bottom || 0;
    const tabs = document.querySelector('.tabs');
    const bottom = tabs && getComputedStyle(tabs).display !== 'none' ? tabs.getBoundingClientRect().height : 0;
    document.body.style.setProperty('--fw-top', `${Math.max(0, top)}px`);
    document.body.style.setProperty('--fw-bottom', `${bottom}px`);
  };
  document.body.classList.add('fw-on');
  fit();
  addEventListener('resize', fit);
  const off = () => {
    if (location.hash.replace(/^#\/?/, '').split(/[/?#]/)[0] === 'wards') return;
    document.body.classList.remove('fw-on');
    removeEventListener('resize', fit);
    removeEventListener('hashchange', off);
  };
  addEventListener('hashchange', off);
}

export async function vWards(p, main) {
  setTitle('Find a ward');
  const W = await get('wards.json');
  const byKey = Object.fromEntries(W.wards.map(w => [w.key, w]));
  // Old ward names (198, 225 and 243-ward maps) lead to every 2025 ward they overlap.
  const oldOf = {};
  for (const o of W.old) for (const k of o.wards) (oldOf[k] ||= []).push(o.name);
  const norm = t => String(t || '').toLowerCase().normalize('NFKD').replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
  const hay = Object.fromEntries(W.wards.map(w => [w.key, norm([w.id, w.name, w.name_kn, CORPS[w.corp], ...(oldOf[w.key] || [])].join(' '))]));
  const item = (w, why = '') => `<li><a href="#/ward/${w.key}"><span class="wn">${w.id}</span><span class="wname">${esc(w.name)}${why}</span></a></li>`;
  main.innerHTML = `
  <section class="fw-full" aria-label="Find a ward">
    <h1 class="sr-only">Find a ward</h1>
    <div id="fwmap" class="fw-map" aria-label="Street map of Bengaluru. Your location and the wards near it are listed in the panel."><p class="loading">Loading the map…</p></div>
    <div class="fw-top">
      <form class="fw-search" id="wform" role="search">
        <label for="wq" class="sr-only">Type a ward, a locality, an old ward name or an address</label>
        <span class="fw-ic">${icon('search')}</span>
        <input id="wq" type="search" autocomplete="off" placeholder="Search a ward, locality or address" aria-describedby="wq-say">
        <button class="fw-go" type="submit">Search</button>
        <button class="fw-me" type="button" id="locate" aria-label="Use my location">${icon('pin')}</button>
      </form>
      <div class="fw-drop" id="drop" hidden>
        <p id="wq-say" class="fine" aria-live="polite"></p>
        <ul class="wardlist" id="pres"></ul>
        <ul class="wardlist" id="wres"></ul>
      </div>
      <details class="fw-layers"><summary>Layers</summary>
        <label><input type="checkbox" id="lyWards"> Ward boundaries</label>
        <label><input type="checkbox" id="lyCorps"> Corporation boundaries</label>
      </details>
    </div>
    <div class="fw-sheet" id="sheet">
      <p class="fw-say" id="locsay" aria-live="polite"></p>
      <div id="radius" hidden></div>
      <ul class="wardlist fw-list" id="near"></ul>
    </div>
  </section>`;
  fullScreen(main);
  const $ = s => main.querySelector(s);
  const q = $('#wq'), res = $('#wres'), pres = $('#pres'), say = $('#wq-say'), hint = $('#locsay'), drop = $('#drop');

  // Ward names: matched on this page as the reader types.
  const run = () => {
    const t = norm(q.value);
    pres.innerHTML = '';
    drop.hidden = !t;
    if (!t) { res.innerHTML = ''; say.textContent = ''; return; }
    const words = t.split(' ');
    const hits = W.wards.filter(w => words.every(x => hay[w.key].includes(x)));
    // Wards whose own name matches come first.
    hits.sort((a, b) => (norm(b.name).includes(t) - norm(a.name).includes(t)) || a.name.localeCompare(b.name));
    let split = 0;
    res.innerHTML = hits.slice(0, 30).map(w => {
      const viaOld = !norm(`${w.id} ${w.name} ${w.name_kn}`).includes(words[0]) && (oldOf[w.key] || []).find(n => norm(n).includes(words[0]));
      if (viaOld) split++;
      return item(byKey[w.key], viaOld ? ` <small class="dim">overlaps old ward ${esc(viaOld)}</small>` : ` <small class="dim">${esc(CORPS[w.corp])}</small>`);
    }).join('');
    say.textContent = hits.length ? `${hits.length} ${hits.length === 1 ? 'ward' : 'wards'} found${hits.length > 30 ? '. Showing the first 30' : ''}.${split > 1 ? ' This name belongs to an old ward that now lies across several wards. Pick the one you mean, or search an address.' : ''}` : 'No ward found. Press Search to look for an address or landmark.';
  };
  q.addEventListener('input', run);
  const start = p.query.get('q');
  if (start) { q.value = start; run(); }

  const [L, shapes] = await Promise.all([loadLeaflet(), get('wardshapes.json')]);
  const el = $('#fwmap');
  if (!el.isConnected) return;
  el.innerHTML = '';
  const ll = ring => ring.map(([x, y]) => [y, x]);
  const keys = W.wards.map(w => w.key).filter(k => shapes[k]);
  // Box of each ward, to skip far wards quickly.
  const box = Object.fromEntries(keys.map(k => {
    const b = [Infinity, Infinity, -Infinity, -Infinity];
    for (const poly of shapes[k]) for (const [x, y] of poly[0]) { b[0] = Math.min(b[0], x); b[1] = Math.min(b[1], y); b[2] = Math.max(b[2], x); b[3] = Math.max(b[3], y); }
    return [k, b];
  }));
  const city = keys.reduce((a, k) => [Math.min(a[0], box[k][0]), Math.min(a[1], box[k][1]), Math.max(a[2], box[k][2]), Math.max(a[3], box[k][3])], [Infinity, Infinity, -Infinity, -Infinity]);
  const cityBounds = L.latLngBounds([city[1], city[0]], [city[3], city[2]]);
  const wardAt = pt => keys.find(k => shapes[k].some(poly => inRing(pt, poly[0])));

  // Held to Bengaluru: panning stops at the city's box, and the land outside
  // the 369 wards is veiled and takes no taps.
  const map = L.map(el, { zoomControl: false, zoomSnap: 0.25, maxBounds: cityBounds.pad(0.05), maxBoundsViscosity: 1 });
  map.fitBounds(cityBounds);
  map.setMinZoom(map.getZoom());
  L.control.zoom({ position: 'bottomright' }).addTo(map);
  (await streetLayer(L)).addTo(map);
  const page = getComputedStyle(document.documentElement).getPropertyValue('--page').trim() || '#FAFAF7';
  const world = [[-89, -179], [-89, 179], [89, 179], [89, -179]];
  L.polygon([world, ...keys.flatMap(k => shapes[k].map(pp => ll(pp[0])))],
    { stroke: false, fillColor: page, fillOpacity: .82, interactive: true, bubblingMouseEvents: false }).addTo(map);
  const ink = getComputedStyle(document.documentElement).getPropertyValue('--ink').trim() || '#1B1D22';
  const poly = (k, style) => L.polygon(shapes[k].map(pp => pp.map(ll)), style);
  const tip = k => `${byKey[k].name}, ward ${byKey[k].id}`;
  // Optional layers. Off at the start: the street map comes first.
  const wardsLayer = L.layerGroup(keys.map(k => poly(k, { color: ink, weight: 1, opacity: .55, fill: true, fillOpacity: 0 })
    .bindTooltip(tip(k), { sticky: true }).on('click', () => { location.hash = `#/ward/${k}`; })));
  const corpsLayer = L.layerGroup(keys.map(k => poly(k, { stroke: false, fillColor: CORP_FILL[byKey[k].corp] || '#E4E4DD', fillOpacity: .55, interactive: false })));
  map.on('click movestart', () => { drop.hidden = true; });
  q.addEventListener('focus', () => { if (q.value.trim()) drop.hidden = false; });
  $('#lyWards').onchange = e => { e.target.checked ? wardsLayer.addTo(map) : wardsLayer.remove(); };
  $('#lyCorps').onchange = e => { e.target.checked ? corpsLayer.addTo(map) : corpsLayer.remove(); };

  const S = { pt: null, r: STEPS[0][0], why: '' };
  let pin = null, circle = null, hits = null;

  // Wards the circle touches: the ward holding the point, and every ward
  // whose edge comes within the radius. Nearest first.
  function touched() {
    const [lng, lat] = S.pt;
    const dx = S.r / (111320 * Math.cos(lat * Math.PI / 180)), dy = S.r / 110540;
    const home = wardAt(S.pt);
    const rows = [];
    for (const k of keys) {
      const b = box[k];
      if (b[0] > lng + dx || b[2] < lng - dx || b[1] > lat + dy || b[3] < lat - dy) continue;
      const m = k === home ? 0 : edgeMetres(S.pt, shapes[k]);
      if (m <= S.r) rows.push({ k, m });
    }
    rows.sort((a, b) => a.m - b.m);
    return { home, rows };
  }

  function draw() {
    const bar = $('#radius'), list = $('#near');
    bar.hidden = !S.pt;
    hits?.remove(); hits = null;
    if (!S.pt) { list.innerHTML = ''; return; }
    const { home, rows } = touched();
    hits = L.layerGroup(rows.map(({ k }) => poly(k, k === home
      ? { color: ink, weight: 3, fillColor: ink, fillOpacity: .06 }
      : { color: ink, weight: 1.5, dashArray: '5 5', fill: false })
      .bindTooltip(tip(k), { sticky: true }).on('click', () => { location.hash = `#/ward/${k}`; }))).addTo(map);
    const n = rows.length;
    bar.innerHTML = `<span class="fw-sum"><b>${n} ward${n === 1 ? '' : 's'}</b> within ${STEPS.find(s => s[0] === S.r)[1]} of ${S.why}
      <button type="button" class="x" aria-label="Clear the spot">×</button></span>
      <span class="fw-steps">${STEPS.map(([m, t]) => `<button type="button" data-r="${m}" aria-pressed="${m === S.r}">${t}</button>`).join('')}</span>`;
    bar.querySelectorAll('[data-r]').forEach(b => b.onclick = () => { S.r = +b.dataset.r; circle.setRadius(S.r); draw(); zoom(); });
    bar.querySelector('.x').onclick = clear;
    list.innerHTML = rows.map(({ k, m }) => item(byKey[k], k === home
      ? ` <small class="dim">Your ward. ${esc(CORPS[byKey[k].corp])}</small>`
      : ` <small class="dim">${m < 1000 ? `${Math.max(10, Math.round(m / 10) * 10)} m away` : `${(m / 1000).toFixed(1)} km away`}. ${esc(CORPS[byKey[k].corp])}</small>`)).join('');
  }
  // Each step zooms the map out to show the whole circle.
  // Room is left for the search bar above and the panel below.
  const zoom = () => {
    const top = $('.fw-search').getBoundingClientRect().bottom - el.getBoundingClientRect().top + 12;
    const sheet = $('#sheet'), wide = matchMedia('(min-width:768px)').matches;
    const low = wide ? 24 : el.getBoundingClientRect().bottom - sheet.getBoundingClientRect().top + 12;
    map.fitBounds(circle.getBounds(), { paddingTopLeft: [wide ? sheet.offsetWidth + 40 : 16, top], paddingBottomRight: [16, Math.max(24, low)] });
  };
  function setPoint(lat, lng, why) {
    if (!wardAt([lng, lat])) { hint.textContent = 'This location is outside the 369 wards. Type a ward name instead.'; return; }
    hint.textContent = '';
    S.pt = [lng, lat]; S.why = why; S.r = STEPS[0][0];
    pin?.remove(); circle?.remove();
    circle = L.circle([lat, lng], { radius: S.r, color: ink, weight: 1.5, fillColor: ink, fillOpacity: .05, interactive: false }).addTo(map);
    pin = L.circleMarker([lat, lng], { radius: 8, color: '#fff', weight: 3, fillColor: '#1A73E8', fillOpacity: 1, interactive: false }).addTo(map);
    draw();
    zoom();
  }
  function clear() {
    S.pt = null; pin?.remove(); circle?.remove(); pin = circle = null; draw();
    map.fitBounds(cityBounds);
  }

  // Location first: ask as soon as the map is ready. Normal accuracy is
  // enough to place a ward; high-accuracy GPS often timed out indoors on
  // phones, and the page then wrongly said location was not shared.
  function locate() {
    if (!navigator.geolocation) { hint.textContent = 'This browser cannot share a location. Type your ward instead.'; return; }
    hint.textContent = 'Finding your ward…';
    navigator.geolocation.getCurrentPosition(pos => {
      setPoint(pos.coords.latitude, pos.coords.longitude, 'your location');
    }, err => {
      hint.textContent = err.code === 1
        ? 'Location is blocked for this site. Allow it in your browser or phone settings, then tap the location button. Or type your ward.'
        : err.code === 3
          ? 'Finding your location took too long. Tap the location button to try again, or type your ward.'
          : 'Your location is not available right now. Tap the location button to try again, or type your ward.';
    }, { enableHighAccuracy: false, timeout: 20000, maximumAge: 60000 });
  }
  $('#locate').addEventListener('click', locate);

  // Address or landmark: OpenStreetMap Nominatim, limited to Bengaluru.
  // Only on Search, never as the reader types (Nominatim's usage policy).
  $('#wform').addEventListener('submit', async e => {
    e.preventDefault();
    const text = q.value.trim();
    if (text.length < 3) return;
    run();
    say.textContent = 'Searching places…';
    try {
      const url = `https://nominatim.openstreetmap.org/search?format=jsonv2&limit=6&countrycodes=in&bounded=1&viewbox=${BOX}&accept-language=en&q=${encodeURIComponent(text)}`;
      const ctl = new AbortController(), stop = setTimeout(() => ctl.abort(), 10000);
      const found = await (await fetch(url, { signal: ctl.signal })).json();
      clearTimeout(stop);
      if (q.value.trim() !== text) return;
      // Places outside the 369 wards are not offered.
      const places = found.map(f => ({ name: f.display_name.split(', ').slice(0, 3).join(', '), lat: +f.lat, lng: +f.lon }))
        .filter((f, i, all) => all.findIndex(g => g.name === f.name) === i)
        .map(f => ({ ...f, k: wardAt([f.lng, f.lat]) })).filter(f => f.k);
      const wardHits = res.children.length;
      say.textContent = places.length ? `${places.length} ${places.length === 1 ? 'place' : 'places'} found${wardHits ? `, and ${wardHits} ${wardHits === 1 ? 'ward' : 'wards'}` : ''}.`
        : wardHits ? `${wardHits} ${wardHits === 1 ? 'ward' : 'wards'} found.` : 'No ward or place found. Try another spelling.';
      pres.innerHTML = places.map((f, i) => `<li><a href="#" data-i="${i}"><span class="wn">${icon('pin')}</span><span class="wname">${esc(f.name)}
        <small class="dim">In ${esc(byKey[f.k].name)}, ward ${byKey[f.k].id}</small></span></a></li>`).join('');
      pres.querySelectorAll('a[data-i]').forEach(a => a.onclick = ev => {
        ev.preventDefault();
        const f = places[+a.dataset.i];
        drop.hidden = true;
        q.blur();
        setPoint(f.lat, f.lng, 'this place');
      });
    } catch (err) {
      if (q.value.trim() !== text) return;
      say.textContent = err?.name === 'AbortError'
        ? 'The place search took too long. Try again, or type a ward name instead.'
        : 'The place search did not answer. Type a ward name instead.';
    }
  });

  setTimeout(() => map.invalidateSize(), 50);
  locate();
}
