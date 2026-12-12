"""Build docs/design/styleguide.html: the live site's style guide (12 Dec 2026).

The rules live in docs/design/DESIGN.md. This page shows them.
The Elizeth title font and the icon set are copied from web/work.html at build
time, so the guide uses the live site's real assets. Run from ped-map:
    python3 docs/design/build_styleguide.py
"""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = (HERE.parent.parent / 'web/work.html').read_text(encoding='utf8')
FONT = re.search(r'@font-face\{font-family:"Elizeth"[^}]*\}', WORK).group(0)
s = WORK.index('<svg width="0" height="0"')
SPRITE = WORK[s:WORK.index('</svg>', s) + 6]


def ico(i):
    return f'<svg class="ico" aria-hidden="true"><use href="#{i}"></use></svg>'


NOTYET = '<span class="ny">Site: not yet</span>'

SW = [  # name, hex, token, use
    ('Yellow', '#FEDA0A', '--y / --yellow', 'Our colour. Page-top band, highlights, steps in our timeline.'),
    ('Butter', '#FFF7C7', '--y2 / --butter', 'Note boxes, such as the Reviewer\'s Note.'),
    ('Ink', '#0E0F0F', '--k / --ink', 'Text, outlines, filled buttons.'),
    ('Ink 2', '#33352F', '--k2 / --ink-2', 'Body paragraphs.'),
    ('Muted', '#5C5F57', '--mu / --muted', 'Captions and source lines.'),
    ('Line', '#E2E1DA', '--ln / --line', 'Rules and box borders.'),
    ('Paper', '#F5F5F1', '--pa / --paper', 'Paper panels.'),
    ('Pink', '#E72463', '--pink', 'Link underline, warnings.'),
]
CHART = [('Blue', '#2ACAD9'), ('Teal', '#138f9b'), ('Green', '#49B171'), ('Mustard', '#F6A424'), ('Rose', '#F0858C')]

TYPE = [  # role, phone, desktop, sample, css
    ('Page title', '32–38 px', '40–52 px', 'Garudachar Palya', 'font:400 46px/1.1 Elizeth,Georgia,serif;letter-spacing:-.02em'),
    ('Section heading (H2)', '26–30 px', '32–40 px', 'How long it took', 'font:700 34px/1.15 Raleway,Arial,sans-serif'),
    ('Subsection (H3)', '19–22 px', '20–24 px', 'Official work description', 'font:700 22px/1.25 Raleway,Arial,sans-serif'),
    ('Headline figure', '26–30 px', '28–34 px', '₹69.9 lakh', 'font:700 30px/1.1 Raleway,Arial,sans-serif;font-variant-numeric:tabular-nums'),
    ('Body', '16 px', '16–18 px', 'The contractor must fix defects in this work until 20 Dec 2026, once the city tells them.', 'font:400 16px/1.6 Raleway,Arial,sans-serif;color:#33352F'),
    ('Button / filter', '14–16 px', '14–16 px', 'Download Excel', 'font:700 15px/1.2 Raleway,Arial,sans-serif'),
    ('Kicker', '12–13 px', '12–13 px', 'Job 107-23-000012 · B N Prakash', 'font:700 12.5px/1.3 Raleway,Arial,sans-serif;letter-spacing:.12em;text-transform:uppercase;color:#33352F'),
    ('Caption / source', '12.5–14 px', '12.5–14 px', 'Source: Agreement · Read by AI from a document; not checked by a person.', 'font:400 13px/1.5 Raleway,Arial,sans-serif;color:#5C5F57'),
]

AVOID = [
    ('Colour', [
        ('A new colour', 'Yellow, ink and greys only. Chart colours stay in charts and maps. (12 Dec: a teal money block was tried and removed.)'),
        ('Coloured text', 'Text is black or grey. Meaning never rests on colour alone.'),
        ('Dark mode, gradients, glass, glow', 'Light theme only. Flat colour.'),
    ]),
    ('Shape and layout', [
        ('Heavy black borders on boxes', 'Boxes take a 1 px light grey border. (Mridhula, 12 Dec.)'),
        ('Square corners', 'Boxes are rounded, 14 px.'),
        ('A column that sticks while it is taller than the screen', 'Its bottom can never be reached. (Fixed on the work page, 12 Dec.)'),
        ('White text on a white button', 'Check every filled button in the browser.'),
        ('Repeated icon-title-text tiles, everything centred', 'Left-aligned, one idea at a time.'),
    ]),
    ('Content and trust', [
        ('A step ticked from a BBMP upload slot', 'The timeline is ours. A step is filled only from an event we read.'),
        ('A matched link shown as fact', 'Show the method and the confidence.'),
        ('A number not in NUMBERS.md', 'Quote the ID and the base.'),
        ('Implying waste the record does not show', 'State the fact and stop. "Still liable", not "paid for again".'),
        ('Missing shown as zero', 'Say "Not known" or "Not recorded".'),
        ('New wording added without asking', 'New site text needs Mridhula\'s OK. 8th-grade level.'),
        ('Contractor ID papers (slots WO-11, 12, 13)', 'Never linked or shown.'),
    ]),
]


