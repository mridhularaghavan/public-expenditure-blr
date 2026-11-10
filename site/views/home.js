import { get, esc, icon, CORPS, setTitle } from '../ui.js';

export const QUESTIONS = [
  { id: 'who-was-paid', q: 'Who was paid for works in my ward?', icon: 'rupee' },
  { id: 'why-built', q: 'Why was this work built? Who asked for it?' },
  { id: 'who-signed', q: 'Who signed the order that approved each work?' },
  { id: 'money-source', q: 'Where does the money for a work come from?', icon: 'stamp' },
  { id: 'amrutha', q: 'What is Amrutha Nagarothana, the ₹6,000 crore grant?' },
  { id: 'who-must-fix', q: 'Which completed works must still be repaired for free?', icon: 'repair' },
  { id: 'what-is-coming', q: 'Which works were awarded recently?', icon: 'future' },
  { id: 'ktpp', q: 'What does the tender law, the KTPP Act, say?' },
  { id: 'skip-tender', q: 'Can a work skip tendering?', icon: 'tender' },
  { id: 'how-tender', q: 'How is a contractor chosen?', icon: 'person' },
];

export async function vWards(p, main) {
  setTitle('Find a ward');
  const W = await get('wards.json');
  const by = {};
  for (const w of W.wards) (by[w.corp] ||= []).push(w);
  const byKey = Object.fromEntries(W.wards.map(w => [w.key, w]));
  // Old ward names (198, 225 and 243-ward maps) lead to every 2025 ward they overlap.
  const oldOf = {};
  for (const o of W.old) for (const k of o.wards) (oldOf[k] ||= []).push(o.name);
  const norm = t => String(t || '').toLowerCase().normalize('NFKD').replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
  const hay = Object.fromEntries(W.wards.map(w => [w.key, norm([w.id, w.name, w.name_kn, CORPS[w.corp], ...(oldOf[w.key] || [])].join(' '))]));
  const counts = w => {
    const n = Object.values(w.sectors).reduce((a, s) => a + s.works, 0), part = w.partial?.works || 0;
    return n || part ? `${n} mostly here${part ? ` · ${part} partly` : ''}` : 'no works on record';
  };
  const item = (w, why = '') => `<li><a href="#/ward/${w.key}"><span class="wn">${w.id}</span><span class="wname">${esc(w.name)}${why}</span><span class="wc">${counts(w)}</span></a></li>`;
  main.innerHTML = `
  <section class="page narrow">
    <a class="backbar" href="#/">${icon('back')}<span>Big picture</span></a>
    <h1>Find a ward</h1>
    <p class="lead">Type a ward, a locality or an old ward name. Since 2025 Bengaluru has 369 wards in five city corporations.</p>
    <form class="wsearch" role="search" onsubmit="return false">
      <label for="wq">Ward or locality</label>
      <input id="wq" type="search" autocomplete="off" placeholder="For example: Austin Town, Jayanagar, 85" aria-describedby="wq-say">
      <p id="wq-say" class="fine" aria-live="polite"></p>
    </form>
    <ul class="wardlist" id="wres"></ul>
    <h2 class="h-corps">Or browse by corporation</h2>
    ${Object.entries(by).map(([c, ws]) => `
      <details class="fold corp"><summary><span>${esc(CORPS[c])} <small>${ws.length} wards</small></span><svg class="chev" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.6"/></svg></summary>
      <ul class="wardlist">${ws.map(w => item(w)).join('')}</ul></details>`).join('')}
    <p class="fine">"Mostly here": works from old wards that lie mostly in this ward. These make up the ward's totals. "Partly": works from old wards that only partly overlap it.</p>
  </section>`;
  const q = main.querySelector('#wq'), res = main.querySelector('#wres'), say = main.querySelector('#wq-say');
  const run = () => {
    const t = norm(q.value);
    if (!t) { res.innerHTML = ''; say.textContent = ''; return; }
    const words = t.split(' ');
    const hits = W.wards.filter(w => words.every(x => hay[w.key].includes(x)));
    // Wards whose own name matches come first.
    hits.sort((a, b) => (norm(b.name).includes(t) - norm(a.name).includes(t)) || a.name.localeCompare(b.name));
    res.innerHTML = hits.slice(0, 30).map(w => {
      const viaOld = !norm(`${w.id} ${w.name} ${w.name_kn}`).includes(words[0]) && (oldOf[w.key] || []).find(n => norm(n).includes(words[0]));
      return item(byKey[w.key], viaOld ? ` <small class="dim">overlaps old ward ${esc(viaOld)}</small>` : ` <small class="dim">${esc(CORPS[w.corp])}</small>`);
    }).join('');
    say.textContent = hits.length ? `${hits.length} ${hits.length === 1 ? 'ward' : 'wards'} found${hits.length > 30 ? '. Showing the first 30' : ''}.` : 'No ward found. Try another spelling, or browse by corporation below.';
  };
  q.addEventListener('input', run);
  const start = p.query.get('q');
  if (start) { q.value = start; run(); }
  q.focus({ preventScroll: true });
}
