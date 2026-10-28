"""Figures for Road Histories Insights v2: ten story questions, one set of rules.

    python3 ped-map/insights/build_insights_v2.py      (run from the folder above ped-map/)

Writes insights/data/facts_v2.csv (key, value) and breakdowns_v2.csv (one row per bar).

RULES (one set for the whole page; v1 mixed two)
* Tenders: data/tenders_2026-10-19.parquet (tendersir mirror of KPPP + eproc,
  19 Oct 2026). Issuer BBMP, the 5 city corporations or GBA/GBDA. One row per
  tender: re-calls (/CALL-2 ...) fold into one, the latest call's status counts.
  Year = financial year of publication, FY 2023-24 to 2025-26.
  Road = WORKS tagged Road or Footpath, not also Building, School, Toilet,
  Park or Health. Rupees = tender value, else estimated value. Never award value:
  the file has none.
* Payments: data/payments_live.parquet, paid bills to 31 Jul 2026.
  Road jobs = out/wo_register/road_jobs.csv (job codes FY 2022-23 to 2025-26,
  road words in the description). Rupees = gross paid.
* Delivery: ped-map/data/roads.json (Road History, FY 2022-23 to 2025-26 jobs)
  and ped-map/data/contracts.json (completion certificates).
"""
import json, re
from pathlib import Path
import numpy as np, pandas as pd

S = Path(__file__).resolve().parent
F, B = {}, []
def add(chart, label, ord, **k): B.append(dict(chart=chart, label=label, ord=ord, **k))
cr = lambda v: int(round(v / 1e7))
FYS = ["2023-24", "2024-25", "2025-26"]

# ---------------------------------------------------------------- tenders
t = pd.read_parquet("data/tenders_2026-10-19.parquet")
t = t[t.department.str.contains(r"Bruhat Bengaluru Mahanagara Palike|City Corporation|Greater Bengaluru", na=False)]
t["base"] = t.tenderNumber.str.replace(r"\s*/\s*CALL-\d+\s*$", "", regex=True, flags=re.I).str.strip()
t["pub"] = pd.to_datetime(t.publishedDate, errors="coerce", utc=True).dt.tz_convert("Asia/Kolkata")
calls = t.groupby("base").size()
t = t.sort_values("pub").groupby("base").tail(1).copy()
t["calls"] = t.base.map(calls)
y = np.where(t.pub.dt.month >= 4, t.pub.dt.year, t.pub.dt.year - 1)
t["fy"] = [f"{a}-{str(a + 1)[2:]}" if a == a else None for a in y]
t = t[t.fy.isin(FYS)]
tp = t.topicsJson.apply(lambda s: set(json.loads(s)) if isinstance(s, str) and s else set())
t["road"] = (t.category == "WORKS") & tp.apply(lambda s: bool(s & {"Road", "Footpath"})) \
    & ~tp.apply(lambda s: bool(s & {"Building", "School & Education", "Toilet", "Park & Garden", "Health & Medical"}))
t["rs"] = t.value.fillna(t.estimatedValue)
r = t[t.road]
F["tenders_all"] = len(t); F["tenders_all_cr"] = cr(t.rs.sum())
F["tenders_road"] = len(r); F["tenders_road_cr"] = cr(r.rs.sum())
F["tenders_road_pct"] = round(len(r) / len(t) * 100); F["tenders_road_cr_pct"] = round(r.rs.sum() / t.rs.sum() * 100)
for i, fy in enumerate(FYS):
    g = t[t.fy == fy]
    add("tender_fy", fy, i, road=int(g.road.sum()), other=int((~g.road).sum()),
        road_cr=cr(g[g.road].rs.sum()), other_cr=cr(g[~g.road].rs.sum()))
# Q5 competition, as far as the file can say
F["road_multi_call_pct"] = round((r.calls > 1).mean() * 100)
STATUS = {"AWARDED": "Awarded", "EVALUATION_COMPLETED": "Evaluation completed",
          "UNDER_EVALUATION": "Under evaluation", "RECALLED": "Recalled",
          "NO_BIDS_RECEIVED": "No bids received", "RETENDERED": "Retendered",
          "EVALUATION_SUSPENDED": "Evaluation suspended", "PUBLISHED": "Open for bids"}
