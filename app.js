// Bengaluru Road Histories — a map-first civic record.
//
// The map is the page. You find a road three ways: tap its line, search for
// it, or ask the page where you are. You then read one sheet about it. The
// sheet replaces the results; it never stacks on top of another summary.
//
// Inside a road: one sentence, then a timeline, oldest first. The evidence
// for an event - payments, segments, documents - lives inside that event and
// stays closed until asked for. How the road was identified sits at the foot,
// because it is a question about the record, not about the road.
//
// Scope: the pilot set of BBMP road history sheets.

let ROADS = [], DOCS = {}, MONEY = {}, LEGEND = {}, CONTRACTS = {}, META = {};
let map, groups = {}, lines = {}, casings = {}, home;
let sel = null, savedView = null;
let query = '', onlyRepeat = false, onlyLiable = false, showAll = false;
let here = null, located = false, nearby = [], hereMark = null, hereRing = null;

const $ = id => document.getElementById(id);
const esc = s => String(s == null ? '' : s)
  .replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

// Indian money reads in crore and lakh.
function money(v) {
  if (v == null || v === '') return null;
  v = Number(v);
  if (v >= 1e7) return '₹' + (v / 1e7).toFixed(2) + ' cr';
  if (v >= 1e5) return '₹' + (v / 1e5).toFixed(2) + ' lakh';
  return '₹' + v.toLocaleString('en-IN');
}

const MON = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const FULLMON = ['January','February','March','April','May','June','July',
  'August','September','October','November','December'];
function niceDate(d) {
  if (!d) return '—';
  const p = String(d).slice(0, 10).split('-');
  return p.length === 3 ? (+p[2]) + ' ' + MON[+p[1] - 1] + ' ' + p[0] : d;
}
const yr = d => d ? String(d).slice(0, 4) : '';
const monthYear = d => d
  ? FULLMON[+String(d).slice(5, 7) - 1] + ' ' + yr(d) : '';

const months = (a, b) =>
  Math.round((new Date(b) - new Date(a)) / (1000 * 60 * 60 * 24 * 30.44));

// Two readings of the same gap. The lead sentence compares the whole set;
// the timeline marks the step from one entry to the next.
function spanWords(a, b) {
  const m = months(a, b);
  if (m < 1) return 'within a month of each other';
  if (m === 1) return 'a month apart';
  if (m < 24) return m + ' months apart';
  return (m / 12).toFixed(1) + ' years apart';
}
function gapWords(a, b) {
  const m = months(a, b);
  if (m < 1) return 'within the month';
  if (m === 1) return 'a month later';
  if (m < 24) return m + ' months later';
  return (m / 12).toFixed(1) + ' years later';
}

const dist = m => m < 950 ? Math.round(m / 5) * 5 + ' m'
  : (m / 1000).toFixed(1) + ' km';

// Field-marking colours, read from the stylesheet so the map can never
// drift from the tokens.
const tok = n => getComputedStyle(document.documentElement)
  .getPropertyValue(n).trim();
let C_ROAD, C_REPEAT, C_SELECT, C_WASH, C_LIABLE, C_GRAY;

Promise.all([
  fetch('data/roads.json').then(r => r.json()),
  fetch('data/documents.json').then(r => r.json()),
  fetch('data/contracts.json').then(r => r.json()).catch(() => ({ contracts: {} }))
]).then(([r, d, c]) => {
  ROADS = r.roads; META = r; DOCS = d.documents; MONEY = d.money;
  LEGEND = d.slot_legend; CONTRACTS = c.contracts || {};
  init();
}).catch(e => {
  $('hint').innerHTML = '<b>Could not load the record.</b> ' + esc(e.message);
});

// ---------------------------------------------------------------- setup

