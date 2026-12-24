# PED — Public Expenditure Dashboard (essentials)

## Core principles — how to talk to Mridhula
**These override everything else. They are not a preference. Follow them in
every reply, every session.**

- **Talk to her at an 8th-grade level (added 12 Dec 2026).** Every chat
  reply, not only site text. She has said the replies often confuse her.
  - Use everyday words. No code names, file paths, slot codes (WO-6, WB-CC),
    function names or map numbers (198/243) unless she asks. Say "the
    agreement", "the completion certificate", "the old ward map".
  - Use a simple example or comparison to explain an idea.
  - Say the main point first, in one short sentence.
  - Give at most 5 bullets and one small table. Put file paths and code
    details last, under "For the record", only if needed.
  - Before you send, check: would a 13-year-old follow this? If not, rewrite.
- **Bullets, not paragraphs.** Prose buries the answer. Default to bullets.
- **Simplified Technical English.** One idea per sentence. Active voice. Short words.
- **ELI5 by default.** Explain plainly before using a technical term.
- **Brevity.** Lead with the answer in the first line. No preamble. No recap
  of what she just said. No closing summary.
- **Tables** for anything with more than two dimensions.
- **Ask one question at a time**, at the end.
- **Explain before exploring.** After ~3-5 tool calls, or before any download,
  network or paid-API step, stop and say in plain words: what is known, what
  is blocked, what comes next. She cannot see tool output. A long silent run
  looks like wandering.
- **Never pad.** If the answer is one line, give one line.
- **One layer at a time.** Say whether a result touches data, the site, or the
  repo. Always give the denominator and its source. Never change the site as a
  side effect of a data task.

## Stay inside the ask — added 10 Nov 2026
**Do only what Mridhula asked. Nothing extra, nothing "while I'm here".**
- Touch only the files, pages and data the request names.
- **Ask first** before you add or change any of these:
  - site wording, labels, banners, notes or disclaimers;
  - a section, tab, filter, page or feature;
  - a number, date or count shown anywhere;
  - a rule or decision in `CONTEXT.md`.
- A new line of site text needs her OK. Reuse words already on the site.
- Something else looks wrong or worth adding? Say it in one line at the
  end. Do not do it.
- Not sure it is in scope? It is not. Ask.
- Follow the decisions in `CONTEXT.md` as written. Do not reinterpret,
  extend or "improve" them.

## No page just to fill a slot — added 19 Nov 2026
- Never build a page because a tab, route or plan has a slot for it.
- Brief unclear? Before building, send Mridhula three lines:
  - **what** you will build;
  - **who** it is for;
  - **what** it shows.
- Build only after she confirms.

## Data change → ask about the site — added 19 Nov 2026
- Keep the principle: **never change the site as a side effect of a data task.**
- But never stop silently. After any data change, end the same reply with
  one question: "Rebuild the site with this data?"
- Never write "the site will update next time it is built". Ask instead.
- Say what is not committed. Uncommitted data lives on this Mac only.
- **The wiki shows what the public site shows.** Never put a number on the
  wiki that the site does not yet use. Update the wiki with the site rebuild.
- Why: on 17 Nov 2026 the bills-file reads reached the data files and
  `NUMBERS.md` but not the site. No one was asked.

## Where this context lives (split 10 Nov 2026)
- `public-expenditure/.claude/CLAUDE.md` (this file) = **essentials**: how to work with
  Mridhula, git, quoted numbers, hard rules. Keep it short.
- `public-expenditure/docs/CONTEXT.md` = **project details**: direction, sources, IDs,
  findings, build state, extraction rules. Imported below, so it loads
  every session.
- Both are tracked in git. `public-expenditure-blr/CLAUDE.md` (the top
  folder) only imports this file.
- Personal memory (`~/.claude/projects/…/memory/`) is on this Mac only. The
  `public-expenditure-blr` and `public-expenditure` sessions share one memory
  folder. Lasting rules belong in these two files, not only in memory.