for i, (s, n) in enumerate(r.status.value_counts().items()):
    add("tender_status", STATUS.get(s, s.title()), i, count=int(n), share_pct=round(n / len(r) * 100, 1),
        flag=int(s in ("RECALLED", "NO_BIDS_RECEIVED", "RETENDERED", "EVALUATION_SUSPENDED")))
F["road_no_award_pct"] = round(r.status.isin(["RECALLED", "NO_BIDS_RECEIVED", "RETENDERED", "EVALUATION_SUSPENDED"]).mean() * 100)
F["road_winner_named_pct"] = round((r.numBidders > 0).mean() * 100)

# ---------------------------------------------------------------- payments
P = pd.read_parquet("data/payments_live.parquet").drop_duplicates("id")
road = set(pd.read_csv("out/wo_register/road_jobs.csv").job)
b = P[P.job_number.isin(road)].copy()
F["road_jobs"] = b.job_number.nunique(); F["road_paid_cr"] = cr(b.gross_amount.sum())
# Q2 money source
bh = b.groupby("budget_head").agg(jobs=("job_number", "nunique"), rs=("gross_amount", "sum")).sort_values("rs", ascending=False)
F["budget_heads"] = len(bh)
for i, (h, row) in enumerate(bh.head(6).iterrows()):
    add("budget_head", re.sub(r"\s+", " ", str(h)).strip()[:60], i, jobs=int(row.jobs), amount_cr=cr(row.rs),
        money_pct=round(row.rs / bh.rs.sum() * 100, 1))
rest = bh.iloc[6:]
add("budget_head", f"Other {len(rest)} heads", 6, jobs=int(rest.jobs.sum()), amount_cr=cr(rest.rs.sum()),
    money_pct=round(rest.rs.sum() / bh.rs.sum() * 100, 1))
F["top6_heads_pct"] = round(bh.rs.head(6).sum() / bh.rs.sum() * 100)
fs = b.groupby("category").gross_amount.sum().sort_values(ascending=False)
for i, (c, v) in enumerate(fs.head(7).items()):
    add("fund_source", re.sub(r"\s+", " ", str(c)).strip(), i, amount_cr=cr(v), money_pct=round(v / fs.sum() * 100, 1))
add("fund_source", f"Other {len(fs) - 7} categories", 7, amount_cr=cr(fs.iloc[7:].sum()),
    money_pct=round(fs.iloc[7:].sum() / fs.sum() * 100, 1))
# Q3 kinds of work
jd = b.groupby("job_number").agg(desc=("work_description", "first"), rs=("gross_amount", "sum"))
jd["desc"] = jd.desc.fillna("")
KIND = [("Asphalting and resurfacing", r"asphalt|resurfac|bituminous|re-?carpet|tarring"),
        ("Drains", r"drain|swd|culvert|vent|slab"),
        ("Footpaths and kerbs", r"footpath|foot path|pedestrian|kerb|curb"),
        ("Comprehensive development", r"comprehensive"),
        ("Restoring dug-up roads", r"restor|dug|trench|bwssb|bescom|ofc"),
        ("Potholes and patches", r"pothole|patch"),
        ("Concrete (CC) roads", r"\bcc\b|c\.c|cement concrete"),
        ("Widening and new roads", r"widen|new road|formation of road|missing link"),
        ("White-topping", r"white.?topping"),
        ("Maintenance", r"maintenance")]
for i, (lab, rx) in enumerate(KIND):
    m = jd.desc.str.contains(rx, case=False, regex=True)
    add("work_kind", lab, i, jobs=int(m.sum()), jobs_pct=round(m.mean() * 100, 1),
        money_pct=round(jd.rs[m].sum() / jd.rs.sum() * 100, 1))
