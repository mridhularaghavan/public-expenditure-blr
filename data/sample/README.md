# Sample data: 5 assembly constituencies, cleaned

A small, public cut of the three source files the site build reads from
outside the repo (`ped/config.py`, `PED_DATA_DIR`). With it, a fresh clone
can build both sites:

    python3 -m ped.build --sample

| File | What it holds |
|---|---|
| `data/payments_live.parquet` | Bills of the works in the sample wards |
| `data/tenders_2026-11-01.parquet` | Tenders linked to those works |
| `data/tenders.parquet` | Tender number and place list, for those tenders and the awarded works |
| `wards.json` | The ACs, wards and counts in this sample |

**Which works.** ACs 150 Yelahanka, 151 K.R. Pura, 152 Byatarayanapura,
162 Shivajinagar, 172 B.T.M Layout: 70 wards. A work is in the sample when
any part of it lies in one of these wards. The same 5 ACs as the 16 Nov 2026
developer handover.

**Cleaned.** Only the columns the build needs are kept. Contractor mobile and
e-mail, tender contact person and remarks are left out. Private papers (PAN,
GST certificate, trade licence, Aadhaar, cancelled cheque; `ped/privacy.py`)
are removed from each bill's file list. `tests/test_sample.py` checks this.

**Not for quoting.** Totals from a sample build are not city figures. Quote
only `NUMBERS.md`.

**Make it again** (on a Mac with the full data, after a site build):

    python3 pipeline/sample/make_sample.py