function init() {
  C_ROAD = tok('--road'); C_REPEAT = tok('--repeat'); C_SELECT = tok('--select');
  C_WASH = tok('--select-wash'); C_LIABLE = tok('--liable'); C_GRAY = tok('--gray-2');

  map = L.map('map', { zoomControl: true, attributionControl: true,
    zoomSnap: .5, preferCanvas: true });
  map.attributionControl.setPrefix('');
  // The stylesheet desaturates and warms these tiles to survey paper, so
  // the basemap never competes with a field marking.
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
  }).addTo(map);

  const all = [];
  ROADS.forEach(r => {
    const g = L.layerGroup().addTo(map);
    const pts = r.geometry.map(s => [[s.a[1], s.a[0]], [s.b[1], s.b[0]]]);
    // Two lines per segment. The outer casing carries the state that is
    // about the contract - still liable, or chosen - and the inner line
    // carries the state that is about the road itself. Every casing of a
    // road is drawn before any of its lines, or a later segment's casing
    // would paint over an earlier segment's line where they meet.
    casings[r.road_id] = pts.map(p =>
      L.polyline(p, { interactive: false, lineCap: 'butt' }).addTo(g));
    lines[r.road_id] = pts.map(p =>
      L.polyline(p, { lineCap: 'butt' })
        .bindTooltip('<b>' + esc(r.name) + '</b> \u00b7 ' + r.summary.n_works
          + (r.summary.n_works > 1 ? ' works' : ' work'), { sticky: true })
        .on('click', () => openRoad(r.road_id))
        .addTo(g));
    pts.forEach(p => { all.push(p[0], p[1]); });
    groups[r.road_id] = g;
  });

  home = L.latLngBounds(all);
  const fit = () => { map.invalidateSize(false); map.fitBounds(home, pad()); };
  fit(); requestAnimationFrame(fit);
  window.addEventListener('resize', () => map.invalidateSize(false));
  paint();

  $('q').oninput = e => { query = e.target.value.trim(); apply(); };
  $('fRepeat').onclick = e => toggle(e.currentTarget, 'repeat');
  $('fLiable').onclick = e => toggle(e.currentTarget, 'liable');
  $('fAll').onclick = e => toggle(e.currentTarget, 'all');
  $('locate').onclick = locate;
  $('grab').onclick = () => $('sheet').classList.toggle('tall');
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && sel) backToMap();
  });

  apply();
}

// Leave room for whichever panel is open, so a fitted road is never hidden
// under one. Both sides are shrunk together if they would not leave the map
// at least 80px to draw in: Leaflet silently declines to fit bounds whose
// padding exceeds the map's own size, and the view then does not move at all.
function pad() {
  const sz = map.getSize();
  const share = (a, b, total) => {
    if (a + b <= total - 80) return [Math.round(a), Math.round(b)];
    const k = Math.max(0, total - 80) / (a + b);
    return [Math.max(8, Math.round(a * k)), Math.max(8, Math.round(b * k))];
  };
  // Decide by the map's own width, not the window's: during a resize the two
  // disagree, and that is exactly when this goes wrong.
  if (sz.x <= 880) {
    const v = share(($('bar').offsetHeight || 150) + 12,
      sel ? ($('sheet').offsetHeight || sz.y * .64) + 12 : 16, sz.y);
    return { paddingTopLeft: [16, v[0]], paddingBottomRight: [16, v[1]] };
  }
  const h = share(($('bar').offsetWidth || 376) + 28,
    sel ? ($('sheet').offsetWidth || 460) + 28 : 16, sz.x);
  return { paddingTopLeft: [h[0], 32], paddingBottomRight: [h[1], 32] };
}

function toggle(btn, which) {
  const on = btn.getAttribute('aria-pressed') !== 'true';
  btn.setAttribute('aria-pressed', on);
  if (which === 'repeat') onlyRepeat = on;
  if (which === 'liable') onlyLiable = on;
  if (which === 'all') showAll = on;
  apply();
}

// ---------------------------------------------------------------- the map

// Colour states, in order of precedence. Everything is flat: a line, a
// casing, no glow and no shadow.
function paint() {
  ROADS.forEach(r => {
    const rep = r.summary.n_works > 1;
    const liable = r.summary.dlp_status === 'ACTIVE';
    const chosen = sel === r.road_id;
    let line, cas;

    if (chosen) {
      line = { color: C_SELECT, weight: 6, opacity: 1 };
      // A chosen road that is still under liability keeps the green casing,
      // because that fact outranks the fact that you tapped it.
      cas = { color: liable ? C_LIABLE : C_WASH, weight: 15, opacity: 1 };
    } else if (sel) {
      // One road is being read. Every other road steps back to concrete.
      line = { color: C_GRAY, weight: 2, opacity: .5 };
      cas = { opacity: 0 };
    } else {
      line = { color: rep ? C_REPEAT : C_ROAD, weight: rep ? 5 : 3, opacity: 1 };
      cas = liable ? { color: C_LIABLE, weight: (rep ? 5 : 3) + 8, opacity: 1 }
                   : { opacity: 0 };
    }
    (lines[r.road_id] || []).forEach(l => l.setStyle(line));
    (casings[r.road_id] || []).forEach(c => c.setStyle(cas));
    if (chosen) {
      (casings[r.road_id] || []).forEach(c => c.bringToFront());
      (lines[r.road_id] || []).forEach(l => l.bringToFront());
    }
  });
}

