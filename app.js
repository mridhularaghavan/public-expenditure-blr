// Road-centric map. The object a citizen explores is a ROAD, not a work order.
//
// Each line is one road: every segment BBMP recorded on it, from every work.
// Clicking gives the road's whole history, oldest first.
//
// Scope: the 19-work Govindarajanagar pilot set. Every road id was read from
// a Road History sheet and cross-checked; every coordinate was checked against
// the length printed beside it. The earlier 62-work build is retired — it used
// the page header as the street id, and that header lists every street in the
// ward, not the road the work was on.

// Colour by how much history a road carries. That is the story. Zone is not.
const SHADES = { 1: '#7aa5c4', 2: '#e8833a', 3: '#c0342b' };
const colorOf = r => SHADES[Math.min(r.summary.n_works, 3)] || SHADES[3];

let ROADS = [], DOCS = {}, MONEY = {}, LEGEND = {}, CONTRACTS = {};
let map, layers = {}, sel = null;
let filt = { history: false, dlp: 'All', zone: 'All', conf: 'All' }, query = '';

const esc = s => String(s == null ? '' : s)
  .replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

// Indian money reads in crore and lakh, not millions.
function money(v) {
  if (v == null || v === '') return null;
  v = Number(v);
  if (v >= 1e7) return '₹' + (v / 1e7).toFixed(2) + ' cr';
  if (v >= 1e5) return '₹' + (v / 1e5).toFixed(2) + ' lakh';
  return '₹' + v.toLocaleString('en-IN');
}

const MON = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
function niceDate(d) {
  if (!d) return '—';
  const p = String(d).split('-');
  return p.length === 3 ? (+p[2]) + ' ' + MON[+p[1] - 1] + ' ' + p[0] : d;
}

const monthsBetween = (a, b) =>
  Math.round((new Date(b) - new Date(a)) / (1000 * 60 * 60 * 24 * 30.44));

function span(a, b) {
  const m = monthsBetween(a, b);
  if (m < 1) return 'within a month';
  if (m < 24) return m + ' months apart';
  return (m / 12).toFixed(1) + ' years apart';
}

Promise.all([
  fetch('data/roads.json').then(r => r.json()),
  fetch('data/documents.json').then(r => r.json()),
  // The contract layer is optional: the map still works without it.
  fetch('data/contracts.json').then(r => r.json()).catch(() => ({ contracts: {} }))
]).then(([r, d, c]) => {
  ROADS = r.roads;
  DOCS = d.documents; MONEY = d.money; LEGEND = d.slot_legend;
  CONTRACTS = c.contracts || {};
  document.getElementById('sub').textContent =
    r.counts.roads + ' roads · ' + r.counts.works + ' works · '
    + r.counts.segments_used + ' segments · '
    + r.counts.roads_with_more_than_one_work + ' with a history · ' + r.scope;
  init();
}).catch(e => {
  document.getElementById('list').innerHTML =
    '<div class="empty">Could not load data.<br>' + esc(e.message) + '</div>';
});

// ---------------------------------------------------------------- narration

// One line, written only from what the data says. No adjectives, no guessing.
// A road with a single work gets nothing; filler helps no one.
function narrate(r) {
  const w = r.works;
  if (w.length < 2) return null;
  const out = [];
  const dated = w.filter(x => x.work_order_date);

  if (dated.length >= 2) {
    const a = dated[0], b = dated[dated.length - 1];
    out.push(w.length + ' works here, ' + span(a.work_order_date, b.work_order_date) + '.');
  } else {
    out.push(w.length + ' works here.');
  }

  // The finding that matters: a road opened up again while the previous
  // contractor was still on the hook for defects on that same stretch.
  outer:
  for (const later of dated) {
    for (const earlier of dated) {
      if (earlier === later) continue;
      if (!earlier.dlp_from || !earlier.dlp_to) continue;
      const d = later.work_order_date;
      if (d > earlier.dlp_from && d <= earlier.dlp_to) {
        out.push('The ' + d.slice(0, 4) + ' work began while the '
          + earlier.work_order_date.slice(0, 4)
          + ' contractor was still liable for defects here.');
        break outer;
      }
    }
  }

  const firms = new Set(w.map(x => x.contractor).filter(Boolean));
  if (firms.size === 1) out.push('All by the same contractor.');
  return out;
}

