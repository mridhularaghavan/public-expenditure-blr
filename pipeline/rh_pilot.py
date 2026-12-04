#!/usr/bin/env python3
"""
Road History extraction pilot — 100-document yield measurement.

The point of this script is to MEASURE, not to collect data. It reports yield
per filename-risk bucket so the full ~1,500 run can be sized honestly.

Steps run independently and are all resumable:

    python3 rh_pilot.py download     fetch the PDFs/images (network)
    python3 rh_pilot.py prepare      screen junk, dedupe, render to PNG
    python3 rh_pilot.py validate     check model output against arithmetic
    python3 rh_pilot.py report       yield per bucket

Between `prepare` and `validate` you run your own extraction and write one
JSON per document into extracted/<pilot_id>.json. See extract_template.py.

Nothing here calls a model. Rendering and validation are deterministic, and
validation must stay that way — it is the only independent check on the
extraction.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import math
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.append(str(Path(__file__).resolve().parents[1]))  # repo, for ped.config
from ped import config  # noqa: E402

# A run is nothing but a set of paths. The original 100-document yield test and
# any later run share every step; only where they read and write differs. The
# defaults are the yield test, so an unset environment reproduces it exactly.
def _path(var: str, default: Path) -> Path:
    v = os.environ.get(var)
    return Path(v).expanduser().resolve() if v else default


SAMPLE = _path("RH_SAMPLE", config.DATA_DIR / "out" / "rh_pilot_100.csv")
RAW = _path("RH_RAW", ROOT / "raw")
PNG = _path("RH_PNG", ROOT / "png")
EXTRACTED = _path("RH_EXTRACTED", ROOT / "extracted")
RESULTS = _path("RH_RESULTS", ROOT / "results.csv")

# BBMP serves these over a cert that does not match the host, so verification
# is disabled deliberately. Keep the concurrency low: this is a public server
# run on public money, not a CDN.
# Deliberately conservative. accounts.bbmp.gov.in is a plain Apache box with
# no CDN, no WAF and no robots.txt — there is nothing to ban you, but there is
# also nothing absorbing load. 3 connections is well under what one browser
# opens per host, and this is a public server paid for with public money.
PARALLEL = 3
TIMEOUT = 90
RETRIES = 3
BACKOFF = 4               # seconds, doubled each retry
POLITE_DELAY = 0.4        # between requests on a worker
UA = "ped-road-history-pilot/1.0 (public expenditure research; contact: repo owner)"
# If the server starts saying these, stop the whole run rather than hammering it.
STOP_CODES = {429, 503, 502, 403}
MIN_BYTES = 1000          # below this it cannot be a real document
DPI = 175

# Bengaluru bounding box, used to reject OCR digit slips outright.
LAT_RANGE = (12.3, 13.6)
LNG_RANGE = (77.2, 77.9)
# Straight-line distance between the two recorded points, divided by the length
# printed on the same page. Roads curve, so the ratio is normally <= 1.
RATIO_RANGE = (0.30, 1.20)
AMOUNT_RANGE = (100_000, 1_000_000_000)

FAILURES = [
    "404_page", "zero_pages", "corrupt", "wrong_doc_type",
    "unreadable", "no_segment_table", "download_failed",
]


# ---------------------------------------------------------------- helpers

def load_sample() -> pd.DataFrame:
    if RESULTS.exists():
        return pd.read_csv(RESULTS, dtype=str)
    if not SAMPLE.exists():
        sys.exit(f"sample not found: {SAMPLE}")
    return pd.read_csv(SAMPLE, dtype=str)


def save(df: pd.DataFrame) -> None:
    df.to_csv(RESULTS, index=False)


def raw_path(row) -> Path:
    ext = (row.get("ext") or "pdf").lower()
    return RAW / f"{row['pilot_id']}.{ext}"


def haversine_m(a_lat, a_lng, b_lat, b_lng) -> float:
    r = 6_371_000.0
    p = math.radians
    dlat, dlng = p(b_lat - a_lat), p(b_lng - a_lng)
    h = (math.sin(dlat / 2) ** 2
         + math.cos(p(a_lat)) * math.cos(p(b_lat)) * math.sin(dlng / 2) ** 2)
    return 2 * r * math.asin(math.sqrt(h))


# ---------------------------------------------------------------- download

def fetch_one(row) -> tuple[str, str]:
    """Fetch one document. Returns (pilot_id, status).

    Status is one of: cached, ok, suspect, failed, blocked.
    'blocked' means the server asked us to back off — the caller stops the run.
    """
    import time

    dest = raw_path(row)
    if dest.exists() and dest.stat().st_size > MIN_BYTES:
        return row["pilot_id"], "cached"
    dest.parent.mkdir(parents=True, exist_ok=True)

    delay = BACKOFF
    for attempt in range(RETRIES):
        # curl rather than requests: -k handles the host/cert mismatch, and a
        # subprocess cannot leak a session between documents. -w gives us the
        # status code so we can tell "missing file" from "go away".
        proc = subprocess.run(
            ["curl", "-ksL", "--max-time", str(TIMEOUT),
             "-A", UA,
             "-w", "%{http_code}",
             "-o", str(dest), row["url"]],
            capture_output=True, text=True,
        )
        code = (proc.stdout or "").strip()[-3:]
        try:
            code = int(code)
        except ValueError:
            code = 0

        if code in STOP_CODES:
            return row["pilot_id"], "blocked"
        if code == 200 and dest.exists() and dest.stat().st_size > MIN_BYTES:
            time.sleep(POLITE_DELAY)
            return row["pilot_id"], "ok"
        if code == 404:
            # A missing file comes back as a ~283-byte Apache 404 page saved
            # under the .pdf name. Keep it: `prepare` labels it rather than
            # guessing here. Not worth retrying.
            return row["pilot_id"], "suspect"

        if attempt < RETRIES - 1:
            time.sleep(delay)
            delay *= 2

    return row["pilot_id"], "failed"


def cmd_download(_args) -> None:
    df = load_sample()
    RAW.mkdir(exist_ok=True)
    rows = df.to_dict("records")
    tally = Counter()
    done = 0
    stop = False

    print(f"fetching {len(rows)} documents, {PARALLEL} at a time")
    print("ctrl-C is safe — already-fetched files are skipped on the next run\n")

    with cf.ThreadPoolExecutor(max_workers=PARALLEL) as pool:
        futures = {pool.submit(fetch_one, r): r["pilot_id"] for r in rows}
        try:
            for fut in cf.as_completed(futures):
                pid, status = fut.result()
                tally[status] += 1
                done += 1
                df.loc[df.pilot_id == pid, "downloaded"] = status
                if status == "blocked" and not stop:
                    stop = True
                    print("\n!! server returned a back-off code "
                          f"({'/'.join(map(str, sorted(STOP_CODES)))}).")
                    print("!! stopping. wait a while, then run download again —")
                    print("!! finished files are kept and skipped.")
                    for f in futures:
                        f.cancel()
                    break
                if done % 10 == 0:
                    print(f"  {done}/{len(rows)}", flush=True)
        except KeyboardInterrupt:
            print("\ninterrupted — progress saved")

    save(df)
    print("\ndownload:", dict(tally))
    if tally.get("blocked"):
        print("run was cut short; re-run `download` later to finish")
    print(f"files in {RAW}")


# ---------------------------------------------------------------- prepare

def looks_like_404(text: str) -> bool:
    return "Not Found" in text or "requested URL was not found" in text


def prepare_one(row) -> dict:
    import fitz  # imported here so `download` works without PyMuPDF

    pid = row["pilot_id"]
    src = raw_path(row)
    out = {"pilot_id": pid, "usable": "no", "failure_reason": "",
           "pages": "", "sha": ""}

    if not src.exists() or src.stat().st_size <= MIN_BYTES:
        out["failure_reason"] = "download_failed"
        return out

    import hashlib
    out["sha"] = hashlib.sha256(src.read_bytes()).hexdigest()[:16]

    ext = src.suffix.lower().lstrip(".")
    target = PNG / pid
    target.mkdir(parents=True, exist_ok=True)

    if ext in {"jpg", "jpeg", "png", "gif"}:
        # A photo of paper. Nothing to render; hand the image straight on.
        from PIL import Image
        try:
            with Image.open(src) as im:
                im.convert("RGB").save(target / "p1.png")
        except Exception as exc:
            out["failure_reason"] = "corrupt"
            out["notes"] = str(exc)[:120]
            return out
        out.update(usable="yes", pages="1")
        return out

    try:
        doc = fitz.open(src)
    except Exception as exc:
        out["failure_reason"] = "corrupt"
        out["notes"] = str(exc)[:120]
        return out

    n = len(doc)
    text = "".join(p.get_text() for p in doc) if n else ""
    if looks_like_404(text):
        out["failure_reason"] = "404_page"
        doc.close()
        return out
    if n == 0:
        out["failure_reason"] = "zero_pages"
        doc.close()
        return out

    for i in range(n):
        doc[i].get_pixmap(dpi=DPI).save(target / f"p{i + 1}.png")
    doc.close()
    out.update(usable="yes", pages=str(n))
    return out


def cmd_prepare(_args) -> None:
    df = load_sample()
    PNG.mkdir(exist_ok=True)
    results = [prepare_one(r) for r in df.to_dict("records")]

    by_id = {r["pilot_id"]: r for r in results}
    for col in ("usable", "failure_reason", "pages", "sha"):
        if col not in df.columns:
            df[col] = ""
        df[col] = df.pilot_id.map(lambda p: by_id[p].get(col, ""))

    # Same file uploaded against sibling jobs. Flag rather than delete: the
    # duplicate rate is itself a finding that sizes the full run.
    seen: dict[str, str] = {}
    for i, r in df.iterrows():
        sha = r.get("sha") or ""
        if not sha:
            continue
        if sha in seen:
            df.at[i, "failure_reason"] = f"duplicate_of_{seen[sha]}"
            df.at[i, "usable"] = "no"
        else:
            seen[sha] = r["pilot_id"]

    save(df)
    print("prepare:", dict(Counter(df.usable)))
    print("failures:", dict(Counter(x for x in df.failure_reason if x)))
    print(f"\nPNGs in {PNG}/<pilot_id>/pN.png")
    print("Next: run your extraction, write extracted/<pilot_id>.json,")
    print("      then: python3 rh_pilot.py validate")


# ---------------------------------------------------------------- validate

def coerce(rec):
    """Extraction output should be an object. Recover the cases where a model
    returned a bare list instead, rather than discarding the document."""
    if isinstance(rec, dict):
        return rec
    if isinstance(rec, list):
        if len(rec) == 1 and isinstance(rec[0], dict):
            return rec[0]
        if rec and isinstance(rec[0], dict) and "start" in rec[0]:
            return {"is_road_history_sheet": True, "segments": rec}
    return {"is_road_history_sheet": False, "segments": [],
            "extraction_error": f"unexpected top-level type {type(rec).__name__}"}


def validate_one(pid: str, rec: dict) -> dict:
    """Check extraction output against arithmetic. No model involved.

    Every gate here is independent of whatever produced `rec`. That is the
    whole point: a model cannot mark its own homework.
    """
    gates, notes = {}, []

    gates["is_road_history"] = bool(rec.get("is_road_history_sheet"))

    dlp_from, dlp_to = rec.get("dlp_from"), rec.get("dlp_to")
    gates["dlp_found"] = bool(dlp_from and dlp_to)
    if dlp_from and dlp_to:
        gates["dlp_order"] = str(dlp_from) < str(dlp_to)
        if not gates["dlp_order"]:
            notes.append(f"dlp out of order {dlp_from}>{dlp_to}")

    street = rec.get("street_id") or []
    gates["street_id_found"] = bool(street)

    amt = rec.get("sanctioned_amount")
    if amt not in (None, ""):
        ok = AMOUNT_RANGE[0] <= float(amt) <= AMOUNT_RANGE[1]
        gates["amount_sane"] = ok
        if not ok:
            notes.append(f"amount {amt} outside plausible range")

    segs = rec.get("segments") or []
    gates["segments_found"] = bool(segs)

    in_box = ratio_ok = 0
    ratios = []
    for s in segs:
        try:
            a_lat, a_lng = float(s["start"][0]), float(s["start"][1])
            b_lat, b_lng = float(s["end"][0]), float(s["end"][1])
        except Exception:
            notes.append(f"seg {s.get('n')} unreadable coordinates")
            continue
        box = all(LAT_RANGE[0] <= v <= LAT_RANGE[1] for v in (a_lat, b_lat)) and \
              all(LNG_RANGE[0] <= v <= LNG_RANGE[1] for v in (a_lng, b_lng))
        in_box += box
        if not box:
            notes.append(f"seg {s.get('n')} outside Bengaluru")
        length = s.get("length_m")
        if box and length:
            ratio = haversine_m(a_lat, a_lng, b_lat, b_lng) / float(length)
            ratios.append(round(ratio, 3))
            if RATIO_RANGE[0] <= ratio <= RATIO_RANGE[1]:
                ratio_ok += 1
            else:
                notes.append(f"seg {s.get('n')} length ratio {ratio:.2f}")

    if segs:
        gates["all_in_bbox"] = in_box == len(segs)
        if ratios:
            gates["length_check_pass"] = ratio_ok == len(ratios)
            notes.append(f"median ratio {sorted(ratios)[len(ratios)//2]}")

    return {
        "pilot_id": pid,
        "gates": gates,
        "passed": all(gates.values()),
        "n_segments": len(segs),
        "notes": "; ".join(notes[:6]),
    }


def cmd_validate(_args) -> None:
    df = load_sample()
    if not EXTRACTED.exists():
        sys.exit(f"no extraction output in {EXTRACTED} — run your model step first")

    out = []
    for pid in df.pilot_id:
        f = EXTRACTED / f"{pid}.json"
        if not f.exists():
            continue
        try:
            rec = json.loads(f.read_text())
        except Exception as exc:
            out.append({"pilot_id": pid, "gates": {}, "passed": False,
                        "n_segments": 0, "notes": f"bad json: {exc}"})
            continue
        out.append(validate_one(pid, coerce(rec)))

    if not out:
        sys.exit(f"no JSON files found in {EXTRACTED}")

    by_id = {r["pilot_id"]: r for r in out}

    def gate(pid, name):
        r = by_id.get(pid)
        if not r or name not in r["gates"]:
            return ""
        return "yes" if r["gates"][name] else "no"

    for col, key in [("is_road_history", "is_road_history"),
                     ("dlp_found", "dlp_found"),
                     ("street_id_found", "street_id_found"),
                     ("length_check_pass", "length_check_pass")]:
        df[col] = df.pilot_id.map(lambda p: gate(p, key))
    df["segments_found"] = df.pilot_id.map(
        lambda p: str(by_id[p]["n_segments"]) if p in by_id else "")
    df["notes"] = df.pilot_id.map(lambda p: by_id[p]["notes"] if p in by_id else "")
    save(df)

    print(f"validated {len(out)} documents")
    print("fully passing:", sum(r["passed"] for r in out))
    failed = [r for r in out if not r["passed"]]
    if failed:
        print("\nnot passing:")
        for r in failed[:15]:
            bad = [k for k, v in r["gates"].items() if not v]
            print(f"  {r['pilot_id']}  failed={bad}  {r['notes'][:70]}")


# ---------------------------------------------------------------- report

def pct(n, d):
    return "  —  " if not d else f"{n/d:5.0%}"


def cmd_report(_args) -> None:
    if not RESULTS.exists():
        sys.exit("no results.csv yet — run download and prepare first")
    df = pd.read_csv(RESULTS, dtype=str).fillna("")

    print("=" * 66)
    print("ROAD HISTORY PILOT — YIELD BY FILENAME BUCKET")
    print("=" * 66)
    print(f"{'bucket':<8}{'n':>4}{'downloaded':>12}{'usable':>9}"
          f"{'is RH':>8}{'DLP':>7}{'StreetID':>10}{'coords':>8}")
    for b in sorted(df.bucket.unique()):
        s = df[df.bucket == b]
        n = len(s)
        dl = (s.downloaded.isin(["ok", "cached"])).sum()
        us = (s.usable == "yes").sum()
        rh = (s.is_road_history == "yes").sum()
        dlp = (s.dlp_found == "yes").sum()
        sid = (s.street_id_found == "yes").sum()
        co = (s.length_check_pass == "yes").sum()
        print(f"{b:<8}{n:>4}{pct(dl,n):>12}{pct(us,n):>9}"
              f"{pct(rh,us):>8}{pct(dlp,us):>7}{pct(sid,us):>10}{pct(co,us):>8}")

    print("\n(percentages after 'usable' are of usable documents, not of n)")

    fails = Counter(x for x in df.failure_reason if x)
    if fails:
        print("\nfailure modes:")
        for k, v in fails.most_common():
            print(f"   {v:>4}  {k}")

    print("\nby file type:")
    for ext, s in df.groupby("ext"):
        us = (s.usable == "yes").sum()
        print(f"   {ext:<6} n={len(s):<4} usable {pct(us,len(s))}")

    print("\nby zone:")
    for z, s in df.groupby("zone"):
        us = (s.usable == "yes").sum()
        print(f"   {z:<18} n={len(s):<4} usable {pct(us,len(s))}")

    # Extrapolate to the full corpus using each bucket's own rate.
    pop = config.DATA_DIR / "out" / "rh_population.csv"
    if pop.exists():
        full = pd.read_csv(pop, dtype=str)
        print("\n" + "=" * 66)
        print("PROJECTION TO THE FULL CORPUS")
        print("=" * 66)
        total = 0
        for b in sorted(df.bucket.unique()):
            s = df[df.bucket == b]
            rate = (s.usable == "yes").mean() if len(s) else 0
            n_pop = (full.bucket == b).sum()
            est = round(n_pop * rate)
            total += est
            print(f"   {b}  population {n_pop:>5}  × {rate:5.0%}  ≈ {est:>5} usable")
        print(f"   {'':>18}{'estimated usable total':>26}: {total}")
        print("\n   Buckets at 0% are candidates to skip entirely.")


# ---------------------------------------------------------------- cli

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in [("download", cmd_download), ("prepare", cmd_prepare),
                     ("validate", cmd_validate), ("report", cmd_report)]:
        sub.add_parser(name).set_defaults(fn=fn)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