// ---------------------------------------------------------------- finding

function passes(r) {
  if (onlyRepeat && r.summary.n_works < 2) return false;
  if (onlyLiable && r.summary.dlp_status !== 'ACTIVE') return false;
  if (!query) return true;
  const q = query.toLowerCase();
  return [r.road_id, r.name, r.ward_name, r.zone, 'ward ' + r.ward_no]
    .concat(r.summary.contractors, r.summary.work_types,
      r.works.map(w => w.job_number),
      r.works.flatMap(w => w.segments_here.map(s => s.frm + ' ' + s.to)))
    .join(' ').toLowerCase().includes(q);
}

// apply() is the one place that decides what is on the map and what, if
// anything, is listed. Nothing is listed unless it was asked for.
function apply() {
  const vis = ROADS.filter(passes);
  const ids = new Set(vis.map(r => r.road_id));
  ROADS.forEach(r => {
    const on = ids.has(r.road_id);
    if (on && !map.hasLayer(groups[r.road_id])) groups[r.road_id].addTo(map);
    if (!on && map.hasLayer(groups[r.road_id])) map.removeLayer(groups[r.road_id]);
  });
  paint();
  renderHint(vis);
  renderResults(vis);
}

function renderHint(vis) {
  const c = META.counts || {};
  if (query || onlyRepeat || onlyLiable || showAll || located) {
    $('hint').innerHTML = '<b>' + vis.length + '</b> of ' + c.roads
      + ' roads shown';
    return;
  }
  // Two lengths of the same fact. A phone gets the short one; there is no
  // room on a phone for a paragraph above the map.
  $('hint').innerHTML =
    '<span class="wide"><b>' + c.roads + ' roads</b> carrying ' + c.works
    + ' public works in ' + esc(META.scope || 'the pilot wards') + '. '
    + c.roads_with_more_than_one_work + ' have been worked on more than once.'
    + '<br>Tap a road on the map, search, or use your location.</span>'
    + '<span class="narrow"><b>' + c.roads + ' roads</b>, ' + c.works
    + ' public works. Tap one, or search.</span>';
}

function renderResults(vis) {
  const box = $('results');
  const asked = query || onlyRepeat || onlyLiable || showAll || located;
  if (!asked || sel) { box.hidden = true; box.innerHTML = ''; return; }

  let head, list;
  if (query) {
    head = headBlock('Matching “' + esc(query) + '”',
      vis.length + (vis.length === 1 ? ' road' : ' roads'), false, vis.length > 0);
    list = vis.slice().sort(byWeight);
  } else if (located && !onlyRepeat && !onlyLiable && !showAll) {
    const near = nearby.filter(n => ids_has(vis, n.r));
    head = nearHead(near);
    list = near.map(n => n.r);
  } else {
    head = headBlock(showAll && !onlyRepeat && !onlyLiable ? 'All roads'
        : filterWords(),
      vis.length + (vis.length === 1 ? ' road' : ' roads'), false, vis.length > 0);
    list = vis.slice().sort(byWeight);
  }

  box.hidden = false;
  box.innerHTML = head + (list.length
    ? list.map(r => hit(r)).join('')
    : '<div class="nothing">' + nothingWords() + '</div>');
  box.scrollTop = 0;
  box.querySelectorAll('.hit').forEach(el =>
    el.onclick = () => openRoad(el.dataset.r));

  // Moving the map is the reader's decision, not a side effect of typing.
  // So offer it as one action rather than re-fitting on every keystroke.
  const fitBtn = box.querySelector('.fitbtn');
  if (fitBtn) fitBtn.onclick = () => {
    const pts = list.flatMap(r => r.geometry
      .flatMap(g => [[g.a[1], g.a[0]], [g.b[1], g.b[0]]]));
    if (!pts.length) return;
    map.stop();
    map.fitBounds(L.latLngBounds(pts), Object.assign({ maxZoom: 17 }, pad()));
  };
}

const ids_has = (vis, r) => vis.indexOf(r) !== -1;
const byWeight = (a, b) => b.summary.n_works - a.summary.n_works
  || b.length_m - a.length_m;

function headBlock(label, note, warn, fit) {
  return '<div class="res-head"><span class="label">' + label + '</span>'
    + (fit ? '<button class="fitbtn" type="button">Zoom to these</button>' : '')
    + '<div class="note' + (warn ? ' warn' : '') + '">' + note + '</div></div>';
}

