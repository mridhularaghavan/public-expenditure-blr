// One map, one panel. The panel is either finding a road, or reading one.
//
// The previous build showed a selected road in three places at once - an
// expanded row in the list, a bar over the map, and a drawer on the right.
// Same facts, three times, competing. This shows each fact once.
//
// Order inside a road: the timeline first, because "what happened here" is
// the question. Money, documents, segments and how the road was identified
// sit behind disclosures - available, not shouting.
//
// Scope: the 19-work Govindarajanagar pilot set.

let ROADS = [], DOCS = {}, MONEY = {}, LEGEND = {}, CONTRACTS = {};
let map, layers = {}, lines = {}, home, sel = null;
let onlyHistory = false, onlyActive = false, query = '';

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
function niceDate(d) {
  if (!d) return '—';
  const p = String(d).split('-');
  return p.length === 3 ? (+p[2]) + ' ' + MON[+p[1] - 1] + ' ' + p[0] : d;
}
const yr = d => d ? String(d).slice(0, 4) : '';

function span(a, b) {
  const m = Math.round((new Date(b) - new Date(a)) / (1000 * 60 * 60 * 24 * 30.44));
  if (m < 1) return 'within a month';
  if (m < 24) return m + ' months apart';
  return (m / 12).toFixed(1) + ' years apart';
}

// Roads whose colour says how much history they carry.
// The map obeys the same rule as the panel: the page is monochrome, and red
// means one thing only - a contractor is still liable for defects here.
// Read these from the stylesheet so the map can never drift from the tokens.
const tok = n => getComputedStyle(document.documentElement)
  .getPropertyValue(n).trim();
let INK, INK_2, INK_4, STAMP;

const colorOf = r => r.summary.dlp_status === 'ACTIVE' ? STAMP
  : r.summary.n_works > 1 ? INK : INK_2;

Promise.all([
  fetch('data/roads.json').then(r => r.json()),
  fetch('data/documents.json').then(r => r.json()),
  fetch('data/contracts.json').then(r => r.json()).catch(() => ({ contracts: {} }))
]).then(([r, d, c]) => {
  ROADS = r.roads; DOCS = d.documents; MONEY = d.money;
  LEGEND = d.slot_legend; CONTRACTS = c.contracts || {};
  init(r);
}).catch(e => {
  document.getElementById('browse').innerHTML =
    '<div class="empty">Could not load data.<br>' + esc(e.message) + '</div>';
});

// ---------------------------------------------------------------- narration

// One or two sentences, written only from what the data states.
function narrate(r) {
  const w = r.works;
  if (w.length < 2) return null;
  const out = [];
  const dated = w.filter(x => x.work_order_date);
  out.push(dated.length >= 2
    ? w.length + ' works here, '
      + span(dated[0].work_order_date, dated[dated.length - 1].work_order_date) + '.'
    : w.length + ' works here.');

  // A road opened again while the previous contractor was still liable for
  // defects on it.
  outer:
  for (const later of dated) {
    for (const earlier of dated) {
      if (earlier === later || !earlier.dlp_from || !earlier.dlp_to) continue;
      const d = later.work_order_date;
      if (d > earlier.dlp_from && d <= earlier.dlp_to) {
        out.push('The ' + yr(d) + ' work began while the '
          + yr(earlier.work_order_date) + ' contractor was still liable for defects here.');
        break outer;
      }
    }
  }
  if (new Set(w.map(x => x.contractor).filter(Boolean)).size === 1)
    out.push('All by the same contractor.');
  return out;
}

// ---------------------------------------------------------------- setup

