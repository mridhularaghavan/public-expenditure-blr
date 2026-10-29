// Bengaluru Road Histories — a map-first civic record.
//
// The map is the page. ONE panel floats on it: left on a desktop, a bottom
// sheet on a phone. It is either finding a road or reading one, never both,
// and there is no second surface anywhere.
//
// You find a road three ways: tap its line, search for it, or ask the page
// where you are. Inside a road: one sentence, then a timeline, oldest first.
// The evidence for an event - payments, segments, documents - lives inside
// that event and stays closed until asked for. How the road was identified
// sits at the foot, because it is a question about the record, not the road.

let ROADS = [], DOCS = {}, MONEY = {}, LEGEND = {}, CONTRACTS = {}, META = {};
let COVER = { works: 0, wards: 0, zones: 0, wardNames: [] };
// Paid road works with no line on the map, grouped by ward. Each ward gets
// one hollow marker at its centre: it says which ward, never which road.
let WARDWORKS = { wards: [] };
// The "Coming up" view: city road tenders with no contractor yet, one
// marker per 2025 ward. Tenders carry no coordinates, so a marker says
// which ward the tender names, never which road.
let UPCOMING = { wards: [], tenders: [], counts: {} };
let VIEW = (() => {
  try { return new URLSearchParams(location.search).get('view') === 'coming'
    ? 'coming' : 'done'; } catch (e) { return 'done'; }
})();
let upLayer = null, corpLayer = null, CORPS = [];
// Off by default, behind the "Ward only" chip: the map is about roads, and
// a ward marker is a weaker claim than a line. While on, the roads fade.
let showWards = false, wardLayer = null;
let map, groups = {}, lines = {}, casings = {}, home;

// Map mode. 'lines' draws every recorded segment, as the site always has.
// 'markers' draws one dot per road until the reader zooms in to LINE_ZOOM,
// because a dot claims less than a line: it says roughly where, not exactly
// which stretch. Set with ?map=markers, or the switch in the info strip.
let MAPMODE = (() => {
  try {
    const q = new URLSearchParams(location.search).get('map');
    if (q === 'lines' || q === 'markers') return q;
    return localStorage.getItem('map') === 'markers' ? 'markers' : 'lines';
  } catch (e) { return 'lines'; }
})();
const LINE_ZOOM = 16;
let dots = {}, lineGroups = {}, cluster = null;

// A count bubble. Size steps with the count; a violet ring when any road
// inside it is still under liability, the same meaning violet has elsewhere.
function clusterIcon(c) {
  const n = c.getChildCount();
  const s = n < 10 ? 30 : n < 100 ? 38 : n < 1000 ? 46 : 54;
  const live = c.getAllChildMarkers().some(m => m.options.liable);
  return L.divIcon({ className: 'roadcluster' + (live ? ' live' : ''),
    iconSize: [s, s],
    html: '<span>' + (n >= 1000 ? (n / 1000).toFixed(1) + 'k' : n) + '</span>' });
}

// Where a road's dot goes: the midpoint of the recorded segment nearest the
// middle of all of them. The dot always sits on a stretch BBMP recorded,
// never in the gap between two pieces of one road.
function dotPoint(r) {
  const mids = r.geometry.map(s => [(s.a[1] + s.b[1]) / 2, (s.a[0] + s.b[0]) / 2])
    .filter(p => isFinite(p[0]) && isFinite(p[1]));
  if (!mids.length) return null;
  const c = [mids.reduce((t, p) => t + p[0], 0) / mids.length,
             mids.reduce((t, p) => t + p[1], 0) / mids.length];
  return mids.reduce((b, p) => Math.hypot(p[0] - c[0], p[1] - c[1])
    < Math.hypot(b[0] - c[0], b[1] - c[1]) ? p : b);
}
let sel = null, savedView = null;
// Every road on the same work order as the one being read, highlighted on
// the map the instant the card opens. Cleared on Back to map.
let linkedRoads = new Set();
// Set only when the reader arrived at this road via a sibling-road link
// inside a work-order block, so Back can return them to that work order
// rather than stranding them at the whole-city map.
let navFrom = null;
let query = '', onlyRepeat = false, onlyLiable = false, showAll = false;
let here = null, located = false, nearby = [], hereMark = null, hereRing = null;
// True once the reader has taken charge of the map. The opening auto-frame
// must never fire after that.
let framed = false;

const $ = id => document.getElementById(id);
const esc = s => String(s == null ? '' : s)
  .replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

// A Road History sheet exists for drain work too, so a line on the map is not
// proof of road work. Works off the frozen road-job list carry a tag; say it.
const workTag = w => (w.road_list && w.road_list.tag)
  ? '<div class="ev-tag">' + esc(w.road_list.tag) + '</div>' : '';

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
// How a tender was tied to the work. A title match is a derived link, so the
// card says so plainly rather than presenting it as a printed key.
function tenderBasis(t) {
  const rec = t.portal === 'eproc' ? 'the old eProc tender record'
    : 'the KPPP tender record';
  if (t.source === 'work_orders' && /not printed/.test(t.method || ''))
    return 'Matched to ' + rec + ' by work name, the contractor paid being '
      + 'the tender’s recorded winner, and the date. The tender number is not printed on '
      + 'this job’s papers, so treat it as likely, not certain.';
  if (t.source === 'work_orders')
    return 'Tender number printed on this job’s own papers — work order or BoQ (read by a '
      + 'model from a scan) and found in ' + rec + '.'
      + (t.confidence === 'high' ? '' : ' The job number on that page did '
        + 'not confirm it, so treat it as likely, not certain.');
  if (t.method === 'title_match+notification_number')
    return 'Matched by work name to ' + rec + ', and confirmed by BBMP’s '
      + 'notification number, printed in both the tender and this job’s documents.';
  if (t.method === 'title_match')
    return 'Matched by work name to ' + rec + '. Not yet confirmed by a '
      + 'second source.';
  return 'Matched from this job’s own tender documents and checked against '
    + rec + '.';
}

// The contract layer for a work. contracts.json wins; where it has no tender,
// the tender build_roads.py took from work_orders.json fills the gap.
function contractOf(w) {
  const c = CONTRACTS[w.job_number] || {};
  return c.tender || !w.tender ? c : Object.assign({}, c, { tender: w.tender });
}

// The amount the selected contractor quoted on the tender portal. It is not
// the contract price: the signed agreement can be lower after negotiation,
// so where both exist the card shows both and names each for what it is.
function winningBid(c, w) {
  const q = c.tender && c.tender.quoted_bid;
  if (!q) return null;
  const pct = q.vs_estimate_pct;
  const side = pct === 0 ? 'at the tender estimate'
    : Math.abs(pct).toFixed(2) + '% ' + (pct > 0 ? 'above' : 'below')
      + ' the tender estimate';
  // A tender far larger than this work's sanction covered a package of
  // works; its bid is for the whole package, not this job.
  const pkg = w.sanctioned && q.tender_estimate > 1.5 * w.sanctioned;
  const agreed = c.contract_value && Math.abs(c.contract_value - q.amount) > 1
    ? ' The signed agreement is for a different amount, shown below.' : '';
  return ['Winning bid', money(q.amount)
    + '<div class="cut">The selected bid on the eProc tender, ' + side + '.'
    + (pkg ? ' This bid covers the whole package of works, not this job alone.'
        : agreed)
    + '</div>'];
}

const yr = d => d ? String(d).slice(0, 4) : '';
const monthYear = d => d
  ? FULLMON[+String(d).slice(5, 7) - 1] + ' ' + yr(d) : '';

const monthsBetween = (a, b) =>
  Math.round((new Date(b) - new Date(a)) / (1000 * 60 * 60 * 24 * 30.44));

// Two readings of the same gap. The lead sentence compares the whole set;
// the timeline marks the step from one entry to the next.
function spanWords(a, b) {
  const m = monthsBetween(a, b);
  if (m < 1) return 'within a month of each other';
  if (m === 1) return 'a month apart';
  if (m < 24) return m + ' months apart';
  return (m / 12).toFixed(1) + ' years apart';
}
function gapWords(a, b) {
  const m = monthsBetween(a, b);
  if (m < 1) return 'within the month';
  if (m === 1) return 'a month later';
  if (m < 24) return m + ' months later';
  return (m / 12).toFixed(1) + ' years later';
}

const dist = m => m < 950 ? Math.round(m / 5) * 5 + ' m'
  : (m / 1000).toFixed(1) + ' km';

// Field colours, read from the stylesheet so the map can never drift from
// the tokens.
const tok = n => getComputedStyle(document.documentElement)
  .getPropertyValue(n).trim();
let C_ROAD, C_REPEAT, C_LIABLE, C_SELECT, C_WASH, C_QUIET, C_LINKED;

Promise.all([
  fetch('data/roads.json').then(r => r.json()),
  fetch('data/documents.json').then(r => r.json()),
  fetch('data/contracts.json').then(r => r.json()).catch(() => ({ contracts: {} })),
  fetch('data/ward_works.json').then(r => r.json()).catch(() => ({ wards: [] })),
  fetch('data/upcoming_tenders.json').then(r => r.json())
    .catch(() => ({ wards: [], tenders: [], counts: {} })),
  fetch('data/corporations.json').then(r => r.json())
    .catch(() => ({ corporations: [] }))
]).then(([r, d, c, w, u, k]) => {
  CORPS = k.corporations || [];
  ROADS = r.roads; META = r; DOCS = d.documents; MONEY = d.money;
  LEGEND = d.slot_legend; CONTRACTS = c.contracts || {}; WARDWORKS = w;
  UPCOMING = u;
  init();
}).catch(e => {
  $('hint').innerHTML = '<b>Could not load the record.</b> ' + esc(e.message);
});

// ---------------------------------------------------------------- coverage

// What has actually been read, counted honestly. The build's own scope line
// double-counts: ward 150 is spelled three ways in the sheets, and two zones
// appear in both cases. A number quoted in a sentence has to be right.
const normal = s => String(s == null ? '' : s).toLowerCase()
  .replace(/[^a-z0-9]+/g, ' ').trim();

function measureCoverage() {
  const jobs = new Set(), wards = new Set(), zones = new Set(), names = [];
  let namedRoads = 0, dateFrom = null, dateTo = null;
  ROADS.forEach(r => {
    r.works.forEach(w => {
      jobs.add(w.job_number);
      if (w.work_order_date) {
        if (!dateFrom || w.work_order_date < dateFrom) dateFrom = w.work_order_date;
        if (!dateTo || w.work_order_date > dateTo) dateTo = w.work_order_date;
      }
    });
    if (r.ward_no != null) wards.add(String(r.ward_no));
    if (r.zone) zones.add(normal(r.zone));
    if (r.ward_name) names.push(r.ward_name);
    if ((r.identity || {}).method === 'bbmp_street_id') namedRoads++;
  });
  COVER = { works: jobs.size, wards: wards.size, zones: zones.size,
            wardNames: names, namedRoads, dateFrom, dateTo };
}

// --- The persistent About panel. Written once here, in the same voice as
// the rest of the card: state the consequence, say how a number was got,
// name the limitation rather than let a reader assume there isn't one.
function aboutHTML() {
  const roads = ROADS.length;
  const pctNamed = roads ? Math.round(COVER.namedRoads / roads * 100) : 0;
  return '<p>BBMP works on Bengaluru’s roads constantly, and it does file '
    + 'the paperwork — sanction, contractor, amount, completion. But it '
    + 'sits in scanned PDFs nobody reads end to end, so a resident asking '
    + '‘what happened on my road, and what did it cost’ has had no '
    + 'way to answer that. This site reads those records and lays them out '
    + 'by road, not by department form.</p>'

    + '<p>It converts BBMP’s <b>Road History Data Sheets</b> — the '
    + 'department’s own record of a work, filed as a scanned PDF — '
    + 'into a timeline per road: what was done, when, by which contractor, '
    + 'for how much, and the documents behind each figure.</p>'

    + '<div class="label">What this covers</div>'
    + '<p>' + roads + ' roads, carrying ' + COVER.works + ' public works, '
    + 'across ' + COVER.wards + ' wards and ' + COVER.zones + ' zones.'
    + (COVER.dateFrom ? ' Work order dates run from ' + monthYear(COVER.dateFrom)
        + ' to ' + monthYear(COVER.dateTo) + '.' : '')
    + ' A road missing here has not been read — that is not evidence no '
    + 'work happened on it.</p>'

    + '<div class="label">How roads and segments were matched</div>'
    + '<p>Each work’s sheet prints a street id twice: once for every '
    + 'street in the ward, and once for the one street the work was '
    + 'actually on. Only the second is used, and only when it agrees with '
    + 'the id printed on the segment itself. That happened for '
    + COVER.namedRoads + ' of ' + roads + ' roads (' + pctNamed + '%). The '
    + 'rest carry no BBMP street id and are grouped by geometry instead — '
    + 'stretches that sit on one line, not a confirmed named road — so '
    + 'their name is a best reading, not a certainty.</p>'

    + '<div class="warnnote">'
    + '<b>Important limits.</b> A work’s sanctioned and paid amounts are '
    + 'for the <b>whole work</b>, which can cover several roads — they '
    + 'are never this one road’s spend alone. Most works could not be '
    + 'matched to a KPPP tender record; an unmatched work is not evidence '
    + 'the tender never existed, only that the two systems do not print a '
    + 'shared key. Figures read off scans by a model are checked by '
    + 'arithmetic where possible, but are not an audit. Contractor PAN, GST '
    + 'and trade licence documents are excluded and never published.'
    + '</div>';
}