def swatches():
    a = ''.join(f'<div class="sw"><div class="swc" style="background:{h}"></div><div class="swi"><b>{n}</b><code>{h}</code><code>{t}</code><span>{u}</span></div></div>' for n, h, t, u in SW)
    b = ''.join(f'<div class="sw sm"><div class="swc" style="background:{h}"></div><div class="swi"><b>{n}</b><code>{h}</code></div></div>' for n, h in CHART)
    return a, b


def type_rows():
    return ''.join(f'<tr><td><b>{r}</b><br><span class="mu">{p} phone · {d} desktop</span></td><td><div style="{c}">{s}</div></td></tr>' for r, p, d, s, c in TYPE)


def avoid():
    n, out = 0, ''
    for g, items in AVOID:
        li = ''
        for bad, fix in items:
            n += 1
            li += f'<li><span class="n">{n}</span><p><b>{bad}</b> — {fix}</p></li>'
        out += f'<h3 class="avg">{g}</h3><ol class="av">{li}</ol>'
    return f'<div class="avbox">{out}</div>'  # one card, packed rows (Mridhula, 12 Dec 2026)


SW1, SW2 = swatches()
STEPS = [('y', '3', 'Budget', '21 Oct 2022'), ('y', '4', 'Tender', '30 Jan 2023'), ('f', '6', 'Execution', 'Paper filed, not verified'), ('n', '1', 'Need', 'No paper filed')]