F["kind_widen_new_jobs"] = int(jd.desc.str.contains(KIND[7][1], case=False).sum())
F["kind_maint_pct"] = round(jd.desc.str.contains("maintenance|pothole|patch|restor", case=False).mean() * 100)
# Q4 contractors
c = b.groupby("contractor_name").agg(jobs=("job_number", "nunique"), rs=("gross_amount", "sum")).sort_values("rs", ascending=False)
sh = c.rs / c.rs.sum() * 100
F["contractors"] = len(c); F["top5_pct"] = round(sh.head(5).sum()); F["top10_pct"] = round(sh.head(10).sum())
F["top50_pct"] = round(sh.head(50).sum()); F["one_job_contractors"] = int((c.jobs == 1).sum())
for i, (n, row) in enumerate(c.head(10).iterrows()):
    add("top_contractor", re.sub(r"\s+", " ", re.sub(r"^\d+\s+", "", str(n))).strip().title(), i,
        jobs=int(row.jobs), amount_cr=cr(row.rs), money_pct=round(sh[n], 1))
# Q6 typical job
js = jd.rs
F["median_job_lakh"] = round(js.median() / 1e5)
F["p90_job_cr"] = round(js.quantile(.9) / 1e7, 1)
lab = ["Under ₹25 lakh", "₹25 lakh – 1 cr", "₹1 – 10 cr", "₹10 cr and above"]
cut = pd.cut(js, [0, 25e5, 1e7, 1e8, 1e13], labels=lab)
for i, l in enumerate(lab):
    m = cut == l
    add("job_size", l, i, jobs=int(m.sum()), amount_cr=cr(js[m].sum()),
        jobs_pct=round(m.mean() * 100, 1), money_pct=round(js[m].sum() / js.sum() * 100, 1))
F["big_jobs_pct"] = round((js >= 1e8).mean() * 100); F["big_money_pct"] = round(js[js >= 1e8].sum() / js.sum() * 100)
# Q9 payment wait: bill (SBR) to payment (RTGS)
for col in ("sbr_date", "rtgs_date"):
    b[col] = pd.to_datetime(b[col], errors="coerce").where(lambda s: s > "2010-01-01")
b["lag"] = (b.rtgs_date - b.sbr_date).dt.days
L = b[b.lag >= 0]
F["bills"] = len(L); F["median_wait_days"] = int(L.lag.median())
F["wait_over_6m_pct"] = round((L.lag > 180).mean() * 100); F["wait_over_1y_pct"] = round((L.lag > 365).mean() * 100)
F["paid_after_1y_cr"] = cr(L.loc[L.lag > 365, "gross_amount"].sum())
for i, (lo, hi, l) in enumerate([(0, 90, "Under 3 months"), (90, 180, "3–6 months"), (180, 365, "6–12 months"),
                                 (365, 730, "1–2 years"), (730, 99999, "Over 2 years")]):
    m = (L.lag >= lo) & (L.lag < hi)
    add("wait_dist", l, i, count=int(m.sum()), share_pct=round(m.mean() * 100, 1))
F["deduction_pct"] = round(b.deduction_amount.sum() / b.gross_amount.sum() * 100, 1)

# ---------------------------------------------------------------- delivery
R = json.load(open("ped-map/data/roads.json"))["roads"]
W = pd.DataFrame({w["job_number"]: w for rd in R for w in rd["works"]}.values()).set_index("job_number")
for k in ("dlp_from", "dlp_to", "work_order_date"):
    W[k] = pd.to_datetime(W[k], errors="coerce")
F["map_works"] = len(W); F["map_roads"] = len(R)
seg = pd.DataFrame([(w["job_number"], sg.get("n"), sg.get("len") or 0) for rd in R for w in rd["works"]
                    for sg in w.get("segments_here", [])], columns=["job", "n", "len"]).drop_duplicates(["job", "n"])
F["km_total"] = round(seg.len.sum() / 1000)
# Q7 time: work order to start of defect liability (= completion)
d = (W.dlp_from - W.work_order_date).dt.days
d = d[d >= 0]
F["time_works"] = len(d); F["median_build_days"] = int(d.median())
F["build_over_6m_pct"] = round((d > 180).mean() * 100); F["build_over_1y_pct"] = round((d > 365).mean() * 100)
F["eot_pct"] = round((W.extension_days.fillna(0) > 0).mean() * 100)
for i, (lo, hi, l) in enumerate([(0, 30, "Under 1 month"), (30, 90, "1–3 months"), (90, 180, "3–6 months"),
                                 (180, 365, "6–12 months"), (365, 99999, "Over 1 year")]):
    m = (d >= lo) & (d < hi)
    add("build_time", l, i, count=int(m.sum()), share_pct=round(m.mean() * 100, 1))