function init(meta) {
  INK = tok('--ink'); INK_2 = tok('--ink-2');
  INK_4 = tok('--ink-4'); STAMP = tok('--stamp');

  map = L.map('map', { zoomControl: true, attributionControl: true });
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
  }).addTo(map);

  const all = [];
  ROADS.forEach(r => {
    const g = L.layerGroup().addTo(map);
    const hist = r.summary.n_works > 1;
    lines[r.road_id] = [];
    r.geometry.forEach(s => {
      const ln = L.polyline([[s.a[1], s.a[0]], [s.b[1], s.b[0]]],
        { color: colorOf(r), weight: hist ? 6 : 3.5, opacity: hist ? 1 : .8 })
        .bindTooltip('<b>' + esc(r.name) + '</b><br>' + r.summary.n_works + ' work'
          + (hist ? 's' : ''), { sticky: true })
        .on('click', () => openRoad(r.road_id));
      ln.addTo(g);
      lines[r.road_id].push(ln);
      all.push([s.a[1], s.a[0]], [s.b[1], s.b[0]]);
    });
    layers[r.road_id] = g;
  });

  home = L.latLngBounds(all);
  // Leaflet measures itself before the grid finishes laying out, so tell it
  // to re-measure before fitting, and again whenever the pane changes size.
  const fit = () => { map.invalidateSize(false); map.fitBounds(home, { padding: [50, 50] }); };
  fit(); requestAnimationFrame(fit);
  if (window.ResizeObserver) {
    let t;
    new ResizeObserver(() => { clearTimeout(t); t = setTimeout(() => {
      map.invalidateSize(false); if (!sel) map.fitBounds(home, { padding: [50, 50] });
    }, 120); }).observe(document.getElementById('map'));
  }

  document.getElementById('browse').innerHTML =
    '<div class="top"><h1>Road Histories</h1>'
    + '<div class="sub"><b>' + meta.counts.roads + ' roads</b> carrying '
    + meta.counts.works + ' public works. '
    + meta.counts.roads_with_more_than_one_work
    + ' of them have been worked on more than once.<br>'
    + 'Read from BBMP road history sheets for ' + esc(meta.scope) + '.</div>'
    + '<div class="searchwrap"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor"'
    + ' stroke-width="2.2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/>'
    + '<path d="M20 20l-3.6-3.6"/></svg>'
    + '<input id="q" placeholder="Road, landmark, ward, contractor…" autocomplete="off"></div></div>'
    + '<div class="filters">'
    + '<button class="tog" id="fHist">More than one work</button>'
    + '<button class="tog" id="fAct">Contractor still liable</button></div>'
    + '<div class="count" id="count"></div><div id="list"></div>';

  document.getElementById('q').oninput = e => {
    query = e.target.value.toLowerCase().trim(); renderList();
  };
  document.getElementById('fHist').onclick = e => {
    onlyHistory = !onlyHistory; e.currentTarget.classList.toggle('on', onlyHistory); renderList();
  };
  document.getElementById('fAct').onclick = e => {
    onlyActive = !onlyActive; e.currentTarget.classList.toggle('on', onlyActive); renderList();
  };
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && sel) backToList(); });
  renderList();
}

// When one road is being read, the others step back. Without this the map
// treats all 88 the same and the reader cannot see which one they chose.
function emphasise() {
  ROADS.forEach(r => {
    const chosen = sel === r.road_id;
    const hist = r.summary.n_works > 1;
    (lines[r.road_id] || []).forEach(ln => ln.setStyle(
      !sel ? { color: colorOf(r), weight: hist ? 6 : 3.5, opacity: hist ? 1 : .8 }
      // The chosen road keeps its own meaning: red if someone is still
      // liable for it, ink otherwise. Everything else steps back to Ink 4.
      : chosen ? { color: colorOf(r), weight: 9, opacity: 1 }
               : { color: INK_4, weight: 3, opacity: .55 }));
    if (chosen) (lines[r.road_id] || []).forEach(ln => ln.bringToFront());
  });
}

// ---------------------------------------------------------------- browse

function matches(r) {
  if (onlyHistory && r.summary.n_works < 2) return false;
  if (onlyActive && r.summary.dlp_status !== 'ACTIVE') return false;
  if (!query) return true;
  return [r.road_id, r.name, r.ward_name, r.zone]
    .concat(r.summary.contractors, r.summary.work_types,
      r.works.map(w => w.job_number),
      r.works.flatMap(w => w.segments_here.map(s => s.frm + ' ' + s.to)))
    .join(' ').toLowerCase().includes(query);
}