HTML = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Style guide · Public Works Bengaluru</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Raleway:wght@400;500;600;700;800&display=swap">
<style>
{FONT}
:root{{--y:#FEDA0A;--y2:#FFF7C7;--k:#0E0F0F;--k2:#33352F;--mu:#5C5F57;--ln:#E2E1DA;--pa:#F5F5F1;--pink:#E72463;--ok:#2f8f55;--part:#a86400}}
*,*::before,*::after{{box-sizing:border-box}}html{{scroll-behavior:smooth}}
body{{margin:0;font:400 16px/1.6 Raleway,Arial,sans-serif;color:var(--k);background:#fff;-webkit-font-smoothing:antialiased}}
a{{color:var(--k);text-decoration:underline;text-decoration-color:var(--pink);text-underline-offset:3px}}
code{{font:500 12px/1.4 ui-monospace,Menlo,monospace;color:var(--mu)}}
.ico{{width:18px;height:18px;flex:none;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}}
.top{{position:sticky;top:0;z-index:9;background:#fff;border-bottom:1px solid var(--ln);display:flex;gap:4px;align-items:center;padding:0 16px;height:52px;overflow-x:auto;scrollbar-width:none}}
.top b{{font-size:13px;margin-right:14px;white-space:nowrap}}.top a{{font-size:13px;font-weight:600;color:var(--mu);text-decoration:none;padding:6px 10px;white-space:nowrap;border-radius:999px}}.top a:hover{{background:var(--pa);color:var(--k)}}
.band{{background:var(--y);padding:40px 16px 36px}}.band .in,.page{{max-width:1180px;margin:0 auto}}
.kick{{font:700 12.5px/1.3 Raleway,Arial,sans-serif;letter-spacing:.12em;text-transform:uppercase;color:var(--k2);margin:0 0 10px}}
.band h1{{font:400 clamp(36px,5vw,52px)/1.05 Elizeth,Georgia,serif;letter-spacing:-.02em;margin:0}}.band p{{max-width:62ch;margin:14px 0 0;color:var(--k2)}}
.page{{padding:0 16px 80px}}
section{{padding:56px 0 8px;border-bottom:1px solid var(--ln)}}section:last-of-type{{border-bottom:0}}
.sl{{font:700 12px/1 Raleway,sans-serif;letter-spacing:.12em;text-transform:uppercase;color:var(--mu)}}
h2{{font:700 clamp(26px,3vw,34px)/1.15 Raleway,sans-serif;margin:8px 0 8px}}.sd{{color:var(--k2);max-width:66ch;margin:0 0 24px}}
.gt{{font:700 18px/1.3 Raleway,sans-serif;margin:28px 0 12px}}.mu{{color:var(--mu);font-size:13px}}
.ny{{display:inline-block;font:700 11px/1 Raleway,sans-serif;letter-spacing:.06em;text-transform:uppercase;background:var(--k);color:var(--y);padding:4px 7px;border-radius:4px;margin-left:6px;vertical-align:2px}}
.grid{{display:grid;gap:14px;grid-template-columns:1fr}}
@media(min-width:600px){{.grid{{grid-template-columns:repeat(2,1fr)}}}}@media(min-width:960px){{.grid.g4{{grid-template-columns:repeat(4,1fr)}}.grid.g3{{grid-template-columns:repeat(3,1fr)}}}}
.sw{{border:1px solid var(--ln);border-radius:14px;overflow:hidden;background:#fff}}.swc{{height:72px;border-bottom:1px solid var(--ln)}}.sw.sm .swc{{height:40px}}
.swi{{padding:10px 12px 12px;display:flex;flex-direction:column;gap:2px}}.swi span{{font-size:13px;color:var(--k2);margin-top:4px;line-height:1.4}}
table.ty{{width:100%;border-collapse:collapse}}table.ty td{{border-top:1px solid var(--ln);padding:14px 12px 14px 0;vertical-align:middle}}table.ty td:first-child{{width:220px}}
.demo{{border:1px dashed var(--ln);border-radius:14px;padding:20px;background:var(--pa)}}
.box{{background:#fff;border:1px solid var(--ln);border-radius:14px;padding:18px 20px}}
.shadow{{box-shadow:6px 6px 0 var(--k)}}
.row{{display:flex;flex-wrap:wrap;gap:10px;align-items:center}}
.btn{{display:inline-flex;align-items:center;gap:6px;font:700 15px/1.2 Raleway,sans-serif;padding:10px 16px;min-height:44px;border:1.5px solid var(--k);border-radius:10px;background:transparent;color:var(--k);text-decoration:none;cursor:pointer}}
.btn.fill{{background:var(--k);color:#fff}}.btn.fill .ico{{color:#fff}}
.st{{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:600;border-radius:999px;padding:2px 10px 2px 8px;white-space:nowrap;border:1px solid color-mix(in srgb,var(--c) 50%,transparent);background:color-mix(in srgb,var(--c) 13%,#fff)}}.st i{{width:8px;height:8px;border-radius:50%;background:var(--c)}}
.cat{{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:600}}.cat i{{width:10px;height:10px;border-radius:2px;background:#138f9b}}
.chip{{border:1px solid var(--ln);border-radius:999px;padding:3px 10px;font-size:12.5px;text-decoration:none}}
.k{{display:flex;align-items:center;gap:6px;font-size:11.5px;font-weight:700;letter-spacing:.12em;text-transform:uppercase}}
.f{{border-top:1px solid var(--ln);padding:12px 0}}.f:first-child{{border-top:0;padding-top:0}}.v{{font-size:20px;font-weight:700;margin:2px 0}}.sub{{margin:0;font-size:13px;color:var(--mu);line-height:1.5}}
.note{{background:var(--y2);border:1px solid #EADF9A;border-radius:14px;padding:16px 18px}}.note p{{margin:0}}.note .sub{{margin-top:8px}}.note .q{{margin-top:12px;padding-top:12px;border-top:1px solid rgba(14,15,15,.15)}}
.steps{{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(4,1fr);gap:8px;text-align:center}}
.dot{{display:inline-flex;align-items:center;justify-content:center;width:38px;height:38px;border-radius:50%;font-weight:700;background:#fff}}
.y .dot{{background:var(--y);border:1.5px solid var(--k)}}.f2 .dot{{border:1.5px solid var(--k)}}.n .dot{{border:1.5px dashed #9a9a92;color:#9a9a92}}
.steps b{{display:block;font-size:13px;margin-top:6px}}.steps .d{{display:block;font-size:11.5px;color:var(--mu);line-height:1.35}}
.tl{{list-style:none;margin:0;padding:4px 0 0 46px;position:relative}}.tl::before{{content:"";position:absolute;left:23px;top:8px;bottom:18px;border-left:1.5px solid var(--k)}}
.ev{{position:relative;padding:0 0 18px;display:flex;flex-direction:column;gap:2px}}
.ic{{position:absolute;left:-38px;top:-2px;width:28px;height:28px;border-radius:50%;background:var(--y);border:1.5px solid var(--k);display:flex;align-items:center;justify-content:center}}.ic .ico{{width:15px;height:15px}}
.stp{{font-size:10.5px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;color:var(--mu)}}.gap{{color:var(--mu);font-weight:500;margin-left:4px}}
.bar{{display:block;height:8px;border-radius:4px;background:var(--y);border:1px solid var(--k);margin:4px 0}}
.layout{{display:grid;gap:10px;grid-template-columns:1fr}}@media(min-width:760px){{.layout{{grid-template-columns:minmax(0,1fr) 240px}}}}
.lb{{border:1px solid var(--ln);border-radius:10px;padding:8px 12px;font-size:13px;background:#fff;margin-bottom:8px}}.lb.yy{{background:var(--y2)}}.lb b{{display:block}}
.avbox{{background:#fff;border:1px solid var(--ln);border-radius:14px;padding:8px 24px 12px}}
.avg{{font:700 12px/1 Raleway,sans-serif;letter-spacing:.08em;text-transform:uppercase;color:var(--mu);margin:22px 0 4px}}
.av{{list-style:none;margin:0;padding:0}}.av li{{display:flex;gap:12px;align-items:baseline;padding:9px 0;border-bottom:1px solid var(--ln)}}.av li:last-child{{border-bottom:0}}
.av .n{{flex:none;min-width:22px;padding:2px 5px;border-radius:4px;background:var(--y2);color:var(--k);font:700 11px/1.4 ui-monospace,Menlo,monospace;text-align:center}}
.av p{{margin:0;font-size:14.5px;line-height:1.45;color:var(--k2)}}.av b{{color:var(--k)}}
.vt{{width:100%;border-collapse:collapse;font-size:14.5px;line-height:1.45}}.vt th{{text-align:left;font:700 12px/1 Raleway,sans-serif;letter-spacing:.08em;text-transform:uppercase;color:var(--mu);padding:16px 16px 8px 0}}
.vt td{{vertical-align:top;padding:10px 16px 10px 0;border-top:1px solid var(--ln);color:var(--k)}}.vt td+td{{color:var(--mu);text-decoration:line-through;text-decoration-color:var(--ln)}}
@media(max-width:600px){{.vt thead{{display:none}}.vt td{{display:block;padding:8px 0}}.vt td+td{{border-top:0;padding-top:0}}}}
</style>
</head>
<body>
{SPRITE}
<nav class="top" aria-label="Sections"><b>Public Works Bengaluru · Style guide</b>
<a href="#colour">Colour</a><a href="#type">Type</a><a href="#shape">Space and shape</a><a href="#buttons">Buttons and chips</a><a href="#cards">Cards</a><a href="#timeline">Steps and timeline</a><a href="#layout">Page layout</a><a href="#voice">Voice</a><a href="#avoid">What to avoid</a></nav>
<header class="band"><div class="in"><p class="kick">Design system · 12 Dec 2026</p><h1>Style guide</h1>
<p>How the live site looks: public-expenditure-blr.vercel.app. The rules are written in <code>docs/design/DESIGN.md</code>; this page shows them. Where the site does not follow a rule yet, you will see {NOTYET}. The rule wins.</p></div></header>
<main class="page">

<section id="colour"><div class="sl">01</div><h2>Colour</h2><p class="sd">Yellow is our colour. Text stays black or grey. Links are black with a pink underline. Other colours are for charts and maps only. No new colour without Mridhula's OK.</p>
<div class="grid g4">{SW1}</div>
<h3 class="gt">Charts and maps only</h3><div class="grid g4">{SW2}</div>
<p class="mu" style="margin-top:16px">Link example: <a href="#colour">Report on Sahaaya (1533)</a></p></section>

<section id="type"><div class="sl">02</div><h2>Type</h2><p class="sd">Raleway for text. Elizeth serif for page titles. Body text 16 px. {NOTYET} 15 px today. Make levels with weight, space and grey, not ever-bigger headings. Titles stay within 52 px. {NOTYET} up to 56 px today.</p>
<table class="ty">{type_rows()}</table></section>

<section id="shape"><div class="sl">03</div><h2>Space and shape</h2><p class="sd">Base step 8 px. 16 px side gutter on a phone. Content about 1,180 px wide. Design at 375 px first, then add columns. {NOTYET} the CSS is desktop first today.</p>
<div class="grid g3">
<div class="demo"><div class="box"><div class="k">Box</div><p class="sub">14 px corners, 1 px light grey border, white. {NOTYET} on home and ward pages.</p></div></div>
<div class="demo"><div class="box shadow"><div class="k">Card with shadow</div><p class="sub">Hard offset shadow, 6 px 6 px, black. {NOTYET} Try with light borders on one page first.</p></div></div>
<div class="demo"><div class="note"><p><b>Note box</b></p><p class="sub">Butter background, a slightly darker border, 14 px corners.</p></div></div>
</div></section>

<section id="buttons"><div class="sl">04</div><h2>Buttons and chips</h2><p class="sd">Rounded rectangles, 1.5 px black outline, at least 44 px tall. One filled black button for the main action in a block.</p>
<div class="row"><a class="btn" href="#buttons">{ico('i-download')}Download Excel</a><a class="btn" href="#buttons">{ico('i-share')}Share</a><a class="btn" href="#buttons">★ Rate</a><a class="btn" href="#buttons">{ico('i-camera')}Add a photo</a><a class="btn fill" href="#buttons">{ico('i-flag')}Report an issue</a></div>
<h3 class="gt">Status and category</h3>
<div class="row"><span class="cat"><i></i>Concrete (CC) roads</span><span class="st" style="--c:var(--ok)"><i></i>Completed</span><span class="st" style="--c:var(--part)"><i></i>Completed, repair period running</span><span class="st" style="--c:var(--part)"><i></i>Paid, completion not recorded</span></div>
<h3 class="gt">Document chips</h3>
<div class="row"><a class="chip" href="#buttons">Schedule B</a><a class="chip" href="#buttons">Measurement Book 1</a><a class="chip" href="#buttons">Measurement Book 2</a><a class="chip" href="#buttons">Photo after</a></div></section>

<section id="cards"><div class="sl">05</div><h2>Cards</h2><p class="sd">From the work page. Each fact has a label with an icon, a value, and one plain source line.</p>
<div class="grid">
<div class="box"><div class="f"><div class="k">{ico('i-rupee')}Amount paid</div><p class="v">₹69.9 lakh</p><p class="sub">In 2 bills. From BBMP payment records.</p></div>
<div class="f"><div class="k">{ico('i-tender')}Tender</div><p class="v">Linked</p><p class="sub">BBMP/2022-23/OW/WORK_INDENT56369. The indent number 56369 is printed on the work order. Read by AI; not checked by a person.</p></div>
<div class="f"><div class="k">{ico('i-wrench')}Repair period</div><p class="v">Ended 8 Feb 2025</p><p class="sub">Printed on the Road History sheet.</p></div></div>
<div><div class="note"><p><b>Reviewer's Note:</b> Agreed as <b>4 works for ₹1.10 crore</b> (29 Mar 2023). The work order (2 Nov 2023) lists <b>3 works for ₹73.8 lakh</b>. The CC cameras (₹30 lakh) are not in it, and the papers do not say why.</p><p class="sub">Amounts include 18% GST. From the agreement and the work order, read by AI.</p><p class="q"><b>Do CC cameras still matter to you here?</b> Talk to your ward office, quoting job number 107-23-000012, or seek the missing records through RTI.</p></div>
<p class="mu">Only where a person wrote one.</p>
<div class="box" style="margin-top:14px"><h3 style="margin:0 0 2px;font-size:18px">Something wrong on this page?</h3><p class="sub">Quote job number 107-23-000012.</p><p style="margin:10px 0 8px"><a class="btn fill" href="#cards">{ico('i-flag')}Report an issue</a></p><p class="sub"><a href="#cards">Report on Sahaaya (1533)</a> about the work itself.</p></div></div>
</div>
<h3 class="gt">Where the money came from</h3><div style="max-width:340px"><div class="k">{ico('i-rupee')}Where the money came from</div><p class="sub" style="margin-top:6px">Zonal Public Works – POW Works…</p><p style="margin:4px 0;font-size:14px">The ward's own road budget. Every ward gets a fixed yearly pot.</p><p class="sub">Budget head on the BBMP payment records.</p><p class="mu">Plain. No colour block.</p></div></section>

<section id="timeline"><div class="sl">06</div><h2>Steps and timeline</h2><p class="sd">The timeline is ours. A step is filled only from an event we read. A BBMP upload slot never ticks a step.</p>
<ol class="steps">{''.join(f'<li class="{"f2" if c == "f" else c}"><span class="dot">{n}</span><b>{nm}</b><span class="d">{d}</span></li>' for c, n, nm, d in STEPS)}</ol>
<p class="mu" style="margin:12px 0 24px">Yellow = in our timeline · solid outline = paper filed, not verified · dashed = no paper filed.</p>
<ol class="tl">
<li class="ev"><span class="ic">{ico('i-calc')}</span><span class="stp">Budget</span><b>21 Oct 2022</b><span>Estimate sanctioned <b>₹1.10 crore</b></span><span class="sub">Source: <a href="#timeline">Agreement</a></span><span class="sub">Read by AI from a document; not checked by a rule; not checked by a person.</span></li>
<li class="ev"><span class="ic">{ico('i-order')}</span><span class="stp">Work order</span><b>2 Nov 2023 <span class="gap">7 months after the step before</span></b><span>Notice to proceed <b>₹73.8 lakh</b></span><span class="sub">Source: <a href="#timeline">Work order</a></span></li>
<li class="ev"><span class="ic">{ico('i-rupee')}</span><span class="stp">Payment</span><b>6 Jun 2026 <span class="gap">2 years 7 months after the step before</span></b><span>Bill paid <b>₹45.5 lakh</b></span><span class="bar" style="width:100%"></span><span class="sub">Taken from an official table; checked by a rule; not checked by a person.</span></li>
<li class="ev"><span class="ic">{ico('i-rupee')}</span><span class="stp">Payment</span><b>1 Sep 2026 <span class="gap">3 months after the step before</span></b><span>Bill paid <b>₹24.4 lakh</b></span><span class="bar" style="width:54%"></span></li>
</ol></section>

<section id="layout"><div class="sl">07</div><h2>Page layout: work page</h2><p class="sd">Two columns on desktop. One column on a phone, in this order: description, buttons, note, money, facts, steps and timeline, documents, report. The right column does not stick while scrolling.</p>
<div class="layout"><div><div class="lb"><b>Official work description</b>No border. Bullets for a package's works.</div><div class="lb"><b>Buttons</b>Download Excel · Share · Rate · Add a photo</div><div class="lb yy"><b>Reviewer's Note</b>Only where a person wrote one.</div><div class="lb"><b>How long it took</b>8 step circles, then our timeline with icons.</div><div class="lb"><b>BBMP source documents</b>Folded, grouped by kind, "not verified".</div><div class="lb"><b>Something wrong on this page?</b>Black "Report an issue" button.</div></div>
<div><div class="lb"><b>Where the money came from</b>Plain.</div><div class="lb"><b>Facts card</b>Amount paid, contractor, tender, who asked for it, completion, repair period.</div></div></div></section>

<section id="voice"><div class="sl">08</div><h2>Voice</h2><p class="sd">Plain, official, 8th-grade level. State the fact and stop. Never imply waste the record does not show. New wording needs Mridhula's OK.</p>
<div class="avbox"><table class="vt"><thead><tr><th>Write this</th><th>Not this</th></tr></thead><tbody>
<tr><td>The defect liability period ended on 3 Mar 2020. Upkeep of this stretch has been the city's since then.</td><td>Repairs after that date are paid for again by the city.</td></tr>
<tr><td>The CC cameras (₹30 lakh) are not in it, and the papers do not say why.</td><td>The cameras quietly vanished from the contract.</td></tr>
<tr><td>We could not link this work to a tender. That does not show a tender was skipped.</td><td>No tender: this work skipped the process.</td></tr>
</tbody></table></div></section>

<section id="avoid"><div class="sl">09</div><h2>What to avoid</h2><p class="sd">Run this before a page goes live.</p>{avoid()}</section>
</main>
</body>
</html>
'''

(HERE / 'styleguide.html').write_text(HTML, encoding='utf8')
print('wrote', HERE / 'styleguide.html', len(HTML), 'bytes')
