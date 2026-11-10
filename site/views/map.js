// #/map: works near a place. A list beside a map.
// Only works with a Road History line can be placed, so only they are listed.
// The reader's location is never written to the URL or stored.
import { get, esc, icon, money, monthYear, niceDate, repairRunning, setTitle, SECTORS } from '../ui.js';
import { loadLeaflet } from '../map.js';

const RADII = [[200, '200 m'], [500, '500 m'], [1000, '1 km'], [2000, '2 km']];
const PAGE = 60;
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();

// Metres from a point to a segment, on a flat local projection. Good to a few
// metres across Bengaluru, which is all a "within 500 m" list needs.
function metres([lat, lng], segs) {
  const kx = 111320 * Math.cos(lat * Math.PI / 180), ky = 110540;
  let best = Infinity;
  for (const s of segs) for (let i = 0; i < s.length - 1; i++) {
    const ax = (s[i][0] - lng) * kx, ay = (s[i][1] - lat) * ky;
    const bx = (s[i + 1][0] - lng) * kx, by = (s[i + 1][1] - lat) * ky;
    const dx = bx - ax, dy = by - ay, L = dx * dx + dy * dy;
    const t = L ? Math.max(0, Math.min(1, -(ax * dx + ay * dy) / L)) : 0;
    best = Math.min(best, Math.hypot(ax + t * dx, ay + t * dy));
  }
  return best;
}
const far = m => (m < 1000 ? `${Math.round(m / 10) * 10 || 10} m away` : `${(m / 1000).toFixed(1)} km away`);

function state(w) {
  const r = { dlp_to: w.d };
  if (repairRunning(r)) return ['st-guarantee', `Repair period to ${niceDate(w.d)}`];
  if (w.f) return ['st-finished', `Completed ${monthYear(w.f)}`];
  return ['st-paid', 'Completion not recorded'];
}

