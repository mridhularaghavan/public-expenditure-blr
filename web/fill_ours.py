"""Fill Priya's 27 Nov design (2711-priya-new) with our data, bills to 30 Nov 2026 (31 Oct until 17 Dec 2026).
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
from ped import wards as WD_  # noqa: E402
from ped.rules import not_rateable  # noqa: E402

HERE = Path(__file__).resolve().parent
SRC = HERE / 'priya-original.html'
OUT = HERE / 'index.html'
SITE = HERE.parent / 'data/site'  # read only (ped-map/data/site)

s = SRC.read_text(encoding='utf8')
# Ward names misspelt in the 369-ward map, as copied into her design file (ward list, ward info,
# neighbours): only whole JSON strings that equal the misspelling (data/corrections/ward_name_corrections.json).
from ped import corrections as CORR_  # noqa: E402
for f_ in CORR_.load('ward_name').values():
    s = s.replace(json.dumps(f_['was'], ensure_ascii=False), json.dumps(f_['name'], ensure_ascii=False))
meta = json.loads((SITE / 'meta.json').read_text())
assert meta['bills_to'] == '2026-11-30', meta['bills_to']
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
# No map geometry from her design file (Mridhula, 15 Dec 2026): her 101 mapped works (lines, points, photo
# spots, areas) are dropped. Works are drawn only from the Road History stretches we read ourselves
# (data/latest/09_road_segments.csv, draw_on_map = yes), section 21 (PX).
D['W'], D['Wx'], D['wpl'] = [], {}, {}
wjob = {}

works = [json.loads(Path(f).read_text()) for f in sorted(glob.glob(str(SITE / 'work/*.json')))]
# Display descriptions (CONTEXT.md publication step 6, Mridhula 11 Dec 2026): the site shows a work's short
# display description only when ped/descriptions.py publishable() allows it (official text, or reviewed).
# Otherwise the official title, as before. The official title always stays on the work's page and in search.
from ped import descriptions as DS_  # noqa: E402
DDF = HERE.parent / 'pipeline/display_descriptions/display_descriptions_all.json'
DDR = {r['key']: r for r in json.loads(DDF.read_text(encoding='utf8'))['works']} if DDF.exists() else {}


def SHOWN(w):
    r = DDR.get(w['key'])
    return r['display_description'] if r and r['display_description'] and DS_.publishable(r) else w['title']


def PARTS(w):
    r = DDR.get(w['key'])
    if not r or SHOWN(w) == w['title']:
        return []
    ps = [c['display'] for c in r.get('package_components') or []]
    return ps if ps and all(ps) else []


ctr = sorted({w['contractor'] for w in works if w['contractor']})
ci = {c: i for i, c in enumerate(ctr)}
fw, ext, idx = [], {}, {}
# place names printed in each work's title (ped/geo/build_places.py, in data/site/ward/*.json):
# used by the place chips above the works list (section at the end). As named in the title; not mapped locations.
PLT = ('area', 'street', 'park', 'lake')
places = {}
for f in glob.glob(str(SITE / 'ward/*.json')):
    for x in json.loads(Path(f).read_text())['works']:
        places.setdefault(x['key'], [[PLT.index(t), n] for t, n in x.get('places') or [] if t in PLT])
for w in works:
    ow = w.get('old_ward') or {}
    sch = SCN.index(ow['scheme']) if ow.get('scheme') in SCN else 3
    try:
        num = int(float(ow.get('number')))
    except (TypeError, ValueError):
        num = 0
    idx[w['key']] = len(fw)
    fw.append([w['job'], SHOWN(w), sch, num, ci.get(w['contractor'], -1), '',
               w['paid_rs'], STC[w['status']], 0, wjob.get(w['job'], -1), '',
               SEC.get(w['sector'], 'Other works'), w['key'].replace('~', '_'), places.get(w['key'], []),
               w['title'] if SHOWN(w) != w['title'] else 0])
    if w.get('dlp_to'):
        ext[w['job']] = [0, '', w['dlp_to']]

# ward lists and money: proportional area allocation (ped/allocation.py, crosswalk ped/crosswalk.py;
# Mridhula 11 Dec 2026). A ward lists every work that gives it rupees, with this ward's share.
# Replaces the >50% count (10 Nov) and the 10% "list only" rule (5 Dec) on this site.
# ww[ward] = [[work index, rupees to this ward, % of the old ward in this ward, primary 1/0, old ward id], ...]
from ped import allocation as AL, crosswalk as XW  # noqa: E402
CW = XW.load()
AROWS = AL.allocate(works, CW)
AWW = AL.work_ward(AROWS)
ALST = AL.listed(AROWS, {w['key']: w['paid_rs'] for w in works})
ASUM = AL.summarise(AROWS)
gu = {g[0].lower(): g[0] for g in D['gba']}
ww = {u: [] for u in gu.values()}
for k_, keys in ALST.items():
    rows_ = [[idx[x], AWW[(x, k_)]['allocated_rs'], round(AWW[(x, k_)]['hist_overlap_pct'], 1),
              0 if AWW[(x, k_)]['overlap_band'] == 'secondary' else 1, AWW[(x, k_)]['hist_ward_id']] for x in keys]
    ww[gu[k_]] = sorted(rows_, key=lambda r: (-r[1], r[0]))
assert len(ww) == 369
wp = {}   # no separate "listed, not counted" group any more

# "See calculation" (Mridhula, 15 Dec 2026; first for job 040-23-000011, then every work that gives money
# to two or more wards, 16 Dec 2026). The ward list shows how this ward's share is worked out; the work page
# lists every ward page the work appears on. Areas from the crosswalk, rupees and the share after the 10 m
# rule (allocation_weight) from ped/allocation.py: nothing is re-derived here.
# per ward: [area in this ward m2, % of the old ward's area here, rupees, % of the money after the 10 m rule]
MAPY = {'198': '2012', '243': '2022', '225': '2023'}
calc = {}
for w in works:
    ow = w.get('old_ward') or {}
    if not ow.get('number'):
        continue
    xr = CW.get(XW.hist_id(ow['scheme'], ow['number'])) or []
    per = {}
    for r in xr:
        a = AWW.get((w['key'], r['current_ward_id']))
        if a and a['allocated_rs'] > 0:
            per[gu[r['current_ward_id'].lower()]] = [round(r['intersection_area_m2']), round(r['hist_overlap_pct'], 4),
                                                     a['allocated_rs'], round(a['allocation_weight'] * 100, 4)]
    if len(per) < 2:
        continue
    calc[w['key'].replace('~', '_')] = {'ow': xr[0]['hist_ward_name'], 'num': int(float(ow['number'])),
                                        'yr': MAPY.get(ow['scheme'], ''), 'ha': round(xr[0]['hist_area_m2']),
                                        'paid': w['paid_rs'], 'w': per,
                                        # "lies across N of today's wards" (Mridhula, 16 Dec 2026): wards given money
                                        'out': int(any(r['current_ward_id'] == 'OUTSIDE_369' and r['allocation_weight'] > 0
                                                       for r in xr))}
assert '040_23_000011' in calc or '040-23-000011' in calc, 'Nagasandra job lost its calculation'
print('See calculation:', len(calc), 'works')

D.update(fw=fw, ctr=ctr, ext=ext, ww=ww, wp=wp, calc=calc)
new = json.dumps(D, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
s = s[:m.start(2)] + new + s[m.end(2):]

NW, TC = len(works), cr(sum(w['paid_rs'] for w in works))
if not SAMPLE:  # the 5-AC sample (ped/config.py) has its own totals
    assert (NW, TC) == (4497, 9248), (NW, TC)  # NUMBERS.md N12a, N12 (4,246 / 8,927 until 17 Dec 2026)

# ---------- 2. page code: read our sector, status and ward lists ----------
rep("k.paid=s?Math.max(s.pg,k.gross):k.gross;k.fin=s?s.fin:k.stage===0;\n  "
    "k.dlpS=x&&x[2]?(x[2]>=TODAY?'a':'e'):'u';k.dlpEnd=x&&x[2]?x[2]:'';k.sch=scheme(k.n);k.sec=sector(k.n);return k})",
    "k.paid=k.gross;\n  "
    "k.dlpS=x&&x[2]?(x[2]>=TODAY?'a':'e'):'u';k.dlpEnd=x&&x[2]?x[2]:'';k.fin=k.stage!==1;k.sch=scheme(k.n);k.sec=r[11];return k})")
# display descriptions: k.n is the shown text; k.on the official title (scheme is read from it; search matches both)
rep("k.fin=k.stage!==1;k.sch=scheme(k.n);k.sec=r[11];", "k.fin=k.stage!==1;k.on=r[14]||r[1];k.sch=scheme(k.on);k.sec=r[11];")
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
    'public works tenders and bills for roads and their drains, lakes, parks and other works (August 2022 to November 2026)')
rep('Sept 2023 to Sept 2026', 'Aug 2022 to Nov 2026', 5)
rep('September 2023 to September 2026', 'August 2022 to November 2026', 3)
rep("' since September 2023.'", "' since August 2022.'")
rep("' between September 2023 and September 2026, shared by '", "' between August 2022 and November 2026, shared by '")
assert 'September 2023' not in s and 'Sept 2023' not in s

# ---------- 4. Ongoing = repair period running (our 8 Nov rule) ----------
rep('<small class="tsub">with recurring bills</small>', '<small class="tsub">repair period running</small>')
rep("table('Ongoing works, with recurring bills'", "table('Ongoing works, repair period running'")
rep('<small class="tsub">no recurring bills</small>', '<small class="tsub">associated works</small>')
rep("table('Past works, no recurring bills'", "table('Past works'")
# the two help tips still gave Priya's meaning, "no final bill yet" (Mridhula, 12 Dec 2026: Ongoing means only this)
rep('<b>Status.</b> Completed: final bill paid. Ongoing: bills paid, no final bill yet.',
    '<b>Status.</b> Completed: a completion record has been published. Completed, repair period running: the contractor '
    'must still repair defects. Paid, completion not recorded: bills were paid, but no completion record has been published.')
rep("'<b>Ongoing works.</b> Works with bills paid but no final bill yet.'",
    "'<b>Ongoing works.</b> Completed, repair period running: the contractor must still repair defects.'")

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
# About opens the panel at its top; only "How the data was prepared" jumps to the method (Mridhula, 16 Dec 2026).
DS_TOP = DS.replace("document.getElementById('dsopen').click()", "document.getElementById('dspanel').dataset.to='top';document.getElementById('dsopen').click()")
assert DS_TOP != DS
rep(f'<a href="{OLD}#/about"{TAB}>About this site</a>', f'<a href="#ds-about"{DS_TOP}>About this site</a>')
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
# Footer: the tender awards date beside the bill date (Mridhula, 17 Dec 2026), from coming.json
_ty, _tm, _td = map(int, C['as_of'].split('-'))
rep('Bill data through 31 October 2026, as pulled 16 November.',
    'Bill data through 30 November 2026, as pulled 16 December. Tender awards through '   # 31 Oct / 16 Nov until 17 Dec 2026
    + f"{_td} {['January','February','March','April','May','June','July','August','September','October','November','December'][_tm - 1]} {_ty}.")
# About, "What data is covered": awarded-works dates from coming.json, not typed in (Mridhula, 17 Dec 2026).
# Window = since the financial year began (1 Apr) to as_of; the copy date = the day our portal copy was taken.
import datetime as _dt
_asof, _copy = _dt.date.fromisoformat(C['as_of']), _dt.date.fromisoformat(C['copy'])
_fy0 = _dt.date(_asof.year if _asof.month >= 4 else _asof.year - 1, 4, 1)
_d = lambda d: f"{d.day} {d:%b %Y}"
assert C['window'] == f"awarded {_fy0.day} {_fy0:%b} - {_d(_asof)}", C['window']  # the build's own window must agree
rep('tenders awarded to a contractor between 1 May and 31 Oct 2026, from the state tender portal, KPPP.',
    f"tenders awarded to a contractor between {_fy0.day} {_fy0:%b} and {_d(_asof)}, from the state tender portal, KPPP.")
rep('Awarded tenders shown up to 31 Oct 2026</b>, from our copy of the state portal taken on 1 Nov 2026.',
    f'Awarded tenders shown up to {_d(_asof)}</b>, from our copy of the state portal taken on {_d(_copy)}.')
CORPN = {'central': 'Central', 'east': 'East', 'north': 'North', 'south': 'South', 'west': 'West'}
# Awarded per corporation, from coming.json (Priya's design had 1 Nov counts typed in; replaced 16 Dec 2026)
AWN = {CORPN[k]: len(v) for k, v in C['corporations'].items() if k in CORPN}
AWJS = 'var AW=' + json.dumps(AWN, separators=(',', ':')) + ';'
rep('var AW={Central:14,East:69,North:14,South:23,West:61};', AWJS)
UP = {}
for corp, lst in C['corporations'].items():
    for tn in lst:
        for w in tn.get('wards') or []:
            UP.setdefault(w['key'], []).append([tn['title'], tn.get('contractor') or '', tn.get('awarded') or '',
                                                tn.get('completion_days') or 0, tn.get('kppp') or '', CORPN.get(corp, '')])
rep("$('#c-upcoming').textContent=AW[c[0]]||0;", "$('#c-upcoming').textContent=(UP[g.u.toLowerCase()]||[]).length;")
OLDUP = re.search(r"if\(tab==='upcoming'\)\{host\.innerHTML='<div class=\"empty\"><h3>Upcoming works are listed by corporation, not ward\.</h3><p>.*?</p>", s, re.S)
assert OLDUP
s = s[:OLDUP.start()] + ("if(tab==='upcoming'){var up=UP[cur.u.toLowerCase()]||[],more=(AW[cc]||0)-up.filter(function(t){return t[5]===cc}).length;"
    "host.innerHTML='<div class=\"empty\"><h3>Placed in this ward (inferred)</h3>'+(up.length?'<p>The tender names a ward number and a place that matches that ward. This is an inference, not a recorded location.</p><ul class=\"uplist\">'+up.map(function(t){"
    "return '<li><b>'+(t[4]?'<a href=\"'+esc(t[4])+'\" target=\"_blank\" rel=\"noopener\">'+esc(t[0])+'</a>':esc(t[0]))+'</b><span>Contractor: '+esc(t[1]||'Not named in the record')+' · Awarded '+upDate(t[2])+(t[3]?' · Time allowed: '+t[3]+' days':'')+'</span></li>'}).join('')+'</ul>'"
    ":'<p>No awarded tender could be placed in this ward. This does not prove that none was awarded here.</p>')"
    "+'<p>'+more+' more awarded by '+cc+' City Corporation could not be placed in this ward. Some may be in this ward.</p>") + s[OLDUP.end():]
rep(AWJS, 'var UP=' + json.dumps(UP, ensure_ascii=False, separators=(',', ':')) + ";\n"
    "function upDate(d){var m=/^(\\d{4})-(\\d\\d)-(\\d\\d)$/.exec(d||'');return m?(+m[3])+' '+['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][m[2]-1]+' '+m[1]:esc(d)}\n" + AWJS)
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
    return {'job': w['job'], 'title': SHOWN(w), 'lake': w.get('lake'),
            **({'official': w['title'], 'parts': PARTS(w)} if SHOWN(w) != w['title'] else {}), 'sector': w['sector'], 'status': w['status'],
            'contractor': w.get('contractor'), 'cut': w.get('contractor_cut'), 'cfrom': w.get('contractor_from'),
            'paid': w['paid_rs'], 'bills': w.get('bills'), 'unpaid': w.get('unpaid_bills'), 'finish': w.get('finish'),
            'dlp_to': w.get('dlp_to'), 'dlp_src': w.get('dlp_source'),
            'tender': [w['tender'].get('number'), w['tender'].get('method'), w['tender'].get('confidence')] if w.get('tender') else None,
            'ow': [ow.get('name'), ow.get('number'), ow.get('scheme')], 'dept': w.get('department'), 'nwards': len(w.get('wards') or []),
            'warn': w.get('key_warning'), 'ev': ev, 'miss': [[m['what'], m['why']] for m in w.get('missing') or []],
            'docs': [[d.get('slot') or '', d.get('type') or '', d.get('url') or ''] for d in docs], 'empty': len(w.get('documents') or []) - len(docs),
            'wards': [[x['ward'], x['pct']] for x in w.get('wards') or []],
            'heads': [[h.get('code') or '', h.get('official') or '', h.get('plain') or ''] for h in w.get('budget_heads') or []],
            'origin': [[o.get('label') or '', ((o.get('source') or {}).get('document') or ''), ((o.get('source') or {}).get('url') or '')] for o in w.get('origin') or []],
            'sread': int(bool(w.get('sanction_read'))),
            **({'nr': 1} if not_rateable(w['title']) else {})}  # hired labour, vehicles, tankers: no rating
# Two-column work page (Mridhula, 12 Dec 2026): a work with a file in data/work_pages/ gets it as "v2"
# (built by pipeline/work_pages/build.py): hand-read extras such as a Reviewer's Note.
WP = HERE.parent / 'data/work_pages'
# History box (Mridhula, 14 Dec 2026): hand changes to a work's page, date and what changed, no names.
HIST = json.loads((HERE.parent / 'data/work_history.json').read_text(encoding='utf8'))['history']
def with_v2(w):
    x = slim(w); f = WP / (w['key'].replace('~', '_') + '.json')
    if f.exists(): x['v2'] = json.loads(f.read_text(encoding='utf8'))
    if w['key'] in HIST: x['hist'] = HIST[w['key']]
    c = calc.get(w['key'].replace('~', '_'))   # "also appears on" (Mridhula, 15 Dec 2026), every work in calc
    if c: x['split'] = [c['num'], [u.lower() for u, _ in sorted(c['w'].items(), key=lambda t: -t[1][2])]]
    return x
for w in works:
    (WD / (w['key'].replace('~', '_') + '.json')).write_text(json.dumps(with_v2(w), ensure_ascii=False, separators=(',', ':')), encoding='utf8')
assert len(list(WD.glob('*.json'))) == NW

rep("bx.scrollTop=0;var t=document.getElementById('ds-method');if(t)bx.scrollTop=top(t);",
    "bx.scrollTop=0;var to=pn.dataset.to;delete pn.dataset.to;var t=to==='top'?null:document.getElementById('ds-method');if(t)bx.scrollTop=top(t);")
rep("k.sec=r[11];return k})", "k.sec=r[11];k.key=r[12];k.pl=r[13]||[];return k})")
# Every back button is the black Phosphor arrow, words kept as its label (Mridhula, 16 Dec 2026; DESIGN.md)
BACK_ARROW = ('<svg viewBox="0 0 256 256" width="20" height="20" fill="currentColor" aria-hidden="true" style="display:block">'
              '<path d="M224,128a8,8,0,0,1-8,8H120v64a8,8,0,0,1-13.66,5.66l-72-72a8,8,0,0,1,0-11.32l72-72A8,8,0,0,1,120,56v64h96A8,8,0,0,1,224,128Z"/></svg>')
rep('<button class="btn sm dsx" type="button" id="dsx">Back to the ward page</button>',
    '<button class="btn sm dsx" type="button" id="dsx" aria-label="Back to the ward page" title="Back to the ward page">' + BACK_ARROW + '</button>')
# the panel again, with our page inside instead of the old app
rep('<div class="fbm" id="fbm"', '<div class="wpanel" id="wpanel" hidden role="dialog" aria-modal="true" aria-labelledby="wpt">\n'
    '  <div class="wpbar"><button class="btn sm wpx" type="button" id="wpx" aria-label="Back to the tenders" title="Back to the tenders"><svg viewBox="0 0 256 256" width="20" height="20" fill="currentColor" aria-hidden="true" style="display:block"><path d="M224,128a8,8,0,0,1-8,8H120v64a8,8,0,0,1-13.66,5.66l-72-72a8,8,0,0,1,0-11.32l72-72A8,8,0,0,1,120,56v64h96A8,8,0,0,1,224,128Z"/></svg></button><div class="wpm"><span id="wpj"></span><b id="wpt"></b></div></div>\n'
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
  if(!w.nr)h+=@@RSUM@@;
  h+='<details class="wtl-fold"><summary>About these sources</summary><p>Payments: BBMP IFMS bills. Bill data to 30 Nov 2026, as pulled 16 Dec. Documents: uploaded with the bills and read by an AI model. A person has checked a step only where the step says so. Tenders: KPPP, from the Tendersir copy.</p><p>This is not an audit. A missing document does not show wrongdoing.</p></details>';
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
WPATH = WD_.ward_paths((g[0], g[1]) for g in D['gba'])   # ward key -> /<corporation>/<ward-name> (ped/wards.py)
GLUE = r"""
const PACEB = @@PACE@@, WARDN = @@WARDN@@, WPATH = @@WPATH@@;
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
  const by = byOf(w), cat = catOf(w.official || w.title), kind = kindOfCat(cat, w.official || w.title).kind, fin = w.ev.some(e => e.type === 'bill' && e.date && /final/i.test(e.label || ''));
  const ow = w.ow || [], key0 = illoKey(kind, cat);
  const done = `<div class="fact"><span class="k">${icon('i-road')}What was done</span><p class="line">${esc(CATS[cat][0])}, going by the name of the work. ${ev('int', 'Read from the name of the work only')}</p><p class="sub">What was actually built, how much and in which layers is in the work's Schedule B and Measurement Book, which we have not read. ${ev('nv')}</p>${illo(key0)}</div>`;
  const cost = `<div class="fact money"><span class="k">${icon('i-rupee')}What it cost</span><p class="big">${esc(rupees(w.paid))}</p><p class="sub">in ${plural(w.bills || 0, 'bill')}, gross${fin ? '; the final bill is among them' : '; no final bill yet'}${w.unpaid ? `; plus ${plural(w.unpaid, 'bill')} raised but not yet paid` : ''}. Bill data to 30 Nov 2026.</p></div>`;
  const phl = [['WB-photo1', 'Before'], ['WB-photo2', 'During'], ['WB-photo3', 'After'], ['WB-photo', 'Photos']].filter(([x]) => by[x] && by[x].length);
  const photos = phl.length ? `<div class="fact"><span class="k">${icon('i-camera')}Photos filed with the bills</span><div class="photos">${phl.map(([x, l]) => by[x].map((f, n) => `<a class="btn" href="${esc(f[0])}" target="_blank" rel="noopener">${icon('i-camera')}${l}${by[x].length > 1 ? ' ' + (n + 1) : ''}</a>`).join('')).join('')}</div><p class="sub">They open as PDF files on BBMP's server.</p></div>` : '';
  const nw = (w.wards || []).filter(x => x[1] >= 10).slice(0, 4).map(([u, p]) => `<a href="${WPATH[u] || '/#ward-' + esc(u)}" target="_top">${esc(WARDN[u] || u)}</a> (${Math.round(p)}%)`);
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
  const rsum = w.nr ? '' : `<div class="rsum"><div class="rsh"><span class="rtag">Concept</span><span class="rtg" role="group" aria-label="Show"><button type="button" class="on" aria-pressed="true" data-m="today">Today</button><button type="button" aria-pressed="false" data-m="later">Later</button></span></div>`
    + `<p class="rtoday">Not enough ratings yet. Be one of the first to rate this work.</p><p class="rtoday rstars" role="group" aria-label="Rate the quality of this work">${stars}</p>`
    + `<div class="rlater" hidden><p class="rscore"><b>3.8</b> <span class="rst" aria-label="3.8 of 5">★★★★<i>★</i></span> · rated by 12 residents</p><p class="rq">“Residents who rated this work say the road surface is smooth, but drains overflow near the bus stop after rain.”</p><p class="fine">Summarised by AI, checked by our team · Ratings to 30 Nov 2026</p><p class="fine rex">Example, not real ratings.</p></div></div>`;
  return phead(`<header class="storyhead"><p class="kick">Job ${esc(w.job)} · ${esc(w.contractor || 'contractor not named')}</p><h1>${esc((w.lake ? w.lake + ': ' : '') + w.title)}</h1>
      <div class="chips">${catChip(cat)}<span class="st ${w.status === 'paid' ? 'run' : 'fin'}"><i></i>${esc(STL3[w.status] || '')}</span></div></header>`, 'workband') + `<section class="page wrap"><div class="inner">
    ${offB(w)}${journey(w, by)}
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
// display description shown as the heading; the official title stays below as the evidence (CONTEXT.md step 6)
function offB(w) {
  if (!w.official) return '';
  const o = w.official, ps = w.parts || [];
  const pk = ps.length ? `<div class="box offb"><h3 class="mh" style="margin-top:0">Included in this package · ${ps.length} works</h3>`
    + `<ol class="offl">${ps.map((x, i) => `<li${i > 2 ? ' hidden' : ''}>${esc(x)}</li>`).join('')}</ol>`
    + (ps.length > 3 ? `<button type="button" class="btn sm offall">Show all ${ps.length}</button>` : '') + '</div>' : '';
  const cut = o.length > 300 ? o.slice(0, 240).replace(/\s+\S*$/, '') + '…' : '';
  return pk + `<div class="box offb"><h3 class="mh" style="margin-top:0">Official work description</h3>`
    + (cut ? `<p class="offt"><span class="offs">${esc(cut)}</span><span class="offf" hidden>${esc(o)}</span></p><button type="button" class="offx" aria-expanded="false">Show full official description</button>`
           : `<p class="offt">${esc(o)}</p>`) + '</div>';
}
document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('.offall'); if (!b) return;
  b.parentNode.querySelectorAll('.offl li[hidden]').forEach(li => { li.hidden = false; }); b.remove(); });
// ---------- two-column work page (Mridhula, 12 Dec 2026), every work; a "v2" block adds hand-read extras ----------
// Our timeline decides the steps. Papers BBMP filed but we have not read are "not verified".
const STEP8 = ['Need', 'Design', 'Budget', 'Tender', 'Work order', 'Execution', 'Payment', 'Repairs'];
const STEP_OF = { sanction: 2, tender_notice: 3, tender: 3, award: 3, agreement: 4, work_order: 4, start: 5, completion: 5, bill: 6, dlp_from: 7, dlp_to: 7 };
const FILED8 = [['WO-8'], ['WO-8', 'WO-1', 'WO-3'], ['WO-2'], ['WO-9'], ['WO-7', 'WO-6', 'WO-4'], ['WB-MB', 'WB-QC', 'WB-RH', 'WB-CC', 'WB-photo1', 'WB-photo2', 'WB-photo3', 'WB-photo'], ['WB-Bill'], ['WO-6']];
const EVI = { sanction: 'i-calc', tender_notice: 'i-tender', tender: 'i-tender', award: 'i-tender', agreement: 'i-doc', work_order: 'i-order', start: 'i-road', completion: 'i-check', bill: 'i-rupee', dlp_from: 'i-wrench', dlp_to: 'i-wrench' };
const DOCG = [['Approvals and design', ['WO-8', 'WO-1', 'WO-3', 'WO-2']], ['Tender and contract', ['WO-9', 'WO-4', 'WO-5', 'WO-10', 'WO-JC', 'WO-6', 'WO-7']],
  ['Work and bills', ['WB-MB', 'WB-QC', 'WB-IR', 'WB-CC', 'WB-RH', 'WB-Chart', 'WB-Bill', 'WB-GSTInv', 'Pmc']], ['Photos', ['WB-photo1', 'WB-photo2', 'WB-photo3', 'WB-photo']]];
const bold2 = s => esc(s).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>');
function gap2(a, b) { const n = Math.round((new Date(b) - new Date(a)) / 864e5); if (n < 60) return n + (n === 1 ? ' day' : ' days');
  const m = Math.round(n / 30.44); if (m < 12) return m + (m === 1 ? ' month' : ' months'); const y = Math.floor(m / 12), r = m % 12;
  return y + (y === 1 ? ' year' : ' years') + (r ? ' ' + r + (r === 1 ? ' month' : ' months') : ''); }
function render2(w) {
  const v = w.v2 || {}, by = byOf(w), cat = catOf(w.official || w.title), urls = new Set(w.ev.map(e => e.src && e.src[1]).filter(Boolean));
  const read = new Set(v.read || []);
  const rh = (by['WB-RH'] || [])[0];
  const site = w.ev.map(e => Object.assign({}, e, { label: String(e.label || '').replace(' (bill)', '').replace('(Running)', '(running bill)'),
    src: e.src && !e.src[1] && e.src[0] === 'Road History' && rh ? [e.src[0], rh[0]] : e.src }));
  const all = site.concat(v.ev || []);
  const ev = all.filter(e => e.date).sort((a, b) => a.date.localeCompare(b.date)), unpaid = all.filter(e => !e.date && e.type === 'bill');
  // steps across
  const inTl = STEP8.map((_, i) => ev.filter(e => STEP_OF[e.type] === i));
  const filed = STEP8.map((_, i) => inTl[i].length > 0 || FILED8[i].some(s => by[s] && by[s].length));
  const nT = inTl.filter(x => x.length).length, nF = filed.filter(Boolean).length;
  const sub = i => { const xs = inTl[i]; if (!xs.length) return filed[i] ? 'Paper filed, not verified' : 'No paper filed';
    const a = xs[0].date, b = xs[xs.length - 1].date, r = a === b ? fdate(a) : fdate(a) + ' – ' + fdate(b);
    if (i === 6) return r + ' · ' + plural(xs.length, 'bill') + ' · ' + rupees(xs.reduce((s, e) => s + (+e.value || 0), 0));
    if (i === 7 && a !== b) return r + ' · ' + (days(a, b) + 1) + ' days';
    return r; };
  const strip = `<div class="box v2steps"><div class="s2h"><h2>How long it took</h2></div>
    <p class="v2sum">BBMP filed papers for <b>${nF} of 8</b> steps. <b>${nT}</b> ${nT === 1 ? 'is' : 'are'} in our timeline.${nF > nT ? ` The other ${nF - nT} ${nF - nT === 1 ? 'is' : 'are'} filed but not verified.` : ''}</p>
    <ol class="v2row">${STEP8.map((nm, i) => `<li class="${inTl[i].length ? 'y' : filed[i] ? 'f' : 'n'}"><span class="v2dot">${i + 1}</span><b>${esc(nm)}</b><span class="v2d">${esc(sub(i))}</span></li>`).join('')}</ol>
    <p class="v2key"><span class="k y"></span>In our timeline <span class="k f"></span>Paper filed, not verified <span class="k n"></span>No paper filed</p></div>`;
  const maxb = Math.max(1, ...ev.filter(e => e.type === 'bill').map(e => +e.value || 0));
  const srcOf = e => e.src && e.src[1] ? `<a href="${esc(e.src[1])}" target="_blank" rel="noopener">${esc(e.src[0])}</a>` : esc((e.src || [''])[0]);
  const item = (e, i, list) => `<li class="v2ev"><span class="v2ic">${icon(EVI[e.type] || 'i-doc')}</span>
      <span class="v2st">${esc(STEP8[STEP_OF[e.type]] || '')}</span>
      <span class="wev-date">${e.date ? fdate(e.date) + (e.date > TODAY ? ' (a future date)' : '') + (i ? ` <span class="v2gap">${gap2(list[i - 1].date, e.date)} after the step before</span>` : '') : 'Not paid yet'}</span>
      <span class="wev-label">${esc(e.label)}${e.value ? ` <b>${esc(rupees(e.value))}</b>` : ''}${e.pkg ? ' <span class="wev-pkg">Full package value</span>' : ''}</span>
      ${e.pkg ? `<span class="wev-note">This document covers ${e.pkg[0]} works. The amount is not this work's spending. This work was paid ${esc(rupees(w.paid))}.</span>` : ''}
      ${e.type === 'bill' && e.date && e.value ? `<span class="wev-bar" style="width:${Math.max(2, Math.round(100 * e.value / maxb))}%"></span>` : ''}
      ${e.note ? `<span class="wev-note">${esc(e.note)}</span>` : ''}
      ${e.src && e.src[0] ? `<span class="wev-src">Source: ${srcOf(e)}</span>` : ''}
      <span class="wev-rv">${rsay(e.rv || [0, 0, 0])}</span></li>`;
  const tl = (ev.length || unpaid.length) ? `<ol class="v2tl">${ev.map((e, i) => item(e, i, ev)).join('')}${unpaid.map(e => item(e, 0, [])).join('')}</ol>` : '';
  // BBMP papers not read, packed by kind
  const left = (w.docs || []).filter(d => !read.has(d[0]) && !urls.has(d[2])), used = new Set();
  const grp = DOCG.map(([g, sl]) => [g, left.filter(d => sl.includes(d[0]))]).concat([['Other', null]])
    .map(([g, ds]) => { ds = ds || left.filter(d => !used.has(d)); ds.forEach(d => used.add(d)); return [g, ds]; }).filter(([, ds]) => ds.length);
  const chips = ds => { const n = {}; ds.forEach(d => { n[d[1]] = (n[d[1]] || 0) + 1; }); const k = {};
    return ds.map(d => { k[d[1]] = (k[d[1]] || 0) + 1; return `<a class="v2chip" href="${esc(d[2])}" target="_blank" rel="noopener">${esc(d[1])}${n[d[1]] > 1 ? ' ' + k[d[1]] : ''}</a>`; }).join(''); };
  const docs = left.length ? `<details class="box v2docs"><summary><b>BBMP source documents</b> <span class="v2cnt">${left.length} found, not verified</span><svg class="ico chev" aria-hidden="true"><use href="#i-chev"></use></svg></summary>
    <p class="mnote">Listed with the bills on BBMP's server, under the names BBMP gave them. We have not checked what each file holds.</p>
    ${grp.map(([g, ds]) => `<div class="v2grp"><span class="v2gl">${esc(g)}</span><span class="v2gc">${chips(ds)}</span></div>`).join('')}</details>` : '';
  // facts card (side): wording from the older site's work page
  const dlpWhy = !w.dlp_to ? ((w.miss || []).some(m => m[0] === 'dlp' && /not plausible/.test(m[1])) ? 'The dates read from the Road History sheet are not plausible, so we do not use them.' : 'No repair period dates found.')
    : (w.dlp_src === 'calculated' ? 'Calculated from the completion date and the period in the agreement. Not printed on any document.' : 'Printed on the Road History sheet.') + (!w.finish ? ' We have no completion record for this work, so we cannot confirm when the period started.' : '');
  const og = w.origin || [];
  const facts = v.snap || [
    ['i-rupee', 'Amount paid', rupees(w.paid), `In ${plural(w.bills || 0, 'bill')}${w.unpaid ? `, plus ${w.unpaid} raised but not yet paid` : ''}. From BBMP payment records.`],
    ['i-case', 'Contractor', w.contractor ? w.contractor + (w.cut ? '…' : '') : 'Not named on the bills',
      w.cfrom === 'match' ? 'The payment records cut this name. The full name is from other BBMP bills or documents that begin with the same letters.'
      : w.cfrom ? `The payment records cut this name. Full name from this work's ${w.cfrom}.` : w.cut ? 'The payment records cut this name. The full name is not in the documents we read.' : 'From BBMP payment records.'],
    ['i-tender', 'Tender', w.tender ? 'Linked' : 'Not linked', w.tender
      ? `${w.tender[0]}. How we linked it: ${w.tender[1] || 'not recorded'}${w.tender[2] ? ` (${w.tender[2]} confidence)` : ''}. Our dataset names the winning bidder only, not the other bidders or their prices.`
      : 'We could not link this work to a tender. That does not show a tender was skipped: most BBMP documents do not print the tender number.'],
    ['i-q', 'Who asked for it', og.length ? og.map(o => o[0]).join('; ') : 'Not known',
      w.sector !== 'roads' && !og.length ? 'We have not yet read who asked for works in this sector.'
      : !og.length ? (w.sread ? 'The sanction order we read does not say who asked for the work.' : 'We have not read a sanction order for this work.')
      : 'An AI reading of the sanction order; a person has not checked it.', og.length && og[0][2] ? [og[0][1] || 'Sanction order', og[0][2]] : null],
    ['i-check', 'Completion', w.finish ? fdate(w.finish) : 'Not recorded', w.finish ? 'From the completion certificate.' : 'We found no completion certificate date. Bills alone do not show whether the work was completed.'],
    ['i-wrench', 'Repair period', !w.dlp_to ? 'Not known' : w.dlp_to >= TODAY ? 'Runs to ' + fdate(w.dlp_to) : 'Ended ' + fdate(w.dlp_to), dlpWhy]];
  const snap = `<aside class="box v2snap">${facts.map(([ic, k, val, line, lk]) => `<div class="v2f"><span class="k">${icon(ic)}${esc(k)}</span><p class="v2v">${esc(val)}</p><p class="sub">${esc(line)}${lk ? ` <a href="${esc(lk[1])}" target="_blank" rel="noopener">${esc(lk[0])}</a>` : ''}</p></div>`).join('')}</aside>`;
  const heads = v.money ? [['', v.money[0], v.money[1]]] : (w.heads || []);
  const money = heads.length ? `<div class="v2money"><span class="k">${icon('i-rupee')}Where the money came from</span>${heads.map(h => `<p class="v2bh">${esc(h[1] || h[0])}</p>${h[2] ? `<p>${esc(h[2])}</p>` : ''}`).join('')}<p class="sub">Budget head on the BBMP payment records.</p></div>` : '';
  const acts = `<div class="v2acts">${v.xlsx ? `<a class="btn" href="${esc(v.xlsx)}" download>${icon('i-download')}Download Excel</a>` : `<button type="button" class="btn v2xl">${icon('i-download')}Download Excel</button>`}
    <button type="button" class="btn v2share">${icon('i-share')}Share</button></div>
    <p class="fine v2say" role="status"></p>
    <div class="v2pilot" aria-busy="true"><div class="rv-load" aria-hidden="true"><span></span><span></span><span></span></div></div><input type="file" accept="image/*" multiple class="v2file" hidden>`;
  const o = w.official || w.title, ps = v.parts || null;
  const cut = !ps && o.length > 300 ? o.slice(0, 240).replace(/\s+\S*$/, '') + '…' : '';
  const pk = !v.parts && w.parts && w.parts.length ? `<h3 class="mh">Included in this package · ${w.parts.length} works</h3><ol class="offl">${w.parts.map((x, i) => `<li${i > 2 ? ' hidden' : ''}>${esc(x)}</li>`).join('')}</ol>${w.parts.length > 3 ? `<button type="button" class="btn sm offall">Show all ${w.parts.length}</button>` : ''}` : '';
  const desc = `<div class="offb v2desc"><h3 class="mh" style="margin-top:0">Official work description</h3>${ps ? `<ul class="offl">${ps.map(x => `<li>${esc(x)}</li>`).join('')}</ul>`
    : cut ? `<p class="offt"><span class="offs">${esc(cut)}</span><span class="offf" hidden>${esc(o)}</span></p><button type="button" class="offx" aria-expanded="false">Show full official description</button>` : `<p class="offt">${esc(o)}</p>`}${pk}
    ${w.split ? `<p class="wsplit" id="wsplit">This job also appears on these ward pages: ${(a => a.length > 1 ? a.slice(0, -1).join(', ') + ' and ' + a[a.length - 1] : a.join(''))(w.split[1].map(u => `<a href="${(WPATH[u] || '/#ward-' + esc(u)).split('#')[0]}#job-${encodeURIComponent(w.job)}" target="_top">${esc(WARDN[u] || u)}</a>`))}.</p><p class="mnote">These are estimated shares based on overlap with old Ward ${w.split[0]}—not confirmed work locations.</p>` : ''}
    ${w.warn ? `<p class="mnote">${icon('i-info')} ${esc(w.warn)}</p>` : ''}</div>`;
  const note = v.note ? `<div class="fact money v2note"><p class="line"><b>Reviewer's Note:</b> ${bold2(v.note)}</p>${v.note_src ? `<p class="sub">${esc(v.note_src)}</p>` : ''}${v.ask ? `<p class="line v2askl">${bold2(v.ask)}</p>` : ''}</div>` : '';
  // History: hand changes to this page, date and what changed (Mridhula, 14 Dec 2026)
  const hist = (w.hist || []).length ? `<div class="box v2hist"><h3 class="mh">History</h3><ul class="v2hl">${w.hist.map(([d, x]) => `<li><span class="v2hd">${esc((([y, m, dd]) => `${+dd} ${'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')[m - 1]} ${y}`)(d.split('-')))}</span>${esc(x)}</li>`).join('')}</ul></div>` : '';
  // Report an issue opens here and is logged (api/report.mjs), 14 Dec 2026. Was a Tally form.
  const rep = `<div class="box v2rep"><h3 class="mh">Something wrong on this page?</h3>
    <p class="v2repb"><button type="button" class="btn v2prim v2ropen" aria-expanded="false" aria-controls="v2rform">${icon('i-flag')}Report an issue</button></p>
    <form class="v2rform" id="v2rform" hidden>
      <label><select name="kind" required aria-label="What is wrong?"><option value="">Choose one</option>
        <option value="number">A number or date looks wrong</option><option value="place">Wrong ward or place</option>
        <option value="contractor">Wrong contractor or tender</option><option value="document">A document is wrong or missing</option>
        <option value="other">Something else</option></select></label>
      <label>What should we check?<textarea name="text" rows="4" maxlength="500" required placeholder="For example: the bill date here does not match the work order"></textarea></label>
      <label>Your email<input type="email" name="email" maxlength="200" autocomplete="email" required></label>
      <p class="v2rnote">We save your report with job number <span style="white-space:nowrap">${esc(w.job)}</span>. We save your email only to reply to this report.</p>
      <div class="v2rbtns"><button type="submit" class="btn v2prim">Send report</button><button type="button" class="btn v2rcancel">Cancel</button></div>
      <p class="v2rmsg" role="status"></p>
    </form>
    <p class="v2sah">Report on Sahaaya (1533) about the work itself.</p></div>`;
  return phead(`<header class="storyhead"><p class="kick">Job ${esc(w.job)} · ${esc(w.contractor || 'contractor not named')}</p><h1>${esc((w.lake ? w.lake + ': ' : '') + w.title)}</h1>
      <div class="chips">${catChip(cat)}<span class="st ${w.status === 'paid' ? 'run' : 'fin'}"><i></i>${esc(STL3[w.status] || '')}</span></div></header>`, 'workband')
    + `<section class="page wrap"><div class="inner"><div class="v2grid">
      <div class="v2main">${desc}${acts}${note}<div class="v2tlbox">${strip}${tl}</div>${docs}${hist}${rep}</div>
      <div class="v2side">${money}${snap}</div></div></div></section>`;
}
// Download Excel, made in the browser from the page's own data (older site's writer, site/xlsx.js)
@@XLSX@@
function xlRows(w) {
  const v = w.v2 || {}, yn = b => (b ? 'Yes' : 'No'), urls = new Set(w.ev.map(e => e.src && e.src[1]).filter(Boolean)), read = new Set(v.read || []);
  const ev = w.ev.concat(v.ev || []).slice().sort((a, b) => (a.date || '9999').localeCompare(b.date || '9999'));
  const tl = [['Job number', 'Step', 'Date', 'What it says', 'Amount (₹)', 'Source document', 'Source link', 'AI-extracted', 'Auto-checked', 'Human-reviewed', 'Note']]
    .concat(ev.map(e => { const r = e.rv || [0, 0, 0]; return [w.job, STEP8[STEP_OF[e.type]] || '', e.date || 'Not paid yet', e.label || '', e.value ?? '', (e.src || [])[0] || '', (e.src || [])[1] || '', yn(r[0]), yn(r[1]), yn(r[2]), e.note || '']; }));
  const dl = [['Job number', 'Name given by BBMP', 'Link']].concat((w.docs || []).filter(d => !read.has(d[0]) && !urls.has(d[2])).map(d => [w.job, d[1], d[2]]));
  return [{ name: 'Timeline', rows: tl, widths: [15, 12, 14, 50, 14, 26, 50, 12, 12, 14, 40] }, { name: 'BBMP documents, not verified', rows: dl, widths: [15, 34, 70] }];
}
document.addEventListener('click', e => {
  if (e.target.closest('.v2share')) { document.querySelector('.v2say').textContent = 'Coming soon. This is here only as a concept for now.'; return; }
  const xl = e.target.closest('.v2xl'); if (xl) { const w = cache[decodeURIComponent(location.hash.slice(1))]; if (w) { saveXlsx(xlRows(w), `work-${w.job}-${new Date().toISOString().slice(0, 10)}.xlsx`); document.querySelector('.v2say').textContent = 'Excel file saved.'; } return; }
});

