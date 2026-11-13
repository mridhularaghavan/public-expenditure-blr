// "Ask about your ward" (prototype, 12 Nov 2026; design in chat/DESIGN.md).
// The AI (api/ask.js) only names the question (A-D) and copies the place words.
// This file matches the ward by code and builds every answer from the same
// ward files the ward page reads, with the same rules. No number comes from the AI.
import { esc, money, niceDate, SECTORS, CORPS, STATUS, repairRunning, tenderDated, awardWindow } from './ui.js';

export const QUESTIONS = {
  A: 'How much was spent in my ward, and on what?',
  B: 'Who was paid for works in my ward?',
  C: 'Which completed works must still be repaired for free?',
  D: 'Which works were awarded recently?',
};

// Kannada vowel signs are marks (\p{M}); keep them. Zero-width joiners go.
const norm = t => String(t || '').toLowerCase().normalize('NFKD').replace(/[\u200c\u200d]/g, '').replace(/[^\p{L}\p{M}\p{N}]+/gu, ' ').trim();
// Words that name no place.
const FILLER = new Set(['ward', 'wards', 'no', 'number', 'my', 'area', 'in', 'the', 'of', 'ವಾರ್ಡ್', 'ವಾರ್ಡ', 'ಸಂಖ್ಯೆ', 'ನಂ']);
// Kannada "in X": ಜಕ್ಕೂರಿನಲ್ಲಿ, ಹೆಬ್ಬಾಳದಲ್ಲಿ. Also typed in English letters: "Jakkur nalli".
const KN_IN = /(ನಲ್ಲಿ|ದಲ್ಲಿ|ಯಲ್ಲಿ|ಅಲ್ಲಿ|ಲ್ಲಿ)$/u;
['alli', 'nalli', 'dalli', 'yalli', 'ge', 'ಗೆ', 'ನನ್ನ', 'nanna'].forEach(x => FILLER.add(x));
const unInflect = x => { const n = x.normalize('NFC'); return KN_IN.test(n) ? n.replace(KN_IN, '').normalize('NFKD') : x; };
const clean = t => norm(t).split(' ').map(unInflect).filter(x => x && !FILLER.has(x) && !FILLER.has(x.normalize('NFC'))).join(' ');
// A Kannada word with its last vowel sign dropped: ಜಕ್ಕೂರು and ಜಕ್ಕೂರಿ both give ಜಕ್ಕೂರ.
const stem = t => t.replace(/\p{M}+$/u, '');
const placeName = n => n.replace(/\s+(ward|ವಾರ್ಡ್)$/i, '');

function lev(a, b) {
  if (Math.abs(a.length - b.length) > 3) return 9;
  const d = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    let prev = d[0]; d[0] = i;
    for (let j = 1; j <= b.length; j++) {
      const t = d[j];
      d[j] = Math.min(d[j] + 1, d[j - 1] + 1, prev + (a[i - 1] === b[j - 1] ? 0 : 1));
      prev = t;
    }
  }
  return d[b.length];
}
const squash = t => t.replace(/\s+/g, '');

