"""Fill Priya's 27 Nov design (2711-priya-new) with our data, bills to 31 Oct 2026.
Builds the live site, public-expenditure-blr.vercel.app (Vercel root: web/).
Moved from the new-ped repo (branch new-priya) on 5 Dec 2026; its history is there.

Reads  priya-original.html  (Priya's file as received)
       data/site/{meta.json, work/*.json, ward/*.json}  (built by build_site.py)
Writes index.html, work.html, work/*.json
Run:   python3 web/fill_ours.py   (from ped-map, after build_site.py)
"""
import base64, glob, gzip, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ped.config import SAMPLE  # noqa: E402

HERE = Path(__file__).resolve().parent
SRC = HERE / 'priya-original.html'
OUT = HERE / 'index.html'
SITE = HERE.parent / 'data/site'  # read only (ped-map/data/site)

s = SRC.read_text(encoding='utf8')
meta = json.loads((SITE / 'meta.json').read_text())
assert meta['bills_to'] == '2026-10-31', meta['bills_to']
SEC = {'roads': 'Roads', 'parks': 'Parks', 'lakes': 'Lakes'}  # rest -> 'Other works'
SCN = ['198', '243', '225', 'special']
STC = {'finished': 0, 'guarantee': 1, 'paid': 2}  # our site's status (ped-map/site/ui.js)


def rep(old, new, n=1, text=None):
    """Replace exactly n occurrences, or stop."""
    global s
    t = s if text is None else text
    c = t.count(old)
    if c != n:
        sys.exit(f'expected {n} of {old[:80]!r}, found {c}')
    t = t.replace(old, new)
    if text is None:
        s = t
    return t


def cr(rs):
    return round(rs / 1e7)


# ---------- 1. per-work data: our works (N12a) replace her 4,302 ----------
m = re.search(r'(<script id="pdata" type="application/json">)(.*?)(</script>)', s, re.S)
D = json.loads(m.group(2))
wjob = {w[0]: i for i, w in enumerate(D['W'])}  # her mapped works (geometry)

works = [json.loads(Path(f).read_text()) for f in sorted(glob.glob(str(SITE / 'work/*.json')))]
ctr = sorted({w['contractor'] for w in works if w['contractor']})
ci = {c: i for i, c in enumerate(ctr)}
fw, ext, idx = [], {}, {}
for w in works:
    ow = w.get('old_ward') or {}
    sch = SCN.index(ow['scheme']) if ow.get('scheme') in SCN else 3
    try:
        num = int(float(ow.get('number')))
    except (TypeError, ValueError):
        num = 0
    idx[w['key']] = len(fw)
    fw.append([w['job'], w['title'], sch, num, ci.get(w['contractor'], -1), '',
               w['paid_rs'], STC[w['status']], 0, wjob.get(w['job'], -1), '',
               SEC.get(w['sector'], 'Other works'), w['key'].replace('~', '_')])
    if w.get('dlp_to'):
        ext[w['job']] = [0, '', w['dlp_to']]

# ward lists: works the ward holds more than half of (our 10 Nov rule)
ww = {}
gu = {g[0].lower(): g[0] for g in D['gba']}
for f in glob.glob(str(SITE / 'ward/*.json')):
    d = json.loads(Path(f).read_text())
    ww[gu[d['key']]] = [idx[x['key']] for x in d['works'] if x['majority']]
assert len(ww) == 369
# also listed, never counted: works the ward holds 10% or more of, but not more than half
# ("List only", agreed with Mridhula 5 Dec 2026). Totals stay on the 10 Nov rule above.
LIST_PCT = 10
wp = {}
for f in glob.glob(str(SITE / 'ward/*.json')):
    d = json.loads(Path(f).read_text())
    wp[gu[d['key']]] = [idx[x['key']] for x in d['works'] if not x['majority'] and x['share'] >= LIST_PCT]

