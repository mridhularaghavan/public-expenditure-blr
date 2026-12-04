// Map on demand. Leaflet loads only when a reader asks for the map.
// Every file from unpkg carries its SHA-384 (integrity): the browser refuses a
// changed file. A new version needs a new hash (see the PR 4 commit, 5 Dec 2026).
import { get, esc, money } from './ui.js';

let leaflet = null;
export function loadLeaflet() {
  if (leaflet) return leaflet;
  leaflet = new Promise((ok, fail) => {
    const css = document.createElement('link');
    css.rel = 'stylesheet'; css.href = 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.css';
    css.integrity = 'sha384-sHL9NAb7lN7rfvG5lfHpm643Xkcjzp4jFvuavGOndn6pjVqS6ny56CAt3nsEVT4H'; css.crossOrigin = 'anonymous';
    document.head.appendChild(css);
    const s = document.createElement('script');
    s.src = 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.js';
    s.integrity = 'sha384-cxOPjt7s7Iz04uaHJceBmS+qpjv2JkIHNVcuOrM+YHwZOmJGBXI00mdUXEq65HTH'; s.crossOrigin = 'anonymous';
    s.onload = () => ok(window.L); s.onerror = fail;
    document.head.appendChild(s);
  });
  return leaflet;
}

// The street map as on the 5 Oct 2026 site: OpenFreeMap "Liberty" in its own
// colours, drawn inside Leaflet by the MapLibre plugin. Free, no key. If it
// fails to load, plain OpenStreetMap tiles are used instead.
let vector = null;
const add = (tag, attrs) => new Promise((ok, fail) => {
  const el = Object.assign(document.createElement(tag), attrs);
  el.onload = ok; el.onerror = fail;
  document.head.appendChild(el);
});
export async function streetLayer(L) {
  try {
    vector ||= (async () => {
      add('link', { rel: 'stylesheet', href: 'https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.css',
        integrity: 'sha384-MinO0mNliZ3vwppuPOUnGa+iq619pfMhLVUXfC4LHwSCvF9H+6P/KO4Q7qBOYV5V', crossOrigin: 'anonymous' }).catch(() => {});
      await add('script', { src: 'https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.js',
        integrity: 'sha384-SYKAG6cglRMN0RVvhNeBY0r3FYKNOJtznwA0v7B5Vp9tr31xAHsZC0DqkQ/pZDmj', crossOrigin: 'anonymous' });
      await add('script', { src: 'https://unpkg.com/@maplibre/maplibre-gl-leaflet@0.0.22/leaflet-maplibre-gl.js',
        integrity: 'sha384-4CB9Vtol9LN6lGgBCvmPLbUEZwilrqIvPieSRurgAXAB7FVJaLS9n8WyAIA5wjQ+', crossOrigin: 'anonymous' });
    })();
    await vector;
    if (!L.maplibreGL) throw new Error('no plugin');
    return L.maplibreGL({ style: 'https://tiles.openfreemap.org/styles/liberty',
      attribution: '<a href="https://openfreemap.org" target="_blank" rel="noopener">OpenFreeMap</a> © <a href="https://www.openmaptiles.org/" target="_blank" rel="noopener">OpenMapTiles</a> Data from <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>' });
  } catch {
    return L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19, attribution: '© OpenStreetMap contributors' });
  }
}

const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

export async function wardMap(el, W, rows) {
  const [L, shapes, lines] = await Promise.all([loadLeaflet(), get('wardshapes.json'), get(`lines/${W.key}.json`).catch(() => ({}))]);
  const map = L.map(el, { scrollWheelZoom: false, attributionControl: true });
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19, attribution: '© OpenStreetMap contributors' }).addTo(map);
  const outline = L.polygon(shapes[W.key].map(poly => poly[0].map(([x, y]) => [y, x])),
    { color: css('--ink'), weight: 2, fillOpacity: 0.04 }).addTo(map);
  map.fitBounds(outline.getBounds(), { padding: [12, 12] });
  const keys = new Set(rows.map(r => r.job));
  let drawn = 0;
  for (const [job, segs] of Object.entries(lines)) {
    if (!keys.has(job)) continue;
    const r = rows.find(x => x.job === job);
    const colour = r.status === 'guarantee' ? css('--liable') : css('--road');
    for (const seg of segs) {
      L.polyline(seg.map(([x, y]) => [y, x]), { color: colour, weight: 4 })
        .bindPopup(`<a href="#/work/${encodeURIComponent(r.key)}">${esc(r.title)}</a><br>${money(r.paid_rs)}`).addTo(map);
    }
    drawn++;
  }
  if (rows.length) el.insertAdjacentHTML('afterend', `<p class="fine">${drawn} of ${rows.length} works have a line from a Road History sheet.</p>`);
}