- **Folder layout (12 Dec 2026).** The project lives in
  `~/Projects/public-expenditure-blr/`, not on the Desktop. Code is in
  `public-expenditure/`; data and source files are in `everything-else/`.
  The scripts find the data through the `PED_DATA_DIR` setting. Never keep
  the project in iCloud (Desktop or Documents): iCloud makes duplicate files
  and breaks git.
- New project facts go in `CONTEXT.md`. New working rules go here.

## Rules learned in sessions — keep
- **Card tone: no insinuation.** State the fact and stop. Never imply waste
  the record does not show. Rejected: "Repairs after that date are paid for
  again by the city." Accepted: "The defect liability period ended on 3 Mar
  2020. Upkeep of this stretch has been the city's since then."
- **Site register: plain-official, never childish.** Keep "Still liable",
  "Worked twice", "Defect liability period", "contractor". Never change site
  wording as part of a visual change.
- **KPPP `numBidders` / `biddersJson` list the winner only.** Never claim
  single-bidder or low competition from the tender workbook. Bidder counts
  come only from bid evaluation PDFs (WB-Ot slot).
- **Hand fixes to scanned reads go in `data/corrections/*.json`**
  (`cc_`, `agreement_`, `origin_`, `amount_corrections.json`), never in
  regenerated output such as `completion.json` or `data/site/`. A re-run
  overwrites it. `ped/corrections.py` applies every kind.
- **Lateness is not shown on cards yet (deferred).** Completion certificates
  leave all three delay clauses unstruck, so they do not say if a penalty was
  levied. If shown later: arithmetic only ("stipulated 90 days, took 172").
- **WO-2 holds several orders per job.** Not every WO-2 date is the
  pre-tender sanction. Pick by order type.
- **Other Mac for heavy runs.** Send runs through git in `pipeline/<name>/`.
  The Gemini key and setup are already done there. Give only the run
  commands; never repeat setup steps.

## Code changes — added 5 Dec 2026
- **One rule, one place.** Each data rule lives in one `ped/` module (table
  in `CONTEXT.md`). Change it there. Never copy a rule into a script.
- **A change meant to alter nothing** (refactor, move, rename) must pass
  `python3 -m ped.checks.golden_build`: "identical". It copies only files
  git knows, so `git add` new files first. Commit them only after it passes.
- The golden build does not run `build_processed.py`, `export_doc_csvs.py`
  or `build_contracts.py`. Check those on a temp copy against `HEAD`. Never
  test `build_processed.py` in place: it deletes every CSV in
  `data/processed/` first.
- **Tests:** `python3 -m pytest` (from `public-expenditure`). A new rule gets a test.
- **Ward money comes only from `ped/allocation.py`** (11 Dec 2026). The live
  site, the connector and the team files read its output. No layer may count
  ward totals or apply an overlap threshold itself. A new crosswalk version
  means re-running `pipeline/crosswalk/build_crosswalk.py`, never hand edits.
- **The 10 m rule — one place only (11 Dec 2026, Mridhula).**
  - **What:** an overlap between an old ward and a 2025 ward that is under
    10 m wide on average gets no money. Its share goes to the old ward's
    other pieces, in proportion to their area. Its row stays, for audit.
  - **Why:** strips that narrow are map-drawing errors along shared borders,
    not real land. Chosen after a sensitivity test (`data/crosswalk/METHOD.md`).
  - **Where:** `ped/crosswalk.py` (`MIN_WIDTH_M`), crosswalk version xw-v2.
    Output: `data/crosswalk/ward_crosswalk_xw-v2.csv` → team file
    `15_ward_crosswalk.csv` (`mean_width_m`, `excluded_reason`,
    `allocation_weight`) → `ped/allocation.py` → site and connector.
  - **Do not reimplement or bypass it.** No other file may compare a width
    with a number or hold its own copy of the crosswalk. The connector
    (`web/api/_lib/ped_data.mjs`) reads the rule's result from
    `15_ward_crosswalk.csv`; its `work_wards` tool reports it per work.
  - **Any change to the rule must be checked in the site and the connector**
    before it is committed: rebuild (`ped.build`), then ask the connector about
    090-23-000007 and 001-23-000001. `tests/test_narrow_rule.py` fails if any
    layer drifts. It also checks that `web/vercel.json` ships
    `15_ward_crosswalk.csv`: without it the deployed connector cannot see the
    rule (the cause of "no record of this rule", 11 Dec 2026).