// W = wards.json. Returns one of:
//   { kind: 'one', ward }
//   { kind: 'old', name, wards }    an old ward name, now part of several wards
//   { kind: 'many', wards }         several close matches: "Did you mean…?"
//   { kind: 'none' }                nothing found
//   { kind: 'empty' }               no place given
export function matchWard(place, W) {
  const t = clean(place);
  if (!t) return { kind: 'empty' };
  const own = w => [norm(placeName(w.name)), norm(placeName(w.name_kn))];
  // 1. A ward number alone: five corporations each have a ward with that number.
  if (/^\d+$/.test(t)) {
    const ws = W.wards.filter(w => String(w.id) === t);
    return ws.length ? { kind: 'many', wards: ws } : { kind: 'none' };
  }
  // 2. The exact name of a 2025 ward (English or Kannada, spaces ignored).
  const exact = W.wards.filter(w => own(w).some(n => n && (squash(n) === squash(t) || (/\p{Script=Kannada}/u.test(t) && stem(squash(n)) === stem(squash(t))))));
  if (exact.length === 1) return { kind: 'one', ward: exact[0] };
  if (exact.length > 1) return { kind: 'many', wards: exact };
  // 3. The exact name of an old ward (198, 225 or 243 maps).
  const olds = W.old.filter(o => squash(norm(o.name)) === squash(t) || squash(norm(placeName(o.name))) === squash(t));
  if (olds.length) {
    const keys = [...new Set(olds.flatMap(o => o.wards))];
    const ws = keys.map(k => W.wards.find(w => w.key === k)).filter(Boolean);
    return ws.length === 1 ? { kind: 'one', ward: ws[0] } : { kind: 'old', name: olds[0].name, wards: ws };
  }
  // 4. Every typed word appears in a 2025 ward name.
  const words = t.split(' ');
  const part = W.wards.filter(w => own(w).some(n => words.every(x => n.includes(x))));
  if (part.length) return { kind: 'many', wards: part.slice(0, 8) };
  // 5. Every typed word appears in an old ward name.
  const oldPart = W.old.filter(o => words.every(x => norm(o.name).includes(x)));
  if (oldPart.length) {
    const keys = [...new Set(oldPart.flatMap(o => o.wards))];
    return { kind: 'many', wards: keys.map(k => W.wards.find(w => w.key === k)).filter(Boolean).slice(0, 8) };
  }
  // 6. A close spelling (typo): ask, never pick.
  const sq = squash(t), lim = sq.length <= 5 ? 1 : 2;
  const near = W.wards.map(w => [w, Math.min(...own(w).filter(Boolean).map(n => lev(squash(n), sq)))])
    .filter(([, d]) => d <= lim).sort((a, b) => a[1] - b[1]).map(([w]) => w);
  if (near.length) return { kind: 'many', wards: near.slice(0, 8) };
  return { kind: 'none' };
}

// Live search for the ward picker. Same idea as the Find a ward box:
// every typed word must appear in the ward's number, names or old ward names.
// Wards whose own name matches come first.
export function searchWards(text, W, limit = 12) {
  const t = clean(text);
  if (!t) return [];
  const oldOf = W._oldOf || (W._oldOf = W.old.reduce((m, o) => { for (const k of o.wards) (m[k] ||= []).push(o.name); return m; }, {}));
  const words = t.split(' ');
  const own = w => norm(`${w.id} ${placeName(w.name)} ${placeName(w.name_kn)}`);
  const hits = W.wards.map(w => {
    const mine = words.every(x => own(w).includes(x));
    const via = mine ? null : (oldOf[w.key] || []).find(n => words.every(x => norm(n).includes(x)));
    return mine || via ? { ward: w, via, exact: squash(norm(placeName(w.name))) === squash(t) || String(w.id) === t } : null;
  }).filter(Boolean);
  hits.sort((a, b) => (b.exact - a.exact) || (!a.via - !b.via) * -1 || a.ward.name.localeCompare(b.ward.name));
  if (hits.length) return hits.slice(0, limit);
  const m = matchWard(text, W);   // close spellings
  return (m.wards || (m.ward ? [m.ward] : [])).map(ward => ({ ward, via: null })).slice(0, limit);
}
export { wardLine };

const plural = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
const sum = a => a.reduce((t, w) => t + w.paid_rs, 0);
const wardLine = W => `${esc(placeName(W.name))}, ward ${W.id}, ${esc(CORPS[W.corp])}`;
const wardLink = (W, time = 'past') => `<a class="textlink" href="#/ward/${W.key}/${time}/all">See the ward page</a>`;
const workLink = w => `<a class="textlink" href="#/work/${encodeURIComponent(w.key)}">${esc(w.title)}</a>`;
const contractorName = w => (w.contractor ? w.contractor + (w.contractor_cut ? '…' : '') : 'Not named');

