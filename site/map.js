// Map on demand. Leaflet loads only when a reader asks for the map.
import { get, esc, money } from './ui.js';

let leaflet = null;
export function loadLeaflet() {
  if (leaflet) return leaflet;
  leaflet = new Promise((ok, fail) => {
    const css = document.createElement('link');
    css.rel = 'stylesheet'; css.href = 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.css';
    document.head.appendChild(css);
    const s = document.createElement('script');
    s.src = 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.js';
    s.onload = () => ok(window.L); s.onerror = fail;
    document.head.appendChild(s);
  });
  return leaflet;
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
