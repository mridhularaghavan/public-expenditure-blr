"""Write data/raw/MANIFEST.csv: one row per source file we hold.

The source files are too big for git (10 MB rule) and some carry contractor
phones and emails. So git keeps only this list. The SHA-256 proves which
version of each file a build used. Re-run after every new pull.

    python3 pipeline/data_manifest.py        (from ped-map)
"""
import csv
import hashlib
import sys
from pathlib import Path

import pyarrow.parquet as pq

PED = Path(__file__).resolve().parents[1]          # ped-map
sys.path.append(str(Path(__file__).resolve().parents[1]))  # repo, for ped.config
from ped import config  # noqa: E402
TOP = config.DATA_DIR                               # outside the repo; see ped/config.py
DL = config.DOWNLOADS_DIR
OUT = PED / "data/raw/MANIFEST.csv"

MUNI = "https://github.com/Vonter/blr-municipal-accounts"
BIDS = "https://github.com/Vonter/blr-tenders-bids"
SIR = "https://tender-sir.data.vonter.in/tenders/tenders.parquet"
ODBL = "ODbL 1.0"
TBC = "to confirm"

# file, what it is, source, source link, data as of, licence, personal fields
FILES = [
    (TOP / "2. payments-2026-07-30.xlsx", "Bills and payments, as fetched", "blr-municipal-accounts (Vonter)", MUNI, "2026-07-30", ODBL, "contractor_mobile, contractor_email"),
    (TOP / "data/payments.parquet", "Same bills, converted to Parquet", "blr-municipal-accounts (Vonter)", MUNI, "2026-07-30", ODBL, "contractor_mobile, contractor_email"),
    (TOP / "data/payments_live.parquet", "Working copy: bills plus source-file details. Drops bills with no RTGS date", "blr-municipal-accounts (Vonter)", MUNI, "2026-07-30", ODBL, "contractor_mobile, contractor_email"),
    (DL / "bills-filtered-2026-09-17.xlsx", "Selected bills with document links. Keeps unpaid bills", TBC, "", "2026-09-17", TBC, TBC),
    (TOP / "3. BBMP_job_codes_merged.xlsx", "Works and their document lists", TBC, "", "2026-07-30", TBC, "contractormobile1, contractoremail"),
    (TOP / "data/job_codes.parquet", "Same job codes, converted to Parquet. Never commit", TBC, "", "2026-07-30", TBC, "contractormobile1, contractoremail"),
    (TOP / "1. karnataka-tenders-2026-07-30.xlsx", "KPPP tenders, as fetched", "blr-tenders-bids (Vonter), via TenderSir", BIDS, "2026-07-30", ODBL, "none (contactPerson is the issuing officer)"),
    (DL / "tenders-filtered-2026-09-17.xlsx", "Tender set used for matching", TBC, "", "2026-09-17", TBC, TBC),
    (TOP / "data/tenders_2026-10-29.parquet", "KPPP tenders copy, 29 Oct (N7, N11)", "blr-tenders-bids (Vonter), via TenderSir", SIR, "2026-10-29", ODBL, "none (contactPerson is the issuing officer)"),
    (TOP / "data/tenders_2026-11-01.parquet", "KPPP tenders copy, 1 Nov (site awarded list)", "blr-tenders-bids (Vonter), via TenderSir", SIR, "2026-11-01", ODBL, "none (contactPerson is the issuing officer)"),
]


def rows(p):
    if p.suffix == ".parquet":
        return pq.ParquetFile(p).metadata.num_rows
    return ""          # xlsx: counting rows means loading the whole sheet


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


OUT.parent.mkdir(parents=True, exist_ok=True)
with open(OUT, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["file", "what_it_is", "source", "source_url", "data_as_of", "licence",
                "personal_fields", "rows", "size_bytes", "sha256", "held_at"])
    for p, what, src, url, asof, lic, pii in FILES:
        if not p.exists():
            w.writerow([p.name, what, src, url, asof, lic, pii, "", "", "", "missing on this Mac"])
            continue
        held = "Downloads" if p.parent == DL else str(p.parent.relative_to(TOP)) or "."
        w.writerow([p.name, what, src, url, asof, lic, pii, rows(p), p.stat().st_size, sha(p), held])
print(f"wrote {OUT.relative_to(PED)}: {len(FILES)} files")