// Every answer: { html, figures: [{ what, rs }] }. figures lists each money amount
// shown, so the test can check it against the ward page's own arithmetic.
export function answer(qid, W, { C, M, kick = true } = {}) {
  const own = W.works.filter(w => w.majority), near = W.works.filter(w => !w.majority);
  const figures = [];
  const fig = (what, rs) => { figures.push({ what, rs }); return money(rs, { short: true }); };
  let body = '';

  if (qid === 'A') {
    const secs = Object.keys(SECTORS).filter(s => own.some(w => w.sector === s))
      .map(s => [s, own.filter(w => w.sector === s)]).sort((a, b) => sum(b[1]) - sum(a[1]));
    body = own.length
      ? `<p><b>${fig('total', sum(own))}</b> paid for ${plural(own.length, 'work')} mostly in this ward.</p>
         <ul>${secs.map(([s, ws]) => `<li>${SECTORS[s]}: ${fig(s, sum(ws))}, ${plural(ws.length, 'work')}</li>`).join('')}</ul>`
      : `<p>No work is recorded mostly in this ward.</p>`;
    if (near.length) body += `<p class="fine">${plural(near.length, 'work')} · ${fig('partly', sum(near))} full package value of works that partly overlap, not spending in this ward.</p>`;
    if (M?.bills_to) body += `<p class="fine">Gross amounts, as BBMP's payment records (IFMS) show them. Bill data to ${niceDate(M.bills_to)}.</p>`;
  }

  if (qid === 'B') {
    const by = new Map();
    for (const w of own) { const k = contractorName(w); by.set(k, [...(by.get(k) || []), w]); }
    const rows = [...by].sort((a, b) => sum(b[1]) - sum(a[1]));
    body = own.length
      ? `<p>Paid for works mostly in this ward, largest payment first:</p>
         <ul>${rows.slice(0, 8).map(([c, ws]) => `<li><b>${esc(c)}</b>: ${fig('contractor', sum(ws))}, ${plural(ws.length, 'work')}</li>`).join('')}</ul>
         ${rows.length > 8 ? `<p class="fine">${plural(rows.length - 8, 'more contractor')} on the ward page.</p>` : ''}`
      : `<p>No work is recorded mostly in this ward.</p>`;
    if (near.length) body += `<p class="fine">${plural(near.length, 'work')} from old wards that only partly overlap this ward are listed on the ward page, with their full package value.</p>`;
  }

  if (qid === 'C') {
    const run = W.works.filter(repairRunning);
    const done = run.filter(w => w.status === 'guarantee' || w.status === 'finished'), rest = run.filter(w => !done.includes(w));
    const li = w => `<li>${workLink(w)}<br><small>Contractor ${esc(contractorName(w))} · repair period to ${niceDate(w.dlp_to)}</small></li>`;
    body = run.length
      ? `${done.length ? `<p><b>${STATUS.guarantee.label}</b> (${done.length})</p><ul>${done.slice(0, 10).map(li).join('')}</ul>` : ''}
         ${rest.length ? `<p><b>Repair period recorded, completion not recorded</b> (${rest.length})</p><ul>${rest.slice(0, 10).map(li).join('')}</ul>` : ''}
         <p class="fine">These works are complete. Until the date shown, the contractor must repair defects at their own cost.</p>`
      : `<p>No repair period is running for recorded works in this ward. This does not prove that no work happened here.</p>`;
  }

  if (qid === 'D') {
    if (!C) body = '<p>Awarded works could not be loaded. Try again later.</p>';
    else {
      const placed = Object.values(C.corporations).flat().filter(t => t.wards?.some(x => x.key === W.key));
      const elsewhere = (C.corporations[W.corp] || []).filter(t => !t.wards?.some(x => x.key === W.key));
      body = `${tenderDated(C)}<p>Works whose tender was awarded to a contractor ${esc(awardWindow(C))}.</p>
        <p><b>Placed in this ward (inferred)</b>: ${plural(placed.length, 'work')}</p>
        ${placed.length ? `<ul>${placed.slice(0, 10).map(t => `<li>${esc(t.title)}<br><small>Contractor ${esc(t.contractor || 'Not named in the record')} · awarded ${niceDate(t.awarded)}</small></li>`).join('')}</ul>`
          : `<p>No awarded tender could be placed in this ward. This does not prove that none was awarded here.</p>`}
        <p class="fine">Elsewhere in ${esc(CORPS[W.corp])}, or ward not known: ${plural(elsewhere.length, 'work')}.</p>`;
    }
  }

  const html = `${kick ? `<p class="kick">${esc(QUESTIONS[qid])} · ${wardLine(W)}</p>` : ''}${body}<p>${wardLink(W, qid === 'C' ? 'present' : qid === 'D' ? 'future' : 'past')}</p>`;
  return { html, figures };
}