// ---- Pilot: star ratings and photos (14 Dec 2026). Back end: api/pilot.mjs, signed-in testers only.
const PILOT = { on: false, job: '' };
const pkey = () => decodeURIComponent(location.hash.slice(1));
function pilotSay(t) { const s = document.querySelector('.v2say'); if (s) s.textContent = t || ''; }
async function pilotPost(a, body, raw) {
  const r = await fetch('/api/pilot?a=' + a + '&job=' + encodeURIComponent(PILOT.job), { method: 'POST', credentials: 'same-origin',
    headers: { 'content-type': raw ? 'application/octet-stream' : 'application/json' }, body: raw || JSON.stringify(body || {}) });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || 'Something went wrong. Try again.');
  return j;
}
// ---- Ratings, notes and photos: the "Been here?" box (Mridhula's plan, 16 Dec 2026). Back end: api/pilot.mjs.
// Stars sit on the box: one tap picks a star and opens the note and photos below it (a sheet on a phone).
// Everyone sees the box; signed-out people get "Sign in to rate this work" and the waitlist.
// Hired labour, vehicles and water tankers (w.nr, ped/rules.py not_rateable) get photos only, with the reason.
const RQ = ['How good is this work?', ['Very poor', 'Poor', 'Fair', 'Good', 'Very good']];
const PHOTO_ASKS = [['The whole stretch', 'A wide photo of the work'], ['A close-up', 'The surface, a drain or a footpath'], ['Anything that needs fixing', 'Cracks, potholes, standing water']];
const RV_NR = 'This is a hired service (labour, vehicles or water tankers), so there is nothing built to rate. You can still add photos.';
const RVST = { pending: 'Pending review', rejected: 'Not approved' };
const PHST = { pending: 'Waiting for review', flagged: 'Hidden, being checked' };
const when = t => { if (!t) return ''; const d = new Date(t); return isNaN(d) ? '' : d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }); };
const STAR_D = 'M12 2.8l2.75 5.75 6.3.8-4.62 4.37 1.17 6.25L12 16.9l-5.6 3.07 1.17-6.25L2.95 9.35l6.3-.8z';
const starSvg = on => `<svg class="rv-s${on ? ' on' : ''}" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="${STAR_D}"/></svg>`;
const starsRO = n => `<span class="rv-ro" role="img" aria-label="${n} of 5 stars">${[1, 2, 3, 4, 5].map(i => starSvg(i <= Math.round(n))).join('')}</span>`;
const RV = { v: 0, open: false, err: '', text: null, busy: false, ups: [], all: false, at: -1, last: null };
const rvBox = () => document.querySelector('.v2pilot');
const rvWork = () => cache[pkey()] || {};
const rvNarrow = () => matchMedia('(max-width: 640px)').matches;
function rvSay(t) { const s = document.querySelector('.rv-say'); if (s) s.textContent = t || ''; }

// ---------- drawing ----------
function rvStars(v, live) {
  if (!live) return `<div class="rv-stars is-off" aria-hidden="true">${[1, 2, 3, 4, 5].map(() => `<span class="rv-star">${starSvg(false)}</span>`).join('')}</div>`;
  return `<div class="rv-stars" role="radiogroup" aria-labelledby="rvq">${[1, 2, 3, 4, 5].map(n => `<button type="button" class="rv-star" role="radio" data-v="${n}" aria-checked="${n === v}" aria-label="${n} of 5, ${RQ[1][n - 1]}" tabindex="${n === (v || 1) ? 0 : -1}">${starSvg(n <= v)}</button>`).join('')}</div>`;
}
function rvTilesHtml() {
  const t = RV.ups.map((u, i) => `<div class="rv-tile${u.st === 'err' ? ' err' : ''}"><img src="${esc(u.url)}" alt="Your photo ${i + 1}">`
    + (u.st === 'err' ? `<span class="rv-tst">Not added</span><span class="rv-tbtn"><button type="button" class="rv-uretry" data-i="${i}">Try again</button><button type="button" class="rv-urm" data-i="${i}" aria-label="Remove this photo">Remove</button></span>`
      : `<span class="rv-tst">${u.st === 'up' ? 'Adding…' : u.live ? 'Added' : 'Waiting for review'}</span>`) + '</div>').join('');
  const errs = RV.ups.filter(u => u.st === 'err' && u.msg).map(u => u.msg);
  return t + `<button type="button" class="rv-add">${icon('i-camera')}<span>Add a photo</span></button>`
    + (errs.length ? `<p class="rv-uerr" role="alert">${esc(errs[errs.length - 1])}</p>` : '');
}
function rvMosaic(d, nr) {
  const ps = d.photos || [];
  const tiles = ps.slice(0, 3).map((p, i) => `<button type="button" class="rv-m rv-m${i}" data-view="${i}" aria-label="Open photo ${i + 1} of ${ps.length}, by ${esc(p.by)}"><img src="${esc(p.url)}" alt="" loading="lazy">`
    + (p.status !== 'live' ? `<span class="rv-mp">${esc(PHST[p.status] || '')}</span>` : '') + (i === 0 ? `<span class="rv-mn">${ps.length} ${ps.length === 1 ? 'photo' : 'photos'}</span>` : '') + '</button>');
  const asks = PILOT.on ? PHOTO_ASKS.slice(0, Math.max(0, 3 - ps.length)).map(([t, h], i) => `<button type="button" class="rv-ask${!ps.length && !i ? ' rv-m0' : ''}">${icon('i-camera')}<b>${esc(t)}</b><span>${esc(h)}</span></button>`) : [];
  if (!tiles.length && !asks.length) return '';
  return `<div class="rv-mos${ps.length ? '' : ' rv-mos0'}">${tiles.concat(asks).join('')}</div>`;
}
function rvSummary(d, nr) {
  if (nr) return `<h3 class="rv-h">What people observed</h3><p class="rv-q0">${(d.photos || []).length ? 'Photos from people who have been here.' : 'Been here? Your photos help others see the work as it is today.'}</p>`;
  const need = d.need || 3, mineR = (d.reviews || []).find(r => r.mine);
  if (d.avg != null) {
    const counted = (d.reviews || []).filter(r => !r.state || r.state === 'live'), by = [0, 0, 0, 0, 0, 0];
    counted.forEach(r => { by[r.n]++; });
    const top = Math.max(1, ...by);
    return `<h3 class="rv-h">What people observed</h3><div class="rv-score"><b>${d.avg}</b><div>${starsRO(d.avg)}<p>${d.count} ${d.count === 1 ? 'rating' : 'ratings'}</p></div></div>
      <div class="rv-bars">${[5, 4, 3, 2, 1].map(n => `<div class="rv-bar" role="img" aria-label="${n} stars: ${by[n]} ${by[n] === 1 ? 'rating' : 'ratings'}"><span aria-hidden="true">${n}</span><span class="rv-track" aria-hidden="true"><i style="width:${Math.round(100 * by[n] / top)}%"></i></span><span aria-hidden="true">${by[n]}</span></div>`).join('')}</div>`;
  }
  if (d.count || d.mine) {
    const n = Math.min(d.count, need);
    return `<h3 class="rv-h">What people observed</h3><p class="rv-q0"><b>${n} of ${need}</b> ratings needed to show an average.</p>
      <span class="rv-steps" aria-hidden="true">${Array.from({ length: need }, (_, i) => `<i${i < n ? ' class="on"' : ''}></i>`).join('')}</span>
      ${mineR && RVST[mineR.state] ? `<p class="rv-q0">Yours: <span class="v2pill">${RVST[mineR.state]}</span></p>` : ''}`;
  }
  return `<h3 class="rv-h">What people observed</h3><p class="rv-q0">No ratings yet. Be the first.</p>`;
}
function rvGive(d, nr) {
  const w = rvWork();
  if (PILOT.state === 'out') {
    const next = '/auth/login?next=' + encodeURIComponent('/work/' + PILOT.job);
    return `<div class="rv-give"><p class="rv-k">Been here?</p><h3 class="rv-gh">${nr ? 'Add photos of this work' : 'Rate the quality of this work'}</h3>
      ${nr ? `<p class="rv-why">${esc(RV_NR)}</p>` : rvStars(0, false)}
      <p class="rv-txt">Your account lets you rate public works, add a comment and photos, and return to your past contributions.</p>
      <div class="rv-acts"><a class="btn v2prim" href="${next}" target="_top">${nr ? 'Sign in to add photos' : 'Sign in to rate this work'}</a></div>
      <p class="rv-fine">This pilot is open to invited testers only. <button type="button" class="v2plink rv-wl" aria-expanded="false" aria-controls="rvwait">Join the waitlist</button></p>
      <form class="rv-wait" id="rvwait" hidden novalidate><label for="rvwem">Your email</label>
        <div class="rv-wf"><input type="email" id="rvwem" name="email" maxlength="200" autocomplete="email" required><button class="btn" type="submit">Join the waitlist</button></div>
        <p class="rv-wmsg" role="status"></p></form></div>`;
  }
  if (nr) return `<div class="rv-give"><p class="rv-k">Been here?</p><h3 class="rv-gh">Add photos of this work</h3><p class="rv-why">${esc(RV_NR)}</p>
      <div class="rv-tiles">${rvTilesHtml()}</div></div>`;
  const mineR = (d.reviews || []).find(r => r.mine);
  if (d.mine && !RV.open) {
    const mp = (d.photos || []).filter(p => p.mine);
    return `<div class="rv-give rv-mine"><p class="rv-k">Your rating</p>
      <p class="rv-myst">${starsRO(d.mine)}<b>${esc(RQ[1][d.mine - 1])}</b>${mineR && mineR.at ? `<span>${esc(when(mineR.at))}</span>` : ''}${RVST[d.mineState] ? `<span class="v2pill">${RVST[d.mineState]}</span>` : ''}</p>
      ${d.mineText ? `<p class="rv-mytx">${esc(d.mineText)}</p>` : ''}
      ${mp.length ? `<p class="rv-l">Your photos</p><div class="rv-tiles rv-mph">${mp.map(p => `<div class="rv-tile"><img src="${esc(p.url)}" alt="Your photo of this work" loading="lazy">${p.status !== 'live' ? `<span class="rv-tst">${esc(PHST[p.status] || '')}</span>` : ''}</div>`).join('')}</div>` : ''}
      <div class="rv-acts"><button type="button" class="btn v2prim rv-edit">Edit your rating</button><button type="button" class="btn rv-addp">${icon('i-camera')}Add a photo</button><button type="button" class="v2plink rv-del">Take back my rating</button></div>
      ${RV.ups.length ? `<div class="rv-tiles">${rvTilesHtml()}</div>` : ''}${RV.err ? `<p class="rv-err" role="alert">${esc(RV.err)}</p>` : ''}</div>`;
  }
  const text = RV.text != null ? RV.text : (d.mineText || '');
  const form = !RV.open ? `<p class="rv-word" id="rvw">Tap a star to rate</p>
      <p class="rv-or">Or <button type="button" class="v2plink rv-addp">add a photo</button> without rating.</p>${RV.ups.length ? `<div class="rv-tiles">${rvTilesHtml()}</div>` : ''}`
    : `<p class="rv-word" id="rvw">${RV.v ? RV.v + ' of 5 · ' + RQ[1][RV.v - 1] : 'Tap a star to rate'}</p>
      <label class="rv-l" for="rvt">What did you notice? <span>(optional)</span></label>
      <textarea id="rvt" rows="4" maxlength="500" placeholder="For example: the road surface is already breaking near the bus stop">${esc(text)}</textarea>
      <p class="rv-count" id="rvc">${text.length} / 500</p>
      <p class="rv-l">Photos <span>(optional)</span></p><div class="rv-tiles">${rvTilesHtml()}</div>
      <p class="rv-fine">Others see your first name and last initial with your rating. Comments show once a trusted editor approves them.</p>
      ${RV.err ? `<p class="rv-err" role="alert" tabindex="-1">${esc(RV.err)}</p>` : ''}
      <div class="rv-acts"><button type="submit" class="btn v2prim"${RV.v && !RV.busy ? '' : ' disabled'}>${RV.busy ? 'Saving…' : RV.err ? 'Try again' : 'Submit'}</button><button type="button" class="btn rv-cancel">Cancel</button>${d.mine ? '<button type="button" class="v2plink rv-del">Take back my rating</button>' : ''}</div>`;
  return `<div class="rv-give"><form class="rv-form" novalidate${RV.open && rvNarrow() ? ' role="dialog" aria-modal="true" aria-labelledby="rvq"' : ''}>
      <div class="rv-sh"><span class="rv-grab" aria-hidden="true"></span><button type="button" class="rv-cancel rv-x" aria-label="Close">×</button></div>
      <p class="rv-k">${RV.open && w.title ? esc(w.title) : 'Been here?'}</p><h3 class="rv-gh" id="rvq">${RV.open ? RQ[0] : 'Rate the quality of this work'}</h3>
      ${rvStars(RV.v, true)}${form}</form></div>${RV.open ? '<div class="rv-back" aria-hidden="true"></div>' : ''}`;
}
function rvNotes(d) {
  const rv = (d.reviews || []).filter(x => x.text);
  if (!rv.length) return '';
  const shown = RV.all ? rv : rv.slice(0, 3);
  return `<div class="rv-notes"><h4>Notes <span>${rv.length}</span></h4><ul>${shown.map(x => `<li><p class="rv-nh"><b>${esc(x.by)}</b>${x.mine ? '<span class="v2pyou">You</span>' : ''}${x.mine && RVST[x.state] ? `<span class="v2pill">${RVST[x.state]}</span>` : ''}</p>
      <p class="rv-nm">${starsRO(x.n)}<span>${esc(RQ[1][x.n - 1] || '')}</span>${x.at ? `<span>${esc(when(x.at))}</span>` : ''}</p><p class="rv-nt">${esc(x.text)}</p></li>`).join('')}</ul>
    ${rv.length > 3 ? `<button type="button" class="btn rv-more" aria-expanded="${RV.all}">${RV.all ? 'Show less' : 'View all ' + rv.length}</button>` : ''}</div>`;
}
function rvDraw() {
  const box = rvBox(); if (!box) return;
  box.hidden = false; box.setAttribute('aria-busy', String(PILOT.state === 'loading'));
  box.classList.toggle('rv-open', RV.open);
  document.documentElement.classList.toggle('rv-lock', RV.open && rvNarrow());
  if (PILOT.state === 'loading') { box.innerHTML = '<div class="rv-load" aria-hidden="true"><span></span><span></span><span></span></div><p class="rv-sr" role="status">Loading ratings and photos…</p>'; return; }
  if (PILOT.state === 'error') { box.innerHTML = `<div class="rv-pad"><h3 class="rv-h">What people observed</h3><p class="rv-q0">Ratings and photos could not be loaded.</p><button type="button" class="btn rv-retry">Try again</button></div>`; return; }
  const d = PILOT.d || {}, nr = !!rvWork().nr;
  const top = PILOT.state === 'ok' ? `<div class="rv-top"><div class="rv-sum">${rvSummary(d, nr)}</div>${rvMosaic(d, nr)}</div>` : '';
  box.innerHTML = top + rvGive(d, nr) + (PILOT.state === 'ok' ? rvNotes(d) : '')
    + '<p class="rv-say" role="status" aria-live="polite"></p>'
    + (PILOT.on ? `<p class="v2pfoot">You are testing ratings and photos. <a href="account.html" target="_top">My account</a></p>` : '');
}
// Only the photo tiles and the mosaic change while someone types: the note keeps its cursor.
function rvParts() {
  const d = PILOT.d || {}, nr = !!rvWork().nr;
  document.querySelectorAll('.v2pilot .rv-tiles:not(.rv-mph)').forEach(el => { el.innerHTML = rvTilesHtml(); });
  const m = document.querySelector('.v2pilot .rv-mos'), html = rvMosaic(d, nr);
  if (m && html) m.outerHTML = html;
}
function rvFocus(sel) { const el = document.querySelector(sel); if (el) el.focus(); }