// --- What's built and what isn't, in the site's own words rather than a
// separate tracker only its maintainer can see. Kept short: a citizen
// opening this wants to know the state of the record, not a backlog.
function roadmapHTML() {
  return '<div class="label">Built</div>'
    + '<ul class="roadmap"><li>The road, not the work order, as the record’s '
    + 'core object — a citizen asks about a road, not a job number</li>'
    + '<li>' + ROADS.length + ' roads with a timeline of every work read '
    + 'on them, each with its budget head, defect liability, completion '
    + 'certificate, and the documents behind it</li></ul>'

    + '<div class="label">Next</div>'
    + '<ul class="roadmap">'
    + '<li>Scale the road model past the pilot it was built and tested on</li>'
    + '<li>The tender ↔ work join: all 20 Govindarajanagar pilot works now '
    + 'link, by work name, and 17 are confirmed by BBMP’s notification '
    + 'number. Scale this past the pilot</li>'
    + '<li>Move locations from ward-level to segment-level, citywide</li>'
    + '<li>Bring this map onto the corrected road model at full scale</li>'
    + '<li>Read the contents of Measurement Book, Quality Control and '
    + 'Completion Certificate documents — today they are classified '
    + 'but unread</li></ul>';
}

function openInfo(title, html) {
  $('aboutTitle').textContent = title;
  $('aboutBody').innerHTML = html;
  $('aboutOverlay').hidden = false;
}
function closeAbout() { $('aboutOverlay').hidden = true; }

// Is this locality one of the wards that has been read? Spellings vary
// between sheets - Bellandur, Bellanduru, Bollanduru are the same ward - so
// the test is containment either way, not equality.
function coveredWard(locality) {
  const q = normal(locality);
  if (!q) return null;
  const hit = COVER.wardNames.find(n => {
    const w = normal(n);
    return w && (w.includes(q) || q.includes(w));
  });
  if (!hit) return null;
  const works = new Set();
  ROADS.forEach(r => {
    const w = normal(r.ward_name);
    if (w && (w.includes(q) || q.includes(w)))
      r.works.forEach(x => works.add(x.job_number));
  });
  return { name: hit, works: works.size };
}

// ---------------------------------------------------------------- setup

// The city sits inside a circle. Outside the circle the map is hidden, as on
// a printed inset. Inside the circle but outside BBMP, a veil says "not BBMP,
// no data". The real BBMP edge stays as a dashed line, because the circle is
// a frame, not a boundary. All three sit in their own SVG pane, under the
// roads, so they never catch a click. It is decoration: if the file fails to
// load, the map works without it.
function fence() {
  map.createPane('fence').style.zIndex = 350;
  const svg = L.svg({ pane: 'fence', padding: 1 });
  fetch('data/bbmp_boundary.geojson').then(r => r.json()).then(f => {
    const edge = f.geometry.coordinates[0].map(p => [p[1], p[0]]);
    const lats = edge.map(p => p[0]), lngs = edge.map(p => p[1]);
    const c = [(Math.max(...lats) + Math.min(...lats)) / 2,
               (Math.max(...lngs) + Math.min(...lngs)) / 2];
    const k = Math.cos(c[0] * Math.PI / 180);
    // Radius: the farthest BBMP point, plus a margin of about 1.5 km.
    const r = Math.max(...edge.map(p =>
      Math.hypot(p[0] - c[0], (p[1] - c[1]) * k))) + .0135;
    const ring = [];
    for (let i = 0; i < 180; i++) {
      const t = i / 180 * 2 * Math.PI;
      ring.push([c[0] + r * Math.sin(t), c[1] + r * Math.cos(t) / k]);
    }
    const world = [[-89, -179], [-89, 179], [89, 179], [89, -179]];
    L.polygon([world, ring], { pane: 'fence', renderer: svg,
      interactive: false, stroke: false, fillColor: tok('--fence'),
      fillOpacity: 1, className: 'fence-mask' }).addTo(map);
    L.polygon([ring, edge], { pane: 'fence', renderer: svg,
      interactive: false, stroke: false, fillColor: tok('--veil'),
      fillOpacity: +tok('--veil-opacity') }).addTo(map);
    L.polygon(edge, { pane: 'fence', renderer: svg, interactive: false,
      fill: false, color: tok('--fence-edge'), weight: 1.25, opacity: .7,
      dashArray: '5 3', className: 'fence-edge' }).addTo(map);
  }).catch(() => {});
}

// --- Works located to their ward only. BBMP paid for them, but no Road
// History has been read, so the road is unknown. One hollow marker per ward,
// at its centre, counting works. Hollow, because it claims less than a dot:
// the ward, not the road. In both map modes, and never in the road clusters.
// Zoomed out, nearby wards merge into one hollow bubble that counts works;
// a click on it zooms in until it splits.
const wardIcon = (n, s) => L.divIcon({ className: 'wardmark', iconSize: [s, s],
  html: '<span>' + n + '</span>' });
const wardSize = n => n < 3 ? 26 : n < 10 ? 32 : n < 100 ? 40 : 48;

function wardMarkers() {
  if (!(WARDWORKS.wards || []).length) return;
  const wc = L.markerClusterGroup({ showCoverageOnHover: false,
    maxClusterRadius: 70, disableClusteringAtZoom: 14,
    iconCreateFunction: c => {
      const n = c.getAllChildMarkers().reduce((t, m) => t + m.options.works, 0);
      return wardIcon(n, wardSize(n));
    } });
  WARDWORKS.wards.forEach(w => {
    const n = w.works.length;
    wc.addLayer(L.marker(w.point, { works: n, keyboard: true,
        title: 'Ward ' + w.ward_no + ', ' + w.ward_name,
        icon: wardIcon(n, wardSize(n)) })
      .bindTooltip('<b>' + esc(w.ward_name) + '</b> · ' + n
        + (n > 1 ? ' works' : ' work') + ' · ' + money(w.gross)
        + '<br>Located to the ward only. The road is not yet known.')
      .on('click', () => openInfo(w.ward_name, wardHTML(w))));
  });
  wardLayer = wc;
  $('fWard').hidden = false;
}

