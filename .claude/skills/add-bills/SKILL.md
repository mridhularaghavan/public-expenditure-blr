---
name: add-bills
description: Add a month of BBMP bills to the Public Expenditure site, from pull to commit, in one request. Use when Mridhula says "add the December bills", "add this month's bills", "update the bills", or says "reading done" during such an update. Bills only; not for awarded tenders.
---

# Add a month of bills

Approved by Mridhula, 25 Dec 2026. Based on the November 2026 update
(commits 074314cf, 6a700283, 4db96b53, 4784d68a).

**She says:** "Add the December bills." That counts as her yes to every step
below, including the site rebuild and changing the "bills up to" dates.
Do not ask again between steps. It is not a yes for any other task.

## Steps

| Step | What to do |
|---|---|
| 1. Get | Pull the month's bills, plus the month before again to catch late ones. Compare them with Vonter's copy. |
| 2. Check | Run the bill rules. A broken bill stops everything. An odd one goes in, but list it for her. |
| 3. Sort | Split the bills into works already on the site and new works. Set aside any bill that could belong to two works. |
| 4. Read | List the unread papers for roads, parks and lakes. Write the steps for the other Mac. |
| 5. Rebuild | Update the site, team files, numbers sheet and wiki together, including the "bills up to" dates. |
| 6. Test | Run all the checks and the click check. Look at a few changed pages on phone and laptop. |
| 7. Finish | Commit, then send the short report. |

New works are added automatically, as for November 2026.

## The money test
The city total must go up by exactly the value of the new bills.
November 2026: Rs 9,248 cr - Rs 8,927 cr = Rs 321 cr = Rs 60 cr (known works)
+ Rs 261 cr (new works). Compare in whole rupees, not crore.

The team's bills file must pass the same test: every work's bills add up to
its total, and all of them add up to the city total (`tests/test_bills.py`).
In November 2026 this file was missed: 395 bills, Rs 321 cr.

## Stop and ask only if
- a bill breaks a rule, or the money test fails;
- a check still fails after you try to fix it;
- the site needs new wording, beyond changing a date;
- a file has to be downloaded, or reading the papers would cost over $5.

Never loosen a rule, a check or a test to make it pass.

## What Mridhula does
1. Pushes the reading list, then starts the reading on the other Mac.
2. Pushes from that Mac when it is done, pulls here, and says "reading done".
3. Pushes the finished site.

After step 4, commit the reading list, give her the run commands, and wait.
Go on to step 5 only when she says "reading done".

## The report
Bills added, money added, new works, bills set aside and why, anything odd.
Say what is committed and what is not. Plain words, 8th-grade level.

## For Claude: where things are
Run everything from the repo root. Read these before you start.

| Step | November's code to follow |
|---|---|
| 1 | `pipeline/pay_oct_nov26/pull.py` (one day per request; longer spans timed out) |
| 2 | `ped/schemas/bills.py`, `docs/schemas.md` |
| 3 | `pipeline/pay_oct_nov26/site_bills_nov.py`, `pipeline/pay_nov26_new/kit.py jobs` |
| 4 | `kit.py targets` and the README in both folders; `run_nov26.py`, `run_new.py` |
| 5 | `pipeline/export_doc_csvs.py`; `ped/bills.py` (add the new batch and `BILLS_TO` here, once: the site and the team files both read it); `ped/build/build_site.py` (`NEW_WORKS`); `web/fill_ours.py` (`bills_to` check); `pipeline/build_processed.py` (temp copy first); dates in `data/datapackage.json` and `pipeline/build_data_md.py`, then run that script; `python3 -m ped.build`; `docs/NUMBERS.md` with `pipeline/check_numbers.py`; `web/wiki/` |
| 6 | `python3 -m ped.build --check-only`; `npm run click-check` |

- **First run only:** November's scripts have their dates typed in. Make them
  take a month instead of copying them again. Rerun them for November to
  prove the result is unchanged before you use them for a new month.
- Earlier months must stay on the site. Add the new month; do not replace
  November's bills or new works.
- Our own pull missed 28 November bills that Vonter's copy had. Do not skip
  the comparison.
- BBMP sometimes pays one bill in two parts. Count it once, on its first
  payment date.
- One job number can be two works. Use the bill's own ward map to tell them
  apart. If it matches neither, set the bill aside.
- Vonter's copy holds contractor phones and emails. Keep it outside the repo.
  Never read those columns. Never list WO-11, WO-12 or WO-13 papers.
- Commit only the files this update changed. Never push.
