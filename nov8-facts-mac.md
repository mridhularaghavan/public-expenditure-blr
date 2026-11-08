# Documents read by sector — 8 Nov 2026 (this Mac)

For reference on the other Mac. **Not yet in `NUMBERS.md`.** Only the roads
column is there (N8a–N8e). Add the rest to the fact sheet before quoting outside.

## Jobs with at least one real document read, by type

A job can count in several rows. **The rows do not add up.**

| Document | Roads (of 2,133) | Parks (of 71) | Lakes (of 266) | Drains (of 426) | Streetlights (of 79) | Water (of 129) |
|---|---:|---:|---:|---:|---:|---:|
| WO-7 Work Order | 1,005 | 70 | 266 | 390 | 79 | 129 |
| WO-6 Agreement | 984 | 63 | 263 | 379 | 78 | 128 |
| WO-9 Tender notice | 207\* | 48 | 256 | 219 | 40 | 93 |
| WO-2 Admin Sanction | 569† | 64 | 265 | 376 | 79 | 126 |
| WB-CC Completion | 848 | 39 | 58 | 261 | 76 | 108 |
| Road History sheet | 791 | — | — | — | — | — |

"Real" = read, and the document turned out to be the right type.

## Caveats

- **Roads use a different base.** The base is all 2,133 road jobs, not only
  the jobs with a document list. Road documents also came from other
  sources, for example the separate Road History PDFs. Figures from
  `NUMBERS.md` N8a–N8e.
- **\* Roads tender notices: this count is too low.** 207 comes from the scan pass only
  (`pipeline/wo9_scan`), which covered the 388 road jobs with no tender link.
  The earlier pass over WO-9 files with a text layer (`pipeline/wo_register/text_pass.py`)
  wrote its output to `~/Desktop/1-aug-ped/out/wo_register`. That folder is
  **not on this Mac**. It may be on the other one. Treat this cell as partial.
- **† Roads sanctions also include WO-1 estimates.** The other sectors read WO-2 only.
- **Parks and lakes use an older job list.** That run used an earlier
  sector list (159 parks and 359 lakes jobs). The 8 Nov list
  (`data/lists/sector_job_list_v1.csv`) has 111 parks and 332 lakes jobs.
  The bases above (71, 266) are the run's jobs that have a document list.
- **Drains, streetlights, water** come from the 8 Nov run
  (`pipeline/sectors_next/`). 5,033 files: 3,565 read, 1,446 duplicates,
  1 missing, 1 timed out. About $1.50.
- **Streetlights is thin.** Only 79 of the 408 jobs have a document list.
  Most are yearly maintenance packages.
- **Amounts can be misread by 10x or 1,000x** (lakhs). Check against the bills before use.

## Tender links (drains, streetlights, water)

| Sector | Linked | High | Medium | Low |
|---|---:|---:|---:|---:|
| Drains | 222 | 159 | 40 | 23 |
| Streetlights | 36 | 33 | 3 | 0 |
| Water | 77 | 58 | 15 | 4 |

- **These sectors use a looser contractor-name check than parks and lakes.**
  - High = the names are nearly the same, or every word of one name is in the other.
  - Medium = the names share one word.
  - So "low" here is stricter than "low" in parks and lakes.
- 39 links moved up under the new check. None moved down. All 39 were checked by hand.
- Parks and lakes were not re-run. Their job list
  (`out/road_job_list/job_categories_v1.csv`) is not on this Mac.
- A job with no tender link is **unknown**, not "no tender".