function wardHTML(w) {
  const n = w.works.length;
  return '<p class="ward-sub">Ward ' + w.ward_no + ' · ' + w.ward_scheme
    + '-ward scheme</p>'
    + '<p>BBMP paid ' + money(w.gross) + ' for ' + n
    + (n > 1 ? ' road works' : ' road work') + ' in this ward. No Road History '
    + 'has been read for ' + (n > 1 ? 'them' : 'it') + ', so the road is not '
    + 'known. The marker sits at the centre of the ward, not on the road.</p>'
    + (w.method === 'ward_name_match'
      ? '<p class="ward-sub">' + esc(w.note.replace(/ The work's road is not known\.$/, ''))
        + ' The ward may not match that map’s ward exactly.</p>' : '')
    + '<ul class="ward-works">' + w.works.map(x => '<li>'
      + '<b>' + esc(x.title || x.job_number) + '</b>'
      + '<span>' + [money(x.gross) + ' paid', x.contractor && esc(x.contractor),
          'FY ' + x.fy, 'Job ' + x.job_number].filter(Boolean).join(' · ')
      + '</span></li>').join('') + '</ul>';
}

// --- Coming up. One filled marker per 2025 ward, counting the road tenders
// that name it and have no contractor yet. Nearby wards merge into one
// bubble when zoomed out.
const upIcon = (n, s) => L.divIcon({ className: 'upmark', iconSize: [s, s],
  html: '<span>' + n + '</span>' });

function upMarkers() {
  const uc = L.markerClusterGroup({ showCoverageOnHover: false,
    maxClusterRadius: 60, disableClusteringAtZoom: 14,
    iconCreateFunction: c => {
      const n = c.getAllChildMarkers().reduce((t, m) => t + m.options.n, 0);
      return upIcon(n, wardSize(n));
    } });
  UPCOMING.wards.forEach(w => {
    const n = w.tenders.length;
    uc.addLayer(L.marker([w.lat, w.lng], { n, keyboard: true,
        title: upTitle(w), icon: upIcon(n, wardSize(n)) })
      .bindTooltip('<b>' + esc(w.ward_name) + '</b> · ' + n + ' road tender'
        + (n > 1 ? 's' : '') + ' · ' + money(w.value_rs)
        + '<br>No contractor yet. Placed at the ward, not the road.')
      .on('click', () => openInfo(upTitle(w), upWardHTML(w))));
  });
  upLayer = uc;

  // The five corporations that issue the tenders: dashed outlines and a
  // name, so a reader can see whose wards these are.
  const cl = L.layerGroup();
  CORPS.forEach(c => {
    cl.addLayer(L.polyline(c.lines, { color: C_ROAD, weight: 2,
      opacity: .7, dashArray: '6 5', interactive: false }));
    cl.addLayer(L.marker(c.label, { interactive: false, keyboard: false,
      icon: L.divIcon({ className: 'corplabel', iconSize: [120, 18],
        html: esc(c.corporation) }) }));
  });
  corpLayer = cl;
}

const corpBounds = name => {
  const c = CORPS.find(x => x.corporation === name);
  return c ? L.latLngBounds(c.lines.flat()) : null;
};

// Who is issuing, and when. Two small tables above the ward list.
function upBreakup() {
  const B = UPCOMING.by_corporation || [], M = UPCOMING.months || [];
  const corps = B.filter(b => CORPS.some(c => c.corporation === b.corporation));
  const other = B.filter(b => corps.indexOf(b) === -1);
  const mon = m => MON[+m.slice(5) - 1];
  const tot = M.map((m, i) => B.reduce((t, b) => t + b.by_month[i], 0));
  const top = Math.max(1, ...tot);
  return '<div class="up-break"><div class="label">By corporation</div>'
    + '<table class="up-t"><tr><th></th><th>Tenders</th><th>Worth</th>'
    + '<th>On map</th></tr>'
    + corps.map(b => '<tr><td><button type="button" class="up-corp" data-c="'
      + esc(b.corporation) + '">' + esc(b.corporation) + '</button></td><td>'
      + b.tenders + '</td><td>' + money(b.value_rs) + '</td><td>' + b.placed
      + '</td></tr>').join('')
    + other.map(b => '<tr><td>' + esc(b.corporation) + '</td><td>' + b.tenders
      + '</td><td>' + money(b.value_rs) + '</td><td>' + b.placed + '</td></tr>').join('')
    + '</table>'
    + '<div class="label">By month published</div>'
    + '<table class="up-t up-m"><tr><th></th>'
    + corps.map(b => '<th>' + esc(b.corporation.slice(0, 1)) + '</th>').join('')
    + '<th>All</th><th></th></tr>'
    + M.map((m, i) => '<tr><td>' + mon(m) + '</td>'
      + corps.map(b => '<td' + (b.by_month[i] ? '' : ' class="z"') + '>'
        + b.by_month[i] + '</td>').join('')
      + '<td><b>' + tot[i] + '</b></td><td class="bar"><i style="width:'
      + Math.round(tot[i] / top * 100) + '%"></i></td></tr>').join('')
    + '</table><div class="cut">' + corps.map(b => esc(b.corporation.slice(0, 1))
      + ' ' + esc(b.corporation)).join(' · ') + '. Months are '
    + 'when the tender was published, 2026. October runs to the 23rd.</div>'
    + '<div class="label">Wards with the most tenders</div></div>';
}

const upTitle = w => w.ward_name + ', ward ' + w.ward_no;

function upTender(t) {
  return '<li><b>' + esc(t.title) + '</b><span>'
    + [esc(t.status_plain), t.value_rs && money(t.value_rs),
       'published ' + niceDate(t.published),
       t.num_calls > 1 && 'call ' + t.num_calls,
       esc(t.division || t.issuer)].filter(Boolean).join(' · ')
    + '</span><span>'
    + (t.place_confidence === 'medium'
      ? '<span class="tag">Matched by ward name only.</span> ' : '')
    + '<a href="' + esc(t.link) + '" target="_blank" rel="noopener">'
    + 'See the tender on TenderSir</a></span></li>';
}

function upWardHTML(w) {
  const n = w.tenders.length;
  return '<p class="ward-sub">Ward ' + w.ward_no + ' · ' + esc(w.corporation)
    + ' City Corporation · ' + esc(w.assembly) + ' constituency · 2025 ward map</p>'
    + '<p>' + n + (n > 1 ? ' road tenders name' : ' road tender names')
    + ' this ward, worth ' + money(w.value_rs) + ' in all. No contractor had '
    + 'been chosen as of ' + niceDate(UPCOMING.cutoff) + '. The tender does '
    + 'not give a location, so the marker sits at the centre of the ward.</p>'
    + '<ul class="ward-works">'
    + w.tenders.map(i => upTender(UPCOMING.tenders[i])).join('') + '</ul>'
    + '<p class="ward-sub">From KPPP, via TenderSir. Tenders published by '
    + niceDate(UPCOMING.cutoff) + ', in the 6 months before. Status read from '
    + 'the ' + niceDate(UPCOMING.file_date) + ' file.</p>';
}

function unplacedHTML() {
  const c = UPCOMING.counts, why = c.unplaced || {};
  const list = UPCOMING.tenders.filter(t => !t.place_method);
  return '<p>' + list.length + ' tenders could not be put on the map. '
    + 'They are real and still open; the title does not say which 2025 ward '
    + 'they are in.</p><ul class="ward-works">'
    + Object.keys(why).map(k => '<li><b>' + why[k] + '</b><span>' + esc(k)
      + '</span></li>').join('') + '</ul>'
    + '<ul class="ward-works">' + list.map(upTender).join('') + '</ul>';
}

function setView(v) {
  VIEW = v;
  $('vDone').setAttribute('aria-selected', String(v === 'done'));
  $('vComing').setAttribute('aria-selected', String(v === 'coming'));
  const coming = v === 'coming';
  $('field').hidden = coming;
  $('filters').hidden = coming;
  document.querySelectorAll('#legend .ldone').forEach(s => s.hidden = coming);
  $('legendComing').hidden = !coming;
  $('legendWard').hidden = coming || !showWards;
  $('legendNote').hidden = coming || MAPMODE !== 'markers';
  if (upLayer) map[coming ? 'addLayer' : 'removeLayer'](upLayer);
  if (corpLayer) map[coming ? 'addLayer' : 'removeLayer'](corpLayer);
  if (wardLayer && showWards) map[coming ? 'removeLayer' : 'addLayer'](wardLayer);
  try {
    const u = new URL(location.href);
    if (coming) u.searchParams.set('view', 'coming');
    else u.searchParams.delete('view');
    history.replaceState(null, '', u);
  } catch (e) {}
  apply();
}

function init() {
  C_ROAD = tok('--road'); C_REPEAT = tok('--repeat'); C_LIABLE = tok('--liable');
  C_SELECT = tok('--select'); C_WASH = tok('--select-wash');
  C_QUIET = tok('--gray-2'); C_LINKED = tok('--linked');
  measureCoverage();

  // The panel owns the top left, so zoom sits bottom right, above the legend.
  map = L.map('map', { zoomControl: false, attributionControl: true,
    zoomSnap: .5, preferCanvas: true, maxZoom: 20 });  // clustering needs a maxZoom
  L.control.zoom({ position: 'bottomright' }).addTo(map);
  map.attributionControl.setPrefix('');
  // OpenFreeMap "Liberty": blue water, green parks, pale roads. Free, with
  // no key and no account. It is a vector style, drawn by MapLibre inside
  // a Leaflet layer.
  const base = L.maplibreGL({ style: 'https://tiles.openfreemap.org/styles/liberty',
    attribution: '<a href="https://openfreemap.org">OpenFreeMap</a> &copy; <a href="https://www.openmaptiles.org/">OpenMapTiles</a> Data from <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
  }).addTo(map);
  // Repaint the land, water and parks in the site's own atlas colours.
  // The MapLibre map exists only once Leaflet has added the layer, and its
  // style can be repainted only once it has loaded.
  const repaint = gl => {
    const water = tok('--water'), land = tok('--land'), park = tok('--park');
    gl.getStyle().layers.forEach(l => {
      const src = l['source-layer'];
      if (l.type === 'background') gl.setPaintProperty(l.id, 'background-color', land);
      else if (l.type === 'fill' && src === 'water') gl.setPaintProperty(l.id, 'fill-color', water);
      else if (l.type === 'fill' && src === 'park') gl.setPaintProperty(l.id, 'fill-color', park);
      else if (l.type === 'fill' && /residential|suburb|neighbourhood/.test(l.id)) gl.setPaintProperty(l.id, 'fill-color', land);
      else if (l.type === 'line' && src === 'waterway') gl.setPaintProperty(l.id, 'line-color', water);
    });
  };
  const onGl = () => { const gl = base.getMaplibreMap();
    gl.isStyleLoaded() ? repaint(gl) : gl.once('load', () => repaint(gl)); };
  base.getMaplibreMap() ? onGl() : base.once('add', onGl);
  fence();
  const street = () => map.getContainer().classList.toggle('street', map.getZoom() >= 14);
  map.on('zoomend', street); street();

  if (MAPMODE === 'markers') {
    map.on('zoomend', paint);
    // Nearby dots merge into one count bubble; a click on it zooms in until
    // it splits. The bubble counts roads, not works.
    cluster = L.markerClusterGroup({ showCoverageOnHover: false,
      maxClusterRadius: 60, chunkedLoading: true, iconCreateFunction: clusterIcon });
  }

  const all = [];
  ROADS.forEach(r => {
    const g = L.layerGroup().addTo(map);
    const pts = r.geometry.map(s => [[s.a[1], s.a[0]], [s.b[1], s.b[0]]]);
    // Marker mode: the lines go in a group of their own, so paint() can take
    // them off the map when zoomed out, and the dot stands in for the road.
    const lg = MAPMODE === 'markers' ? L.layerGroup() : g;
    if (MAPMODE === 'markers') {
      lineGroups[r.road_id] = lg;
      const p = dotPoint(r);
      if (p) dots[r.road_id] = L.circleMarker(p, { radius: 4,
          liable: r.summary.dlp_status === 'ACTIVE' })
        .bindTooltip('<b>' + esc(r.name) + '</b> · ' + r.summary.n_works
          + (r.summary.n_works > 1 ? ' works' : ' work')
          + '<br>Approximate position. Zoom in for the recorded stretch.')
        .on('click', () => openRoad(r.road_id));
    }
    // Two lines per segment. The outer casing carries the state that is about
    // the contract - still liable, or chosen - and the inner line carries the
    // state that is about the road itself. Every casing of a road is drawn
    // before any of its lines, or a later segment's casing would paint over
    // an earlier segment's line where they meet.
    casings[r.road_id] = pts.map(p =>
      L.polyline(p, { interactive: false, lineCap: 'butt' }).addTo(lg));
    lines[r.road_id] = pts.map(p =>
      L.polyline(p, { lineCap: 'butt',
          dashArray: MAPMODE === 'markers' ? '6 4' : null })
        .bindTooltip('<b>' + esc(r.name) + '</b> · ' + r.summary.n_works
          + (r.summary.n_works > 1 ? ' works' : ' work')
          + (MAPMODE === 'markers' ? '<br>Straight line between the start and '
              + 'end points BBMP recorded.' : ''), { sticky: true })
        .on('click', () => openRoad(r.road_id))
        .addTo(lg));
    pts.forEach(p => { all.push(p[0], p[1]); });
    groups[r.road_id] = g;
  });

  if (cluster) cluster.addLayers(Object.values(dots));
  home = L.latLngBounds(all);
  // Frame the whole record on first paint. Leaflet measures itself before the
  // panel has finished laying out, so this has to run more than once - but a
  // requestAnimationFrame callback in a hidden or throttled tab can fire
  // minutes later, long after the reader has opened a road, and snap the map
  // back to the whole city. So framing stops the moment the reader takes over.
  const frame = () => {
    map.invalidateSize(false);
    if (framed || sel) return;
    map.fitBounds(home, pad());
  };
  frame();
  requestAnimationFrame(frame);
  setTimeout(frame, 400);
  setTimeout(() => { framed = true; }, 1500);
  map.on('dragstart', () => { framed = true; });
  window.addEventListener('resize', () => map.invalidateSize(false));
  paint();
  wardMarkers();
  upMarkers();
  $('vDone').onclick = () => setView('done');
  $('vComing').onclick = () => setView('coming');

  $('q').oninput = e => { query = e.target.value.trim(); apply(); };
  // Arriving from the discovery page's search: index.html?q=words.
  try {
    const q0 = (new URLSearchParams(location.search).get('q') || '').trim();
    if (q0) { $('q').value = q0; query = q0; apply(); }
  } catch (e) {}
  $('fRepeat').onclick = e => toggle(e.currentTarget, 'repeat');
  $('fLiable').onclick = e => toggle(e.currentTarget, 'liable');
  $('fAll').onclick = e => toggle(e.currentTarget, 'all');
  $('fWard').onclick = e => toggle(e.currentTarget, 'ward');
  $('locate').onclick = locate;
  $('back').onclick = handleBack;
  $('grab').onclick = () => $('panel').classList.toggle('tall');
  $('aboutBtn').onclick = () => openInfo('About this project', aboutHTML());
  $('roadmapLink').onclick = e => {
    e.preventDefault();
    openInfo('Public roadmap', roadmapHTML());
  };
  // No feedback destination decided yet — inert rather than a dead link
  // to nowhere. Swap for a real address or form and this guard goes.
  $('feedbackLink').onclick = e => e.preventDefault();
  // Shows the design in use, not the one a click would switch to. With no
  // road open there is no card to redraw, so say where to look.
  const dl = $('designLink');
  const label = () => {
    dl.innerHTML = 'Card design <b>v' + DESIGN + '</b> · switch to v'
      + (DESIGN % 3 + 1);
  };
  label();
  dl.onclick = e => {
    e.preventDefault();
    DESIGN = DESIGN % 3 + 1;
    try { localStorage.setItem('design', String(DESIGN)); } catch (err) {}
    label();
    if (sel) { openRoad(sel, navFrom); return; }
    dl.innerHTML = 'Card design <b>v' + DESIGN + '</b> · open any road to see it';
    clearTimeout(dl._t);
    dl._t = setTimeout(label, 3500);
  };
  // The map switch redraws every road, so it reloads rather than rebuilding
  // 6,000 layers in place.
  const ml = $('mapLink');
  ml.innerHTML = 'Map <b>' + MAPMODE + '</b> · switch to '
    + (MAPMODE === 'markers' ? 'lines' : 'markers');
  ml.onclick = e => {
    e.preventDefault();
    const next = MAPMODE === 'markers' ? 'lines' : 'markers';
    try { localStorage.setItem('map', next); } catch (err) {}
    const u = new URL(location.href);
    u.searchParams.set('map', next);
    location.href = u.toString();
  };
  $('legendNote').hidden = MAPMODE !== 'markers';
  $('aboutClose').onclick = closeAbout;
  $('aboutOverlay').onclick = e => { if (e.target.id === 'aboutOverlay') closeAbout(); };
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && !$('aboutOverlay').hidden) { closeAbout(); return; }
    if (e.key === 'Escape' && sel) backToMap();
  });
  keyboardLift();

  if (VIEW === 'coming') setView('coming'); else apply();
}

// On a phone the panel is anchored to the bottom, which is exactly where the
// on-screen keyboard appears. Lift the panel by however much the keyboard
// covers, so the field you are typing into stays visible.
function keyboardLift() {
  const vv = window.visualViewport;
  if (!vv) return;
  const panel = $('panel');
  const move = () => {
    if (window.innerWidth > 880) { panel.style.transform = ''; return; }
    const covered = window.innerHeight - (vv.height + vv.offsetTop);
    panel.style.transform = covered > 80
      ? 'translateY(-' + Math.round(covered) + 'px)' : '';
  };
  vv.addEventListener('resize', move);
  vv.addEventListener('scroll', move);
}

// Leave room for the panel, so a fitted road is never hidden under it. Both
// sides are shrunk together if they would not leave the map at least 80px to
// draw in: Leaflet silently declines to fit bounds whose padding exceeds the
// map's own size, and the view then does not move at all.
function pad() {
  const sz = map.getSize();
  const share = (a, b, total) => {
    if (a + b <= total - 80) return [Math.round(a), Math.round(b)];
    const k = Math.max(0, total - 80) / (a + b);
    return [Math.max(8, Math.round(a * k)), Math.max(8, Math.round(b * k))];
  };
  const panel = $('panel');
  // Decide by the map's own width, not the window's: during a resize the two
  // disagree, and that is exactly when this goes wrong.
  if (sz.x <= 880) {
    const v = share(16, (panel.offsetHeight || sz.y * .5) + 12, sz.y);
    return { paddingTopLeft: [16, v[0]], paddingBottomRight: [16, v[1]] };
  }
  const h = share((panel.offsetWidth || 420) + 28, 16, sz.x);
  return { paddingTopLeft: [h[0], 32], paddingBottomRight: [h[1], 32] };
}

// Fit the map to bounds, leaving room for the panel.
//
// On a phone the panel animates its height, so its size is not final at the
// moment a road is opened. Measuring the padding then fits the map to a box
// that no longer exists - and when the half-settled padding happens to exceed
// the map, Leaflet declines the fit outright and the view does not move at
// all. So on a phone the fit waits for the transition to finish.
function fitTo(b, maxZoom) {
  if (!b) return;
  framed = true;
  const go = () => {
    map.stop();
    map.fitBounds(b, Object.assign({ maxZoom: maxZoom || 18 }, pad()));
  };
  if (window.innerWidth <= 880) setTimeout(go, 240); else go();
}