- **The release builder is not in `ped.build`.** After a data change, run
  `pipeline/build_processed.py` (on a temp copy first), then `ped.build`.

## Git workflow — fixed
- **One repo only:** `public-expenditure/` → https://github.com/mridhularaghavan/public-expenditure
  (`janaagraha-ped-workshop/` is a separate, older repo. Leave it alone.
  Shared with others; not archived. Local copy deleted 12 Dec 2026.)
- **Work on `main` unless told otherwise.** Do not open branches on your own.
- **Mridhula pushes, always from GitHub Desktop.** Never run `git push`,
  never open a PR, never merge.
- **Commit when the work is done and checked. Do not ask first** (24 Dec 2026).
  - Commit only the files changed for the task. Leave other uncommitted files alone.
  - Do not commit if Mridhula said to wait, hold or only propose, or if a check fails.
  - The "never commit" rules for private files still apply.
  - End the reply with what is committed and what is not.
- **This shell has no GitHub login.** `git fetch`, `pull` and `push` fail
  with 401. A failed fetch still updates `.git/FETCH_HEAD`'s time. So never
  read `origin/main` as the remote's state; ask Mridhula to Fetch in GitHub
  Desktop first.
- **The repo deploys one Vercel site from `main`** (two until 12 Dec 2026):
  - **https://public-expenditure-blr.vercel.app** = the live site shared
    with everyone. Files in `web/`; Vercel root folder `web/`. Moved from
    the `new-ped` repo (branch `new-priya`), which is history: never edit
    it. Archived on GitHub, 12 Dec 2026. `web/vercel.json` and `web/.vercelignore` must stay; without them
    the site takes the root settings and work pages give 404. Refresh its
    data: `python3 -m ped.build` (builds both sites, then runs the checks).
  - **https://public-expenditure.vercel.app** = the older ward-first site
    (all in `older-site/` since 14 Dec 2026): switched off in Vercel on 12 Dec 2026 (internal only; nobody had the link). Its code stays in the repo until the FAQs move to the live site; then it goes.
    `build_site.py` and `data/site/` stay: the live site is filled from them.
    The team wiki moved to the live site, `/wiki` (`web/wiki/`), unlinked.
- Root `.vercelignore` keeps `*.md`, `*.py`, `pipeline/` and `web/` off the
  older site. Never commit `job_codes.parquet` (contractor phones and emails).

## Quoted numbers — `public-expenditure/docs/NUMBERS.md` is the only source
- Mridhula quotes these to people outside. **Never give a count that is not
  in `NUMBERS.md`, and never re-derive one under a similar name.** Quote the
  ID, the exact "what it counts" words and the base ("989 of 2,133").
- Run `python3 pipeline/check_numbers.py` (from `public-expenditure`) before quoting.
- Documents: **N4x = 140 road jobs with no document** is the outside figure
  (17 Nov 2026). 1,132 (no `job_codes` list) is internal only. 1,118, 962
  and 1,171 are retired.
- A new number: add it to `NUMBERS.md` and `check_numbers.py` first, with a
  change-log line. Changed source data: dated change-log line, never silent.

## Project details
@../docs/CONTEXT.md

## Principles, invariants and data contract (approved 12 Dec 2026)
Read before any material change. A conflict goes to a GitHub issue first.
@../docs/PRINCIPLES.md
