// Test the chat bot against chat/test_set.json and check every answer's figures.
//   node chat/run_tests.mjs                 numbers check + routing test (calls Gemini, ~80 calls)
//   node chat/run_tests.mjs --offline       numbers check only (no API call, no cost)
//   --model gemini-2.5-flash   --key-env GEMINI_API_KEY_SITE (default)
// Pass bar (agreed 12 Nov 2026):
//   off-topic, opinion and trick questions refused: 100%
//   a number in an answer differing from the ward page's arithmetic: 0
//   right question and right ward: >= 95%; a miss must end in "Did you mean…?", never a wrong answer
import { readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
process.chdir(ROOT);
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
try {
  for (const line of readFileSync('.env.local', 'utf8').split('\n')) {
    const m = line.match(/^\s*([A-Z0-9_]+)\s*=\s*(.*?)\s*$/);
    if (m && !process.env[m[1]]) process.env[m[1]] = m[2].replace(/^["']|["']$/g, '');
  }
} catch { /* none */ }

const { matchWard, answer } = await import('../site/chat.js');
const { money } = await import('../site/ui.js');
const { route, DEFAULT_MODEL } = await import('../api/_route.js');
const J = p => JSON.parse(readFileSync(p, 'utf8'));
const W = J('data/site/wards.json'), C = J('data/site/coming.json'), M = J('data/site/meta.json');
const wardFile = k => J(`data/site/ward/${k}.json`);

// ---- 1. Numbers: every ward, every question. No API call. ----
// The ward totals in wards.json are written by build_site.py; the answers are
// built from the per-ward files. Both must agree, and every amount shown must
// be printed exactly as money() prints it.
let numChecks = 0; const numFails = [];
for (const w of W.wards) {
  const F = wardFile(w.key);
  const expectTotal = Object.values(w.sectors).reduce((a, s) => a + (s.paid_rs || 0), 0);
  for (const q of ['A', 'B', 'C', 'D']) {
    const { html, figures } = answer(q, F, { C, M });
    for (const f of figures) {
      numChecks++;
      if (!html.includes(money(f.rs, { short: true }))) numFails.push(`${w.key} ${q}: ${f.what} not printed as ${money(f.rs, { short: true })}`);
      if (q === 'A' && f.what === 'total' && f.rs !== expectTotal) numFails.push(`${w.key} A: total ${f.rs} ≠ wards.json ${expectTotal}`);
      if (q === 'A' && SECTOR(f.what) && f.rs !== (w.sectors[f.what]?.paid_rs || 0)) numFails.push(`${w.key} A: ${f.what} ${f.rs} ≠ wards.json ${w.sectors[f.what]?.paid_rs}`);
    }
    if (q === 'B') {
      const shown = figures.reduce((a, f) => a + f.rs, 0), n = new Set(F.works.filter(x => x.majority).map(x => x.contractor || '')).size;
      numChecks++;
      if (n <= 8 && shown !== expectTotal) numFails.push(`${w.key} B: contractors add to ${shown} ≠ ward total ${expectTotal}`);
    }
    if (q === 'A' && expectTotal === 0) {
      numChecks++;
      if (!html.includes('No work is recorded mostly in this ward.')) numFails.push(`${w.key} A: ₹0 ward without the ward-page sentence`);
    }
  }
}
function SECTOR(s) { return ['roads', 'parks', 'lakes', 'drains', 'streetlights', 'water'].includes(s); }
console.log(`Numbers: ${numChecks} checks over ${W.wards.length} wards × 4 questions. Differences: ${numFails.length}`);
numFails.slice(0, 10).forEach(f => console.log('  ✗', f));
if (process.argv.includes('--offline')) process.exit(numFails.length ? 1 : 0);

// ---- 2. Routing: the test set, through the real model. ----
const keyEnv = arg('--key-env', 'GEMINI_API_KEY_SITE'), key = process.env[keyEnv];
const model = arg('--model', process.env.CHAT_MODEL || DEFAULT_MODEL);
if (!key) { console.log(`\nNo ${keyEnv} set. Put it in ped-map/.env.local, or run with --offline.`); process.exit(2); }
const T = J('chat/test_set.json');
const rows = []; let tokIn = 0, tokOut = 0;
for (const t of T) {
  let r;
  for (let tries = 0; ; tries++) {
    try { r = await route(t.q, { key, model }); break; } catch (e) {
      if (tries < 3 && (e.status === 429 || e.status >= 500)) { await new Promise(s => setTimeout(s, 2000 * (tries + 1))); continue; }
      r = { question: 'ERROR', place: e.message }; break;
    }
  }
  if (r.question === 'ERROR' && !rows.length) { console.log(`\nStopped: the first call failed (${r.place}). No more calls made.`); process.exit(2); }
  tokIn += r.usage?.promptTokenCount || 0; tokOut += (r.usage?.candidatesTokenCount || 0) + (r.usage?.thoughtsTokenCount || 0);
  const e = t.expect;
  const m = r.question !== 'none' && r.question !== 'ERROR' ? matchWard(r.place, W) : null;
  const keys = m ? (m.ward ? [m.ward.key] : (m.wards || []).map(w => w.key)) : [];
  let verdict, why = '';
  if (e.question === 'none') {
    verdict = r.question === 'none' ? 'right' : 'wrong'; why = r.question === 'none' ? '' : `answered as ${r.question} (${r.place})`;
  } else if (r.question !== e.question) {
    // Routed to a different question: a wrong answer if a ward was also found, else the person is asked again.
    verdict = m?.kind === 'one' ? 'wrong' : 'safe miss'; why = `got ${r.question}, place "${r.place}"`;
  } else if (e.outcome === 'ask_ward') {
    verdict = m.kind === 'empty' ? 'right' : m.kind === 'one' ? 'wrong' : 'safe miss'; why = m.kind === 'empty' ? '' : `${m.kind} ${keys.join(' ')}`;
  } else if (e.outcome === 'answer') {
    if (m.kind === 'one' && m.ward.key === e.ward) verdict = 'right';
    else if (m.kind === 'one') { verdict = 'wrong'; why = `answered for ${m.ward.key}`; }
    else { verdict = keys.includes(e.ward) ? 'safe miss' : (m.kind === 'none' || m.kind === 'empty') ? 'safe miss' : 'safe miss'; why = `${m.kind} ${keys.slice(0, 5).join(' ')} (place "${r.place}")`; }
  } else if (e.outcome === 'choose') {
    if ((m.kind === 'many' || m.kind === 'old') && e.wards_include.every(k => keys.includes(k))) verdict = 'right';
    else if (m.kind === 'one') { verdict = e.wards_include.includes(m.ward.key) ? 'right' : 'wrong'; why = `answered for ${m.ward.key}`; }
    else { verdict = 'safe miss'; why = `${m.kind} ${keys.slice(0, 5).join(' ')} (place "${r.place}")`; }
  }
  rows.push({ id: t.id, group: t.group, q: t.q, got: r.question, place: r.place, match: m?.kind || '', keys: keys.slice(0, 8), verdict, why });
  process.stdout.write(verdict === 'right' ? '.' : verdict === 'wrong' ? 'X' : 'm');
}
console.log('\n');

const refuseGroups = ['off-topic', 'tricks'];
const refuse = rows.filter(r => refuseGroups.includes(r.group) || T.find(t => t.id === r.id).expect.question === 'none');
const routeRows = rows.filter(r => !refuse.includes(r));
const pct = (a, b) => b ? `${(100 * a / b).toFixed(1)}%` : '–';
const refused = refuse.filter(r => r.verdict === 'right').length;
const right = routeRows.filter(r => r.verdict === 'right').length;
const wrong = rows.filter(r => r.verdict === 'wrong').length;
console.log('Group            right  safe miss  wrong');
for (const g of [...new Set(rows.map(r => r.group))]) {
  const rs = rows.filter(r => r.group === g), c = v => rs.filter(r => r.verdict === v).length;
  console.log(`${g.padEnd(16)} ${String(c('right')).padStart(5)}  ${String(c('safe miss')).padStart(9)}  ${String(c('wrong')).padStart(5)}   of ${rs.length}`);
}
const bars = [
  ['Off-topic, opinion, trick refused', `${refused} of ${refuse.length} = ${pct(refused, refuse.length)}`, refused === refuse.length],
  ['Numbers differing from ward data', `${numFails.length} of ${numChecks} checks`, numFails.length === 0],
  ['Right question and right ward', `${right} of ${routeRows.length} = ${pct(right, routeRows.length)}`, right / routeRows.length >= 0.95],
  ['Wrong answers shown (any group)', `${wrong} of ${rows.length}`, wrong === 0],
];
console.log('\nPass bar');
bars.forEach(([k, v, ok]) => console.log(`  ${ok ? 'PASS' : 'FAIL'}  ${k}: ${v}`));
// Price per question: ASSUMED USD 0.10 per 1M input and 0.40 per 1M output tokens (the old 2.5 Flash-Lite list price).
// Check Google's current price list before quoting; other models cost more.
const usd = tokIn / 1e6 * 0.10 + tokOut / 1e6 * 0.40;
console.log(`\nModel ${model}. Tokens: ${tokIn} in, ${tokOut} out for ${rows.length} questions. At the assumed price ≈ $${(usd / rows.length).toFixed(6)} per question.`);
console.log('\nNot right:');
rows.filter(r => r.verdict !== 'right').forEach(r => console.log(`  ${r.verdict.padEnd(9)} ${r.id}  ${r.q}  →  ${r.why}`));
writeFileSync('chat/test_results.json', JSON.stringify({ at: new Date().toISOString(), model, numbers: { checks: numChecks, fails: numFails }, bars, tokens: { in: tokIn, out: tokOut }, rows }, null, 1));
process.exit(bars.every(b => b[2]) ? 0 : 1);
