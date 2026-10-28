// Discovery page: ten questions about Bengaluru's road money, from tender to
// payment. Every figure comes from data/insights.json, built by
// insights/build_insights_v2.py; nothing here is typed as a number.
//
// Each card says how far the records answer its question. A card that only
// partly answers says what is missing, in the same place on every card.

const $ = id => document.getElementById(id);
const esc = s => String(s == null ? '' : s)
  .replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const IN = new Intl.NumberFormat('en-IN');
let F = {}, B = [];

// A figure from the build, formatted for Indian readers.
const n = k => F[k] == null ? '—' : IN.format(F[k]);

const STATUS = {
  yes: ['pill-yes', 'Answered'],
  part: ['pill-part', 'Partly'],
  no: ['pill-no', 'Not yet']
};

// Each card: the question, how far the records answer it, the one figure
// nearest the answer, a sentence, and the detail behind "Show the detail".
const CARDS = [
  { id: 'procurement', q: 'How much procurement is happening?', status: 'yes',
    big: () => [n('tenders_road'), 'road tenders in three years'],
    say: () => `Of <b>${n('tenders_all')}</b> tenders worth ₹<b>${n('tenders_all_cr')}</b> cr, roads are <b>${n('tenders_road_pct')}%</b> by number and <b>${n('tenders_road_cr_pct')}%</b> by value: ₹<b>${n('tenders_road_cr')}</b> cr. Roads are the largest single kind of work, but they do not dominate.`,
    charts: [
      { title: 'Tenders issued, by year', chart: 'tender_fy', fields: ['road', 'other'], names: ['Road', 'Other'], fmt: 'n' },
      { title: 'Estimated value, ₹ cr, by year', chart: 'tender_fy', fields: ['road_cr', 'other_cr'], names: ['Road', 'Other'], fmt: 'n' }],
    note: 'A road tender is a works tender tagged Road or Footpath, and not also a building, school, toilet, park or hospital. The value is the estimate when the tender was issued. Re-calls of one tender count once.' },

  { id: 'money', q: 'Where does the money come from?', status: 'part',
    big: () => [n('top6_heads_pct') + '%', `of road money comes from 6 of ${n('budget_heads')} budget heads`],
    say: () => 'Amruth Nagarothana, the state\'s package for Bengaluru, pays for few road jobs and most of the money. Ward maintenance is the opposite: about half the jobs and a small share of the money.',
    charts: [
      { title: 'Share of road money, by budget head', chart: 'budget_head', fields: ['money_pct'], names: ['Share of money'], fmt: 'pct' },
      { title: 'Share of road money, by fund category', chart: 'fund_source', fields: ['money_pct'], names: ['Share of money'], fmt: 'pct' }],
    note: 'The fund category is BBMP\'s own label on each bill. It does not line up with the budget head.',
    missing: 'How much each head was allocated, against what was tendered, awarded and spent. That needs the budget book, and a tender-to-job link that exists today for about a quarter of jobs.' },

  { id: 'kinds', q: 'What kinds of road works are commissioned?', status: 'part',
    big: () => [n('kind_widen_new_jobs'), 'paid road jobs name widening or a new road'],
    say: () => `The paid record is almost all upkeep and improvement, not expansion. Most road jobs also name drains, and a quarter name footpaths. Road History sheets so far cover <b>${n('km_total')}</b> km of road worked on.`,
    charts: [{ title: 'What road jobs name in their description', chart: 'work_kind', fields: ['jobs_pct', 'money_pct'], names: ['Share of jobs', 'Share of money'], fmt: 'pct' }],
    note: 'Read from the job description by keyword. One job can name several kinds, so the shares add up to more than 100%.',
    missing: 'Length and ward for every job. Road History sheets exist for most FY 2022-23 jobs and almost none after FY 2023-24.' },

  { id: 'contractors', q: 'Who gets the contracts?', status: 'part',
    big: () => [n('top10_pct') + '%', 'of road money went to the top 10 contractors'],
    say: () => `<b>${n('contractors')}</b> contractors were paid for road work. The top 5 took <b>${n('top5_pct')}%</b> and the top 50 took <b>${n('top50_pct')}%</b>. <b>${n('one_job_contractors')}</b> were paid for one job only.`,
    charts: [{ title: 'Top 10 contractors, share of road money', chart: 'top_contractor', fields: ['money_pct'], names: ['Share of money'], fmt: 'pct' }],
    missing: 'Who bid and lost, and how many registered contractors never win. The tender file names only the winner.' },

  { id: 'competition', q: 'How competitive is procurement?', status: 'no',
    big: () => [n('road_multi_call_pct') + '%', 'of road tenders needed more than one call'],
    say: () => `On the latest call, <b>${n('road_no_award_pct')}%</b> of road tenders were recalled, retendered, suspended or got no bids. The tender file names a winner for only <b>${n('road_winner_named_pct')}%</b>.`,
    charts: [{ title: 'Road tenders by latest status', chart: 'tender_status', fields: ['share_pct'], names: ['Share of road tenders'], fmt: 'pct', flag: 'flag' }],
    missing: 'Bids per tender, single-bid tenders, and award price against the estimate. These are in the bid evaluation statements BBMP uploads with jobs, not read yet.' },

  { id: 'size', q: 'What does a typical contract look like?', status: 'part',
    big: () => ['₹' + n('median_job_lakh') + ' lakh', 'paid for a typical road job'],
    say: () => `Jobs of ₹10 cr and above are <b>${n('big_jobs_pct')}%</b> of road jobs and <b>${n('big_money_pct')}%</b> of the money. The city buys many small works and a few very large ones.`,
    charts: [{ title: 'Road jobs by amount paid', chart: 'job_size', fields: ['jobs_pct', 'money_pct'], names: ['Share of jobs', 'Share of money'], fmt: 'pct' }],
    missing: 'The contract value. This is the amount paid per job. The contract value is printed on the work order, which is being read now.' },

  { id: 'time', q: 'Do works finish on time?', status: 'part',
    big: () => [n('median_build_days') + ' days', 'from work order to completion, median'],
    say: () => `For <b>${n('time_works')}</b> works with a Road History, <b>${n('build_over_6m_pct')}%</b> took more than six months and <b>${n('eot_pct')}%</b> record an extension of time.`,
    charts: [{ title: 'Time from work order to completion', chart: 'build_time', fields: ['share_pct'], names: ['Share of works'], fmt: 'pct' }],
    note: 'Completion is the start of the defect liability period printed on the Road History sheet.',
    missing: 'The time each contract allowed, so lateness cannot be measured yet. It is printed on the work order and the completion certificate.' },

  { id: 'budget', q: 'Do works stay within budget?', status: 'part',
    big: () => [n('median_final_pct') + '%', 'of the sanctioned amount: the median final cost'],
    say: () => `On <b>${n('cert_jobs')}</b> completion certificates, <b>${n('over_pct')}%</b> of works came in above sanction, and <b>${n('over5_pct')}%</b> more than 5% above.`,
    charts: [{ title: 'Final cost as a share of the sanctioned amount', chart: 'final_vs_sanction', fields: ['share_pct'], names: ['Share of works'], fmt: 'pct', flag: 'flag' }],
    missing: 'Final cost against the contract price, and variations. This compares with the sanction.' },

  { id: 'payment', q: 'When do contractors get paid?', status: 'yes',
    big: () => [n('median_wait_days') + ' days', 'from bill to payment, median'],
    say: () => `Across <b>${n('bills')}</b> road bills, <b>${n('wait_over_6m_pct')}%</b> waited more than six months and <b>${n('wait_over_1y_pct')}%</b> more than a year. ₹<b>${n('paid_after_1y_cr')}</b> cr was paid more than a year after the bill.`,
    charts: [{ title: 'Wait from bill to payment', chart: 'wait_dist', fields: ['share_pct'], names: ['Share of bills'], fmt: 'pct' }],
    note: 'The bill date is the SBR date and the payment date is the RTGS date. The records cannot split the wait into certification and payment processing.' },

  { id: 'unpaid', q: 'What remains unpaid after completion?', status: 'no',
    big: () => [n('dlp_first_after_pct') + '%', 'of works were first paid after the defect liability period ended'],
    say: () => `The payments file holds paid bills only, so unpaid dues cannot be counted. This figure covers <b>${n('dlp_works')}</b> works with defect liability dates.`,
    charts: [{ title: 'When the first payment came', chart: 'dlp_first_pay', fields: ['share_pct'], names: ['Share of works'], fmt: 'pct', last: true }],
    missing: 'Certified bills still unpaid, their age, and retention released after the defect liability period. These need BBMP\'s pending-bill list.' }
];

