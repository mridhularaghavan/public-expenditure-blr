// Ward maps drawn as plain SVG from wardshapes.json. No tiles, no library:
// the picture is ready as soon as the outlines arrive. Leaflet (map.js) is
// still one tap away for zooming.
import { esc } from './ui.js';

// Flat projection, x stretched by cos(latitude) so shapes keep their form.
const K = Math.cos(12.97 * Math.PI / 180);
const px = ([lon, lat]) => [lon * K, -lat];

function bbox(polys, box = [Infinity, Infinity, -Infinity, -Infinity]) {
  for (const poly of polys) for (const p of poly[0]) {
    const [x, y] = px(p);
    if (x < box[0]) box[0] = x; if (y < box[1]) box[1] = y;
    if (x > box[2]) box[2] = x; if (y > box[3]) box[3] = y;
  }
  return box;
}

const ring = r => 'M' + r.map(p => px(p).map(v => v.toFixed(5)).join(' ')).join('L') + 'Z';
const pathOf = polys => polys.map(poly => poly.map(ring).join('')).join('');
const overlaps = (a, b) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];

// The whole city: one path per ward, tagged with its key and corporation.
export function cityMap(shapes, wards) {
  const box = bbox(Object.values(shapes).flat());
  const w = box[2] - box[0], h = box[3] - box[1];
  return `<svg class="citymap" viewBox="${box[0]} ${box[1]} ${w} ${h}" role="img" aria-label="Map of the 369 wards. Tap a ward to see its name.">
    ${wards.map(wd => shapes[wd.key] ? `<path d="${pathOf(shapes[wd.key])}" data-key="${wd.key}" data-corp="${wd.corp}"><title>${esc(wd.name)}, ward ${wd.id}</title></path>` : '').join('')}
  </svg>`;
}

// One ward with its neighbours faint around it, and the lines of its works.
// lines: { job: [[[lon,lat],...], ...] }; colourOf(job) -> 'guarantee' | 'road' | null
export function wardCard(shapes, key, lines, colourOf) {
  const own = shapes[key];
  if (!own) return { svg: '', drawn: 0 };
  const b = bbox(own);
  const pad = Math.max(b[2] - b[0], b[3] - b[1]) * 0.18;
  const view = [b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad];
  const near = Object.entries(shapes).filter(([k, s]) => k !== key && overlaps(bbox(s), view));
  let drawn = 0;
  const segs = Object.entries(lines).map(([job, list]) => {
    const c = colourOf(job);
    if (!c) return '';
    drawn++;
    return list.map(seg => `<path class="ln ln-${c}" d="M${seg.map(p => px(p).map(v => v.toFixed(5)).join(' ')).join('L')}"/>`).join('');
  }).join('');
  const svg = `<svg class="wardsvg" viewBox="${view[0]} ${view[1]} ${view[2] - view[0]} ${view[3] - view[1]}" role="img" aria-label="Outline of this ward${drawn ? ` with ${drawn} works drawn on it` : ''}">
    ${near.map(([, s]) => `<path class="nb" d="${pathOf(s)}"/>`).join('')}
    <path class="own" d="${pathOf(own)}"/>
    ${segs}
  </svg>`;
  return { svg, drawn };
}
