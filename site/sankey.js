// Sankey in the style of new-8-nov/PED_City_to_Ward.html: left nodes flow
// into one middle node, which flows out to right nodes. Drawn as SVG on wide
// screens. On a phone the same numbers show as two stacked bar lists (CSS
// swaps them), so nothing scrolls sideways.
//
// cfg = { label, mid: {n, v}, left: [{n, v, y}], right: [{n, v, y}],
//         leftTitle, rightTitle, fmt: v => text }
import { esc } from './ui.js';

const NS = 'http://www.w3.org/2000/svg';
function el(tag, attrs, parent) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (parent) parent.appendChild(e);
  return e;
}

export function sankey(host, cfg) {
  const W = 1000, H = cfg.h || 460, nw = 14, pad = cfg.pad || 14, LX = 230, RX = W - 230 - nw, MX = (LX + RX) / 2;
  const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, role: 'group', 'aria-label': cfg.label }, host);
  const tot = cfg.mid.v, usable = H - 40;
  const sc = Math.min(usable - pad * (cfg.left.length - 1), usable - pad * (cfg.right.length - 1)) / tot;
  const midH = tot * sc, midY = (H - midH) / 2;
  const col = (items, x) => {
    let y = (H - (items.reduce((a, i) => a + i.v * sc, 0) + pad * (items.length - 1))) / 2;
    return items.map(i => { const n = { i, x, y, h: Math.max(i.v * sc, 1.5) }; y += i.v * sc + pad; return n; });
  };
  const L = col(cfg.left, LX), R = col(cfg.right, RX);
  const gl = el('g', {}, svg), gn = el('g', {}, svg), gt = el('g', {}, svg);
  const links = [];
  const link = (x0, y0, x1, y1, h, n) => {
    const c = (x1 - x0) / 2;
    const d = `M${x0},${y0} C${x0 + c},${y0} ${x1 - c},${y1} ${x1},${y1} L${x1},${y1 + h} C${x1 - c},${y1 + h} ${x0 + c},${y0 + h} ${x0},${y0 + h}Z`;
    const p = el('path', { d, class: 'lk' + (n.i.y ? ' y' : '') }, gl);
    p._n = n; links.push(p);
  };
  const mx = MX - nw / 2;
  let off = midY; L.forEach(n => { link(n.x + nw, n.y, mx, off, n.i.v * sc, n); off += n.i.v * sc; });
  off = midY; R.forEach(n => { link(mx + nw, off, n.x, n.y, n.i.v * sc, n); off += n.i.v * sc; });
  // Labels: keep 36 px apart so small flows stay readable.
  const spread = arr => {
    let last = -1e9;
    arr.forEach(n => { n.ly = Math.max(n.y + n.h / 2, last + 36); last = n.ly; });
    const over = arr.length ? arr[arr.length - 1].ly - (H - 16) : 0;
    if (over > 0) arr.forEach(n => { n.ly -= over; });
  };
  spread(L); spread(R);
  const label = (n, anchor, x) => {
    el('text', { x, y: n.ly - 3, 'text-anchor': anchor, class: n.i.y ? 'b' : '' }, gt).textContent = n.i.n;
    el('text', { x, y: n.ly + 14, 'text-anchor': anchor, class: 'v' }, gt).textContent = `${cfg.fmt(n.i.v)} · ${Math.round(n.i.v / tot * 100)}%`;
  };
  const node = (n, anchor, x) => {
    // Each end node can take keyboard focus and a tap, and names its figure.
    const r = el('rect', { x: n.x, y: n.y, width: nw, height: n.h, class: 'nd' + (n.i.y ? ' y' : ''), tabindex: 0, role: 'button',
      'aria-label': `${n.i.n}: ${cfg.fmt(n.i.v)}, ${Math.round(n.i.v / tot * 100)}%. Follow this flow.` }, gn);
    r._n = n; label(n, anchor, x);
  };
  L.forEach(n => node(n, 'end', n.x - 10));
  R.forEach(n => node(n, 'start', n.x + nw + 10));
  el('rect', { x: mx, y: midY, width: nw, height: midH, class: 'nd' }, gn);
  el('text', { x: mx + nw / 2, y: midY - 26, 'text-anchor': 'middle', class: 'b' }, gt).textContent = cfg.mid.n;
  el('text', { x: mx + nw / 2, y: midY - 10, 'text-anchor': 'middle', class: 'v' }, gt).textContent = cfg.fmt(tot);
  // Hover, tap or tab to a flow or a node to follow it. A second tap clears it.
  let held = null;
  const on = n => { svg.classList.add('hov'); links.forEach(p => p.classList.toggle('on', p._n === n)); };
  const off_ = () => { if (held) return on(held); svg.classList.remove('hov'); links.forEach(p => p.classList.remove('on')); };
  [...links, ...gn.querySelectorAll('rect')].forEach(e => {
    if (!e._n) return;
    e.addEventListener('mouseenter', () => on(e._n));
    e.addEventListener('mouseleave', off_);
    e.addEventListener('focus', () => { held = e._n; on(e._n); });
    e.addEventListener('blur', () => { held = null; off_(); });
    e.addEventListener('click', () => { held = held === e._n ? null : e._n; held ? on(held) : off_(); });
    e.addEventListener('keydown', ev => { if (ev.key === 'Escape') { held = null; off_(); } });
  });

  // Phone: the same numbers as two bar lists.
  const max = Math.max(...cfg.left.map(i => i.v), ...cfg.right.map(i => i.v));
  const list = (title, items) => `<div><h3>${esc(title)}</h3><ul>${items.map(i =>
    `<li><span>${esc(i.n)}</span><b>${esc(cfg.fmt(i.v))}</b><span class="tr" aria-hidden="true"><i class="${i.y ? 'y' : ''}" style="width:${(100 * i.v / max).toFixed(1)}%"></i></span></li>`).join('')}</ul></div>`;
  host.insertAdjacentHTML('beforeend', `<div class="skbars">${list(cfg.leftTitle, cfg.left)}${list(cfg.rightTitle, cfg.right)}</div>`);
}
