"""Road jobs (FY23-26, payments_live) and their WO-4/6/7/9 files from job_codes.

Writes targets.csv and road_jobs.csv into WO_OUT. Run before text_pass / wo_pilot / wo_full.
"""
import os, re, sys
from pathlib import Path
import pandas as pd

sys.path.append(str(Path(__file__).resolve().parents[2]))  # repo, for ped.config
from ped import config  # noqa: E402
HERE = Path(os.environ.get("WO_OUT", config.DATA_DIR / "out/wo_register"))
ROOT = config.DATA_DIR  # holds data/*.parquet; see ped/config.py

p = pd.read_parquet(ROOT / "data" / "payments_live.parquet")
p["fy"] = p.job_number.str.split("-").str[1]
s = p[p.fy.isin(["23", "24", "25", "26"])]
d = s.groupby("job_number").work_description.agg(lambda x: " ".join(x.dropna().astype(str)))
kw = r"road|pothole|footpath|asphalt|resurfac|white.?topping"
road = d[d.str.contains(kw, case=False) & ~d.str.contains(r"street ?light|name ?board", case=False)].index
print("road jobs", len(road))

jc = pd.read_parquet(ROOT / "data" / "job_codes.parquet")
jc = jc[jc.WO.isin(road)]
print("road jobs in job_codes", jc.WO.nunique())

EMPTY = re.compile(r"not ?app|kali|ಖಾಲಿ|lettr|\.gif$|nil|n\.a", re.I)
rows, seen = [], set()
for job, dd in zip(jc.WO, jc.documents_detail):
    for part in str(dd).split(" | "):
        if ":" not in part:
            continue
        fn = part.split(":", 1)[1].strip()
        m = re.match(r"(WO-[4679])-", fn)
        if not m or (job, fn) in seen:
            continue
        seen.add((job, fn))
        rows.append(dict(job=job, slot=m.group(1), filename=fn, empty=bool(EMPTY.search(fn)),
                         url="https://accounts.bbmp.gov.in/vssIFMS/Files1/" + fn))
HERE.mkdir(parents=True, exist_ok=True)
t = pd.DataFrame(rows)
t.to_csv(HERE / "targets.csv", index=False)
pd.Series(road, name="job").to_csv(HERE / "road_jobs.csv", index=False)
print(t.groupby("slot").agg(files=("filename", "size"), nonempty=("empty", lambda x: (~x).sum()),
                            jobs=("job", "nunique")))