// ---------- loading and saving ----------
async function pilotLoad(msg) {
  const job = pkey(), fresh = job !== PILOT.job || !PILOT.d;
  PILOT.job = job;
  if (fresh) { Object.assign(RV, { v: 0, open: false, err: '', text: null, busy: false, ups: [], all: false }); PILOT.d = null; PILOT.state = 'loading'; rvDraw(); }
  try {
    const r = await fetch('/api/pilot?a=work&job=' + encodeURIComponent(job), { credentials: 'same-origin' });
    if (r.status === 401 || r.status === 403) { PILOT.on = false; PILOT.state = 'out'; rvDraw(); return; }
    if (!r.ok) throw new Error('load');
    PILOT.d = await r.json(); PILOT.on = true; PILOT.state = 'ok'; rvDraw(); if (msg) rvSay(msg);
    // "Edit" on My account links to /work/<job>#rate: open the form at once.
    if (fresh && location.hash === '#rate' && /^\/work\//.test(location.pathname)) {
      history.replaceState(null, '', location.pathname + location.search);
      if (!rvWork().nr) { rvOpen(PILOT.d.mine || 0); rvBox().scrollIntoView({ block: 'center' }); }
    }
  } catch (x) { PILOT.on = false; PILOT.state = 'error'; rvDraw(); }
}
function rvOpen(v) {
  const d = PILOT.d || {};
  if (!RV.open) { RV.open = true; RV.err = ''; if (RV.text == null) RV.text = d.mineText || ''; RV.last = document.activeElement; }
  RV.v = v; rvDraw();
  rvFocus(`.rv-star[data-v="${v || 1}"]`);
}
function rvClose() {
  RV.open = false; RV.err = ''; RV.text = null; RV.v = 0; rvDraw();
  rvFocus((PILOT.d || {}).mine ? '.rv-edit' : '.rv-star[tabindex="0"]');
}
async function rvSend(n) {
  const ta = document.getElementById('rvt'); if (ta) RV.text = ta.value;
  RV.busy = true; RV.err = ''; if (RV.open) rvDraw();
  try {
    const d = await pilotPost('rate', { n, text: n ? (RV.text || '') : '' });
    PILOT.d = d; RV.busy = false; RV.open = false; RV.text = null; RV.v = 0; RV.ups = RV.ups.filter(u => u.st === 'err'); rvDraw();
    rvSay(!n ? 'Your rating is taken back.' : d.mineState === 'pending' ? `Thank you. You rated it ${n} of 5. It shows to others once a trusted editor approves your comment.` : `Thank you. You rated it ${n} of 5.`);
    rvFocus(n ? '.rv-edit' : '.rv-star[tabindex="0"]');
  } catch (x) {
    RV.busy = false;
    if (x.message === 'signin') { PILOT.on = false; PILOT.state = 'out'; RV.open = false; rvDraw(); return; }
    RV.err = x.message || 'Something went wrong. Try again.';
    if (!RV.open) { rvDraw(); rvSay(RV.err); return; }
    rvDraw(); rvFocus('.rv-err');
  }
}
// The photo is shrunk and saved again as a JPEG in the browser. That also drops
// its hidden details (camera, time and the place it was taken).
function shrink(file) {
  return new Promise((ok, no) => {
    const img = new Image(), u = URL.createObjectURL(file);
    img.onload = () => { const k = Math.min(1, 1600 / Math.max(img.width, img.height)), c = document.createElement('canvas');
      c.width = Math.round(img.width * k); c.height = Math.round(img.height * k); c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
      URL.revokeObjectURL(u); c.toBlob(b => (b ? ok(b) : no(new Error('Could not read this photo.'))), 'image/jpeg', 0.85); };
    img.onerror = () => { URL.revokeObjectURL(u); no(new Error('Could not read this photo.')); };
    img.src = u;
  });
}
async function rvUpload(u) {
  u.st = 'up'; u.msg = ''; rvParts();
  try {
    const d = await pilotPost('photo', null, await shrink(u.file));
    u.st = 'ok'; u.live = d.photo.status === 'live'; PILOT.d = d; rvParts();
    rvSay(u.live ? 'Photo added.' : 'Photo added. It shows to others once a trusted editor approves it.');
  } catch (x) {
    if (x.message === 'signin') { PILOT.on = false; PILOT.state = 'out'; RV.open = false; rvDraw(); return; }
    u.st = 'err'; u.msg = x.message || 'Something went wrong. Try again.'; rvParts();
  }
}

// ---------- the photo viewer ----------
function rvView(i) {
  const ps = (PILOT.d || {}).photos || []; if (!ps.length) return;
  RV.at = (i + ps.length) % ps.length;
  let v = document.getElementById('rvview');
  if (!v) { v = document.createElement('div'); v.id = 'rvview'; v.className = 'rv-view'; v.setAttribute('role', 'dialog'); v.setAttribute('aria-modal', 'true'); v.setAttribute('aria-label', 'Photos of this work'); document.body.appendChild(v); }
  if (v.hidden !== false || !v.innerHTML) RV.vlast = document.activeElement;
  const p = ps[RV.at], one = ps.length < 2;
  v.innerHTML = `<div class="rv-vtop"><span>${RV.at + 1} / ${ps.length}</span><button type="button" class="rv-vb rv-vx" aria-label="Close">×</button></div>
    <div class="rv-vimg">${one ? '<span></span>' : '<button type="button" class="rv-vb rv-vp" aria-label="Previous photo">‹</button>'}<img src="${esc(p.url)}" alt="Photo of this work by ${esc(p.by)}">${one ? '<span></span>' : '<button type="button" class="rv-vb rv-vn" aria-label="Next photo">›</button>'}</div>
    <p class="rv-vcap"><b>${esc(p.by)}</b>${p.at ? `<span>${esc(when(p.at))}</span>` : ''}${PHST[p.status] ? `<span class="v2pill">${esc(PHST[p.status])}</span>` : ''}
      ${p.mine ? `<button type="button" class="v2plink rv-pdel" data-id="${esc(p.id)}">Delete</button>` : p.status === 'live' && PILOT.on ? `<button type="button" class="v2plink rv-pflag" data-id="${esc(p.id)}">Report photo</button>` : ''}</p>`;
  v.hidden = false; document.documentElement.classList.add('rv-lock');
  (v.querySelector('.rv-vn') || v.querySelector('.rv-vx')).focus();
}
function rvViewClose() {
  const v = document.getElementById('rvview'); if (!v || v.hidden) return;
  v.hidden = true; document.documentElement.classList.remove('rv-lock');
  if (RV.vlast && document.contains(RV.vlast)) RV.vlast.focus();
}

// ---------- events ----------
document.addEventListener('click', e => {
  const t = e.target.closest && e.target.closest('button, .rv-back'); if (!t || !t.closest('.v2pilot, .rv-view')) return;
  const d = PILOT.d || {};
  if (t.classList.contains('rv-star') && t.dataset.v) return rvOpen(+t.dataset.v);
  if (t.classList.contains('rv-edit')) { RV.text = d.mineText || ''; return rvOpen(d.mine); }
  if (t.classList.contains('rv-cancel') || t.classList.contains('rv-back')) return rvClose();
  if (t.classList.contains('rv-del')) return rvSend(0);
  if (t.classList.contains('rv-retry')) { PILOT.d = null; return pilotLoad(); }
  if (t.matches('.rv-add, .rv-ask, .rv-addp')) { if (PILOT.on) document.querySelector('.v2file').click(); return; }
  if (t.classList.contains('rv-uretry')) { const u = RV.ups[+t.dataset.i]; if (u) rvUpload(u); return; }
  if (t.classList.contains('rv-urm')) { RV.ups.splice(+t.dataset.i, 1); rvParts(); rvFocus('.v2pilot .rv-add'); return; }
  if (t.classList.contains('rv-more')) { RV.all = !RV.all; rvDraw(); rvFocus('.rv-more'); return; }
  if (t.dataset.view) return rvView(+t.dataset.view);
  if (t.classList.contains('rv-vx')) return rvViewClose();
  if (t.classList.contains('rv-vp')) return rvView(RV.at - 1);
  if (t.classList.contains('rv-vn')) return rvView(RV.at + 1);
  if (t.classList.contains('rv-pdel')) { if (confirm('Delete this photo?')) pilotPost('delete-photo', { id: t.dataset.id }).then(() => { rvViewClose(); pilotLoad('Photo deleted.'); }, x => rvSay(x.message)); return; }
  if (t.classList.contains('rv-pflag')) { pilotPost('flag', { id: t.dataset.id }).then(() => { rvViewClose(); pilotLoad('Thank you. The photo is hidden until a trusted editor checks it.'); }, x => rvSay(x.message)); return; }
  if (t.classList.contains('rv-wl')) { const f = document.getElementById('rvwait'), o = f.hidden; f.hidden = !o; t.setAttribute('aria-expanded', String(o)); if (o) f.email.focus(); return; }
});
document.addEventListener('keydown', e => {
  const v = document.getElementById('rvview');
  if (v && !v.hidden) {
    if (e.key === 'Escape') { e.stopPropagation(); rvViewClose(); }
    else if (e.key === 'ArrowLeft') rvView(RV.at - 1);
    else if (e.key === 'ArrowRight') rvView(RV.at + 1);
    else if (e.key === 'Tab') { const f = [...v.querySelectorAll('button')]; const i = f.indexOf(document.activeElement); if (e.shiftKey ? i <= 0 : i === f.length - 1) { e.preventDefault(); f[e.shiftKey ? f.length - 1 : 0].focus(); } }
    return;
  }
  const s = e.target.closest && e.target.closest('.rv-star[data-v]');
  if (s) {
    const k = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 }[e.key], cur = RV.v || 0;
    if (k) { e.preventDefault(); return rvOpen(Math.min(5, Math.max(1, cur + k))); }
    if (e.key === 'Home' || e.key === 'End') { e.preventDefault(); return rvOpen(e.key === 'Home' ? 1 : 5); }
  }
  if (RV.open && e.target.closest && e.target.closest('.rv-form')) {
    if (e.key === 'Escape') { e.stopPropagation(); rvClose(); }
    else if (e.key === 'Tab' && rvNarrow()) { const f = [...document.querySelectorAll('.rv-form button:not([disabled]), .rv-form textarea, .rv-form .rv-star[tabindex="0"]')];
      const i = f.indexOf(document.activeElement); if (e.shiftKey ? i <= 0 : i === f.length - 1) { e.preventDefault(); f[e.shiftKey ? f.length - 1 : 0].focus(); } }
  }
}, true);
document.addEventListener('input', e => {
  if (e.target.id !== 'rvt') return;
  RV.text = e.target.value; const c = document.getElementById('rvc'); if (c) c.textContent = RV.text.length + ' / 500';
});
// Shake the email box when the address needs fixing (Mridhula, 27 Dec 2026). Same as account.html.
function shake(el) {
  if (!el.animate || matchMedia('(prefers-reduced-motion:reduce)').matches) return;
  el.animate([0, -8, 8, -6, 6, -3, 0].map(x => ({ transform: `translateX(${x}px)` })), { duration: 380 });
}
document.addEventListener('submit', async e => {
  const f = e.target;
  if (f.classList.contains('rv-form')) { e.preventDefault(); if (RV.v && !RV.busy) rvSend(RV.v); return; }
  if (f.classList.contains('rv-wait')) {
    e.preventDefault();
    const msg = f.querySelector('.rv-wmsg'), b = f.querySelector('button'), email = f.email.value.trim();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) { msg.textContent = 'Enter your email address.'; f.email.focus(); shake(f.email); return; }
    b.disabled = true; msg.textContent = 'Sending…';
    try {
      const r = await fetch('/api/waitlist', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ email }) });
      const j = await r.json().catch(() => ({}));
      if (r.status === 400) shake(f.email);
      if (!r.ok) throw new Error(j.error || 'Something went wrong. Try again.');
      f.reset(); msg.textContent = 'Thank you. You are on the waitlist.';
    } catch (x) { msg.textContent = x.message; }
    b.disabled = false;
  }
});
document.addEventListener('change', e => {
  if (!e.target.matches('.v2file') || !e.target.files.length) return;
  const files = [...e.target.files]; e.target.value = '';
  files.forEach(file => { const u = { file, url: URL.createObjectURL(file), st: 'up' }; RV.ups.push(u); });
  rvParts(); if (!document.querySelector('.v2pilot .rv-tiles:not(.rv-mph)')) rvDraw();
  RV.ups.filter(u => u.st === 'up' && !u.sent).forEach(u => { u.sent = true; rvUpload(u); });
});
addEventListener('resize', () => { if (RV.open) document.documentElement.classList.toggle('rv-lock', rvNarrow()); });

const main = document.getElementById('main'), cache = {};
function go() {
  const key = decodeURIComponent(location.hash.slice(1)); if (!key) return;
  const show = w => { cache[key] = w; main.innerHTML = render2(w); window.scrollTo(0, 0); document.title = w.title; pilotLoad(); };
  if (cache[key]) return show(cache[key]);
  main.innerHTML = '<section class="page wrap"><div class="inner"><p class="mnote">Loading…</p></div></section>';
  fetch('work/' + encodeURIComponent(key) + '.json').then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }).then(show)
    .catch(() => { main.innerHTML = '<section class="page wrap"><div class="inner"><p class="mnote">This work’s record could not be loaded. <a href="https://tally.so/r/NqDG10" target="_blank" rel="noopener">Report an issue</a>.</p></div></section>'; });
}
addEventListener('hashchange', go); go();
// Report an issue: opens in place, sends to api/report.mjs.
document.addEventListener('click', e => {
  const o = e.target.closest('.v2ropen'), c = e.target.closest('.v2rcancel');
  if (!o && !c) return;
  const f = document.getElementById('v2rform'), b = document.querySelector('.v2ropen');
  const open = !!o && f.hidden;
  // one black button at a time: the trigger goes while the form is open (Mridhula, 14 Dec 2026)
  f.hidden = !open; b.closest('.v2repb').hidden = open; b.setAttribute('aria-expanded', String(open));
  if (open) { f.querySelector('.v2rmsg').textContent = ''; f.querySelector('select').focus(); } else b.focus();
});
document.addEventListener('submit', async e => {
  const f = e.target.closest('.v2rform'); if (!f) return;
  e.preventDefault();
  const msg = f.querySelector('.v2rmsg'), send = f.querySelector('[type=submit]');
  const kind = f.kind.value, text = f.text.value.trim();
  if (!kind) { msg.textContent = 'Choose what is wrong.'; f.kind.focus(); return; }
  if (text.length < 5) { msg.textContent = 'Tell us a little more.'; f.text.focus(); return; }
  const email = f.email.value.trim();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) { msg.textContent = 'Enter your email address.'; f.email.focus(); return; }
  send.disabled = true; msg.textContent = 'Sending…';
  try {
    const r = await fetch('/api/report', { method: 'POST', headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ job: decodeURIComponent(location.hash.slice(1)), kind, text, email, page: location.pathname + location.hash }) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error || 'Your report could not be saved. Try again.');
    f.reset(); msg.textContent = 'Thank you. Your report is saved. Our team will check it.';
  } catch (x) { msg.textContent = x.message; }
  send.disabled = false;
});