// ---------------------------------------------------------------- map

function init() {
  map = L.map('map', { zoomControl: true });
  const bases = {
    'OpenStreetMap': L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',
      { maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' }),
    'Esri Streets': L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}',
      { maxZoom: 19, attribution: 'Tiles &copy; Esri' }),
    'Satellite': L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
      { maxZoom: 19, attribution: 'Tiles &copy; Esri' })
  };
  const osm = bases['OpenStreetMap'];
  osm.addTo(map);
  // OpenStreetMap refuses some origins, such as a local file. Never leave the
  // map blank; fall back rather than fail.
  let errs = 0;
  osm.on('tileerror', () => {
    if (++errs > 4 && map.hasLayer(osm)) {
      map.removeLayer(osm); bases['Esri Streets'].addTo(map);
    }
  });
  L.control.layers(bases, null, { position: 'topright' }).addTo(map);

  const all = [];
  ROADS.forEach(r => {
    const g = L.layerGroup().addTo(map);
    const hist = r.summary.n_works > 1;
    r.geometry.forEach(s => {
      L.polyline([[s.a[1], s.a[0]], [s.b[1], s.b[0]]], {
        color: colorOf(r), weight: hist ? 8 : 5, opacity: hist ? 0.95 : 0.75
      }).bindTooltip('<b>' + esc(r.name) + '</b><br>' + esc(r.road_id)
        + ' · ' + r.summary.n_works + ' work' + (hist ? 's' : ''), { sticky: true })
       .on('click', () => select(r.road_id))
       .addTo(g);
      all.push([s.a[1], s.a[0]], [s.b[1], s.b[0]]);
    });
    // A badge only where there is a history. 81 of 88 roads need no badge.
    if (hist) {
      const pts = r.geometry.flatMap(s => [[s.a[1], s.a[0]], [s.b[1], s.b[0]]]);
      const c = pts.reduce((a, p) => [a[0] + p[0] / pts.length, a[1] + p[1] / pts.length], [0, 0]);
      L.marker(c, { icon: L.divIcon({ className: 'hm',
        html: '<span>' + r.summary.n_works + '</span>',
        iconSize: [22, 22], iconAnchor: [11, 11] }) })
        .on('click', () => select(r.road_id)).addTo(g);
    }
    layers[r.road_id] = g;
  });
  // The map sits in a grid cell that is still being laid out when Leaflet
  // initialises, so it measures itself too small and fits to the wrong zoom.
  // Tell it to re-measure, then fit. Repeat on any later resize.
  const home = L.latLngBounds(all);
  const fitHome = () => { map.invalidateSize(false); map.fitBounds(home, { padding: [40, 40] }); };
  fitHome();
  requestAnimationFrame(fitHome);
  if (window.ResizeObserver) {
    let t;
    new ResizeObserver(() => {
      clearTimeout(t);
      t = setTimeout(() => { map.invalidateSize(false); if (!sel) map.fitBounds(home, { padding: [40, 40] }); }, 120);
    }).observe(document.getElementById('map'));
  }

  const zones = ['All'].concat([...new Set(ROADS.map(r => r.zone).filter(Boolean))].sort());
  const nHist = ROADS.filter(r => r.summary.n_works > 1).length;
  document.getElementById('filters').innerHTML =
    '<button class="chip big' + (filt.history ? ' on' : '') + '" data-k="history">'
    + 'Has a history (' + nHist + ')</button><span class="sep"></span>'
    + ['All', 'ACTIVE', 'EXPIRED'].map(x =>
      '<button class="chip' + (x === filt.dlp ? ' on' : '') + '" data-k="dlp" data-v="' + x + '">'
      + (x === 'All' ? 'Any DLP' : x) + '</button>').join('')
    + '<span class="sep"></span>'
    + ['All', 'high', 'medium'].map(x =>
      '<button class="chip' + (x === filt.conf ? ' on' : '') + '" data-k="conf" data-v="' + x + '">'
      + (x === 'All' ? 'Any road id' : x === 'high' ? 'BBMP id' : 'geometry only') + '</button>').join('')
    + (zones.length > 2 ? '<span class="sep"></span>' + zones.map(x =>
      '<button class="chip' + (x === filt.zone ? ' on' : '') + '" data-k="zone" data-v="'
      + esc(x) + '">' + esc(x) + '</button>').join('') : '');

  function syncChips() {
    document.querySelectorAll('.chip').forEach(c => {
      const ck = c.dataset.k;
      c.classList.toggle('on', ck === 'history' ? filt.history : c.dataset.v === filt[ck]);
    });
  }

  document.getElementById('filters').onclick = e => {
    const b = e.target.closest('.chip'); if (!b) return;
    const k = b.dataset.k;
    if (k === 'history') filt.history = !filt.history; else filt[k] = b.dataset.v;
    syncChips();
    document.querySelectorAll('.rbtn[data-view]').forEach(x =>
      x.classList.toggle('on', x.dataset.view === 'roads'
        ? (!filt.history && filt.dlp === 'All')
        : x.dataset.view === 'history' ? filt.history
        : filt.dlp === 'ACTIVE'));
    render();
  };
  document.getElementById('q').oninput = e => {
    query = e.target.value.toLowerCase().trim(); render();
  };

  // The rail is a shortcut to the same three filters, not a second system.
  document.querySelectorAll('.rbtn[data-view]').forEach(b => b.onclick = () => {
    const v = b.dataset.view;
    filt.history = v === 'history';
    filt.dlp = v === 'active' ? 'ACTIVE' : 'All';
    document.querySelectorAll('.rbtn[data-view]').forEach(x =>
      x.classList.toggle('on', x === b));
    syncChips();
    render();
  });
  document.getElementById('aboutBtn').onclick = () => {
    const el = document.getElementById('bottom');
    el.innerHTML = '<div class="bhead"><h2>About this data</h2>'
      + '<button class="bclose" aria-label="Close">\u00d7</button></div>'
      + '<div class="bnote" style="margin-top:10px">Every road here is read from a '
      + 'BBMP Road History Data Sheet. The road id is taken from two places on the '
      + 'sheet that must agree. Every coordinate is checked against the length '
      + 'printed beside it. A model was never asked how confident it was. '
      + 'Scope: 19 works in Govindarajanagar \u2014 correct before wide.</div>';
    el.hidden = false;
    el.querySelector('.bclose').onclick = () => { el.hidden = true; };
  };
  // Escape closes whatever is open, innermost first.
  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape') return;
    const d = document.getElementById('detail');
    if (d.classList.contains('open')) d.classList.remove('open');
    else if (!document.getElementById('bottom').hidden) closeRoad();
  });
  render();
}