function filterWords() {
  if (onlyRepeat && onlyLiable) return 'Worked twice, contractor still liable';
  if (onlyRepeat) return 'Worked on more than once';
  if (onlyLiable) return 'Contractor still liable';
  return 'All roads';
}

function hit(r) {
  const s = r.summary;
  const years = s.first_work_date
    ? yr(s.first_work_date) + (yr(s.last_work_date) !== yr(s.first_work_date)
        ? '–' + yr(s.last_work_date) : '') : '';
  const n = nearby.find(x => x.r === r);
  return '<button class="hit" type="button" data-r="' + esc(r.road_id) + '">'
    + '<div class="hit-top"><span class="hit-nm">' + esc(r.name) + '</span>'
    + (n ? '<span class="hit-dist">' + dist(n.d) + '</span>' : '') + '</div>'
    + '<div class="hit-sub">' + esc(r.ward_name || '') + ' · Ward '
    + esc(r.ward_no || '?') + ' · ' + Math.round(r.length_m) + ' m</div>'
    + '<div class="hit-tags">'
    + '<span' + (s.n_works > 1 ? ' class="many"' : '') + '>' + s.n_works
    + (s.n_works > 1 ? ' works' : ' work') + '</span>'
    + (years ? '<span>' + years + '</span>' : '')
    + (s.dlp_status === 'ACTIVE' ? '<span class="live">Still liable</span>' : '')
    + (r.geometry.length ? '' : '<span class="off">Not on the map</span>')
    + '</div></button>';
}

// An empty result is a finding, not a dead end. Say what it means.
function nothingWords() {
  if (onlyLiable) {
    const last = ROADS.flatMap(r => r.works.map(w => w.dlp_to))
      .filter(Boolean).sort().pop();
    return '<b>No road here still has a contractor answerable for defects.</b>'
      + (last ? ' The last defect liability period ended on ' + niceDate(last)
        + '. Every repair since then has been paid for again.' : '');
  }
  if (onlyRepeat) return '<b>No road in this view has been worked on more than once.</b>';
  if (query) return 'Nothing matches <b>“' + esc(query) + '”</b>. '
    + 'Try a ward name, a contractor, or a job number such as 150-21-000015.';
  return 'No roads to show.';
}

// ---------------------------------------------------------------- location

function locate() {
  const b = $('locate');
  if (!navigator.geolocation) {
    b.textContent = 'Location unavailable';
    $('results').hidden = false;
    $('results').innerHTML = headBlock('Location',
      'This browser will not share a location. Search for a road instead.', true);
    return;
  }
  b.dataset.state = 'busy'; b.textContent = 'Finding you…';
  navigator.geolocation.getCurrentPosition(pos => {
    b.dataset.state = 'on'; b.textContent = 'Near me';
    here = { lat: pos.coords.latitude, lng: pos.coords.longitude,
             acc: pos.coords.accuracy };
    located = true;
    markHere();
    nearby = ROADS.map(r => ({ r, d: roadDistance(r, here) }))
      .filter(x => x.d < 2000).sort((a, b2) => a.d - b2.d).slice(0, 12);
    if (nearby.length) {
      map.fitBounds(L.latLngBounds(
        [[here.lat, here.lng]].concat(nearby.slice(0, 4).flatMap(n =>
          n.r.geometry.flatMap(s => [[s.a[1], s.a[0]], [s.b[1], s.b[0]]])))), pad());
    } else {
      map.setView([here.lat, here.lng], 15);
    }
    apply();
  }, err => {
    b.dataset.state = ''; b.textContent = 'Use my location';
    $('results').hidden = false;
    $('results').innerHTML = headBlock('Location',
      err.code === 1 ? 'You did not allow location. Search for a road instead.'
        : 'Your location could not be read. Search for a road instead.', true);
  }, { enableHighAccuracy: true, timeout: 12000, maximumAge: 60000 });
}

function markHere() {
  if (hereMark) { map.removeLayer(hereMark); map.removeLayer(hereRing); }
  // The accuracy circle is drawn because the claim being made depends on it.
  hereRing = L.circle([here.lat, here.lng], { radius: here.acc, interactive: false,
    color: tok('--ink'), weight: 1, opacity: .35, fill: true,
    fillColor: tok('--ink'), fillOpacity: .06 }).addTo(map);
  hereMark = L.circleMarker([here.lat, here.lng], { radius: 5, interactive: false,
    color: tok('--ink'), weight: 2, fill: true, fillColor: tok('--paper'),
    fillOpacity: 1 }).addTo(map);
}