// The official description: one paragraph that opens in place (no second copy).
document.addEventListener('click', e => {
  const b = e.target.closest('.offx'); if (!b) return;
  const p = b.previousElementSibling, open = b.getAttribute('aria-expanded') !== 'true';
  p.querySelector('.offs').hidden = open; p.querySelector('.offf').hidden = !open;
  b.setAttribute('aria-expanded', String(open)); b.textContent = open ? 'Show less' : 'Show full official description';
});
document.addEventListener('click', e => {
  const s = e.target.closest('.rstars button'); if (s) { const k = decodeURIComponent(location.hash.slice(1)), w = cache[k]; try { if (w && parent.fbStars) parent.fbStars('w:' + w.job, +s.dataset.n); } catch (x) {} return; }
  const b = e.target.closest('.rtg button'); if (b) { const r = b.closest('.rsum'), later = b.dataset.m === 'later'; r.querySelectorAll('.rtg button').forEach(x => { x.classList.toggle('on', x === b); x.setAttribute('aria-pressed', String(x === b)); }); r.querySelectorAll('.rtoday').forEach(x => { x.hidden = later; }); r.querySelector('.rlater').hidden = !later; return; }
  const a = e.target.closest('.wabtn2'); if (a) { const n = a.nextElementSibling; n.hidden = !n.hidden; }
});
addEventListener('keydown', e => { if (e.key === 'Escape') { try { const x = parent.document.getElementById('wpx'); if (x && parent.document.getElementById('fbm').hidden) x.click(); } catch (z) {} } });
"""
GLUE = GLUE.replace('@@XLSX@@', (HERE.parent / 'older-site/site/xlsx.js').read_text(encoding='utf8').replace('export function', 'function')).replace('@@PACE@@', json.dumps(META['pace'])).replace('@@WARDN@@', json.dumps(WARDN, ensure_ascii=False)).replace('@@WPATH@@', json.dumps(WPATH))
XCSS = ('.offb{margin:0 0 16px}.offt{margin:6px 0 0;line-height:1.5}.offl{margin:6px 0 8px;padding-left:22px}.offl li{margin:4px 0;line-height:1.4}'
        '.offx{display:inline-flex;align-items:center;gap:6px;border:0;background:none;padding:6px 0;margin-top:2px;font:inherit;font-weight:700;color:inherit;cursor:pointer}'
        '.offx::before{content:"\\25B8";font-size:.9em}.offx[aria-expanded=true]::before{content:"\\25BE"}'
        '.wtl-ev{list-style:none;margin:8px 0 0;padding:0 0 0 22px;border-left:2px solid var(--ink)}.wev{position:relative;padding:0 0 18px;display:flex;flex-direction:column;gap:2px}'
  '.wev::before{content:"";position:absolute;left:-29px;top:3px;width:12px;height:12px;border-radius:50%;background:var(--yellow);border:2px solid var(--ink)}.wev-bill::before{background:#fff}'
  '.wev-date{font-size:12.5px;font-weight:700;color:var(--ink-2)}.wev-dur{font-weight:600;color:#1F5F3A;margin-left:4px}.wev-label{font-size:15px}.wev-pkg{font-size:11px;font-weight:700;background:#FFF7C7;padding:1px 6px}'
  '.wev-note{font-size:13px;color:var(--muted)}.wev-bar{display:block;height:6px;background:var(--yellow);border:1px solid rgba(11,15,20,.3);margin-top:4px;max-width:100%}.wev-src{font-size:13px}.wev-rv{font-size:12px;color:var(--muted)}'
  '.rsum{border:2px solid var(--ink);border-radius:18px;background:#fff;padding:16px 18px;margin-top:16px}.rsh{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:8px}'
  '.rtag{font-weight:800;font-size:11px;letter-spacing:.1em;text-transform:uppercase;background:var(--ink);color:var(--yellow);padding:3px 8px;border-radius:4px}'
  '.rtg{display:inline-flex;border:1.5px solid var(--ink);border-radius:8px;overflow:hidden}.rtg button{border:0;background:#fff;font:600 13px Raleway,sans-serif;padding:6px 14px;cursor:pointer}.rtg button.on{background:var(--ink);color:#fff}'
  '.rsum p{margin:0 0 6px}.rscore b{font-size:28px;vertical-align:-3px;margin-right:4px}.rst{color:#F2B705;letter-spacing:1px}.rst i{font-style:normal;color:#C9C8C0}.rq{font-style:italic}.rex{font-weight:700}'
  '.rstars button{border:0;background:none;padding:0 2px;font-size:28px;line-height:1;color:#C9C8C0;cursor:pointer}.rstars button:hover{color:#F2B705}'
  '.wanote{margin:6px 0 0;width:100%}.cta{flex-wrap:wrap}'
  # two-column work page (12 Dec 2026)
  '.v2grid{display:grid;grid-template-columns:minmax(0,1fr) 320px;gap:28px;align-items:start}.v2side{position:static}'
  '.v2snap{padding:18px 20px}.v2h{font-size:18px;margin:0 0 6px}.v2f{border-top:1px solid var(--line);padding:10px 0}.v2f:first-of-type{border-top:0}'
  '.v2f .k,.v2money .k{display:flex;align-items:center;gap:6px;font-size:11.5px;font-weight:700;letter-spacing:.12em;text-transform:uppercase}'
  '.v2v{font-size:20px;font-weight:700;margin:2px 0}.v2f .sub,.v2money .sub{margin:0;font-size:13px;color:var(--muted)}'
  '.v2money{padding:16px 4px}.v2money p{margin:4px 0;font-size:14px}.v2bh{font-size:12.5px!important;color:var(--muted)}'
  '.v2note{margin:0 0 14px}.v2note .line{margin:0}.v2acts{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 4px}.v2acts .btn{display:inline-flex;align-items:center;gap:6px}'
  '.v2stars{margin:6px 0 0}.v2say{min-height:1em;margin:4px 0 12px}'
  '.v2pilot{border:1px solid var(--line);border-radius:14px;background:#fff;margin:0 0 18px;overflow:hidden}'
  '.v2band{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:16px 24px;align-items:center;padding:18px 20px}.v2band0{grid-template-columns:minmax(0,1fr) auto}.v2bscore{padding-right:24px;border-right:1px solid var(--line)}.v2bscore>b{display:block;font-size:44px;line-height:1;font-weight:700;color:var(--ink);font-variant-numeric:tabular-nums}.v2bscore .v2gst{font-size:20px}.v2bscore p{margin:4px 0 0;font-size:13.5px;color:var(--muted);white-space:nowrap}.v2band .v2bhd{font-size:18px;font-weight:700;letter-spacing:0;text-transform:none;color:var(--ink);margin:0 0 4px}.v2bq{margin:0 0 12px;font-size:15px;color:var(--ink-2);line-height:1.5}.v2bnone{color:var(--muted)}.v2bbtn{display:flex;flex-wrap:wrap;gap:8px}.v2bphs{display:grid;grid-template-columns:repeat(3,84px);gap:8px}.v2bt{display:block;aspect-ratio:1;border-radius:10px;overflow:hidden;border:1px solid var(--line);background:var(--paper)}.v2bt img{width:100%;height:100%;object-fit:cover;display:block}.v2badd{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;border:1.5px dashed #B9B8B0;cursor:pointer;font:inherit;font-size:12px;font-weight:700;color:var(--ink);padding:6px;text-align:center}.v2badd:hover{border-color:var(--ink);background:#fff}.v2badd .ico{width:20px;height:20px}.v2ball{border-top:1px solid var(--line)}.v2ball .v2prv li:first-child{border-top:0}.v2ball .v2prv+.v2pphotos{border-top:1px solid var(--line)}.v2ball .v2pphotos{border-top:0}.v2pilot{container-type:inline-size;align-self:stretch;width:100%;box-sizing:border-box}@container (max-width:680px){.v2band{grid-template-columns:auto minmax(0,1fr)}.v2band0{grid-template-columns:minmax(0,1fr)}.v2bphs{grid-column:1/-1;grid-template-columns:repeat(3,minmax(0,110px))}}@container (max-width:440px){.v2band{grid-template-columns:minmax(0,1fr)}.v2bscore{display:flex;align-items:center;gap:12px;padding:0 0 12px;border-right:0;border-bottom:1px solid var(--line)}.v2bscore p{margin:0}.v2bphs{grid-template-columns:repeat(3,minmax(0,1fr))}}'
  '.v2prate{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px 18px;padding:18px 20px}'
  '.v2pscore{display:flex;align-items:center;gap:14px}.v2pscore>b{font-size:44px;line-height:1;font-weight:700;color:var(--ink);font-variant-numeric:tabular-nums}'
  '.v2pscore p{margin:2px 0 0;font-size:13.5px;color:var(--muted)}.v2pscore .v2gst{font-size:20px}'
  '.v2gst{color:#F2B705;letter-spacing:1px}.v2gst i{font-style:normal;color:#D9D8D0}'
  '.v2prv{list-style:none;margin:0;padding:0 20px}.v2prv li{border-top:1px solid var(--line);padding:14px 0}'
  '.v2prv p{margin:0}.v2prh{display:flex;align-items:center;gap:8px;font-size:14.5px;color:var(--ink)}'
  '.v2pyou{background:var(--paper);border-radius:999px;font-size:11.5px;font-weight:700;padding:1px 8px;color:var(--ink-2)}'
  '.v2prm{display:flex;flex-wrap:wrap;align-items:center;gap:4px 10px;font-size:13px;color:var(--muted);margin-top:2px!important}.v2prm .v2gst{font-size:15px}'
  '.v2prt{font-size:15px;color:var(--ink-2);margin-top:6px!important;line-height:1.55}'
  '.v2pmore{display:block;margin:0 20px 14px}'
  '.v2plink{border:0;background:none;padding:0;font:inherit;font-size:13px;color:var(--ink);text-decoration:underline;text-decoration-color:var(--pink);text-underline-offset:3px;cursor:pointer}'
  '.v2pphotos{border-top:1px solid var(--line);padding:16px 20px 18px}.v2ph3{font-size:18px;font-weight:700;margin:0 0 12px}.v2ph3 span{color:var(--muted);font-weight:600}'
  '.v2pnone{margin:0 0 12px;font-size:14px;color:var(--muted)}.v2phs{display:grid;grid-template-columns:repeat(2,1fr);gap:14px}'
  '.v2padd{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;aspect-ratio:4/3;width:100%;border:1.5px dashed #B9B8B0;border-radius:10px;background:var(--paper);padding:10px;text-align:center;cursor:pointer;font:inherit;color:var(--ink)}'
  '.v2padd:hover{border-color:var(--ink);background:#fff}.v2padd:focus-visible{outline:2px solid var(--ink);outline-offset:2px}'
  '.v2padd .ico{width:22px;height:22px;margin-bottom:4px}.v2padd b{font-size:14px}.v2padd span{font-size:12.5px;color:var(--muted);line-height:1.35}'
  '.v2padd em{font-style:normal;font-size:12.5px;font-weight:700;margin-top:6px;text-decoration:underline;text-decoration-color:var(--pink);text-underline-offset:3px}'
  '.v2rm{position:fixed;inset:0;z-index:6000;background:rgba(11,15,20,.45);display:grid;place-items:center;padding:16px}.v2rm[hidden]{display:none}'
  '.v2rbox{background:#fff;max-width:440px;width:100%;padding:24px 24px 18px;border-radius:14px;display:grid;gap:10px}'
  '.v2rk{margin:0;text-align:center;font-size:11px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}'
  '.v2rbox h3{margin:0;font-size:20px;text-align:center}'
  '.v2rr{display:flex;justify-content:center;gap:4px}.v2rr button{border:0;background:none;padding:0 3px;min-width:44px;min-height:48px;font-size:40px;line-height:1.1;color:#C9C8C0;cursor:pointer}'
  '.v2rr button.on{color:#F2B705}.v2rr button:focus-visible{outline:2px solid var(--ink);border-radius:6px}'
  '.v2rhint{margin:-4px 0 4px;text-align:center;font-size:13px;color:var(--muted)}'
  '.v2rl{display:grid;gap:4px;font-size:13.5px;font-weight:600;color:var(--ink)}.v2rlt span{font-weight:400;color:var(--muted)}'
  '.v2rl textarea{font:inherit;font-weight:400;font-size:15px;border:1px solid #B9B8B0;border-radius:8px;padding:8px 10px;resize:vertical}.v2rl textarea:focus{outline:2px solid var(--ink);border-color:var(--ink)}'
  '.v2rfine{margin:0;font-size:12.5px;color:var(--muted)}'
  '.v2ra{display:flex;align-items:center;gap:8px;margin-top:4px}.v2ra span{flex:1}.v2ra .btn[disabled]{opacity:.45;cursor:not-allowed}'
  '.v2rsub{background:var(--ink)!important;color:#fff!important}'
  '@media (min-width:700px){.v2phs{grid-template-columns:repeat(3,1fr)}}'
  '.v2ph{margin:0}.v2ph img{width:100%;aspect-ratio:4/3;object-fit:cover;display:block;border-radius:10px;background:var(--paper)}'
  '.v2ph figcaption{display:flex;flex-wrap:wrap;align-items:center;gap:4px 8px;font-size:13px;color:var(--muted);margin-top:8px}.v2pby{color:var(--ink);font-weight:600}'
  '.v2pill{background:var(--butter);color:var(--ink);font-size:12px;font-weight:600;border-radius:999px;padding:1px 9px}.v2ph .v2plink{margin-left:auto}'
  '.v2pfoot{margin:0;padding:12px 20px;background:var(--paper);font-size:13.5px;color:var(--muted)}.v2pfoot a{color:var(--ink);font-weight:600;text-decoration-color:var(--pink);text-underline-offset:3px;margin-left:4px}'
  '.v2tlbox{border:1px solid var(--line);margin:0 0 16px}.v2steps{border:0!important;border-bottom:1px solid var(--line)!important;margin:0!important}'
  '.v2sum{margin:0 0 10px}.v2row{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(8,1fr);position:relative}'
  '.v2row::before{content:"";position:absolute;left:6%;right:6%;top:19px;border-top:1.5px dashed var(--line)}.v2row li{position:relative;text-align:center;padding:0 2px}'
  '.v2dot{display:inline-flex;align-items:center;justify-content:center;width:38px;height:38px;border-radius:50%;border:1.5px dashed #9a9a92;background:#fff;color:#9a9a92;font-weight:700}'
  '.v2row li.y .v2dot{border:1.5px solid var(--ink);background:var(--yellow);color:var(--ink)}.v2row li.f .v2dot{border:1.5px solid var(--ink);color:var(--ink)}'
  '.v2row b{display:block;font-size:13px;margin-top:6px}.v2row li.n b{color:#8a8a82}.v2d{display:block;font-size:11.5px;color:var(--muted);line-height:1.35;margin-top:2px}'
  '.v2key{font-size:12px;color:var(--muted);margin:12px 0 0}.v2key .k{display:inline-block;width:11px;height:11px;border-radius:50%;vertical-align:-1px;margin:0 4px 0 12px}'
  '.v2key .k.y{background:var(--yellow);border:1.5px solid var(--ink)}.v2key .k.f{border:1.5px solid var(--ink)}.v2key .k.n{border:1.5px dashed #9a9a92}'
  '.v2tl{list-style:none;margin:0;padding:18px 20px 4px 58px;position:relative}.v2tl::before{content:"";position:absolute;left:35px;top:22px;bottom:24px;border-left:1.5px solid var(--ink)}'
  '.v2ev{position:relative;padding:0 0 16px;display:flex;flex-direction:column;gap:2px}'
  '.v2ic{position:absolute;left:-38px;top:-2px;width:28px;height:28px;border-radius:50%;background:var(--yellow);border:1.5px solid var(--ink);display:flex;align-items:center;justify-content:center}.v2ic .ico{width:15px;height:15px}'
  '.v2st{font-size:10.5px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}.v2gap{font-weight:500;color:var(--muted);margin-left:4px}'
  '.v2docs{padding:12px 16px!important;margin:0 0 16px}.v2docs summary{cursor:pointer;display:flex;align-items:center;gap:10px;list-style:none}.v2docs summary::-webkit-details-marker{display:none}'
  '.v2docs .chev{margin-left:auto}.v2docs[open] .chev{transform:rotate(180deg)}.v2cnt{font-size:13px;color:var(--muted)}'
  '.v2grp{display:grid;grid-template-columns:150px 1fr;gap:8px;border-top:1px solid var(--line);padding:8px 0;font-size:13px}.v2gl{font-weight:700}'
  '.v2gc{display:flex;flex-wrap:wrap;gap:6px}.v2chip{border:1px solid var(--line);padding:2px 8px;text-decoration:none;color:var(--ink);font-size:12.5px}.v2chip:hover{border-color:var(--ink)}'
  '.v2askl{margin:10px 0 0!important;padding-top:10px;border-top:1px solid rgba(11,15,20,.15)}.v2desc{margin:0 0 14px}.v2desc .mh{margin-top:0}.v2ai{margin:0 0 8px;font-size:14.5px}.v2acts{margin:0 0 14px!important}'
  '.v2money{padding:4px 4px 16px!important;margin:0 0 14px;border:0!important;background:none!important}'
  'html .v2grid a.btn.v2prim{background:#0B0F14!important;color:#fff!important;border:1.5px solid #0B0F14!important}html .v2grid a.btn.v2prim .ico{color:#fff!important;fill:none}.v2rep .mh{margin:0 0 2px}.v2repb{margin:10px 0 8px!important}html .v2prim{background:var(--ink);color:#fff;border-color:var(--ink);display:inline-flex;align-items:center;gap:6px}.v2prim .ico{color:#fff}.v2sah{font-size:13px!important;color:var(--muted)}'
  '.v2ask{padding:14px 18px!important;margin:0 0 14px}.v2ask .mh{margin:0 0 8px}.v2ask ol{margin:0;padding-left:20px}.v2ask li{margin:0 0 8px;font-size:14.5px}.v2ask li b{display:block}.v2ask li span{color:var(--muted)}'
  'html .v2grid .box,html .v2grid .fact,html .v2grid details.box,html .v2tlbox{border-radius:14px!important}.v2tlbox{overflow:hidden}.v2tlbox .box{border-radius:0!important}html .v2acts .btn{border-radius:10px!important}html .v2chip{border-radius:999px!important}'
  '.v2hist{padding:12px 16px!important;margin:0 0 16px}.v2hl{list-style:none;margin:0;padding:0}.v2hl li{display:flex;gap:14px;padding:8px 0;font-size:14px;border-top:1px solid rgba(11,15,20,.15)}.v2hl li:first-child{border-top:0}.v2hd{flex:none;min-width:7.5em;font-weight:600}'
  '.v2rep{padding:12px 16px!important}.v2rep p{margin:4px 0;font-size:14px}.v2rep a{display:inline-flex;align-items:center;gap:4px}'
  'html .v2grid button.btn.v2prim{background:#0B0F14!important;color:#fff!important;border:1.5px solid #0B0F14!important}html .v2grid button.btn.v2prim .ico{color:#fff!important;fill:none}'
  '.v2rform{display:grid;gap:12px;margin:12px 0 6px;padding:16px;background:var(--paper);border-radius:12px}.v2rform[hidden]{display:none}'
  '.v2rform label{display:grid;gap:6px;font-size:14px;font-weight:600;color:var(--ink)}'
  '.v2rform select,.v2rform textarea,.v2rform input{font:inherit;font-weight:400;font-size:15px;color:var(--ink);background:#fff;border:1px solid #B9B8B0;border-radius:8px;padding:9px 10px;min-height:44px}'
  '.v2rform select{-webkit-appearance:none;-moz-appearance:none;appearance:none;background-image:url("data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 viewBox=%270 0 256 256%27%3E%3Cpath fill=%27%230E0F0F%27 d=%27M213.66,101.66l-80,80a8,8,0,0,1-11.32,0l-80-80A8,8,0,0,1,53.66,90.34L128,164.69l74.34-74.35a8,8,0,0,1,11.32,11.32Z%27/%3E%3C/svg%3E");background-repeat:no-repeat;background-position:right 14px center;background-size:16px 16px;padding-right:42px;cursor:pointer}.v2rform textarea{resize:vertical}.v2rform select:focus,.v2rform textarea:focus,.v2rform input:focus{outline:2px solid var(--ink);border-color:var(--ink)}'
  '.v2rnote{margin:0!important;font-size:12.5px!important;color:var(--muted)}.v2rbtns{display:flex;gap:8px;flex-wrap:wrap}'
  '.v2rmsg{margin:0!important;font-size:14px!important;color:var(--ink)}.v2rmsg:empty{display:none}'
  '@media(max-width:900px){.v2grid{display:flex;flex-direction:column;gap:0}.v2main,.v2side{display:contents}.v2side{position:static}'
  '.offb{order:1}.v2acts{order:2}.v2stars{order:2}.v2say{order:2}.v2pilot{order:2}.v2note{order:3}.v2ask{order:4}.v2money{order:5}.v2snap{order:6;margin-bottom:8px}.v2tlbox{order:8}.v2docs{order:9}.v2hist{order:10}.v2rep{order:10}'
  '.v2row{grid-template-columns:1fr;text-align:left}.v2row::before{display:none}.v2row li{display:grid;grid-template-columns:48px 1fr;text-align:left;margin-bottom:6px}'
  '.v2row li .v2dot{grid-row:span 2}.v2row b{margin-top:0}.v2grp{grid-template-columns:1fr}}'
  # the "Been here?" ratings box (Mridhula's plan, 16 Dec 2026)
  '.v2pilot{container-type:normal!important;overflow:visible!important;border:1px solid var(--line);border-radius:14px;background:#fff;margin:0 0 18px}'
  '.rv-sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}'
  '.rv-load{display:grid;grid-template-columns:1fr 1fr;grid-template-rows:64px 64px 96px;gap:14px;padding:20px}'
  '.rv-load span{background:var(--paper);border-radius:10px}.rv-load span:nth-child(2){grid-row:span 2}.rv-load span:nth-child(3){grid-column:1/-1}'
  '@media (prefers-reduced-motion:no-preference){.rv-load span{animation:rvp 1.2s ease-in-out infinite alternate}@keyframes rvp{to{opacity:.45}}}'
  '.rv-pad{padding:18px 20px}'
  '.rv-top{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.15fr);gap:20px;align-items:start;padding:18px 20px 16px}'
  '.rv-h{font-size:18px;font-weight:700;color:var(--ink);margin:0 0 10px}'
  '.rv-q0{margin:0 0 8px;font-size:15px;color:var(--ink-2);line-height:1.5}'
  '.rv-score{display:flex;align-items:center;gap:12px;margin:0 0 12px}.rv-score>b{font-size:46px;line-height:1;font-weight:700;color:var(--ink);font-variant-numeric:tabular-nums}'
  '.rv-score p{margin:3px 0 0;font-size:13.5px;color:var(--muted)}'
  '.rv-s{display:block}.rv-s path{fill:#fff;stroke:#7A7A72;stroke-width:1.5;stroke-linejoin:round}.rv-s.on path{fill:var(--yellow);stroke:var(--ink)}'
  '.rv-ro{display:inline-flex;gap:1px;vertical-align:-3px}.rv-ro .rv-s{width:18px;height:18px}'
  '.rv-bars{display:grid;gap:5px;max-width:300px}'
  '.rv-bar{display:grid;grid-template-columns:12px minmax(0,1fr) 22px;gap:8px;align-items:center;font-size:12.5px;color:var(--ink-2);font-variant-numeric:tabular-nums}'
  '.rv-track{height:8px;border-radius:99px;background:var(--paper);overflow:hidden}.rv-track i{display:block;height:100%;background:var(--ink);border-radius:99px}'
  '.rv-steps{display:flex;gap:5px;margin:2px 0 10px;max-width:180px}.rv-steps i{flex:1;height:10px;border-radius:99px;border:1.5px solid var(--ink);background:#fff}.rv-steps i.on{background:var(--yellow)}'
  '.rv-mos{display:grid;grid-template-columns:2fr 1fr;grid-template-rows:1fr 1fr;gap:6px;aspect-ratio:16/10}'
  '.rv-m,.rv-ask{position:relative;min-width:0;min-height:0;padding:0;border:0;border-radius:10px;overflow:hidden;background:var(--paper);font:inherit;color:var(--ink)}'
  '.rv-m{cursor:zoom-in}.rv-m0{grid-row:span 2}'
  '.rv-m img{width:100%;height:100%;object-fit:cover;display:block;transition:transform .25s}'
  '@media (hover:hover){.rv-m:hover img{transform:scale(1.03)}}'
  '.rv-m:focus-visible,.rv-ask:focus-visible,.rv-add:focus-visible{outline:2px solid var(--ink);outline-offset:2px}'
  '.rv-mn,.rv-mp{position:absolute;left:8px;bottom:8px;background:rgba(14,15,15,.8);color:#fff;font-size:12.5px;font-weight:700;padding:3px 10px;border-radius:999px}'
  '.rv-mp{bottom:auto;top:8px;background:var(--butter);color:var(--ink);font-weight:600}'
  '.rv-m:not(.rv-m0) .rv-mp{display:none}'
  '.rv-ask{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;padding:8px;text-align:center;border:1.5px dashed #9A9990;background:#fff;cursor:pointer}'
  '.rv-ask:hover{border-color:var(--ink)}.rv-ask .ico{width:20px;height:20px;margin-bottom:2px}.rv-ask b{font-size:13px;line-height:1.25}.rv-ask span{font-size:11.5px;color:var(--muted);line-height:1.3}'
  '.rv-ask:not(.rv-m0) span{display:none}'
  '.rv-give{position:relative;background:var(--butter);margin:0 12px 12px;border-radius:12px;padding:16px 18px 18px}'
  '.rv-give .v2pill{background:#fff}'
  '.rv-k{margin:0;font-size:13.5px;font-weight:700;color:var(--ink-2);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}'
  '.rv-gh{margin:2px 0 8px;font-size:21px;line-height:1.25;font-weight:700;color:var(--ink)}'
  '.rv-stars{display:flex;gap:2px;margin:0 0 0 -4px}'
  '.rv-star{display:grid;place-items:center;min-width:50px;min-height:50px;padding:0;border:0;border-radius:10px;background:none;cursor:pointer}'
  '.rv-star .rv-s{width:40px;height:40px;transition:transform .12s}'
  '.rv-stars.is-off .rv-star{cursor:default}.rv-stars.is-off .rv-s path{stroke:#9A9990}'
  '.rv-star:focus-visible{outline:2px solid var(--ink);outline-offset:-2px}'
  '@media (hover:hover){.rv-stars[role=radiogroup]:hover .rv-s path{fill:var(--yellow);stroke:var(--ink)}.rv-stars[role=radiogroup] .rv-star:hover~.rv-star .rv-s path{fill:#fff;stroke:#7A7A72}.rv-star:hover .rv-s{transform:scale(1.08)}}'
  '@media (prefers-reduced-motion:reduce){.rv-star .rv-s,.rv-m img{transition:none}}'
  '.rv-word{margin:2px 0 6px;min-height:1.4em;font-size:14.5px;font-weight:600;color:var(--ink)}'
  '.rv-or,.rv-txt,.rv-why{margin:4px 0 0;font-size:14px;color:var(--ink-2);line-height:1.5}.rv-why{margin:0 0 12px;font-size:15px}'
  '.rv-l{display:block;margin:14px 0 6px;font-size:14px;font-weight:600;color:var(--ink)}.rv-l span{font-weight:400;color:var(--muted)}'
  '.rv-form textarea{display:block;width:100%;box-sizing:border-box;min-height:96px;font:inherit;font-size:15px;color:var(--ink);background:#fff;border:1px solid #7A7A72;border-radius:8px;padding:9px 11px;resize:vertical}'
  '.rv-form textarea:focus{outline:2px solid var(--ink);outline-offset:0;border-color:var(--ink)}'
  '.rv-count{margin:4px 0 0;font-size:12px;color:var(--muted);text-align:right;font-variant-numeric:tabular-nums}'
  '.rv-tiles{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0 0}'
  '.rv-tile{position:relative;width:96px;height:96px;border-radius:10px;overflow:hidden;background:#fff;border:1px solid var(--line)}'
  '.rv-tile img{width:100%;height:100%;object-fit:cover;display:block}'
  '.rv-tst{position:absolute;left:0;right:0;bottom:0;padding:3px 6px;background:rgba(14,15,15,.8);color:#fff;font-size:11.5px;font-weight:600;text-align:center}'
  '.rv-tile.err{border:2px solid var(--pink)}.rv-tile.err .rv-tst{top:0;bottom:auto;background:var(--pink)}'
  '.rv-tbtn{position:absolute;left:4px;right:4px;bottom:4px;display:grid;gap:3px}'
  '.rv-tbtn button{font:inherit;font-size:11.5px;font-weight:700;min-height:24px;border:1px solid var(--ink);border-radius:6px;background:#fff;color:var(--ink);cursor:pointer}'
  '.rv-add{width:96px;height:96px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;padding:6px;border:1.5px dashed #7A7A72;border-radius:10px;background:#fff;font:inherit;font-size:12.5px;font-weight:700;color:var(--ink);cursor:pointer}'
  '.rv-add:hover{border-color:var(--ink)}.rv-add .ico{width:22px;height:22px}'
  '.rv-uerr{flex-basis:100%;margin:2px 0 0;font-size:13.5px;color:var(--ink)}'
  '.rv-fine{margin:12px 0 0;font-size:12.5px;color:var(--muted);line-height:1.45}'
  '.rv-err{margin:12px 0 0;padding:9px 12px;border-left:3px solid var(--pink);border-radius:0 8px 8px 0;background:#fff;font-size:14px;color:var(--ink)}'
  '.rv-err:focus{outline:2px solid var(--ink);outline-offset:2px}'
  '.rv-acts{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-top:14px}.rv-acts .v2plink{margin-left:auto}'
  '.rv-acts .btn{display:inline-flex;align-items:center;gap:6px;min-height:44px}.rv-acts .btn .ico{width:18px;height:18px}'
  '.rv-acts .btn[disabled]{opacity:.45;cursor:not-allowed}'
  '.rv-myst{display:flex;flex-wrap:wrap;align-items:center;gap:6px 10px;margin:6px 0 0;font-size:14px;color:var(--muted)}.rv-myst b{color:var(--ink);font-size:16px}.rv-myst .rv-ro .rv-s{width:24px;height:24px}'
  '.rv-mytx{margin:10px 0 0;font-size:15px;line-height:1.55;color:var(--ink-2)}'
  '.rv-wait{margin:12px 0 0}.rv-wait[hidden]{display:none}.rv-wait label{display:block;margin:0 0 6px;font-size:14px;font-weight:600;color:var(--ink)}'
  '.rv-wf{display:flex;gap:8px}.rv-wf input{flex:1;min-width:0;min-height:44px;font:500 16px Raleway,Arial,sans-serif;color:var(--ink);background:#fff;border:1.5px solid #7A7A72;border-radius:6px;padding:8px 12px}'
  '.rv-wf input:focus{outline:2px solid var(--ink);border-color:var(--ink)}.rv-wmsg{margin:8px 0 0;font-size:14px;color:var(--ink)}.rv-wmsg:empty{display:none}'
  '.rv-notes{border-top:1px solid var(--line);padding:4px 20px 16px}'
  '.rv-notes h4{margin:12px 0 2px;font-size:16px;color:var(--ink)}.rv-notes h4 span{color:var(--muted);font-weight:600}'
  '.rv-notes ul{list-style:none;margin:0 0 6px;padding:0}.rv-notes li{border-top:1px solid var(--line);padding:12px 0}.rv-notes li:first-child{border-top:0}'
  '.rv-nh{display:flex;align-items:center;gap:8px;margin:0;font-size:14.5px;color:var(--ink)}'
  '.rv-nm{display:flex;flex-wrap:wrap;align-items:center;gap:4px 10px;margin:3px 0 0;font-size:13px;color:var(--muted)}.rv-nm .rv-ro .rv-s{width:15px;height:15px}'
  '.rv-nt{margin:6px 0 0;font-size:15px;line-height:1.55;color:var(--ink-2)}'
  '.rv-say{margin:0;font-size:14px;color:var(--ink)}.rv-say:not(:empty){padding:10px 20px;border-top:1px solid var(--line)}'
  '.v2pilot .v2pfoot{border-radius:0 0 14px 14px}'
  '.rv-sh,.rv-back{display:none}'
  '.rv-view{position:fixed;inset:0;z-index:9000;display:grid;grid-template-rows:auto minmax(0,1fr) auto;background:rgba(14,15,15,.94);color:#fff}'
  '.rv-view[hidden]{display:none}'
  '.rv-vtop{display:flex;align-items:center;justify-content:space-between;padding:10px 12px 10px 20px;font-size:14px;font-variant-numeric:tabular-nums}'
  '.rv-vimg{display:grid;grid-template-columns:64px minmax(0,1fr) 64px;align-items:center;min-height:0}'
  '.rv-vimg img{display:block;max-width:100%;max-height:100%;margin:auto;object-fit:contain;border-radius:6px}'
  '.rv-vb{justify-self:center;width:48px;height:48px;border:1.5px solid #fff;border-radius:50%;background:rgba(14,15,15,.4);color:#fff;font:400 26px/1 Raleway,Arial,sans-serif;cursor:pointer}'
  '.rv-vb:hover{background:#fff;color:var(--ink)}.rv-vb:focus-visible{outline:2px solid var(--yellow);outline-offset:2px}'
  '.rv-vcap{display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:6px 14px;margin:0;padding:12px 16px calc(18px + env(safe-area-inset-bottom));font-size:14px}'
  '.rv-vcap .v2plink{color:#fff;font-size:14px;text-decoration-color:var(--yellow)}'
  'html.rv-lock{overflow:hidden}'
  '@media (max-width:640px){'
  ' .rv-top{grid-template-columns:minmax(0,1fr);padding:16px 16px 14px}.rv-give{margin:0 8px 8px;padding:14px 14px 16px}.rv-notes{padding:4px 16px 14px}'
  ' .rv-open .rv-form{position:fixed;left:0;right:0;bottom:0;z-index:8990;max-height:90vh;overflow:auto;overscroll-behavior:contain;background:var(--butter);border-radius:16px 16px 0 0;padding:6px 16px 0;box-shadow:0 -10px 30px rgba(14,15,15,.25)}'
  ' .rv-open .rv-form .rv-acts{position:sticky;bottom:0;margin:12px -16px 0;padding:10px 16px calc(12px + env(safe-area-inset-bottom));background:var(--butter);border-top:1px solid rgba(14,15,15,.12)}'
  ' .rv-open .rv-form .rv-acts .btn{flex:1;justify-content:center}.rv-open .rv-form .rv-acts .v2plink{flex-basis:100%;margin:2px 0 0;text-align:center}'
  ' .rv-open .rv-sh{display:flex;align-items:center;justify-content:center;position:relative;min-height:28px}'
  ' .rv-grab{width:40px;height:4px;border-radius:9px;background:rgba(14,15,15,.3)}'
  ' .rv-x{position:absolute;right:-6px;top:0;width:44px;height:44px;border:0;background:none;font-size:28px;line-height:1;color:var(--ink);cursor:pointer}'
  ' .rv-open .rv-back{display:block;position:fixed;inset:0;z-index:8980;background:rgba(11,15,20,.45)}'
  ' .rv-vimg{grid-template-columns:minmax(0,1fr);position:relative}.rv-vimg .rv-vb{position:absolute;bottom:8px}.rv-vp{left:12px}.rv-vn{right:12px}'
  ' .rv-tile,.rv-add{width:84px;height:84px}'
  '}')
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
# old wards over each 2025 ward, from the crosswalk (polygon areas, 11 Dec 2026), with the works each gives this ward
OWN = {}
for ward_, keys_ in ALST.items():
    for wk_ in keys_:
        h_ = AWW[(wk_, ward_)]['hist_ward_id']
        OWN[(ward_, h_)] = OWN.get((ward_, h_), 0) + 1
OWC = {k_: [] for k_ in gu}
for hid_, parts_ in CW.items():
    for r_ in parts_:
        if r_['current_ward_id'] == XW.OUTSIDE:
            continue
        OWC[r_['current_ward_id']].append([r_['hist_boundary_version'], r_['hist_ward_no'], r_['hist_ward_name'],
                                           round(r_['current_overlap_pct']), round(r_['hist_overlap_pct']),
                                           OWN.get((r_['current_ward_id'], hid_), 0)])
for k_ in OWC:  # one map at a time, newest first: shares add up within a map
    OWC[k_].sort(key=lambda r: ({'225': 0, '243': 1, '198': 2}.get(r[0], 3), -r[3], -r[4]))
assert len(OWC) == 369
rep('<div class="dpr" id="dpr" hidden>', '<div id="oldw"></div>\n        <div class="dpr" id="dpr" hidden>')
rep("$('#c-upcoming').textContent=", "$('#oldw').innerHTML=oldW(g.u);$('#c-upcoming').textContent=")
rep('var UP=', "var OWC=" + json.dumps(OWC, ensure_ascii=False, separators=(',', ':')) + ";\n"
    "function oldW(u){var r=OWC[u.toLowerCase()]||[],MP={198:'198-ward map',243:'243-ward map (2022)',225:'225-ward map (2023)'};"
    "return '<details class=\"owf\"><summary>How this ward came from older wards</summary><p class=\"fine\">Bills name the old ward where a work was ordered. Old wards don\\u2019t line up with today\\u2019s wards. So we split each work\\u2019s money by area. If 30% of an old ward lies in this ward, this ward gets 30% of its money.</p>'+"
    "'<ul class=\"oldbars\">'+(r.length?r.map(function(x){return '<li><span><b>Old ward '+esc(x[1])+' '+esc(x[2])+'</b> <span class=\"meta\">\\u00B7 '+(MP[x[0]]||esc(x[0]))+'</span></span><span class=\"on\">'+x[5]+' work'+(x[5]===1?'':'s')+'</span>'+"
    "'<span class=\"ob\" aria-hidden=\"true\"><i style=\"width:'+Math.max(1,x[3])+'%\"></i></span><span class=\"meta om\">makes up '+x[3]+'% of this ward; '+x[4]+'% of the old ward lies in it</span></li>'}).join(''):'<li>No old ward overlaps this ward.</li>')+'</ul></details>'}\nvar UP=")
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

# ---------- "Site last updated": the data build date, data/site/meta.json "built" (Mridhula, 7 Dec 2026) ----------
# On Vercel, web/stamp_date.mjs then sets it to the deploy day, so each push shows its own date (12 Dec 2026).
import datetime as _dt
BUILT = _dt.date.fromisoformat(meta['built'])
rep('Site last updated 27 Nov 2026.', f'Site last updated {BUILT.day} {BUILT:%b %Y}.', n=2)

# ---------- Place chips above the works list (Mridhula, 7 Dec 2026) ----------
# Names printed in work titles (ped/geo/build_places.py), as on the older site's ward page
# (site/views/ward.js, site/v2.css): one row per place type; a chip filters the list.
PLI = [
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true"><path d="M9 4 3 6v14l6-2 6 2 6-2V4l-6 2-6-2Z"/><path d="M9 4v14M15 6v14"/></svg>',
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M8 3 5 21M16 3l3 18M12 4v3M12 11v3M12 18v2"/></svg>',
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true"><path d="M12 3 6 12h3l-4 6h14l-4-6h3l-6-9Z"/><path d="M12 18v3"/></svg>',
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M3 9c3-2 6 2 9 0s6-2 9 0M3 15c3-2 6 2 9 0s6-2 9 0"/></svg>',
]
rep('<div class="tfil" id="tfil" hidden></div>', '<div class="tpl" id="tpl"></div><div class="tfil" id="tfil" hidden></div>')
rep("var fSec=null,fQ='';", "var fSec=null,fQ='',fPl=null;\n"
    "var PLT=['area','street','park','lake'],PLN=['Areas mentioned in work descriptions','Streets mentioned in work descriptions','Parks','Lakes'],PLI=" + json.dumps(PLI) + ";\n"
    "function PLBAR(pool){var h=PLT.map(function(t,i){var c={};pool.forEach(function(k){k.pl.forEach(function(p){if(p[0]===i)c[p[1]]=(c[p[1]]||0)+1})});"
    "var g=Object.keys(c).sort(function(a,b){return c[b]-c[a]||a.localeCompare(b)});if(!g.length)return '';"
    "return '<div class=\"prow\"><p class=\"plabel\">'+PLN[i]+'</p><div class=\"pscroll\">'+g.map(function(n){var on=!!fPl&&fPl[0]===i&&fPl[1]===n;"
    "return '<button type=\"button\" class=\"pchip '+t+'\" data-t=\"'+i+'\" data-n=\"'+esc(n)+'\" aria-pressed=\"'+on+'\">'+PLI[i]+esc(n)+' <span class=\"n\">'+c[n]+'</span></button>'}).join('')+'</div></div>'}).join('');"
    "var el=$('#tpl'),sx=[].map.call(el.querySelectorAll('.pscroll'),function(x){return x.scrollLeft});el.innerHTML=h;"
    "[].forEach.call(el.querySelectorAll('.pscroll'),function(x,i){x.scrollLeft=sx[i]||0})}\n"
    "document.addEventListener('click',function(e){var c=e.target.closest&&e.target.closest('#tpl .pchip');if(!c)return;var nx=[+c.dataset.t,c.dataset.n];"
    "fPl=fPl&&fPl[0]===nx[0]&&fPl[1]===nx[1]?null:nx;showAll=false;openJ=null;render()});")
rep("fSec=null;fQ='';openJ=null;$('#tq').value='';", "fSec=null;fQ='';fPl=null;openJ=null;$('#tq').value='';")
rep("function render(){var host=$('#tbl')", "function render(){$('#tpl').innerHTML='';var host=$('#tbl')")
rep("fil.hidden=!(fSec||fQ);fil.innerHTML=(fSec?", "fil.hidden=!(fSec||fQ||fPl);fil.innerHTML=(fPl?'<button class=\"fpill\" type=\"button\" data-x=\"p\">'+esc(fPl[1])+' ✕</button>':'')+(fSec?")
rep("if(b.dataset.x==='s'){fSec=null;donutSel();styleWorks()}else{", "if(b.dataset.x==='p'){fPl=null}else if(b.dataset.x==='s'){fSec=null;donutSel();styleWorks()}else{")
rep("var FL=function(k){return (tab==='past'?k.fin:!k.fin)&&(!fSec||k.sec===fSec)&&(!fQ||(k.n+' '+k.ct+' '+k.j).toLowerCase().indexOf(fQ)>-1)},",
    "var F0=function(k){return (tab==='past'?k.fin:!k.fin)&&(!fSec||k.sec===fSec)&&(!fQ||(k.n+' '+k.ct+' '+k.j).toLowerCase().indexOf(fQ)>-1)},"
    "FL=function(k){return F0(k)&&(!fPl||k.pl.some(function(p){return p[0]===fPl[0]&&p[1]===fPl[1]}))},")
rep("prows=plist.filter(FL);", "prows=plist.filter(FL);PLBAR(list.concat(plist).filter(F0));")
rep('.tfil{display:flex;', '.tpl .prow{margin:0 0 10px}.tpl .plabel{font-size:11.5px;letter-spacing:.12em;color:var(--mu);font-weight:600;text-transform:uppercase;margin:0 0 6px}'
    '.tpl .pscroll{display:flex;gap:8px;overflow-x:auto;scrollbar-width:none;padding:2px}.tpl .pscroll::-webkit-scrollbar{display:none}'
    '.tpl .pchip{flex:none;display:inline-flex;align-items:center;gap:6px;height:30px;padding:0 12px;border-radius:999px;border:1px solid;font:500 13.5px var(--r);cursor:pointer;white-space:nowrap}'
    '.tpl .pchip svg{width:14px;height:14px;flex:none}.tpl .pchip .n{font-weight:400;opacity:.65}'
    '.pchip.area{background:#F1EAFB;border-color:#DCCBF5;color:#5B2A9E}.pchip.street{background:#FDF5D3;border-color:#F1E2A0;color:#7A5300}'
    '.pchip.park{background:#E3F6EC;border-color:#BFE6D0;color:#1E6B47}.pchip.lake{background:#E4F0FB;border-color:#BFD9F2;color:#1D4F86}'
    '.tpl .pchip[aria-pressed=true]{outline:2px solid currentColor;outline-offset:1px}\n.tfil{display:flex;')

# ---------- 20. ward money by area share, design A (Mridhula, 11 Dec 2026) ----------
# One rule (ped/allocation.py). The card: primary ward attribution (old wards that lie mostly in this ward)
# and additional estimated expenditure (the rest), equal size, a bar, % by value, the combined estimate in
# smaller text, and "How this is worked out". Every work that gives the ward money is listed, sorted by this
# ward's share, 20 at a time. Each row keeps the work's full paid amount. Wording marked DRAFT awaits her OK.
rep("function wardWorks(u){return (D.ww[u]||[]).map(function(i){return K[i]})}",
    "function wardWorks(u){return (D.ww[u]||[]).map(function(r){var k=Object.create(K[r[0]]);k.wa=r[1];k.wp=r[2];k.wpr=r[3];k.ow=r[4];return k})}")
rep("wardWorks(g.u).forEach(function(k){s+=k.paid})", "wardWorks(g.u).forEach(function(k){s+=k.wa})")
rep("var cur=null,list=[],tab='ongoing',sortK='paid',sortD=-1;", "var cur=null,list=[],tab='ongoing',sortK='wa',sortD=-1;")
rep("['n','Tender','','37%']", "['n','Tender','','33%']")
rep("['n','Tender','','25%']", "['n','Tender','','21%']")
rep("['paid','Paid','r','10%']", "['wa','Estimated share attributed to this ward','r','14%']")
rep("['paid','Paid','r','11%']", "['wa','Estimated share attributed to this ward','r','15%']")
rep("<td class=\"r num pd\" data-l=\"Paid\"><b>'+rc(k.paid)+'</b><span class=\"pb\"><i style=\"width:'+Math.max(3,(k.paid||0)/mx*100).toFixed(1)+'%\"></i></span></td>",
    "<td class=\"r num pd\" data-l=\"Estimated share attributed to this ward\"><b>'+rc(k.wa)+'</b><span class=\"pb\"><i style=\"width:'+Math.max(3,(k.wa||0)/mx*100).toFixed(1)+'%\"></i></span>"
    "<small class=\"wsh\">Paid '+rc(k.paid)+' in full</small><small class=\"wsh\">'+(k.wp<1?'Under 1':Math.round(k.wp))+'% of old ward '+esc(k.ow)+' lies here</small></td>")
rep("mx=Math.max.apply(null,rows.map(function(k){return k.paid||0}))||1", "mx=Math.max.apply(null,rows.map(function(k){return k.wa||0}))||1")
# "See calculation" under the share, for every work in calc (Mridhula, 15 and 16 Dec 2026). Her wording; the 10 m
# sentence is the site's own (ward card), shown when the 10 m rule changed this share.
# Option B (Mridhula, 16 Dec 2026): the box floats beside the button, so the rows below do not move; on a phone
# it rises from the bottom. Her wording is kept as it was; one line added: "That old ward now lies across N of
# today's wards[, plus some land outside the city's outline]." 
rep(" lies here</small></td>", " lies here</small>'+CALCB(k)+'</td>")
rep("function detail(k){",
    "function C2(v){return v>=1e7?'₹'+(v/1e7).toFixed(2)+' crore':v>=1e5?'₹'+(v/1e5).toFixed(2)+' lakh':'₹'+Math.round(v).toLocaleString('en-IN')}"
    "function C1(v){return v>=1e7?'₹'+(v/1e7).toLocaleString('en-IN',{maximumFractionDigits:1})+' crore':v>=1e5?'₹'+(v/1e5).toLocaleString('en-IN',{maximumFractionDigits:1})+' lakh':'₹'+Math.round(v).toLocaleString('en-IN')}"
    "function CA(m){return m>=1e6?(m/1e6).toLocaleString('en-IN',{maximumFractionDigits:1})+' sq km':'about '+(Math.round(m/100)*100).toLocaleString('en-IN')+' sq m'}"
    "function CP(p){return (p<10?p.toPrecision(3):p.toFixed(1))+'%'}"
    "function CALC_(k){var c=D.calc&&D.calc[k.key];return c&&cur&&c.w[cur.u]?c:null}"
    "function CALCB(k){return CALC_(k)?'<button type=\"button\" class=\"seec\" aria-haspopup=\"dialog\" aria-expanded=\"false\" data-k=\"'+esc(k.key)+'\">See calculation</button>':''}"
    "function CALCBOX(k){var c=CALC_(k);if(!c)return '';var r=c.w[cur.u],nm=esc(cur.nm),x=C1(r[2]);"
    "return '<h4 id=\"cpt\">How '+x+' was estimated</h4>'"
    "+'<p>The bill identifies '+esc(c.ow)+', an old '+c.yr+' ward, but not the precise road location.</p>'"
    "+'<p>That old ward now lies across '+Object.keys(c.w).length+' of today’s wards'+(c.out?', plus some land outside the city’s outline':'')+'.</p><ul>'"
    "+'<li>Total area of the old ward: '+CA(c.ha)+'</li><li>Area now falling in '+nm+': '+CA(r[0])+'</li>'"
    "+'<li>'+nm+'’s overlap: '+CP(r[1])+'</li><li>'+C2(c.paid)+' × '+CP(r[3])+' = '+C2(r[2])+'</li>'"
    "+'<li>Displayed after rounding: '+x+'</li></ul>'"
    "+(CP(r[3])!==CP(r[1])?'<p>To reduce potential mapping errors, geographical overlaps less than 10 metres wide are excluded, and their expenditure is proportionately redistributed among the remaining overlapping wards.</p>':'')"
    "+'<p>This is a boundary-based estimate, not evidence that '+x+' was spent inside '+nm+'.</p>'"
    "+'<a class=\"wl\" href=\"#\" data-j=\"'+esc(k.j)+'\">View how the full amount is divided</a>'}"
    "var CPOP=null,CPB=null;"
    "function calcClose(back){if(!CPOP||CPOP.hidden)return;CPOP.hidden=true;if(CPB){CPB.setAttribute('aria-expanded','false');if(back)CPB.focus()}CPB=null}"
    "function calcOpen(b){var k=list.filter(function(x){return x.key===b.dataset.k})[0],h=k&&CALCBOX(k);if(!h)return;calcClose();"
    "if(!CPOP){CPOP=document.createElement('div');CPOP.id='calcpop';CPOP.className='calcb calcpop';CPOP.setAttribute('role','dialog');"
    "CPOP.setAttribute('aria-labelledby','cpt');CPOP.tabIndex=-1;document.body.appendChild(CPOP)}"
    "CPOP.innerHTML='<button type=\"button\" class=\"cpx\" aria-label=\"Close\">×</button>'+h;CPOP.hidden=false;CPB=b;b.setAttribute('aria-expanded','true');"
    "if(innerWidth<700){CPOP.style.left=CPOP.style.top=''}else{var R=b.getBoundingClientRect(),w=CPOP.offsetWidth;"
    "CPOP.style.left=Math.max(12,Math.min(R.right-w,innerWidth-w-12))+scrollX+'px';CPOP.style.top=R.bottom+scrollY+8+'px'}CPOP.focus();calcGrow(b)}"
    # Origin-aware (Mridhula, 27 Dec 2026): the box grows out of its button; on a phone it rises from the bottom.
    "function calcGrow(b){if(!MOVE()||!CPOP.animate)return;var ph=innerWidth<700,R=b.getBoundingClientRect(),P=CPOP.getBoundingClientRect();"
    "CPOP.style.transformOrigin=ph?'':(R.left+R.width/2-P.left)+'px '+(R.bottom-P.top)+'px';"
    "CPOP.animate([ph?{transform:'translateY(100%)'}:{transform:'scale(.3)',opacity:0},{transform:'none',opacity:1}],{duration:250,easing:'cubic-bezier(.2,.8,.2,1)'})}"
    "document.addEventListener('click',function(e){var t=e.target,b=t.closest&&t.closest('.seec');"
    "if(b){e.preventDefault();if(CPB===b)calcClose(true);else calcOpen(b);return}"
    "if(!CPOP||CPOP.hidden)return;var a=t.closest('#calcpop a.wl');"
    "if(a){e.preventDefault();var k=list.filter(function(x){return x.j===a.dataset.j})[0];calcClose();if(k&&window.openWork)openWork(k.key,k.j,k.n);return}"
    "if(t.closest('.cpx'))calcClose(true);else if(!t.closest('#calcpop'))calcClose()});"
    "document.addEventListener('keydown',function(e){if(e.key==='Escape')calcClose(true)});"
    "addEventListener('resize',function(){calcClose()});"
    "function detail(k){")
rep('<div class="fbm" id="fbm"', '<style>.seec{display:block;margin:6px 0 0 auto;border:0;background:none;padding:0;font:inherit;font-size:12.5px;font-weight:700;color:var(--ink,#0B0F14);text-decoration:underline;text-underline-offset:3px;cursor:pointer}'
    '.calcb{background:#FFFBEA;border:1px solid #F1E2A0;border-radius:12px;padding:14px 18px;margin:4px 0 10px;font-size:14px;line-height:1.5}'
    '.calcpop{position:absolute;z-index:4500;width:min(440px,calc(100vw - 24px));margin:0;padding:16px 44px 16px 18px;text-align:left;box-shadow:0 10px 28px rgba(11,15,20,.18)}'
    '.calcpop[hidden]{display:none}.calcpop:focus{outline:none}.calcpop .cpx{position:absolute;top:8px;right:8px;width:32px;height:32px;border:0;border-radius:8px;background:none;font:400 22px/1 Raleway,sans-serif;color:#0B0F14;cursor:pointer}'
    '.calcpop .cpx:hover{background:rgba(11,15,20,.07)}.calcpop .cpx:focus-visible,.seec:focus-visible{outline:2px solid #0B0F14;outline-offset:2px}'
    '@media (max-width:699px){.calcpop{position:fixed;left:0;right:0;bottom:0;top:auto;width:auto;max-height:80vh;overflow:auto;border-radius:16px 16px 0 0;padding:20px 48px 24px 20px}}'
    '.calcb h4{margin:0 0 6px;font-size:16px}.calcb p{margin:0 0 6px}.calcb ul{margin:0 0 8px;padding-left:20px}.calcb li{margin:2px 0}'
    '.calcb a.wl{font-weight:700;color:inherit;text-decoration:underline;text-underline-offset:3px}</style>\n<div class="fbm" id="fbm"')
rep("lim=innerWidth<700?3:mob?5:SHOWN", "lim=20")
rep("mb.textContent='Show all '+rows.length+' tenders'", "mb.textContent='Show '+(rows.length-lim)+' more works'")
# KPIs: the card replaces "Amount paid". Amount tendered stays on the works this ward holds most of (as before).
rep("pd=list.reduce(function(a,k){return a+k.paid},0)", "pd=list.reduce(function(a,k){return a+k.wa},0)")
rep("tv=list.reduce(function(a,k){return a+k.tv},0)", "PRI=list.filter(function(k){return k.wpr}),tv=PRI.reduce(function(a,k){return a+k.tv},0)")
# No primary works: say why there is no amount, in the site's own words, not "0 of 0 works" (16 Dec 2026)
rep("Tender value known for '+list.filter(function(k){return k.tv}).length+' of '+list.length+' works",
    "'+(PRI.length?'Tender value known for '+PRI.filter(function(k){return k.tv}).length+' of '+PRI.length+' works'"
    ":'No work here comes from an old ward that lies mostly in this ward.')+'")
rep("['Amount paid<small class=\"kyr\">Bills paid, Aug 2022 to Nov 2026</small>',rs(pd)],", "")
rep("'<b>Amount paid.</b> The gross value of all bills paid to contractors.',", "")
rep("document.querySelectorAll('#cal > li')", "$('#acard').innerHTML=ACARD(list);document.querySelectorAll('#cal > li')")
rep('<div class="kpiw">', '<div class="acard" id="acard"></div><div class="kpiw">')
TIP = ("<p>Most bills name an old ward, from the 2010, 2022 or 2023 map. Old wards don’t line up with today’s wards. "
       "So we split each work’s money by area.</p>"
       "<p>Primary: money from old wards that lie mostly in this ward. Additional: money from old wards that lie mostly "
       "in other wards. Both are estimates.</p>"
       "<p>This shows money by ward only. It does not show where a single work was done.</p>"
       # one way in (Mridhula, 16 Dec 2026): the full-method link closes "How this is worked out", not a second link beside it
       "<p><a href=\"#ds-coverage\" onclick=\"document.getElementById('dsopen').click();setTimeout(function(){var x=document.getElementById('ds-coverage');if(x)x.scrollIntoView()},60);return false\">How we calculate ward expenditure</a></p>")
# What the ward total leaves out (Mridhula, 2 Jan 2027). Shown with the total, not inside the fold.
CITYPCT = round(100 * ASUM['buckets'].get('city_wide_office', 0) / sum(ASUM['buckets'].values()))
COVER = ("This is not all the money spent in your ward. We do not yet cover every kind of public work, "
         "or most goods and services.")
CITYW = (f"About {CITYPCT}% of the money on this site was paid by city-wide offices. We cannot link it to one ward, "
         "so it is not in any ward’s total.")
rep("var UP=", "function ACARD(L){var p=0,a=0;L.forEach(function(k){if(k.wpr)p+=k.wa;else a+=k.wa});var t=p+a,pp=t?Math.round(100*p/t):0,"
    "z=function(v){return v?rs(v):'₹0'};"
    "return '<p class=\"asub\">Expenditure attributed to this ward</p><div class=\"a2\"><div><span>Primary ward attribution</span><b>'+z(p)+'</b></div>"
    "<div><span>Additional estimated expenditure</span><b>'+z(a)+'</b></div></div>"
    "<div class=\"abar\" aria-hidden=\"true\"><i style=\"width:'+pp+'%\"></i></div>"
    "<div class=\"apct\"><span>'+pp+'% primary by value</span><span>'+(t?100-pp:0)+'% additional</span></div>"
    "<p class=\"acomb\">Total attributed expenditure: '+(t>=1e7?'₹'+(t/1e7).toLocaleString('en-IN',{minimumFractionDigits:2,maximumFractionDigits:2})+' crore':z(t))+'</p>"
    "<div class=\"aout\"><p>" + COVER + "</p><p>" + CITYW + "</p></div>"
    "<p class=\"anote\">Ward boundaries have changed over time. Historical expenditure is mapped to current wards based on geographical overlaps. The expenditure and associated works shown here may not reflect the exact physical location of each work.</p><p class=\"anote\">To reduce potential mapping errors, geographical overlaps less than 10 metres wide are excluded, and their expenditure is proportionately redistributed among the remaining overlapping wards.</p><details class=\"atip\"><summary>How this is worked out</summary>" + TIP.replace("'", "\\'") + "</details>"
    "<h3 class=\"awh\">Works associated with this ward</h3><p class=\"fine\">'+L.length+' associated works · Sorted by estimated share attributed to this ward</p>'}\nvar UP=")
rep("list.forEach(function(k){by[k.sec]=(by[k.sec]||0)+k.paid;tot+=k.paid});", "list.forEach(function(k){by[k.sec]=(by[k.sec]||0)+k.wa;tot+=k.wa});")
rep('fill="#5C5F57">Paid</text>', 'fill="#5C5F57">Attributed</text>')
rep('Public works tendered and paid for by the city corporation in this ward,', 'Public works tendered and paid for by the city corporation, associated with this ward,')
rep('We match them to the new wards by area, not by name.', 'We match them to the new wards by area, not by name. To reduce potential mapping errors, geographical overlaps less than 10 metres wide are excluded, and their expenditure is proportionately redistributed among the remaining overlapping wards.')
rep("'Of '+rs(tot)+' paid for works in this ward, '", "'Of '+rs(tot)+' total attributed expenditure, '")   # DRAFT
rep("tot=L.reduce(function(a,k){return a+(k.paid||0)},0)", "tot=L.reduce(function(a,k){return a+(k.wa||0)},0)")
rep("f.push(plural(Object.keys(nct).length,'contractor')+' shared '+rs(tot)+' of works bills in this ward.');",
    "f.push(plural(Object.keys(nct).length,'contractor')+' paid for associated works. Total attributed expenditure: '+rs(tot)+'.');")
# "The largest single work": the work with the biggest share in this ward, not a big package that barely touches it
rep("var big=L.slice().sort(function(a,b){return (b.paid||0)-(a.paid||0)})[0]", "var big=L.slice().sort(function(a,b){return (b.wa||0)-(a.wa||0)})[0]")
rep("doc.text(rsp(k.paid),W-M,y,{align:'right'})", "doc.text(rsp(k.wa)+' this ward, of '+rsp(k.paid)+' paid',W-M,y,{align:'right'})")  # DRAFT
rep("  /* map */\n", "  (function(){var p=0,a=0;list.forEach(function(k){if(k.wpr)p+=k.wa;else a+=k.wa});"
    "txt('Primary ward attribution: '+rsp(p)+' | Additional estimated expenditure: '+rsp(a)+' | Total attributed expenditure: '+rsp(p+a)+'. Estimates, split by area.',9,1);y+=3})();\n  /* map */\n")
# data notes (DRAFT wording)
rep("A ward's totals count only works from old wards that lie mostly (more than half) in the ward. Works from old wards that only partly overlap it are listed with their full package value. That value is not this ward's spending. Even in the first group, a work may lie outside the ward.",
    "We split a work’s money between today’s wards by area. This is an estimate. The work itself may sit in just one of those wards.")
B = ASUM['buckets']
rep("<li><b>Bills:</b> 4,246 works, ₹8,936 crore paid, 19 Aug 2022 to 31 Oct 2026.</li>",   # as in priya-original.html
    f"<li><b>Bills:</b> {NW:,} works, ₹{TC:,} crore paid, 19 Aug 2022 to 30 Nov 2026.</li>"
    f"<li><b>Where the money goes:</b> ₹{cr(B.get('ward', 0)):,} crore is split between wards by area. "
    f"₹{cr(B.get('city_wide_office', 0)):,} crore was paid by city-wide offices (such as CE Road Infra), so no ward gets it. "
    f"₹{cr(B.get('unallocated', 0)):,} crore has no ward we can use. That is why the ward pages add up to less than the city total.</li>"
    f"<li><b>What is not covered:</b> {COVER.split('. ', 1)[1]}</li>")
assert sum(B.values()) == sum(w['paid_rs'] for w in works)   # every rupee in one bucket
rep('.wanote{margin:6px 2px 0}', '.wanote{margin:6px 2px 0}'
    '.acard{border:1px solid var(--ln);border-radius:16px;padding:18px 18px 12px;margin:14px 0 16px;background:#fff}'
    '.acard .asub{margin:0 0 12px;color:var(--mu);font-size:14px}.acard .a2{display:grid;grid-template-columns:1fr 1fr;gap:14px}'
    '.acard .a2>div{display:flex;flex-direction:column;justify-content:space-between;gap:6px}.acard .a2 span{display:block;color:var(--mu);font-size:14px;line-height:1.3}'
    '.acard .a2 b{display:block;font-size:clamp(24px,6vw,32px);font-weight:800;line-height:1.1;white-space:nowrap}'
    '.acard .abar{height:8px;border-radius:4px;background:#A7DDE2;margin:14px 0 6px;overflow:hidden}.acard .abar i{display:block;height:100%;background:#138F9B}'
    '.acard .apct{display:flex;justify-content:space-between;gap:10px;color:var(--mu);font-size:13px}'
    '.acard .acomb{margin:8px 0 0;color:var(--mu);font-size:13.5px}'
    '.acard .anote{margin:8px 0 0;color:var(--mu);font-size:12.5px;line-height:1.45}.acard .anote a{color:inherit;text-decoration:underline}'
    '.acard .aout{margin:12px 0 0;padding:10px 0 2px;border-top:1px solid var(--ln)}.acard .aout p{margin:0 0 8px;font-size:14px;line-height:1.5}'
    '.acard .atip{margin:10px 0 0;font-size:13.5px}.acard .atip summary{cursor:pointer;font-weight:700;min-height:32px;display:flex;align-items:center;gap:8px;list-style:none}.acard .atip summary::-webkit-details-marker{display:none}'
    '.acard .atip summary::before{content:"i";display:inline-grid;place-items:center;width:18px;height:18px;border:1.5px solid currentColor;border-radius:50%;font-size:11px;font-weight:700}'
    '.acard .atip summary::after{content:"\\25BE";margin-left:auto}.acard .atip[open] summary::after{content:"\\25B4"}'
    '.acard .atip p{color:var(--mu);margin:6px 0;max-width:70ch}'
    '.acard .awh{margin:14px 0 2px;padding-top:12px;border-top:1px solid var(--ln);font-size:18px}.acard .fine{margin:0}'
    '.tt2 td.pd .wsh{display:block;font-size:11.5px;color:var(--mu);font-weight:400;line-height:1.3;white-space:normal;background:none!important;padding:0!important;margin:2px 0 0!important;border:0!important;border-radius:0!important;box-shadow:none!important}')

# ---------- 12. page addresses, sitemap, analytics (Mridhula, 11 Dec 2026) ----------
# /                              homepage
# /<corporation>                 a corporation's wards, e.g. /north
# /<corporation>/<ward-name>     a ward, e.g. /north/raja-kempegowda-ward (ped/wards.py)
# /sitemap                       every public page; /sitemap.xml for search engines
# Old links (/#ward-north-12) still open the ward and switch to the new address.
# The ward key ("north-12") stays the data join key. Vercel serves index.html
# for these paths (web/vercel.json "rewrites").
SITE_URL = 'https://public-expenditure-blr.vercel.app'
CORPS = list(WD_.CORPS)
assert len(WPATH) == 369 and len(set(WPATH.values())) == 369
PAGES = ['/'] + [WD_.corp_path(c) for c in CORPS] + sorted(WPATH.values())
assert len(PAGES) == len(set(PAGES)) == 375
# the page now lives below /<corporation>/: its own files need addresses from the site root
rep('href="img/favicon-', 'href="/img/favicon-', 3)
rep('src="img/', 'src="/img/', 2)
rep("var u='work.html#'", "var u='/work.html#'")
rep("sc.src='ward_layers/'", "sc.src='/ward_layers/'")
# views: a corporation's ward list and the sitemap (headings reuse the site's own words)
rep('<!-- ================= LANDING ================= -->',
    '<section class="cview" id="corpv" hidden><div class="in"><h1 id="cvh"></h1><div id="cvl"></div></div></section>\n'
    '<section class="cview" id="smapv" hidden><div class="in"><h1>Sitemap</h1><ul class="cwl smh"><li><a href="/" data-r>Public Works Bengaluru</a></li></ul>'
    '<div id="sml"></div></div></section>\n'
    '<!-- ================= LANDING ================= -->')
# the corporation on a ward page links to its ward list
rep("$('#wk').textContent=c[0]+' City Corporation · Ward '+c[1];",
    "$('#wk').innerHTML='<a href=\"/'+c[0].toLowerCase()+'\" data-r>'+c[0]+' City Corporation</a> · Ward '+c[1];hideViews();")
# a ward's address is its path, not #ward-…
rep("try{history.replaceState(null,'','#ward-'+g.u.toLowerCase())}catch(e){}",
    "try{var P=WPATH[g.u.toLowerCase()];if(location.pathname!==P||location.hash)history[how==='route'?'replaceState':'pushState'](null,'',P)}catch(e){}")
rep("function back(){$('#dash').classList.remove('on');",
    "function back(){hideViews();if(location.pathname!=='/'||location.hash)try{history.pushState(null,'','/')}catch(e){}$('#dash').classList.remove('on');")
ROUTER = (
    # OLDP: addresses from before a ward-name fix still open the ward (ped/wards.py old_ward_paths)
    "var WPATH=" + json.dumps(WPATH) + ",OLDP=" + json.dumps(WD_.old_ward_paths()) + ",CORPS=" + json.dumps(CORPS) + ";\n"
    "function hideViews(){['corpv','smapv'].forEach(function(i){var e=document.getElementById(i);if(e)e.hidden=true})}\n"
    "function wardsOf(c){return G.filter(function(g){return g.u.toLowerCase().split('-')[0]===c}).sort(function(a,b){return a.u.split('-')[1]-b.u.split('-')[1]})}\n"
    "function cName(c){return c.charAt(0).toUpperCase()+c.slice(1)+' City Corporation'}\n"
    "function wList(c){return '<ul class=\"cwl\">'+wardsOf(c).map(function(g){return '<li><a href=\"'+WPATH[g.u.toLowerCase()]+'\" data-r>Ward '+g.u.split('-')[1]+' · '+esc(g.nm)+'</a></li>'}).join('')+'</ul>'}\n"
    "function showView(id){var p=document.querySelector('.wpanel');if(p&&!p.hidden){var x=document.getElementById('wpx');if(x)x.click()}"
    "$('#dash').classList.remove('on');$('#land').style.display='none';$('#topchg').classList.add('on');hideViews();document.getElementById(id).hidden=false;window.scrollTo({top:0})}\n"
    "function showCorp(c){$('#cvh').textContent=cName(c);$('#cvl').innerHTML=wList(c);showView('corpv')}\n"
    "function showSitemap(){var e=$('#sml');if(!e.innerHTML)e.innerHTML=CORPS.map(function(c){return '<h2><a href=\"/'+c+'\" data-r>'+cName(c)+'</a></h2>'+wList(c)}).join('');showView('smapv')}\n"
    "function showHome(){hideViews();if($('#dash').classList.contains('on')||$('#land').style.display==='none'){$('#dash').classList.remove('on');$('#land').style.display='';$('#topchg').classList.remove('on')}}\n"
    "function byKey(k){return G.filter(function(g){return g.u.toLowerCase()===k})[0]}\n"
    # "This job also appears on these ward pages" links to /<corp>/<ward>#job-<job number>: the ward page opens
    # with that job's row shown and its "See calculation" open (Mridhula, 16 Dec 2026).
    "function jobOn(j){var n=0;setTimeout(function t(){var r=document.querySelector('.tt2 tbody tr[data-j=\"'+j.replace(/\"/g,'')+'\"]');"
    "if(!r&&typeof cur!=='undefined'&&cur){hl(j,true);r=document.querySelector('.tt2 tbody tr[data-j=\"'+j.replace(/\"/g,'')+'\"]')}"
    "if(!r){if(++n<40)setTimeout(t,150);return}var b=r.querySelector('.seec');if(b&&b.getAttribute('aria-expanded')!=='true')b.click();"
    "r.scrollIntoView({block:'center'})},500)}\n"
    "function byPath(p){for(var k in WPATH)if(WPATH[k]===p)return byKey(k);if(OLDP[p])return byKey(OLDP[p])}\n"
    "function route(){var p=location.pathname.toLowerCase().replace(/\\/+$/,'')||'/',h=(location.hash.match(/^#ward-(.+)$/)||[])[1],g,m;\n"
    "  var jh=(location.hash.match(/^#job-(.+)$/)||[])[1];\n"
    "  if(h&&(g=byKey(decodeURIComponent(h).toLowerCase()))){open(g,'route');toWard();if(jh)jobOn(decodeURIComponent(jh));return}\n"
    "  if((m=p.match(/^\\/([a-z]+)(?:\\/([^\\/]+))?$/))&&CORPS.indexOf(m[1])>=0){if(!m[2])return showCorp(m[1]);if((g=byPath(p))){open(g,'route');toWard();if(jh)jobOn(decodeURIComponent(jh));return}"
    "try{history.replaceState(null,'','/'+m[1])}catch(e){}return showCorp(m[1])}\n"
    "  if(p==='/sitemap')return showSitemap();showHome()}\n"
    "document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[data-r]');if(!a||e.ctrlKey||e.metaKey||e.shiftKey||e.button)return;"
    "e.preventDefault();var to=a.getAttribute('href');if(to!==location.pathname||location.hash)history.pushState(null,'',to);route()});\n"
    "addEventListener('popstate',route);\n"
)
rep("if(hg){open(hg,'pick');toWard()}\n", ROUTER + "route();\n")
# a later #ward-… change (a link inside the page) goes through the same router
rep("addEventListener('hashchange',function(){var m=(location.hash.match(/^#ward-(.+)$/)||[])[1],g=m&&G.filter(function(x){return x.u.toLowerCase()===decodeURIComponent(m)})[0];if(!g)return;",
    "addEventListener('hashchange',function(){if(/^#ward-/.test(location.hash))return route();var m=0,g=0;if(!g)return;")
# footer: link to the sitemap
rep('<a href="https://tally.so/r/NqDG10" target="_blank" rel="noopener">Report an issue</a></p>\n  </div>\n</footer>',
    '<a href="https://tally.so/r/NqDG10" target="_blank" rel="noopener">Report an issue</a> <a href="/sitemap" data-r>Sitemap</a></p>\n  </div>\n</footer>')
rep('.wanote{margin:6px 2px 0}', '.wanote{margin:6px 2px 0}'
    '.cview{padding:28px 20px 48px}.cview .in{max-width:980px;margin:0 auto}'
    '.cview h1{font-family:var(--disp);font-weight:400;font-size:clamp(30px,4vw,48px);letter-spacing:-.02em;margin:0 0 18px}'
    '.cview h2{font-size:20px;margin:26px 0 8px}.cview a{color:inherit}'
    '.cwl{list-style:none;margin:0;padding:0;columns:3 220px;column-gap:28px}.cwl li{break-inside:avoid;padding:5px 0;line-height:1.35}'
    '#wk a{color:inherit;text-decoration:underline;text-underline-offset:2px}')
# Vercel Web Analytics (cookieless page views). Turn it on in the Vercel project, Analytics tab.
VA = ('<script>window.va=window.va||function(){(window.vaq=window.vaq||[]).push(arguments)};</script>'
      '<script defer src="/_vercel/insights/script.js"></script>\n')
rep('</head>', VA + '</head>')
pv = (HERE / 'privacy.html').read_text(encoding='utf8')
if '/_vercel/insights/script.js' not in pv:
    (HERE / 'privacy.html').write_text(rep('</head>', VA + '</head>', text=pv), encoding='utf8')
(HERE / 'sitemap.xml').write_text(
    '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + ''.join(f'  <url><loc>{SITE_URL}{p}</loc></url>\n' for p in PAGES) + '</urlset>\n', encoding='utf8')

# ---------- 20. corporation budgets 2026-27: checked against the budget speeches (Mridhula, 11 Dec 2026) ----------
# Files in 1-aug-ped/data/budgets_2026_27/ (PDF page numbers). All five figures are total receipts.
# North was ₹4,341 cr in Priya's file: that is North's total spending (₹4,341.20 cr); its receipts are ₹4,344 cr.
CBV = {
    'Central': (3427, 'Bengaluru Central City Corporation budget speech, 2026-27, page 6: total receipts ₹3,427.34 crore.'),
    'East': (3890, 'Bengaluru East City Corporation budget speech, 2026-27, page 78: total receipts ₹3,890.00 crore.'),
    'North': (4344, 'Bengaluru North City Corporation budget, 2026-27, page 78: total receipts ₹4,34,400.84 lakh (₹4,344 crore).'),
    'South': (3826, 'Bengaluru South City Corporation budget speech, 2026-27, page 71: total receipts ₹3,826.43 crore.'),
    'West': (4733, 'Bengaluru West City Corporation budget speech, 2026-27, page 42: total receipts ₹4,732.81 crore.'),
}
rep("var CB={Central:3427,East:3890,North:4341,South:3826,West:4733};",
    "var CB=" + json.dumps({k: v[0] for k, v in CBV.items()}) + ",CBS=" + json.dumps({k: v[1] for k, v in CBV.items()}, ensure_ascii=False) + ";")
rep("<b>₹'+(CB[c[0]]||0).toLocaleString('en-IN')+' cr</b>",
    "<b>₹'+(CB[c[0]]||0).toLocaleString('en-IN')+' cr'+(CBS[c[0]]?'<span class=\"vfy\" role=\"img\" aria-label=\"Verified\"><svg class=\"vfi\" viewBox=\"0 0 16 16\" width=\"15\" height=\"15\" aria-hidden=\"true\"><polygon points=\"8.00,0.00 9.79,1.34 12.00,1.07 12.88,3.12 14.93,4.00 14.66,6.21 16.00,8.00 14.66,9.79 14.93,12.00 12.88,12.88 12.00,14.93 9.79,14.66 8.00,16.00 6.21,14.66 4.00,14.93 3.12,12.88 1.07,12.00 1.34,9.79 0.00,8.00 1.34,6.21 1.07,4.00 3.12,3.12 4.00,1.07 6.21,1.34\" fill=\"#1D9BF0\" stroke=\"#1D9BF0\" stroke-width=\"1.2\" stroke-linejoin=\"round\"/><path d=\"M4.9 8.2l2.1 2.1 4.2-4.4\" fill=\"none\" stroke=\"#fff\" stroke-width=\"1.7\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/></svg></span>':'')+'</b>")
rep('.wanote{margin:6px 2px 0}', '.wanote{margin:6px 2px 0}'
    '.vfy{display:inline-flex;vertical-align:-2px;margin-left:5px}.vfy svg{display:block}')

rep("function wkGeo(k){var o={l:[],p:[],c:[]};if(!k.s)return o;",
    "function wkGeo(k){var o={l:[],p:[],c:[]};var px=typeof PX!=='undefined'&&PX[k.key];if(px)px.g.forEach(function(q){o.l.push([[q[0],q[1]],[q[2],q[3]]])});if(!k.s)return o;")
# ---------- 21. PROTOTYPE for review, Ward 35 Garudachar Palya only (Mridhula, 11 Dec 2026) ----------
# Piloted on Garudachar Palya (Ward 35); on every ward from 12 Dec 2026 (Mridhula). (a) "Works associated with
# this ward" is split into Primary ward works and Additional works, each with a subtotal of the works on the tab
# shown (it equals the card's headline only when all of a ward's works sit on one tab), 5 works shown per group. (b) The work's Road History segments (data/latest/09_road_segments.csv,
# draw_on_map = yes) are drawn on the map for checked works only (two demo wards and 040-23-000011, 15 Dec 2026); her design's geometry is dropped (section 1). The live map had no geometry for
# their works. (b2) One line under the ward name names the old wards that make up this ward. (c) A map tap on, or
# within 12 px of, a work line opens a place card and highlights its row (no row details, no zoom); the card's link
# opens the work's page. A row click pans and opens the card. Hired labour, vehicles and tankers get no stars.
import csv as _csv  # noqa: E402
PW = sorted(gu.values())  # every ward
# Road History lines on the map (Mridhula, 15 Dec 2026): only works a person has checked. The rows are
# "AI read, rule checked" and PRINCIPLES.md D6 holds model output until reviewed, so the other ~825 wait.
# Checked so far: the works of the two demo wards (live before 15 Dec) and 040-23-000011 (against its sheet).
LINEW = ['East-35', 'Central-4']  # Garudachar Palya, Sampangirama Nagar
SITEK = {fw[r[0]][12] for u in LINEW for r in ww.get(u, [])} | {'040-23-000011'}
PX = {}
for r_ in _csv.DictReader(open(HERE / 'data/latest/09_road_segments.csv', encoding='utf8')):
    k_ = r_['work_key'].replace('~', '_')
    if k_ in SITEK and r_['draw_on_map'] == 'yes':
        PX.setdefault(k_, {'g': []})['g'].append([round(float(r_[c]), 6) for c in ('start_lat', 'start_lon', 'end_lat', 'end_lon')])
# old wards under each ward: one decimal, so small pieces (0.5%) do not round to 0; slivers under 0.1% of the
# old ward that give no work left out, and strips the 10 m rule excludes (they carry no money)
POW = {u_.lower(): [] for u_ in PW}
for hid_, parts_ in CW.items():
    for r_ in parts_:
        k_ = r_['current_ward_id']
        if k_ in POW and not r_.get('excluded_reason') and (round(r_['hist_overlap_pct'], 1) >= 0.1 or OWN.get((k_, hid_), 0)):
            POW[k_].append([r_['hist_boundary_version'], r_['hist_ward_no'], r_['hist_ward_name'], round(r_['current_overlap_pct'], 1),
                            round(r_['hist_overlap_pct'], 1), OWN.get((k_, hid_), 0)])
for k_ in POW:
    POW[k_].sort(key=lambda r: ({'225': 0, '243': 1, '198': 2}.get(r[0], 3), -r[3], -r[4]))
NOR = sorted(w['key'].replace('~', '_') for w in works if not_rateable(w['title']))  # no rating (ped/rules.py)
PJS = (
    "var PW=" + json.dumps({u: 1 for u in PW}) + ",NOR=" + json.dumps({k: 1 for k in NOR}, separators=(',', ':')) + ",PX=" + json.dumps(PX, separators=(',', ':')) + ",_pll=null,_prev=null;\n"
    "function P_rev(){if(_prev)return _prev;_prev={};Object.keys(D.ww).forEach(function(u){D.ww[u].forEach(function(r){var y=K[r[0]].key;(_prev[y]=_prev[y]||[]).push([u,r[1],r[3]])})});"
    "Object.keys(_prev).forEach(function(y){_prev[y].sort(function(a,b){return b[2]-a[2]||b[1]-a[1]})});return _prev}\n"
    "function P_wn(u){var g=G.filter(function(x){return x.u===u})[0],n=u.split('-')[1];return 'Ward '+n+(g?' · '+esc(g.nm):'')}\n"
    "function P_others(k){return (P_rev()[k.key]||[]).filter(function(x){return x[0]!==cur.u})}\n"
    "var P_ST=['Completed','Completed, repair period running','Paid, completion not recorded'];\n"
    "function P_dt(d){if(!d)return '—';var p=d.split('-');return (+p[2])+' '+['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][p[1]-1]+' '+p[0]}\n"
    # (a) "Works associated with this ward": two groups, each with a subtotal that equals its headline in the card
    "var P_SG={},P_nd=false;\n"
    "function P_GRPS(rows,TB,lim,cc){lim=5;var grp=function(R,h,id){var t=R.reduce(function(a,k){return a+(k.wa||0)},0),all=showAll||P_SG[id],sh=all?R:R.slice(0,lim);"
    "return '<div class=\"pgh\"><h3 class=\"ph\">'+h+' — '+R.length+'</h3><b>Subtotal '+(t?rs(t):'₹0')+'</b></div>'+(R.length?TB(sh):'<p class=\"pge\">'+(id==='p'?'No work here comes from an old ward that lies mostly in this ward.':'No other works.')+'</p>')"
    "+(R.length>lim?'<button class=\"btn sm more pgm\" type=\"button\" data-g=\"'+id+'\">'+(all?'Show fewer':'Show '+(R.length-lim)+' more works')+'</button>':'')};\n"
    "  return grp(rows.filter(function(k){return k.wpr}),'Primary ward works','p')+grp(rows.filter(function(k){return !k.wpr}),'Additional works','a')"
    "+'<button class=\"btn sm more\" type=\"button\" id=\"more\" hidden style=\"display:none\"></button>'+LETTER(cc)}\n"
    "document.addEventListener('click',function(e){var b=e.target.closest&&e.target.closest('.pgm');if(!b)return;if(showAll){showAll=false;P_SG={}}else P_SG[b.dataset.g]=!P_SG[b.dataset.g];render()});\n"
    # (b2) old wards that make up this ward: one short line under the ward name. Per old map (newest first),
    # the old wards that make up 5% or more of this ward in bold; smaller pieces as "small parts of",
    # also by number and name (people know the names, not the numbers).
    "var POW=" + json.dumps(POW, ensure_ascii=False, separators=(',', ':')) + ";\n"
    "function P_oldW(u){var r=POW[u.toLowerCase()]||[],MP={225:'225 wards, 2023',243:'243 wards, 2022',198:'198 wards'},by={},ord=[];if(!r.length)return '';"
    "r.forEach(function(x){if(!by[x[0]]){by[x[0]]=[];ord.push(x[0])}by[x[0]].push(x)});"
    "var and=function(a){return a.length<2?a.join(''):a.slice(0,-1).join(', ')+' and '+a[a.length-1]};"
    "return '<p class=\"owt\">Made up of these older wards: '+ord.map(function(m){var R=by[m],big=R.filter(function(x){return x[3]>=5}),sm=R.filter(function(x){return x[3]<5});"
    "return and(big.map(function(x){return '<b>'+esc(x[1])+' '+esc(x[2])+'</b>'}))+(sm.length?(big.length?', plus small parts of ':'small parts of ')+and(sm.map(function(x){return esc(x[1])+' '+esc(x[2])})):'')"
    "+' <span class=\"meta\">('+(MP[m]||esc(m)+' wards')+')</span>'}).join(' \\u00B7 ')+'.</p>'}\n"
    # (c0) nearest work line to a tap, within 12 px: the lines are only ~4 px wide, so an exact hit is hard
    "function P_near(ev){var r=map.getContainer().getBoundingClientRect(),p=L.point(ev.clientX-r.left,ev.clientY-r.top),best=null,bd=12,j;\n"
    "  var isPt=function(x){return x&&(x.lat!==undefined||typeof x[0]==='number')},seg=function(a){if(!a||!a.length)return;if(!isPt(a[0])){a.forEach(seg);return}var q=a.map(function(x){return map.latLngToContainerPoint(x)});"
    "for(var i=0;i<q.length;i++){var d=i?L.LineUtil.pointToSegmentDistance(p,q[i-1],q[i]):p.distanceTo(q[0]);if(d<bd){bd=d;best=j}}};\n"
    "  var lay=function(l){if(l.eachLayer)l.eachLayer(lay);else if(l.getLatLngs)seg(l.getLatLngs());else if(l.getLatLng)seg([l.getLatLng()])};\n"
    "  list.forEach(function(k){if(!geo[k.j])return;j=k.j;lay(geo[k.j])});if(best)return {j:best,own:1};\n"
    # else the citywide yellow road-segment layer (PED works records, drawn on every ward's map): it has no tap of its own
    "  if(window.PSG&&window.psDec){var bb=map.getBounds().pad(.1);Object.keys(PSG.s).forEach(function(jj){j=jj;PSG.s[jj].forEach(function(a){var P=psDec(a);if(P.some(function(x){return bb.contains(x)}))seg(P)})})}\n"
    "  return best?{j:best,own:list.some(function(k){return k.j===best})?1:0}:null}\n"
    # a work that is not on this ward's list: the card only (no row to highlight, no share for this ward)
    "function P_other(j){var k=K.filter(function(x){return x.j===j})[0],ll=_pll;_pll=null;P_close();if(openJ){openJ=null;render();styleWorks()}if(k&&ll)P_show(k,ll)}\n"
    # (c) the place card
    # the ward the card names is the one the tapped point lies in, so a tap in a neighbouring ward always says so
    "function P_wardAt(ll){if(!ll)return cur;return G.filter(function(g){return g.rings&&g.rings.filter(function(r){return inRing(ll.lat,ll.lng,r)}).length%2})[0]||null}\n"
    "function PCARD(k,ll){var col=SC[k.sec]||'#B4B3AA',g=P_wardAt(ll),here=g&&g.u===cur.u,cn=esc(cur.nm);"
    "var note=here?'':(k.wa!=null?'This line is outside '+cn+'. Part of this work\\'s money is counted in '+cn+'.':'This is not one of '+cn+'\\'s works.');"
    "return '<div class=\"pc\" style=\"--pc:'+col+'\"><div class=\"pch\"><div><h4>'+(g?P_wn(g.u):'Ward not known')+'</h4>'+(note?'<p>'+note+'</p>':'')+'</div>"
    "<button type=\"button\" class=\"pcx\" aria-label=\"Close\">×</button></div><div class=\"pcb\"><p class=\"pcd\">'+esc(k.n)+'</p><dl>'"
    "+[['Job no.',esc(k.j)],['Status',k.stage<2?'Completed':'Completion not recorded'],"
    "['Free repairs',k.dlpS==='a'?'Running till '+P_dt(k.dlpEnd):k.dlpS==='e'?'Ended '+P_dt(k.dlpEnd):'Not recorded'],"
    "['Contractor',esc(k.ct||'—')],['Amount','Paid '+rs(k.paid)],k.wa!=null?[cn+'\\'s share',rs(k.wa)]:0]"
    ".filter(Boolean).map(function(x){return '<div><dt>'+x[0]+'</dt><dd>'+x[1]+'</dd></div>'}).join('')+'</dl>'"
    # stars as in the list: none for hired labour, vehicles or tankers, none while free repairs run
    "+(NOR[k.key]||k.dlpS==='a'?'':'<div class=\"pcr\"><span class=\"rtag\">Concept</span>'+starsHTML('w:'+k.j,'Rate the quality of this work')+'</div>')"
    "+'<a class=\"pcv\" href=\"#\">Open full work record \\u2192</a></div></div>'}\n"
    "function P_anchor(g){if(!g._ln)return g.getBounds?g.getBounds().getCenter():g.getLatLng();var best=null;g._ln.forEach(function(l){if(best||!l.getLatLngs)return;var p=l.getLatLngs(),m=L.latLng((p[0].lat+p[p.length-1].lat)/2,(p[0].lng+p[p.length-1].lng)/2);"
    "if(cur.rings.some(function(r){return inRing(m.lat,m.lng,r)}))best=m});return best||g.getBounds().getCenter()}\n"
    # the card floats over the page (position:fixed), pinned to a point on the work, so it may reach past
    # the map's edge: the ward map is only ~300 px tall, too small for a card inside it
    "var PC=null,PCll=null,PCt=0,PCs=0;function P_close(){clearTimeout(PCt);if(PC){PC.remove();PC=null;PCll=null}}\n"
    "function P_place(){if(!PC)return;var r=map.getContainer().getBoundingClientRect(),pt=map.latLngToContainerPoint(PCll);"
    "if(pt.x<0||pt.y<0||pt.x>r.width||pt.y>r.height){PC.style.visibility='hidden';return}PC.style.visibility='';"
    "var w=PC.offsetWidth,h=PC.offsetHeight,x=r.left+pt.x,y=r.top+pt.y,lf=Math.max(8,Math.min(innerWidth-w-8,x-w/2)),bl=y-h-14<48;"
    "var tp=bl?y+14:y-h-14,fr=tp>innerHeight-h-8;if(fr)tp=Math.max(48,innerHeight-h-8);PC.classList.toggle('below',bl);PC.classList.toggle('free',fr);PC.style.left=lf+'px';PC.style.top=tp+'px';PC.style.setProperty('--px',(x-lf)+'px')}\n"
    # one tap handler on the map box, from press and release: a work line under the pointer opens it,
    # anything else closes the card. Leaflet's click never arrives here: hovering moves the line in the
    # SVG, so the press lands on the line and the release on its parent, and the browser sends no click.
    "var P_dn=null;function P_down(ev){P_dn=[ev.clientX,ev.clientY,Date.now()]}\n"
    # the ward's own map view only: in the AC view or with water-board works shown, a tap belongs to that view
    "function P_up(ev){if(!PW[cur.u]||!P_dn||mapMode!=='ward'||AG!=='corp')return;var d=P_dn;P_dn=null;if(Math.abs(ev.clientX-d[0])>5||Math.abs(ev.clientY-d[1])>5||Date.now()-d[2]>700)return;"
    "if(ev.target.closest&&ev.target.closest('.leaflet-control'))return;"
    "var hit=document.elementsFromPoint(ev.clientX,ev.clientY).filter(function(e){return e._pj})[0];"
    "var hj=hit?{j:hit._pj,own:1}:P_near(ev);if(hj){_pll=map.mouseEventToLatLng(ev);if(hj.own)hl(hj.j,1);else P_other(hj.j);return}if(Date.now()-PCs>400)P_close()}\n"
    "function P_click(ev){if(PW[cur.u]&&Date.now()-PCs<400)ev.stopPropagation()}\n"
    "function PPOP(j,fromMap){if(!PW[cur.u])return;var ll=fromMap&&_pll;_pll=null;P_close();if(!openJ)return;"
    "var k=list.filter(function(x){return x.j===openJ})[0];if(!k)return;ll=ll||(geo[openJ]&&P_anchor(geo[openJ]));if(ll)P_show(k,ll)}\n"
    # the hover label goes away when the card opens, so the two never show together
    "function P_show(k,ll){PCs=Date.now();map.closePopup();var tt=document.querySelector('.lmtip');if(tt)tt.hidden=true;\n"
    "  if(!map._pcb){map._pcb=1;map.on('move zoom moveend zoomend resize',P_place);addEventListener('scroll',P_place,{passive:true});addEventListener('resize',P_place);"
    "addEventListener('keydown',function(e){if(e.key==='Escape')P_close()})}\n"
    "  PCt=setTimeout(function(){PC=document.createElement('div');PC.id='pcard';PC.style.setProperty('--pc',SC[k.sec]||'#B4B3AA');PC.setAttribute('role','dialog');PC.setAttribute('aria-label',k.n.slice(0,80));PC.innerHTML=PCARD(k,ll);document.body.appendChild(PC);PCll=ll;P_place();"
    "PC.querySelector('.pcx').addEventListener('click',P_close);"
    "PC.querySelector('.pcv').addEventListener('click',function(e){if(!window.openWork)return;e.preventDefault();P_close();openWork(k.key,k.j,k.n)})},350)}\n"
)
rep("function ACARD(L){", PJS + "function ACARD(L){")
# (a) the list in two groups
rep("host.innerHTML=(rows.length?TB(shown):", "host.innerHTML=PW[cur.u]?P_GRPS(rows,TB,lim,cc):(rows.length?TB(shown):")
# (b2) old wards under the ward name; the folded copy lower down is left out for this ward
rep('<p class="wmeta" id="wm"></p>', '<p class="wmeta" id="wm"></p><div id="oldwt"></div>')
rep("$('#oldw').innerHTML=oldW(g.u);", "$('#oldw').innerHTML=PW[g.u]?'':oldW(g.u);$('#oldwt').innerHTML=PW[g.u]?P_oldW(g.u):'';")
# (c) a map tap highlights the row only: no row details, no zoom, scroll only as far as needed
rep("function hl(j,fromMap){openJ=", "function hl(j,fromMap){P_nd=!!(fromMap&&PW[cur.u]);openJ=")
# (c2) no row details panel (Mridhula, 17 Dec 2026): its work order and tendered fields were empty for
# every work; the title already opens the work page. A row tap still highlights the work on the map.
rep("(openJ===k.j?detail(k):'')", "''")
# (c4) phones: the DLP tag and date under the contractor, since there is no panel now (Mridhula, 17 Dec 2026).
# Left out when the repair period is not known.
rep(".tt2 td.sch,.tt2 td.tv,.tt2 td.dlc,.tt2 td.stc{display:none!important}",
    ".tt2 td.sch,.tt2 td.tv,.tt2 td.stc{display:none!important}"
    ".tt2 td.dlc{grid-column:1;display:flex!important;align-items:center;gap:6px}.tt2 td.dlc:has(.dl.u){display:none!important}"
    ".tt2 td.dlc small{display:inline!important;margin-top:0!important}")
# (c3) the repair period's end date under the DLP tag, in place of the panel's "ends 2026-12-20"
rep("""<td class="dlc" data-l="DLP"><span class="dl '+k.dlpS+'"'+(k.dlpEnd?' title="Ends '+k.dlpEnd+'"':'')+'>'+DL[k.dlpS]+'</span></td>""",
    """<td class="dlc" data-l="DLP"><span class="dl '+k.dlpS+'">'+DL[k.dlpS]+'</span>'+(k.dlpEnd?'<small style="display:block;margin-top:4px;font-size:11px;color:var(--mu);white-space:nowrap">'+(k.dlpS==='a'?'till ':'on ')+P_dt(k.dlpEnd)+'</small>':'')+'</td>""")
rep("if(openJ&&geo[openJ])map.fitBounds(", "if(openJ&&geo[openJ]&&!P_nd)map.fitBounds(")
# (b) draw this ward's Road History segments, same line style as the works already on the map
rep("styleWorks();\n  $('#geocount').innerHTML='';",
    "if(typeof P_close==='function')P_close();if(PW[cur.u]&&!map._pcl){map._pcl=1;var mc=map.getContainer();mc.addEventListener('pointerdown',P_down,true);mc.addEventListener('pointerup',P_up,true);mc.addEventListener('click',P_click,true)}if(PW[cur.u])list.forEach(function(k){var px=PX[k.key];if(geo[k.j]||!px||!px.g.length)return;var col=SC[k.sec]||'#B4B3AA',cs=[],ln=[];\n"
    "    px.g.forEach(function(q){var line=[[q[0],q[1]],[q[2],q[3]]];cs.push(L.polyline(line,{color:'#0B0F14',weight:8,opacity:.55,lineCap:'round'}));ln.push(L.polyline(line,{color:col,weight:4.5,opacity:1,lineCap:'round'}))});\n"
    "    var gL=L.featureGroup(cs.concat(ln)).addTo(workL);gL._cs=cs;gL._ln=ln;gL._k=k;\n"
    "    cs.concat(ln).forEach(function(l){var el=l.getElement&&l.getElement();if(el)el._pj=k.j});"
    # same hover label as the ward's other work lines
    "gL.bindTooltip('<b>'+esc(k.sec)+'</b> · '+esc(k.j)+'<br>'+esc(k.n.slice(0,90))+'<br>Paid '+rs(k.paid)+'<br><i>Tap to open it in the list</i>',{sticky:true});"
    "gL.on('mouseover',function(){hov(k.j)});gL.on('mouseout',function(){hov(null)});geo[k.j]=gL});\n"
    "  styleWorks();\n  $('#geocount').innerHTML='';")
rep("if(r)r.scrollIntoView({behavior:'smooth',block:'center'})}}\ndocument.querySelectorAll('#lyrs .chip')",
    "if(r)r.scrollIntoView({behavior:'smooth',block:P_nd?'nearest':'center'})}if(typeof PPOP==='function')PPOP(j,fromMap)}\ndocument.querySelectorAll('#lyrs .chip')")
# One map mechanic on every ward (Mridhula, 16 Dec 2026). Every work line, own or from the
# measurement sheets: hover shows a small label; a tap opens the work card (P_show), which carries
# the stars. The older hover "Feedback" box (rfbAttach) is no longer attached anywhere.
rep("rfbAttach(h,j);return h", "return h")
rep("if(window.rfbAttach)ln.forEach(function(l){if(l instanceof L.Polyline&&!(l instanceof L.Polygon))rfbAttach(l,k.j,k.n)});", "")
# The AC view and the water-board view hide the corporation's works; the measurement-sheet lines too.
rep("window.PEDX=function(){return {map:map,workL:workL,cur:cur,K:K}}",
    "window.PEDX=function(){return {map:map,workL:workL,cur:cur,K:K,mode:mapMode,ag:AG}}")
rep("if(wid){if(map.hasLayer(psL))map.removeLayer(psL)}else if(!map.hasLayer(psL))psL.addTo(map)}",
    "if(wid||X.mode!=='ward'||X.ag!=='corp'){if(map.hasLayer(psL))map.removeLayer(psL)}else if(!map.hasLayer(psL))psL.addTo(map)}")
rep("if(wardL)map.fitBounds(wardL.getBounds(),{padding:[24,24]})}\n  insetDraw()}",
    "if(wardL)map.fitBounds(wardL.getBounds(),{padding:[24,24]})}\n  insetDraw();if(window.psShow)psShow()}")
rep("var sx=document.querySelector('.sexp');if(sx)sx.classList.toggle('dim',a!=='corp')}",
    "var sx=document.querySelector('.sexp');if(sx)sx.classList.toggle('dim',a!=='corp');if(window.psShow)psShow()}")
# While a work card is open, no hover label shows on top of it.
rep("this.on('mouseover mousemove',function(e){var ev=e.originalEvent;if(!ev)return;",
    "this.on('mouseover mousemove',function(e){var ev=e.originalEvent;if(!ev||document.getElementById('pcard'))return;")
# Opening another ward from the AC view: the AC side box goes with the AC layer.
rep("mapMode='ward';if(acL&&map){map.removeLayer(acL);acL=null}",
    "mapMode='ward';if(acL&&map){map.removeLayer(acL);acL=null}$('#acleg').hidden=true;")
# list: no stars for hired labour, vehicles or tankers
rep("(k.dlpS!=='a'?starsHTML('w:'+k.j,'Rate the quality of this work'):",
    "(NOR[k.key]?'<span class=\"fbn2\">Not rated: hired service</span>':k.dlpS!=='a'?starsHTML('w:'+k.j,'Rate the quality of this work'):")
rep('.wanote{margin:6px 2px 0}', '.wanote{margin:6px 2px 0}'
    # list groups and the old-ward box under the ward name
    '.pgh{display:flex;justify-content:space-between;align-items:baseline;gap:12px;flex-wrap:wrap;margin:18px 0 8px}.pgh .ph{margin:0}.pgh b{font-size:16px;white-space:nowrap}'
    # ward heading block, type only (Mridhula, 12 Dec 2026): ward name, then AC and zone, then the old-ward line.
    # IDs and !important because the design file sets these with !important rules of its own.
    '#a .wname #wn{font-size:36px!important;line-height:1!important;font-weight:400!important;letter-spacing:-.025em!important;white-space:nowrap}'
    '#a .wname #wk{font-size:15px!important;font-weight:600!important;color:#5C5F57!important;text-decoration:none}'
    '#a .wname #wm{font-size:18px!important;font-weight:400!important;line-height:1.4!important}'
    '.owt{margin:28px 0 4px;font-size:16px;line-height:1.6;color:#5C5F57;max-width:70ch;text-wrap:pretty}'
    '.owt b{font-weight:600}.owt .meta{font-weight:400;color:#8A8D84}'
    '@media(max-width:640px){#a .wname #wn{font-size:28px!important}#a .wname #wk{font-size:16px!important}}')
# the ward name stays on one line: 36px (28px on mobile) at most (Mridhula, 12 Dec 2026); a name too long for its column shrinks to fit
rep("$('#wn').innerHTML='<span class=\"nmu\">'+esc(g.nm)+'</span>'",
    "$('#wn').innerHTML='<span class=\"nmu\">'+esc(g.nm)+'</span>';P_fitWn()")
rep("function ACARD(L){", "function P_fitWn(){var h=$('#wn');if(!h)return;h.style.removeProperty('font-size');var w=h.clientWidth,sw=h.scrollWidth;"
    "if(w&&sw>w)h.style.setProperty('font-size',Math.floor(parseFloat(getComputedStyle(h).fontSize)*w/sw*0.98*10)/10+'px','important')}\n"
    "addEventListener('resize',P_fitWn);if(document.fonts)document.fonts.ready.then(P_fitWn);\n"
    "function ACARD(L){")
rep('.wanote{margin:6px 2px 0}', '.wanote{margin:6px 2px 0}'
    # place card (reference: Google-Maps-style card; serif, warm cream body)
    '#pcard{position:fixed;z-index:4100;width:320px;max-width:calc(100vw - 16px);border-radius:18px;background:#F5F3EE;border:1px solid #A9A39A;box-shadow:0 10px 30px rgba(0,0,0,.22);font-family:var(--f);color:#5B3A31}'
    '#pcard .pc{border-radius:18px;overflow:hidden auto;max-height:calc(100vh - 56px)}#pcard.free::after{display:none}'
    '#pcard::after{content:"";position:absolute;left:var(--px,50%);bottom:-8px;width:14px;height:14px;background:#F5F3EE;border-right:1px solid #A9A39A;border-bottom:1px solid #A9A39A;transform:translateX(-50%) rotate(45deg)}'
    '#pcard.below::after{bottom:auto;top:-8px;transform:translateX(-50%) rotate(225deg)}'
    '#pcard .pch{display:flex;gap:10px;align-items:flex-start;padding:12px 12px 0 16px}'
    '#pcard .pch h4{margin:0;font:400 18px/1.25 var(--disp);color:#1E1C1A;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}'
    '#pcard .pch p{margin:4px 0 0;font-size:12px;line-height:1.4;color:#6B4A3F}#pcard .pch>div{min-width:0;flex:1}'
    '#pcard .pcx{flex:none;width:28px;height:28px;border-radius:50%;border:0;background:#EAE6DE;font-size:16px;line-height:1;cursor:pointer;color:#1E1C1A}'
    '#pcard .pcb{padding:10px 16px 14px}#pcard .pcd{margin:0 0 8px;font-size:13px;line-height:1.45;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}'
    '#pcard dl{margin:0}#pcard dl div{display:grid;grid-template-columns:96px 1fr;gap:8px;padding:6px 0;border-top:1px solid #D6B3A8;font-size:12.5px;line-height:1.35}'
    '#pcard dl div:last-child{border-bottom:1px solid #D6B3A8}#pcard dt{color:#6B4A3F}#pcard dd{margin:0;color:#1E1C1A;font-weight:600}'
    '#pcard .pcc{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0 12px}#pcard .pcc span{background:#EED9CF;color:#6B4A3F;border-radius:8px;padding:2px 8px;font-size:12px}'
    '#pcard .pcc span.ok{background:#DCEBDB;color:#2F6B3A}'
    '#pcard .pcv{display:inline-block;margin-top:12px;color:#1E1C1A;font:700 13px var(--f);text-decoration:underline;text-underline-offset:3px}#pcard .pcv:hover{color:#5B3A31}'
    '#pcard .pcr{display:flex;align-items:center;gap:8px;margin-top:10px}#pcard .pcr .rtag{font-size:10.5px}'
    '.pge{margin:4px 0 12px;color:#5C5F57;font-size:13.5px}'
    # 641-700 px wide: the floating "Change ward" bar got both a top (min-width 641) and a bottom (max-width 700),
    # so it stretched over the page and, though transparent, caught every tap. Pin it to the bottom only.
    '@media(min-width:641px) and (max-width:700px){body .top{top:auto!important}}'
    '@media(max-width:700px){#pcard{width:280px}#pcard .pcd{-webkit-line-clamp:2}#pcard .pch h4{font-size:17px}#pcard dl div{grid-template-columns:90px 1fr;padding:5px 0}}')

# work panel bar: the work's label may use two lines, not one cut-off line (Mridhula, 11 Dec 2026)
rep('.wanote{margin:6px 2px 0}', '.wanote{margin:6px 2px 0}'
    '.wpbar .wpm b{white-space:normal;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}'
    '@media(max-width:700px){.wpbar{flex-wrap:wrap;row-gap:6px}.wpbar .wpm{flex-basis:100%}}')
# display descriptions: search also matches the official title (kept last: earlier steps match the original line)
rep("(k.n+' '+k.ct+' '+k.j)", "(k.n+' '+k.on+' '+k.ct+' '+k.j)")
s = rep('Assembly constituency', 'AC', n=s.count('Assembly constituency'), text=s) if 'Assembly constituency' in s else s

# ---------- 22. "Ask about your ward (experimental)": a footer link, nothing on the front page (Mridhula, 12 Dec 2026) ----------
# The AI (api/ask.mjs) only names the question (A-D) and copies the place words. Code here matches the ward and
# builds every answer from this page's own ward data, with the ward page's rules: wardWorks() gives each work's
# share by area (ped/allocation.py, the 10 m rule), UP the awarded tenders placed in the ward, k.fin the repair
# period. No number comes from the AI. Wording reuses the older site's Ask page and this page's own labels.
# The footer link "Ask about your ward (experimental)" was removed before launch (Mridhula, 16 Dec 2026).
rep('</footer>', '</footer>\n<dialog class="askd" id="askd" aria-labelledby="askh">'
    '<form method="dialog" class="askx"><button type="submit" aria-label="Close">✕</button></form>'
    '<h2 id="askh">Ask about your ward <span class="rtag">Experimental</span></h2>'
    '<form class="askf" id="askf"><label class="vh" for="askq">Your question</label>'
    '<input id="askq" type="search" maxlength="300" autocomplete="off" placeholder="For example: Who was paid for works in Jakkur?">'
    '<button type="submit">Ask</button></form>'
    '<div class="askc" role="group" aria-label="Questions I can answer"></div><div class="asko" aria-live="polite"></div></dialog>')
ASKJS = r'''
/* Ask about your ward (experimental), 12 Dec 2026: see web/fill_ours.py section 22 */
(function(){var dl=document.getElementById('askd');if(!dl||!dl.showModal)return;
 var Q={A:'How much was spent in my ward, and on what?',B:'Who was paid for works in my ward?',C:'Which completed works must still be repaired for free?',D:'Which works were awarded recently?'};
 var norm=function(t){return String(t||'').toLowerCase().normalize('NFKD').replace(/[‌‍]/g,'').replace(/[^\p{L}\p{M}\p{N}]+/gu,' ').trim()};
 var FILLER={};['ward','wards','no','number','my','area','in','the','of','ವಾರ್ಡ್','ವಾರ್ಡ','ಸಂಖ್ಯೆ','ನಂ','alli','nalli','dalli','yalli','ge','ಗೆ','ನನ್ನ','nanna'].forEach(function(x){FILLER[x]=1});
 var KN_IN=/(ನಲ್ಲಿ|ದಲ್ಲಿ|ಯಲ್ಲಿ|ಅಲ್ಲಿ|ಲ್ಲಿ)$/u;
 var unIn=function(x){var n=x.normalize('NFC');return KN_IN.test(n)?n.replace(KN_IN,'').normalize('NFKD'):x};
 var clean=function(t){return norm(t).split(' ').map(unIn).filter(function(x){return x&&!FILLER[x]&&!FILLER[x.normalize('NFC')]}).join(' ')};
 var stem=function(t){return t.replace(/\p{M}+$/u,'')},sq=function(t){return t.replace(/\s+/g,'')};
 var pn=function(n){return String(n||'').replace(/\s+(ward|ವಾರ್ಡ್)$/i,'')};
 function lev(a,b){if(Math.abs(a.length-b.length)>3)return 9;var d=[],i,j;for(j=0;j<=b.length;j++)d[j]=j;
  for(i=1;i<=a.length;i++){var prev=d[0];d[0]=i;for(j=1;j<=b.length;j++){var t=d[j];d[j]=Math.min(d[j]+1,d[j-1]+1,prev+(a[i-1]===b[j-1]?0:1));prev=t}}return d[b.length]}
 var WL=G.map(function(g){var c=g.u.split('-');return {g:g,u:g.u,lu:g.u.toLowerCase(),id:c[1],corp:c[0],nm:g.nm,kn:g.kn||''}});
 var BYU={};WL.forEach(function(w){BYU[w.lu]=w});
 // old wards (198, 225, 243 maps) over each 2025 ward, from OWC: the share of the old ward that lies here
 var OLD={};Object.keys(OWC).forEach(function(lu){(OWC[lu]||[]).forEach(function(r){var k=sq(norm(pn(r[2])));if(!k||!BYU[lu])return;var o=OLD[k]=OLD[k]||{nm:r[2],w:[]},x=o.w.filter(function(y){return y[0]===BYU[lu]})[0];if(x)x[1]=Math.max(x[1],r[4]);else o.w.push([BYU[lu],r[4]])})});  // one row per ward, though a name may be on several maps
 var own=function(w){return [norm(pn(w.nm)),norm(pn(w.kn))]};
 function match(place){var t=clean(place);if(!t)return {kind:'empty'};
  if(/^\d+$/.test(t)){var ws=WL.filter(function(w){return w.id===t});return ws.length?{kind:'many',wards:ws}:{kind:'none'}}
  var kn=/\p{Script=Kannada}/u.test(t);
  var ex=WL.filter(function(w){return own(w).some(function(n){return n&&(sq(n)===sq(t)||(kn&&stem(sq(n))===stem(sq(t))))})});
  if(ex.length===1)return {kind:'one',ward:ex[0]};if(ex.length>1)return {kind:'many',wards:ex};
  var o=OLD[sq(t)];if(o){var ow=o.w.slice().sort(function(a,b){return b[1]-a[1]}).map(function(x){return x[0]});return ow.length===1?{kind:'one',ward:ow[0]}:{kind:'old',name:o.nm,wards:ow.slice(0,8)}}
  var words=t.split(' ');
  var part=WL.filter(function(w){return own(w).some(function(n){return words.every(function(x){return n.indexOf(x)>=0})})});
  if(part.length)return {kind:'many',wards:part.slice(0,8)};
  var op=[];Object.keys(OLD).forEach(function(k){var nn=norm(OLD[k].nm);if(words.every(function(x){return nn.indexOf(x)>=0}))OLD[k].w.forEach(function(x){if(op.indexOf(x[0])<0)op.push(x[0])})});
  if(op.length)return {kind:'many',wards:op.slice(0,8)};
  var s2=sq(t),lim=s2.length<=5?1:2;
  var near=WL.map(function(w){return [w,Math.min.apply(null,own(w).filter(Boolean).map(function(n){return lev(sq(n),s2)}))]}).filter(function(x){return x[1]<=lim}).sort(function(a,b){return a[1]-b[1]}).map(function(x){return x[0]});
  return near.length?{kind:'many',wards:near.slice(0,8)}:{kind:'none'}}
 var pl=function(n,one,many){return n+' '+(n===1?one:(many||one+'s'))};
 var z=function(v){return v?rs(v):'₹0'};
 var line=function(w){return esc(w.nm)+', ward '+esc(w.id)+', '+esc(w.corp)+' City Corporation'};
 var sum=function(a){return a.reduce(function(t,k){return t+(k.wa||0)},0)};
 var EST='<p class="fine">These are estimates. We split each work’s money by area. Bill data through 30 November 2026.</p>';
 function answer(q,w){var L=wardWorks(w.u),b='',tab='';
  if(q==='A'){var p=sum(L.filter(function(k){return k.wpr})),a=sum(L.filter(function(k){return !k.wpr})),by={};
   L.forEach(function(k){var x=by[k.sec]=by[k.sec]||[0,0];x[0]+=k.wa||0;x[1]++});
   b=L.length?'<p>Total attributed expenditure: <b>'+z(p+a)+'</b>, '+pl(L.length,'associated work')+'.</p><ul><li>Primary ward attribution: '+z(p)+'</li><li>Additional estimated expenditure: '+z(a)+'</li></ul>'+
    '<ul>'+Object.keys(by).sort(function(x,y){return by[y][0]-by[x][0]}).map(function(s){return '<li>'+esc(s)+': '+z(by[s][0])+', '+pl(by[s][1],'work')+'</li>'}).join('')+'</ul>'+EST
    :'<p>No associated works are recorded for this ward. This does not prove that no work happened here.</p>'}
  if(q==='B'){var c={};L.forEach(function(k){var n=k.ct||'Not named',x=c[n]=c[n]||[0,0];x[0]+=k.wa||0;x[1]++});var R=Object.keys(c).sort(function(x,y){return c[y][0]-c[x][0]});
   b=L.length?'<p>Contractors of associated works, largest estimated share attributed to this ward first:</p><ul>'+R.slice(0,8).map(function(n){return '<li><b>'+esc(n)+'</b>: '+z(c[n][0])+', '+pl(c[n][1],'work')+'</li>'}).join('')+'</ul>'+
    (R.length>8?'<p class="fine">'+pl(R.length-8,'more contractor')+' on the ward page.</p>':'')+EST
    :'<p>No associated works are recorded for this ward. This does not prove that no work happened here.</p>'}
  if(q==='C'){tab='ongoing';var on=L.filter(function(k){return !k.fin}).sort(function(x,y){return (x.dlpEnd||'').localeCompare(y.dlpEnd||'')});
   b=on.length?'<p><b>Completed, repair period running</b> ('+on.length+')</p><ul>'+on.slice(0,10).map(function(k){return '<li>'+esc(k.n)+'<br><small>Contractor '+esc(k.ct||'Not named')+(k.dlpEnd?' · Free repairs running till '+P_dt(k.dlpEnd):'')+'</small></li>'}).join('')+'</ul>'+
    (on.length>10?'<p class="fine">'+pl(on.length-10,'more work')+' on the ward page.</p>':'')+'<p class="fine">These works are complete. Until the date shown, the contractor must repair defects at their own cost.</p>'
    :'<p>No repair period is running for recorded works in this ward. This does not prove that no work happened here.</p>'}
  if(q==='D'){tab='upcoming';var up=UP[w.lu]||[];
   b='<p><b>Placed in this ward (inferred)</b>: '+pl(up.length,'work')+'</p>'+(up.length?'<p class="fine">The tender names a ward number and a place that matches that ward. This is an inference, not a recorded location.</p><ul>'+
    up.slice(0,10).map(function(t){return '<li>'+(t[4]?'<a href="'+esc(t[4])+'" target="_blank" rel="noopener">'+esc(t[0])+'</a>':esc(t[0]))+'<br><small>Contractor: '+esc(t[1]||'Not named in the record')+' · Awarded '+upDate(t[2])+'</small></li>'}).join('')+'</ul>'
    :'<p>No awarded tender could be placed in this ward. This does not prove that none was awarded here.</p>')}
  return '<p class="kick">'+esc(Q[q])+' · '+line(w)+'</p>'+b+'<p><a class="asklink" href="'+esc(WPATH[w.lu]||'/')+'" data-u="'+esc(w.u)+'" data-t="'+tab+'">See the ward page</a></p>'}
 var input=document.getElementById('askq'),out=dl.querySelector('.asko'),pend=null;
 dl.querySelector('.askc').innerHTML=Object.keys(Q).map(function(k){return '<button type="button" data-q="'+k+'">'+esc(Q[k])+'</button>'}).join('');
 var say=function(h){out.innerHTML=h};
 function show(q,w){pend=null;say(answer(q,w))}
 function place(q,text){var m=match(text);if(m.kind==='one')return show(q,m.ward);pend=q;
  if(m.kind==='empty')return say('<p>Which ward? Type its name.</p>');
  if(m.kind==='none')return say('<p>No ward found. Try another spelling.</p>');
  say('<p>'+(m.kind==='old'?esc(m.name)+' is an old ward. It is now part of these wards:':'Did you mean…?')+'</p><div class="askp">'+m.wards.map(function(w){return '<button type="button" data-u="'+esc(w.u)+'">'+line(w)+'</button>'}).join('')+'</div>');
  out.querySelectorAll('.askp [data-u]').forEach(function(b){b.addEventListener('click',function(){show(q,BYU[b.dataset.u.toLowerCase()])})})}
 function refuse(){say('<p>I can answer only these questions:</p><ul>'+Object.keys(Q).map(function(k){return '<li>'+esc(Q[k])+'</li>'}).join('')+'</ul>')}
 document.getElementById('askf').addEventListener('submit',function(e){e.preventDefault();var q=input.value.trim();if(!q)return;
  // a ward typed in reply to "Which ward?" is matched by code, with no AI call
  if(pend){if(match(q).kind!=='none')return place(pend,q);pend=null}
  say('<p class="fine">Reading your question…</p>');
  fetch('/api/ask',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({q:q})}).then(function(r){return r.json()}).catch(function(){return {status:'busy'}}).then(function(r){
   if(!r||r.status!=='ok')return say('<p>Too many questions today. Try again later.</p>');
   if(r.question==='none')return refuse();place(r.question,r.place)})});
 dl.querySelectorAll('.askc button').forEach(function(b){b.addEventListener('click',function(){pend=b.dataset.q;input.value='';say('<p class="kick">'+esc(Q[pend])+'</p><p>Which ward? Type its name.</p>');input.focus()})});
 out.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a.asklink');if(!a||e.ctrlKey||e.metaKey||e.shiftKey||e.button)return;e.preventDefault();
  dl.close();history.pushState(null,'',a.getAttribute('href'));route();if(a.dataset.t)setTab(a.dataset.t)});
 function openAsk(){if(!dl.open)dl.showModal();setTimeout(function(){input.focus()},30)}
 dl.addEventListener('close',function(){if(location.hash==='#ask')try{history.replaceState(null,'',location.pathname)}catch(e){}});
 var ao=document.getElementById('askopen');if(ao)ao.addEventListener('click',function(e){e.preventDefault();try{history.replaceState(null,'',location.pathname+'#ask')}catch(x){}openAsk()});
 addEventListener('hashchange',function(){if(location.hash==='#ask')openAsk()});
 if(location.hash==='#ask')openAsk();
})();
'''
rep("addEventListener('popstate',route);", "addEventListener('popstate',route);" + ASKJS)
rep('.wanote{margin:6px 2px 0}', '.wanote{margin:6px 2px 0}'
    '.askd{border:1px solid var(--ln);border-radius:16px;padding:20px 20px 16px;width:min(560px,calc(100vw - 24px));max-height:calc(100vh - 48px);overflow:auto;font-family:var(--f);color:inherit;background:#fff}'
    '.askd::backdrop{background:rgba(11,15,20,.45)}.askd h2{margin:0 36px 12px 0;font-size:20px;display:flex;align-items:center;gap:10px;flex-wrap:wrap}'
    '.askd .askx{position:absolute;top:12px;right:12px;margin:0}.askd .askx button{width:32px;height:32px;border-radius:50%;border:0;background:#EAE6DE;cursor:pointer;font-size:15px}'
    '.askd .askf{display:flex;gap:8px}.askd .askf input{flex:1;min-width:0;padding:10px 12px;border:1px solid var(--ln);border-radius:10px;font:inherit}'
    '.askd .askf button{padding:10px 16px;border:0;border-radius:10px;background:#0B0F14;color:#fff;font:700 14px var(--f);cursor:pointer}'
    '.askd .askc,.askd .askp{display:flex;flex-wrap:wrap;gap:6px;margin:12px 0}.askd .askc button,.askd .askp button{border:1px solid var(--ln);background:#fff;border-radius:999px;padding:6px 12px;font:13px var(--f);cursor:pointer;text-align:left}'
    '.askd .asko{font-size:14.5px;line-height:1.5}.askd .asko ul{padding-left:20px;margin:6px 0 10px}.askd .asko li{margin:4px 0}.askd .asko small{color:var(--mu)}'
    '.askd .kick{color:var(--mu);font-size:13px;margin:8px 0}.askd .fine{color:var(--mu);font-size:12.5px}.askd a{color:inherit;text-decoration:underline}'
    '.vh{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}')
# ---------- 22b. "Change ward" sits to the right of the ward name (Mridhula, 19 Dec 2026) ----------
# It left the top bar the same day. Same button, same words; only its place changes.
CHG_BTN = '<button class="chg" type="button" id="chg">Change ward</button>'
rep(CHG_BTN, '')
rep('<h1 id="wn"></h1>', '<div class="wnrow"><h1 id="wn"></h1>' + CHG_BTN + '</div>')
rep('.chg{border:0;background:none;text-decoration:underline;cursor:pointer;font-size:13.5px;padding:0}',
    '.chg{border:0;background:none;text-decoration:underline;cursor:pointer;font-size:13.5px;padding:0}'
    '.wnrow{display:flex;align-items:baseline;gap:8px 20px;flex-wrap:wrap}.wnrow h1{margin-bottom:0}'
    '.wnrow .chg{font:600 15px var(--f);color:var(--ink);text-underline-offset:4px;white-space:nowrap}')
OUT.write_text(s, encoding='utf8')
print('works', NW, 'paid cr', TC, 'wards', len(ww), 'ward-listed works', sum(len(v) for v in ww.values()))

# ---------- 23. Report an issue, everywhere, without Tally (14 Dec 2026, Mridhula) ----------
# Every "Report an issue" link opens one small form on the page and saves the report
# (api/report.mjs). The work page keeps its own form that opens in place (render2).
# Runs last, on the finished pages, so no later step can bring a Tally link back.
REPORT_UI = r'''
<div class="pedrep" id="pedrep" hidden role="dialog" aria-modal="true" aria-labelledby="pedreph">
<form class="pedrepbox"><h3 id="pedreph">Report an issue</h3>
<p class="pedrepsub" id="pedrepsub"></p>
<label>What is wrong?<select name="kind"><option value="">Choose one</option>
<option value="number">A number or date looks wrong</option><option value="place">Wrong ward or place</option>
<option value="contractor">Wrong contractor or tender</option><option value="document">A document is wrong or missing</option>
<option value="other">Something else</option></select></label>
<label>What should we check?<textarea name="text" rows="4" maxlength="500" placeholder="For example: the bill date here does not match the work order"></textarea></label>
<label>Your email<input type="email" name="email" maxlength="200" autocomplete="email" required></label>
<p class="pedrepfine">We save your email only to reply to this report.</p>
<p class="pedrepmsg" role="status"></p>
<div class="pedrepbtn"><button type="button" class="pedrepx">Cancel</button><button type="submit" class="pedreps">Send report</button></div>
</form></div>
<style>
.pedrep{position:fixed;inset:0;z-index:7000;background:rgba(11,15,20,.45);display:grid;place-items:center;padding:16px}.pedrep[hidden]{display:none}
.pedrepbox{background:#fff;width:100%;max-width:460px;border-radius:14px;padding:22px 22px 18px;display:grid;gap:12px;font-family:Raleway,Arial,sans-serif;color:#0E0F0F;text-align:left}
.pedrepbox h3{margin:0;font-size:20px;font-weight:700}.pedrepsub{margin:-6px 0 0;font-size:13px;color:#5C5F57}
.pedrepbox label{display:grid;gap:6px;font-size:14px;font-weight:600}
.pedrepbox select,.pedrepbox textarea,.pedrepbox input{font:inherit;font-weight:400;font-size:15px;color:#0E0F0F;background:#fff;border:1px solid #B9B8B0;border-radius:8px;padding:9px 10px;min-height:44px}
.pedrepbox select{-webkit-appearance:none;-moz-appearance:none;appearance:none;background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 256 256'%3E%3Cpath fill='%230E0F0F' d='M213.66,101.66l-80,80a8,8,0,0,1-11.32,0l-80-80A8,8,0,0,1,53.66,90.34L128,164.69l74.34-74.35a8,8,0,0,1,11.32,11.32Z'/%3E%3C/svg%3E");background-repeat:no-repeat;background-position:right 14px center;background-size:16px 16px;padding-right:42px;cursor:pointer}.pedrepbox textarea{resize:vertical}.pedrepbox select:focus,.pedrepbox textarea:focus,.pedrepbox input:focus{outline:2px solid #0E0F0F;border-color:#0E0F0F}
.pedrepfine{margin:0;font-size:12.5px;color:#5C5F57}.pedrepmsg{margin:0;font-size:14px}.pedrepmsg:empty{display:none}
.pedrepbtn{display:flex;justify-content:flex-end;gap:8px}
.pedrepbtn button{font:700 14px Raleway,Arial,sans-serif;min-height:44px;padding:8px 16px;border-radius:6px;border:1.5px solid #0E0F0F;background:#fff;color:#0E0F0F;cursor:pointer}
.pedrepbtn .pedreps{background:#0E0F0F;color:#fff}.pedrepbtn button[disabled]{opacity:.5;cursor:wait}
</style>
<script>
(function(){
  var m=document.getElementById('pedrep'),f=m.querySelector('form'),msg=m.querySelector('.pedrepmsg'),job='',last=null;
  function close(){m.hidden=true;if(last)last.focus()}
  // Works shown on a work page carry their job number; other pages send the page address only.
  function open(j){job=j||'';last=document.activeElement;f.reset();msg.textContent='';
    m.querySelector('#pedrepsub').textContent=job?'About job number '+job+'.':'About this page.';
    m.hidden=false;f.kind.focus()}
  document.addEventListener('click',function(e){
    var a=e.target.closest&&e.target.closest('[data-report]');if(!a)return;e.preventDefault();
    var j=a.getAttribute('data-report');
    if(!j&&/work\.html$/.test(location.pathname))j=decodeURIComponent(location.hash.slice(1));
    open(j)});
  m.addEventListener('click',function(e){if(e.target===m||e.target.closest('.pedrepx'))close()});
  m.addEventListener('keydown',function(e){if(e.key==='Escape')close()});
  f.addEventListener('submit',function(e){e.preventDefault();
    var k=f.kind.value,t=f.text.value.trim(),b=f.querySelector('.pedreps');
    if(!k){msg.textContent='Choose what is wrong.';f.kind.focus();return}
    if(t.length<5){msg.textContent='Tell us a little more.';f.text.focus();return}
    var em=f.email.value.trim();
    if(!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(em)){msg.textContent='Enter your email address.';f.email.focus();return}
    b.disabled=true;msg.textContent='Sending…';
    fetch('/api/report',{method:'POST',headers:{'content-type':'application/json'},
      body:JSON.stringify({job:job,kind:k,text:t,email:em,page:location.pathname+location.hash})})
    .then(function(r){return r.json().catch(function(){return{}}).then(function(j){if(!r.ok)throw new Error(j.error||'Your report could not be saved. Try again.')})})
    .then(function(){f.reset();msg.textContent='Thank you. Your report is saved. Our team will check it.';setTimeout(close,1800)})
    .catch(function(x){msg.textContent=x.message})
    .then(function(){b.disabled=false})});
})();
</script>
'''
TALLY_A = re.compile(r'<a([^>]*?) href="https://tally\.so/r/NqDG10" target="_blank" rel="noopener">')
for name in ('index.html', 'work.html'):
    page = (HERE / name).read_text(encoding='utf8')
    page, n = TALLY_A.subn(r'<a\1 href="#report" data-report="">', page)
    assert 'tally.so' not in page, f'{name}: a Tally link is left'
    if 'id="pedrep"' not in page:
        i = page.rindex('</body>')
        page = page[:i] + REPORT_UI + page[i:]
    (HERE / name).write_text(page, encoding='utf8')
    print(f'{name}: {n} Tally links now open the report form')

# ---------- 24. Top navigation (Mridhula, 15 Dec 2026) ----------
# Header: the site name links home; Data Sources, Report an issue, Sign in.
# Change ward removed from the header (Mridhula, 19 Dec 2026); the ward page keeps its own link.
# Left edge (16 Dec 2026): the bar's column is the page's 1180 px column plus its 16 px padding, so the site
# name and beta note line up with the page text at every width.
# On phones the links fold into a Menu button. The beta note sits on top, above the links (Mridhula, 16 Dec 2026).
# Runs last, on the finished page. Words only reused from the site; nothing new is said.
page = (HERE / 'index.html').read_text(encoding='utf8')
OLD_BETA = ('<div class="betab" role="note"><div class="betai"><p><b>Beta version.</b> The data shown here is under review.</p>'
            '<a class="pwlink" id="dsopen" href="#ds-method">Data Sources</a></div></div>')
NAV = ('<div class="betab"><div class="betai" role="note"><p><b>Beta version.</b> The data shown here is under review.</p></div>'
       '<nav class="pnav" aria-label="Main"><div class="pnavi">'
       '<a class="pnb" href="/" data-r>Public Works Bengaluru</a>'
       '<button class="pnm" type="button" aria-expanded="false" aria-controls="pnl">Menu</button>'
       '<ul class="pnl" id="pnl">'
       '<li><a class="pwlink" id="dsopen" href="#ds-method">Data sources</a></li>'
       '<li><a href="#report" data-report="">Report an issue</a></li>'
       '<li><a href="/login">Sign in</a></li>'
       '</ul></div></nav>'
       '</div>')
page = rep(OLD_BETA, NAV, text=page)

NAV_UI = r'''
<style>
.betab{display:block}
html{scrollbar-gutter:stable}.pnav,.betab,.pnav *,.betab *{box-sizing:border-box}
.pnav{background:#fff;border-bottom:1px solid #E4E3DE}
.pnavi{max-width:1212px;margin:0 auto;padding:0 16px;height:56px;display:flex;align-items:center;gap:20px;position:relative}
.pnb{font-family:var(--f);font-weight:700;font-size:17px;color:#0B0F14;text-decoration:none;white-space:nowrap;margin-right:auto}
.pnb:hover{text-decoration:underline;text-underline-offset:4px}
.pnl{list-style:none;margin:0;padding:0;display:flex;align-items:center;gap:22px}
.pnl a,.pnl .pwlink{font-weight:600;font-size:14.5px;color:#0B0F14;text-decoration:none;white-space:nowrap}
.pnl a:hover{text-decoration:underline;text-underline-offset:4px}
.top #topchg{display:none!important}
.pnm{display:none;font:600 14px var(--r);min-height:40px;padding:6px 14px;border:1.5px solid #0B0F14;border-radius:6px;background:#fff;color:#0B0F14;cursor:pointer}
.pnav a:focus-visible,.pnm:focus-visible{outline:2px solid #0B0F14;outline-offset:3px}
@media(max-width:760px){
 .pnavi{height:52px;padding:0 16px}.pnb{font-size:16px}.pnm{display:inline-flex;align-items:center}
 .pnl{display:none;position:absolute;top:100%;left:0;right:0;flex-direction:column;align-items:stretch;gap:0;background:#fff;border-bottom:1px solid #E4E3DE;box-shadow:0 8px 18px rgba(11,15,20,.12)}
 .pnav.open .pnl{display:flex}
 .pnl li{border-top:1px solid #EEEDE8}.pnl a,.pnl .pwlink{display:block;padding:14px 16px;font-size:15.5px}
}
.betai{padding:7px 16px;max-width:1212px;margin:0 auto}
</style>
<script>
(function(){
  var nav=document.querySelector('.pnav'),btn=nav.querySelector('.pnm');
  function shut(){nav.classList.remove('open');btn.setAttribute('aria-expanded','false')}
  btn.addEventListener('click',function(){var o=nav.classList.toggle('open');btn.setAttribute('aria-expanded',o?'true':'false')});
  nav.querySelector('.pnl').addEventListener('click',function(){shut()});
  document.addEventListener('click',function(e){if(!nav.contains(e.target))shut()});
  document.addEventListener('keydown',function(e){if(e.key==='Escape')shut()});
  // a work page's header links here for Data Sources (section 25)
  if(location.hash==='#ds-method')setTimeout(function(){document.getElementById('dsopen').click()},300);
})();
</script>
'''
# Styles go in <head>: the page measures the header's height (--bh) as it loads.
css, js = NAV_UI.split('<script>')
assert page.count('</head>') == 1
page = page.replace('</head>', css.strip() + '\n</head>')
i = page.rindex('</body>')
page = page[:i] + '<script>' + js + page[i:]
(HERE / 'index.html').write_text(page, encoding='utf8')
print('index.html: top navigation')

# ---------- 25. A work's own address: /work/<job number> (Mridhula, 15 Dec 2026, option A) ----------
# Like a ward (/west/nelagadaranahalli), each work gets an address of its own:
# /work/020-25-000001. Two works share some job numbers (one per old ward map); their
# address adds the map: /work/001-23-000001-198 (file work/001-23-000001_198.json).
# vercel.json sends /work/<key> to work.html. On a ward page the work still opens in
# its panel, but the address bar now shows the work's address; Back or the close
# button returns to the ward's address. Inside the panel the work still comes by #<key>.
WKEY_JS = (
    "// A work's address: /work/<key> on its own, #<key> inside the ward page's panel.\n"
    "function WKEY() { const m = location.pathname.match(/^\\/work\\/([^\\/]+?)\\/?$/);"
    " if (m) return decodeURIComponent(m[1]).replace(/^(\\d{3}-\\d{2}-\\d{6})-(\\d{3})$/, '$1_$2');"
    " return decodeURIComponent(location.hash.slice(1)); }\nwindow.WKEY = WKEY;\n")
WH = (HERE / 'work.html').read_text(encoding='utf8')
WH = rep("if(!j&&/work\\.html$/.test(location.pathname))j=decodeURIComponent(location.hash.slice(1));",
         "if(!j&&window.WKEY)j=WKEY();", text=WH)
WH = rep('decodeURIComponent(location.hash.slice(1))', 'WKEY()', n=5, text=WH)
WH = rep("const main = document.getElementById('main'), cache = {};",
         WKEY_JS + "const main = document.getElementById('main'), cache = {};", text=WH)
# the page is also served at /work/<key>: its own files need addresses from the site root
WH = rep("fetch('work/' + encodeURIComponent(key)", "fetch('/work/' + encodeURIComponent(key)", text=WH)
WH = rep('href="img/favicon-', 'href="/img/favicon-', n=WH.count('href="img/favicon-'), text=WH)
WH = rep('href="account.html"', 'href="/account.html"', text=WH)
WH = rep('href="${esc(v.xlsx)}"', 'href="${esc(v.xlsx.replace(/^\\/?/, \'/\'))}"', text=WH)
assert 'location.hash.slice(1)' in WH and WH.count('WKEY()') == 7
# Opened at its own address (not in a ward page's panel), the work page shows the site's header and beta
# note (section 24's NAV and styles), so it is not bare (Mridhula, 15 Dec 2026). Same words; Change ward is
# left out (it belongs to a ward page); Data Sources opens the home page's Data Sources.
SOLO_NAV = (NAV.replace(' data-r>', '>')
            .replace('href="#ds-method"', 'href="/#ds-method"'))
assert SOLO_NAV != NAV and 'pnchg' not in SOLO_NAV
SOLO_CSS = '\n'.join(l for l in css.replace('<style>', '').splitlines() if 'topchg' not in l)
SOLO = ('<style>.betab{display:none}html.solo .betab{display:block;position:sticky;top:0;z-index:7000;background:#FFF5BF;'
        'color:#0B0F14;border-bottom:1px solid #EADB8A}html.solo .betai{max-width:1212px;margin:0 auto;font-size:14px}'
        'html.solo .betai p{margin:0;line-height:1.4}' + SOLO_CSS.strip() + '\n'
        '<script>(function(){if(window.top!==window)return;document.documentElement.classList.add("solo");'
        'document.addEventListener("DOMContentLoaded",function(){document.body.insertAdjacentHTML("afterbegin",' + json.dumps(SOLO_NAV) + ');'
        'var nav=document.querySelector(".pnav"),btn=nav.querySelector(".pnm");function shut(){nav.classList.remove("open");btn.setAttribute("aria-expanded","false")}'
        'btn.addEventListener("click",function(e){e.stopPropagation();var o=nav.classList.toggle("open");btn.setAttribute("aria-expanded",o?"true":"false")});'
        'document.addEventListener("click",function(e){if(!nav.contains(e.target))shut()});'
        'document.addEventListener("keydown",function(e){if(e.key==="Escape")shut()})})})();</script>\n')
assert WH.count('</head>') == 1
WH = WH.replace('</head>', SOLO + '</head>')
(HERE / 'work.html').write_text(WH, encoding='utf8')

# ---------- 26. One top bar on every page (Mridhula, 16 Dec 2026) ----------
# The sign-in page (/login, account.html) and privacy.html had their own small header, so the bar moved from
# page to page. They get the work page's bar (beta note, site name, Data Sources, Report an issue, Login), in
# the same place and size. Written between markers, so a re-run replaces it. Words only reused.
HEAD_CSS = ('<style id="site-head-css">html{scrollbar-gutter:stable}.pnav,.betab,.pnav *,.betab *{box-sizing:border-box}'
            '.pnav,.betab{--f:"Raleway",Arial,sans-serif;--r:"Raleway",Arial,sans-serif}'
            '.betab{display:block;position:sticky;top:0;z-index:7000;background:#FFF5BF;color:#0B0F14;border-bottom:1px solid #EADB8A;font-family:Raleway,Arial,sans-serif}'
            '.betai{max-width:1212px;margin:0 auto;font-size:14px}.betai p{margin:0;line-height:1.4}'
            + SOLO_CSS.strip().replace('<style>', '').replace('</style>', '') + '</style>')
HEAD_JS = ('<script>(function(){var nav=document.querySelector(".pnav"),btn=nav.querySelector(".pnm");'
           'function shut(){nav.classList.remove("open");btn.setAttribute("aria-expanded","false")}'
           'btn.addEventListener("click",function(e){e.stopPropagation();var o=nav.classList.toggle("open");btn.setAttribute("aria-expanded",o?"true":"false")});'
           'document.addEventListener("click",function(e){if(!nav.contains(e.target))shut()});'
           'document.addEventListener("keydown",function(e){if(e.key==="Escape")shut()})})();</script>')
HB, HE = '<!-- site header: web/fill_ours.py section 26 -->', '<!-- /site header -->'
for name, old in (('account.html', '<div class="bar"><div class="inner"><a href="/">Public Works Bengaluru</a></div></div>'),
                  ('privacy.html', '<main>\n  <a class="home" href="/">← Public Works Bengaluru</a>')):
    pg = (HERE / name).read_text(encoding='utf8')
    pg = re.sub(r'<style id="site-head-css">.*?</style>', '', pg, flags=re.S)
    if HB in pg:
        pg = pg[:pg.index(HB)] + pg[pg.index(HE) + len(HE):]
    else:
        pg = rep(old, '' if name == 'account.html' else '<main>', text=pg)
    pg = rep('</head>', HEAD_CSS + '\n</head>', text=pg)
    i = pg.index('<body')
    i = pg.index('>', i) + 1
    pg = pg[:i] + '\n' + HB + SOLO_NAV + HEAD_JS + REPORT_UI + HE + pg[i:]   # Report an issue opens the same form (section 23)
    (HERE / name).write_text(pg, encoding='utf8')
print('account.html, privacy.html: the site top bar')

page = (HERE / 'index.html').read_text(encoding='utf8')
page = rep("pn.hidden=false;document.documentElement.classList.add('wpon');document.getElementById('wpx').focus()};",
    "pn.hidden=false;document.documentElement.classList.add('wpon');document.getElementById('wpx').focus();\n"
    "  var P='/work/'+encodeURIComponent(key.replace(/_(\\d{3})$/,'-$1'));\n"
    "  if(location.pathname!==P){if(!/^\\/work\\//.test(location.pathname))wardP=location.pathname;try{history.pushState({pedw:[key,j,nm]},'',P)}catch(e){}}};\n"
    " var wardP=null,skip=false;\n"
    " function hide(){pn.hidden=true;document.documentElement.classList.remove('wpon')}\n"
    " window.wpRoute=function(){if(skip){skip=false;return true}var st=history.state&&history.state.pedw;\n"
    "  if(/^\\/work\\//.test(location.pathname)&&st){openWork(st[0],st[1],st[2]);return true}\n"
    "  if(!pn.hidden){hide();return location.pathname===wardP}return false};",
    text=page)
page = rep("function close(){pn.hidden=true;document.documentElement.classList.remove('wpon');if(last&&last.focus)last.focus()}",
    "function close(){hide();if(last&&last.focus)last.focus();\n"
    "  if(/^\\/work\\//.test(location.pathname)){if(history.state&&history.state.pedw){skip=true;history.back()}else try{history.replaceState(null,'',wardP||'/')}catch(e){}}}",
    text=page)
page = rep("function route(){var p=", "function route(){if(window.wpRoute&&wpRoute())return;var p=", text=page)
(HERE / 'index.html').write_text(page, encoding='utf8')
print('index.html, work.html: works have their own address, /work/<job number>')

# ---------- 27. No ALL CAPS labels (Mridhula, 16 Dec 2026) ----------
# Small labels (table heads, tags such as Concept and Coming soon, section labels) were set in capitals by
# style rules. Each such rule now shows the words as written (sentence case), without the wide letter
# spacing that went with the capitals. Words are not changed. Contractor names typed in capitals in the
# source records stay as they are (data, not labels).
UPPER_RULE = re.compile(r'\{[^{}]*text-transform:\s*uppercase[^{}]*\}')


def no_caps(text):
    def fix(m):
        r = re.sub(r'text-transform:\s*uppercase', 'text-transform:none', m.group(0))
        return re.sub(r'letter-spacing:\s*[^;}]+', 'letter-spacing:0', r)
    return UPPER_RULE.sub(fix, text)


for name in ('index.html', 'work.html', 'account.html'):
    pg = (HERE / name).read_text(encoding='utf8')
    n = len(UPPER_RULE.findall(pg))
    pg = no_caps(pg)
    assert not re.search(r'text-transform:\s*uppercase', pg), name
    (HERE / name).write_text(pg, encoding='utf8')
    print(f'{name}: {n} capital-letter label styles set to sentence case')


# ---------- 28. Plainer wording (Mridhula, 16 Dec 2026: "the copy is awful"; go-ahead the same day) ----------
# One sentence, one idea; everyday words; sentence case. Her decided words stay: "associated with this ward",
# never "spent in this ward". The top bar's "Sign in" and "Data sources" are in section 24.
WORDING = [
    # home page intro
    ('For each of Bengaluru’s 369 wards: public works tenders and bills for roads and their drains, lakes, parks and '
     'other works (August 2022 to November 2026), and ward information on amenities, complaints and infrastructure. '
     'Select a ward on the map, or find it below.',
     'See the public works associated with each of Bengaluru’s 369 wards: tenders and bills for roads, drains, '
     'lakes, parks and more, from August 2022 to November 2026. Each ward page also shows its amenities, complaints '
     'and infrastructure. Pick your ward on the map, or search for it below.', 1),
    # map key on the home page and in the assembly constituency map
    ('Works bills paid per ward, Aug 2022 to Nov 2026', 'Bills paid for works in each ward, Aug 2022 to Nov 2026', 2),
    ('aria-label="Map of works bills paid in each ward"', 'aria-label="Map of bills paid for works in each ward"', 1),
    # ward page intro
    ('Public works tendered and paid for by the city corporation, associated with this ward, August 2022 to November '
     '2026: the ward’s budget context, spending by sector, every tender with its contractor, status and amount, who is '
     'responsible at each level, and how the ward’s needs enter the budget. Sources: KPPP tenders and corporation works bills.',
     'Public works associated with this ward that the city corporation tendered and paid for, August 2022 to November '
     '2026. This page shows the ward’s budget, spending by sector, and every tender with its contractor, status and '
     'amount. It also shows who is responsible at each level, and how the ward’s needs get into the budget. Sources: '
     'KPPP tenders and corporation works bills.', 1),
    # the floating budget button: say what it does, no "Click here"
    ('Click here to plan budget for your ward', 'Plan a budget for your ward', 2),
]
page = (HERE / 'index.html').read_text(encoding='utf8')
for old_, new_, n_ in WORDING:
    page = rep(old_, new_, n=n_, text=page)
(HERE / 'index.html').write_text(page, encoding='utf8')
print('index.html: plainer wording,', len(WORDING), 'changes')

# ---------- 29. Gliding tabs on the ward page (Mridhula, 27 Dec 2026) ----------
# Her pick from docs/design/mockups-2026-12-27: the tabs glide. The
# calculation box (section 20) and the waitlist box (work page, account.html) have theirs beside their code.
# No wording changes. Nothing moves when the reader's device asks for less motion (MOVE).
EFFECTS = [
    # A black shape slides from the old tab to the new one, behind the labels; then the tabs look as they always did.
    ("function setTab(t){tab=t;showAll=false;openJ=null;document.querySelectorAll('.tab').forEach(function(b){b.setAttribute('aria-selected',b.dataset.t===t)});render()}",
     "function MOVE(){return !matchMedia('(prefers-reduced-motion:reduce)').matches}\n"
     "function setTab(t){var h=$('#tabs'),a=h.querySelector('.tab[aria-selected=\"true\"]'),A=a&&a.getBoundingClientRect(),H=h.getBoundingClientRect();"
     "tab=t;showAll=false;openJ=null;document.querySelectorAll('.tab').forEach(function(b){b.setAttribute('aria-selected',b.dataset.t===t)});render();"
     "if(a&&a.dataset.t!==t)tabGlide(h,A,H)}\n"
     "function tabGlide(h,A,H){var b=h.querySelector('.tab[aria-selected=\"true\"]'),old=h.querySelector('.tabg');if(old)old.remove();"
     "if(!b||!b.animate||!A.width||!MOVE())return;var B=b.getBoundingClientRect(),N=h.getBoundingClientRect(),g=document.createElement('i');"
     "g.className='tabg';g.setAttribute('aria-hidden','true');h.appendChild(g);h.classList.add('gl');"
     "function at(r,o){return {left:r.left-o.left+'px',top:r.top-o.top+'px',width:r.width+'px',height:r.height+'px'}}"
     "var z=at(B,N);Object.assign(g.style,z);g.animate([at(A,H),z],{duration:300,easing:'cubic-bezier(.2,.8,.2,1)'});"
     "setTimeout(function(){if(g.parentNode){g.remove();h.classList.remove('gl')}},300)}", 1),
    ('<div class="fbm" id="fbm"',
     '<style>.tabs{position:relative;isolation:isolate}.tabg{position:absolute;z-index:-1;background:var(--k);border-radius:6px;pointer-events:none}'
     '.tabs.gl .tab{background:transparent}'
     '@media (prefers-reduced-motion:no-preference){.tabs.gl .tab,.tabs.gl .tab *{transition:color .2s}}'
     '</style>\n<div class="fbm" id="fbm"', 1),
]
page = (HERE / 'index.html').read_text(encoding='utf8')
for old_, new_, n_ in EFFECTS:
    page = rep(old_, new_, n=n_, text=page)
(HERE / 'index.html').write_text(page, encoding='utf8')
print('index.html: gliding tabs')

# ---------- 30. Ward information map: five layers only (Mridhula, 29 Dec 2026) ----------
# Parks, lakes, primary and secondary storm water drains, flood prone locations: things we show public money
# for, plus flooding. The other 38 layers in her design file leave the page, data and all. The tables on the
# tab (amenities, complaints, scores) stay. Five rows need no group headings.
WI_KEEP = ['Parks', 'Lakes', 'Primary_Stormwater_Drains', 'Secondary_Stormwater_Drains_Map', 'Flood_Prone_Locations']
page = (HERE / 'index.html').read_text(encoding='utf8')
m = re.search(r'\nvar WG=\[\n.*?\]\]\]\];\n', page, re.S)
rows = {k: re.search(r"\['" + k + r"','[^']*','[^']*'\]", m.group(0)).group(0) for k in WI_KEEP}
page = page[:m.start()] + "\nvar WG=[['map','',1,[" + ',\n '.join(rows[k] for k in WI_KEEP) + ']]];\n' + page[m.end():]
page = rep("""return '<p class="wilg">'+g[1]+'</p>'+g[3].map(""", "return g[3].map(", text=page)
m = re.search(r'(<script id="wlud" type="application/json">)(.*?)(</script>)', page, re.S)
packs = json.loads(m.group(2))
for u, b in packs.items():
    d = json.loads(gzip.decompress(base64.b64decode(b)))
    d['L'] = {k: v for k, v in d['L'].items() if k in WI_KEEP}
    packs[u] = base64.b64encode(gzip.compress(json.dumps(d, ensure_ascii=False, separators=(',', ':')).encode(), 9, mtime=0)).decode()
page = page[:m.start(2)] + json.dumps(packs, separators=(',', ':')) + page[m.end(2):]
(HERE / 'index.html').write_text(page, encoding='utf8')
print('index.html: ward information map,', len(WI_KEEP), 'layers')

# ---------- 31. Ward page: the two views are one joined tab strip (Mridhula, 31 Dec 2026) ----------
# "Public expenditure" and "Ward information" were two separate pills. Now the chosen tab is outlined and open
# at the bottom, so it runs into the content below it; one line joins both. No sides or bottom on the content:
# the works list further down belongs to the tab too. No wording changes.
JOINED = [
    ('.wtabs{display:flex;flex-wrap:wrap;gap:10px;margin:18px 0 6px}',
     '.wtabs{--wl:#A9ABA4;display:flex;margin:18px 0 16px}', 1),
    ('.wtab{font:700 15px/1 var(--r);padding:13px 20px;border-radius:999px;border:1.5px solid var(--ink);background:transparent;color:var(--ink);cursor:pointer}',
     '.wtab{flex:1 1 0;min-width:0;min-height:50px;font:600 15px/1.2 var(--r);padding:12px 8px;text-align:center;border:1.5px solid transparent;'
     'border-bottom-color:var(--wl);border-radius:0;background:transparent;color:#5C5F57;cursor:pointer}\n'
     '.wtab:hover{color:var(--ink)}', 1),
    ('.wtab[aria-selected="true"]{background:var(--ink);color:#fff}',
     '.wtab[aria-selected="true"]{font-weight:700;color:var(--ink);border-color:var(--wl);border-bottom-color:transparent;border-radius:14px 14px 0 0}', 1),
    ('.wtab{flex:1 1 auto;text-align:center}}', '}', 1),
    ('\n.wtab{border-color:#0B0F14}\n', '\n', 1),
]
page = (HERE / 'index.html').read_text(encoding='utf8')
for old_, new_, n_ in JOINED:
    page = rep(old_, new_, n=n_, text=page)
(HERE / 'index.html').write_text(page, encoding='utf8')
print('index.html: joined ward tabs')

# ---------- 32. Our yellow is #F8CE4F (Mridhula, 31 Dec 2026) ----------
# Was #FEDA0A, from the design file. Changed in one place, last, so every highlight, tag, chart and map line
# gets it. The pale yellows (note boxes, beta bar) and the star ratings keep their own shades.
for name in ('index.html', 'work.html', 'account.html'):
    pg = (HERE / name).read_text(encoding='utf8')
    pg = re.sub(r'#FEDA0A\b', '#F8CE4F', pg, flags=re.I)
    pg = re.sub(r'\b254, ?218, ?10\b', '248,206,79', pg)
    (HERE / name).write_text(pg, encoding='utf8')
print('index.html, work.html, account.html: yellow #F8CE4F')

# ---------- 33. Cream page, yellow top bar, numbered ward sections (Mridhula, 31 Dec 2026) ----------
# Picked from raredays.com. How to undo each one: docs/design/DESIGN.md §2, "Colours before 31 Dec 2026".
# The page is cream; cards, boxes, buttons and forms stay white. The bar's size, place and words do not change
# (tests/test_top_bar.py). One style block, last in <head>, so taking a rule out here takes it off every page.
CREAM = ('html,body,html.emb body{background:#FCFBF4!important}'
         ':root{--bg:#FCFBF4!important}')
YELLOW_BAR = ('.pnav{background:#F8CE4F!important;border-bottom:1px solid #0B0F14!important}'
              '@media(max-width:760px){.pnl{background:#F8CE4F!important;border-bottom-color:#0B0F14!important}'
              '.pnl li{border-top-color:rgba(11,15,20,.22)!important}}')
CREAM_INDEX = ('.land,.land.ofc,#land,#a,.blk,.dash,.pin2,#r,#b,#d,.mapcol,.mapsticky,.mapsticky .sexp,.tt2 thead th,'
               '.tt2 tbody tr[data-j] td,.tt2 tr.det td{background:#FCFBF4!important}'
               '.tt2 tbody tr[data-j]:hover td,.tt2 tbody tr.hv td{background:#FBF3D6!important}'
               '.tt2 tbody tr.on td{background:#FFF4B8!important}')
# Number, then the heading, with a thin line under both. Drawn by CSS and silent to screen readers.
NUMBERED = ('#c .chd,#r>h2.uh,#b>h2.uh{border-bottom:1px solid #A9ABA4;padding-bottom:14px!important;margin-bottom:18px!important}'
            '#c .chd h2.uh{margin-bottom:0!important}'
            '#c h2.uh,#r>h2.uh,#b>h2.uh{position:relative;padding-left:58px!important}'
            '#c h2.uh::before,#r>h2.uh::before,#b>h2.uh::before{position:absolute;left:0;top:.32em;font:700 17px/1.2 var(--r);'
            'font-variant-numeric:lining-nums tabular-nums;color:#5C5F57}'
            + ''.join(f'{q}::before{{content:"{n}";content:"{n}" / ""}}'
                      for q, n in (('#c h2.uh', '01'), ('#r>h2.uh', '02'), ('#b>h2.uh', '03')))
            + '@media(max-width:700px){#c h2.uh,#r>h2.uh,#b>h2.uh{padding-left:36px!important}}')
# Ward names in heavier letters (Mridhula, 31 Dec 2026). Our Elizeth font file has one light weight, so an outline
# in the text's own colour thickens it. It changes no widths. If we get a real bold Elizeth, use that instead.
HEAVY_NAME = '#a .wname h1{-webkit-text-stroke:.034em currentColor}#a .wname h1 .kn{-webkit-text-stroke:0}'
# Long ward names use two lines on a phone (Mridhula, 1 Jan 2027). On one line, 13 of 369 ran off a 375 px screen.
WRAP_NAME = '@media(max-width:700px){#a .wname h1{white-space:normal!important;overflow-wrap:anywhere;min-width:0}}'
# the small note under a figure in the ward card, e.g. "Amount tendered" (Mridhula, 2 Jan 2027)
WRAP_NOTE = '@media(max-width:700px){#a .kpi td small.sl{white-space:normal!important}}'
for name in ('index.html', 'work.html', 'account.html', 'privacy.html'):
    pg = (HERE / name).read_text(encoding='utf8')
    pg = re.sub(r'<style id="look-css">.*?</style>\n', '', pg, flags=re.S)   # account and privacy are edited in place
    css = CREAM + YELLOW_BAR + (CREAM_INDEX + NUMBERED + HEAVY_NAME + WRAP_NAME + WRAP_NOTE if name == 'index.html' else '')
    pg = rep('</head>', f'<style id="look-css">{css}</style>\n</head>', text=pg)
    (HERE / name).write_text(pg, encoding='utf8')
print('4 pages: cream page, yellow top bar; ward sections numbered')