// ---------------------------------------------------------------- list

function matches(r) {
  if (filt.history && r.summary.n_works < 2) return false;
  if (filt.dlp !== 'All' && r.summary.dlp_status !== filt.dlp) return false;
  if (filt.zone !== 'All' && r.zone !== filt.zone) return false;
  if (filt.conf !== 'All' && r.identity.confidence !== filt.conf) return false;
  if (!query) return true;
  const hay = [r.road_id, r.name, r.ward_name, r.zone]
    .concat(r.summary.contractors, r.summary.work_types,
      r.works.map(w => w.job_number),
      r.works.flatMap(w => w.segments_here.map(s => s.frm + ' ' + s.to)))
    .join(' ').toLowerCase();
  return hay.includes(query);
}

function render() {
  const vis = ROADS.filter(matches);
  const ids = new Set(vis.map(r => r.road_id));
  ROADS.forEach(r => {
    const on = ids.has(r.road_id);
    if (on && !map.hasLayer(layers[r.road_id])) layers[r.road_id].addTo(map);
    if (!on && map.hasLayer(layers[r.road_id])) map.removeLayer(layers[r.road_id]);
  });

  const works = new Set(vis.flatMap(r => r.works.map(w => w.job_number)));
  const km = (vis.reduce((a, r) => a + r.length_m, 0) / 1000).toFixed(2);
  document.getElementById('count').textContent =
    vis.length + ' roads · ' + works.size + ' works · ' + km + ' km';

  const sorted = vis.slice().sort((a, b) =>
    b.summary.n_works - a.summary.n_works || b.length_m - a.length_m);

  document.getElementById('list').innerHTML = sorted.length ? sorted.map(r => {
    const s = r.summary;
    const k = s.dlp_status === 'EXPIRED' ? 'exp' : s.dlp_status === 'ACTIVE' ? 'act' : 'unk';
    const open = sel === r.road_id;
    return '<div class="item' + (open ? ' on' : '') + '" data-r="' + esc(r.road_id) + '">'
      + '<div class="nm">' + esc(r.name) + '</div>'
      + '<div class="wd">' + esc(r.road_id) + ' \u00b7 ' + esc(r.ward_name || '')
      + ' \u00b7 ' + r.length_m + ' m</div><div class="row">'
      + (s.n_works > 1 ? '<span class="pill hist">' + s.n_works + ' WORKS</span>' : '')
      + '<span class="pill ' + k + '">DLP ' + esc(s.dlp_status) + '</span>'
      + '<span class="meta">' + (s.first_work_date
          ? s.first_work_date.slice(0, 4)
            + (s.last_work_date && s.last_work_date.slice(0, 4) !== s.first_work_date.slice(0, 4)
               ? '\u2013' + s.last_work_date.slice(0, 4) : '')
          : '\u2014') + '</span>'
      + '</div>' + (open ? expand(r) : '') + '</div>';
  }).join('') : '<div class="empty">No roads match.</div>';

  document.querySelectorAll('.item').forEach(el =>
    el.onclick = () => select(el.dataset.r));
}


