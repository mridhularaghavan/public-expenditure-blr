"""A work's sector: the one place it is decided, with the rule used.

The rules, in order (later rules overrule earlier ones):
  1. category    job_categories_v1.csv category -> roads / parks / lakes
  2. road list   the frozen v1 road list (Road, Mixed road package) -> roads
  3. sector list sector_job_list_v1.csv primary sector -> drains, streetlights, water
                 (8 Nov 2026), for jobs still without a sector
  4. late fill   the same list's parks and lakes, for jobs the 31 Oct list
                 left out (26 jobs "fell between the two lists", 20 Nov 2026)
  5. twin work   one job number, two works on different ward maps: each work
                 is read from its own bills (ped/lists/twin_sectors.py, 16 Nov 2026)
  6. hand fix    data/lists/sector_overrides.csv, by work key
A sector outside SITE_SECTORS takes the work off the site.

Rules 1-4 are per job (job_sectors). Rules 5-6 are per work (work_sector).
"""
from __future__ import annotations

import pandas as pd

from ped import config

LISTS = config.REPO / "data" / "lists"
CATEGORIES = LISTS / "job_categories_v1.csv"
ROAD_LIST = LISTS / "road_job_list_v1.csv"
SECTOR_LIST = LISTS / "sector_job_list_v1.csv"
OVERRIDES = LISTS / "sector_overrides.csv"

ROAD_STATUSES = ("Road", "Mixed road package")   # the frozen 2,133 (NUMBERS.md N2)
SECTOR_OF = {"Roads and footpaths": "roads", "Parks, trees and landscaping": "parks",
             "Lakes and water bodies": "lakes"}
SECTOR_NEXT = {"Drains, SWD and flood control": "drains",
               "Streetlights, electrical works and signs": "streetlights",
               "Water supply and borewells": "water"}
SITE_SECTORS = frozenset({"roads", "parks", "lakes", "drains", "streetlights", "water"})


def is_road(status: pd.Series) -> pd.Series:
    """The road list's own test: Road or Mixed road package."""
    return status.isin(ROAD_STATUSES)


def job_sectors(jl: pd.DataFrame, categories: pd.DataFrame, sector_list: pd.DataFrame) -> pd.DataFrame:
    """Rules 1-4. jl = road_job_list_v1 rows; adds 'category' and 'sector'
    (NaN when no rule gives one). categories and sector_list are the two
    CSVs read with dtype=str."""
    jl = jl.copy()
    jl["category"] = jl.job_number.map(categories.set_index("job_number").category)
    jl["sector"] = jl.category.map(SECTOR_OF)                                    # 1
    jl.loc[is_road(jl.status), "sector"] = "roads"                               # 2
    primary = sector_list.set_index("job_number").primary_sector
    fill = jl.sector.isna()
    jl.loc[fill, "sector"] = jl.loc[fill, "job_number"].map(primary.map(SECTOR_NEXT))  # 3
    late = primary.map(SECTOR_OF)
    fill = jl.sector.isna()
    jl.loc[fill, "sector"] = jl.loc[fill, "job_number"].map(late.where(late.isin(["parks", "lakes"])))  # 4
    return jl


def overrides() -> dict:
    """Rule 6: {work key: sector}, hand-checked."""
    return pd.read_csv(OVERRIDES, dtype=str).set_index("key").sector.to_dict()


def work_sector(key: str, job_sector, bills, ward_name, in_road_list: bool, fixes: dict) -> tuple:
    """Rules 5-6 for one work. Returns (sector or None, twin log row or None).
    A sector outside SITE_SECTORS means the work leaves the site."""
    log = None
    sector = job_sector
    if "~" in key:
        from ped.lists.twin_sectors import work_sector as twin_sector   # reads the frozen v1 readers
        sector, how, why = twin_sector(bills, ward_name, job_sector, in_road_list)
        log = {"key": key, "job_sector": job_sector or "", "work_sector": sector or "(off the site)",
               "method": how, "reader_said": why, "hand_fix": fixes.get(key, "")}
    return fixes.get(key, sector), log