// The heading must not overclaim. "You are on this road" is only said when
// the fix is tight and the road is under the reader's feet.
function nearHead(near) {
  const acc = Math.round(here.acc);
  if (!near.length) return headBlock('Roads near you',
    'No recorded road within 2 km of you. This pilot covers '
    + esc(META.scope || 'part of the city') + '.');
  if (here.acc <= 25 && near[0].d <= 20)
    return headBlock('You are on ' + esc(near[0].r.name),
      'Your location is good to about ±' + acc + ' m, and this road runs '
      + 'under it. Other roads near you follow.');
  return headBlock('Roads near you',
    'Your location is good to about ±' + acc + ' m'
    + (acc > 60 ? ', which is a neighbourhood rather than a road. '
        + 'These are the nearest recorded roads.'
      : '. These are the nearest recorded roads, nearest first.'));
}

// Metres from a point to a road, taken as the nearest of its segments.
// Local flat-earth projection: at this latitude the error is far below the
// accuracy of the fix being compared against.
function roadDistance(r, p) {
  const kx = 111320 * Math.cos(p.lat * Math.PI / 180), ky = 110540;
  const px = p.lng * kx, py = p.lat * ky;
  let best = Infinity;
  r.geometry.forEach(s => {
    const ax = s.a[0] * kx, ay = s.a[1] * ky;
    const bx = s.b[0] * kx, by = s.b[1] * ky;
    const dx = bx - ax, dy = by - ay, L2 = dx * dx + dy * dy;
    let t = L2 ? ((px - ax) * dx + (py - ay) * dy) / L2 : 0;
    t = Math.max(0, Math.min(1, t));
    const ex = ax + t * dx - px, ey = ay + t * dy - py;
    best = Math.min(best, Math.sqrt(ex * ex + ey * ey));
  });
  return best;
}

// ---------------------------------------------------------------- the sheet

const boundsOf = r => r.geometry.length
  ? L.latLngBounds(r.geometry.flatMap(s => [[s.a[1], s.a[0]], [s.b[1], s.b[0]]]))
  : null;

function openRoad(id) {
  const r = ROADS.find(x => x.road_id === id);
  if (!r) return;
  // Remember where the reader was, so Back to map returns them there and not
  // to the whole city.
  if (!sel) savedView = { center: map.getCenter(), zoom: map.getZoom() };
  sel = id;
  $('results').hidden = true;
  const sheet = $('sheet');
  sheet.hidden = false;
  sheet.classList.remove('tall');
  const scroll = $('sheetScroll');
  scroll.innerHTML = roadView(r);
  scroll.scrollTop = 0;
  scroll.querySelector('.back').onclick = backToMap;
  scroll.querySelectorAll('.jump').forEach(j => j.onclick = () => {
    const g = r.geometry[+j.dataset.i];
    map.stop();
    map.fitBounds(L.latLngBounds([[g.a[1], g.a[0]], [g.b[1], g.b[0]]]),
      Object.assign({ maxZoom: 18 }, pad()));
  });
  paint();
  // A few roads have no coordinate that passed its length check, so there is
  // nothing to fit to. Leave the map where it was rather than throwing.
  const b = boundsOf(r);
  if (b) {
    // Cancel any pan still running, or Leaflet ignores this one and the reader
    // is left looking at the whole city with a road sheet open beside it.
    map.stop();
    map.fitBounds(b, Object.assign({ maxZoom: 18 }, pad()));
  }
}

function backToMap() {
  sel = null;
  $('sheet').hidden = true;
  paint();
  apply();
  map.stop();
  if (savedView) map.setView(savedView.center, savedView.zoom);
  savedView = null;
}

// --- the one sentence, written only from what the record states
function lead(r) {
  const w = r.works, dated = w.filter(x => x.work_order_date);
  if (w.length === 1)
    return { one: 'One public work'
      + (dated.length ? ', ' + monthYear(dated[0].work_order_date) : '') + '.',
      more: [] };
  const one = dated.length >= 2
    ? w.length + ' public works, '
      + spanWords(dated[0].work_order_date,
          dated[dated.length - 1].work_order_date) + '.'
    : w.length + ' public works here.';

  const more = [];
  // A road opened again while the previous contractor was still liable for
  // defects on it.
  outer:
  for (const later of dated) {
    for (const earlier of dated) {
      if (earlier === later || !earlier.dlp_from || !earlier.dlp_to) continue;
      const d = later.work_order_date;
      if (d > earlier.dlp_from && d <= earlier.dlp_to) {
        more.push('The <b>' + yr(d) + '</b> work began while the '
          + yr(earlier.work_order_date) + ' contractor was still liable for '
          + 'defects here.');
        break outer;
      }
    }
  }
  if (new Set(w.map(x => x.contractor).filter(Boolean)).size === 1)
    more.push('All of it by the same contractor.');
  return { one, more };
}