function renderList() {
  const vis = ROADS.filter(matches);
  const ids = new Set(vis.map(r => r.road_id));
  ROADS.forEach(r => {
    const on = ids.has(r.road_id);
    if (on && !map.hasLayer(layers[r.road_id])) layers[r.road_id].addTo(map);
    if (!on && map.hasLayer(layers[r.road_id])) map.removeLayer(layers[r.road_id]);
  });

  const works = new Set(vis.flatMap(r => r.works.map(w => w.job_number)));
  document.getElementById('count').textContent =
    vis.length + (vis.length === 1 ? ' road, ' : ' roads, ')
    + works.size + (works.size === 1 ? ' work' : ' works');

  const sorted = vis.slice().sort((a, b) =>
    b.summary.n_works - a.summary.n_works || b.length_m - a.length_m);

  document.getElementById('list').innerHTML = sorted.length ? sorted.map(r => {
    const s = r.summary;
    const years = s.first_work_date
      ? yr(s.first_work_date) + (yr(s.last_work_date) !== yr(s.first_work_date)
          ? '–' + yr(s.last_work_date) : '') : '';
    return '<button class="item" data-r="' + esc(r.road_id) + '">'
      + '<div class="nm signage">' + esc(r.name) + '</div>'
      + '<div class="wd">' + esc(r.ward_name || '') + ', ' + r.length_m + ' m</div>'
      + '<div class="tags">'
      + '<span' + (s.n_works > 1 ? ' class="many"' : '') + '>'
      + s.n_works + (s.n_works > 1 ? ' works' : ' work') + '</span>'
      + (years ? '<span>' + years + '</span>' : '')
      + (s.dlp_status === 'ACTIVE' ? '<span class="live">still liable</span>' : '')
      + '</div></button>';
  }).join('') : '<div class="empty">' + emptyWords() + '</div>';

  document.querySelectorAll('.item').forEach(el =>
    el.onclick = () => openRoad(el.dataset.r));
}


// An empty result should say what it means. "Contractor still liable"
// returning nothing is not a dead end - it is the finding.
function emptyWords() {
  if (onlyActive) {
    const last = ROADS.flatMap(r => r.works.map(w => w.dlp_to))
      .filter(Boolean).sort().pop();
    return 'No road here still has a contractor answerable for defects.'
      + (last ? '<br><br>The last defect liability period ended on '
                + niceDate(last) + '. Every repair since then has been paid '
                + 'for again.' : '');
  }
  if (onlyHistory) return 'No road in this view has been worked on more than once.';
  if (query) return 'Nothing matches \u201c' + esc(query) + '\u201d.';
  return 'No roads to show.';
}

// ---------------------------------------------------------------- road view

function backToList() {
  sel = null;
  document.getElementById('road').hidden = true;
  document.getElementById('browse').hidden = false;
  emphasise();
  map.fitBounds(home, { padding: [50, 50] });
}

function openRoad(id) {
  const r = ROADS.find(x => x.road_id === id);
  if (!r) return;
  sel = id;
  document.getElementById('browse').hidden = true;
  const el = document.getElementById('road');
  el.hidden = false;
  el.innerHTML = roadView(r);
  el.scrollTop = 0;
  el.querySelector('.back').onclick = backToList;
  el.querySelectorAll('.jump').forEach(j => j.onclick = () => {
    const g = r.geometry[+j.dataset.i];
    map.fitBounds(L.latLngBounds([[g.a[1], g.a[0]], [g.b[1], g.b[0]]]),
      { padding: [140, 140], maxZoom: 18 });
  });
  emphasise();
  map.fitBounds(L.latLngBounds(
    r.geometry.flatMap(s => [[s.a[1], s.a[0]], [s.b[1], s.b[0]]])),
    { padding: [80, 80], maxZoom: 18 });
}

function roadView(r) {
  const s = r.summary;
  const lines = narrate(r);
  const years = s.first_work_date
    ? yr(s.first_work_date) + (yr(s.last_work_date) !== yr(s.first_work_date)
        ? '–' + yr(s.last_work_date) : '') : '—';

  let h = '<button class="back">'
    + '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"'
    + ' stroke-linecap="round" stroke-linejoin="round"><path d="M15 5l-7 7 7 7"/></svg>'
    + 'All roads</button>'
    + '<div class="rhead"><h2 class="signage">' + esc(r.name) + '</h2>'
    + '<div class="where">Ward ' + esc(r.ward_no || '?') + ', '
    + esc(r.ward_name || '') + ', in ' + esc(r.zone || '') + ' zone</div>'
    + '<div class="facts">'
    + '<div><b>' + s.n_works + '</b>work' + (s.n_works > 1 ? 's' : '') + '</div>'
    + '<div><b>' + r.length_m + '</b>metres</div>'
    + '<div><b>' + years + '</b>span</div>'
    + '<div><b>' + (s.contractors.length || '—') + '</b>contractor'
    + (s.contractors.length === 1 ? '' : 's') + '</div>'
    + '</div></div>';

  if (lines) h += '<div class="line"><div class="rule">'
    + lines.map(l => '<div>' + esc(l) + '</div>').join('') + '</div></div>';

  h += '<div class="body">' + timeline(r);

  // Everything below is evidence. Available, not competing.
  h += payments(r) + documents(r) + segments(r) + identity(r);
  h += '</div>';
  return h;
}

