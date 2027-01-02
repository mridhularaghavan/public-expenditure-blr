# Second check of each new work's sector

Asked for by Mridhula, 2 Jan 2027. Every month of new works goes through it
before the site is rebuilt. Rules: `ped/sector_check.py`.

1. `ped/sectors.py` word rules give a sector (`bills_month/kit.py <month> sort`).
2. `run.py <month>`: a second AI reads the title only, without our answer.
3. They agree: the work passes. They don't: it goes to `<month>/doubtful.csv`.
4. Mridhula decides. The answer goes in `data/lists/sector_overrides.csv`.
5. `run.py <month> check` stops if any doubt is still open. Run it before the rebuild.

| Run | Works | Agree | To decide |
|---|---:|---:|---:|
| Known answers (17 hand-checked, 48 easy) | 65 | 62 | 3 |
| December 2026 new works | 200 | 180 | 20 |

All 17 hand-checked answers matched. Agreement is not proof: both can be wrong
in the same way. A hand check of about 100 works is still to be done.
Working counts, not `NUMBERS.md` figures.