export async function vMap(p, main) {
  setTitle('Works near you');
  main.innerHTML = `
  <section class="mapapp">
    <header class="ma-head">
      <div class="ma-title">
        <h1>Works near you</h1>
        <p>Find works near a place: what was done, who did it, what was paid, and the official papers.</p>
      </div>
      <div class="ma-find">
        <label class="field ma-search">${icon('search')}<input id="q" type="search" placeholder="Search a ward or locality, a work or a contractor" autocomplete="off" aria-label="Search works by ward, locality, work or contractor"></label>
        <button class="btn" id="near" type="button">${icon('pin')}<span>Near me</span></button>
      </div>
    </header>
    <p class="ma-note">Only works whose Road History sheet gives a line can be placed on this map. Most works are known only to their ward: <a class="textlink" href="#/wards">find them by ward</a>. A line shows where the sheet says the work was done. It is not a survey.</p>
    <dl class="ma-stats" id="stats"></dl>
    <div class="ma-body">
      <div class="ma-mapwrap">
        <div id="bigmap" class="ma-map" aria-label="Map of works with a Road History line. Pick a spot on the map, use Near me, or search; the works are listed after the map."><p class="loading">Loading the map…</p></div>
        <div class="ma-radius" id="radius" hidden></div>
        <div class="ma-key">
          <span><i class="k-line"></i>Road History line</span>
          <span><i class="k-line k-rep"></i>Repair period running</span>
          <span class="dim">Tap the map to pick a spot</span>
        </div>
      </div>
      <div class="ma-list">
        <div class="ma-listhead"><h2 id="lh">Works</h2>
          <label class="sort">Sort <select id="sort"><option value="paid">Largest payment</option><option value="near" disabled>Nearest (pick a spot first)</option></select></label></div>
        <p class="ma-say" id="say" role="status"></p>
        <ul class="ma-works" id="list"></ul>
      </div>
    </div>
  </section>`;

  const [L, M] = await Promise.all([loadLeaflet(), get('map.json')]);
  const el = main.querySelector('#bigmap');
  if (!el.isConnected) return;
  el.innerHTML = '';
  const all = M.works;
  const S = { pt: null, r: 1000, q: '', sort: 'paid', shown: PAGE, sel: null };

  const map = L.map(el, { zoomControl: false, preferCanvas: true }).setView([12.97, 77.59], 11);
  L.control.zoom({ position: 'topright' }).addTo(map);
  // OSM tiles, greyed in CSS so the work lines carry the colour.
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19, attribution: '© OpenStreetMap contributors' }).addTo(map);
  const ROAD = css('--road'), REP = css('--guarantee');
  const layer = {};
  for (const w of all) {
    const col = repairRunning({ dlp_to: w.d }) ? REP : ROAD;
    const g = L.polyline(w.g.map(s => s.map(([x, y]) => [y, x])), { color: col, weight: 4, opacity: .85 });
    g.on('click', e => { L.DomEvent.stopPropagation(e); pick(w.k, true); });
    g.addTo(map);
    layer[w.k] = { g, col };
  }
  const bounds = L.featureGroup(Object.values(layer).map(l => l.g)).getBounds();
  map.fitBounds(bounds, { padding: [20, 20] });
  let circle = null, pin = null;

  const $ = s => main.querySelector(s);
  const matches = w => {
    if (!S.q) return true;
    const hay = `${w.t} ${w.j} ${w.c || ''} ${w.o || ''} ${w.w.map(x => x[1]).join(' ')}`.toLowerCase();
    return S.q.toLowerCase().split(/\s+/).every(t => hay.includes(t));
  };

  function current() {
    let rows = all.filter(matches).map(w => ({ w, m: S.pt ? metres(S.pt, w.g) : null }));
    if (S.pt) rows = rows.filter(x => x.m <= S.r);
    rows.sort(S.sort === 'near' && S.pt ? (a, b) => a.m - b.m : (a, b) => b.w.p - a.w.p);
    return rows;
  }

  function draw({ fit = false } = {}) {
    const local = S.pt || S.q;
    // Start with a place: nothing is listed until a spot or a search is chosen.
    const rows = local ? current() : [];
    const keep = local ? new Set(rows.map(x => x.w.k)) : new Set(Object.keys(layer));
    for (const [k, l] of Object.entries(layer)) l.g.setStyle({ opacity: keep.has(k) ? .9 : .12 });
    const paid = rows.reduce((t, x) => t + x.w.p, 0);
    // Totals only for a spot or a search. City-wide totals are not on the
    // NUMBERS.md fact sheet, so the page does not show them (8 Nov 2026).
    $('#stats').hidden = !local;
    $('#stats').innerHTML = local ? `
      <div><dt>${S.pt ? 'Within ' + RADII.find(r => r[0] === S.r)[1] : 'Matching'}</dt><dd>${rows.length}</dd></div>
      <div><dt>Paid on these works</dt><dd>${money(paid, { short: true })}</dd></div>` : '';
    $('#lh').textContent = local ? `Works (${rows.length})` : 'Works';
    $('#say').textContent = !local ? 'Choose a place first: search a ward or locality, tap the map, or use Near me. The works are then listed here.'
      : !rows.length ? (S.pt ? 'No mapped work this close. Try a larger distance.' : 'No mapped work matches. Try another word, or search by ward.') : '';
    const near = $('#sort').querySelector('[value="near"]');
    near.disabled = !S.pt; near.textContent = S.pt ? 'Nearest' : 'Nearest (pick a spot first)';
    if (!S.pt && S.sort === 'near') { S.sort = 'paid'; $('#sort').value = 'paid'; }
    $('#list').innerHTML = rows.slice(0, S.shown).map(({ w, m }) => {
      const [cls, label] = state(w);
      return `<li data-k="${esc(w.k)}"${w.k === S.sel ? ' class="on"' : ''}>
        <a href="#/work/${encodeURIComponent(w.k)}">
          <span class="mw-title">${esc(w.t)}</span>
          <span class="mw-paid">${money(w.p, { short: true })}</span>
          <span class="mw-meta"><span class="stdot ${cls}"><i aria-hidden="true"></i>${label}</span>
            <span>${esc(w.w.map(x => x[1]).slice(0, 2).join(', '))}${w.w.length > 2 ? ` +${w.w.length - 2}` : ''}</span>
            ${m != null ? `<span>${far(m)}</span>` : ''}</span>
          <span class="mw-con">${esc(SECTORS[w.sec] || '')}. ${esc(w.c || 'Contractor not named')}</span>
        </a></li>`;
    }).join('') + (rows.length > S.shown ? `<li class="mw-more"><button class="btn ghost small" type="button" id="more">Show ${Math.min(PAGE, rows.length - S.shown)} more</button></li>` : '');
    $('#more')?.addEventListener('click', () => { S.shown += PAGE; draw(); });
    $('#list').querySelectorAll('li[data-k]').forEach(li => {
      li.addEventListener('mouseenter', () => hi(li.dataset.k, true));
      li.addEventListener('mouseleave', () => hi(li.dataset.k, false));
    });
    if (fit && rows.length && !S.pt) map.fitBounds(L.featureGroup(rows.map(x => layer[x.w.k].g)).getBounds(), { padding: [30, 30], maxZoom: 16 });
  }

  function hi(k, on) {
    const l = layer[k];
    if (!l) return;
    l.g.setStyle(on || k === S.sel ? { weight: 8, color: css('--ink') } : { weight: 4, color: l.col });
    if (on) l.g.bringToFront();
  }
  function pick(k, fromMap) {
    const prev = S.sel; S.sel = k;
    if (prev) hi(prev, false);
    hi(k, true);
    const w = all.find(x => x.k === k);
    if (!fromMap) map.fitBounds(layer[k].g.getBounds(), { padding: [60, 60], maxZoom: 17 });
    else L.popup().setLatLng(layer[k].g.getBounds().getCenter())
      .setContent(`<b>${esc(w.t.length > 90 ? w.t.slice(0, 90) + '…' : w.t)}</b><br>${money(w.p, { short: true })}. ${esc(state(w)[1])}<br><a href="#/work/${encodeURIComponent(k)}">Open this work</a>`).openOn(map);
    $('#list').querySelectorAll('li.on').forEach(li => li.classList.remove('on'));
    const li = $(`#list li[data-k="${CSS.escape(k)}"]`);
    if (li) { li.classList.add('on'); if (fromMap) li.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); }
  }

  function setPoint(latlng, why) {
    S.pt = [latlng.lat, latlng.lng]; S.shown = PAGE; S.sort = 'near'; $('#sort').value = 'near';
    pin?.remove(); circle?.remove();
    pin = L.circleMarker(latlng, { radius: 8, color: '#fff', weight: 3, fillColor: css('--ink'), fillOpacity: 1 }).addTo(map);
    circle = L.circle(latlng, { radius: S.r, color: css('--ink'), weight: 1.5, dashArray: '6 6', fillColor: css('--ink'), fillOpacity: .06, interactive: false }).addTo(map);
    map.fitBounds(circle.getBounds(), { padding: [20, 20] });
    S.why = why;
    radiusBar();
    draw();
  }
  function radiusBar() {
    const box = $('#radius');
    box.hidden = !S.pt;
    if (!S.pt) return;
    const n = current().length;
    box.innerHTML = `<b>${n} work${n === 1 ? '' : 's'}</b> within
      ${RADII.map(([m, t]) => `<button type="button" data-r="${m}" aria-pressed="${m === S.r}">${t}</button>`).join('')}
      of ${S.why} <button type="button" class="x" aria-label="Clear the spot">×</button>`;
    box.querySelectorAll('[data-r]').forEach(b => b.onclick = () => {
      S.r = +b.dataset.r; circle.setRadius(S.r); map.fitBounds(circle.getBounds(), { padding: [20, 20] }); radiusBar(); draw();
    });
    box.querySelector('.x').onclick = () => { S.pt = null; S.sort = 'paid'; pin?.remove(); circle?.remove(); radiusBar(); draw(); map.fitBounds(bounds, { padding: [20, 20] }); };
  }

  map.on('click', e => setPoint(e.latlng, 'this spot'));
  $('#near').onclick = () => {
    if (!navigator.geolocation) { $('#say').textContent = 'This browser cannot share a location. Tap the map to pick a spot.'; return; }
    $('#say').textContent = 'Finding your location…';
    navigator.geolocation.getCurrentPosition(
      pos => { $('#say').textContent = ''; setPoint({ lat: pos.coords.latitude, lng: pos.coords.longitude }, 'your location'); },
      () => { $('#say').textContent = 'Location not shared. Tap the map to pick a spot instead.'; },
      { enableHighAccuracy: true, timeout: 10000 });
  };
  let t;
  $('#q').addEventListener('input', e => { clearTimeout(t); t = setTimeout(() => { S.q = e.target.value.trim(); S.shown = PAGE; draw({ fit: true }); radiusBar(); }, 200); });
  $('#sort').addEventListener('change', e => { S.sort = e.target.value; draw(); });
  $('#list').addEventListener('click', e => {
    const li = e.target.closest('li[data-k]');
    // On a wide screen the first click shows the work on the map; the title link still opens it.
    if (li && !e.target.closest('.mw-title') && matchMedia('(min-width:960px)').matches) { e.preventDefault(); pick(li.dataset.k, false); }
  });
  draw();
  setTimeout(() => map.invalidateSize(), 50);
}
