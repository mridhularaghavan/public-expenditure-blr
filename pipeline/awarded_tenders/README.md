# Awarded tenders: time allowed and repair period

Takes the date of the tender copy, so no dates are typed in. First used for the
copy of 2 Jan 2027. Free: a text search of KPPP files, no Gemini.

## Result, 2 Jan 2027 (run on the main Mac)
- 419 tenders: 381 have a time, 38 are blank (mostly scans).
- Of the 374 already on the site: 262 the same, 12 corrected, 62 found for the
  first time, 38 blank. All 45 new awards have a time.
- Cross-check: the other Mac read the same papers with its own rules
  (`tender_papers_p1/period_rules.py`). 64 of 64 in common agree.
- The site reads `2027-01-02/tender_periods.json` (`PERIODS` in `ped/build/build_site.py`).
  The 45 new awards are not on the site yet.
- Next copy: `run.py <date> targets`, `run`, and `again` after the search learns new wording.

## Why they are read again (2 Jan 2027)
- One notice often lists many works. The old search took the first period after
  the heading, which was often another work's.
- `ped/tender_period.py` now takes this tender's own row, or its contract data.
  When it cannot tell, it leaves a blank.
- The 126 December readings that came from contract data are kept.

## Test on 18 tenders that also have a signed agreement
- 15 match (two print "12 months" where the agreement says "365 days").
- 3 do not: the notice itself prints a different time (INDENT34, 68, 108).
  The signed agreement is the better source where we hold one.
- Working counts, not `NUMBERS.md` figures.
