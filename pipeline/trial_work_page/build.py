"""Trial work page for one job (107-23-000012), as Mridhula asked on 12 Dec 2026.
Reads the site's own data; writes web/trial/107-23-000012.html."""
import json, re, sys, html, datetime as dt
sys.path.insert(0, "/Users/mridhula/Desktop/1-aug-ped/public-expenditure")
from ped.privacy import private_doc

ROOT = "/Users/mridhula/Desktop/1-aug-ped/public-expenditure"
J = "107-23-000012"
w = json.load(open(f"{ROOT}/web/work/{J}.json"))
s = json.load(open(f"{ROOT}/data/site/work/{J}.json"))
e = html.escape

def d(x):  # 2024-02-09 -> 9 Feb 2024
    t = dt.date.fromisoformat(x); return f"{t.day} {t.strftime('%b %Y')}"
def lakh(r): return f"₹{r/1e5:.1f} lakh"

# --- official description, one bullet per work (split after each "(Rs.xx Lakhs)")
parts = [p.strip() for p in re.split(r"(?<=Lakhs\))\s+", w["official"]) if p.strip()]

# --- sanctioned amount, from the Road History read
import csv
wo = next(r for r in csv.DictReader(open("/Users/mridhula/Desktop/1-aug-ped/out/exports/work_orders_1000.csv")) if r["job_number"] == J)
sanctioned = int(float(wo["rh_sanctioned_rs"]))
paid, nbills = s["paid_rs"], s["bills"]

# --- our timeline
url_of = {x[0]: x[2] for x in w["docs"]}
ev = []
for x in s["events"]:
    src = x["source"]; r = x["review"]
    if x["type"] in ("dlp_from", "dlp_to"):
        step, link = "Repairs", url_of.get("WB-RH")
    elif x["type"] == "bill":
        step, link = "Payment", None
    else:
        step, link = x["type"], None
    who = ("Read by AI from the document" if r["ai_extracted"] else "From the payment record") + \
          ("; checked by a rule" if r["auto_checked"] else "; not checked by a rule") + \
          ("; checked by a person" if r["human_reviewed"] else "; not checked by a person")
    label = x["label"].replace("Bill paid (bill)", "Bill paid").replace("Bill paid (Running)", "Bill paid (running bill)")
    ev.append(dict(date=x["date"], step=step, label=label, value=x.get("value"), doc=src["document"], link=link, who=who))
# Read by hand (AI, from the scanned images) on 12 Dec 2026: the agreement and the work order.
AI = "Read by AI from the document; not checked by a rule; not checked by a person"
AG, WOL = url_of.get("WO-6"), url_of.get("WO-7")
KPPP = "https://tendersir.bengawalk.com/tender/eproc-bbmp-2022-23-ow-work-indent56369-18f94381fb83"
ev += [
  dict(date="2022-10-21", step="Budget", label="Estimate sanctioned (AS/170 to 173/22-23)", value=11000000, doc="Agreement", link=AG, who=AI),
  dict(date="2023-01-30", step="Tender", label="Tender notice issued (EE/MDP/E-PMT/16/2022-23)", value=None, doc="Agreement", link=AG, who=AI),
  dict(date="2023-02-11", step="Tender", label="Tender published on the state portal (BBMP/2022-23/OW/WORK_INDENT56369)", value=None,
       doc="State tender portal record. Linked by the indent number 56369 printed on the work order", link=KPPP, who="From the tender portal record; the link is printed on the work order, read by AI"),
  dict(date="2023-03-29", step="Work order", label="Agreement signed: 4 works, to finish in 6 months. Price with 18% GST", value=10957927, doc="Agreement", link=AG, who=AI),
  dict(date="2023-11-02", step="Work order", label="Notice to proceed: 3 works (CC cameras not listed), to finish in 9 months. Price with 18% GST", value=7382736, doc="Work order", link=WOL, who=AI),
]
ev.sort(key=lambda x: x["date"])