function toggle(btn, which) {
  const on = btn.getAttribute('aria-pressed') !== 'true';
  btn.setAttribute('aria-pressed', on);
  if (which === 'repeat') onlyRepeat = on;
  if (which === 'liable') onlyLiable = on;
  if (which === 'all') showAll = on;
  if (which === 'ward') {
    showWards = on;
    if (wardLayer) map[on ? 'addLayer' : 'removeLayer'](wardLayer);
    $('legendWard').hidden = !on;
  }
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

    const linked = !chosen && sel && linkedRoads.has(r.road_id);

    if (chosen) {
      line = { color: C_SELECT, weight: 7, opacity: 1 };
      // A chosen road that is still under liability keeps its violet casing,
      // because that fact outranks the fact that you tapped it.
      cas = { color: liable ? C_LIABLE : C_WASH, weight: 15, opacity: 1 };
    } else if (linked) {
      // On the same work order as the road being read. Secondary to it,
      // but never folded into the quiet, dimmed-out rest of the map - the
      // whole point of this state is that it is not "the rest". It is a
      // mid gray, so it never looks the same as the road being read.
      line = { color: C_LINKED, weight: 4, opacity: 1 };
      cas = { color: C_WASH, weight: 8, opacity: .9 };
    } else if (sel || showWards) {
      // One road is being read, or the ward markers are on. Every other
      // road steps back.
      line = { color: C_QUIET, weight: 2, opacity: .5 };
      cas = { opacity: 0 };
    } else {
      line = { color: rep ? C_REPEAT : C_ROAD, weight: rep ? 5 : 3, opacity: 1 };
      cas = liable ? { color: C_LIABLE, weight: (rep ? 5 : 3) + 8, opacity: 1 }
                   : { opacity: 0 };
    }
    if (MAPMODE === 'markers') {
      // Zoomed out, a road is one dot. Zoomed in - or once chosen - it is the
      // stretch BBMP recorded. Never both, so a road is never counted twice.
      const near = chosen || map.getZoom() >= LINE_ZOOM;
      const g = groups[r.road_id], lg = lineGroups[r.road_id], dot = dots[r.road_id];
      if (near && !g.hasLayer(lg)) g.addLayer(lg);
      if (!near && g.hasLayer(lg)) g.removeLayer(lg);
      if (dot) {
        if (!near) dot.setStyle(linked
          ? { radius: 5, color: C_WASH, weight: 1.5, fillColor: C_LINKED, fillOpacity: 1 }
          : sel || showWards ? { radius: 3, color: C_QUIET, weight: 0, fillColor: C_QUIET, fillOpacity: .5 }
          : { radius: rep ? 5 : 4, color: liable ? C_LIABLE : C_WASH,
              weight: liable ? 3 : 1.5, fillColor: rep ? C_REPEAT : C_ROAD,
              fillOpacity: 1 });
      }
    }
    (lines[r.road_id] || []).forEach(l => l.setStyle(line));
    (casings[r.road_id] || []).forEach(c => c.setStyle(cas));
    if (chosen) {
      (casings[r.road_id] || []).forEach(c => c.bringToFront());
      (lines[r.road_id] || []).forEach(l => l.bringToFront());
    }
  });
  // The dots, bubbles included, live in one cluster layer: on the map only
  // while zoomed out.
  if (cluster) {
    const far = map.getZoom() < LINE_ZOOM;
    if (far && !map.hasLayer(cluster)) map.addLayer(cluster);
    if (!far && map.hasLayer(cluster)) map.removeLayer(cluster);
  }
}

// ---------------------------------------------------------------- finding

function passes(r) {
  if (VIEW === 'coming') return false;
  if (onlyRepeat && r.summary.n_works < 2) return false;
  if (onlyLiable && r.summary.dlp_status !== 'ACTIVE') return false;
  if (!query) return true;
  const q = query.toLowerCase();
  return [r.road_id, r.name, r.ward_name, r.zone, 'ward ' + r.ward_no]
    .concat(r.summary.contractor_aliases || r.summary.contractors,
      r.summary.work_types,
      r.works.map(w => w.job_number),
      r.works.flatMap(w => w.segments_here.map(s => s.frm + ' ' + s.to)))
    .join(' ').toLowerCase().includes(q);
}

// apply() is the one place that decides what is on the map and what, if
// anything, is listed. Nothing is listed unless it was asked for.
function apply() {
  const vis = ROADS.filter(passes);
  const ids = new Set(vis.map(r => r.road_id));
  // Bubbles count only what passes the search and filters.
  if (cluster) {
    cluster.clearLayers();
    cluster.addLayers(vis.map(r => dots[r.road_id]).filter(Boolean));
  }
  ROADS.forEach(r => {
    const on = ids.has(r.road_id);
    if (on && !map.hasLayer(groups[r.road_id])) groups[r.road_id].addTo(map);
    if (!on && map.hasLayer(groups[r.road_id])) map.removeLayer(groups[r.road_id]);
  });
  paint();
  renderHint(vis);
  renderResults(vis);
  setFill();
}

// How much of the screen the panel should take on a phone.
function setFill() {
  $('panel').dataset.fill = sel ? 'record'
    : ($('results').hidden ? 'none' : 'results');
}

function renderHint(vis) {
  if (VIEW === 'coming') {
    const c = UPCOMING.counts || {};
    const off = (c.tenders || 0) - (c.placed || 0);
    $('hint').innerHTML = '<b>' + (c.tenders || 0) + ' road tenders</b> with no '
      + 'contractor yet, worth <b>' + money(c.value_rs) + '</b>. Published in '
      + 'the 6 months to ' + niceDate(UPCOMING.cutoff) + '. Each marker is a '
      + 'ward, not a road: the tenders do not give a location. '
      + (off ? '<a href="#" id="unplaced">' + off + ' could not be placed</a>.' : '');
    const a = $('unplaced');
    if (a) a.onclick = e => { e.preventDefault();
      openInfo('Not on the map', unplacedHTML()); };
    return;
  }
  if (showWards && !(query || onlyRepeat || onlyLiable || showAll || located)) {
    const c = WARDWORKS.counts || {};
    $('hint').innerHTML = '<b>' + Number(c.placed_at_ward).toLocaleString('en-IN')
      + ' paid road works</b> in '
      + c.wards + ' wards have no Road History yet. Each marker sits at the '
      + 'centre of a ward, not on the road. Tap one for its works.';
    return;
  }
  if (query || onlyRepeat || onlyLiable || showAll || located) {
    $('hint').innerHTML = '<b>' + vis.length + '</b> of ' + ROADS.length
      + ' roads shown';
    return;
  }
  // Two lengths of the same fact. A phone gets the short one; there is no
  // room on a phone for a paragraph above the map.
  $('hint').innerHTML =
    '<span class="wide"><b>' + ROADS.length + ' roads</b> carrying '
    + COVER.works + ' public works, in ' + COVER.wards + ' wards across '
    + COVER.zones + ' zones. '
    + (META.counts || {}).roads_with_more_than_one_work
    + ' have been worked on more than once.'
    + '<br>Tap a road on the map, search, or use your location.</span>'
    + '<span class="narrow"><b>' + ROADS.length + ' roads</b>, '
    + COVER.works + ' public works. Tap one, or search.</span>';
}