// The selected card opens where it sits, rather than throwing the reader
// straight into the full drawer. It answers the three questions a person
// asks first: how much, who, and is anyone still on the hook.
function expand(r) {
  const s = r.summary;
  // A share bar, not a progress bar. There is no such thing as a road being
  // "76% done" here: BBMP files only the stretches it worked on. What CAN be
  // shown truthfully is how much of this road's recorded length each work
  // accounts for.
  const per = r.works.map(w => ({
    job: w.job_number,
    m: w.segments_here.reduce((a, g) => a + (g.len || 0), 0),
    date: w.work_order_date
  }));
  const total = per.reduce((a, x) => a + x.m, 0) || 1;
  const shades = ['#e8833a', '#1d6fb8', '#0a7a3d', '#8e5ab8', '#b26a00'];

  let h = '<div class="expand">'
    + '<div class="barlab"><span>Length by work</span><span>'
    + r.length_m + ' m recorded</span></div>'
    + '<div class="bar split">' + per.map((x, i) =>
        '<i style="width:' + (100 * x.m / total).toFixed(1) + '%;background:'
        + shades[i % shades.length] + '" title="' + esc(x.job) + ' \u00b7 '
        + Math.round(x.m) + ' m"></i>').join('') + '</div>'
    + '<div class="legend">' + per.map((x, i) =>
        '<span><i style="background:' + shades[i % shades.length] + '"></i>'
        + (x.date ? x.date.slice(0, 4) : '?') + ' \u00b7 ' + Math.round(x.m) + ' m</span>'
      ).join('') + '</div>'
    + '<div class="tri">'
    + '<div><div class="k">Works</div><div class="v">' + r.works.length + '</div></div>'
    + '<div><div class="k">Contractors</div><div class="v">'
    + (s.contractors.length || '\u2014') + '</div></div>'
    + '<div><div class="k">Ward</div><div class="v">' + esc(r.ward_no || '?') + '</div></div>'
    + '</div>';
  const last = r.works[r.works.length - 1];
  if (last) {
    h += '<div class="tri" style="grid-template-columns:1fr 1fr">'
      + '<div><div class="k">Latest work</div><div class="v">'
      + niceDate(last.work_order_date) + '</div></div>'
      + '<div><div class="k">By</div><div class="v" style="font-size:12px">'
      + esc(last.contractor || '\u2014') + '</div></div></div>';
  }
  h += '<button class="openbtn">Full history and documents</button></div>';
  return h;
}