// Some stretches carry no name at all: the sheet printed none, and the only
// landmarks beside them say "st" and "end". Rather than leave several roads
// all titled the same, say what the longest segment on it runs between.
function betweenWords(r) {
  if (r.name_method !== 'none') return '';
  // Most of these sheets write "st" and "end" in the landmark columns, which
  // locates nothing. Only a pair that names two real places is worth showing.
  const vague = /^(st|start|starting|begin(ning)?|end(ing)?|dead ?end|road ?dead ?end|end of (the )?road|road end|point|nil|na|n\/a|none|-+|ch ?0+)$/i;
  const real = v => (v || '').trim() && !vague.test((v || '').trim());
  const segs = r.works.flatMap(w => w.segments_here || [])
    .filter(x => real(x.frm) && real(x.to))
    .sort((a, b) => b.len - a.len);
  return segs.length
    ? '<br>Runs from ' + esc(segs[0].frm.trim()) + ' to ' + esc(segs[0].to.trim())
      + '.' : '';
}

function roadView(r) {
  const s = r.summary, L2 = lead(r);
  const years = s.first_work_date
    ? yr(s.first_work_date) + (yr(s.last_work_date) !== yr(s.first_work_date)
        ? '–' + yr(s.last_work_date) : '') : '—';

  return '<button class="back" type="button">'
    + '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"'
    + ' stroke-linecap="round" stroke-linejoin="round"><path d="M15 5l-7 7 7 7"/></svg>'
    + 'Back to map</button>'

    + '<div class="rhead"><h2>' + esc(r.name) + '</h2>'
    + '<div class="where">Ward ' + esc(r.ward_no || '?') + ' · '
    + esc(r.ward_name || '') + ' · ' + esc(r.zone || '') + ' zone'
    + betweenWords(r) + '</div>'
    + '<p class="lead">' + esc(L2.one) + '</p>'
    + (L2.more.length ? '<div class="lead-more">' + L2.more.join(' ') + '</div>' : '')
    + '</div>'

    + '<div class="facts">'
    + '<div><b>' + Math.round(r.length_m) + '</b><span>metres</span></div>'
    + '<div><b>' + r.n_segments + '</b><span>segment'
      + (r.n_segments === 1 ? '' : 's') + '</span></div>'
    + '<div><b>' + years + '</b><span>span</span></div>'
    + '<div><b>' + (s.contractors.length || '—') + '</b><span>contractor'
      + (s.contractors.length === 1 ? '' : 's') + '</span></div>'
    + '</div>'

    + (r.geometry.length ? '' : '<div class="tl"><div class="warnnote">'
        + 'This road is not drawn on the map. BBMP recorded '
        + r.n_segments + ' segment' + (r.n_segments === 1 ? '' : 's')
        + ' here, but none of the coordinates agreed with the length printed '
        + 'beside them, so none is trustworthy enough to draw.</div></div>')
    + timeline(r)
    + '<div class="foot">' + identity(r) + sources() + '</div>';
}

// --- what happened here, in order, with its evidence folded inside
function timeline(r) {
  const today = new Date().toISOString().slice(0, 10);
  let h = '<div class="tl"><span class="label">'
    + (r.works.length > 1 ? 'Everything done here, oldest first'
                          : 'The work done here') + '</span>';

  r.works.forEach((w, i) => {
    const c = CONTRACTS[w.job_number] || {}, m = MONEY[w.job_number] || {};
    const live = w.dlp_status === 'ACTIVE';

    if (i > 0 && w.work_order_date && r.works[i - 1].work_order_date)
      h += '<div class="gap">' + gapWords(r.works[i - 1].work_order_date,
        w.work_order_date) + '</div>';

    h += '<article class="ev">'
      + '<div class="ev-date">' + niceDate(w.work_order_date) + '</div>'
      + '<h3 class="ev-what">' + esc((w.work_types || []).join(', ')
          || w.work_name || 'Work') + '</h3>'
      + '<div class="ev-who">Contractor <b>'
          + esc(w.contractor || 'not stated on the sheet') + '</b></div>'
      + '<div class="money">'
      + '<div>Sanctioned<b>' + (money(w.sanctioned) || '—') + '</b></div>'
      + (c.contract_value ? '<div>Agreed<b>' + money(c.contract_value) + '</b>'
          + (c.discount_pct != null
              ? '<span class="cut">' + c.discount_pct + '% below</span>' : '')
          + '</div>' : '')
      + (m.net_paid ? '<div>Paid<b>' + money(m.net_paid) + '</b>'
          + '<span class="cut">net, over ' + m.n_bills + ' bill'
          + (m.n_bills > 1 ? 's' : '') + '</span></div>' : '')
      + '</div>'
      // The summary row is where most readers stop. If the figures in it come
      // from records that contradict each other, that has to be said here,
      // not only inside a section they may never open.
      + (c.disagreement
          ? '<div class="clashline">These figures come from BBMP records that '
            + 'do not agree with each other. See Payments below.</div>' : '')
      + liability(w, live, today)
      + payments(w, c, m) + segments(r, w) + documents(w)
      + '</article>';
  });
  return h + '</div>';
}

