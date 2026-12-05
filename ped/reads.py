"""Extracted reads, in one shape: the one place their files are opened.

Roads: data/lists/extracted/0N_*.csv (pipeline/export_doc_csvs.py), one row
per paper read. Each file is read once; build_site.py takes both the tables
and the {job: [row]} lists from here.

Other sectors' state files name some fields more than one way (models wrote
"sanction_authority" and "sanction_ing_authority" for "sanctioning_authority").
field() reads a field under every spelling in ALIASES.
"""
from __future__ import annotations

from collections import defaultdict

import pandas as pd

from ped import config

EXTRACTED = config.REPO / "data" / "lists" / "extracted"
ROAD_CSVS = {"rh": "01_road_history", "cc": "02_completion_certificate", "sn": "03_sanction",
             "wo": "04_work_order_wo7", "ag": "05_agreement_wo6"}
ALIASES = {"sanctioning_authority": ("sanctioning_authority", "sanction_authority", "sanction_ing_authority")}


def road_tables(folder=EXTRACTED) -> dict:
    """{'rh', 'cc', 'sn', 'wo', 'ag'} -> the CSV as a table of strings."""
    return {k: pd.read_csv(folder / f"{name}.csv", dtype=str) for k, name in ROAD_CSVS.items()}


def by_job(df: pd.DataFrame) -> dict:
    """{job_number: [row dict]}; the rows are copies, safe to correct."""
    out = defaultdict(list)
    for r in df.to_dict("records"):
        out[r["job_number"]].append(r)
    return out


def field(d: dict, name: str):
    """d[name] under its first spelling that holds a value (ALIASES)."""
    v = None
    for a in ALIASES.get(name, (name,)):
        v = d.get(a)
        if v:
            return v
    return v