// The bar across the bottom of the map: the road at a glance, while the map
// still shows where it is.
function bottomBar(r) {
  const s = r.summary;
  const el = document.getElementById('bottom');
  const k = s.dlp_status === 'EXPIRED' ? 'exp' : s.dlp_status === 'ACTIVE' ? 'act' : 'unk';
  const cells = [
    ['Road id', esc(r.road_id)],
    ['Ward', esc(r.ward_name || '\u2014') + ' \u00b7 ' + esc(r.ward_no || '?')],
    ['Zone', esc(r.zone || '\u2014')],
    ['Length', r.length_m + ' m'],
    ['Segments', r.n_segments],
    ['Works', s.n_works],
    ['Span', s.first_work_date
        ? niceDate(s.first_work_date) + (s.last_work_date !== s.first_work_date
            ? ' \u2192 ' + niceDate(s.last_work_date) : '') : '\u2014'],
    ['Work done', esc((s.work_types || []).join(', ') || '\u2014')],
  ];
  const lines = narrate(r);
  el.innerHTML = '<div class="bhead"><h2>' + esc(r.name) + '</h2>'
    + '<span class="pill ' + k + '">DLP ' + esc(s.dlp_status) + '</span>'
    + (s.n_works > 1 ? '<span class="pill hist">' + s.n_works + ' WORKS</span>' : '')
    + '<span class="rid">' + esc(methodWords(r.identity.method)) + '</span>'
    + '<button class="bclose" aria-label="Close">\u00d7</button></div>'
    + '<div class="bgrid">' + cells.map(c =>
        '<div><div class="k">' + c[0] + '</div><div class="v">' + c[1] + '</div></div>').join('')
    + '</div>'
    + (lines ? '<div class="bnote">' + lines.map(esc).join(' ') + '</div>' : '');
  el.hidden = false;
  el.querySelector('.bclose').onclick = closeRoad;
}

function closeRoad() {
  sel = null;
  document.getElementById('bottom').hidden = true;
  document.getElementById('detail').classList.remove('open');
  render();
}

// ---------------------------------------------------------------- card

function select(id) {
  const first = sel !== id;
  sel = id; render();
  const r = ROADS.find(x => x.road_id === id); if (!r) return;
  const pts = r.geometry.flatMap(s => [[s.a[1], s.a[0]], [s.b[1], s.b[0]]]);
  map.fitBounds(L.latLngBounds(pts), { padding: [90, 90], maxZoom: 17 });
  bottomBar(r);
  // Keep the list card in view when it opens further down the list.
  const card = document.querySelector('.item.on');
  if (card && first) card.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  const open = document.querySelector('.openbtn');
  if (open) open.onclick = e => { e.stopPropagation(); openDrawer(r); };
}

function openDrawer(r) {
  document.getElementById('dbody').innerHTML = card(r);
  document.getElementById('detail').classList.add('open');
  document.querySelector('.close').onclick = () =>
    document.getElementById('detail').classList.remove('open');
  document.querySelectorAll('.docs-toggle').forEach(b => b.onclick = () => {
    const box = document.getElementById(b.dataset.for);
    b.textContent = (box.classList.toggle('open') ? '\u25be ' : '\u25b8 ') + b.dataset.label;
  });
  document.querySelectorAll('.segjump').forEach(el => el.onclick = () => {
    const g = r.geometry[+el.dataset.i];
    map.fitBounds(L.latLngBounds([[g.a[1], g.a[0]], [g.b[1], g.b[0]]]),
      { padding: [120, 120], maxZoom: 18 });
  });
}

