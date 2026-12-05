"""Frozen v1 list builders. Kept for the record and for their rules.

Byte-identical copies of the scripts that built the v1 lists (28 Oct to
8 Nov 2026). The originals sit outside the repo, in PED_DATA_DIR/out/.

    build_road_job_list.py     -> data/lists/road_job_list_v1.csv   (2,133 Road + Mixed)
    build_job_categories.py    -> data/lists/job_categories_v1.csv
    build_sector_job_list.py   -> data/lists/sector_job_list_v1.csv

ped/lists/twin_sectors.py imports the first and third for their classify rules.

Do not run them and do not edit them. v1 is never rebuilt; a new payments
file makes a v2 with a new builder. Their paths assume the old layout
(run from the folder above the repo), so running them from here fails.
"""
