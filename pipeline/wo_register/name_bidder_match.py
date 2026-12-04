"""Link a road job to its KPPP tender when no paper prints the tender number.

Three checks, all from data already on disk (no model, no downloads):
  1. work name  - the job's work description vs the tender title
  2. bidder     - the contractor paid is the tender's KPPP winner
                (KPPP lists only the winner, not every bidder)
  3. date       - the tender was published before the work order, within 15 months

    python3 name_bidder_match.py test    blind test on jobs whose tender number IS printed
    python3 name_bidder_match.py run     all road jobs -> name_bidder_links.csv

Confidence
  high   name near-identical (>= 0.90) AND bidder AND date
  medium name close (>= 0.75) AND bidder AND date, and no rival tender also passes
  Anything else is not a link. Every link says "matched, not printed".
"""
import json, os, re, sys
from difflib import SequenceMatcher
from pathlib import Path
import pandas as pd

sys.path.append(str(Path(__file__).resolve().parents[2]))  # repo, for ped.config
from ped import config  # noqa: E402
HERE = Path(os.environ.get("WO_OUT", config.DATA_DIR / "out/wo_register"))
ROOT = config.DATA_DIR
REPO = Path(__file__).resolve().parents[2]
WINDOW_DAYS = 460
STOPW = set("the of and in at to for no ward bbmp works work under sub division constituency "
            "assembly ltd pvt private limited m s sri smt mr".split())


def norm(s):
    s = re.sub(r"[^a-z0-9 ]", " ", str(s).lower())
    return re.sub(r"\s+", " ", s).strip()


def name_score(a, b):
    a, b = norm(a), norm(b)
    if not a or not b:
        return 0.0
    seq = SequenceMatcher(None, a, b).ratio()
    ta, tb = set(a.split()) - STOPW, set(b.split()) - STOPW
    tok = len(ta & tb) / max(1, min(len(ta), len(tb)))  # containment: titles get truncated
    return round(max(seq, 0.5 * seq + 0.5 * tok), 3)


def firm_key(s):
    """'000180 SAANVI EARTH MOVERS ' and 'SAANVI EARTH MOVERS AND CONSTRUCTIONS' -> 'saanviearth'.
    Payments truncates names at ~26 characters, so compare a short prefix of the words."""
    s = re.sub(r"^\s*\d+\s*", "", str(s))
    w = [x for x in norm(s).split() if x not in STOPW]
    return "".join(w)[:11]


def load():
    p = pd.read_parquet(ROOT / "data" / "payments_live.parquet",
                        columns=["job_number", "contractor_name", "work_order_date", "work_description"])
    road = set(pd.read_csv(HERE / "road_jobs.csv").job)
    p = p[p.job_number.isin(road)]
    jobs = p.groupby("job_number").agg(
        desc=("work_description", "first"),
        wo_date=("work_order_date", "min"),
        firms=("contractor_name", lambda s: sorted({firm_key(x) for x in s.dropna() if firm_key(x)}))).reset_index()
    # The work-order letter's own date is better than the IFMS one where we read it.
    reg = pd.read_csv(HERE / "work_order_register.csv")
    # Latest letter: a job's file often holds an earlier consultant's work order.
    d = reg.dropna(subset=["wo_date"]).groupby("job").wo_date.max()
    jobs["wo_date"] = jobs.job_number.map(d).fillna(jobs.wo_date)
    jobs["wo_date"] = pd.to_datetime(jobs.wo_date.astype(str).str[:10], errors="coerce")

    t = pd.read_parquet(ROOT / "data" / "tenders.parquet",
                        columns=["tenderNumber", "title", "publishedDate", "biddersJson", "status", "estimatedValue",
                                 "numBidders"])
    t = t[t.tenderNumber.str.contains("WORK_INDENT", na=False)].copy()
    t["pub"] = pd.to_datetime(t.publishedDate.astype(str).str[:10], errors="coerce")
    t["base"] = t.tenderNumber.str.replace(r"/CALL-\d+$", "", regex=True)
    t["bidders"] = t.biddersJson.fillna("[]").map(lambda s: json.loads(s) if s.startswith("[") else [])
    t["bkeys"] = t.bidders.map(lambda b: {firm_key(x) for x in b})
    t = t[t.pub >= "2018-01-01"]
    return jobs, t


def match(jobs, t):
    out = []
    by_firm = {}
    for i, ks in zip(t.index, t.bkeys):
        for k in ks:
            by_firm.setdefault(k, []).append(i)
    for j in jobs.itertuples():
        if pd.isna(j.wo_date) or not j.firms:
            continue
        idx = {i for f in j.firms for i in by_firm.get(f, [])}
        if not idx:
            continue
        c = t.loc[sorted(idx)]
        c = c[(c.pub <= j.wo_date) & (c.pub >= j.wo_date - pd.Timedelta(days=WINDOW_DAYS))]
        if c.empty:
            continue
        sc = c.title.map(lambda x: name_score(j.desc, x))
        c = c.assign(score=sc).sort_values(["score", "pub"], ascending=[False, False])
        fam = c.drop_duplicates("base")
        passing = fam[fam.score >= 0.75]
        if passing.empty:
            continue
        top = passing.iloc[0]
        rival = passing.iloc[1] if len(passing) > 1 else None
        if top.score >= 0.90 and (rival is None or rival.score < 0.90):
            conf = "high"
        elif rival is None or top.score - rival.score >= 0.10:
            conf = "medium"
        else:
            conf = "ambiguous"
        g = t[t.base == top.base].sort_values("pub")
        out.append(dict(job=j.job_number, tender_number=top.base, calls=len(g), title=top.title,
                        published=str(g.pub.iloc[0].date()),
                        # biddersJson usually names only the winner, and numBidders is
                        # just its length, so neither says how many firms bid.
                        name_score=top.score,
                        rival=None if rival is None else rival.base,
                        rival_score=None if rival is None else rival.score,
                        days_before_wo=(j.wo_date - top.pub).days, confidence=conf,
                        method="work name + bidder + date (matched, not printed)"))
    return pd.DataFrame(out)


def printed_links():
    d = json.loads((REPO / "data" / "work_orders.json").read_text())["jobs"]
    base = lambda n: re.sub(r"/CALL-\d+$", "", n)
    return {j: {base(x["tender_number"]) for x in v["tenders"]} for j, v in d.items() if v["tenders"]}


def cmd_test():
    jobs, t = load()
    gold = printed_links()
    m = match(jobs[jobs.job_number.isin(gold)], t)
    m["right"] = m.apply(lambda r: r.tender_number in gold[r.job], axis=1)
    print(f"jobs with a printed tender: {len(gold)}; rule offered a link for {len(m)}")
    print(m.groupby("confidence").right.agg(["count", "sum", "mean"]).round(2))
    print(m[~m.right][["job", "tender_number", "name_score", "confidence", "title"]].head(15).to_string(max_colwidth=70))


def cmd_run():
    jobs, t = load()
    gold = printed_links()
    m = match(jobs, t)
    m["already_printed"] = m.job.map(lambda j: j in gold)
    m.to_csv(HERE / "name_bidder_links.csv", index=False)
    new = m[~m.already_printed]
    print(f"road jobs {len(jobs)}; with a link {len(m)}; of which new (no printed tender) {len(new)}")
    print(new.confidence.value_counts().to_dict())
    j = m[m.job == "194-23-000001"]
    print(j.T.to_string() if len(j) else "194-23-000001: no link")


if __name__ == "__main__":
    {"test": cmd_test, "run": cmd_run}[sys.argv[1]]()