function card(r) {
  const s = r.summary;
  const lines = narrate(r);

  let h = '<div class="dhead"><button class="close">×</button>'
    + '<h2>' + esc(r.name) + '</h2>'
    + '<div class="s">' + esc(r.road_id) + ' · ' + esc(r.ward_name || '')
    + ' · ward ' + esc(r.ward_no || '?') + ' · ' + esc(r.zone || '') + '</div>'
    + '<div class="stats"><span><b>' + r.length_m + '</b> m</span>'
    + '<span><b>' + s.n_works + '</b> work' + (s.n_works > 1 ? 's' : '') + '</span>'
    + '<span><b>' + r.n_segments + '</b> segment' + (r.n_segments > 1 ? 's' : '') + '</span>'
    + (s.first_work_date ? '<span><b>' + s.first_work_date.slice(0, 4) + '</b>–<b>'
      + (s.last_work_date || '').slice(0, 4) + '</b></span>' : '')
    + '</div></div>';

  if (lines) h += '<div class="narr">'
    + lines.map(l => '<div>' + esc(l) + '</div>').join('') + '</div>';

  // ---- the timeline: the point of the whole card
  h += '<div class="sec"><h3>What happened here</h3><div class="tl">';
  r.works.forEach((w, i) => {
    const m = MONEY[w.job_number] || {};
    const d = DOCS[w.job_number] || [];
    const wk = w.dlp_status === 'EXPIRED' ? 'exp' : w.dlp_status === 'ACTIVE' ? 'act' : 'unk';
    const real = d.filter(x => !x.looks_empty);
    const boxId = ('d-' + r.road_id + '-' + i).replace(/[^\w-]/g, '');
    h += '<div class="ev"><div class="dot ' + wk + '"></div>'
      + '<div class="when">' + niceDate(w.work_order_date) + '</div>'
      + '<div class="what">' + esc((w.work_types || []).join(' · ') || w.work_name || 'Work') + '</div>'
      + '<div class="who">' + esc(w.contractor || 'contractor not stated') + '</div>'
      + '<table class="kv">'
      + '<tr><td>Sanctioned</td><td>' + (money(w.sanctioned) || '—') + '</td></tr>'
      + '<tr><td>Paid</td><td>' + (m.gross_paid
          ? money(m.gross_paid) + ' gross · ' + money(m.net_paid) + ' net'
            + (m.n_bills ? ' <span class="tiny">over ' + m.n_bills + ' bill'
              + (m.n_bills > 1 ? 's' : '') + '</span>' : '')
          : 'no bill matched') + '</td></tr>'
      + contractRows(w.job_number)
      + '<tr><td>Defect liability</td><td><span class="pill ' + wk + '">' + esc(w.dlp_status) + '</span> '
      + (w.dlp_from || w.dlp_to ? niceDate(w.dlp_from) + ' → ' + niceDate(w.dlp_to) : 'not stated')
      + '</td></tr>'
      + '<tr><td>Work order</td><td>' + esc(w.work_order_no || '—') + '</td></tr>'
      + '<tr><td>Job number</td><td>' + esc(w.job_number) + '</td></tr>'
      + '</table>'
      + '<div class="segs">' + w.segments_here.map(sg =>
          '<div class="sg"><b>' + sg.len + ' m</b> ' + esc(sg.frm || '?') + ' → '
          + esc(sg.to || '?') + (sg.work ? ' <i>' + esc(sg.work) + '</i>' : '') + '</div>').join('')
      + '</div>';
    if (d.length) {
      h += '<button class="docs-toggle" data-for="' + boxId + '" data-label="'
        + d.length + ' documents">▸ ' + d.length + ' documents</button>'
        + '<div class="docbox" id="' + boxId + '">' + docList(real)
        + (d.length - real.length ? '<div class="tiny pad">' + (d.length - real.length)
          + ' more are blank or placeholder pages.</div>' : '') + '</div>';
    }
    h += '</div>';
  });
  h += '</div></div>';

  // ---- money across the road
  // Never show this total without the caveat beside it. A work can be a
  // ward-wide package, so its whole sanction is not this road's spend.
  h += '<div class="sec"><h3>Money on the works that touch this road</h3>'
    + '<div class="big">' + (money(s.sanctioned_total_of_works) || 'Not stated') + '</div>'
    + '<div class="warnnote">Not this road\u2019s spend. This is the full sanction '
    + 'of every work that touches it, and a work can cover a whole ward.</div>'
    + (s.contractors.length ? '<table class="kv" style="margin-top:8px"><tr><td>Contractors</td><td>'
      + s.contractors.map(esc).join('<br>') + '</td></tr></table>' : '') + '</div>';

  // ---- how we know this is a road
  h += '<div class="sec"><h3>How this road was identified</h3><table class="kv">'
    + '<tr><td>Road id</td><td>' + esc(r.road_id) + ' <span class="pill '
    + (r.identity.confidence === 'high' ? 'act' : 'unk') + '">'
    + esc(r.identity.confidence) + '</span></td></tr>'
    + '<tr><td>Method</td><td>' + esc(methodWords(r.identity.method)) + '</td></tr>'
    + '<tr><td>Name from</td><td>' + esc(nameWords(r.name_method)) + '</td></tr>'
    + (r.identity.note ? '<tr><td>Note</td><td>' + esc(r.identity.note) + '</td></tr>' : '')
    + '</table><div class="note">Every coordinate on this road was checked against the '
    + 'length printed beside it on the same page. A model was never asked how confident '
    + 'it was.</div></div>';

  // ---- geometry
  h += '<div class="sec"><h3>Segments on this road (' + r.n_segments + ')</h3>'
    + r.geometry.map((g, i) => '<div class="segjump" data-i="' + i + '">seg '
      + g.n + ' · ' + esc(g.job) + '</div>').join('')
    + '<div class="note">A straight line between the start and end point BBMP recorded. '
    + 'A curved road draws as a chord.</div></div>';
  return h;
}