// ---- The box on the start page ----
export function mountChat(el, get) {
  el.innerHTML = `
    <form class="wsearch chatbox" onsubmit="return false">
      <label for="chq">Ask about your ward</label>
      <span class="chatrow"><input id="chq" type="search" maxlength="300" autocomplete="off" placeholder="For example: Who was paid for works in Jakkur?"><button class="pill dark" type="submit">Ask</button></span>
    </form>
    <div class="chips chat-qs" role="group" aria-label="Questions I can answer">${Object.values(QUESTIONS).map(q => `<button type="button">${esc(q)}</button>`).join('')}</div>
    <div class="chat-out" aria-live="polite"></div>`;
  const input = el.querySelector('#chq'), out = el.querySelector('.chat-out');
  let pending = null;   // a question waiting for its ward
  const say = h => { out.innerHTML = h; };
  const refuse = () => say(`<p>I can answer only these questions:</p><ul>${Object.values(QUESTIONS).map(q => `<li>${esc(q)}</li>`).join('')}</ul>`);

  async function show(qid, ward) {
    pending = null;
    const [W, C, M] = await Promise.all([get(`ward/${ward.key}.json`), qid === 'D' ? get('coming.json').catch(() => null) : null, get('meta.json')]);
    say(answer(qid, W, { C, M }).html);
  }
  async function place(qid, text) {
    const m = matchWard(text, await get('wards.json'));
    if (m.kind === 'one') return show(qid, m.ward);
    pending = qid;
    if (m.kind === 'empty') return say('<p>Which ward? Type its name.</p>');
    if (m.kind === 'none') return say('<p>No ward found. Try another spelling, or <a class="textlink" href="#/wards">find your ward on the map</a>.</p>');
    const lead = m.kind === 'old' ? `${esc(m.name)} is an old ward. It is now part of these wards:` : 'Did you mean…?';
    say(`<p>${lead}</p><div class="chips chat-pick">${m.wards.map(w => `<button type="button" data-key="${w.key}">${wardLine(w)}</button>`).join('')}</div>`);
    out.querySelectorAll('[data-key]').forEach(b => b.addEventListener('click', () => show(qid, m.wards.find(w => w.key === b.dataset.key))));
  }
  async function submit() {
    const q = input.value.trim();
    if (!q) return;
    // A ward typed in reply to "Which ward?" is matched by code. No AI call.
    // Anything that matches no ward is treated as a new question.
    if (pending) {
      if (matchWard(q, await get('wards.json')).kind !== 'none') return place(pending, q);
      pending = null;
    }
    say('<p class="loading">Reading your question…</p>');
    let r;
    try {
      r = await fetch('/api/ask', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ q }) }).then(x => x.json());
    } catch { r = { status: 'busy' }; }
    if (r.status !== 'ok') return say('<p>Too many questions today. Try again later, or <a class="textlink" href="#/wards">find your ward on the map</a>.</p>');
    if (r.question === 'none') return refuse();
    return place(r.question, r.place);
  }
  el.querySelector('form').addEventListener('submit', submit);
  el.querySelectorAll('.chat-qs button').forEach(b => b.addEventListener('click', () => {
    pending = Object.keys(QUESTIONS).find(k => QUESTIONS[k] === b.textContent);
    input.value = '';
    say(`<p class="kick">${esc(b.textContent)}</p><p>Which ward? Type its name.</p>`);
    input.focus();
  }));
}