// --- the answer: what happened here, in order
function timeline(r) {
  let h = '<div class="tlwrap"><div class="heading">'
    + (r.works.length > 1 ? 'Everything done on this road, oldest first'
                          : 'The work done on this road') + '</div><div class="tl">';
  const today = new Date().toISOString().slice(0, 10);
  r.works.forEach((w, i) => {
    const c = CONTRACTS[w.job_number] || {};
    const m = MONEY[w.job_number] || {};
    const live = w.dlp_status === 'ACTIVE';

    // The gap since the previous work, stated rather than left to arithmetic.
    if (i > 0 && w.work_order_date && r.works[i - 1].work_order_date) {
      h += '<div class="gap">' + span(r.works[i - 1].work_order_date,
        w.work_order_date) + '</div>';
    }

    h += '<div class="ev"><div class="pip' + (live ? ' live' : '') + '"></div>'
      + '<div class="when">' + niceDate(w.work_order_date) + '</div>'
      + '<div class="what">' + esc((w.work_types || []).join(', ')
          || w.work_name || 'Work') + '</div>'
      + '<div class="who">' + esc(w.contractor || 'contractor not stated') + '</div>'
      + '<div class="money">'
      + '<div>Sanctioned<b>' + (money(w.sanctioned) || '\u2014') + '</b></div>'
      + (c.contract_value ? '<div>Agreed<b>' + money(c.contract_value) + '</b>'
          + (c.discount_pct != null
              ? '<span class="cut">' + c.discount_pct + '% under</span>' : '') + '</div>' : '')
      + (m.net_paid ? '<div>Paid<b>' + money(m.net_paid) + '</b></div>' : '')
      + '</div>'
      + liability(w, live, today)
      + '</div>';
  });
  return h + '</div></div>';
}

// The defect liability period, drawn. It is the one fact that says whether
// anyone is still answerable for this stretch, so it gets the only loud
// element on the page. An expired window is drawn spent and grey; a running
// one is drawn in road-marking yellow with the share elapsed.
function liability(w, live, today) {
  if (!w.dlp_to) return '<div class="dlp"><div class="cap">'
    + 'The document did not state a defect liability period for this work.'
    + '</div></div>';
  const from = w.dlp_from || w.work_order_date;
  let pct = 100;
  if (live && from) {
    const a = new Date(from), b = new Date(w.dlp_to), now = new Date(today);
    pct = Math.max(2, Math.min(100, Math.round(100 * (now - a) / (b - a))));
  }
  const months = Math.round(
    (new Date(w.dlp_to) - new Date(today)) / (1000 * 60 * 60 * 24 * 30.44));
  return '<div class="dlp' + (live ? ' live' : '') + '">'
    + '<div class="track"><i style="width:' + pct + '%"></i></div>'
    + '<div class="cap">' + (live
        ? 'The contractor is still liable for defects on this stretch until <b>'
          + niceDate(w.dlp_to) + '</b>, another ' + months
          + (months === 1 ? ' month' : ' months') + '. Defects should be put '
          + 'right at their cost.'
        : 'The contractor is no longer liable for defects on this stretch. '
          + 'Their liability ended on <b>' + niceDate(w.dlp_to) + '</b>. '
          + 'Repairs after that date are paid for again by the city.')
    + '</div></div>';
}