// The agreement says what the contractor actually signed for. The Road
// History sheet says only what was sanctioned. The gap between them is the
// discount the contractor bid, and it is the number the KPPP export does not
// carry -- there, `value` is a copy of `estimatedValue` on every row.
//
// Read by a model from a scan, then checked against the sanctioned amount.
// It is labelled medium confidence and never presented as audited.
function contractRows(job) {
  const c = CONTRACTS[job];
  if (!c) return '';
  let h = '';
  if (c.contract_value) {
    h += '<tr><td>Agreed</td><td><b>' + money(c.contract_value) + '</b>'
      + (c.discount_pct != null
          ? ' <span class="disc">' + c.discount_pct + '% below sanction</span>' : '')
      + '<div class="tiny">' + esc(c.method || '') + '</div></td></tr>';
  }
  if (c.agreement_date) {
    h += '<tr><td>Agreement date</td><td>' + niceDate(c.agreement_date) + '</td></tr>';
  }
  // Two sources for the same contractor. Worth showing when they disagree.
  const onAg = (c.contractor_on_agreement || []).filter(Boolean);
  if (onAg.length) {
    const rh = (c.contractor_on_road_history || '').toLowerCase().replace(/[^a-z]/g, '');
    const same = onAg.some(n => n.toLowerCase().replace(/[^a-z]/g, '') === rh);
    h += '<tr><td>On the agreement</td><td>' + onAg.map(esc).join('<br>')
      + (same ? '' : '<div class="tiny">Written differently on the Road History '
                   + 'sheet. Both are shown as printed.</div>') + '</td></tr>';
  }
  if ((c.tender_notification_numbers || []).length) {
    h += '<tr><td>BBMP tender notice</td><td>'
      + c.tender_notification_numbers.map(esc).join('<br>')
      + '<div class="tiny">BBMP\u2019s own number. It does not match the '
      + 'e-procurement records.</div></td></tr>';
  }
  if (c.tender_indent) {
    h += '<tr><td>Tender</td><td><span class="pill act">LINKED</span> '
      + 'WORK_INDENT' + esc(c.tender_indent)
      + '<div class="tiny">Printed in this work\u2019s own documents and matched '
      + 'to the tender records.</div></td></tr>';
  }
  if (c.payment_flag) {
    h += '<tr><td>Check</td><td><span class="flagtxt">' + esc(c.payment_flag)
      + '</span></td></tr>';
  }
  return h;
}

function docList(docs) {
  const by = {};
  docs.forEach(d => { (by[d.type] = by[d.type] || []).push(d); });
  return Object.keys(by).sort().map(t => {
    const why = (Object.values(LEGEND).find(x => x.type === t) || {}).what_it_is || '';
    return '<div class="dgroup"><div class="dt">' + esc(t)
      + (why ? ' <span class="tiny">' + esc(why) + '</span>' : '') + '</div>'
      + by[t].map(d => '<a class="dl" href="' + esc(d.url) + '" target="_blank" rel="noopener">'
        + esc(d.filename) + '</a>').join('') + '</div>';
  }).join('');
}

const methodWords = m => ({
  bbmp_street_id: 'BBMP street id, read twice on the sheet and agreed',
  bbmp_street_id_unconfirmed: 'BBMP street id, read once only',
  conflicting_street_ids: 'two works name this stretch differently',
  geometry: 'position only — no sheet names this stretch'
}[m] || m);

const nameWords = m => ({
  sheet_street_name: 'the Street Name printed on the sheet',
  most_common_landmark: 'the landmark named most often along it',
  sheet_landmark: 'the significant landmark on the sheet',
  none: 'no name available'
}[m] || m);