function renderResults(vis) {
  const box = $('results');
  if (VIEW === 'coming' && !sel) {
    const ws = UPCOMING.wards.slice().sort((a, b) =>
      b.tenders.length - a.tenders.length || b.value_rs - a.value_rs);
    box.hidden = false;
    box.innerHTML = upBreakup() + '<ul class="up-wards">' + ws.map((w, i) =>
      '<li><button type="button" data-i="' + i + '"><b>' + esc(w.ward_name)
      + '</b><span>' + w.tenders.length + ' · ' + money(w.value_rs)
      + '</span></button></li>').join('') + '</ul>';
    box.querySelectorAll('.up-corp').forEach(b => b.onclick = () =>
      fitTo(corpBounds(b.dataset.c)));
    box.querySelectorAll('.up-wards button').forEach(b => b.onclick = () => {
      const w = ws[+b.dataset.i];
      framed = true;
      map.setView([w.lat, w.lng], 15);
      openInfo(upTitle(w), upWardHTML(w));
    });
    return;
  }
  const asked = query || onlyRepeat || onlyLiable || showAll || located;
  if (!asked || sel) { box.hidden = true; box.innerHTML = ''; return; }

  let head, list;
  if (query) {
    head = headBlock('Matching “' + esc(query) + '”',
      vis.length + (vis.length === 1 ? ' road' : ' roads'), false, vis.length > 0);
    list = vis.slice().sort(byWeight);
  } else if (located && !onlyRepeat && !onlyLiable && !showAll) {
    const near = nearby.filter(n => vis.indexOf(n.r) !== -1);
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
  box.querySelectorAll('.hit').forEach(el =>
    el.onclick = () => openRoad(el.dataset.r));

  // Moving the map is the reader's decision, not a side effect of typing. So
  // offer it as one action rather than re-fitting on every keystroke.
  const fitBtn = box.querySelector('.fitbtn');
  if (fitBtn) fitBtn.onclick = () => {
    const pts = list.flatMap(r => r.geometry
      .flatMap(g => [[g.a[1], g.a[0]], [g.b[1], g.b[0]]]));
    if (!pts.length) return;
    fitTo(L.latLngBounds(pts), 17);
  };
}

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

// ------------------------------------------------- roads people ask for

// The roads a citizen actually types. None of them has been read yet, and
// "Nothing matches" makes that look like a broken site rather than a limit of
// the record.
//
// Each entry names LOCALITIES, never a ward number. Bengaluru has run three
// ward schemes - 198, 225 and 243 - and a ward number without its scheme is
// meaningless, so a number here would be a false precision.
//
// `name` is the road's name and the only thing ever shown. `typed` holds
// spellings people actually enter, including common misspellings; they are
// search keys, never labels.
const WELL_KNOWN = [
  { name: 'MG Road', typed: ['mahatma gandhi road'], where: ['Shantala Nagar'], zone: 'East' },
  { name: 'Brigade Road', typed: [], where: ['Shantala Nagar'], zone: 'East' },
  { name: 'Church Street', typed: [], where: ['Shantala Nagar'], zone: 'East' },
  { name: 'Commercial Street', typed: [], where: ['Shivajinagar'], zone: 'East' },
  { name: 'Cunningham Road', typed: [], where: ['Vasanth Nagar'], zone: 'East' },
  { name: 'Residency Road', typed: [], where: ['Shantala Nagar'], zone: 'East' },
  { name: 'Richmond Road', typed: [], where: ['Shantala Nagar'], zone: 'East' },
  { name: 'Infantry Road', typed: [], where: ['Shivajinagar'], zone: 'East' },
  { name: 'Queens Road', typed: [], where: ['Vasanth Nagar'], zone: 'East' },
  { name: 'Indiranagar 100 Feet Road', typed: ['indranagar 100 feet',
      'indiranagar 100 ft', '100 feet road indiranagar', 'cmh 100 feet'],
    where: ['Indiranagar'], zone: 'East' },
  { name: 'CMH Road', typed: ['chinmaya mission hospital road'],
    where: ['Indiranagar'], zone: 'East' },
  { name: 'Old Airport Road', typed: ['hal airport road'],
    where: ['Domlur', 'HAL Airport'], zone: 'East' },
  { name: 'Koramangala 80 Feet Road', typed: ['koramangala 80 ft'],
    where: ['Koramangala'], zone: 'South' },
  { name: 'Sarjapur Road', typed: [], where: ['Bellandur', 'HSR Layout'],
    zone: 'Mahadevapura' },
  { name: 'Bannerghatta Road', typed: [], where: ['Bilekahalli', 'JP Nagar'],
    zone: 'Bommanahalli' },
  { name: 'Hosur Road', typed: [], where: ['Bommanahalli'], zone: 'Bommanahalli' },
  { name: 'Outer Ring Road', typed: ['orr'], where: ['Bellandur', 'Marathahalli'],
    zone: 'several zones' },
  { name: 'Old Madras Road', typed: [], where: ['K R Pura', 'Ramamurthy Nagar'],
    zone: 'Mahadevapura' },
  { name: 'Bellary Road', typed: ['hebbal road'], where: ['Sanjay Nagar', 'Hebbal'],
    zone: 'East' },
  { name: 'Jayanagar 4th Block', typed: [], where: ['Jayanagar'], zone: 'South' },
  { name: 'Kanakapura Road', typed: [], where: ['Uttarahalli', 'Padmanabhanagar'],
    zone: 'South' },
  { name: 'Mysore Road', typed: [], where: ['Nayandahalli', 'Rajarajeshwari Nagara'],
    zone: 'RR Nagara' },
  { name: 'Magadi Road', typed: [], where: ['Kamakshipalya', 'Vijayanagar'],
    zone: 'West' },
  { name: 'Tumkur Road', typed: ['tumakuru road'], where: ['Yeshwanthpur', 'Peenya'],
    zone: 'Dasarahalli' }
];

// Strip the words that appear in every road name, so "MG Road" and "mg rd"
// reduce to the same thing.
const core = s => normal(s)
  .replace(/\b(road|rd|street|st|main|cross|layout|stage|block|nagar)\b/g, ' ')
  .replace(/\s+/g, ' ').trim();

function wellKnown(q) {
  const qc = core(q);
  if (qc.length < 2) return null;
  const qt = qc.split(' ');
  for (const e of WELL_KNOWN) {
    for (const label of [e.name].concat(e.typed)) {
      const lc = core(label);
      if (!lc) continue;
      if (qc.includes(lc) || (qc.length >= 4 && lc.includes(qc))) return e;
      // Tolerate one misspelt token: a query of "indranagar 100 feet" still
      // shares "100" and "feet" with "indiranagar 100 feet".
      const lt = lc.split(' ');
      if (lt.length > 1 && lt.filter(t => qt.includes(t)).length >= 2) return e;
    }
  }
  return null;
}

// An empty result is a finding, not a dead end. Say what it means.
function nothingWords() {
  // Say which filters emptied the list. A search that finds nothing only
  // because a filter is on must never read as a statement about the city.
  const on = [query ? '“' + esc(query) + '”' : null,
    onlyRepeat ? 'worked twice' : null, onlyLiable ? 'still liable' : null]
    .filter(Boolean);
  if (on.length > 1 || (query && (onlyRepeat || onlyLiable)))
    return '<p><b>No road matches all of: ' + on.join(', ') + '.</b> '
      + 'Turn a filter off to see more.</p>';
  if (onlyLiable) {
    if (ROADS.some(r => r.summary.dlp_status === 'ACTIVE'))
      return '<p><b>No road in this view still has a contractor answerable '
        + 'for defects.</b></p>';
    const today = new Date().toISOString().slice(0, 10);
    const last = ROADS.flatMap(r => r.works.map(w => w.dlp_to))
      .filter(d => d && d <= today).sort().pop();
    return '<p><b>No road here still has a contractor answerable for '
      + 'defects.</b>' + (last ? ' The last defect liability period ended on '
        + niceDate(last) + '.' : '') + '</p>';
  }
  if (onlyRepeat) return '<p><b>No road in this view has been worked on more '
    + 'than once.</b></p>';

  if (query) {
    const known = wellKnown(query);
    let body;
    if (known) {
      const cov = known.where.map(coveredWard).filter(Boolean)[0];
      body = cov
        ? '<p><b>' + esc(known.name) + ' is a real road. No work on it has '
          + 'been read yet.</b></p><p>' + esc(cov.name) + ' is in this record, '
          + 'with ' + cov.works + (cov.works === 1
              ? ' work read there — but it is not on '
              : ' works read there — but none of them is on ')
          + esc(known.name) + '.</p>'
        : '<p><b>' + esc(known.name) + ' is a real road. This record does not '
          + 'reach it yet.</b></p><p>It runs through '
          + esc(known.where.join(' and ')) + ', in ' + esc(known.zone)
          + (/zone/.test(known.zone) ? '' : ' zone')
          + '. No BBMP road history sheet from there has been read.</p>';
    } else {
      body = '<p>Nothing matches <b>“' + esc(query) + '”</b>.</p>'
        + '<p>Try a ward name, a contractor, or a job number such as '
        + '150-21-000015.</p>';
    }
    return body + '<p class="foot-note">' + COVER.works + ' works read, across '
      + COVER.wards + ' wards. A road missing here has not been read. That is '
      + 'not evidence that no work happened on it.</p>';
  }
  return '<p>No roads to show.</p>';
}

// ---------------------------------------------------------------- location

function locate() {
  const b = $('locate');
  if (!navigator.geolocation) {
    b.textContent = 'Location unavailable';
    $('results').hidden = false;
    $('results').innerHTML = headBlock('Location',
      'This browser will not share a location. Search for a road instead.', true);
    setFill();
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
    apply();
    if (nearby.length) {
      fitTo(L.latLngBounds([[here.lat, here.lng]].concat(
        nearby.slice(0, 4).flatMap(n => n.r.geometry.flatMap(
          s => [[s.a[1], s.a[0]], [s.b[1], s.b[0]]])))), 17);
    } else {
      framed = true;
      map.stop();
      map.setView([here.lat, here.lng], 15);
    }
  }, err => {
    b.dataset.state = ''; b.textContent = 'Use my location';
    $('results').hidden = false;
    $('results').innerHTML = headBlock('Location',
      err.code === 1 ? 'You did not allow location. Search for a road instead.'
        : 'Your location could not be read. Search for a road instead.', true);
    setFill();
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
    'No recorded road within 2 km of you. This record covers ' + COVER.wards
    + ' wards so far.');
  if (here.acc <= 25 && near[0].d <= 20)
    return headBlock('You are on ' + esc(near[0].r.name),
      'Your location is good to about ±' + acc + ' m, and this road runs '
      + 'under it. Other roads near you follow.', false, true);
  return headBlock('Roads near you',
    'Your location is good to about ±' + acc + ' m'
    + (acc > 60 ? ', which is a neighbourhood rather than a road. '
        + 'These are the nearest recorded roads.'
      : '. These are the nearest recorded roads, nearest first.'), false, true);
}

// Metres from a point to a road, taken as the nearest of its segments. Local
// flat-earth projection: at this latitude the error is far below the accuracy
// of the fix being compared against.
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

// ---------------------------------------------------------------- record

const boundsOf = r => r.geometry.length
  ? L.latLngBounds(r.geometry.flatMap(s => [[s.a[1], s.a[0]], [s.b[1], s.b[0]]]))
  : null;

// --- A work order is not the same thing as a road. 107 of 122 works in
// this set touch more than one road - one touches 37 - and until now a
// reader reading one road had no way to see the others the same work
// covers. Cheap to compute: every road already carries the full works
// array in memory. The current road is included, not filtered out: the
// point of the block below is to show the whole set the reader is
// implicitly part of, not just "the others".
function roadsOnWork(jobNumber) {
  return ROADS.filter(r => r.works.some(w => w.job_number === jobNumber))
    .map(r => ({ road_id: r.road_id, name: r.name, ward_no: r.ward_no,
      ward_name: r.ward_name }));
}

// 'Asphalting' names the tick box, not the project. The work order names
// what was actually executed. Where that work order also touches other
// roads - true for 107 of 122 works, one touches 37 - that is one of this
// record's most distinctive findings, so it is a first-class block on the
// card: stated in plain English, every road in the set listed (the current
// one included, marked as such), and a map action rather than a chip that
// reads like a filter.
function workGroupBlock(w, r) {
  const lede = (w.work_order_no ? '<b>' + esc(w.work_order_no) + '</b>: ' : '')
    + esc(w.work_name);
  const all = roadsOnWork(w.job_number);
  if (all.length < 2) return '<p class="note">' + lede + '</p>';

  const rows = all.slice().sort((a, b) => (a.road_id === r.road_id ? -1
    : b.road_id === r.road_id ? 1 : a.name.localeCompare(b.name)));

  return '<div class="workgroup"><div class="wg-lede">' + lede + '</div>'
    + '<div class="wg-note"><b>This work order covered ' + all.length
    + ' roads.</b> The amounts below apply to the complete work order, '
    + 'not only this road.</div>'
    + '<ul class="wg-list">' + rows.map(x => {
        const mine = x.road_id === r.road_id;
        return '<li class="wg-item' + (mine ? ' current' : '') + '">'
          + '<i class="wg-dot"></i>'
          + (mine ? '<span class="wg-name">' + esc(x.name) + '</span>'
              : '<a class="wg-link" data-road="' + esc(x.road_id)
                + '" data-job="' + esc(w.job_number) + '">' + esc(x.name)
                + '</a>')
          + '<span class="wg-meta">' + (mine ? 'Current road'
              : 'Ward ' + esc(x.ward_no || '?')) + '</span></li>';
      }).join('') + '</ul>'
    + '<button class="wg-showall" type="button" data-job="' + esc(w.job_number)
    + '">Show all ' + all.length + ' on map</button></div>';
}

// `from` is set only when the reader arrived here via a sibling-road link
// inside a work-order block: { roadId, roadName, jobNumber, workOrderLabel }.
// Any other way in - a map click, a search hit, "near me" - passes nothing,
// which is what lets Back fall back to "Back to map".
function openRoad(id, from) {
  const r = ROADS.find(x => x.road_id === id);
  if (!r) return;
  // Remember where the reader was, so Back to map returns them there and not
  // to the whole city.
  if (!sel) savedView = { center: map.getCenter(), zoom: map.getZoom() };
  sel = id;
  navFrom = from || null;

  // Every road on the same work order as this one, highlighted together the
  // instant the card opens - this does not wait for a click, because the
  // relationship is the point, not a detail to be found.
  linkedRoads = new Set();
  r.works.forEach(w => {
    const all = roadsOnWork(w.job_number);
    if (all.length > 1) all.forEach(x => linkedRoads.add(x.road_id));
  });

  $('finder').hidden = true;
  $('results').hidden = true;
  const rec = $('record');
  rec.hidden = false;
  rec.innerHTML = roadView(r);
  rec.querySelectorAll('.csvbtn:not(.more)').forEach(b =>
    b.onclick = () => downloadCSV(b.dataset.road));
  if (DESIGN === 3) {
    showLayers(rec, id, layerDepth[id] || 1);
    rec.querySelectorAll('.more').forEach(b => b.onclick = () => {
      const l = +b.dataset.l;
      showLayers(rec, id, l);
      const at = l === 1 ? null : rec.querySelector('.layer[data-l="' + l + '"]');
      if (at) at.scrollIntoView({ block: 'start', behavior: 'smooth' });
      else $('panelScroll').scrollTop = 0;
    });
  }
  $('panel').dataset.mode = 'read';
  $('panel').classList.remove('tall');
  $('panelScroll').scrollTop = 0;
  setFill();
  updateBack();

  rec.querySelectorAll('.jump').forEach(j => j.onclick = () => {
    const g = r.geometry[+j.dataset.i];
    fitTo(L.latLngBounds([[g.a[1], g.a[0]], [g.b[1], g.b[0]]]));
  });
  rec.querySelectorAll('.wg-link').forEach(a => a.onclick = e => {
    e.preventDefault();
    const w = r.works.find(x => x.job_number === a.dataset.job);
    openRoad(a.dataset.road, { roadId: r.road_id, roadName: r.name,
      jobNumber: a.dataset.job,
      workOrderLabel: (w && w.work_order_no) || a.dataset.job });
  });
  // The primary action on a work-order block: fit the map to every road it
  // touches, not just navigate to one of them.
  rec.querySelectorAll('.wg-showall').forEach(b => b.onclick = () => {
    const set = roadsOnWork(b.dataset.job);
    linkedRoads = new Set(set.map(x => x.road_id));
    paint();
    const pts = set.flatMap(x => {
      const road = ROADS.find(y => y.road_id === x.road_id);
      return road ? road.geometry.flatMap(g => [[g.a[1], g.a[0]], [g.b[1], g.b[0]]]) : [];
    });
    if (pts.length) fitTo(L.latLngBounds(pts), 17);
  });
  rec.querySelectorAll('.crumb-back').forEach(b => b.onclick = returnToWorkOrder);

  paint();
  // A few roads have no coordinate that passed its length check, so there is
  // nothing to fit to. fitTo leaves the map where it was rather than throwing.
  fitTo(boundsOf(r));
}

function backToMap() {
  sel = null;
  linkedRoads = new Set();
  navFrom = null;
  $('record').hidden = true;
  $('record').innerHTML = '';
  $('finder').hidden = false;
  $('panel').dataset.mode = 'browse';
  $('panel').classList.remove('tall');
  paint();
  apply();
  $('panelScroll').scrollTop = 0;
  map.stop();
  if (savedView) map.setView(savedView.center, savedView.zoom);
  savedView = null;
}

// The back control names where it actually returns to. Arriving at a road
// through a sibling-road link should not strand the reader at the whole
// city map when they only meant to glance at the other end of one work
// order.
function updateBack() {
  const t = $('back').querySelector('.backtxt');
  if (t) t.textContent = navFrom ? 'Back to this work order' : 'Back to map';
}

function handleBack() {
  if (navFrom) returnToWorkOrder(); else backToMap();
}

function returnToWorkOrder() {
  if (!navFrom) { backToMap(); return; }
  const from = navFrom;
  openRoad(from.roadId);
  // Land back on the specific work, not just the road it lives on.
  requestAnimationFrame(() => {
    const el = $('record').querySelector(
      '.ev[data-job="' + from.jobNumber.replace(/"/g, '') + '"]');
    if (!el) return;
    el.scrollIntoView({ block: 'start', behavior: 'smooth' });
    el.classList.add('flash');
    setTimeout(() => el.classList.remove('flash'), 1200);
  });
}

// --- Do two works on one road cover the same stretch? Each segment is the
// straight line between the two points BBMP recorded. Walk one segment in
// 2 m steps and count the length that lies within OVERLAP_TOL_M of any
// segment of the other work. The tolerance absorbs GPS error and road
// width; the minimum stops two roads that merely touch at a junction from
// counting as a shared stretch.
const OVERLAP_TOL_M = 12, OVERLAP_MIN_M = 20;

function sharedMetres(w1, w2) {
  const A = w1.segments_here || [], B = w2.segments_here || [];
  if (!A.length || !B.length) return 0;
  const kx = 111320 * Math.cos(A[0].a[1] * Math.PI / 180), ky = 110540;
  const xy = p => [p[0] * kx, p[1] * ky];
  const toSeg = (p, s) => {
    const [ax, ay] = xy(s.a), [bx, by] = xy(s.b), [px, py] = p;
    const dx = bx - ax, dy = by - ay, L2 = dx * dx + dy * dy;
    const t = L2 ? Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / L2)) : 0;
    return Math.hypot(px - (ax + t * dx), py - (ay + t * dy));
  };
  let shared = 0;
  for (const s of A) {
    const [ax, ay] = xy(s.a), [bx, by] = xy(s.b);
    const len = Math.hypot(bx - ax, by - ay), n = Math.max(1, Math.round(len / 2));
    for (let i = 0; i <= n; i++) {
      const p = [ax + (bx - ax) * i / n, ay + (by - ay) * i / n];
      if (B.some(t => toSeg(p, t) <= OVERLAP_TOL_M)) shared += len / (n + 1);
    }
  }
  return shared;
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
  // defects on it. Only where the two works share a stretch: two works on
  // different parts of one named road is not a second visit to the same
  // piece, and saying so would imply a repair the record does not show.
  outer:
  for (const later of dated) {
    for (const earlier of dated) {
      if (earlier === later || !earlier.dlp_from || !earlier.dlp_to) continue;
      const d = later.work_order_date;
      if (d > earlier.dlp_from && d <= earlier.dlp_to
          && sharedMetres(earlier, later) >= OVERLAP_MIN_M) {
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
  const vague = /^(st|start|starting|begin(ning)?|end(ing)?|dead ?end|road ?dead ?end|end of (the )?road|road end|point|nil|na|n\/a|none|-+|ch ?0+)$/i;
  const real = v => (v || '').trim() && !vague.test((v || '').trim());
  const segs = r.works.flatMap(w => w.segments_here || [])
    .filter(x => real(x.frm) && real(x.to))
    .sort((a, b) => b.len - a.len);
  return segs.length
    ? '<br>Runs from ' + esc(segs[0].frm.trim()) + ' to ' + esc(segs[0].to.trim())
      + '.' : '';
}

// A name the record could not settle must not be printed as if it were
// settled. Say what else the same stretch is called, on the card.
function nameDoubt(r) {
  const alts = r.name_alternatives || [];
  if (!alts.length) return '';
  return '<br>Also recorded here as ' + alts.slice(0, 3).map(esc).join(', ')
    + '. Nothing in the sheet says which is the road.';
}

// Set only when the reader arrived here via a sibling-road link, so the
// trail back through the work order that connected the two roads stays
// visible rather than being lost the moment the new card replaces the old.
function breadcrumbHTML(r) {
  if (!navFrom) return '';
  return '<nav class="crumb">'
    + '<button type="button" class="crumb-back">' + esc(navFrom.roadName)
    + '</button><span class="sep">→</span>'
    + '<button type="button" class="crumb-back">Work order '
    + esc(navFrom.workOrderLabel) + '</button>'
    + '<span class="sep">→</span><span class="here">' + esc(r.name)
    + '</span></nav>';
}

function roadView(r) {
  if (DESIGN === 3) return layered(r);
  const s = r.summary, L2 = lead(r);
  const years = s.first_work_date
    ? yr(s.first_work_date) + (yr(s.last_work_date) !== yr(s.first_work_date)
        ? '–' + yr(s.last_work_date) : '') : '—';

  return breadcrumbHTML(r)
    + '<div class="rhead"><h2>' + esc(r.name) + '</h2>'
    + '<div class="where">Ward ' + esc(r.ward_no || '?') + ' · '
    + esc(r.ward_name || '') + ' · ' + esc(r.zone || '') + ' zone'
    + betweenWords(r) + nameDoubt(r) + '</div>'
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
    + csvBlock(r)
    + (DESIGN === 2 ? timelineV2(r) : timeline(r))
    + '<div class="foot">' + identity(r) + sources() + '</div>';
}

// --- Design v3: one page, five layers. Everyone lands on the first; "Show
// more" opens the next. The layers follow the five levels of active
// citizenship: a glance, who answers for the road, what was done, the proof,
// the pattern. Every layer is in the page from the start, only hidden, so the
// handlers openRoad() binds reach all of them. How deep a reader went is kept
// per road, so Back from a sibling road returns to the same depth.
const LAYERS = ['At a glance', 'Who answers for it', 'What was done',
  'The proof', 'The pattern'];
const layerDepth = {};

const netPaid = w => (MONEY[w.job_number] || {}).net_paid || 0;

// A ward number means nothing without its name: the same number is reused
// across ward schemes. Group on both.
function wardStats(r) {
  const jobs = new Map();
  let roads = 0, liable = 0, ended = 0;
  ROADS.forEach(x => {
    if (x.ward_no !== r.ward_no || x.ward_name !== r.ward_name) return;
    roads++;
    if (x.summary.dlp_status === 'ACTIVE') liable++;
    else if (x.summary.dlp_status === 'EXPIRED') ended++;
    x.works.forEach(w => jobs.set(w.job_number, w));
  });
  const all = [...jobs.values()];
  const paid = all.reduce((t, w) => t + netPaid(w), 0);
  return { roads, works: jobs.size, paid, liable, ended,
    inLedger: all.filter(netPaid).length };
}

function contractorFootprint(key) {
  const jobs = new Set(), wards = new Set();
  ROADS.forEach(x => x.works.forEach(w => {
    if (w.contractor_key !== key) return;
    jobs.add(w.job_number);
    wards.add(x.ward_no + '|' + x.ward_name);
  }));
  return { works: jobs.size, wards: wards.size };
}

function layered(r) {
  const s = r.summary, L2 = lead(r);
  const today = new Date().toISOString().slice(0, 10);
  const works = r.works;
  const live = works.filter(w => w.dlp_status === 'ACTIVE');
  const paid = works.reduce((t, w) => t + netPaid(w), 0);
  const inLedger = works.filter(netPaid).length;
  const ward ='Ward ' + esc(r.ward_no || '?') + ', ' + esc(r.ward_name || '');

  // 1. At a glance
  const one = breadcrumbHTML(r)
    + '<div class="rhead"><h2>' + esc(r.name) + '</h2>'
    + '<div class="where">Ward ' + esc(r.ward_no || '?') + ' · '
    + esc(r.ward_name || '') + ' · ' + esc(r.zone || '') + ' zone'
    + betweenWords(r) + nameDoubt(r) + '</div>'
    + '<p class="lead">' + esc(L2.one) + '</p></div>'
    + '<div class="facts">'
    + '<div><b>' + (s.last_work_date ? monthYear(s.last_work_date) : '—')
      + '</b><span>last work</span></div>'
    + '<div><b>' + (paid ? money(paid) : '—') + '</b><span>paid, net'
      + (inLedger < works.length ? ', for ' + inLedger + ' of ' + works.length
          + ' works' : '') + '</span></div>'
    + '<div><b>' + s.n_works + '</b><span>work' + (s.n_works === 1 ? '' : 's')
      + '</span></div>'
    + '<div><b>' + (live.length ? 'Still liable'
        : s.dlp_status === 'EXPIRED' ? 'Ended' : 'Not stated')
      + '</b><span>contractor liability</span></div>'
    + '</div>'
    + '<div class="tl"><div class="note">Amounts are for whole works. A work '
    + 'can cover several roads, so this is not this road’s spend alone.</div>'
    + (r.geometry.length ? '' : '<div class="warnnote">This road is not drawn '
        + 'on the map. None of its coordinates agreed with the length printed '
        + 'beside them.</div>')
    + '</div>';

  // 2. Who answers for it
  const lastDlp = works.filter(w => w.dlp_to)
    .sort((a, b) => b.dlp_to.localeCompare(a.dlp_to))[0];
  const two = (live.length ? live.map(w => liability(w, true, today)).join('')
      : lastDlp ? liability(lastDlp, false, today) : liability({}, false, today))
    + '<div class="ev-who">Built by <b>'
    + (s.contractors.length ? s.contractors.map(esc).join(', ')
        : 'a contractor not stated on the sheet') + '</b></div>'
    + '<div class="note">' + (live.length
      ? 'If this road breaks before the date above, report it to the BBMP ward '
        + 'office. Quote job number <b>' + esc(live[0].job_number) + '</b>. The '
        + 'contractor must put it right at their own cost.'
      : 'No contractor is liable for this road today. Repairs are the city’s '
        + 'to make. Report them to the BBMP ward office.') + '</div>';

  // 3. What was done
  let three = '';
  works.forEach((w, i) => {
    const m = MONEY[w.job_number] || {};
    if (i > 0 && w.work_order_date && works[i - 1].work_order_date)
      three += '<div class="gap">' + gapWords(works[i - 1].work_order_date,
        w.work_order_date) + '</div>';
    three += '<div class="lw"><div class="ev-date">'
      + niceDate(w.work_order_date) + '</div>'
      + '<div class="ev-what">' + esc((w.work_types || []).join(', ')
          || w.work_name || 'Work') + '</div>' + workTag(w)
      + '<div class="ev-who">Contractor <b>' + esc(w.contractor_display
          || w.contractor || 'not stated on the sheet') + '</b></div>'
      + '<div class="lw-money">Sanctioned <b>' + (money(w.sanctioned) || '—')
      // No ledger row is not the same as unpaid: say which one it is.
      + '</b> · ' + (m.net_paid ? 'Paid <b>' + money(m.net_paid) + '</b> net'
          : m.pending ? 'Paid <b>nothing yet</b>, ' + money(m.pending.net)
            + ' billed' : 'Not found in the payments ledger') + '</div></div>';
  });
  const ws = wardStats(r);
  three += '<div class="lw-ward"><div class="label">The whole ward</div>'
    + '<div class="ev-who">' + ward + ': <b>' + ws.works + '</b> works on <b>'
    + ws.roads + '</b> roads. <b>' + (money(ws.paid) || '₹0') + '</b> paid, '
    + 'net, on the ' + ws.inLedger + ' of ' + ws.works + ' works found in the '
    + 'payments ledger.'
    + '</div><div class="note">Counts only works with a Road History sheet '
    + 'in this record. The ward will have had other works.</div></div>';

  // 4. The proof
  const four = works.map(w => {
    const c = contractOf(w), m = MONEY[w.job_number] || {};
    return '<article class="ev" data-job="' + esc(w.job_number) + '">'
      + '<div class="ev-date">' + niceDate(w.work_order_date) + '</div>'
      + '<h3 class="ev-what">Job ' + esc(w.job_number) + '</h3>' + workTag(w)
      + '<div class="ev-who">Work order <b>' + esc(w.work_order_no || 'not stated')
      + '</b></div>'
      + paidTo(w, m)
      + ((w.work_types || []).length && w.work_name ? workGroupBlock(w, r) : '')
      + completion(c.completion || null)
      + payments(w, c, m) + documents(w) + segments(r, w)
      + '</article>';
  }).join('');

  // 5. The pattern
  const keys = [...new Map(works.filter(w => w.contractor_key)
    .map(w => [w.contractor_key, w])).values()];
  const five = '<div class="label">These contractors across the city</div>'
    + (keys.length ? '<table class="kv">' + keys.map(w => {
        const f = contractorFootprint(w.contractor_key);
        return '<tr><td>' + esc(w.contractor_display || w.contractor) + '</td><td>'
          + f.works + ' work' + (f.works === 1 ? '' : 's') + ' in ' + f.wards
          + ' ward' + (f.wards === 1 ? '' : 's') + '</td></tr>';
      }).join('') + '</table><div class="note">Out of ' + COVER.works
      + ' works in this record, matched on the contractor’s cleaned name.</div>'
      : '<div class="note">No contractor is named on these sheets.</div>')

    + '<div class="label lw-gap">Tender</div><table class="kv">'
    + works.map(w => {
        const t = contractOf(w).tender;
        return '<tr><td>Job ' + esc(w.job_number) + '</td><td>' + (t
          ? esc(t.tender_number || ('Indent ' + t.indent))
            + '<div class="cut">' + tenderBasis(t) + '</div>'
          : 'Not linked yet') + '</td></tr>';
      }).join('') + '</table>'
    + '<div class="note">A work with no tender shown is not evidence that no '
    + 'tender existed. The two systems mostly do not print each other’s keys.'
    + '</div>'

    + (L2.more.length ? '<div class="label lw-gap">Worked again</div>'
        + '<div class="ev-who">' + L2.more.join(' ') + '</div>'
        + '<div class="note">Found by comparing the positions BBMP recorded, '
        + 'within ' + OVERLAP_TOL_M + ' m. No sheet states it.</div>' : '')

    + '<div class="label lw-gap">Liability across the ward</div>'
    + '<div class="ev-who">' + ward + ': <b>' + ws.liable + '</b> of '
    + ws.roads + ' roads still under liability. On <b>' + ws.ended
    + '</b>, it has ended.</div>'

    + '<div class="csvdl lw-gap"><button type="button" class="csvbtn" data-road="'
    + esc(r.road_id) + '">Download as CSV</button><div class="cut">'
    + CSV_NOTE + '</div></div>';

  const nudge = [
    live.length ? 'A contractor is still liable for part of this road.'
      : 'See who built this road, and who answers for it now.',
    'Share this record with your RWA or your neighbours.',
    'Ask your ward office for the documents behind these works. They are '
      + 'listed next.',
    'See what else these contractors built across the city.'
  ];
  return [one, two, three, four, five].map((h, i) =>
    '<section class="layer" data-l="' + (i + 1) + '"' + (i ? ' hidden' : '') + '>'
    + (i ? '<div class="tl"><span class="label">' + LAYERS[i] + '</span></div>' : '')
    + (i ? '<div class="tl">' + h + '</div>' : h)
    + (i < 4 ? '<div class="tl layer-next"><p class="nudge">' + nudge[i] + '</p>'
        + '<button type="button" class="csvbtn more" data-l="' + (i + 2) + '">'
        + 'Show more: ' + LAYERS[i + 1].toLowerCase() + '</button></div>'
      : '<div class="tl layer-next"><button type="button" class="csvbtn more" '
        + 'data-l="1">Show less</button></div>')
    + '</section>').join('')
    + '<div class="foot">' + identity(r) + sources() + '</div>';
}

function showLayers(rec, roadId, depth) {
  layerDepth[roadId] = depth;
  rec.querySelectorAll('.layer').forEach(s => {
    const l = +s.dataset.l;
    s.hidden = l > depth;
    const next = s.querySelector('.layer-next');
    if (next) next.hidden = l !== depth;
  });
}

// --- Design v2: each work as one list of events in the order they happened,
// sanction to payment, with the source on every line. v1 folds the tender
// inside Payments and the liability into its own box; v2 puts them in time.
// Toggled from the footer so the two can be compared on the same road.
let DESIGN = (() => {
  try {
    const q = new URLSearchParams(location.search).get('design');
    if (q === '1' || q === '2' || q === '3') return +q;
    const k = +localStorage.getItem('design');
    return k === 2 || k === 3 ? k : 1;
  } catch (e) { return 1; }
})();

const PHASES = ['Tendered', 'Contracted', 'Built', 'Guaranteed', 'Paid'];

function eventsFor(w, c, m) {
  const E = [], t = c.tender, q = t && t.quoted_bid, cc = c.completion;
  const portal = t && t.portal === 'kppp' ? 'KPPP' : 'eProc';
  const add = (phase, date, text, src, opts) =>
    E.push(Object.assign({ phase, date, text, src }, opts || {}));
  const pct = (a, b) => ((a / b - 1) * 100);
  const vs = (a, b, what) => {
    const p = pct(a, b);
    return Math.abs(p) < 0.05 ? 'at ' + what
      : Math.abs(p).toFixed(2) + '% ' + (p > 0 ? 'above ' : 'below ') + what;
  };

  if (t) {
    const est = (q && q.tender_estimate) || t.estimated_value;
    add('Tendered', t.published, 'Tender published'
      + (est ? ', estimate <b>' + money(est) + '</b>' : '')
      + (t.prior_calls ? '. Retendered ' + t.prior_calls
          + (t.prior_calls === 1 ? ' time' : ' times') + ' before this.' : ''),
      portal, { amount: est });
    if (t.closes) add('Tendered', t.closes, 'Bidding closes', portal);
    if (q) add('Tendered', null, esc(q.bidder || 'A contractor')
      + ' selected at <b>' + money(q.amount) + '</b>, '
      + vs(q.amount, q.tender_estimate, 'the estimate'), portal,
      { undated: 'Date not published', amount: q.amount });
  }
  if (c.agreement_date || c.contract_value) {
    const est = q && q.tender_estimate;
    add('Contracted', c.agreement_date, 'Agreement signed'
      + (c.contract_value ? ' at <b>' + money(c.contract_value) + '</b>'
          + (est ? ', ' + vs(c.contract_value, est, 'the estimate') : '') : ''),
      c.agreement ? 'Agreement, read by eye' : 'Agreement, read by a model',
      { amount: c.contract_value });
  }
  if (w.work_order_date) add('Contracted', w.work_order_date,
    'Work order issued. Sanctioned <b>' + (money(w.sanctioned) || '—') + '</b>',
    'Road History', { amount: w.sanctioned });
  if (cc && cc.completed_on) {
    const note = /inconsistent/.test(cc.verdict || '')
      ? 'The saving printed on the certificate does not equal sanction minus '
        + 'final cost.' : '';
    add('Built', cc.completed_on, 'Certified complete'
      + (cc.final_cost ? '. Final cost <b>' + money(cc.final_cost) + '</b>'
          + (c.contract_value ? ', ' + vs(cc.final_cost, c.contract_value,
              'the agreed price') : '') : ''),
      cc.corrected ? 'Completion cert., read by eye'
        : 'Completion cert., read by a model', { note, amount: cc.final_cost });
  }
  if (w.dlp_from && w.dlp_to) add('Guaranteed', w.dlp_from,
    'Contractor liable for defects until <b>' + niceDate(w.dlp_to) + '</b>'
    + (w.dlp_status === 'ACTIVE' ? '. Still liable today.' : ''),
    'Road History', { range: niceDate(w.dlp_from) + ' – ' + niceDate(w.dlp_to) });

  const bills = (m.bills || []);
  const paidGross = bills.filter(b => b.date).reduce((s, b) => s + (b.gross || 0), 0);
  bills.forEach((b, i) => {
    // The ledger name is raw and cut at 20 characters; use the cleaned payee
    // spelling where one matches.
    const k = s => String(s || '').toLowerCase().replace(/[^a-z]/g, '');
    const p = b.contractor && (w.payees || []).find(x => k(x.raw)
      && (k(b.contractor).includes(k(x.raw)) || k(x.raw).includes(k(b.contractor))));
    const who = b.contractor ? ' by ' + (p ? payeeName(p)
      : esc(b.contractor.replace(/^\d+\s*/, ''))) : '';
    let note = '';
    if (i === 0 && cc && cc.final_cost && paidGross
        && Math.abs(paidGross - cc.final_cost) > 0.01 * cc.final_cost)
      note = money(Math.abs(paidGross - cc.final_cost))
        + (paidGross > cc.final_cost ? ' more' : ' less')
        + ' than the certified final cost.';
    const kind = b.type ? b.type.charAt(0) + b.type.slice(1).toLowerCase()
      + ' bill' : 'Bill';
    add('Paid', b.submitted, kind + ' submitted' + who
      + ', <b>' + money(b.gross) + '</b> gross'
      + (b.date ? '' : '. Not yet paid' + (b.status ? ', last recorded with '
          + esc(b.status) : '') + '.'),
      'Ledger', { note, open: !b.date, amount: b.gross,
        noteAmount: note ? Math.abs(paidGross - cc.final_cost) : null });
    if (b.date) add('Paid', b.date.slice(0, 10), 'Paid <b>' + money(b.net)
      + '</b> net' + who.replace(/^ by /, ' to '), 'Ledger', { amount: b.net });
  });

  // Phase order first, then date. An undated event stays where it was added.
  return E.map((e, i) => Object.assign(e, { i }))
    .sort((a, b) => PHASES.indexOf(a.phase) - PHASES.indexOf(b.phase)
      || (a.date && b.date ? a.date.localeCompare(b.date) : a.i - b.i));
}

// --- Download the timeline as CSV. Trial on one road only; widen the set
// once the format is agreed. Built from eventsFor(), the same rows the v2
// card draws, so the file and the card cannot disagree.
const CSV_ROADS = new Set(['W0354']);
const CSV_NOTE = 'These documents have been collated using OCR and AI methods '
  + 'to make them machine-readable and easier for analysis. We make every '
  + 'effort to ensure accuracy, but we encourage users to double-check numbers.';

function csvBlock(r) {
  if (!CSV_ROADS.has(r.road_id)) return '';
  return '<div class="tl csvdl"><button type="button" class="csvbtn" '
    + 'data-road="' + esc(r.road_id) + '">Download as CSV</button>'
    + '<div class="cut">' + CSV_NOTE + '</div></div>';
}

function timelineCSV(r) {
  const plain = h => { const d = document.createElement('div');
    d.innerHTML = h; return d.textContent.replace(/\s+/g, ' ')
      .replace(/…cut off/g, '… [name cut off in the ledger]').trim(); };
  const cell = v => '"' + String(v == null ? '' : v).replace(/"/g, '""') + '"';
  const rs = v => v == null || v === '' ? '' : Math.round(+v);
  const rows = [['Stage', 'Date', 'Action', 'Amount (Rs)', 'Source']];
  r.works.forEach(w => {
    const c = contractOf(w), m = MONEY[w.job_number] || {};
    rows.push(['Work', w.work_order_date || '', 'Job ' + w.job_number + ': '
      + (w.work_name || '') + '. Contractor ' + (w.contractor_display
        || w.contractor || 'not stated'), '', 'Road History']);
    eventsFor(w, c, m).forEach(e => {
      rows.push([e.phase, e.range ? (w.dlp_from + ' to ' + w.dlp_to)
        : (e.date || e.undated || ''), plain(e.text), rs(e.amount), e.src]);
      if (e.note) rows.push([e.phase, e.date || '', plain(e.note),
        rs(e.noteAmount), 'Our check']);
    });
  });
  // The note travels with the file, so a forwarded copy still carries it.
  rows.push([]);
  rows.push(['Note', '', CSV_NOTE, '', '']);
  rows.push(['Note', '', 'Amounts are whole rupees. Gross or net is stated in '
    + 'the Action column. Downloaded ' + new Date().toISOString().slice(0, 10)
    + ' from ' + location.origin + '.', '', '']);
  return '\ufeff' + rows.map(x => x.map(cell).join(',')).join('\r\n') + '\r\n';
}

function downloadCSV(roadId) {
  const r = ROADS.find(x => x.road_id === roadId);
  if (!r) return;
  const blob = new Blob([timelineCSV(r)], { type: 'text/csv;charset=utf-8' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = (r.name || r.road_id).toLowerCase().replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '') + '-timeline.csv';
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function timelineV2(r) {
  let h = '<div class="tl v2"><span class="label">'
    + (r.works.length > 1 ? 'Each work on this road, oldest first'
                          : 'The work done here') + '</span>';
  r.works.forEach((w, i) => {
    const c = contractOf(w), m = MONEY[w.job_number] || {};
    if (i > 0 && w.work_order_date && r.works[i - 1].work_order_date)
      h += '<div class="gap">' + gapWords(r.works[i - 1].work_order_date,
        w.work_order_date) + '</div>';
    h += '<article class="ev" data-job="' + esc(w.job_number) + '">'
      + '<h3 class="ev-what">' + esc(w.work_name || (w.work_types || []).join(', ')
          || 'Work') + '</h3>' + workTag(w)
      + '<div class="ev-who">Contractor <b>' + esc(w.contractor_display
          || w.contractor || 'not stated on the sheet') + '</b> · job '
          + esc(w.job_number) + '</div>'
      + '<ol class="steps">';
    let phase = null, last = null;
    eventsFor(w, c, m).forEach(e => {
      // A long wait is stated as a plain number of months, between the two
      // events it separates and ahead of any phase heading.
      if (last && e.date && monthsBetween(last, e.date) >= 6)
        h += '<li class="wait">' + monthsBetween(last, e.date) + ' months</li>';
      if (e.date) last = e.date;
      if (e.phase !== phase) {
        h += '<li class="ph">' + e.phase + '</li>';
        phase = e.phase;
      }
      h += '<li class="st' + (e.date ? '' : ' undated') + (e.open ? ' open' : '')
        + '"><div class="st-date">' + (e.range || (e.date ? niceDate(e.date)
            : e.undated)) + '</div>'
        + '<div class="st-text">' + e.text
        + '<span class="st-src">' + esc(e.src) + '</span></div>'
        + (e.note ? '<div class="st-note">' + e.note + '</div>' : '') + '</li>';
    });
    h += '</ol>'
      + otherWork(m)
      + disclose('Details and documents', '',
          '<table class="kv">' + [
            ['Work order', esc(w.work_order_no || '—')],
            c.tender ? ['Tender', esc(c.tender.tender_number)
              + '<div class="cut">' + tenderBasis(c.tender) + '</div>'] : null,
            (c.tender_notification_numbers || []).length ? ['Tender notification',
              c.tender_notification_numbers.map(esc).join(', ')] : null,
            c.agreement ? ['Agreement', esc(c.agreement.agreement_no)] : null
          ].filter(Boolean).map(x => '<tr><td>' + x[0] + '</td><td>' + x[1]
            + '</td></tr>').join('') + '</table>'
          + ((w.work_types || []).length && w.work_name ? workGroupBlock(w, r) : '')
          + ((m.budget_heads || []).length
              ? '<div class="label">Budget head</div>' + budgetHead(m) : ''))
      + segments(r, w) + documents(w)
      + '</article>';
  });
  return h + '</div>';
}

// --- what happened here, in order, with its evidence folded inside
function timeline(r) {
  const today = new Date().toISOString().slice(0, 10);
  const piped = r.works.length > 1;
  let h = '<div class="tl"><span class="label">'
    + (piped ? 'Recorded work linked to this road, oldest first'
             : 'The work done here') + '</span>'
    // More than one work on a road is not several unrelated sections —
    // it is one history. A single pipe runs down the left of it and
    // each work is a node on that pipe, instead of a stack of panels.
    + (piped ? '<div class="tl-rail">' : '');

  r.works.forEach((w, i) => {
    const c = contractOf(w), m = MONEY[w.job_number] || {};
    const cc = c.completion || null;
    const live = w.dlp_status === 'ACTIVE';

    if (i > 0 && w.work_order_date && r.works[i - 1].work_order_date)
      h += '<div class="gap">' + gapWords(r.works[i - 1].work_order_date,
        w.work_order_date) + '</div>';

    h += '<article class="ev" data-job="' + esc(w.job_number) + '">'
      + '<div class="ev-date">' + niceDate(w.work_order_date) + '</div>'
      + '<h3 class="ev-what">' + esc((w.work_types || []).join(', ')
          || w.work_name || 'Work') + '</h3>' + workTag(w)
      + '<div class="ev-who">Contractor <b>'
          + esc(w.contractor_display || w.contractor
                || 'not stated on the sheet') + '</b></div>'
      + paidTo(w, m)
      // 'Asphalting' names the tick box, not the project. The work order
      // names what was actually executed - the connector between the two
      // was missing, so a reader had no way to see they're the same thing.
      + ((w.work_types || []).length && w.work_name
          ? workGroupBlock(w, r) : '')
      + '<div class="money">'
      + '<div>Sanctioned<b>' + (money(w.sanctioned) || '—') + '</b></div>'
      + (c.contract_value ? '<div>Agreed<b>' + money(c.contract_value) + '</b>'
          + (c.discount_pct != null
              ? '<span class="cut">' + c.discount_pct + '% below</span>' : '')
          + '</div>' : '')
      + (cc && cc.final_cost ? '<div>Final bill<b>' + money(cc.final_cost) + '</b>'
          + (cc.saving ? '<span class="cut">' + money(cc.saving)
                + ' under sanction</span>'
             : cc.excess ? '<span class="cut">' + money(cc.excess)
                + ' over sanction</span>' : '') + '</div>' : '')
      + (m.net_paid ? '<div>Paid<b>' + money(m.net_paid) + '</b>'
          + '<span class="cut">net, over ' + m.n_paid + ' bill'
          + (m.n_paid > 1 ? 's' : '')
          + (m.pending ? '; ' + money(m.pending.net) + ' more not yet paid' : '')
          + '</span></div>'
         : m.pending ? '<div>Paid<b>Nothing yet</b><span class="cut">'
          + money(m.pending.net) + ' net billed, with no payment date</span></div>'
         : '')
      + '</div>'
      + completion(cc)
      + liability(w, live, today)
      + payments(w, c, m) + segments(r, w) + documents(w)
      + '</article>';
  });
  return h + (piped ? '</div>' : '') + '</div>';
}

// The Completion Certificate, stated rather than buried in the document list.
// It sits directly above the liability block because that is the real order of
// events: the work is declared finished, and only then does the defect
// liability clock start. Without it the card shows a start and a payment and
// leaves the citizen to assume the middle.
function completion(cc) {
  if (!cc) return '<div class="cc none">No completion certificate has been '
    + 'read for this work. BBMP may still have filed one — see the documents '
    + 'below.</div>';
  const shaky = (cc.verdict || '').indexOf('inconsistent') >= 0;
  let line = '';
  if (cc.completed_on)
    line += 'Declared finished on <b>' + niceDate(cc.completed_on) + '</b>. ';
  if (cc.final_cost) {
    line += 'The certified final cost was <b>' + money(cc.final_cost) + '</b>';
    if (cc.saving) line += ', <b>' + money(cc.saving) + '</b> under the '
      + 'sanctioned amount';
    else if (cc.excess) line += ', <b>' + money(cc.excess) + '</b> over the '
      + 'sanctioned amount';
    line += '. ';
  }
  // Stated because the certificate states it, not computed from the two
  // dates already on this card. Whether that counts as on time is for the
  // reader, not a verdict this line hands them.
  if (cc.stipulated_days) line += (cc.certified_within_time
    ? 'It certified the work as completed within the stipulated '
    : 'It stated a stipulated time of ') + '<b>' + cc.stipulated_days
    + ' days</b>. ';
  if (!line) line = 'A completion certificate was read, but it stated neither '
    + 'a date nor a final cost. ';
  return '<div class="cc' + (shaky ? ' shaky' : '') + '">'
    + '<div class="state">Completion certificate</div>'
    + '<div class="cap">' + line + '</div>'
    + (shaky ? '<div class="ccwarn">' + esc(cc.note || 'The figures on this '
        + 'certificate do not reconcile.') + '</div>' : '')
    + '<div class="ccsrc">Read from the certificate BBMP filed (slot WB-CC). '
    + (cc.corrected
        ? esc(cc.corrected.card_note || 'A figure was corrected by hand after '
            + 'the page was re-read.')
        : 'Read by a model. Not audited.') + '</div></div>';
}

// The one fact that says whether anyone can still be made to repair this
// stretch. It is the only place teal appears.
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
        + 'until <b>' + niceDate(w.dlp_to) + '</b>, '
        + (months < 1 ? 'less than a month from now'
          : 'another ' + months + (months === 1 ? ' month' : ' months')) + '.'
      : 'The defect liability period ended on <b>' + niceDate(w.dlp_to)
        + '</b>. Upkeep of this stretch has been the city’s since then.')
    + '</div>'
    + '<div class="ccsrc">Read from the Road History sheet BBMP filed '
    + '(slot WB-RH). Read by a model. Not audited.</div></div>';
}

// --- A ledger name is cut at 20 characters by the payments workbook, so a
// name on that boundary has lost its tail and must not be read as whole.
function payeeName(p) {
  return esc(p.display) + (p.truncated
    ? '<span class="cut" title="The payments workbook cuts this column at 20 '
      + 'characters, so the rest of this name was never recorded.">…cut off</span>'
    : '');
}

// --- The sheet says who was contracted. The ledger says who was paid. Of the
// 113 jobs that carry both, tidying the spelling brings 25 into agreement.
// The other 88 name genuinely different parties - 'SSS LEGACY INFRA' is the
// payee on five jobs whose sheets name five different people. That is not a
// spelling problem to be tidied away, so the card shows both and says so.
function paidTo(w, m) {
  const p = paidPayees(w, m || {});
  if (!p.length || w.payee_matches_contractor) return '';
  return '<div class="ev-who">Paid to <b>' + p.map(payeeName).join(', ')
    + '</b><span class="cut"> — a different name from the one on the sheet'
    + '</span></div>';
}

// --- Which pot the money came out of. Populated on every bill in the set,
// 17 distinct heads. Four are a named officeholder's discretionary grant —
// the official wording already says so ('Commissioner Discretionary
// Grants'), so the card states the code and that wording plainly and adds
// no sentence of its own on who 'chose' the work.
function budgetHead(m) {
  const hs = m.budget_heads || [];
  if (!hs.length) return '';
  return hs.map(h => {
    const name = h.official_name || '';
    // A trailing '(...)' is the sheet's own aside — split it out as quiet
    // metadata, but never reword what is inside it.
    const p = name.match(/^(.*?)\s*\(([^)]+)\)\s*$/);
    const main = p ? p[1] : name;
    const meta = p ? p[2] : '';
    return '<div class="bhead">'
      + (h.code ? '<code class="bcode">' + esc(h.code) + '</code>' : '')
      + esc(main)
      + (meta ? '<div class="cut">' + esc(meta) + '</div>' : '')
      + '</div>';
  }).join('');
}

// --- 'First and Final' is the common case, not the rule. 57 of 171 bills
// are Running bills and 28 jobs are paid more than once, one of them seven
// times. A single total hides that, so the instalments are listed.
// Payees named on a bill that has a payment date. A firm whose only bill is
// still waiting has not been paid, so it is not listed as paid.
function paidPayees(w, m) {
  const key = s => String(s || '').toLowerCase().replace(/[^a-z]/g, '');
  const paid = (m.bills || []).filter(b => b.date && b.contractor)
    .map(b => key(b.contractor));
  // No per-bill contractor in older data: keep the list as it was.
  if (!(m.bills || []).some(b => 'contractor' in b)) return w.payees || [];
  return (w.payees || []).filter(p => {
    const k = key(String(p.raw || '').replace(/….*$/, ''));
    return k && paid.some(c => c.includes(k) || k.includes(c));
  });
}

// Two works in two ward schemes can share a job number, and the ledger files
// both under it. The other work's bills are left out of every figure above;
// say which work they belong to, so nothing is silently missing.
function otherWork(m) {
  const o = m.other_work;
  if (!o) return '';
  if (o.undecided) return '<div class="warnnote">' + esc(o.note) + '</div>';
  return (o.bills || []).map(b =>
    '<div class="warnnote">This job number is also used by a different work: '
    + '<b>' + esc(b.description) + '</b> (' + esc(b.ward_name) + ', '
    + esc(b.ward_scheme) + '-ward scheme'
    + (b.division ? ', ' + esc(b.division.replace(/^ddo\d+\s*/i, '')) : '')
    + '). Its ' + (b.n_bills > 1 ? b.n_bills + ' bills' : 'bill')
    + (b.gross_paid ? ', ' + money(b.gross_paid) + ' paid,' : '')
    + (b.n_bills > 1 ? ' are' : ' is') + ' not counted here.</div>').join('');
}

function pendingWhere(m) {
  const at = [...new Set((m.bills || []).filter(b => !b.date && b.status)
    .map(b => b.status))];
  return at.length ? 'Last recorded with ' + at.map(esc).join(', ') + '.' : '';
}

function instalments(m) {
  // Only bills with a payment date were paid. The rest are listed, but
  // never counted as paid.
  const all = m.bills || [];
  const bills = all.filter(b => b.date);
  const unpaid = all.filter(b => !b.date);
  const waiting = unpaid.length
    ? '<table class="kv">' + unpaid.map(b =>
        '<tr><td>Not yet paid</td><td>' + esc(b.type || 'not stated')
        + (b.gross ? ' · ' + money(b.gross) : '')
        + (b.status ? ' · with ' + esc(b.status) : '') + '</td></tr>').join('')
      + '</table>'
    : '';
  const open = bills.length && bills[bills.length - 1].type === 'Running';
  const note = open
    ? '<div class="warnnote">A running bill is an interim payment, so no '
      + 'final bill has been recorded for this work. That is what these '
      + 'records show; it is not proof the work was left unfinished.</div>'
    : '';
  if (!bills.length) {
    return unpaid.length
      ? '<div class="src">No bill has a payment date yet.</div>' + waiting : '';
  }
  if (bills.length < 2) {
    const t = bills[0].type;
    return (t ? '<div class="src">Paid once, as a <b>' + esc(t)
      + '</b> bill.</div>' + note : '') + waiting;
  }
  return '<div class="src">Paid in <b>' + bills.length + ' instalments</b>, '
    + 'not in one go.</div>' + note
    + '<table class="kv">' + bills.map(b =>
        '<tr><td>' + niceDate(b.date) + '</td><td>'
        + esc(b.type || 'not stated')
        + (b.gross ? ' · ' + money(b.gross) : '') + '</td></tr>').join('')
    + '</table>' + waiting;
}

// --- evidence, inside the event it belongs to
function payments(w, c, m) {
  const rows = [
    ['Job number', esc(w.job_number)],
    ['Work order', esc(w.work_order_no || '—')],
    w.extension_days ? ['Extension of time', w.extension_days
      + (w.extension_days === 1 ? ' day' : ' days')
      + '<div class="cut">Granted beyond the original work order — the sheet '
      + 'does not state why.</div>'] : null,
    ['Sanctioned', money(w.sanctioned) || '—'],
    winningBid(c, w),
    c.contract_value ? ['Agreed', money(c.contract_value)
      + (c.discount_pct != null ? ' (' + c.discount_pct + '% below sanction)' : '')
      + (c.agreement ? '<div class="cut">Read by eye from the signed '
          + 'agreement, ' + esc(c.agreement.agreement_no) + '.</div>' : '')] : null,
    c.agreement_date ? ['Agreement dated', niceDate(c.agreement_date)] : null,
    c.tender ? ['Tender', esc(c.tender.tender_number
        || ('Indent ' + c.tender.indent))
      + '<div class="cut">Published ' + niceDate(c.tender.published)
      + ' · ' + esc(c.tender.status || 'status not stated')
      + (c.tender.prior_calls ? ', retendered ' + c.tender.prior_calls
          + (c.tender.prior_calls === 1 ? ' time' : ' times')
          + ' before this' : '')
      + '. ' + tenderBasis(c.tender) + '</div>'] : null,
    (c.tender_notification_numbers || []).length ? ['Tender notification',
      c.tender_notification_numbers.map(esc).join(', ')
      + '<div class="cut">BBMP’s own number for this tender. '
      + (/notification_number/.test(c.tender && c.tender.method || '')
          ? 'The same number is printed in the tender’s documents.'
          : 'It does not appear in the e-procurement record.')
      + '</div>'] : null,
    m.gross_paid ? ['Paid', money(m.gross_paid) + ' gross, ' + money(m.net_paid)
      + ' net, over ' + m.n_paid + ' bill' + (m.n_paid > 1 ? 's' : '')] : null,
    m.pending ? ['Not yet paid', money(m.pending.gross) + ' gross, over '
      + m.pending.n + ' bill' + (m.pending.n > 1 ? 's' : '')
      + '<div class="cut">Submitted, with no payment date recorded. '
      + pendingWhere(m) + '</div>'] : null,
    (m.bill_types || []).length ? ['Bill type',
      m.bill_types.map(esc).join(', then ')] : null,
    m.last_bill ? ['Last bill', niceDate(m.last_bill)] : null,
    paidPayees(w, m).length ? ['Paid to',
      paidPayees(w, m).map(payeeName).join(', ')] : null,
    w.work_order_note ? ['On the work order field',
      '<span class="flagtxt">' + esc(w.work_order_note) + '</span>'] : null,
    c.payment_flag ? ['Flag', '<span class="flagtxt">' + esc(c.payment_flag)
      + '</span>'] : null
  ].filter(Boolean);
  return disclose('Payments', money(m.net_paid) || money(w.sanctioned) || '',
    '<table class="kv">' + rows.map(x =>
      '<tr><td>' + x[0] + '</td><td>' + x[1] + '</td></tr>').join('') + '</table>'
    + instalments(m)
    + otherWork(m)
    + ((m.budget_heads || []).length
        ? '<div class="label">Budget head</div>'
          + budgetHead(m) : '')
    + '<div class="warnnote">These figures are for the whole work. A work can '
    + 'cover several roads, so this is not this road’s spend alone.'
    + (c.contract_value ? ' The agreed figure was read from a scanned agreement '
        + 'and checked against the sanctioned amount — not audited.' : '')
    + '</div>');
}

function segments(r, w) {
  const segs = w.segments_here || [];
  if (!segs.length) return '';
  const idx = {};
  r.geometry.forEach((g, i) => { if (g.job === w.job_number) idx[g.n] = i; });
  const body = segs.map(sg =>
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
  return disclose('Segments on this road', segs.length, body);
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
    landmark: 'the most road-like landmark recorded along it',
    landmark_tied: 'a landmark that nothing separates from the others',
    most_common_landmark: 'the landmark named most often along it',
    sheet_landmark: 'the significant landmark on the sheet',
    none: 'no name available'
  }[r.name_method] || r.name_method;
  const alts = r.name_alternatives || [];
  return disclose('How this road was matched', r.identity.confidence,
    '<table class="kv">'
    + '<tr><td>Road id</td><td>' + esc(r.road_id) + '</td></tr>'
    + '<tr><td>Method</td><td>' + esc(r.identity.method) + '</td></tr>'
    + '<tr><td>Confidence</td><td>' + esc(r.identity.confidence) + '</td></tr>'
    + '<tr><td>Named from</td><td>' + esc(names)
    + (r.name_confidence ? ' (' + esc(r.name_confidence) + ' confidence)' : '')
    + '</td></tr>'
    + (alts.length ? '<tr><td>Could equally be</td><td>'
        + alts.map(esc).join(', ') + '</td></tr>' : '')
    + (r.identity.note ? '<tr><td>Note</td><td>' + esc(r.identity.note)
        + '</td></tr>' : '')
    + '</table><div class="note">' + esc(words) + ' A model was never asked how '
    + 'confident it was.</div>');
}

function sources() {
  return disclose('Where this comes from', '',
    '<div class="note">Road history sheets published by BBMP, the bill payment '
    + 'register, and the scanned agreements attached to each work. '
    + COVER.works + ' works read, in ' + COVER.wards + ' wards across '
    + COVER.zones + ' zones. Built '
    + niceDate(String(META.generated || '').slice(0, 10)) + '. A work with no '
    + 'tender shown is not evidence that no tender existed — the two '
    + 'systems mostly do not print each other’s keys.</div>');
}

function disclose(title, count, body) {
  return '<details><summary>' + esc(title)
    + (count !== '' && count != null ? '<span class="n">' + esc(count) + '</span>' : '')
    + '</summary><div class="dbody">' + body + '</div></details>';
}
