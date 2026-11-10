import { get, esc, icon, CORPS, setTitle } from '../ui.js';

export const QUESTIONS = [
  { id: 'who-was-paid', q: 'Who was paid for works in my ward?', icon: 'rupee' },
  { id: 'why-built', q: 'Why was this work built? Who asked for it?' },
  { id: 'money-source', q: 'Where does the money for a work come from?', icon: 'stamp' },
  { id: 'amrutha', q: 'What is Amrutha Nagarothana, the ₹6,000 crore grant?' },
  { id: 'who-must-fix', q: 'Which completed works must still be repaired for free?', icon: 'repair' },
  { id: 'what-is-coming', q: 'Which works were awarded recently?', icon: 'future' },
  { id: 'ktpp', q: 'What does the tender law, the KTPP Act, say?' },
  { id: 'skip-tender', q: 'Can a work skip tendering?', icon: 'tender' },
  { id: 'how-tender', q: 'How is a contractor chosen?', icon: 'person' },
];

export async function vWards(p, main) {
  setTitle('All wards');
  const W = await get('wards.json');
  const by = {};
  for (const w of W.wards) (by[w.corp] ||= []).push(w);
  main.innerHTML = `
  <section class="page narrow">
    <a class="backbar" href="#/">${icon('back')}<span>Big picture</span></a>
    <h1>All 369 wards</h1>
    <p class="lead">Since 2025 Bengaluru has five city corporations. Choose a corporation, then a ward. The count beside each ward includes works recorded in old wards that only partly overlap it.</p>
    ${Object.entries(by).map(([c, ws]) => `
      <details class="fold corp"><summary><span>${esc(CORPS[c])} <small>${ws.length} wards</small></span><svg class="chev" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.6"/></svg></summary>
      <ul class="wardlist">${ws.map(w => {
        const n = Object.values(w.sectors).reduce((a, s) => a + s.works, 0);
        return `<li><a href="#/ward/${w.key}"><span class="wn">${w.id}</span><span class="wname">${esc(w.name)}</span><span class="wc">${n ? `${n} works` : 'no works on record'}</span></a></li>`;
      }).join('')}</ul></details>`).join('')}
  </section>`;
}