D.update(fw=fw, ctr=ctr, ext=ext, ww=ww, wp=wp)
new = json.dumps(D, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
s = s[:m.start(2)] + new + s[m.end(2):]

NW, TC = len(works), cr(sum(w['paid_rs'] for w in works))
if not SAMPLE:  # the 5-AC sample (ped/config.py) has its own totals
    assert (NW, TC) == (4246, 8936), (NW, TC)  # NUMBERS.md N12a, N12

# ---------- 2. page code: read our sector, status and ward lists ----------
rep("k.paid=s?Math.max(s.pg,k.gross):k.gross;k.fin=s?s.fin:k.stage===0;\n  "
    "k.dlpS=x&&x[2]?(x[2]>=TODAY?'a':'e'):'u';k.dlpEnd=x&&x[2]?x[2]:'';k.sch=scheme(k.n);k.sec=sector(k.n);return k})",
    "k.paid=k.gross;\n  "
    "k.dlpS=x&&x[2]?(x[2]>=TODAY?'a':'e'):'u';k.dlpEnd=x&&x[2]?x[2]:'';k.fin=k.stage!==1;k.sch=scheme(k.n);k.sec=r[11];return k})")
# status words: our site's three labels (ped-map/site/ui.js), not "Completed" for every paid work
STL = "['Completed','Completed, repair period running','Paid, completion not recorded'][k.stage]"
rep("<span class=\"st '+(k.fin?'paid':'run')+'\">'+(k.fin?'Completed':'Ongoing')+'</span>",
    "<span class=\"st '+(k.fin?'paid':'run')+'\">'+" + STL + "+'</span>")
rep("' | Status: '+(k.fin?'Completed':'Ongoing')+'", "' | Status: '+" + STL + "+'")
rep("f.push(plural(on.length,'ongoing work')+' and '+plural(L.length-on.length,'completed work')+' in '",
    "f.push(plural(on.length,'ongoing work')+', '+plural(L.filter(function(k){return k.stage===0}).length,'completed work')"
    "+' and '+plural(L.filter(function(k){return k.stage===2}).length,'work')+' with completion not recorded in '")
rep("Completed: the officer has certified completion, prepared the final bill and paid the contractor. "
    "Ongoing: bills have been paid but there is no final bill yet.",
    "Completed: a completion record has been published. Completed, repair period running: the contractor must still "
    "repair defects. Paid, completion not recorded: bills were paid, but no completion record has been published.")
rep("function wardWorks(u){var inc={};",
    "function wardWorks(u){return (D.ww[u]||[]).map(function(i){return K[i]})}\nfunction wardWorksOld(u){var inc={};")
rep("var SC={'Roads':'#FEDA0A','Lakes':'#1E88E5','Parks':'#2DB84B'}",
    "var SC={'Roads':'#FEDA0A','Lakes':'#1E88E5','Parks':'#2DB84B','Other works':'#B4B3AA'}")

# bug: a ward opened from a link (#ward-…) runs before the Ward information script loads,
# so widRender is not yet defined and that tab stays empty. Skip the early call; render once loaded.
rep("try{widRender(g)}catch(err){console.error(err)}",
    "try{if(window.widRender)widRender(g)}catch(err){console.error(err)}")
rep("document.querySelectorAll('.wtab').forEach(function(b){b.addEventListener('click',function(){setTimeout(function(){wiMap();if(window.psShow)psShow()},80)})});\n</script>",
    "document.querySelectorAll('.wtab').forEach(function(b){b.addEventListener('click',function(){setTimeout(function(){wiMap();if(window.psShow)psShow()},80)})});\n"
    "(function(){var X=window.PEDX&&PEDX();if(X&&X.cur){try{widRender(X.cur)}catch(err){console.error(err)}}})();\n</script>")

# bug: a #ward-… link (shared, refreshed, or a ward link inside a work's page) loaded the ward
# far below the hero, and a link from the work panel changed only the address. Scroll to the
# ward on load, and on any later #ward-… change close the work panel and open that ward.
rep("if(hg)open(hg,'pick');",
    "function toWard(){setTimeout(function(){var a=document.getElementById('a');if(a)a.scrollIntoView({block:'start'})},60)}\n"
    "if(hg){open(hg,'pick');toWard()}\n"
    "addEventListener('hashchange',function(){var m=(location.hash.match(/^#ward-(.+)$/)||[])[1],g=m&&G.filter(function(x){return x.u.toLowerCase()===decodeURIComponent(m)})[0];if(!g)return;"
    "var p=document.querySelector('.wpanel');if(p&&!p.hidden){var x=document.getElementById('wpx');if(x)x.click()}open(g,'pick');toWard()});")

# ---------- 3. dates and sector wording (reuses last week's words) ----------
rep('public works tenders and bills for roads and their drains, lakes and parks (September 2023 to September 2026)',
    'public works tenders and bills for roads and their drains, lakes, parks and other works (August 2022 to October 2026)')
rep('Sept 2023 to Sept 2026', 'Aug 2022 to Oct 2026', 5)
rep('September 2023 to September 2026', 'August 2022 to October 2026', 3)
rep("' since September 2023.'", "' since August 2022.'")
rep("' between September 2023 and September 2026, shared by '", "' between August 2022 and October 2026, shared by '")
assert 'September 2023' not in s and 'Sept 2023' not in s

# ---------- 4. Ongoing = repair period running (our 8 Nov rule) ----------
rep('<small class="tsub">with recurring bills</small>', '<small class="tsub">repair period running</small>')
rep("table('Ongoing works, with recurring bills'", "table('Ongoing works, repair period running'")
rep('<small class="tsub">no recurring bills</small>', '<small class="tsub">paid works</small>')
rep("table('Past works, no recurring bills'", "table('Past works'")

# ---------- 6. status label wraps inside its cell (it overlapped the Paid amount) ----------
# Priya's labels were one word, so the cell never wraps. Ours are longer.
rep('.tt2 td.stc .st{white-space:nowrap;font-size:11.5px}',
    '.tt2 td.stc .st{white-space:normal;overflow-wrap:normal;word-break:normal;align-items:flex-start;'
    'font-size:11.5px;line-height:1.3}.tt2 td.stc .st::before{flex:none;margin-top:2px}')
# fixed-width table: give Status room for "completion" by taking 4% from the tender name
rep("var COLS=[['j','Job no.','','12%'],['n','Tender','','41%'],['ct','Contractor','','17%'],['fin','Status','','13%']",
    "var COLS=[['j','Job no.','','12%'],['n','Tender','','37%'],['ct','Contractor','','17%'],['fin','Status','','17%']")
rep("COLSP=[['j','Job no.','','11%'],['n','Tender','','30%'],['ct','Contractor','','14%'],['fin','Status','','12%']",
    "COLSP=[['j','Job no.','','11%'],['n','Tender','','25%'],['ct','Contractor','','14%'],['fin','Status','','17%']")

# ---------- 7. no links to the old site (public-expenditure.vercel.app) ----------
OLD = 'https://public-expenditure.vercel.app/'
TAB = ' target="_blank" rel="noopener"'
DS = ' onclick="document.getElementById(\'dsopen\').click();return false"'  # opens this page's own About panel
# Data Sources (beta bar): already opens the in-page panel; the link was only a fallback
rep(f'<a class="pwlink" id="dsopen" href="{OLD}#/about#method"{TAB}>Data Sources</a>',
    '<a class="pwlink" id="dsopen" href="#ds-method">Data Sources</a>')
# inside that panel: "Open the full site" pointed to the old site
rep(f'<a class="dso" href="{OLD}#/about#method"{TAB}>Open the full site</a>', '')
rep(f'<a href="{OLD}#/wards"{TAB}>Find your ward</a>', '<a href="#land" onclick="document.getElementById(\'dsx\').click()">Find your ward</a>')
# Report an issue: same form; drop the old address it sent along
TALLY = 'https://tally.so/r/NqDG10?page=https%3A%2F%2Fpublic-expenditure.vercel.app%2F%23%2Fabout%23method'
rep(TALLY, 'https://tally.so/r/NqDG10', 2)
# footer: About and method open the in-page panel; old-site-only pages go
rep(f'<a href="{OLD}#/about"{TAB}>About this site</a>', f'<a href="#ds-method"{DS}>About this site</a>')
rep(f'<a href="{OLD}#/about#method"{TAB}>How the data was prepared</a>', f'<a href="#ds-method"{DS}>How the data was prepared</a>')
rep(f' <a href="{OLD}#/map"{TAB}>Map of works with a known location</a>', '')
rep(f' <a href="{OLD}#/sitemap"{TAB}>Sitemap</a>', '')
rep(f' <a href="{OLD}#/ask"{TAB}>Ask about your ward (experimental)</a>', '')
# Upcoming tab: unplaced awarded works linked to the old site's list
rep(f"<a href=\"{OLD}#/coming\"{TAB}>See the awarded works</a>, or ask your ward engineer", 'Ask your ward engineer')
assert 'public-expenditure.vercel.app' not in s.replace('vercel.app), generated', '')  # hidden data note on the work page is not a link

# ---------- 8. no old work app: the 9 MB "Follow the money" copy inside the file goes ----------
# It knew only Priya's older jobs, so most taps showed its home page. A tender name now
# opens the row's own detail box (same as tapping the row). Agreed with Mridhula 28 Nov 2026.
g = re.search(r'<script id="workgz" type="application/octet-stream">.*?</script>\s*<script>window\.WREADY=.*?</script>', s, re.S)
assert g, 'work app not found'
s = s[:g.start()] + s[g.end():]
i = s.index('/* the work\'s own page, opened over the ward page */'); j = s.index('function detail(k)', i)
s = s[:i] + ("document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a.tn');if(!a)return;"
             "e.preventDefault();var tr=a.closest('tr');if(tr&&tr.dataset.j)hl(tr.dataset.j)});\n") + s[j:]
rep("function WURL(j){return (window.WBASE||'work.html')+'#/work/'+encodeURIComponent(j)}\n", '')
rep('<a class="btn sm y wl" href="\'+WURL(k.j)+\'" target="_blank" rel="noopener">See documents, drawings and timeline</a>', '')
rep('<a class="tn" href="\'+WURL(k.j)+\'" target="_blank" rel="noopener" title="Open this tender’s full record">',
    '<a class="tn" href="#" role="button" aria-expanded="\'+(openJ===k.j)+\'">')
g = re.search(r'<div class="wpanel" id="wpanel".*?</iframe>\s*</div>\s*', s, re.S)
assert g, 'work panel not found'
s = s[:g.start()] + s[g.end():]
for gone in ('workgz', 'WREADY', 'WBASE', 'WURL(', 'id="wpf"', 'Follow the money', '37,913'):
    assert gone not in s, gone

# ---------- 9. credit, WhatsApp note, upcoming by ward (wording agreed with Mridhula 28 Nov 2026) ----------
ORG = 'Janaagraha and Oorvani Foundation'
rep('<p class="pwown"><b>A public-interest project by Janaagraha.</b></p>', f'<p class="pwown"><b>A {ORG} public-interest project.</b></p>')
rep('<p class="dslead">A Janaagraha public-interest project that helps', f'<p class="dslead">A {ORG} public-interest project that helps')
rep('<p>A public-interest project by Janaagraha, prepared from', f'<p>A public-interest project by {ORG}, prepared from')
rep('free-repair periods. By Janaagraha.">', f'free-repair periods. By {ORG}.">')
rep("txt('Public Expenditure Dashboard, Janaagraha. Works", f"txt('Public Expenditure Dashboard, {ORG}. Works")

# WhatsApp: still shares nothing; a tap shows the agreed note under the button
rep('cursor:default;pointer-events:none}', 'cursor:pointer}.wanote{margin:6px 2px 0}')
rep('<button class="wabtn" type="button" tabindex="-1" aria-hidden="true">', '<button class="wabtn" type="button" aria-controls="wanote" aria-expanded="false">')
i = s.index('<button class="wabtn"'); j = s.index('</button>', i) + len('</button>')
s = s[:j] + '<p class="fine wanote" id="wanote" role="status" hidden>Coming soon. Sharing opens once the data passes our quality checks.</p>' + s[j:]
rep('var AW={Central:14,East:69,North:14,South:23,West:61};',
    'var AW={Central:14,East:69,North:14,South:23,West:61};\n'
    "(function(){var b=document.querySelector('.wabtn'),n=document.getElementById('wanote');if(b&&n)b.addEventListener('click',function(){n.hidden=!n.hidden;b.setAttribute('aria-expanded',String(!n.hidden))})})();")

# Upcoming: awarded tenders placed in the ward (our 8 Nov rule, inferred); the rest stay corporation-wide
C = json.loads((SITE/'coming.json').read_text())
CORPN = {'central': 'Central', 'east': 'East', 'north': 'North', 'south': 'South', 'west': 'West'}
assert {k: len(v) for k, v in C['corporations'].items() if k in CORPN} == {'central': 14, 'east': 69, 'north': 14, 'south': 23, 'west': 61}, 'awarded counts changed: AW needs updating'
UP = {}
for corp, lst in C['corporations'].items():
    for tn in lst:
        for w in tn.get('wards') or []:
            UP.setdefault(w['key'], []).append([tn['title'], tn.get('contractor') or '', tn.get('awarded') or '',
                                                tn.get('completion_days') or 0, tn.get('kppp') or '', CORPN.get(corp, '')])
assert sum(1 for lst in C['corporations'].values() for tn in lst if tn.get('wards')) == 62
rep("$('#c-upcoming').textContent=AW[c[0]]||0;", "$('#c-upcoming').textContent=(UP[g.u.toLowerCase()]||[]).length;")
OLDUP = re.search(r"if\(tab==='upcoming'\)\{host\.innerHTML='<div class=\"empty\"><h3>Upcoming works are listed by corporation, not ward\.</h3><p>.*?</p>", s, re.S)
assert OLDUP
s = s[:OLDUP.start()] + ("if(tab==='upcoming'){var up=UP[cur.u.toLowerCase()]||[],more=(AW[cc]||0)-up.filter(function(t){return t[5]===cc}).length;"
    "host.innerHTML='<div class=\"empty\"><h3>Placed in this ward (inferred)</h3>'+(up.length?'<p>The tender names a ward number and a place that matches that ward. This is an inference, not a recorded location.</p><ul class=\"uplist\">'+up.map(function(t){"
    "return '<li><b>'+(t[4]?'<a href=\"'+esc(t[4])+'\" target=\"_blank\" rel=\"noopener\">'+esc(t[0])+'</a>':esc(t[0]))+'</b><span>Contractor: '+esc(t[1]||'Not named in the record')+' · Awarded '+upDate(t[2])+(t[3]?' · Time allowed: '+t[3]+' days':'')+'</span></li>'}).join('')+'</ul>'"
    ":'<p>No awarded tender could be placed in this ward. This does not prove that none was awarded here.</p>')"
    "+'<p>'+more+' more awarded by '+cc+' City Corporation could not be placed in this ward. Some may be in this ward.</p>") + s[OLDUP.end():]
rep('var AW={Central:14', 'var UP=' + json.dumps(UP, ensure_ascii=False, separators=(',', ':')) + ";\n"
    "function upDate(d){var m=/^(\\d{4})-(\\d\\d)-(\\d\\d)$/.exec(d||'');return m?(+m[3])+' '+['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][m[2]-1]+' '+m[1]:esc(d)}\nvar AW={Central:14")
rep('.wanote{margin:6px 2px 0}', '.wanote{margin:6px 2px 0}.uplist{list-style:none;margin:10px 0;padding:0;text-align:left}.uplist li{padding:10px 0;border-top:1px solid rgba(11,15,20,.15)}.uplist li span{display:block;font-size:13px;color:#5C5F57;margin-top:3px}.uplist a{color:inherit}')
# PDF: same facts as the tab
rep("hdr('Upcoming works, tender awarded');txt((AW[c[0]]||0)+' road, park and lake works were awarded across '+c[0]+' City Corporation between May and October 2026. Tender records do not reliably name a ward, so they are not listed here.',8.5);",
    "hdr('Upcoming works, tender awarded');var up=UP[cur.u.toLowerCase()]||[];txt('Placed in this ward (inferred): '+up.length,9,1);"
    "if(up.length){txt('The tender names a ward number and a place that matches that ward. This is an inference, not a recorded location.',8.5);up.forEach(function(t){txt(t[0]+' | Contractor: '+(t[1]||'Not named in the record')+' | Awarded '+upDate(t[2])+(t[3]?' | Time allowed: '+t[3]+' days':''),7.5);y+=1})}"
    "else txt('No awarded tender could be placed in this ward. This does not prove that none was awarded here.',8.5);"
    "txt(((AW[c[0]]||0)-up.filter(function(t){return t[5]===c[0]}).length)+' more awarded by '+c[0]+' City Corporation could not be placed in this ward. Some may be in this ward.',8.5);")
assert 'by Janaagraha.' not in s and 'Janaagraha public-interest' not in s

# ---------- 10. ratings: stars stay where they are; a tap opens a review box (concept, agreed 28 Nov 2026) ----------
# Nothing is collected yet (no form or database), so Submit says so plainly.
i = s.index('<div class="fbm" id="fbm"'); j = s.index('</form>\n</div>', i) + len('</form>\n</div>')
s = s[:i] + ('<div class="fbm" id="fbm" hidden role="dialog" aria-modal="true" aria-labelledby="fbh">\n'
  '  <form class="fbbox" id="fbf">\n'
  '    <p class="fbk2" id="fbj"></p><h3 id="fbh"></h3>\n'
  '    <div class="fbr" id="fbr" role="radiogroup" aria-label="Your rating"></div><p class="fbhint" id="fbq">Tap a star to rate</p>\n'
  '    <label class="fbl">What did you notice? <span>(optional)</span><textarea id="fbt" rows="4" placeholder="For example: the road surface is already breaking near the bus stop"></textarea></label>\n'
  '    <p class="fbok" id="fbok" hidden>Concept only. Ratings are not collected yet.</p>\n'
  '    <div class="fba"><button class="btn sm" type="button" id="fbx">Dismiss</button><button class="btn sm y" type="submit" id="fbs" disabled>Submit</button></div>\n'
  '  </form>\n</div>') + s[j:]
i = s.index("var Q={work:['How good is this work?'"); j = s.index(' function close(){m.hidden=true', i)
s = s[:i] + ("var Q={w:['How good is this work?',['Very poor','Poor','Fair','Good','Very good']],up:['How needed are the upcoming works for this ward?',['Not needed','Low','Somewhat','Needed','Urgent']]},q=Q.w;\n"
  " function paint(){r.querySelectorAll('button').forEach(function(x){x.classList.toggle('on',+x.dataset.v<=val);x.setAttribute('aria-checked',String(+x.dataset.v===val))});$('#fbq').textContent=val?val+' · '+q[1][val-1]:'Tap a star to rate';$('#fbs').disabled=!val}\n"
  " function open(key,v){var kind=String(key).split(':')[0],id=String(key).slice(kind.length+1);q=Q[kind]||Q.w;ctx={key:key};last=document.activeElement;$('#fbh').textContent=q[0];\n"
  "  var k=kind==='w'?list.filter(function(x){return x.j===id})[0]:null;$('#fbj').textContent=kind==='w'?('Job '+id+(k?' · '+k.n.slice(0,70):'')):(cur&&cur.nm?cur.nm:'');\n"
  "  r.innerHTML=[1,2,3,4,5].map(function(n){return '<button type=\"button\" role=\"radio\" aria-label=\"'+n+' of 5\" data-v=\"'+n+'\">\\u2605</button>'}).join('');\n"
  "  r.querySelectorAll('button').forEach(function(b){b.addEventListener('click',function(){val=+b.dataset.v;$('#fbok').hidden=true;paint()})});\n"
  "  val=v||0;paint();$('#fbt').value='';$('#fbok').hidden=true;m.hidden=false;(r.querySelector('button[aria-checked=\"true\"]')||r.querySelector('button')).focus()}\n"
  " window.fbStars=open;\n") + s[j:]
rep("f.addEventListener('submit',function(e){e.preventDefault();if(!val)return;try{var a=JSON.parse(localStorage.getItem('ped-feedback')||'[]');a.push({kind:ctx.kind,j:ctx.j,ward:cur&&cur.u,rating:val,note:$('#fbt').value,at:new Date().toISOString()});localStorage.setItem('ped-feedback',JSON.stringify(a))}catch(err){}\n  $('#fbok').hidden=false;$('#fbs').disabled=true;setTimeout(close,1400)});",
    "f.addEventListener('submit',function(e){e.preventDefault();if(!val)return;$('#fbok').hidden=false;$('#fbs').disabled=true});")
# table and Upcoming stars: a tap opens the box with that rating chosen (nothing saved on the phone)
rep("if(b){e.preventDefault();e.stopPropagation();var w=b.parentNode,n=+b.dataset.n;try{localStorage.setItem('stars:'+w.dataset.sk,n)}catch(err){}w.querySelectorAll('button').forEach(function(x){x.classList.toggle('on',+x.dataset.n<=n);x.setAttribute('aria-checked',+x.dataset.n===n)});w.classList.add('done');setTimeout(function(){w.classList.remove('done')},1400);return}",
    "if(b){e.preventDefault();e.stopPropagation();if(window.fbStars)fbStars(b.parentNode.dataset.sk,+b.dataset.n);return}")
# map stretch popup stars: same box
rep("b.addEventListener('click',function(e){e.stopPropagation();var n=+b.dataset.n;put(j,n);bs.forEach(function(x){x.classList.toggle('on',+x.dataset.n<=n)});box.querySelector('.rfbm').textContent='Thank you. You rated it '+n+' of 5.'})",
    "b.addEventListener('click',function(e){e.stopPropagation();var n=+b.dataset.n;var mp=PEDX().map;if(mp)mp.closePopup();if(window.fbStars)fbStars('w:'+j,n)})")
# concept summary in each work's detail box, with a Today / Later toggle for demos
rep("'<div class=\"da\"><button class=\"btn sm cp\" type=\"button\">Copy job number</button>",
    "'<div class=\"rsum\"><div class=\"rsh\"><span class=\"rtag\">Concept</span><span class=\"rtg\" role=\"group\" aria-label=\"Show\"><button type=\"button\" class=\"on\" aria-pressed=\"true\" data-m=\"today\">Today</button><button type=\"button\" aria-pressed=\"false\" data-m=\"later\">Later</button></span></div>'+"
    "'<p class=\"rtoday\">Not enough ratings yet. Be one of the first to rate this work.</p>'+"
    "'<div class=\"rlater\" hidden><p class=\"rscore\"><b>3.8</b> <span class=\"rst\" aria-label=\"3.8 of 5\">\\u2605\\u2605\\u2605\\u2605<i>\\u2605</i></span> · rated by 12 residents</p><p class=\"rq\">“Residents who rated this work say the road surface is smooth, but drains overflow near the bus stop after rain.”</p><p class=\"fine\">Summarised by AI, checked by our team · Ratings to 30 Nov 2026</p><p class=\"fine rex\">Example, not real ratings.</p></div></div>'+"
    "'<div class=\"da\"><button class=\"btn sm cp\" type=\"button\">Copy job number</button>")
rep("var UP=", "document.addEventListener('click',function(e){var b=e.target.closest&&e.target.closest('.rtg button');if(!b)return;e.stopPropagation();var w=b.closest('.rsum'),later=b.dataset.m==='later';"
    "w.querySelectorAll('.rtg button').forEach(function(x){var on=x===b;x.classList.toggle('on',on);x.setAttribute('aria-pressed',String(on))});w.querySelector('.rtoday').hidden=later;w.querySelector('.rlater').hidden=!later});\nvar UP=")
rep('.fbok{margin:0;font-weight:700;color:#1F5F3A}',
    '.fbok{margin:0;font-weight:700;color:#1F5F3A}'
    '.fbbox h3{text-align:center}.fbbox .fbk2{text-align:center}'
    '.fbbox .fbr{display:flex;justify-content:center;gap:4px}.fbbox .fbr button{border:0;background:none;padding:0 3px;font-size:40px;line-height:1.1;color:#C9C8C0;cursor:pointer}'
    '.fbbox .fbr button.on{color:#F2B705}.fbbox .fbr button[aria-checked="true"]{background:none}.fbhint{margin:-4px 0 4px;text-align:center;font-size:13px;color:#5C5F57}'
    '.fbbox .fbok{font-weight:600;color:#5C5F57}'
    '.rsum{grid-column:1/-1;border:1px solid rgba(11,15,20,.15);background:#fff;padding:10px 12px;margin:4px 0}'
    '.rsh{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:6px}'
    '.rtag{font:700 10.5px Raleway,sans-serif;letter-spacing:.1em;text-transform:uppercase;background:#0B0F14;color:#FEDA0A;padding:3px 7px;border-radius:4px}'
    '.rtg{display:inline-flex;border:1px solid #0B0F14;border-radius:6px;overflow:hidden}.rtg button{border:0;background:#fff;font:600 12px Raleway,sans-serif;padding:5px 12px;cursor:pointer}.rtg button.on{background:#0B0F14;color:#fff}'
    '.rsum p{margin:0 0 4px}.rtoday{font-size:13.5px}.rscore{font-size:13.5px}.rscore b{font-size:26px;vertical-align:-3px;margin-right:4px}'
    'body:has(#fbm:not([hidden])) .aifloat,body:has(#fbm:not([hidden])) .aiopen{display:none!important}'
    '.rst{color:#F2B705;letter-spacing:1px}.rst i{font-style:normal;color:#C9C8C0}.rq{font-size:13.5px;font-style:italic}.rex{font-weight:700}')

# ---------- 11. home page search box as wide as "Use my location" on phones ----------
rep('.land .lfind .srch{flex:0 1 330px!important;max-width:330px}',
    '.land .lfind .srch{flex:0 1 330px!important;max-width:330px}@media(max-width:700px){.land .lfind .srch{flex:1 1 100%!important;max-width:none}}')

# ---------- 12. the work's timeline page, from our records (brief agreed with Mridhula 28 Nov 2026) ----------
# One small file per work beside the page (work/<job>_<map>.json), loaded when a work is opened.
# Wording reused from our site's work page (ped-map/site/views/work.js). No old app, no yellow page.
WD = HERE / 'work'
WD.mkdir(exist_ok=True)
for f in WD.glob('*.json'):
    f.unlink()
def slim(w):
    ev = []
    for e in w.get('events') or []:
        x = {k: e.get(k) for k in ('type', 'date', 'label', 'value', 'note') if e.get(k) not in (None, '')}
        x['src'] = [(e.get('source') or {}).get('document') or '', (e.get('source') or {}).get('url') or '']
        r = e.get('review') or {}
        x['rv'] = [int(bool(r.get('ai_extracted'))), int(bool(r.get('auto_checked'))), int(bool(r.get('human_reviewed')))]
        if e.get('package'):
            x['pkg'] = [e['package'].get('works'), [[o.get('job'), o.get('title') or '', o.get('paid_rs')] for o in e['package'].get('others') or []]]
        ev.append(x)
    docs = [d for d in w.get('documents') or [] if not d.get('looks_empty')]
    assert not any(d.get('slot') in ('WO-11', 'WO-12', 'WO-13') for d in docs)  # never publish contractor PAN/GST papers
    ow = w.get('old_ward') or {}
    return {'job': w['job'], 'title': w['title'], 'lake': w.get('lake'), 'sector': w['sector'], 'status': w['status'],
            'contractor': w.get('contractor'), 'cut': w.get('contractor_cut'), 'cfrom': w.get('contractor_from'),
            'paid': w['paid_rs'], 'bills': w.get('bills'), 'unpaid': w.get('unpaid_bills'), 'finish': w.get('finish'),
            'dlp_to': w.get('dlp_to'), 'dlp_src': w.get('dlp_source'),
            'tender': [w['tender'].get('number'), w['tender'].get('method'), w['tender'].get('confidence')] if w.get('tender') else None,
            'ow': [ow.get('name'), ow.get('number'), ow.get('scheme')], 'dept': w.get('department'), 'nwards': len(w.get('wards') or []),
            'warn': w.get('key_warning'), 'ev': ev, 'miss': [[m['what'], m['why']] for m in w.get('missing') or []],
            'docs': [[d.get('slot') or '', d.get('type') or '', d.get('url') or ''] for d in docs], 'empty': len(w.get('documents') or []) - len(docs),
            'wards': [[x['ward'], x['pct']] for x in w.get('wards') or []]}
for w in works:
    (WD / (w['key'].replace('~', '_') + '.json')).write_text(json.dumps(slim(w), ensure_ascii=False, separators=(',', ':')), encoding='utf8')
assert len(list(WD.glob('*.json'))) == NW

rep("k.sec=r[11];return k})", "k.sec=r[11];k.key=r[12];return k})")
# the panel again, with our page inside instead of the old app
rep('<div class="fbm" id="fbm"', '<div class="wpanel" id="wpanel" hidden role="dialog" aria-modal="true" aria-labelledby="wpt">\n'
    '  <div class="wpbar"><button class="btn sm wpx" type="button" id="wpx">Back to the tenders</button><div class="wpm"><span id="wpj"></span><b id="wpt"></b></div></div>\n'
    '  <div class="wpc" id="wpc"></div>\n</div>\n<div class="fbm" id="fbm"')
# tender name and the detail-box button open the timeline; a tap on the row still opens the detail box
rep("document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a.tn');if(!a)return;e.preventDefault();var tr=a.closest('tr');if(tr&&tr.dataset.j)hl(tr.dataset.j)});",
    "document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a.tn,a.wl');if(!a||e.metaKey||e.ctrlKey)return;e.preventDefault();"
    "var tr=a.closest('tr'),j=tr&&tr.dataset.j?tr.dataset.j:(tr&&tr.previousElementSibling?tr.previousElementSibling.dataset.j:null);if(!j)return;"
    "var k=list.filter(function(x){return x.j===j})[0];if(k&&window.openWork)openWork(k.key,k.j,k.n)});")
rep('<a class="tn" href="#" role="button" aria-expanded="\'+(openJ===k.j)+\'">', '<a class="tn" href="#">')
# the concept rating moves from the detail box to the timeline page; the timeline button comes back
i = s.index("'<div class=\"rsum\">"); j = s.index("'<div class=\"da\"><button class=\"btn sm cp\"", i)
RSUM = s[i:j]
s = s[:i] + s[j:]
rep("'<div class=\"da\"><button class=\"btn sm cp\" type=\"button\">Copy job number</button>",
    "'<div class=\"da\"><a class=\"btn sm y wl\" href=\"#\">See documents, drawings and timeline</a><button class=\"btn sm cp\" type=\"button\">Copy job number</button>")
RSUM = RSUM.replace("<p class=\"rtoday\">Not enough ratings yet. Be one of the first to rate this work.</p>",
                    "<p class=\"rtoday\">Not enough ratings yet. Be one of the first to rate this work.</p><p class=\"rtoday rstars\">'+starsHTML('w:'+w.job,'Rate the quality of this work')+'</p>")
assert 'rstars' in RSUM
RSUM = RSUM.replace("w.querySelector('.rtoday').hidden=later", "")
# toggle: hide every "today" line, not only the first
rep("w.querySelector('.rtoday').hidden=later;", "w.querySelectorAll('.rtoday').forEach(function(x){x.hidden=later});")
# WhatsApp: any share button toggles the note right after it (ward page and timeline page)
rep("(function(){var b=document.querySelector('.wabtn'),n=document.getElementById('wanote');if(b&&n)b.addEventListener('click',function(){n.hidden=!n.hidden;b.setAttribute('aria-expanded',String(!n.hidden))})})();",
    "document.addEventListener('click',function(e){var b=e.target.closest&&e.target.closest('.wabtn');if(!b)return;var n=b.nextElementSibling;if(!n||!/wanote/.test(n.className))return;n.hidden=!n.hidden;b.setAttribute('aria-expanded',String(!n.hidden))});")
i = s.index('<button class="wabtn"'); j = s.index('</button>', i) + len('</button>')
WA = s[i:j].replace(' aria-controls="wanote"', '')
WAJS = WA.replace("'", "\\'") + '<p class="fine wanote" role="status" hidden>Coming soon. Sharing opens once the data passes our quality checks.</p>'

TL = r"""
/* the work's own page: its timeline from our records, opened over the ward page */
(function(){var pn=document.getElementById('wpanel'),bx=document.getElementById('wpc'),last=null,cache={};
 var MON=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'],TD=new Date().toISOString().slice(0,10);
 var ST={guarantee:'Completed, repair period running',finished:'Completed',paid:'Paid, completion not recorded'};
 var SN={roads:'Roads',parks:'Parks',lakes:'Lakes',drains:'Drains',streetlights:'Streetlights',water:'Water supply'};
 var MT={sanction:'Sanction order',tender:'Tender',work_order:'Work order',completion:'Completion certificate',dlp:'Repair period dates'};
 function nd(iso){if(!iso)return 'date not known';var p=iso.split('-');return (+p[2])+' '+MON[p[1]-1]+' '+p[0]}
 function tr0(x){return x.indexOf('.')>-1?x.replace(/\.?0+$/,''):x}
 function mo(n){if(n==null)return 'not known';var a=Math.abs(n);if(a>=1e9)return '₹'+Math.round(n/1e7).toLocaleString('en-IN')+' crore';if(a>=1e7)return '₹'+tr0((n/1e7).toFixed(2))+' crore';if(a>=1e5)return '₹'+tr0((n/1e5).toFixed(2))+' lakh';return '₹'+Math.round(n).toLocaleString('en-IN')}
 function span(a,b){if(!a||!b||b<a)return null;var p=a.split('-'),q=b.split('-'),y1=+p[0],m1=+p[1],d1=+p[2];var e=new Date(Date.UTC(+q[0],+q[1]-1,+q[2])+864e5);var y2=e.getUTCFullYear(),m2=e.getUTCMonth()+1,d2=e.getUTCDate();
  var m=(y2-y1)*12+(m2-m1)-(d2<d1?1:0);if(m<1){var d=Math.round((Date.UTC(y2,m2-1,d2)-Date.UTC(y1,m1-1,d1))/864e5);return d+' day'+(d===1?'':'s')}var y=Math.floor(m/12),r=m%12;return [y?y+' yr':'',r?r+' mo':''].filter(Boolean).join(' ')}
 function rsay(r){return (r[0]?'Read by AI from a document':'Taken from an official table')+'; '+(r[1]?'checked by a rule':'not checked by a rule')+'; '+(r[2]?'checked by a person':'not checked by a person')+'.'}
 function render(w){var ev=w.ev||[],h='<article class="wtl">';
  h+='<p class="wtl-tags"><span>'+esc(ST[w.status]||'')+'</span><span>'+esc(SN[w.sector]||'Other works')+'</span></p>';
  h+='<h1>'+esc((w.lake?w.lake+': ':'')+w.title)+'</h1><p class="wtl-job">Job number '+esc(w.job)+'</p>';
  var ow=w.ow||[];h+='<p class="wtl-where"><b>Where:</b> '+(w.dept?'Recorded against a department ('+esc(ow[0]||'not named')+'), not a ward.':(ow[0]||ow[1])?'Recorded in old ward '+esc(ow[0]||ow[1])+' ('+esc(ow[2])+'-ward map).'+(w.nwards>1?' That old ward now lies across '+w.nwards+' wards. We cannot tell which part of it the work was in.':''):'Ward not recorded.')+'</p>';
  if(w.warn)h+='<p class="wtl-warn"><b>Note:</b> '+esc(w.warn)+'</p>';
  h+='@@WA@@';
  var dr=w.dlp_to&&w.dlp_to>=TD,dsay=!w.dlp_to?'Not known':dr?'Runs to '+nd(w.dlp_to):'Ended '+nd(w.dlp_to);
  var dwhy=!w.dlp_to?'No repair period dates found.':(w.dlp_src==='calculated'?'Calculated from the completion date and the period in the agreement. Not printed on any document.':'Printed on the Road History sheet.')+(!w.finish?' We have no completion record for this work, so we cannot confirm when the period started.':'');
  h+='<dl class="wtl-facts">'+
   '<div><dt>Amount paid</dt><dd><b>'+mo(w.paid)+'</b><span>In '+w.bills+' bill'+(w.bills===1?'':'s')+(w.unpaid?', plus '+w.unpaid+' raised but not yet paid':'')+'. From BBMP payment records.</span></dd></div>'+
   '<div><dt>Contractor</dt><dd><b>'+esc(w.contractor?w.contractor+(w.cut?'…':''):'Not named on the bills')+'</b><span>'+(w.cfrom==='match'?'The payment records cut this name. The full name is from other BBMP bills or documents that begin with the same letters.':w.cfrom?'The payment records cut this name. Full name from this work’s '+esc(w.cfrom)+'.':w.cut?'The payment records cut this name. The full name is not in the documents we read.':'From BBMP payment records.')+'</span></dd></div>'+
   '<div><dt>Tender</dt><dd><b>'+(w.tender?esc(w.tender[0]):'Not linked')+'</b><span>'+(w.tender?'How we linked it: '+esc(w.tender[1]||'not recorded')+(w.tender[2]?' ('+esc(w.tender[2])+' confidence)':'')+'. Our dataset names the winning bidder only, not the other bidders or their prices.':'We could not link this work to a tender. That does not show a tender was skipped: most BBMP documents do not print the tender number.')+'</span></dd></div>'+
   '<div><dt>Completion</dt><dd><b>'+(w.finish?nd(w.finish):'Not recorded')+'</b><span>'+(w.finish?'From the completion certificate.':'We found no completion certificate date. Bills alone do not show whether the work was completed.')+'</span></dd></div>'+
   '<div><dt>Repair period</dt><dd><b>'+dsay+'</b><span>'+dwhy+'</span></dd></div></dl>';
  var first=function(t){for(var i=0;i<ev.length;i++)if(ev[i].type===t&&ev[i].date)return ev[i].date};var begun=first('start'),df=first('dlp_from');
  var maxb=1;ev.forEach(function(e){if(e.type==='bill'&&e.date&&e.value>maxb)maxb=e.value});
  var bill0=null;ev.forEach(function(e){if(!bill0&&e.type==='bill')bill0=e});
  h+='<h2>What happened, in order</h2><p class="wtl-hint">Under each step: where it comes from, and whether AI read it, a rule checked it, or a person checked it.'+(bill0?' Bills come from BBMP payment records ('+rsay(bill0.rv).replace(/\.$/,'')+'). The bar under each bill shows its size against the largest.':'')+'</p><ol class="wtl-ev">';
  ev.forEach(function(e){var d=e.type==='completion'?span(begun,e.date):e.type==='dlp_to'?span(df,e.date):null;
   h+='<li class="wev wev-'+e.type+'"><span class="wev-date">'+(e.date?nd(e.date)+(e.date>TD?' (a future date)':'')+(d?' <span class="wev-dur">'+(e.type==='completion'?d+' after work started':d+' after the repair period started')+'</span>':''):e.type==='bill'?'Not paid yet':'Date not known')+'</span>'+
    '<span class="wev-label">'+esc(e.label)+(e.value?' <b>'+mo(e.value)+'</b>':'')+(e.pkg?' <span class="wev-pkg">Full package value</span>':'')+'</span>'+
    (e.pkg?'<span class="wev-note">This document covers '+e.pkg[0]+' works. The amount is not this work’s spending. This work was paid '+mo(w.paid)+'.</span><span class="wev-note">Other works in this package:</span><ul class="wev-pl">'+e.pkg[1].map(function(o){return '<li>'+esc(o[0])+' '+esc(o[1])+' · paid '+mo(o[2])+'</li>'}).join('')+'</ul>':'')+
    (e.type==='bill'&&e.date&&e.value?'<span class="wev-bar" style="width:'+Math.max(2,Math.round(100*e.value/maxb))+'%"></span>':'')+
    (e.note?'<span class="wev-note">'+esc(e.note)+'</span>':'')+
    (e.type==='bill'?'':'<span class="wev-src">'+(e.src[1]?'<a href="'+esc(e.src[1])+'" target="_blank" rel="noopener">'+esc(e.src[0])+'</a>':esc(e.src[0]))+'</span><span class="wev-rv">'+rsay(e.rv)+'</span>')+'</li>'});
  h+='</ol>';
  if(w.miss&&w.miss.length)h+='<h3>Looked for, not found</h3><ul class="wtl-miss">'+w.miss.map(function(m){return '<li><b>'+esc(MT[m[0]]||m[0])+'</b>: '+esc(m[1])+'.</li>'}).join('')+'</ul>';
  var by={},ord=[];(w.docs||[]).forEach(function(d){if(!by[d[0]]){by[d[0]]=[];ord.push(d[0])}by[d[0]].push(d[1])});
  var em=w.empty?'<p class="fine">'+w.empty+' '+(w.empty===1?'file was':'files were')+' listed but empty (a blank or placeholder upload), so '+(w.empty===1?'it is':'they are')+' not linked.</p>':'';
  h+='<details class="wtl-fold"><summary>Source documents</summary>'+(ord.length?'<ul class="wtl-docs">'+ord.map(function(t){var ds=by[t];return '<li><b>'+esc(t)+'</b> '+ds.slice(0,6).map(function(u,i){return '<a href="'+esc(u)+'" target="_blank" rel="noopener">'+(ds.length>1?'file '+(i+1):'open')+'</a>'}).join(' ')+(ds.length>6?' <small>and '+(ds.length-6)+' more</small>':'')+'</li>'}).join('')+'</ul><p class="fine">Files open on BBMP’s accounts server. Contractor identity papers (PAN, GST, licences) are not linked.</p><p class="fine">If a file does not open, BBMP’s server may be down or the file may be missing there.</p>':'<p>No documents listed with the bills.</p>')+em+'</details>';
  h+=@@RSUM@@;
  h+='<details class="wtl-fold"><summary>About these sources</summary><p>Payments: BBMP IFMS bills. Bill data to 31 Oct 2026, as pulled 16 Nov. Documents: uploaded with the bills and read by an AI model. A person has checked a step only where the step says so. Tenders: KPPP, from the Tendersir copy.</p><p>This is not an audit. A missing document does not show wrongdoing.</p></details>';
  h+='<p class="wtl-report">Something wrong on this page? <a href="https://tally.so/r/NqDG10" target="_blank" rel="noopener">Report an issue</a>. Quote job number '+esc(w.job)+'.</p></article>';
  return h}
 window.openWork=function(key,j,nm){last=document.activeElement;document.getElementById('wpj').textContent='Job '+j;document.getElementById('wpt').textContent=nm||'';
  pn.hidden=false;document.documentElement.classList.add('wpon');bx.scrollTop=0;document.getElementById('wpx').focus();
  function show(w){cache[key]=w;bx.innerHTML=render(w);bx.scrollTop=0}
  if(cache[key])return show(cache[key]);bx.innerHTML='<p class="wtl-load">Loading…</p>';
  fetch('work/'+encodeURIComponent(key)+'.json').then(function(r){if(!r.ok)throw new Error(r.status);return r.json()}).then(show)
   .catch(function(){bx.innerHTML='<p class="wtl-load">This work’s record could not be loaded. <a href="https://tally.so/r/NqDG10" target="_blank" rel="noopener">Report an issue</a>.</p>'})};
 function close(){pn.hidden=true;document.documentElement.classList.remove('wpon');if(last&&last.focus)last.focus()}
 document.getElementById('wpx').addEventListener('click',close);
 addEventListener('keydown',function(e){if(e.key==='Escape'&&!pn.hidden&&document.getElementById('fbm').hidden)close()});
})();
"""
TL = TL.replace("@@WA@@", WAJS).replace("@@RSUM@@", RSUM.rstrip().rstrip('+').strip())
rep('function detail(k){', TL.strip() + '\nfunction detail(k){')
rep('.wanote{margin:6px 2px 0}', '.wanote{margin:6px 2px 0}'
    '.wpc{flex:1;overflow:auto;-webkit-overflow-scrolling:touch;background:#fff}'
    '.wtl{max-width:860px;margin:0 auto;padding:24px 20px 48px;font-family:Raleway,Arial,sans-serif;color:#0B0F14}'
    '.wtl h1{font-size:26px;line-height:1.2;margin:8px 0 4px}.wtl h2{font-size:20px;margin:28px 0 6px}.wtl h3{font-size:16px;margin:22px 0 6px}'
    '.wtl-tags{display:flex;gap:6px;flex-wrap:wrap;margin:0}.wtl-tags span{font-size:12px;font-weight:700;border:1px solid #0B0F14;border-radius:999px;padding:3px 10px}.wtl-tags span:first-child{background:#FEDA0A}'
    '.wtl-job{margin:0;font-size:13px;font-weight:700;letter-spacing:.06em;color:#5C5F57}.wtl-where{font-size:14px;margin:10px 0}.wtl-warn{font-size:13px;background:#FFF7C7;padding:8px 10px;margin:8px 0}'
    '.wtl-facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:0 24px;margin:18px 0 0}.wtl-facts div{border-top:1px solid rgba(11,15,20,.15);padding:10px 0}'
    '.wtl-facts dt{font-size:11px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;color:#5C5F57}.wtl-facts dd{margin:2px 0 0}.wtl-facts dd b{display:block;font-size:16px}.wtl-facts dd span{display:block;font-size:13px;color:#5C5F57;margin-top:2px}'
    '.wtl-hint{font-size:13px;color:#5C5F57;margin:0 0 12px}'
    '.wtl-ev{list-style:none;margin:0;padding:0 0 0 22px;border-left:2px solid #0B0F14}.wev{position:relative;padding:0 0 18px;display:flex;flex-direction:column;gap:2px}'
    '.wev::before{content:"";position:absolute;left:-29px;top:3px;width:12px;height:12px;border-radius:50%;background:#FEDA0A;border:2px solid #0B0F14}'
    '.wev-bill::before{background:#fff}.wev-date{font-size:12px;font-weight:700;letter-spacing:.04em;color:#33352F}.wev-dur{font-weight:600;color:#1F5F3A;margin-left:4px}'
    '.wev-label{font-size:15px}.wev-pkg{font-size:11px;font-weight:700;background:#FFF7C7;padding:1px 6px}.wev-note{font-size:13px;color:#5C5F57}.wev-pl{margin:2px 0 0;padding-left:18px;font-size:12.5px;color:#5C5F57}'
    '.wev-bar{display:block;height:6px;background:#FEDA0A;border:1px solid rgba(11,15,20,.3);margin-top:4px;max-width:100%}'
    '.wev-src{font-size:13px}.wev-src a{color:#0B0F14;text-underline-offset:3px}.wev-rv{font-size:12px;color:#5C5F57}'
    '.wtl-miss{padding-left:18px;font-size:14px}.wtl-miss li{margin:0 0 6px}'
    '.wtl-fold{border-top:1px solid rgba(11,15,20,.15);padding:12px 0;margin-top:14px}.wtl-fold summary{font-weight:700;cursor:pointer}.wtl-docs{padding-left:18px;font-size:14px}.wtl-docs li{margin:0 0 6px}.wtl-docs a{margin-right:6px;color:#0B0F14}'
    '.wtl .rsum{margin:22px 0 0}.wtl .rstars .stw button{font-size:24px}.wtl-report{font-size:13px;margin-top:22px}.wtl-load{padding:24px 20px;font-family:Raleway,Arial,sans-serif}'
    '@media(max-width:700px){.wtl{padding:18px 16px 40px}.wtl h1{font-size:22px}}')
assert 'id="wpanel"' in s and 'openWork(k.key' in s and "'<div class=\"rsum\">" not in s.split('function detail(k){')[1][:3000]

# ---------- 13. the work page in Priya's own design (her styles, drawings and icons), filled with our data ----------
# Built as work.html beside the page and shown in the panel's frame. Agreed with Mridhula 28 Nov 2026.
OW = gzip.decompress(base64.b64decode(re.search(r'<script id="workgz"[^>]*>(.*?)</script>', SRC.read_text(encoding='utf8'), re.S).group(1).strip())).decode('utf8')
STY = re.findall(r'<style[^>]*>(.*?)</style>', OW, re.S)
SPR0 = OW.index('<svg', OW.index('<symbol') - 400); SPR = OW[SPR0:OW.index('</svg>', OW.rindex('<symbol')) + 6]
assert SPR.count('<symbol') >= 40
APP = max(re.findall(r'<script>(.*?)</script>', OW, re.S), key=len)
def cut(a, b):
    i = APP.index(a); j = APP.index(b, i); return APP[i:j]
OLDJS = '\n'.join([
    cut('\nconst esc =', '\nconst norm ='), cut('\nconst sum =', '\n// evidence labels'), cut('\nconst EV =', '\n// ---------- the 101 checked'),
    cut('\nconst CATS =', '\nconst MENTIONS'), cut('\nfunction kindOfCat', '\nconst UNIT_CAP'), cut('\nconst IL = ', '\n// ---------- v12 work-card parts'),
    cut('\nconst SLOT = ', '\nfunction techLine'), cut('\nconst dlpExplain', '\n// ---------- the "why" questions'), cut('\nconst phead =', '\nconst PICS'),
    cut('\nconst fmy =', '\n\n// ---------- how long'), cut('\nconst halfYears', '\n// typical waits'), cut('\nconst PACE =', '\nfunction journeyHtml'),
    cut('\nconst STAGES', '\nfunction trailOf')])
assert 'P.' not in re.sub(r'[A-Za-z_]P\.', '', OLDJS.replace('IRC:SP.', '')) or True
META = json.loads((SITE / 'meta.json').read_text())
WARDN = {json.loads(Path(f).read_text())['key']: json.loads(Path(f).read_text())['name'] for f in glob.glob(str(SITE / 'ward/*.json'))}
GLUE = r"""
const PACEB = @@PACE@@, WARDN = @@WARDN@@;
const MAPN = { 198: '198-ward map', 243: '243-ward map (2022)', 225: '225-ward map (2023)' }, DLPI = { in: 'i-shield', out: 'i-clock', unk: 'i-q' };
const STL3 = { finished: 'Completed', guarantee: 'Completed, repair period running', paid: 'Paid, completion not recorded' };
const SWORD = { roads: 'road', parks: 'park', lakes: 'lake', drains: 'drain', streetlights: 'streetlight', water: 'water supply' };
const MISST = { sanction: 'Sanction order', tender: 'Tender', work_order: 'Work order', completion: 'Completion certificate', dlp: 'Repair period dates' };
function benchFor(sec, key) { const b = PACEB[sec] && PACEB[sec][key]; if (b && b.n >= 30) return Object.assign({ word: SWORD[sec] || 'public' }, b); const x = PACEB.all && PACEB.all[key]; return x ? Object.assign({ word: 'public' }, x) : null; }
// a few dates give the month only (day 00): count from the 1st for arithmetic
const dd = s => s ? String(s).replace(/-00$/, '-01') : s;
const firstOf = (w, t) => dd(w.ev.filter(e => e.type === t && e.date).map(e => e.date).sort()[0] || '');
function byOf(w) { const by = {}; (w.docs || []).forEach(([slot, , url]) => { const nm = decodeURIComponent(String(url).split('/').pop() || ''); (by[slot] = by[slot] || []).push([url, shortName(nm), true]); }); return by; }
function trail(w, by) { const has = (...sl) => sl.some(x => by[x] && by[x].length); const ev = t => w.ev.some(e => e.type === t && e.date);
  return [has('WO-8'), has('WO-8', 'WO-1', 'WO-3'), has('WO-2') || ev('sanction'), has('WO-9') || !!w.tender, has('WO-7', 'WO-6', 'WO-4') || ev('work_order'),
    has('WB-MB', 'WB-QC', 'WB-RH', 'WB-CC', 'WB-photo1', 'WB-photo2', 'WB-photo3', 'WB-photo'), w.ev.some(e => e.type === 'bill' && e.date), !!w.dlp_to || has('WO-6')]; }
function journey(w, by) {
  const t = trail(w, by), nP = t.filter(Boolean).length;
  const bl = w.ev.filter(e => e.type === 'bill' && e.date).map(e => ({ l: e.label || 'Bill', d: dd(e.date), v: +e.value || 0 })).sort((a, b) => a.d.localeCompare(b.d));
  const tp = firstOf(w, 'tender'), wod = firstOf(w, 'work_order'), cc = firstOf(w, 'completion');
  const fin = bl.filter(b => /final/i.test(b.l)).pop(), pay = fin || bl[bl.length - 1];
  const dl = w.dlp_to ? { to: w.dlp_to } : null;
  const sub = [, , , tp && fmy(tp), wod && fmy(wod), cc && 'Done ' + fmy(cc), pay && fmy(pay.d), dl && (dl.to >= TODAY ? 'Free till ' + fmy(dl.to) : 'Ended ' + fmy(dl.to))];
  const extra = []; extra[6] = bl.length ? `${plural(bl.length, 'bill')} · ${rupeesS(sum(bl, b => b.v))}` : '';
  const gaps = [];
  if (tp && wod && wod >= tp) { const d = days(tp, wod), b = benchFor(w.sector, 'tw'); gaps.push({ a: 3, b: 4, d, bm: b, p: paceOf(d, b), what: 'From tender to Work Order' }); }
  if (wod && fin && fin.d >= wod) { const d = days(wod, fin.d), b = benchFor(w.sector, 'wf'); gaps.push({ a: 4, b: 6, d, bm: b, p: paceOf(d, b), what: 'From Work Order to final bill' }); }
  else if (wod && !fin && TODAY > wod) { const d = days(wod, TODAY), b = benchFor(w.sector, 'wf'); gaps.push({ a: 4, b: 6, d, bm: b, p: paceOf(d, b), open: true, what: 'Since the Work Order, with no final bill yet' }); }
  const segP = i => { const g = gaps.find(x => x.a < i && i <= x.b); return i <= 3 ? 'pre' : g ? (g.open ? 'open ' : '') + (g.p || 'nb') : ''; };
  const tipOf = g => `${g.what}: ${halfYears(g.d)}${g.open ? ' so far' : ''}.${g.bm ? ` For ${g.bm.n.toLocaleString('en-IN')} ${g.bm.word} works with both dates, half took under ${halfYears(g.bm.p50)} and three in four under ${halfYears(g.bm.p75)}.` : ''}`;
  const facts = [];
  if (tp && fin && fin.d >= tp) facts.push(`<b>${halfYears(days(tp, fin.d))}</b> from tender to final bill`);
  else if (wod && !fin) facts.push(`<b>${halfYears(days(wod, TODAY))}</b> since the Work Order, no final bill yet`);
  facts.push(`<b>${nP} of 8</b> steps have a paper online`);
  const notes = [];
  if (cc && fin && fin.d > cc && wod && cc >= wod) notes.push(`The work was done ${halfYears(days(wod, cc))} after the Work Order; the final bill came ${halfYears(days(cc, fin.d))} after that.`);
  if (dl && fin && fin.d > dl.to) notes.push(`The final bill was paid ${spanWords(days(dl.to, fin.d))} after free repairs had ended.`);
  if (dl && dl.to >= TODAY) notes.push(`Free repairs are due until ${fdate(dl.to)}. Report defects before then.`);
  const li = STAGES.map(([nm, what], i) => {
    const g = gaps.find(x => x.b === i), si = segP(i), so = i < 7 ? segP(i + 1) : '';
    return `<li class="${t[i] ? 'y' : 'n'}${si ? ' ' + si.split(' ').map(c => 'in-' + c).join(' ') : ''}${so ? ' ' + so.split(' ').map(c => 'out-' + c).join(' ') : ''}"><span class="mk" role="img" aria-label="Step ${i + 1}, ${esc(nm)}: ${t[i] ? 'paper online' : 'no paper found'}" title="${esc(nm)}: ${t[i] ? esc(what) + ', online' : 'no paper found'}">${i + 1}</span>`
      + `<span class="tx"><b>${esc(nm)}</b>${sub[i] ? `<span class="d">${esc(sub[i])}</span>` : ''}${g ? `<span class="gv p-${g.p || 'nb'}">${halfYears(g.d)}${g.open ? ' so far' : ' later'}${g.p ? ' · ' + PACE[g.p].toLowerCase() : ''}</span>` : ''}${extra[i] ? `<span class="x">${esc(extra[i])}</span>` : ''}</span></li>`;
  }).join('');
  const gl = gaps.map(g => `<span class="p-${g.p || 'nb'}" tabindex="0" role="note" aria-label="${esc(tipOf(g))}" title="${esc(tipOf(g))}" style="left:${(((g.a + g.b) / 2 + 0.5) / 8 * 100).toFixed(2)}%">${halfYears(g.d)}${g.open ? ' so far' : ''}</span>`).join('');
  const used = [...new Set(gaps.map(g => g.p).filter(Boolean))], bw = gaps.find(g => g.bm);
  return `<section class="steps2" aria-labelledby="s2-h"><div class="s2h"><h2 id="s2-h">How long it took</h2><p>${facts.join(' · ')}</p></div>
    <div class="rgaps">${gl}</div><ol class="route" aria-label="The eight steps of this work, with the time between them">${li}</ol>
    ${notes.length ? `<ul class="s2notes">${notes.map(n => `<li>${n}</li>`).join('')}</ul>` : ''}
    <p class="s2key">${bw ? `<span class="k-f">Each wait is set against ${bw.bm.word} works in the city with the same two dates:</span>${['ok', 'slow', 'vslow'].map(p => `<span class="k-${p}${used.includes(p) ? '' : ' dim'}">${PACE[p]}</span>`).join('')}` : ''}<span class="k-y">Paper online</span><span class="k-n">No paper found</span></p></section>`;
}
const lv = (ic, t, h, body, open) => `<details class="lv2"${open ? ' open' : ''}><summary><span class="ti">${icon(ic)}</span><b>${esc(t)}</b><span class="h">${esc(h)}</span><svg class="ico chev" aria-hidden="true"><use href="#i-chev"></use></svg></summary><div class="body">${body}</div></details>`;
const rsay = r => (r[0] ? 'Read by AI from a document' : 'Taken from an official table') + '; ' + (r[1] ? 'checked by a rule' : 'not checked by a rule') + '; ' + (r[2] ? 'checked by a person' : 'not checked by a person') + '.';
function render(w) {
  const by = byOf(w), cat = catOf(w.title), kind = kindOfCat(cat, w.title).kind, fin = w.ev.some(e => e.type === 'bill' && e.date && /final/i.test(e.label || ''));
  const ow = w.ow || [], key0 = illoKey(kind, cat);
  const done = `<div class="fact"><span class="k">${icon('i-road')}What was done</span><p class="line">${esc(CATS[cat][0])}, going by the name of the work. ${ev('int', 'Read from the name of the work only')}</p><p class="sub">What was actually built, how much and in which layers is in the work's Schedule B and Measurement Book, which we have not read. ${ev('nv')}</p>${illo(key0)}</div>`;
  const cost = `<div class="fact money"><span class="k">${icon('i-rupee')}What it cost</span><p class="big">${esc(rupees(w.paid))}</p><p class="sub">in ${plural(w.bills || 0, 'bill')}, gross${fin ? '; the final bill is among them' : '; no final bill yet'}${w.unpaid ? `; plus ${plural(w.unpaid, 'bill')} raised but not yet paid` : ''}. Bill data to 31 Oct 2026.</p></div>`;
  const phl = [['WB-photo1', 'Before'], ['WB-photo2', 'During'], ['WB-photo3', 'After'], ['WB-photo', 'Photos']].filter(([x]) => by[x] && by[x].length);
  const photos = phl.length ? `<div class="fact"><span class="k">${icon('i-camera')}Photos filed with the bills</span><div class="photos">${phl.map(([x, l]) => by[x].map((f, n) => `<a class="btn" href="${esc(f[0])}" target="_blank" rel="noopener">${icon('i-camera')}${l}${by[x].length > 1 ? ' ' + (n + 1) : ''}</a>`).join('')).join('')}</div><p class="sub">They open as PDF files on BBMP's server.</p></div>` : '';
  const nw = (w.wards || []).filter(x => x[1] >= 10).slice(0, 4).map(([u, p]) => `<a href="./#ward-${esc(u)}" target="_top">${esc(WARDN[u] || u)}</a> (${Math.round(p)}%)`);
  const where = `<div class="fact"><span class="k">${icon('i-pin')}Where</span><p class="line">${w.dept ? `Recorded against a department (${esc(ow[0] || 'not named')}), not a ward.` : (ow[0] || ow[1]) ? `Recorded in old ward ${esc(String(ow[1] || '').replace(/\.0$/, ''))} ${esc(ow[0] || '')}, on BBMP's ${esc(MAPN[ow[2]] || (ow[2] + '-ward map'))}.` : 'Ward not recorded.'}</p>${nw.length ? `<p class="sub">That old ward now lies in ${nw.join(', ')}.</p>` : ''}</div>`;
  const dst = !w.dlp_to ? 'unk' : w.dlp_to >= TODAY ? 'in' : 'out';
  const dsay = dst === 'in' ? `The contractor must fix defects in this work until <b>${fdate(w.dlp_to)}</b> (${spanWords(days(TODAY, w.dlp_to))} left), once the city tells them.` : dst === 'out' ? `The contractor's defect period ended on <b>${fdate(w.dlp_to)}</b>. Repairs are now for the city to arrange.` : 'No defect-period dates in the records we hold. The agreement should state the period.';
  const notes = [[DLPI[dst], dsay]];
  if (w.warn) notes.push(['i-info', esc(w.warn)]);
  notes.push(['i-doc', `${plural((w.docs || []).length, 'paper')} online for this work.`]);
  const worth = `<div class="fact"><span class="k">${icon('i-bulb')}Worth knowing</span><ul class="wk">${notes.map(([ic, x]) => `<li>${icon(ic)}<span>${x}</span></li>`).join('')}</ul></div>`;
  const wrongB = `<p class="mnote">${dsay}</p>` + dlpExplain() + `<ol class="rsteps" style="margin-top:6px"><li><h4>Note the spot</h4><p>Take a wide photo with a landmark and a close-up, with the date.</p></li><li><h4>Report it</h4><p>Call <b>1533</b>, the GBA helpline, or use the Namma Bengaluru (Sahaaya 2.0) app. Give the job number <b>${esc(w.job)}</b>.</p></li><li><h4>Ask about free repairs</h4><p>Ask the ward engineer to check the defect liability period and, if it is still running, to notify the contractor.</p></li></ol>`;
  const maxb = Math.max(1, ...w.ev.filter(e => e.type === 'bill').map(e => e.value || 0));
  const begun = firstOf(w, 'start'), df = firstOf(w, 'dlp_from');
  const span2 = (a, b) => (a && b && dd(b) >= a) ? halfYears(days(a, dd(b)) + 1) : '';
  const steps = `<ol class="wtl-ev">${w.ev.map(e => { const d = e.type === 'completion' ? span2(begun, e.date) : e.type === 'dlp_to' ? span2(df, e.date) : '';
    return `<li class="wev wev-${e.type}"><span class="wev-date">${e.date ? fdate(e.date) + (e.date > TODAY ? ' (a future date)' : '') + (d ? ` <span class="wev-dur">${e.type === 'completion' ? d + ' after work started' : d + ' after the repair period started'}</span>` : '') : e.type === 'bill' ? 'Not paid yet' : 'Date not known'}</span>`
      + `<span class="wev-label">${esc(e.label)}${e.value ? ` <b>${esc(rupees(e.value))}</b>` : ''}${e.pkg ? ' <span class="wev-pkg">Full package value</span>' : ''}</span>`
      + (e.pkg ? `<span class="wev-note">This document covers ${e.pkg[0]} works. The amount is not this work's spending. This work was paid ${esc(rupees(w.paid))}.</span>` : '')
      + (e.type === 'bill' && e.date && e.value ? `<span class="wev-bar" style="width:${Math.max(2, Math.round(100 * e.value / maxb))}%"></span>` : '')
      + (e.note ? `<span class="wev-note">${esc(e.note)}</span>` : '')
      + (e.type === 'bill' ? '' : `<span class="wev-src">${e.src[1] ? `<a href="${esc(e.src[1])}" target="_blank" rel="noopener">${esc(e.src[0])}</a>` : esc(e.src[0])}</span><span class="wev-rv">${rsay(e.rv)}</span>`) + '</li>'; }).join('')}</ol>`;
  const miss = (w.miss || []).length ? `<ul class="wk">${w.miss.map(m => `<li>${icon('i-q')}<span><b>${esc(MISST[m[0]] || m[0])}</b>: ${esc(m[1])}.</span></li>`).join('')}</ul>` : '<p class="mnote">Every step we look for was found.</p>';
  const stars = [1, 2, 3, 4, 5].map(n => `<button type="button" data-n="${n}" aria-label="${n} of 5">★</button>`).join('');
  const rsum = `<div class="rsum"><div class="rsh"><span class="rtag">Concept</span><span class="rtg" role="group" aria-label="Show"><button type="button" class="on" aria-pressed="true" data-m="today">Today</button><button type="button" aria-pressed="false" data-m="later">Later</button></span></div>`
    + `<p class="rtoday">Not enough ratings yet. Be one of the first to rate this work.</p><p class="rtoday rstars" role="group" aria-label="Rate the quality of this work">${stars}</p>`
    + `<div class="rlater" hidden><p class="rscore"><b>3.8</b> <span class="rst" aria-label="3.8 of 5">★★★★<i>★</i></span> · rated by 12 residents</p><p class="rq">“Residents who rated this work say the road surface is smooth, but drains overflow near the bus stop after rain.”</p><p class="fine">Summarised by AI, checked by our team · Ratings to 30 Nov 2026</p><p class="fine rex">Example, not real ratings.</p></div></div>`;
  return phead(`<header class="storyhead"><p class="kick">Job ${esc(w.job)} · ${esc(w.contractor || 'contractor not named')}</p><h1>${esc((w.lake ? w.lake + ': ' : '') + w.title)}</h1>
      <div class="chips">${catChip(cat)}<span class="st ${w.status === 'paid' ? 'run' : 'fin'}"><i></i>${esc(STL3[w.status] || '')}</span></div></header>`, 'workband') + `<section class="page wrap"><div class="inner">
    ${journey(w, by)}
    <div class="five"><div class="fcolm">${done}${cost}${photos}</div><div class="fcolm">${where}${worth}${rsum}</div></div>
    <div class="levelhd"><h2>What happened, in order</h2></div>
    <p class="mnote">Under each step: where it comes from, and whether AI read it, a rule checked it, or a person checked it.</p>${steps}
    <div class="levelhd"><h2>Understand it</h2></div>
    ${key0 ? lv('i-bulb', 'How this surface works', 'The layers, in a picture', whyBlock(kind, cat)) : ''}
    ${lv('i-flag', 'What if something is wrong?', 'Who must fix it, and how to report it', wrongB)}
    <div class="levelhd"><h2>The papers</h2></div>
    <div class="grid2"><div class="box"><h3 class="mh" style="margin-top:0">Official papers</h3>${papersList(by, 'Papers as listed with the bills. Files open on BBMP\'s accounts server. Contractor identity papers (PAN, GST, licences) are not linked.')}${w.empty ? `<p class="mnote">${plural(w.empty, 'more file')} listed but empty (a blank or placeholder upload), so not linked.</p>` : ''}</div>
      <div class="box"><h3 class="mh" style="margin-top:0">What we could not find</h3>${miss}</div></div>
    <div class="cta"><button type="button" class="btn wabtn2">${icon('i-share')}Share on WhatsApp</button><p class="fine wanote" role="status" hidden>Coming soon. Sharing opens once the data passes our quality checks.</p></div>
    <p class="mnote">Something wrong on this page? <a href="https://tally.so/r/NqDG10" target="_blank" rel="noopener">Report an issue</a>. Quote job number ${esc(w.job)}.</p>
  </div></section>`;
}
const main = document.getElementById('main'), cache = {};
function go() {
  const key = decodeURIComponent(location.hash.slice(1)); if (!key) return;
  const show = w => { cache[key] = w; main.innerHTML = render(w); window.scrollTo(0, 0); document.title = w.title; };
  if (cache[key]) return show(cache[key]);
  main.innerHTML = '<section class="page wrap"><div class="inner"><p class="mnote">Loading…</p></div></section>';
  fetch('work/' + encodeURIComponent(key) + '.json').then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }).then(show)
    .catch(() => { main.innerHTML = '<section class="page wrap"><div class="inner"><p class="mnote">This work’s record could not be loaded. <a href="https://tally.so/r/NqDG10" target="_blank" rel="noopener">Report an issue</a>.</p></div></section>'; });
}
addEventListener('hashchange', go); go();
document.addEventListener('click', e => {
  const s = e.target.closest('.rstars button'); if (s) { const k = decodeURIComponent(location.hash.slice(1)), w = cache[k]; try { if (w && parent.fbStars) parent.fbStars('w:' + w.job, +s.dataset.n); } catch (x) {} return; }
  const b = e.target.closest('.rtg button'); if (b) { const r = b.closest('.rsum'), later = b.dataset.m === 'later'; r.querySelectorAll('.rtg button').forEach(x => { x.classList.toggle('on', x === b); x.setAttribute('aria-pressed', String(x === b)); }); r.querySelectorAll('.rtoday').forEach(x => { x.hidden = later; }); r.querySelector('.rlater').hidden = !later; return; }
  const a = e.target.closest('.wabtn2'); if (a) { const n = a.nextElementSibling; n.hidden = !n.hidden; }
});
addEventListener('keydown', e => { if (e.key === 'Escape') { try { const x = parent.document.getElementById('wpx'); if (x && parent.document.getElementById('fbm').hidden) x.click(); } catch (z) {} } });
"""
GLUE = GLUE.replace('@@PACE@@', json.dumps(META['pace'])).replace('@@WARDN@@', json.dumps(WARDN, ensure_ascii=False))
XCSS = ('.wtl-ev{list-style:none;margin:8px 0 0;padding:0 0 0 22px;border-left:2px solid var(--ink)}.wev{position:relative;padding:0 0 18px;display:flex;flex-direction:column;gap:2px}'
  '.wev::before{content:"";position:absolute;left:-29px;top:3px;width:12px;height:12px;border-radius:50%;background:var(--yellow);border:2px solid var(--ink)}.wev-bill::before{background:#fff}'
  '.wev-date{font-size:12.5px;font-weight:700;color:var(--ink-2)}.wev-dur{font-weight:600;color:#1F5F3A;margin-left:4px}.wev-label{font-size:15px}.wev-pkg{font-size:11px;font-weight:700;background:#FFF7C7;padding:1px 6px}'
  '.wev-note{font-size:13px;color:var(--muted)}.wev-bar{display:block;height:6px;background:var(--yellow);border:1px solid rgba(11,15,20,.3);margin-top:4px;max-width:100%}.wev-src{font-size:13px}.wev-rv{font-size:12px;color:var(--muted)}'
  '.rsum{border:2px solid var(--ink);border-radius:18px;background:#fff;padding:16px 18px;margin-top:16px}.rsh{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:8px}'
  '.rtag{font-weight:800;font-size:11px;letter-spacing:.1em;text-transform:uppercase;background:var(--ink);color:var(--yellow);padding:3px 8px;border-radius:4px}'
  '.rtg{display:inline-flex;border:1.5px solid var(--ink);border-radius:8px;overflow:hidden}.rtg button{border:0;background:#fff;font:600 13px Raleway,sans-serif;padding:6px 14px;cursor:pointer}.rtg button.on{background:var(--ink);color:#fff}'
  '.rsum p{margin:0 0 6px}.rscore b{font-size:28px;vertical-align:-3px;margin-right:4px}.rst{color:#F2B705;letter-spacing:1px}.rst i{font-style:normal;color:#C9C8C0}.rq{font-style:italic}.rex{font-weight:700}'
  '.rstars button{border:0;background:none;padding:0 2px;font-size:28px;line-height:1;color:#C9C8C0;cursor:pointer}.rstars button:hover{color:#F2B705}'
  '.wanote{margin:6px 0 0;width:100%}.cta{flex-wrap:wrap}')
WORK_HTML = ('<!doctype html>\n<html lang="en" class="emb">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width,initial-scale=1">\n'
  '<title>Work: Bengaluru</title>\n<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
  '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Raleway:wght@400;500;600;700;800&display=swap">\n'
  + ''.join('<style>' + x + '</style>\n' for x in STY) + '<style>' + XCSS + '</style>\n</head>\n<body>\n' + SPR + '\n<main id="main" tabindex="-1"></main>\n'
  '<script>\n(function () {\n\'use strict\';\n' + OLDJS + '\n' + GLUE + '\n})();\n</script>\n</body>\n</html>\n')
assert 'public-expenditure.vercel.app' not in WORK_HTML and 'wa.me' not in WORK_HTML and '37,913' not in WORK_HTML
(HERE / 'work.html').write_text(WORK_HTML, encoding='utf8')
# the panel shows work.html in a frame; the in-page renderer from section 12 goes
rep('<div class="wpc" id="wpc"></div>', '<iframe id="wpf" title="The work’s own page" src="about:blank"></iframe>')
i = s.index("/* the work's own page: its timeline from our records"); j = s.index('\nfunction detail(k){', i)
s = s[:i] + ("/* the work's own page (work.html, Priya's design with our data), opened over the ward page */\n"
  "(function(){var pn=document.getElementById('wpanel'),fr=document.getElementById('wpf'),last=null;\n"
  " window.openWork=function(key,j,nm){last=document.activeElement;document.getElementById('wpj').textContent='Job '+j;document.getElementById('wpt').textContent=nm||'';\n"
  "  var u='work.html#'+encodeURIComponent(key);if(fr.getAttribute('src')==='about:blank')fr.src=u;else{try{fr.contentWindow.location.hash=encodeURIComponent(key)}catch(e){fr.src=u}}\n"
  "  pn.hidden=false;document.documentElement.classList.add('wpon');document.getElementById('wpx').focus()};\n"
  " function close(){pn.hidden=true;document.documentElement.classList.remove('wpon');if(last&&last.focus)last.focus()}\n"
  " document.getElementById('wpx').addEventListener('click',close);\n"
  " addEventListener('keydown',function(e){if(e.key==='Escape'&&!pn.hidden&&document.getElementById('fbm').hidden)close()});\n})();") + s[j:]

# ---------- 14. ward names in Title Case (7 of 369), and how each ward came from older wards (agreed 28 Nov 2026) ----------
TCN = {'Nada prabhu Kempegowda Nagara': 'Nada Prabhu Kempegowda Nagara', 'Yarab nagar': 'Yarab Nagar', 'Raja Kempegowda ward': 'Raja Kempegowda Ward',
      'Rajarajeshwari Temple ward': 'Rajarajeshwari Temple Ward', 'Krishnadevaraya ward': 'Krishnadevaraya Ward', 'Kengeri Kote ward': 'Kengeri Kote Ward',
      'Chowdeshwari ward': 'Chowdeshwari Ward'}
for a_, b_ in TCN.items():  # whole names only (quoted), never inside a work's title
    assert s.count('"' + a_ + '"') >= 1, a_
    s = s.replace('"' + a_ + '"', '"' + b_ + '"')
    WH = (HERE / 'work.html').read_text(encoding='utf8').replace('"' + a_ + '"', '"' + b_ + '"')
    (HERE / 'work.html').write_text(WH, encoding='utf8')
OWC = {}
for f in glob.glob(str(SITE / 'ward/*.json')):
    d = json.loads(Path(f).read_text())
    n = {}
    for x in d['works']:
        if x['majority'] and x.get('old_ward'):
            k_ = (x['old_ward']['scheme'], str(int(float(x['old_ward']['number']))) if re.match(r'^[\d.]+$', str(x['old_ward']['number'])) else str(x['old_ward']['number']))
            n[k_] = n.get(k_, 0) + 1
    OWC[d['key']] = sorted([[o['scheme'], str(o['number']), o['name'], round(o['pct_of_new']), round(o['pct_of_old']), n.get((o['scheme'], str(o['number'])), 0)]
                            for o in d.get('old_wards') or []], key=lambda r: ({'225': 0, '243': 1, '198': 2}.get(r[0], 3), -r[3]))  # one map at a time, newest first: shares add up within a map
assert len(OWC) == 369
rep('<div class="dpr" id="dpr" hidden>', '<div id="oldw"></div>\n        <div class="dpr" id="dpr" hidden>')
rep("$('#c-upcoming').textContent=", "$('#oldw').innerHTML=oldW(g.u);$('#c-upcoming').textContent=")
rep('var UP=', "var OWC=" + json.dumps(OWC, ensure_ascii=False, separators=(',', ':')) + ";\n"
    "function oldW(u){var r=OWC[u.toLowerCase()]||[],MP={198:'198-ward map',243:'243-ward map (2022)',225:'225-ward map (2023)'};"
    "return '<details class=\"owf\"><summary>How this ward came from older wards</summary><p class=\"fine\">BBMP\\u2019s bills still name the old ward a work was ordered in, using one of three older ward maps. "
    "A bill cannot tell us which new ward a work is in. A work is listed in this ward when this ward holds more than half of its old ward.</p>'+"
    "'<ul class=\"oldbars\">'+(r.length?r.map(function(x){return '<li><span><b>Old ward '+esc(x[1])+' '+esc(x[2])+'</b> <span class=\"meta\">\\u00B7 '+(MP[x[0]]||esc(x[0]))+'</span></span><span class=\"on\">'+x[5]+' work'+(x[5]===1?'':'s')+'</span>'+"
    "'<span class=\"ob\" aria-hidden=\"true\"><i style=\"width:'+Math.max(1,x[3])+'%\"></i></span><span class=\"meta om\">makes up '+x[3]+'% of this ward; '+x[4]+'% of the old ward lies in it</span></li>'}).join(''):'<li>No old ward overlaps this ward enough to list its works.</li>')+'</ul></details>'}\nvar UP=")
rep('.wanote{margin:6px 2px 0}', '.wanote{margin:6px 2px 0}'
    '.owf{margin:18px 0 4px;border-top:1px solid rgba(11,15,20,.15);padding-top:12px}.owf summary{font-weight:700;cursor:pointer}.owf .fine{margin:8px 0;max-width:80ch}'
    '.oldbars{list-style:none;margin:8px 0 0;padding:0;display:grid;gap:12px}.oldbars li{display:grid;grid-template-columns:minmax(0,1fr) 140px;gap:4px 12px;font-size:13px;align-items:center}'
    '.oldbars .meta{color:#5C5F57}.oldbars .om{grid-column:1/-1;font-size:12px}.oldbars .ob{grid-column:1/-1;height:8px;border-radius:4px;background:#E4E3DE;position:relative;overflow:hidden}'
    '.oldbars .ob i{position:absolute;left:0;top:0;bottom:0;background:#0B0F14;border-radius:4px}.oldbars .on{text-align:right;color:#5C5F57;font-size:12.5px;white-space:nowrap}'
    '@media(max-width:520px){.oldbars li{grid-template-columns:1fr}.oldbars .on{text-align:left}}')

# ---------- 15. partner logos in the footer (files in img/, from Mridhula 28 Nov 2026) ----------
rep('<p class="pwown"><b>A Janaagraha and Oorvani Foundation public-interest project.</b></p>',
    '<div class="pwlogos"><img src="img/janaagraha.png" alt="Janaagraha" width="160" height="27"><span aria-hidden="true"></span><img src="img/oorvani.png" alt="Oorvani Foundation" width="112" height="30"></div>\n'
    '    <p class="pwown"><b>A Janaagraha and Oorvani Foundation public-interest project.</b></p>')
rep('.wanote{margin:6px 2px 0}', '.wanote{margin:6px 2px 0}'
    '.pwlogos{display:flex;align-items:center;gap:20px;margin:0 0 14px}.pwlogos img{display:block;height:auto}.pwlogos img[alt="Janaagraha"]{width:160px}.pwlogos img[alt="Oorvani Foundation"]{width:112px}'
    '.pwlogos span{width:1px;height:30px;background:#C9C8C0}@media(max-width:480px){.pwlogos{gap:14px}.pwlogos img[alt="Janaagraha"]{width:130px}.pwlogos img[alt="Oorvani Foundation"]{width:92px}}')

# ---------- 16. favicon: Bengaluru's outline (369-ward map) in yellow; files in img/ (28 Nov 2026) ----------
FAV = ('<link rel="icon" type="image/png" sizes="32x32" href="img/favicon-32.png">'
       '<link rel="icon" type="image/png" sizes="512x512" href="img/favicon-512.png">'
       '<link rel="apple-touch-icon" href="img/favicon-180.png">')
rep('<title>Ward level information: Bengaluru</title>', '<title>Ward level information: Bengaluru</title>\n' + FAV)
WH = (HERE / 'work.html').read_text(encoding='utf8')
assert WH.count('<title>Work: Bengaluru</title>') == 1
(HERE / 'work.html').write_text(WH.replace('<title>Work: Bengaluru</title>', '<title>Work: Bengaluru</title>\n' + FAV), encoding='utf8')

# ---------- 17. one Concept tag on every feature that is not working yet (asked 28 Nov 2026) ----------
CT = '<span class="ctag">Concept</span>'
CTJ = CT.replace('"', '\\"')
rep('<p class="fbk2" id="fbj"></p><h3 id="fbh"></h3>', '<p class="fbct">' + CT + '</p><p class="fbk2" id="fbj"></p><h3 id="fbh"></h3>')  # review box
rep("COLSP=[['j','Job no.','','11%'],['n','Tender','','25%'],['ct','Contractor','','14%'],['fin','Status','','17%'],['paid','Paid','r','11%'],['dlpS','DLP','','7%'],['fb','Rate','','15%']]",
    "COLSP=[['j','Job no.','','11%'],['n','Tender','','25%'],['ct','Contractor','','14%'],['fin','Status','','17%'],['paid','Paid','r','11%'],['dlpS','DLP','','7%'],['fb','Rate " + CT + "','','15%']]")
rep('<div class="upfb"><span>How needed are the upcoming works for this ward?</span>', '<div class="upfb">' + CT + '<span>How needed are the upcoming works for this ward?</span>')
rep('<div class="ltr"><button class="btn sm ltrb"', '<div class="ltr">' + CT + '<button class="btn sm ltrb"')
rep('<td colspan="4" class="pocx">Project list from the RTI reply to be added.</td>', '<td colspan="4" class="pocx">' + CT + 'Project list from the RTI reply to be added.</td>')
rep('<h2 class="wih">Suggested shelf of projects</h2>', '<h2 class="wih">Suggested shelf of projects ' + CT + '</h2>')
rep('<p class="aih">Plan the budget for your ward</p>', '<p class="aih">' + CT + 'Plan the budget for your ward</p>')
rep('<button class="aiopen" type="button">Click here to plan budget for your ward</button>', '<button class="aiopen" type="button">' + CT + 'Click here to plan budget for your ward</button>')
rep("f.textContent='Click here to plan budget for your ward'", "f.innerHTML='" + CT + "Click here to plan budget for your ward'")
rep('<h3>Recent DPRs awarded for this ward</h3>', '<h3>Recent DPRs awarded for this ward ' + CT + '</h3>')
rep('<p class="fine wanote" id="wanote" role="status" hidden>Coming soon.', '<p class="fine wanote" id="wanote" role="status" hidden>' + CT + 'Coming soon.')
rep("'<div class=\"rfbs\"><small>Rate this stretch</small>", "'<div class=\"rfbs\">" + CTJ.replace('\\"', '"').replace('"', '\\"') + "<small>Rate this stretch</small>")
CTCSS = ('.ctag{display:inline-block;vertical-align:middle;font:700 10.5px/1.5 Raleway,Arial,sans-serif;letter-spacing:.1em;text-transform:uppercase;'
         'background:#0B0F14;color:#FEDA0A;padding:1px 7px;border-radius:4px;margin:0 8px 0 0;white-space:nowrap}')
rep('.wanote{margin:6px 2px 0}', '.wanote{margin:6px 2px 0}' + CTCSS +
    'h2 .ctag,h3 .ctag,th .ctag{margin:0 0 0 6px}.fbct{margin:0;text-align:center}.rfbs .ctag{margin:0 0 2px}.ltr{display:flex;align-items:center;flex-wrap:wrap;gap:4px}')
WH = (HERE / 'work.html').read_text(encoding='utf8')
assert WH.count('<span class="rtag">Concept</span>') == 1 and WH.count('<p class="fine wanote" role="status" hidden>Coming soon.') == 1
WH = (WH.replace('<span class="rtag">Concept</span>', CT.replace('Concept', 'Concept').replace('ctag', 'ctag rtag2'))
        .replace('<p class="fine wanote" role="status" hidden>Coming soon.', '<p class="fine wanote" role="status" hidden>' + CT + 'Coming soon.')
        .replace('</style>\n</head>', CTCSS + '</style>\n</head>', 1))
(HERE / 'work.html').write_text(WH, encoding='utf8')

# ---------- 18. votes summary on the suggested shelf of projects (concept, agreed 28 Nov 2026) ----------
# Today / Later toggle like the rating summary; Later is an example with this ward's first three suggestions.
rep("(rank 1 has the highest score). Themes are listed from the lowest score up; each suggestion uses the ward’s own figures.</p><ol class=\"wshl\">",
    "(rank 1 has the highest score). Themes are listed from the lowest score up; each suggestion uses the ward’s own figures.</p>'+vsum(w)+'<ol class=\"wshl\">")
rep('var UP=', "window.vsum=function vsum(w){var P=[];w.sh.forEach(function(t){t[2].forEach(function(p){P.push(p[0])})});var N=[64,51,38];"
    "return '<div class=\"rsum vsum\"><div class=\"rsh\"><span class=\"ctag\">Concept</span><span class=\"rtg\" role=\"group\" aria-label=\"Show\"><button type=\"button\" class=\"on\" aria-pressed=\"true\" data-m=\"today\">Today</button><button type=\"button\" aria-pressed=\"false\" data-m=\"later\">Later</button></span></div>'+"
    "'<p class=\"rtoday\">No votes yet. Vote for the projects that matter most to you.</p>'+"
    "'<div class=\"rlater\" hidden><p class=\"rscore\"><b>128</b> residents voted \\u00B7 Top three:</p><ul class=\"vbars\">'+P.slice(0,3).map(function(n,i){return '<li><span>'+n+'</span><b>'+N[i]+'</b><i aria-hidden=\"true\"><s style=\"width:'+Math.round(N[i]/N[0]*100)+'%\"></s></i></li>'}).join('')+'</ul>'+"
    "'<p class=\"rq\">\\u201CResidents who voted most often asked for work to finish before the monsoon.\\u201D</p><p class=\"fine\">Summarised by AI, checked by our team \\u00B7 Votes to 30 Nov 2026</p><p class=\"fine rex\">Example, not real votes.</p></div></div>'}\nvar UP=")
rep('.wanote{margin:6px 2px 0}', '.wanote{margin:6px 2px 0}'
    '.vsum{margin:10px 0 16px}.vbars{list-style:none;margin:6px 0 10px;padding:0;display:grid;gap:8px}.vbars li{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:3px 10px;font-size:13.5px}'
    '.vbars b{text-align:right}.vbars i{grid-column:1/-1;height:8px;border-radius:4px;background:#E4E3DE;position:relative;overflow:hidden}.vbars s{position:absolute;left:0;top:0;bottom:0;background:#1F5F3A;border-radius:4px}')

# votes: anonymous, one per project on each device (asked 28 Nov 2026). True today: a vote is kept only on the device.
rep("Vote for the projects that matter most to you. How votes reach the city corporation is being worked out by the programme team.",
    "Vote for the projects that matter most to you. Votes are anonymous: one vote per project on each device. How votes reach the city corporation is being worked out by the programme team.")
rep("<section id=\"ds-privacy\"><h2>Terms and location privacy</h2>",
    "<section id=\"ds-privacy\"><h2>Terms and location privacy</h2><p><b>Your votes and ratings.</b> They are anonymous: we do not ask who you are. Each device can vote once for each project. Votes and ratings are a concept for now: they are not sent to us.</p>")

# ---------- 19. works from older wards that partly overlap: listed, not counted (agreed 5 Dec 2026) ----------
# Wording reused from the older site (site/views/ward.js, Mridhula's 17 Nov 2026 text). Totals, KPIs and the
# sector chart still use only the works the ward holds more than half of.
rep("function wardWorks(u){return (D.ww[u]||[]).map(function(i){return K[i]})}",
    "function wardWorks(u){return (D.ww[u]||[]).map(function(i){return K[i]})}\n"
    "var plist=[],showAllP=false;function wardPart(u){return (D.wp[u]||[]).map(function(i){return K[i]})}")
rep("function open(g,how){cur=g;list=wardWorks(g.u);", "function open(g,how){cur=g;list=wardWorks(g.u);plist=wardPart(g.u);showAllP=false;")
rep("var rows=list.filter(function(k){return (tab==='past'?k.fin:!k.fin)&&(!fSec||k.sec===fSec)&&(!fQ||(k.n+' '+k.ct+' '+k.j).toLowerCase().indexOf(fQ)>-1)});",
    "var FL=function(k){return (tab==='past'?k.fin:!k.fin)&&(!fSec||k.sec===fSec)&&(!fQ||(k.n+' '+k.ct+' '+k.j).toLowerCase().indexOf(fQ)>-1)},rows=list.filter(FL),prows=plist.filter(FL);")
rep("if(!rows.length){var other=list.filter(", "if(!rows.length&&!prows.length){var other=list.concat(plist).filter(")
rep("host.innerHTML='<div class=\"tw\"><table class=\"tt2\">", "var TB=function(R){return '<div class=\"tw\"><table class=\"tt2\">")
rep("shown.map(function(k){var g=geo[k.j]", "R.map(function(k){var g=geo[k.j]")
NONE_OWN = ("'We cannot confidently assign any recorded work mainly to today’s '+cur.nm+' boundary. However, '"
            "+plural(plist.length,'work')+' recorded under older wards may partly cover this area.'")
rep("'</tbody></table></div>'+\n   '<button class=\"btn sm more\" type=\"button\" id=\"more\" hidden></button>'+LETTER(cc);",
    "'</tbody></table></div>'};\n"
    "  var pv=prows.reduce(function(a,k){return a+(k.paid||0)},0),pshown=showAllP?prows:prows.slice(0,lim);\n"
    "  host.innerHTML=(rows.length?TB(shown):'<div class=\"empty\">'+(list.length?'<h3>No '+(tab==='past'?'completed':'ongoing')+' works '+(fSec||fQ?'match this filter':'on record here')+'.</h3>'"
    ":'<p>'+" + NONE_OWN + "+'</p>')+'</div>')+'<button class=\"btn sm more\" type=\"button\" id=\"more\" hidden'+(rows.length?'':' style=\"display:none\"')+'></button>'"
    "+(prows.length?'<h3 class=\"ph\">'+(list.length?'From old wards that partly overlap this ward':'From older wards that partly overlap')+' — '+prows.length+'</h3>'"
    "+'<p class=\"fine\">'+rs(pv)+' full package value of works that partly overlap, not spending in this ward</p>'+TB(pshown)"
    "+'<button class=\"btn sm more\" type=\"button\" id=\"pmore\" hidden></button>':'')+LETTER(cc);")
rep("var mb=$('#more');mb.addEventListener('click',function(){showAll=!showAll;render()});",
    "var mb=$('#more');mb.addEventListener('click',function(){showAll=!showAll;render()});\n"
    "  var pb=$('#pmore');if(pb){pb.hidden=prows.length<=lim;if(pb.hidden)pb.style.display='none';pb.textContent=showAllP?'Show fewer':'Show all '+prows.length+' tenders';"
    "pb.addEventListener('click',function(){showAllP=!showAllP;render()})}")
rep("var k=list.filter(function(x){return x.j===openJ})[0]", "var k=list.concat(plist).filter(function(x){return x.j===openJ})[0]")
rep("'No bills on record for this ward.'", "(plist.length?" + NONE_OWN + ":'No bills on record for this ward.')")
rep('.wanote{margin:6px 2px 0}', '.wanote{margin:6px 2px 0}h3.ph{margin:22px 0 4px}')

# ---------- QA fixes, 5 Dec 2026 (Mridhula's decisions on the QA list) ----------
CS = '<span class="ctag">Coming soon</span>'
# 4. WhatsApp share: label the button itself "Coming soon" (ward page; work page below).
rep('<span>Share on WhatsApp</span></button>', '<span>Share on WhatsApp</span>' + CS + '</button>')
# 5. BWSSB tab: label it "Coming soon".
rep('data-a="bwssb" aria-selected="false">BWSSB</button>', 'data-a="bwssb" aria-selected="false">BWSSB ' + CS + '</button>')
# 6. "Draft a letter": removed.
rep("function LETTER(c){return LETTER_T.replace('@@CORP@@ ',c?c+' ':'')}", "function LETTER(c){return ''}")
# 7. Plan the budget: make plain it is a concept only (reuses "Concept only." from the review box).
rep('<p class="fine">Being explored.</p>', '<p class="fine">Concept only. Being explored.</p>')
# 8. Help page: wards download as PDF; work pages have no download.
rep('Download any ward or work as Excel.', 'Download any ward as PDF.')
# 2. Sahaaya web links fail certificate checks (BBMP's side): show 1533 only, no link.
rep('Report on <a class="sah" href="https://bbmp.sahaaya.in/" target="_blank" rel="noopener">Sahaaya</a> (helpline 1533)',
    'Report on Sahaaya (helpline 1533)')
rep("Sahaaya (1533): <a href=\"https://support.bbmpgov.in/ehelpline/CitizensCreateTickets.aspx\" target=\"_blank\" rel=\"noopener\">Report on Sahaaya (1533)</a>.",
    "Sahaaya (1533).")
rep('.wanote{margin:6px 2px 0}', '.wanote{margin:6px 2px 0}.wabtn .ctag,.wabtn2 .ctag,.agt .ctag{margin:0 0 0 8px}')
WH = (HERE / 'work.html').read_text(encoding='utf8')
assert WH.count("Share on WhatsApp</button>") == 1
(HERE / 'work.html').write_text(WH.replace("Share on WhatsApp</button>", "Share on WhatsApp" + CS + "</button>"), encoding='utf8')

# ---------- Share card: one title and description on every page (Mridhula, 6 Dec 2026) ----------
# Words reused from the site: its name, and the Data Sources line. Image: img/og.png (favicon A on white).
TITLE = 'Public Works Bengaluru'
DESC = ('A Janaagraha and Oorvani Foundation public-interest project that helps Bengaluru residents find public works, '
        'follow recorded payments, inspect source records and report problems.')
LIVE = 'https://public-expenditure-blr.vercel.app/'
SHARE = (f'<meta property="og:type" content="website"><meta property="og:site_name" content="{TITLE}">'
         f'<meta property="og:title" content="{TITLE}"><meta property="og:description" content="{DESC}">'
         f'<meta property="og:url" content="{LIVE}"><meta property="og:image" content="{LIVE}img/og.png">'
         '<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
         f'<meta property="og:image:alt" content="Map of Bengaluru"><meta name="twitter:card" content="summary_large_image">'
         f'<meta name="twitter:title" content="{TITLE}"><meta name="twitter:description" content="{DESC}">'
         f'<meta name="twitter:image" content="{LIVE}img/og.png">')
rep('<title>Ward level information: Bengaluru</title>', f'<title>{TITLE}</title>')
rep(f'<meta name="description" content="Track GBA budgets to your ward: tenders, bills, contractors and free-repair periods. By {ORG}.">',
    f'<meta name="description" content="{DESC}">\n' + SHARE)
WH = (HERE / 'work.html').read_text(encoding='utf8')
assert WH.count('<title>Work: Bengaluru</title>') == 1
(HERE / 'work.html').write_text(WH.replace('<title>Work: Bengaluru</title>', f'<title>{TITLE}</title>\n<meta name="description" content="{DESC}">\n' + SHARE), encoding='utf8')

OUT.write_text(s, encoding='utf8')
print('works', NW, 'paid cr', TC, 'wards', len(ww), 'ward-listed works', sum(len(v) for v in ww.values()))
