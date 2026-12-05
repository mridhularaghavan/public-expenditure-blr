// Chart view for compare_wards (MCP Apps, spec 2026-01-26). Claude shows this
// page inside the chat and hands it the tool result. Self-contained: no
// outside scripts, fonts or requests (the default sandbox allows none).
//
// Colours: categorical slots 1-2 of the dataviz reference palette, validated
// for both modes (CVD and normal-vision pass; light orange is under 3:1, so
// every bar carries a value label and there is a table view).

export const COMPARE_VIEW_URI = 'ui://ped/compare-wards.html';

export const COMPARE_VIEW_HTML = `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Compare wards</title>
<style>
  :root { --surface:#ffffff; --ink:#191919; --ink2:#666666; --grid:#e6e6e6; --a:#257de0; --b:#f47230; }
  :root[data-theme="dark"] { --surface:#191919; --ink:#efefef; --ink2:#9c9c9c; --grid:#333333; --a:#338ced; --b:#e76624; }
  * { box-sizing: border-box; }
  body { margin:0; padding:16px 18px 14px; background:var(--surface); color:var(--ink);
         font:14px/1.45 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif; }
  h1 { font-size:15px; font-weight:600; margin:0 0 2px; }
  .sub { color:var(--ink2); font-size:12.5px; margin:0 0 12px; }
  .legend { display:flex; flex-wrap:wrap; gap:6px 18px; margin:0 0 12px; font-size:13px; }
  .legend span { display:inline-flex; align-items:center; gap:7px; }
  .sw { width:10px; height:10px; border-radius:2px; display:inline-block; }
  .legend b { font-weight:600; }
  .row { display:grid; grid-template-columns:104px 1fr; align-items:center; column-gap:10px; margin:0 0 10px; }
  .row .name { color:var(--ink2); font-size:13px; text-transform:capitalize; }
  .bars { display:flex; flex-direction:column; gap:2px; border-left:1px solid var(--grid); }
  .bar { position:relative; display:flex; align-items:center; height:14px; cursor:default; }
  .fill { height:10px; border-radius:0 4px 4px 0; min-width:0; }
  .val { margin-left:6px; font-size:12px; color:var(--ink); white-space:nowrap; font-variant-numeric:tabular-nums; }
  .bar:hover .fill, .bar:focus .fill { filter:brightness(1.12); }
  .tip { position:fixed; pointer-events:none; background:var(--ink); color:var(--surface); font-size:12px;
         padding:6px 8px; border-radius:6px; opacity:0; transition:opacity .08s; max-width:240px; z-index:2; }
  .note { color:var(--ink2); font-size:12.5px; margin:10px 0 0; }
  .src { color:var(--ink2); font-size:12px; margin:8px 0 0; }
  button { font:inherit; font-size:12.5px; color:var(--ink); background:transparent; border:1px solid var(--grid);
           border-radius:6px; padding:3px 9px; cursor:pointer; margin-top:10px; }
  table { border-collapse:collapse; width:100%; margin-top:10px; font-size:12.5px; font-variant-numeric:tabular-nums; }
  th, td { text-align:right; padding:4px 6px; border-bottom:1px solid var(--grid); }
  th:first-child, td:first-child { text-align:left; text-transform:capitalize; }
  th { color:var(--ink2); font-weight:600; }
  .empty { color:var(--ink2); }
</style>
</head>
<body>
<div id="app"><p class="sub">Loading…</p></div>
<div class="tip" id="tip" role="tooltip"></div>
<script>
(function () {
  var nextId = 1, pending = {};
  function post(msg) { window.parent.postMessage(msg, '*'); }
  function request(method, params) {
    var id = nextId++;
    post({ jsonrpc: '2.0', id: id, method: method, params: params });
    return new Promise(function (res) { pending[id] = res; });
  }
  function setTheme(t) { if (t === 'dark' || t === 'light') document.documentElement.dataset.theme = t; }
  if (window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches) setTheme('dark');

  function sendSize() {
    post({ jsonrpc: '2.0', method: 'ui/notifications/size-changed',
           params: { width: document.documentElement.scrollWidth, height: document.documentElement.scrollHeight } });
  }
  if (window.ResizeObserver) new ResizeObserver(sendSize).observe(document.body);

  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function crore(rs) { return '\\u20b9' + (rs / 1e7).toFixed(2) + ' crore'; }
  function wardName(x) { return x.ward + ' (' + x.corporation + ' ' + x.number + ')'; }

  function render(d) {
    var app = document.getElementById('app');
    if (!d || !d.a || !d.b) { app.innerHTML = '<p class="sub">No comparison to show.</p>'; return; }
    var A = d.a, B = d.b;
    var sectors = {};
    [A, B].forEach(function (s) { Object.keys(s.by_sector || {}).forEach(function (k) { sectors[k] = true; }); });
    var keys = Object.keys(sectors).map(function (k) {
      var a = (A.by_sector[k] || {}).rs || 0, b = (B.by_sector[k] || {}).rs || 0;
      return { k: k, a: a, b: b, max: Math.max(a, b) };
    }).sort(function (x, y) { return y.max - x.max; });
    var max = keys.reduce(function (m, r) { return Math.max(m, r.max); }, 0) || 1;

    function bar(side, color, rs, k) {
      var x = side === 'a' ? A : B, s = (x.by_sector[k] || {});
      var w = rs ? Math.max(1.5, 100 * rs / max) : 0;
      var tip = esc(k) + ' \\u2014 ' + esc(wardName(x)) + ': ' + (rs ? crore(rs) + ' on ' + s.works + ' works' : 'none counted');
      return '<div class="bar" tabindex="0" data-tip="' + tip + '" aria-label="' + tip + '">' +
        '<div class="fill" style="width:calc(' + w + '% - 90px * ' + (w / 100) + ');background:var(--' + color + ')"></div>' +
        '<span class="val">' + (rs ? crore(rs) : '\\u2014') + '</span></div>';
    }

    var html = '<h1>Paid by sector</h1>' +
      '<p class="sub">Works counted in each ward\\u2019s total. ' + esc(d.about && d.about.source || '') + '</p>' +
      '<div class="legend">' +
        '<span><i class="sw" style="background:var(--a)"></i>' + esc(wardName(A)) + ' \\u00b7 <b>' + esc(A.paid.text) + '</b>, ' + A.works + ' works</span>' +
        '<span><i class="sw" style="background:var(--b)"></i>' + esc(wardName(B)) + ' \\u00b7 <b>' + esc(B.paid.text) + '</b>, ' + B.works + ' works</span>' +
      '</div>';
    if (!keys.length) html += '<p class="empty">Neither ward has works counted in its total.</p>';
    keys.forEach(function (r) {
      html += '<div class="row"><div class="name">' + esc(r.k) + '</div><div class="bars">' +
        bar('a', 'a', r.a, r.k) + bar('b', 'b', r.b, r.k) + '</div></div>';
    });
    [A, B].forEach(function (x) { if (!x.works && x.listed_not_counted) html += '<p class="note">' + esc(x.line) + '</p>'; });
    html += '<button id="tbl" type="button" aria-expanded="false">Show table</button><div id="tblwrap" hidden>' +
      '<table><thead><tr><th>Sector</th><th>' + esc(A.ward) + '</th><th>' + esc(B.ward) + '</th></tr></thead><tbody>' +
      keys.map(function (r) { return '<tr><td>' + esc(r.k) + '</td><td>' + (r.a ? crore(r.a) : '\\u2014') + '</td><td>' + (r.b ? crore(r.b) : '\\u2014') + '</td></tr>'; }).join('') +
      '<tr><td><b>Total</b></td><td><b>' + esc(A.paid.text) + '</b></td><td><b>' + esc(B.paid.text) + '</b></td></tr></tbody></table></div>';
    app.innerHTML = html;

    var tipEl = document.getElementById('tip');
    app.querySelectorAll('.bar').forEach(function (el) {
      function show(e) {
        tipEl.textContent = el.getAttribute('data-tip').replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"');
        var r = el.getBoundingClientRect();
        tipEl.style.left = Math.min(r.left + 8, window.innerWidth - 250) + 'px';
        tipEl.style.top = (r.top - 34) + 'px';
        tipEl.style.opacity = 1;
      }
      el.addEventListener('mouseenter', show); el.addEventListener('focus', show);
      el.addEventListener('mouseleave', function () { tipEl.style.opacity = 0; });
      el.addEventListener('blur', function () { tipEl.style.opacity = 0; });
    });
    var btn = document.getElementById('tbl'), wrap = document.getElementById('tblwrap');
    btn.addEventListener('click', function () {
      wrap.hidden = !wrap.hidden;
      btn.textContent = wrap.hidden ? 'Show table' : 'Hide table';
      btn.setAttribute('aria-expanded', String(!wrap.hidden));
      sendSize();
    });
    sendSize();
  }

  window.addEventListener('message', function (e) {
    if (e.source !== window.parent) return;
    var m = e.data;
    if (!m || m.jsonrpc !== '2.0') return;
    if (m.id !== undefined && pending[m.id] && !m.method) { var f = pending[m.id]; delete pending[m.id]; f(m.result || {}); return; }
    if (m.method === 'ui/notifications/tool-result') render((m.params || {}).structuredContent);
    else if (m.method === 'ui/notifications/host-context-changed') setTheme((m.params || {}).theme);
    else if (m.method === 'ui/resource-teardown' || m.method === 'ping') post({ jsonrpc: '2.0', id: m.id, result: {} });
  });

  request('ui/initialize', {
    appInfo: { name: 'ped-compare-wards', version: '1.0.0' },
    appCapabilities: {},
    protocolVersion: '2026-01-26'
  }).then(function (r) {
    setTheme(r && r.hostContext && r.hostContext.theme);
    post({ jsonrpc: '2.0', method: 'ui/notifications/initialized', params: {} });
  });
  window.__pedRender = render;   // used only by the local preview
})();
</script>
</body>
</html>
`;