const fmtV = (kind, v) => kind === 'pct' ? `${(+v).toFixed(1)}%` : IN.format(v);

// Horizontal bars on one scale per chart. One series is ink; a second is a
// pale grey. A flagged row (a bad outcome) stays ink and the rest go pale.
function barsHTML(c) {
  const rows = B.filter(r => r.chart === c.chart).sort((a, b) => a.ord - b.ord);
  const max = Math.max(1, ...rows.flatMap(r => c.fields.map(f => +r[f] || 0)));
  const key = c.fields.length > 1 ? '<div class="key">' + c.names.map((m, i) =>
    `<span><i class="c${i}"></i>${esc(m)}</span>`).join('') + '</div>' : '';
  return `<div class="chart"><h3>${esc(c.title)}</h3>${key}<div class="bars">` + rows.map((r, ri) =>
    `<div class="bar-row"><div class="bar-lab">${esc(r.label)}</div><div class="bar-set">` +
    c.fields.map((f, fi) => {
      const v = +r[f] || 0;
      let cls = 'c' + fi;
      if (c.flag) cls = +r[c.flag] === 1 ? 'c-flag' : 'c-quiet';
      if (c.last) cls = ri === rows.length - 1 ? 'c-flag' : 'c-quiet';
      return `<div class="bar-line"><div class="bar ${cls}" style="width:calc((100% - 4.5rem) * ${v / max})"></div>`
        + `<span class="bar-v">${fmtV(c.fmt, v)}</span></div>`;
    }).join('') + '</div></div>').join('') + '</div></div>';
}