// The one fact that says whether anyone can still be made to repair this
// stretch. It is the only place acid green appears.
function liability(w, live, today) {
  if (!w.dlp_to) return '<div class="liab"><div class="state">Liability</div>'
    + '<div class="cap">The sheet did not state a defect liability period for '
    + 'this work.</div></div>';
  const from = w.dlp_from || w.work_order_date;
  let pct = 100;
  if (live && from) {
    const a = new Date(from), b = new Date(w.dlp_to), now = new Date(today);
    pct = Math.max(2, Math.min(100, Math.round(100 * (now - a) / (b - a))));
  }
  const months = Math.round(
    (new Date(w.dlp_to) - new Date(today)) / (1000 * 60 * 60 * 24 * 30.44));
  return '<div class="liab' + (live ? ' live' : '') + '">'
    + '<div class="state">' + (live ? 'Contractor still liable' : 'Liability ended')
    + '</div>'
    + '<div class="track"><i style="width:' + pct + '%"></i></div>'
    + '<div class="cap">' + (live
      ? 'Defects on this stretch must be put right at the contractor’s cost '
        + 'until <b>' + niceDate(w.dlp_to) + '</b>, another ' + months
        + (months === 1 ? ' month' : ' months') + '.'
      : 'The contractor stopped being answerable on <b>' + niceDate(w.dlp_to)
        + '</b>. Repairs after that date are paid for again by the city.')
    + '</div></div>';
}

// BBMP's records sometimes contradict each other on the same work. We show
// every figure with the document it is printed on and decide nothing. A
// number we picked is a number BBMP can deny; a number on their own letterhead
// is one they have to answer.
function clash(c) {
  const d = c.disagreement;
  if (!d) return '';
  const rows = d.figures.map(f =>
    '<tr><td>' + esc(f.label) + '</td><td>' + money(f.value)
    + (f.url
        ? ' <a class="dl" href="' + esc(f.url) + '" target="_blank" rel="noopener">'
          + esc(f.source) + '</a>'
        : ' <span class="dl">' + esc(f.source) + '</span>')
    + '</td></tr>').join('');
  return '<div class="clash">'
    + '<div class="ch">BBMP\u2019s own records disagree</div>'
    + '<table class="kv">' + rows + '</table>'
    + '<div class="note">' + esc(d.note)
    + ' We have not decided which is right. Each figure is shown with the '
    + 'document it is printed on.</div></div>';
}

// --- evidence, inside the event it belongs to
function payments(w, c, m) {
  const rows = [
    ['Job number', esc(w.job_number)],
    ['Work order', esc(w.work_order_no || '—')],
    ['Sanctioned', money(w.sanctioned) || '—'],
    c.contract_value ? ['Agreed', money(c.contract_value)
      + (c.discount_pct != null ? ' (' + c.discount_pct + '% below sanction)' : '')] : null,
    c.agreement_date ? ['Agreement dated', niceDate(c.agreement_date)] : null,
    m.gross_paid ? ['Paid', money(m.gross_paid) + ' gross, ' + money(m.net_paid)
      + ' net, over ' + m.n_bills + ' bill' + (m.n_bills > 1 ? 's' : '')] : null,
    m.last_bill ? ['Last bill', niceDate(m.last_bill)] : null,
    c.payment_flag ? ['Flag', '<span class="flagtxt">' + esc(c.payment_flag)
      + '</span>'] : null
  ].filter(Boolean);
  return disclose('Payments', money(m.net_paid) || money(w.sanctioned) || '',
    clash(c)
    + '<table class="kv">' + rows.map(x =>
      '<tr><td>' + x[0] + '</td><td>' + x[1] + '</td></tr>').join('') + '</table>'
    + '<div class="warnnote">These figures are for the whole work. A work can '
    + 'cover several roads, so this is not this road’s spend alone.'
    + (c.contract_value ? ' The agreed figure was read from a scanned agreement '
        + 'and checked against the sanctioned amount — not audited.' : '')
    + '</div>');
}

