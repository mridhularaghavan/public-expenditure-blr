"""The paid bills behind the site and the team files: one list of batches, read in one place.

    BATCHES     every batch of bills we use, oldest first. Add a new month here, once.
    BILLS_TO    the last payment date the batches cover
    load(cols)  all batches as one table, with only the columns asked for

Why (25 Dec 2026): build_site.py and pipeline/build_processed.py each had their own
typed-in list. The November 2026 batch was added to the first and missed in the second,
so the team's bills file (08_bills.csv) lacked 395 bills for a week. No script may list
bill files itself. tests/test_bills.py checks that every work's bills add up to its total.

A batch file that is missing stops the build; it is never skipped.
Which works to keep, and how to drop repeats, stays with each caller (ped/rules.py).
"""
from __future__ import annotations

import json
from pathlib import Path

from ped import config

REPO = Path(__file__).resolve().parents[1]

# Bills to 31 Jul 2026, all works. Outside the repo (contractor phones and emails).
PAYMENTS = config.DATA_DIR / "data/payments_live.parquet"
# Aug-Oct 2026 bills for works already on the site (Mridhula, 24 Nov 2026: existing works
# only). Built by pipeline/pay_aug_oct26/site_bills.py.
AUG_OCT = REPO / "pipeline/pay_aug_oct26/site_bills_aug_oct26.json"
# November 2026 bills, and every bill of the new works (Mridhula, 17 Dec 2026).
# One row per bill; built by pipeline/pay_oct_nov26/site_bills_nov.py.
NOV = REPO / "pipeline/pay_oct_nov26/site_bills_nov26.json"

# December 2026 bills, and every bill of the works new in December (Mridhula, 2 Jan 2027).
# Built by pipeline/bills_month/site_bills.py, which takes the month.
DEC = REPO / "pipeline/bills_month/2026-12/site_bills.json"

BATCHES = [PAYMENTS, AUG_OCT, NOV, DEC]
BILLS_TO = "2026-12-31"
# New works, one folder per month: jobs.json (sector, ward map), state.json (papers read),
# tender_links.json. Read by build_site.py and pipeline/export_doc_csvs.py.
NEW_WORKS = [REPO / "pipeline/pay_nov26_new", REPO / "pipeline/bills_month/2026-12"]


def load(columns: list[str]):
    """Every batch in one pandas table. A column a later batch lacks is left blank."""
    import pandas as pd
    parts = []
    for path in BATCHES:
        if path.suffix == ".parquet":
            parts.append(pd.read_parquet(path, columns=columns))
        else:
            extra = pd.DataFrame(json.loads(path.read_text()))
            parts.append(extra[[c for c in columns if c in extra.columns]])
    return pd.concat(parts, ignore_index=True)
