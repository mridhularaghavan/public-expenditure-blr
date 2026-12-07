"""The cleaned 5-AC sample (data/sample/) holds no private data.

The sample is public: it is in the repo. pipeline/sample/make_sample.py
cleans it; these tests check the files as committed.
"""
import json
import re
from pathlib import Path

import pandas as pd
import pytest

from ped.privacy import private_doc

DATA = Path(__file__).resolve().parents[1] / "data/sample/data"
FILES = sorted(DATA.glob("*.parquet"))
PII_COLS = re.compile(r"mobile|phone|email|e_mail|contact|pan\b|gstin|aadhaar|remarks", re.I)
PHONE = re.compile(r"(?:\+91[\s-]?|\b0)?\b[6-9]\d{4}[\s-]?\d{5}\b")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

pytestmark = pytest.mark.skipif(not FILES, reason="no sample in data/sample/")


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_no_private_columns(path):
    df = pd.read_parquet(path)
    assert not [c for c in df.columns if PII_COLS.search(c)]


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_no_phone_or_email_in_values(path):
    df = pd.read_parquet(path)
    for c in df.columns:
        if df[c].dtype.kind in "biufM":
            continue
        s = df[c].dropna().astype(str)
        assert not s.str.contains(PHONE).any(), c
        assert not s.str.contains(EMAIL).any(), c


def test_no_private_papers_in_bill_files():
    df = pd.read_parquet(DATA / "payments_live.parquet", columns=["files"])
    names = [f.get("name") for v in df.files.dropna() if str(v).startswith("[") for f in json.loads(v)]
    assert names and not [n for n in names if private_doc(n)]