function segments(r, w) {
  const here2 = w.segments_here || [];
  if (!here2.length) return '';
  const idx = {};
  r.geometry.forEach((g, i) => { if (g.job === w.job_number) idx[g.n] = i; });
  const body = here2.map(sg =>
    '<div class="sg"><b>' + sg.len + ' m</b> · ' + esc(sg.frm || '?')
    + ' → ' + esc(sg.to || '?')
    + (sg.work ? ' <i>(' + esc(sg.work) + ')</i>' : '')
    + (sg.length_check === false ? ' <span class="flagtxt">length does not check'
        + '</span>' : '') + '</div>').join('')
    + Object.keys(idx).map(n => '<span class="jump" data-i="' + idx[n]
        + '">Zoom to segment ' + n + '</span>').join('')
    + '<div class="note">A straight line between the start and end point BBMP '
    + 'recorded. A curved road draws as a chord. Every coordinate was checked '
    + 'against the length printed beside it.</div>';
  return disclose('Segments on this road', here2.length, body);
}

function documents(w) {
  const d = (DOCS[w.job_number] || []).filter(x => !x.looks_empty);
  if (!d.length) return '';
  const by = {};
  d.forEach(x => { (by[x.type] = by[x.type] || []).push(x); });
  const body = Object.keys(by).sort().map(t => {
    const why = (Object.values(LEGEND).find(x => x.type === t) || {}).what_it_is || '';
    return '<div class="dgroup"><div class="dt">' + esc(t) + '</div>'
      + (why ? '<div class="dw">' + esc(why) + '</div>' : '')
      + by[t].map(x => '<a class="dl" href="' + esc(x.url) + '" target="_blank"'
          + ' rel="noopener">' + esc(x.filename) + '</a>').join('') + '</div>';
  }).join('')
    + '<div class="note">Published by BBMP. Contractor PAN, GST and licence '
    + 'documents are deliberately excluded.</div>';
  return disclose('Documents', d.length, body);
}

// --- about the record, not about the road
function identity(r) {
  const words = {
    bbmp_street_id: 'Read twice on the sheet — in Segment_No and in the '
      + 'contractor section — and the two agreed.',
    bbmp_street_id_unconfirmed: 'Read once only, so it was not cross-checked.',
    conflicting_street_ids: 'Two works name this stretch differently.',
    geometry: 'No sheet names this stretch. It was grouped by position: same '
      + 'direction, close alongside, and joining end to end.'
  }[r.identity.method] || r.identity.method;
  const names = {
    sheet_street_name: 'the Street Name printed on the sheet',
    most_common_landmark: 'the landmark named most often along it',
    sheet_landmark: 'the significant landmark on the sheet',
    none: 'no name available'
  }[r.name_method] || r.name_method;
  return disclose('How this road was matched', r.identity.confidence,
    '<table class="kv">'
    + '<tr><td>Road id</td><td>' + esc(r.road_id) + '</td></tr>'
    + '<tr><td>Method</td><td>' + esc(r.identity.method) + '</td></tr>'
    + '<tr><td>Confidence</td><td>' + esc(r.identity.confidence) + '</td></tr>'
    + '<tr><td>Named from</td><td>' + esc(names) + '</td></tr>'
    + (r.identity.note ? '<tr><td>Note</td><td>' + esc(r.identity.note)
        + '</td></tr>' : '')
    + '</table><div class="note">' + esc(words) + ' A model was never asked how '
    + 'confident it was.</div>');
}

function sources() {
  return disclose('Where this comes from', '',
    '<div class="note">Road history sheets published by BBMP, the bill payment '
    + 'register, and the scanned agreements attached to each work. '
    + esc(META.scope || '') + '. Built '
    + niceDate(String(META.generated || '').slice(0, 10)) + '. A work with no '
    + 'tender shown is not evidence that no tender existed — the two systems '
    + 'mostly do not print each other’s keys.</div>');
}

function disclose(title, count, body) {
  return '<details><summary>' + esc(title)
    + (count !== '' && count != null ? '<span class="n">' + esc(count) + '</span>' : '')
    + '</summary><div class="dbody">' + body + '</div></details>';
}