STEPS = ["Need", "Design", "Budget", "Tender", "Work order", "Execution", "Payment", "Repairs"]
have = {}
for x in ev: have.setdefault(x["step"], []).append(x)
def step_note(nm):
    xs = have.get(nm)
    if not xs: return ""
    if nm == "Repairs":
        a, b = [x["date"] for x in xs][0], [x["date"] for x in xs][-1]
        days = (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days + 1
        return f"{d(a)} – {d(b)}<br>{days} days"
    if nm == "Payment":
        return f"{d(xs[0]['date'])} – {d(xs[-1]['date'])}<br>{len(xs)} bills · {lakh(sum(x['value'] for x in xs))}"
    return d(xs[0]["date"]) if len(xs) == 1 else f"{d(xs[0]['date'])} –<br>{d(xs[-1]['date'])}"
n_have = sum(1 for nm in STEPS if nm in have)
# Which steps BBMP filed a paper for, by its upload slot (not verified). Same slots as the live strip.
FILED = {"Need": ["WO-8"], "Design": ["WO-8", "WO-1", "WO-3"], "Budget": ["WO-2"], "Tender": ["WO-9"],
         "Work order": ["WO-7", "WO-6", "WO-4"], "Execution": ["WB-MB", "WB-QC", "WB-RH", "WB-photo1", "WB-photo2", "WB-photo3"],
         "Payment": ["WB-Bill"], "Repairs": ["WO-6"]}
slots = {x[0] for x in w["docs"]}
filed = {nm for nm, sl in FILED.items() if slots & set(sl)} | set(have)
n_filed = len(filed)

# --- BBMP papers, not verified: everything listed except the one we read (Road History)
ORDER = ["WO-8", "WO-1", "WO-3", "WO-2", "WO-9", "WO-6", "WO-4", "WO-5", "WO-7", "WO-10", "WO-JC",
         "WB-MB", "WB-QC", "WB-IR", "WB-photo1", "WB-photo2", "WB-photo3", "WB-Ot", "WB-Bill", "WB-GSTInv", "Pmc", "BA-L4L4"]
READ = {"WB-RH", "WO-6", "WO-7"}   # papers we have read; they sit in the timeline
docs = [x for x in w["docs"] if x[0] not in READ and not private_doc(x[2].rsplit("/", 1)[-1])]
docs.sort(key=lambda x: ORDER.index(x[0]) if x[0] in ORDER else 99)
dropped = len([x for x in w["docs"] if x[0] not in READ]) - len(docs)

# ------------------------------------------------------------------ page
steps_html = "".join(
    f'<li class="{"y" if nm in have else "f" if nm in filed else "n"}"><span class="dot">{i+1}</span><b>{nm}</b>'
    f'<span class="sn">{step_note(nm) or ("Paper filed, not verified" if nm in filed else "No paper filed")}</span></li>' for i, nm in enumerate(STEPS))
def gap(a, b):
    """Plain time between two ISO dates: '9 days', '4 months', '1 year 2 months'."""
    n = (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days
    if n < 60: return f"{n} day{'s' if n != 1 else ''}"
    m = round(n / 30.44)
    if m < 12: return f"{m} month{'s' if m != 1 else ''}"
    y, mm = divmod(m, 12)
    return f"{y} year{'s' if y != 1 else ''}" + (f" {mm} month{'s' if mm != 1 else ''}" if mm else "")
top_bill = max((x["value"] or 0) for x in ev if x["step"] == "Payment")
def src_html(x):
    return f'<a href="{e(x["link"])}" target="_blank" rel="noopener">{e(x["doc"])}</a>' if x["link"] else e(x["doc"])
tl_parts = []
for i, x in enumerate(ev):
    since = f'<span class="gap">{gap(ev[i-1]["date"], x["date"])} after the step before</span>' if i else ""
    bar = (f'<div class="bar"><i style="width:{100 * x["value"] / top_bill:.0f}%"></i></div>'
           if x["step"] == "Payment" and x["value"] else "")
    tl_parts.append(
        f'<li><span class="tag">{e(x["step"])}</span><div class="dt">{d(x["date"])} {since}</div>'
        f'<div class="ev">{e(x["label"])}{" <b>" + lakh(x["value"]) + "</b>" if x["value"] else ""}</div>{bar}'
        f'<div class="src">Source: {src_html(x)}</div><div class="who">{e(x["who"])}</div></li>')
tl_html = "".join(tl_parts)

# --- fact cards (wording reused from the older site where it fits)
bh = s["budget_heads"][0] if s.get("budget_heads") else None
cards = [
    ("Amount paid", lakh(paid), f"In {nbills} bills. From BBMP payment records."),
    ("Contractor", s["contractor"], "From BBMP payment records."),
    ("Tender", "Linked", "BBMP/2022-23/OW/WORK_INDENT56369. The indent number 56369 is printed on the work order. Read by AI; not checked by a person."),
    ("Who asked for it", "Not known", "We have not read a sanction order for this work."),
    ("Completion", "Not recorded", "We found no completion certificate date. Bills alone do not show whether the work was completed."),
    ("Repair period", f"Ended {d(s['dlp_to'])}" if s.get("dlp_to") else "Not known",
     "Printed on the Road History sheet. We have no completion record for this work, so we cannot confirm when the period started."),
]
cards_html = "".join(f'<div class="card"><div class="ck">{e(k)}</div><div class="cv">{e(v)}</div><p>{e(n)}</p></div>' for k, v, n in cards)
money_html = (f'<section class="money"><h2>Where the money came from</h2><p class="bh">{e(bh["official"])}</p><p>{e(bh["plain"])}</p>'
              f'<p class="src">Budget head on the BBMP payment records.</p></section>') if bh else ""

# --- Excel: this work's timeline, with sources and review status
import openpyxl
from openpyxl.styles import Font
wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Timeline"
ws.append(["Job", "Date", "Step", "Event", "Amount (Rs)", "Source", "Link", "How we know"])
for c in ws[1]: c.font = Font(bold=True)
for x in ev:
    ws.append([J, x["date"], x["step"], x["label"], x["value"], x["doc"], x["link"], x["who"]])
for col, wdt in zip("ABCDEFGH", (15, 12, 12, 60, 14, 40, 40, 60)): ws.column_dimensions[col].width = wdt
ws2 = wb.create_sheet("BBMP documents, not verified")
ws2.append(["BBMP's label", "Link"]); [setattr(c, "font", Font(bold=True)) for c in ws2[1]]
for _, lbl, u in docs: ws2.append([lbl, u])
ws2.column_dimensions["A"].width = 30; ws2.column_dimensions["B"].width = 100
XLSX = f"{J}-timeline.xlsx"
docs_html = "".join(f'<li><span>{e(lbl)}</span><a href="{e(u)}" target="_blank" rel="noopener">Open</a></li>' for _, lbl, u in docs)

page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex">
<title>Trial · {J} · Public Works Bengaluru</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Raleway:wght@400;500;600;700&display=swap">
<style>
:root{{--yellow:#FEDA0A;--ink:#0B0F14;--line:rgba(11,15,20,.18);--muted:#4A4C45;--butter:#FFF7C7}}
*{{box-sizing:border-box}} body{{margin:0;font:15px/1.5 Raleway,Arial,sans-serif;color:var(--ink);background:#fff}}
.wrap{{max-width:860px;margin:0 auto;padding:0 20px}}
.band{{background:var(--yellow);padding:28px 0 30px}}
.kick{{font-size:12px;font-weight:700;letter-spacing:.12em;text-transform:uppercase}}
h1{{font:400 clamp(32px,4.4vw,52px)/1.05 Georgia,serif;letter-spacing:-.02em;margin:10px 0 14px}}
.chip{{display:inline-block;font-size:12px;border:1px solid var(--line);background:#fff;padding:2px 10px;border-radius:99px}}
section{{border:1px solid var(--line);padding:18px 20px;margin:18px 0}}
h2{{font-size:19px;margin:0 0 12px}}
.desc li{{margin:6px 0}}
.note{{background:var(--butter)}} .note p{{margin:0;font-size:16px}} .note .src{{margin-top:6px}}
.steps{{list-style:none;padding:0;margin:8px 0 0;display:grid;grid-template-columns:repeat(8,1fr);position:relative}}
.steps:before{{content:"";position:absolute;left:6%;right:6%;top:21px;border-top:2px dashed var(--line)}}
.steps li{{position:relative;text-align:center;padding:0 2px}}
.dot{{display:inline-flex;align-items:center;justify-content:center;width:42px;height:42px;border-radius:50%;border:2px dashed #9a9a92;background:#fff;color:#9a9a92;font-weight:700}}
.steps li.y .dot{{border:2px solid var(--ink);background:var(--yellow);color:var(--ink)}}
.steps b{{display:block;font-size:13px;margin-top:6px}} .steps li.n b{{color:#8a8a82}}
.sn{{display:block;font-size:11.5px;color:var(--muted);line-height:1.35;margin-top:2px}} .steps li.n .sn{{color:#a5a59c}}
.steps li.f .dot{{border:2px solid var(--ink);color:var(--ink)}} .steps li.f b{{color:var(--ink)}} .steps li.f .sn{{color:var(--muted)}}
.sum{{margin:-4px 0 10px}} .key{{font-size:12px;color:var(--muted);margin:14px 0 0}} .k{{display:inline-block;width:12px;height:12px;border-radius:50%;vertical-align:-2px;margin:0 4px 0 12px}} .k.y{{background:var(--yellow);border:2px solid var(--ink)}} .k.f{{border:2px solid var(--ink)}} .k.n{{border:2px dashed #9a9a92}}
.count{{float:right;font-size:13px;color:var(--muted)}}
.tl{{list-style:none;margin:22px 0 0;padding:0 0 0 22px;border-left:2px solid var(--ink)}}
.tl li{{position:relative;margin:0 0 18px}} .tl li:before{{content:"";position:absolute;left:-30px;top:4px;width:12px;height:12px;border-radius:50%;background:var(--yellow);border:2px solid var(--ink)}}
.tag{{font-size:11px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}}
.dt{{font-weight:700;font-size:13px}} .ev{{font-size:16px}} .src{{font-size:13px}} .who{{font-size:12px;color:var(--muted)}}
a{{color:var(--ink)}}
.docs ul{{list-style:none;padding:0;margin:0}} .docs li{{display:flex;justify-content:space-between;border-top:1px solid var(--line);padding:8px 0}}
.docs .lead{{color:var(--muted);font-size:13px;margin:-6px 0 10px}}
.trial{{background:#0B0F14;color:#fff;font-size:12px;padding:6px 0}}
.gap{{font-weight:400;color:var(--muted);font-size:12px;margin-left:6px}}
.bar{{height:8px;background:#F3F2EC;margin:4px 0 2px;max-width:420px}} .bar i{{display:block;height:100%;background:var(--yellow);border:1px solid var(--ink)}}
.actions{{display:flex;flex-wrap:wrap;gap:8px;margin:18px 0 0}}
.btn{{display:inline-flex;align-items:center;gap:6px;font:600 14px Raleway,Arial,sans-serif;border:1px solid var(--ink);background:#fff;color:var(--ink);padding:8px 14px;text-decoration:none;cursor:pointer}}
.btn[disabled]{{opacity:.55;cursor:default}} .soon{{font-size:10px;font-weight:700;background:var(--ink);color:#fff;padding:1px 5px;letter-spacing:.06em}}
.say{{font-size:13px;margin:8px 0 0;min-height:1em}}
.cards{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:18px 0}}
.card{{border:1px solid var(--line);padding:14px 16px}} .ck{{font-size:11px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}}
.cv{{font-size:20px;font-weight:700;margin:4px 0}} .card p{{margin:0;font-size:13px;color:var(--muted)}}
.money .bh{{font-size:13px;color:var(--muted);margin:0 0 6px}} .money p{{margin:0 0 6px}}
.foot{{font-size:13px;margin:24px 0 40px;display:flex;flex-wrap:wrap;gap:16px}}
@media (max-width:640px){{.steps{{grid-template-columns:1fr;text-align:left}}.steps:before{{display:none}}.steps li{{display:grid;grid-template-columns:52px 1fr;text-align:left;margin-bottom:8px}}.steps li .dot{{grid-row:span 2}}.steps b{{margin-top:0}}.count{{float:none;display:block}}.cards{{grid-template-columns:1fr}}}}
</style></head><body>
<div class="trial"><div class="wrap">Trial layout for one work. Not linked from the site.</div></div>
<div class="band"><div class="wrap">
<div class="kick">Job {J} · {e(s["contractor"])}</div>
<h1>{e(w["title"])}</h1>
<span class="chip">Paid, completion not recorded</span>
<div class="actions">
<a class="btn" href="{XLSX}" download>Download Excel</a>
<button class="btn" type="button" id="sh">Share</button>
<button class="btn" type="button" disabled>Rate <span class="soon">COMING SOON</span></button>
<a class="btn" href="https://tally.so/r/zEMJNg?job={J}&amp;page=https%3A%2F%2Fpublic-expenditure-blr.vercel.app%2Ftrial%2F{J}.html" target="_blank" rel="noopener">Add a photo</a>
</div>
<p class="say" id="say" role="status"></p>
</div></div>
<main class="wrap">
<section class="desc"><h2>Official work description</h2><ul>{"".join(f"<li>{e(p)}</li>" for p in parts)}</ul></section>
<section class="note"><p>This job was agreed as <b>4 works for ₹1.10 crore</b> on 29 Mar 2023. The later work order, of 2 Nov 2023, lists <b>3 of them for ₹73.8 lakh</b>. <b>{lakh(paid)}</b> has been paid so far, in {nbills} bills.</p>
<div class="src">Amounts include 18% GST. From the agreement and the work order, read by AI. Paid amount from BBMP payment records, gross, to 31 Oct 2026.</div></section>
<div class="cards">{cards_html}</div>
{money_html}
<section><h2>How long it took </h2>
<p class="sum">BBMP filed papers for <b>{n_filed} of 8</b> steps. <b>{n_have}</b> are in our timeline. The other {n_filed - n_have} are filed but not verified.</p>
<ol class="steps">{steps_html}</ol>
<p class="key"><span class="k y"></span>In our timeline <span class="k f"></span>Paper filed, not verified <span class="k n"></span>No paper filed</p>
<ol class="tl">{tl_html}</ol></section>
<section class="docs"><h2>BBMP documents found, not verified</h2>
<p class="lead">Listed with the bills on BBMP's server, under the names BBMP gave them. We have not checked what each file holds.</p>
<ul>{docs_html}</ul></section>
<div class="foot"><a href="https://support.bbmpgov.in/ehelpline/CitizensCreateTickets.aspx" target="_blank" rel="noopener">Report on Sahaaya (1533)</a>
<span>Something wrong on this page? <a href="https://tally.so/r/NqDG10?page=https%3A%2F%2Fpublic-expenditure-blr.vercel.app%2Ftrial%2F{J}.html" target="_blank" rel="noopener">Report an issue</a>. Quote job number {J}.</span></div>
</main>
<script>
document.getElementById('sh').onclick = async () => {{
  const say = document.getElementById('say'), url = location.href, title = document.title;
  try {{ if (navigator.share) {{ await navigator.share({{ title, url }}); return; }}
        await navigator.clipboard.writeText(url); say.textContent = 'Link copied.'; }}
  catch (err) {{ if (err && err.name !== 'AbortError') say.textContent = 'Could not share. Copy the address from the address bar.'; }}
}};
</script></body></html>"""
out = f"{ROOT}/web/trial/{J}.html"
import os; os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, "w").write(page)
wb.save(os.path.join(os.path.dirname(out), XLSX))
print("wrote", out, "| works", len(parts), "| events", len(ev), "| steps", n_have, "| docs", len(docs), "| private dropped", dropped, "| sanctioned", sanctioned, "| paid", paid)
