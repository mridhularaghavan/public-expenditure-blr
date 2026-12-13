# Retired — do not serve

`works.json` and `tenders.json` powered the 62-work map until 19 Sep 2026.

They were kept for `export_before_after.py`, which read `works.json` as the
BEFORE column. That script was removed on 14 Dec 2026 (it is in git history). Nothing on the site reads either file.

## Why they were retired

- **Wrong road id.** `street_id` was taken from the page-1 header, which lists
  every street in the ward — up to 25. It is ward context, not identity. The
  real street is printed in section 3 and inside `Segment_No`.
- **Missing segments.** One PDF can hold several complete Road History sheets.
  Only the first was read. 7 segments were lost across the 19 pilot works.
- **No road grouping.** Each work drew alone, so two works on one stretch never
  met.

The replacement is `data/roads.json`, built by `build_roads.py`.