# Q10 first payment against the defect liability period
g = P.assign(rtgs_date=pd.to_datetime(P.rtgs_date, errors="coerce")).groupby("job_number").rtgs_date.min()
D = W[W.dlp_to.notna()].join(g.rename("first"), how="inner")
F["dlp_works"] = len(D); F["dlp_first_after_pct"] = round((D["first"] > D.dlp_to).mean() * 100)
for i, (l, m) in enumerate([("Before the work was finished", D["first"] <= D.dlp_from),
                            ("During the defect liability period", (D["first"] > D.dlp_from) & (D["first"] <= D.dlp_to)),
                            ("After the defect liability period ended", D["first"] > D.dlp_to)]):
    add("dlp_first_pay", l, i, count=int(m.sum()), share_pct=round(m.mean() * 100, 1))
# Q8 final cost against sanction, completion certificates of FY 2022-26 jobs
C = json.load(open("ped-map/data/contracts.json"))["contracts"]
cc = pd.DataFrame([{"job": k, **(v.get("completion") or {}), "sanctioned": v.get("sanctioned")} for k, v in C.items()])
cc = cc[cc.job.str.contains(r"-(?:23|24|25|26)-\d+$")]
ok = cc[(cc.verdict != "rejected") & cc.final_cost.notna() & cc.sanctioned.notna()].copy()
ok["ratio"] = ok.final_cost / ok.sanctioned
F["cert_jobs"] = len(ok); F["median_final_pct"] = round(ok.ratio.median() * 100)
F["over_pct"] = round((ok.ratio > 1).mean() * 100); F["over5_pct"] = round((ok.ratio > 1.05).mean() * 100, 1)
for i, (l, m) in enumerate([("Under 80%", ok.ratio < .8), ("80–90%", (ok.ratio >= .8) & (ok.ratio < .9)),
                            ("90–100%", (ok.ratio >= .9) & (ok.ratio <= 1)), ("100–105%", (ok.ratio > 1) & (ok.ratio <= 1.05)),
                            ("Over 105%", ok.ratio > 1.05)]):
    add("final_vs_sanction", l, i, count=int(m.sum()), share_pct=round(m.mean() * 100, 1), flag=int(i >= 3))

# ---------------------------------------------------------------- coverage: what the data reaches, per job year
wo = json.load(open("ped-map/data/work_orders.json"))["jobs"]
code = lambda j: {"23": "2022-23", "24": "2023-24", "25": "2024-25", "26": "2025-26"}.get(j.split("-")[1])
mapped = {gg["job"] for rd in R for gg in rd["geometry"]}
ww = json.load(open("ped-map/data/ward_works.json"))
ward = {x["job_number"] for w in ww["wards"] for x in w["works"]}
for i, fy in enumerate(["2022-23", "2023-24", "2024-25", "2025-26"]):
    J = {j for j in road if code(j) == fy}
    add("coverage", fy, i, road_jobs=len(J), paid_cr=cr(b[b.job_number.isin(J)].gross_amount.sum()),
        work_order=len({j for j in J if wo.get(j, {}).get("work_orders")}),
        on_map=len(J & mapped), ward_only=len(J & ward))
F["ward_only_works"] = ww["counts"]["placed_at_ward"]

pd.DataFrame([{"key": k, "value": v} for k, v in F.items()]).to_csv(S / "data/facts_v2.csv", index=False)
pd.DataFrame(B).to_csv(S / "data/breakdowns_v2.csv", index=False)
# The site's discovery page (discover.html) reads the same figures.
clean = lambda d: {k: (None if isinstance(v, float) and np.isnan(v) else v) for k, v in d.items()}
(S.parent / "data/insights.json").write_text(json.dumps(
    {"generated": pd.Timestamp.today().date().isoformat(), "facts": F, "breakdowns": [clean(b) for b in B]},
    ensure_ascii=False, separators=(",", ":"), default=int))
print(json.dumps(F, indent=0, default=str))
