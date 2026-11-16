# Site data contract (`data/site/`)

Built by `build_site.py`. The site reads only these files. Change a shape here first, then in both the builder and the site.

## Files
| File | When the site loads it | Contents |
|---|---|---|
| `meta.json` | start | build date, bills end date, tender date, city counts per sector and status, rupees per sector and status (`paid_rs_<status>`), explainer list, sources. `story.park_heads` (16 Nov 2026): park bills by budget head, top 3 + rest, `{total_rs, kinds, rows[], fy: {P3877, P3918: [job-number FY parts]}}` (N17) |
| `wards.json` | start | `wards[]`: 369 wards (no work rows). `old[]`: old ward names for search |
| `ward/<corp>-<id>.json` | ward page | ward info + `works[]` rows (own and overlapping) |
| `work/<key>.json` | work page | one full work record with timeline. `key` = job number, or `job_scheme` for a split job (`~` becomes `_`) |
| `coming.json` | coming-up page | awarded tenders by corporation |
| `learn/<slug>.json` | explainer page | `{slug, title, html, file}` from `explainers/*.md` |
| `wardshapes.json` | only on "use my location" or map | simplified 369 outlines, `{key: [[[lon,lat],…]]}` |

## Ward (`wards.json` `wards[]`, and the head of `ward/<key>.json`)
`key` (`west-85`), `corp`, `id`, `name`, `name_kn`, `ac`, `zone`, `area_km2`,
`sectors: {roads|parks|lakes|drains|streetlights|water: {works, paid_rs, guarantee, finished, paid}}`,
`old_wards[]: {scheme, number, name, pct_of_old, pct_of_new}`.
- The sector counts include works from old wards that only partly overlap this ward. Label them "in old wards that overlap this ward". **Never add ward totals together.** The city total is in `meta.json`.

## Ward work row (`ward/<key>.json` `works[]`)
`key, job, sector, title, status, contractor, paid_rs, finish, dlp_to, dlp_source, in_ward, share, old_ward{scheme,number,name,zone}, lake`
- `in_ward` is true when the old ward lies ≥ 90% inside this ward.
- `share` is the % of the old ward's area that lies in this ward.

## Work record (`work/<key>.json`)
| Field | Meaning |
|---|---|
| `key`, `job` | record key; BBMP job number |
| `sector` | `roads`, `parks`, `lakes`, `drains`, `streetlights` or `water` (last three added 8 Nov 2026) |
| `status` | `guarantee` (completion evidence and DLP end ≥ build date), `finished` (completion evidence), `paid` (bills only). No "in progress". |
| `title`, `category`, `contractor` | from the bills |
| `paid_rs`, `bills`, `unpaid_bills` | integer rupees; bills with an RTGS date only |
| `finish` | completion-certificate date, only where the page does not name another job |
| `dlp_to`, `dlp_source` | `documented` (Road History) or `calculated` (completion + agreement period). `null` = not known |
| `time_allowed`, `repair_period` | as printed on the agreement |
| `tender` | `{number, method, confidence}` or `null`. `null` is **not** evidence that there was no tender |
| `budget_heads[]` | `{code, official, plain, nagarothana}` |
| `origin[]` | who asked for the work, from this job's own sanction orders (roads only): `{label, reference, reason, source}`. AI-read, not checked by a person |
| `sanction_read` | true when a sanction order of this job's own was read |
| `old_ward` | ward as recorded on the bills: `{scheme, number, name, zone}` |
| `wards[]`, `in_ward` | 369 wards by area overlap: `{ward, pct}`; the single ward if ≥ 90% |
| `department` | true when the bills name a department, not a ward. No ward page |
| `lake` | merged lake name (lakes only) |
| `key_warning` | text, when one job number is used by two works |
| `events[]` | timeline, see below |
| `missing[]` | `{what, why}`: events we looked for and did not find |
| `documents[]` | `{slot, type, file, url, looks_empty}`. WO-11/12/13 are never included |

## Timeline event
```
{type, date, label, value, note, method, confidence,
 source: {slot, document, file, url},
 review: {ai_extracted, auto_checked, check, human_reviewed, by, on}}
```
- `type` is one of: `sanction`, `tender`, `award`, `work_order`, `agreement`, `start`, `completion`, `bill`, `dlp_from`, `dlp_to`.
- `review` applies to **this event only**. It never means the whole work was checked.
  - `ai_extracted`: a model read it from a document.
  - `auto_checked`: a named rule checked it.
  - `human_reviewed`: a person checked it. It is false unless a record says so (today: WO-6 rows with `read_by = human`).

## Coming up (`coming.json`)
`corporations: {central|east|north|south|west|bbmp|gba: [ {tender, title, sectors[], issuer, published, awarded, contractor, value_rs, completion_days, completion_text, completion_source, dlp_days, kppp, start: null, review} ]}`
- `contractor` is the winner named in the KPPP record.
- `start` is always null. Tender files give only a duration.

## Never in these files
- Contractor mobile numbers or e-mail.
- WO-11/12/13 files (PAN, GST, licences).

The builder checks both, and fails if it finds either.
