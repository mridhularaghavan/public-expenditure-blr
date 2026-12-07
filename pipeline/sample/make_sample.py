"""Make the cleaned sample data in data/sample/: the 5 assembly constituencies.

A new engineer can build both sites from a fresh clone with it:
    python3 -m ped.build --sample

The sample is the two files the site build reads from outside the repo
(ped/config.py, PED_DATA_DIR), cut to the works in 5 ACs and cleaned:

    data/sample/data/payments_live.parquet       bills of the sample works
    data/sample/data/tenders_2026-11-01.parquet  tenders linked to those works
    data/sample/data/tenders.parquet             tender number and place list of those
                                                 tenders and of the awarded works
                                                 (place_awarded.py places these in wards)

The 5 ACs (Mridhula, 7 Dec 2026; same as the 16 Nov 2026 developer handover):
150 Yelahanka, 151 K.R. Pura, 152 Byatarayanapura, 162 Shivajinagar,
172 B.T.M Layout. Their 70 wards come from the 2025 ward map in the repo.

Cleaning. The sample is public (it is in the repo), so:
- only the columns listed below are kept. Contractor mobile and e-mail, the
  tender contact person, and free-text remarks are never copied;
- a bill's file list loses every private paper (ped/privacy.py private_doc:
  PAN, GST certificate, trade licence, Aadhaar, cancelled cheque);
- any text value holding a phone number or an e-mail address is replaced.
The privacy scan checks data/sample/ too (ped/checks/privacy_scan.py).

Run on a Mac that has the full data (from ped-map):
    python3 pipeline/sample/make_sample.py
"""
from __future__ import annotations

import glob
import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ped import config  # noqa: E402
from ped.privacy import private_doc  # noqa: E402
from ped.wards import ward_key  # noqa: E402

REPO = config.REPO
ACS = {"150", "151", "152", "162", "172"}
OUT = REPO / "data/sample/data"
SRC_PAY = config.DATA_DIR / "data/payments_live.parquet"
SRC_TN = config.DATA_DIR / "data/tenders_2026-11-01.parquet"
SRC_TP = config.DATA_DIR / "data/tenders.parquet"

PAY_COLS = ["id", "date", "category", "bill_type", "work_type", "ward_name", "zone", "ddo_name",
            "contractor_name", "gross_amount", "net_amount", "work_description", "work_order_title",
            "work_order_number", "work_order_date", "job_number", "budget_head", "approver_name",
            "approval_date", "ward_number", "ward_scheme", "rtgs_number", "rtgs_date", "files"]
TN_COLS = ["tenderNumber", "slug", "title", "department", "category", "status", "value",
           "estimatedValue", "publishedDate", "closingDate", "awardedDate", "biddersJson", "placesJson"]

PHONE = re.compile(r"(?:\+91[\s-]?|\b0)?\b[6-9]\d{4}[\s-]?\d{5}\b")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def sample_wards() -> set[str]:
    g = json.loads((REPO / "data/boundaries/opencity_GBA_369_wards.geojson").read_text())
    return {ward_key(f["properties"]["Corporation"], f["properties"]["ward_id"])
            for f in g["features"] if str(f["properties"]["ac_no"]) in ACS}


def sample_works(wards: set[str]) -> list[dict]:
    """Site works with any part in a sample ward (data/site/work/*.json)."""
    out = []
    for f in glob.glob(str(REPO / "data/site/work/*.json")):
        w = json.loads(Path(f).read_text())
        if any(x["ward"] in wards for x in w.get("wards") or []):
            out.append(w)
    return out


def scrub(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Replace any phone number or e-mail address in a text column."""
    n = 0
    for c in df.columns:
        if df[c].dtype.kind in "biufM":
            continue
        s = df[c].astype("string")
        hit = s.str.contains(PHONE, na=False) | s.str.contains(EMAIL, na=False)
        if hit.any():
            n += int(hit.sum())
            df.loc[hit, c] = s[hit].str.replace(PHONE, "[phone removed]", regex=True) \
                                   .str.replace(EMAIL, "[e-mail removed]", regex=True)
    return df, n


def clean_files(v):
    """A bill's file list without private papers."""
    if v is None or (isinstance(v, float) and pd.isna(v)) or not str(v).strip():
        return v
    try:
        files = json.loads(v)
    except ValueError:
        return v
    return json.dumps([f for f in files if not private_doc(f.get("name"))], ensure_ascii=False)


def main() -> int:
    for p in (SRC_PAY, SRC_TN, SRC_TP):
        if not p.exists():
            print(f"missing: {p}  (needs the full data; see ped/config.py)")
            return 2
    wards = sample_wards()
    works = sample_works(wards)
    jobs = {w["job"] for w in works}
    tenders = {w["tender"]["number"] for w in works if w.get("tender")}

    pay = pd.read_parquet(SRC_PAY)
    pay = pay[pay.job_number.isin(jobs)][PAY_COLS].copy()
    n_files = pay.files.map(lambda v: len(json.loads(v)) if isinstance(v, str) and v.startswith("[") else 0).sum()
    pay["files"] = pay.files.map(clean_files)
    n_kept = pay.files.map(lambda v: len(json.loads(v)) if isinstance(v, str) and v.startswith("[") else 0).sum()
    pay, n_pay = scrub(pay)

    tn = pd.read_parquet(SRC_TN)
    base = tn.tenderNumber.str.replace(r"/CALL-?\d+$", "", regex=True)
    tn = tn[base.isin(tenders) | tn.tenderNumber.isin(tenders)][TN_COLS].copy()
    tn, n_tn = scrub(tn)

    coming = json.loads((REPO / "data/site/coming.json").read_text())["corporations"]
    awarded = {x["tender"] for v in coming.values() for x in v}
    tp = pd.read_parquet(SRC_TP, columns=["tenderNumber", "placesJson"])
    tp = tp[tp.tenderNumber.isin(awarded | tenders | set(tn.tenderNumber))].copy()
    tp, n_tp = scrub(tp)

    OUT.mkdir(parents=True, exist_ok=True)
    tp.to_parquet(OUT / "tenders.parquet", index=False)
    pay.to_parquet(OUT / "payments_live.parquet", index=False)
    tn.to_parquet(OUT / "tenders_2026-11-01.parquet", index=False)
    (OUT.parent / "wards.json").write_text(json.dumps(
        {"acs": sorted(ACS), "wards": sorted(wards), "works": len(works), "jobs": len(jobs)}, indent=1) + "\n")
    print(f"sample: {len(wards)} wards in ACs {', '.join(sorted(ACS))}; {len(works)} site works, {len(jobs)} job numbers")
    print(f"  bills   {len(pay):6d} rows; {n_files - n_kept} private file links dropped; {n_pay} values with a phone/e-mail replaced")
    print(f"  tenders {len(tn):6d} rows; {n_tn} values with a phone/e-mail replaced")
    print(f"  places  {len(tp):6d} rows; {n_tp} values with a phone/e-mail replaced")
    print(f"  sizes   {(OUT / 'payments_live.parquet').stat().st_size // 1024} KB, "
          f"{(OUT / 'tenders_2026-11-01.parquet').stat().st_size // 1024} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