// --- evidence, behind disclosures
function payments(r) {
  const rows = r.works.map(w => {
    const c = CONTRACTS[w.job_number] || {};
    const m = MONEY[w.job_number] || {};
    // Sibling works share a date and a sanction ceiling, so the rows can look
    // like the same payment listed twice. The job number is what tells them
    // apart, and it is the number a citizen quotes when they ask BBMP.
    return '<tr><td>' + niceDate(w.work_order_date)
      + '<div class="jobno">' + esc(w.job_number) + '</div></td><td>'
      + 'Sanctioned ' + (money(w.sanctioned) || '—')
      + (c.contract_value ? '<br>Agreed ' + money(c.contract_value)
          + (c.discount_pct != null ? ' (' + c.discount_pct + '% below)' : '') : '')
      + (m.gross_paid ? '<br>Paid ' + money(m.gross_paid) + ' gross, '
          + money(m.net_paid) + ' net over ' + m.n_bills + ' bill'
          + (m.n_bills > 1 ? 's' : '') : '')
      + (c.payment_flag ? '<br><span class="flagtxt">' + esc(c.payment_flag) + '</span>' : '')
      + '</td></tr>';
  }).join('');
  return disclose('Payments', r.works.length + (r.works.length > 1 ? ' works' : ' work'),
    '<table class="kv">' + rows + '</table>'
    + '<div class="warnnote">Sanctioned and paid are for the whole work. A work '
    + 'can cover several roads, so these are not this road’s spend alone. '
    + 'The agreed figure was read from a scanned agreement and checked against '
    + 'the sanctioned amount — not audited.</div>');
}

function documents(r) {
  let n = 0, body = '';
  r.works.forEach(w => {
    const d = (DOCS[w.job_number] || []).filter(x => !x.looks_empty);
    n += d.length;
    if (!d.length) return;
    const by = {};
    d.forEach(x => { (by[x.type] = by[x.type] || []).push(x); });
    body += '<div class="dgroup"><div class="dt">' + esc(w.job_number)
      + ', ' + niceDate(w.work_order_date) + '</div></div>'
      + Object.keys(by).sort().map(t => {
        const why = (Object.values(LEGEND).find(x => x.type === t) || {}).what_it_is || '';
        return '<div class="dgroup"><div class="dt">' + esc(t) + '</div>'
          + (why ? '<div class="dw">' + esc(why) + '</div>' : '')
          + by[t].map(x => '<a class="dl" href="' + esc(x.url) + '" target="_blank"'
              + ' rel="noopener">' + esc(x.filename) + '</a>').join('') + '</div>';
      }).join('');
  });
  if (!n) return '';
  return disclose('Source documents', n, body
    + '<div class="note">Published by BBMP. Contractor PAN, GST and licence '
    + 'documents are deliberately excluded.</div>');
}

function segments(r) {
  const body = r.works.map(w => w.segments_here.map(sg =>
    '<div class="sg"><b>' + sg.len + ' m</b> ' + esc(sg.frm || '?') + ' → '
    + esc(sg.to || '?') + (sg.work ? ' <i>' + esc(sg.work) + '</i>' : '') + '</div>'
  ).join('')).join('')
    + r.geometry.map((g, i) => '<div class="jump" data-i="' + i + '">Zoom to segment '
        + g.n + '</div>').join('')
    + '<div class="note">A straight line between the start and end point BBMP '
    + 'recorded. A curved road draws as a chord. Every coordinate was checked '
    + 'against the length printed beside it.</div>';
  return disclose('Segments', r.n_segments, body);
}

function identity(r) {
  const words = {
    bbmp_street_id: 'Read twice on the sheet — in Segment_No and in the '
      + 'contractor section — and the two agreed.',
    bbmp_street_id_unconfirmed: 'Read once only, so not cross-checked.',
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
  return disclose('How this road was identified', r.identity.confidence,
    '<table class="kv">'
    + '<tr><td>Road id</td><td>' + esc(r.road_id) + '</td></tr>'
    + '<tr><td>Confidence</td><td>' + esc(r.identity.confidence) + '</td></tr>'
    + '<tr><td>Named from</td><td>' + esc(names) + '</td></tr>'
    + (r.identity.note ? '<tr><td>Note</td><td>' + esc(r.identity.note) + '</td></tr>' : '')
    + '</table><div class="note">' + esc(words) + ' A model was never asked how '
    + 'confident it was.</div>');
}

function disclose(title, count, body) {
  return '<details><summary>' + esc(title)
    + '<span class="n">' + esc(count) + '</span></summary>'
    + '<div class="dbody">' + body + '</div></details>';
}