function cardHTML(c, i) {
  const [cls, word] = STATUS[c.status];
  const [big, unit] = c.big();
  return `<li class="card" id="${c.id}">
    <div class="card-head"><h2 class="card-q"><span class="n">${i + 1}</span>${esc(c.q)}</h2>
      <i class="pill ${cls}">${word}</i></div>
    <div class="card-big"><b>${esc(big)}</b><span>${esc(unit)}</span></div>
    <p class="card-say">${c.say()}</p>
    <button class="card-more" type="button" aria-expanded="false" aria-controls="${c.id}-d">Show the detail</button>
    <div class="card-detail" id="${c.id}-d" hidden>
      <div class="charts">${c.charts.map(barsHTML).join('')}</div>
      ${c.note ? `<p class="note">${esc(c.note)}</p>` : ''}
      ${c.missing ? `<p class="missing"><b>Not in the records yet:</b> ${esc(c.missing)}</p>` : ''}
    </div></li>`;
}

// The last card is not a question: it says how far the records reach, per
// job year, so a reader can judge every answer above.
function coverHTML() {
  const rows = B.filter(r => r.chart === 'coverage').sort((a, b) => a.ord - b.ord);
  return `<li class="card open" id="coverage">
    <h2 class="card-q">What the records cover, by job year</h2>
    <p class="card-say">Answers about delivery lean on FY 2022-23, because later jobs have few documents uploaded or read. <b>${n('ward_only_works')}</b> paid road works with no Road History appear on the map at ward level only.</p>
    <div class="table-wrap"><table class="cover">
      <thead><tr><th>Job year</th><th>Road jobs paid</th><th>Paid, ₹ cr</th><th>Work order read</th><th>On the map</th><th>Ward only</th></tr></thead>
      <tbody>${rows.map(r => `<tr><td>${esc(r.label)}</td>` + ['road_jobs', 'paid_cr', 'work_order', 'on_map', 'ward_only']
        .map(k => `<td>${IN.format(r[k])}</td>`).join('') + '</tr>').join('')}</tbody>
    </table></div></li>`;
}

function render() {
  $('globeWorks').textContent = n('map_works');
  $('globeRoads').textContent = n('map_roads');
  $('cards').innerHTML = CARDS.map(cardHTML).join('') + coverHTML();
  $('cards').querySelectorAll('.card-more').forEach(btn => btn.onclick = () => {
    const card = btn.closest('.card'), d = $(btn.getAttribute('aria-controls'));
    const open = d.hidden;
    d.hidden = !open;
    card.classList.toggle('open', open);
    btn.setAttribute('aria-expanded', open);
    btn.textContent = open ? 'Hide the detail' : 'Show the detail';
    if (open) card.scrollIntoView({ block: 'nearest', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  });
  // A link to one question (discover.html#payment) opens it.
  const hit = location.hash && document.getElementById(location.hash.slice(1));
  if (hit && hit.querySelector('.card-more')) hit.querySelector('.card-more').click();
}

// Search hands the words to the map, which lists the matching roads.
$('find').addEventListener('submit', e => {
  e.preventDefault();
  const q = $('findQ').value.trim();
  location.href = 'index.html' + (q ? '?q=' + encodeURIComponent(q) : '');
});

fetch('data/insights.json').then(r => r.json()).then(d => {
  F = d.facts; B = d.breakdowns;
  $('generated').textContent = 'Figures built ' + d.generated + '.';
  render();
}).catch(e => {
  $('cards').innerHTML = '<li class="card"><p class="card-say"><b>Could not load the figures.</b> '
    + esc(e.message) + ' Reload the page to try again.</p></li>';
});
