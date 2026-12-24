# PED — project context (details)
Read with `CLAUDE.md` (essentials). Facts, findings and decisions live here.

## Where the project stands — 5 Dec 2026 (labels checked 12 Dec 2026)
- **Which site a rule is for.** Rules below are for the live site unless
  marked *older site only*. Checked against the live site on 12 Dec 2026.
- **One site deploys from `main`** (details in `CLAUDE.md`, Git workflow):
  - **Live, shared with everyone:** https://public-expenditure-blr.vercel.app,
    from `web/`. Priya's 27 Nov design, filled with our data by
    `web/fill_ours.py` from `data/site/`.
  - **Older ward-first site:** https://public-expenditure.vercel.app,
    switched off in Vercel on 12 Dec 2026 (internal only; nobody had the link). Its code stays in the repo until the FAQs move to the live site; then it goes.
  - **Team wiki:** `/wiki` on the live site (`web/wiki/`), unlinked (12 Dec 2026).
  - **Ask about your ward (experimental):** footer link on the live site,
    answers from the ward pages' own data (`web/fill_ours.py` section 22,
    `web/api/ask.mjs`; needs `GEMINI_API_KEY_SITE` in Vercel) (12 Dec 2026).
- **On the site:** N12a works, N12 rupees crore, six sectors, 369 wards,
  bills to 31 Oct 2026. Quote these from `NUMBERS.md` by ID, never from here.
- **Build both sites and check them:** `python3 -m ped.build` (from `public-expenditure`).
  It never commits. Build as of `data/site/meta.json` "built" with
  `--as-of <date>` to change only what you meant to.
- **Checks:** privacy scan, meaning check (`ped/checks/site_summary.py`),
  `pipeline/check_numbers.py`, `pytest`. The same run on GitHub
  (`.github/workflows/checks.yml`). For a refactor, the golden build
  (`python3 -m ped.checks.golden_build`) must say "identical".
- **Code: one module per rule, in `ped/`** (architecture review, 5 Dec 2026):
  | Module | Owns |
  |---|---|
  | `config.py` | every path outside the repo (`PED_DATA_DIR`) |
  | `rules.py` | CONTEXT.md data rules: majority rule, bill dedupe, ISO dates, JSON repair |
  | `bills.py` | the one list of bill batches and the date they run to; read by the site and the team files (25 Dec 2026) |
  | `corrections.py` | all hand fixes in `data/corrections/` (cc, agreement, origin, amount) |
  | `evidence.py` | which paper wins for each event; the "own sanction" definition (N18) |
  | `sectors.py` | a work's sector, six rules in order |
  | `wards.py` | the ward key ("north-12") |
  | `reads.py` | extracted CSVs read once; field spellings |
  | `privacy.py` | slots and papers never published |
  | `crosswalk.py` | old ward (198/225/243) → 2025 ward, by polygon area; overlaps under 10 m wide excluded (xw-v2, 11 Dec 2026) |
  | `allocation.py` | where each rupee lands: ward share, city-wide office or unallocated (11 Dec 2026) |
  | `descriptions.py` | a work's display description: reuse, shorten or package; review status (11 Dec 2026) |
  | `schemas/` | rules a new pull must pass before use: stop or flag, one file per kind of data; bills first (16 Dec 2026, `docs/schemas.md`) |
- **Folder tidy-up:** plan and status in `docs/folder-structure.md`. Moves 1–2
  done; move 3: the 15 top-level build scripts moved to `ped/build/` on
  14 Dec 2026 (run as `python3 ped/build/<name>.py`; `python3 -m ped.build`
  unchanged). How to contribute: `docs/contributing.md`.
- **PED connector (MCP) for Claude:** `https://public-expenditure-blr.vercel.app/mcp`,
  behind Google sign-in and the invite list (`PED_ALLOWED_EMAILS`). Code in
  `web/api/mcp.mjs` and `web/api/_lib/`; local test version `mcp/server.mjs`.
  - **Call log (7 Dec 2026):** one row per tool call: time, signed-in email,
    tool, inputs, error, ms (`web/api/_lib/call_log.mjs`).
  - **The question is logged too (14 Dec 2026, Mridhula).** Every tool takes
    the person's latest question, word for word (`QUESTION` in
    `web/api/_lib/ped_mcp.mjs`), and the call log saves it beside their email.
    It is not used to answer. The connector now also reads work timelines (07)
    and documents (10).
  - Saved in Upstash `upstash-ped-chat`, list `mcp:calls`, last 10,000 calls.
    The live site's Ask page uses the same database (`chat:` keys). Also a
    `ped-mcp-call` line in Vercel Logs (short-lived).
  - Read it: `node mcp/read_call_log.mjs > calls.csv`, or a Google Sheet
    synced every 5 minutes by `mcp/call_log_sheet.gs` (read-only token).
  - The log holds team emails and their questions. Keep the CSV and the
    Sheet within the team.
  - **Ask page questions:** `mcp/ask_questions_sheet.gs` copies the live
    site's "Ask about your ward" questions (Upstash `chat:questions`; phones
    and emails masked before saving) into the same Google Sheet.
  - **Pilot ratings, remarks and photos (15 Dec 2026):** `mcp/pilot_sheet.gs`
    copies the pilot's history (Upstash `pilot:log`) into a "Pilot" tab of the
    same Google Sheet, one row per action, every 5 minutes. Read-only token.
  - **Pilot moderation (16 Dec 2026, Mridhula).** Comments and photos wait for
    a trusted editor (queue on `/account.html`; Approve / Reject, filter by
    type). Stars with a comment wait with it; stars alone count at once. A
    rejected comment takes its stars with it; the writer sees "Not approved".
    Trusted editors' comments and photos show at once. A work shows its
    average only from 3 counted ratings. Gemini marks abuse and translates
    Kannada for the moderator; it never decides. Kannada comments are allowed.
    Code: `web/api/_lib/pilot_store.mjs`, `remark_check.mjs`; test
    `tests/test_moderation.py`.
  - **Waitlist thank-you email (16 Dec 2026, Mridhula).** `mcp/waitlist_email.gs`
    runs inside publicexpenditure2026@gmail.com, checks Upstash
    `waitlist:emails` every 5 minutes (read-only token) and emails each new
    person once. Gmail allows about 100 a day; the rest wait. Chosen over
    Autosend (needs a domain we own) and a Gmail app password (a stored key
    to the whole inbox).
  - **"Report an issue" messages (16 Dec 2026):** `mcp/reports_sheet.gs`
    copies Upstash `report:issues` into a "Reports" tab of the same Google
    Sheet, every 5 minutes. Read-only token. Holds senders' emails.

## Current direction — set 31 Oct 2026
- **Next priorities: Mridhula's feature list (to come, 5 Dec 2026).** Replace
  this bullet with it. Until then, do not treat any idea as committed scope.
- **Done: the ward-first overhaul.** Both sites are ward-first and
  mobile-first. Exact road matching must not block showing a ward's records.
- Homepage entry points: **start with a ward** or **start with a question**.
  *Live site (12 Dec 2026): ward search and "Use my location" only; no
  question entry yet. The Ask feature is on an archive branch.*
  Explain old/current ward relationships and uncertain placement.
- Past works need completion evidence. Keep recorded payments visible even
  when completion is unknown. DLP is a repair obligation on a completed work,
  not evidence of construction in progress.
- Future works means **awarded works with their contractual duration**, not
  open tender notices. Show start dates only when supported by records.
- Keep the work timeline and Excel download, including sources and review
  status. Distinguish AI extraction, automatic checks and human review.
- **Data freshness — settled 31 Oct 2026; payments part updated 25 Nov 2026.**
  | Part | Source | How current |
  |---|---|---|
  | Past works (paid, completed, DLP) | Payments Excel + its documents; IFMS citizen page for 1 Aug – 31 Oct 2026 | **Ends 31 Oct 2026** (pulled 16 Nov 2026) |
  | Future works | Tenders **awarded**, plus the contractual duration printed in the tender/agreement documents | **As current as the preceding week** |
  - **Aug–Oct 2026 bills on the site (25 Nov 2026, Mridhula).** Bills
    1 Aug – 31 Oct 2026 are added **only for works already on the site**
    (`pipeline/pay_aug_oct26/site_bills.py`). Jobs first paid after July
    wait for a v2 list. 65 bills are held out: their job number is two works
    and the bill prints no ward map. Site label: "Bill data to 31 Oct 2026,
    as pulled 16 Nov". 1–7 Oct 2026 shows only 3 payments; not yet checked.
    Re-pull later to catch late-posted bills.
  - Past works = the frozen **2,133 road jobs** plus **parks and playgrounds**
    (`pipeline/parks_lakes/`). That is what we feature. A new payments file
    makes road list v2; never edit v1.
  - "Preceding week" applies **only** to awarded tenders and their duration.
    Source: Tendersir (award status and date) + KPPP tender files (duration),
    `pipeline/nit_period_awarded/`.
  - **Upcoming = awarded since the financial year began, 1 Apr 2026
    (Mridhula, 16 Dec 2026).** Replaces "awarded in the 6 months to the
    tender file date". Since 16 Dec 2026 the site reads the Tendersir copy of
    16 Dec (awards to 15 Dec), `pipeline/nit_period_awarded_dec26/`. Past
    works and B-SMILE (N13) stay on the 1 Nov copy. Each new copy must pass
    `ped/schemas/tenders.py`.
- **Ward-page decisions — 31 Oct 2026:**
  - Sectors: **Roads, Parks, Lakes.** Playgrounds skipped (no data).
    *Extended 8 Nov 2026:* the site covers six sectors: roads, parks, lakes,
    drains, streetlights, water (`ped/sectors.py`).
  - **No "construction in progress" section.** The only ongoing state shown
    is DLP: a completed work still under its repair obligation.
  - Awarded (future) works: show **by corporation** for now, not by ward.
  - Timeline CSV/Excel dump carries a **human-reviewed** column per
    field/event, beside AI-extracted and automatically checked.
  - DLP explainer: Claude writes it (`explainers/`).
- **Ward-page decisions — 8 Nov 2026 (override the 31 Oct ones above where they differ):**
  - Status tabs per ward: **Past · Ongoing · Upcoming** (the 8 Nov wireframe).
    *Live site order: Ongoing · Past · Upcoming.*
  - **Ongoing = repair period running** (DLP). Say plainly it is a repair duty,
    not construction.
  - **Upcoming = awarded tenders placed in the ward** where the tender's
    `placesJson` "Ward N" can be placed (scheme checked by place-name agreement,
    old → 2025 ward by area overlap). Marked *inferred*. Unplaced tenders stay
    corporation-level.
  - Design rules: `docs/design/DESIGN.md`, rewritten for the live site on
    12 Dec 2026. `docs/design/new-8-nov/` is older-site history.
- **Ward totals — 10 Nov 2026. *Older site only.* Replaced on the live site
  on 11 Dec 2026 (money split by area, below).** A ward's headline and
  sector totals count a work only when the ward holds **more than half** of
  the work's old ward (`ped/rules.py` `MAJORITY_PCT = 50`). Other works are
  listed with their **full package value**, labelled "not spending in this
  ward", and kept out of totals. 160 of 369 wards then show ₹0 at the top
  (e.g. Austin Town). Accepted: an empty headline is more honest than a
  package counted on three wards.
  - **17 Nov 2026 (*older site only*): those wards no longer lead with ₹0.** The rule above is
    unchanged. Where no work counts but works are listed (161 of 369 on
    17 Nov; internal count, not in `NUMBERS.md`), the page leads with what
    a resident can inspect: "N recorded works may relate to <ward>", then
    N potentially relevant works, 0 confidently placed mainly in the ward,
    and the full package value marked "Not <ward>'s spending total". The
    Past list is "Works connected to <ward>", split into "Mostly within
    today's ward — 0" and "From older wards that partly overlap — N".
    Wording is Mridhula's. Code: `site/views/ward.js` (`noneOwn`), older site.
  - **5 Dec 2026, live site, *replaced 11 Dec 2026*: works with 10% or more overlap are listed, not
    counted** ("List only", Mridhula). Below the ward's own works: "From
    older wards that partly overlap — N", with the full package value marked
    "not spending in this ward". Same 17 Nov wording. Totals unchanged.
    Threshold: `LIST_PCT = 10` in `web/fill_ours.py`. Then 1 ward of 369
    lists nothing (internal count, not in `NUMBERS.md`).
  - **11 Dec 2026, live site and connector: money split by area (Mridhula).
    Replaces the 10 Nov >50% count and the 5 Dec 10% list rule there.**
    - Each work's money is split between 2025 wards by the share of its old
      ward's area in each (`ped/allocation.py`, crosswalk `ped/crosswalk.py`,
      `data/crosswalk/METHOD.md`). No threshold decides money or listing.
    - A ward lists every work that gives it money: sorted by this ward's
      share. *Live since 12 Dec 2026: two groups, "Primary ward works" and
      "Additional works", each with a subtotal; 5 shown per group, then
      "Show N more works".* Each row keeps the work's
      full paid amount beside this ward's share. Work counts are never split.
    - Ward card (design A): "Primary ward attribution" (old wards that lie
      mostly in this ward) and "Additional estimated expenditure" (the rest),
      equal size; bar; % by value; the total in smaller text (live label:
      "Total attributed expenditure"); "How this is worked out". Both figures are estimates.
    - Overlap bands (full, near-complete, majority, secondary) are data only,
      for sort and filter. Never an eligibility rule.
    - City-wide office money is never split to wards. Money from the part of
      an old ward outside today's outline is "no ward we can use". Quote the
      split from `NUMBERS.md` N22–N22d.
    - **Narrow overlaps (xw-v2, 11 Dec 2026, Mridhula):** an old-to-new
      overlap under 10 m wide on average gets no money; its share goes pro
      rata to the old ward's other in-city pieces. Rows kept for audit.
      Replaces "narrow border strips are kept". Chosen after a sensitivity
      test (`data/crosswalk/METHOD.md`). No more threshold experiments.
    - **Wording (11 Dec 2026, Mridhula):** money is *attributed* to a ward, not
      spent in it. "Total attributed expenditure", "Works associated with
      this ward", "Associated works", "Estimated share attributed to this
      ward", "Areas/Streets mentioned in work descriptions". Ward card keeps
      Primary ward attribution / Additional estimated expenditure, plus her
      boundary note, the 10 m line and "How we calculate ward expenditure".
    - Site text at 8th-grade level (Mridhula, 11 Dec 2026).
    - The older site (`older-site/`, `build_site.py`, `data/ward_overlap.json`) keeps
      the >50% rule. It is switched off (12 Dec 2026), so only one set of totals is public.
- **City page "Who paid" section — 10 Nov 2026. *Older site only.*** Two columns: **By budget
  head** (left) and **Who asked for it** (right, from the sanction order).
  **Do not show who signed the sanction order.** It is procedural: seniority
  follows cost. The question that matters to a citizen is who can get a work
  ordered (citizens, elected representatives, the budget, engineers).
- **Find a ward, work page — 17 Nov 2026.**
  - *Older site only:* Find a ward is a **full-screen street map**, held to the 369-ward outline.
    It asks for location on load and centres on the reader. Radius steps
    200 m → 800 m → 2 km → 5 km list the wards the circle touches. Ward and
    corporation outlines are optional layers. Search on the map (ward,
    locality, address via OSM Nominatim) is the fallback.
  - **No corporation list** on that page. Map results show ward name, number
    and corporation only; "mostly here / partly" counts stay on the ward page.
  - Work timeline shows **durations**: start → completion, and repair period
    start → end. Arithmetic only, end day counted. Never set beside the time
    allowed (lateness stays deferred).
  - *Live site (12 Dec 2026): the standard work page shows only "Report an
    issue"; Sahaaya appears as text (1533), not a link; no "Add a photo"; it
    shows "Photos filed with the bills". The two-column work page has both
    links and "Add a photo".*
  - Work page has **two different report links. Keep both.** "Report an
    issue" = internal QA, mistakes on this site (Tally). "Report on Sahaaya
    (1533)" = the quality of the work itself (BBMP Sahaaya).
  - "Add a photo" opens an upload form. Photos are **reviewed before any
    appear**. Showing photos on the page needs a server and a moderation
    plan: a separate decision. "Photos coming soon" placeholder until then.
- Done: earlier versions are kept on `archive/*` branches (road-first
  31 Oct, frontend-v1 8 Nov, homepage-explore 10 Nov, ask-feature 16 Nov).
  The no-new-branches default in `CLAUDE.md` applies again.

## Extraction, internal wiki and publication workflow
1. Start with the source Excel dumps and their linked documents.
2. Extract document data with **Gemini**. Some extraction runs use the other
   machine when this machine has disk-storage constraints.
3. Bring those extraction outputs back onto this machine for integration and
   frontend work. Preserve source identifiers, provenance and extraction/check
   status so imports can be reconciled without duplicate or conflicting records.
4. Surface the extracted data in the **internal wiki**. It is the team's shared
   place to understand what was extracted, the source documents and fields,
   coverage, gaps and checks. It must also help a new maintainer catch up.
5. Support a **possible review/approval step before public publication**. The
   exact gate, reviewers and approval granularity are still to be agreed. Do
   not assume wiki visibility means human approval or automatic publication.
6. **Display descriptions before publishing (Mridhula, 11 Dec 2026).** Every
   extraction or new work list goes through this step before the public site
   uses it. Rule code: `ped/descriptions.py`.
   - Keep the official title unchanged. It is the evidence.
   - Each work gets a `display_description`, the label the site shows.
   - Reuse a title only when it is already concise and natural: under 100
     characters, 12 words at most, and no administrative wording (ward
     numbers, financial years, "surrounding area", "improvements to",
     "providing", order references, package names, office areas, "&").
     "Maintenance of Begur Lake" is the model. Spacing cleaned only.
   - Every other single-work title: write a description. Aim for 8–12 words;
     15 is the maximum, not a target.
   - Multi-work title: write a package summary and list its component works.
     Signals: "N works", a numbered or lettered list, a list of GO serial
     numbers, or one work clause repeated 3+ times. The word "package" alone
     does not make a multi-work title. Counts that add up (12 + 1 + 1 = 14)
     are not a flag.
   - Each package carries a component status: listed, not listed in the
     title, extraction failed, ambiguous, or possible duplicates. Never a
     blank without a reason.
   - Spell places as the official title does. Correct a spelling only from an
     authoritative place-name list; the generator never guesses.
   - When a summary names only some of many places, say so ("… and nearby
     areas").
   - Two works must not share a label. When nothing else in the title tells
     them apart, a package number or year may stay as the tie-breaker
     ("…, package 4", "… for 2024-25") (Mridhula, 11 Dec 2026).
   - Unclear, or a low-confidence summary: flag it for human review.
   - A generated description reaches the site only when `review_status` is
     `reviewed`. Hand edits go in a corrections file, never in regenerated output.
7. The public site consumes the records cleared for publication under the
   agreed process. Keep raw extraction separate from public-ready output.

## What the project is
Follow public money for **BBMP / GBA public works** in Bengaluru: roads
first, plus parks, lakes, drains, streetlights and water.
A citizen starts with a ward or a question and sees the works, payments,
contractors and proof documents. Road-level detail is secondary where reliable.
The older V1 scope was road works paid **2024 to Sep 2025**. It is historical,
not the scope of the November overhaul; see the current direction above.

## The three source workbooks (top level, as of 2026-07-30)
| File | Rows | What it is |
|---|---|---|
| `1. karnataka-tenders-*.xlsx` → `data/tenders.parquet` | 130,769 | KPPP tenders. Who was invited, who bid, tender value. |
| `2. payments-*.xlsx` → `data/payments.parquet` | 89,254 | Bill payments. Ward, zone, contractor, RTGS date. |
| `3. BBMP_job_codes_merged.xlsx` → `data/job_codes.parquet` | 54,032 | Works + their document lists. The spine. |

Other sources: BBMP portal PDFs (down since 5 Sep 2025), the `tendersir.pages.dev`
mirror by Vivek Matthew, and Road History PDFs.

## The older repo (history — not the live site)
`janaagraha-ped-workshop/` — two decoupled workstreams. The live site is `web/` in this repo.
Not on this Mac since 12 Dec 2026. On GitHub only.
- `data_backend/` — builds the data. `build_work_json.py` is the main pipeline.
- `dashboard/` — what citizens see. Reads `data_backend/json/works.manifest.json`.
- **The only contract between them is `data_schema.md`.** Read it before changing shapes.

## Key entities and IDs
- **`job_number`** (e.g. `115-23-000014`) = **primary key of a work**. Format: ward-FY-serial.
- **`ward_number` is meaningless without `ward_scheme`** (198 / 225 / 243 / 369 / special).
- **A `job_number` is NOT unique on its own.** Its ward part repeats across
  schemes, so one number can be two works. `149-23-000001` is Kaveripura
  (243, Govindarajanagar) and Varthuru (198, Mahadevapura). 1,688 of 63,714
  job numbers carry more than one paying office (DDO). Join on job number
  **plus office family**. An EE and their AEEs bill one work under one number
  (e.g. ddo259 + ddo267 + ddo488 = Govindarajanagar civil), so key on the
  family, not the single DDO. Found 28 Oct 2026, `out/ac166/`.
- **Bill files do not share `id`.** In `payments_live` it is a row counter.
  Deduplicate bills by content, with amounts cast to integers
  (`29764118.0` ≠ `29764118` as text).
- **`payments_live` drops bills with no RTGS date.** `bills-filtered-*.xlsx`
  keeps them. 33 of 229 Govindarajanagar road jobs are billed but not yet paid.
- **The payments `work_order_number` (`WO-000084`) is an IFMS counter, not the
  work order.** The real number is on WO-7 or the Road History sheet.
- **`tender_number`** (`BBMP/2020-21/OW/WORK_INDENT46586`) = KPPP key. Joins tenders.
- **`tender_notification_number`** (`BBMP/EE/BD/Tend-09/2022-23`) = BBMP internal. **Does not join KPPP.** Never confuse the two.
- `WORK_INDENT<n>` is a per-department counter, not a global id.

## Decisions already made
- **Superseded:** the 19 Sep 2026 road-centric decision. As of 31 Oct,
  the primary public browsing unit is the **ward**. Preserve work identities
  and source relationships; road/segment geometry is optional supporting detail.
- **Road membership belongs on the SEGMENT, not the work.** A work touches
  several roads. 19 of 19 pilot works did.
- Output is chunked JSON (max 10 MB per file) so plain Git works. No Git LFS.
- **All amounts are integers in rupees.** The old CityDocs DB is in lakhs — convert at ingest.
- Every derived link must carry a `method` and a `confidence`. Never show a fuzzy match as a fact.
- `tender: null` is **not** evidence the work never happened. Record `link_failure_reason`.
- Map works to tenders using the **tender indent number**, from the contract agreement or BoQ first.

## Current build state
Where the sites stand today: see "Where the project stands" at the top.

**Old pipeline (`janaagraha-ped-workshop`, `works.manifest.json`), history** —
8,203 works, 19,172 bills, 494,195 documents (53,934 placeholders). Tender
links 0. It predates the findings below.

**Road geometry (`data/roads.json`, built 29 Oct 2026, road-first site).**
Uses the section-3 street id. Supporting detail only since the ward-first overhaul: 847 works (737 on the v1 road list), 10,235 segments,
**6,663 roads** in 177 wards. Road identity: 1,110 by BBMP street id, 97
unconfirmed, 80 conflicting, **5,376 by geometry only**. 716 works span more
than one road. The review gate (`review_gate.py`) holds flagged jobs off.
Old 19-work pilot files (`roads_scale.json`, `pipeline/testset/`) are history.
- Open problem: geometry "roads" are stretches, not whole roads (6,663 for
  847 works). Snapping to a road network (Haji's or OSM) is the open option.

## Solved — do not re-derive these
- **The road-job list is frozen. Denominator = 2,133.** v1, 28 Oct 2026,
  `out/road_job_list/`. All 4,581 FY23–26 jobs in `payments_live` (bills to
  31 Jul 2026), one status each: Road 654, Mixed road package 1,479,
  Non-road 2,114, Unclear 334. **Road + Mixed = 2,133.**
  - Mixed stays in. A job is not dropped for also having drains, lights or buildings.
  - "Road" as an address ("drains at 5th Main Road") is not road work.
  - Replaces ~2,105 (old keyword filter, `build_targets.py`) and 2,135
    (13 Oct run; script lost, cannot be reproduced).
  - Never edit v1. A new payments file makes v2.
  - Not yet hand-checked: 118 address-only Non-road rows and 334 Unclear.
    541 job numbers have >1 office or ward scheme (`key_warning`); not split.
- **Road identity exists, and there is a rule for reading it.** The sheet
  prints Street ID **twice** and the two mean different things:
  - page-1 header = **every street in the ward**, up to 25. Ward context only.
    **Never use this as identity.** The old `works.json` did, and that is why
    road grouping did nothing.
  - section 3, Contractor Details = **one** street. That is the road.
  Cross-check it against the street inside `Segment_No`
  (`103/S-W0316/S12667`). Agreed 5 times out of 5 on the text-layer pilot
  PDFs. Accept the key only when both agree.
- **The sheet's street id names the work's PRIMARY road only.** Segments on
  the work's other roads have no id on the page. Recover those by geometry.
- **One PDF can hold several complete Road History sheets.** ~1 in 5. Split by
  sheet before extracting, or the later sheets are silently dropped.
- **Document types are free.** Every BBMP filename starts with a slot code
  (`WB-RH`, `WO-6`, `WO-4` …). It parses 99% of 132,288 files, no model and no
  downloads. Full table in `build_documents.py`.
- **All three old ward maps are on disk** (31 Oct 2026), in `data/wards_raw/`:
  198 (datameet 2012), 243 (datameet 2022), **225 (OpenCity "BBMP Final
  Wards Map – 2023", `opencity_BBMP_225_wards_2023.geojson`, raw KML in
  `opencity_225_dl/`)**, and 369 (OpenCity GBA 2025). The 225 map's `id` is
  the ward number: 208 of 208 ward names on 225-scheme road bills agree
  (14 differ by spelling only). Old → 369 must use area overlap, never
  name matching (name match placed only ~50% and hides splits).
- **Never publish slots WO-11, WO-12, WO-13.** Contractor PAN cards, GST
  certificates and trade licences — 16,583 files. A PAN card carries a photo
  and a date of birth. Contractor name and reg number stay; they are public.
- **DLP dates exist.** Page 2 of the same PDF prints *Defect Liability Period
  From* and *To*. Found on 83% of clearly-named Road History documents.
- **Estimates are reachable without the Agreement PDF.** The same page prints
  *Sanctioned Amount* in rupees (93% of bucket A).
- **A partial tender join works.** `Package-GRN-N` appears in both
  `work_description` (bills) and `description` (tenders). Match with
  `package\s*-?\s*GRN\s*-?\s*(\d+)` — spacing varies. Covers 12 jobs only.
- **Tender ward numbers are already extracted**, in `placesJson` (85%). Do not
  parse tender titles; that adds 58 rows over what the column already gives.

## Known uncertainties
- **The tender join: read WO-7 first. It links ~1 in 4 jobs.** Measured
  2026-10-19. WO-7 is the Work Order letter. Earlier work never tried it.
  | Method | Jobs tested | Linked | Rate |
  |---|---|---|---|
  | Filenames | 19 | 1 | 5% |
  | Contractor + ward + date | 19 | 0 | 0% |
  | `Package-GRN-N` match | not recorded | 12 | — |
  | Vision on WO-4 / WO-6 / WO-9 | 19 | 2 | 11% |
  | Text pass on WO-4 / WO-9 | 1,038 | 82 | 8% |
  | WO-7, 50-job pilot | 50 | 15 | 30% |
  | WO-7, full run | 1,029 | 220 (173 high conf.) | 21% |
  | **WO-7 + text pass** | ~1,029 | **253** | **~25%** |
  - WO-7 adds **+171 jobs** over the text pass alone. WO-7 and the text pass
    agree on 40 of the 49 jobs they both link.
  - WO-7 also gives the **work-order number** for 1,013 of 1,029 jobs
    (e.g. `EE/BG/WO/53/2022-23`). 1,720 distinct WOs. 19 of 50 pilot jobs
    have 2–4 work orders, so the register has one row per WO, not per job.
  - **WO-6 (Agreement) gives 0 WO numbers.** It prints the agreement number.
  - **Denominator caveat:** only 1,038 of ~2,105 road jobs (FY23–26) have a
    document list. Real reach is **~253 of 2,105 = 12%** of all road jobs.
    Measured on the old 2,105 list.
  - **Re-based on the frozen 2,133 (28 Oct 2026): 255 linked = 12%.**
    | Step | Jobs |
    |---|---:|
    | Road + Mixed (v1) | 2,133 |
    | Have a document list in `job_codes` | 1,001 |
    | Read by WO-7 | 1,001 (all) |
    | Linked to a KPPP tender (WO-7 ∪ text) | 255 (25% of read) |
    - 14 of the old 254 linked jobs left: they are drains, culverts, schools,
      horticulture. Correctly not road work.
    - The 52 jobs new to v1 were read on 28 Oct 2026 (74 WO-7 files, ~$0.06).
      15 linked; 51 gave a WO number. Targets: `out/road_job_list/wo_targets_new52.csv`.
      Pre-run outputs kept as `*.before-v1new52.*` in `out/wo_register/`.
    - **The ceiling is the document list.** 1,132 of 2,133 road jobs have none.
    - **Correction (17 Nov 2026): `job_codes` is not the only document list.**
      The bills file lists each job's papers too: `files` in `payments_live`,
      `source_document_urls` in `bills-filtered-*.xlsx`. All 2,133 road jobs
      have a listing there. Files sit at
      `https://accounts.bbmp.gov.in/vssIFMS/Files1/<file name>`. Our runs took
      targets from `job_codes` only, so papers for the 962 N4x jobs were never
      downloaded or read. Most list a WO-7, WO-6 and WO-9; few list a
      completion certificate or Road History. A listed file is not a file we
      hold. Source: "Crosscheck with Mridhulas Dataset.xlsx" (Downloads).
  - **WO-6 full read (29 Oct 2026) lifts it to 425 of 2,133 = 20%.** +170 jobs.
    The agreement prints the indent on 318 reads, the full KPPP number on 97.
    Confidence = KPPP winner vs signer: 123 high, 13 medium, 34 low (winner
    differs; not a fact). Agrees with WO-7/text on 65 of 87 overlaps.
    `pipeline/cc_wo6_all/tender_links_wo6.json`; key columns in
    `data/lists/extracted/*.csv` via `pipeline/export_doc_csvs.py`.
    Earlier "WO-6 gives 0 WO numbers" still holds; it gives tenders.
  - **WO-9 scan (31 Oct 2026) lifts it to 468 of 2,133 = 22%.** +43 jobs.
    622 scanned WO-9 files for the 388 unlinked jobs; 62 print an indent,
    43 match one BBMP tender. No contractor on a WO-9, so confidence =
    KPPP title vs bill description: 41 high, 2 low.
    `pipeline/wo9_scan/tender_links_wo9.json`. Page: `/wiki` (was `/internal`).
  - **Bills-file papers (17 Nov 2026) lift it to 735 of 2,133 = 34%.** This
    is `NUMBERS.md` N6, the current figure. Quote N6, not 468 or 22%.
    +267 jobs. `pipeline/bills_gap/tender_links_bills_gap.json`.
  - Scripts and outputs: `out/wo_register/wo_pilot.py`, `wo_full.py`,
    `work_order_register.csv`, `tender_links_wo7.csv`.
  - Still treat an unlinked work as unknown. Never imply it had no tender.
- **Earlier tender-join findings (19-work pilot, before WO-7).** 73 documents
  across `WO-4`, `WO-6`, `WO-9`:
  - **2 of 19 jobs linked.** `149-23-000001` -> indent 49172 (from WO-9),
    `155-23-000005` -> indent 54884 (from **WO-6, the Agreement**).
  - 62 of 73 documents are scans. The text layer yields **nothing** — do not
    plan a grep-based run.
  - `WORK_INDENT` appears in only **2 of 64** documents read by vision.
  - Page depth is NOT the reason. A second pass at 10 pages plus the last page
    re-read 23 documents more deeply, including ones of 74, 52 and 46 pages,
    and found **zero** additional indents.
  - What the documents print instead: the **BBMP notification number**
    (`EE(GRN)/TN/GL-16/2022-23`) in 39 of 64, contractor name in 41,
    agreement value in 30.
  - **The notification number does not join either.** The tender workbook
    holds only 96 such keys in 41,401 rows, and one notification covers a
    whole package family — `GL-10-01` through `GL-10-21`, 21 tenders.
  - Filenames give 1 of 19. Contractor + ward + date gives **0 of 19**.
- **Geometry gives a stretch, not a road.** BBMP records short disconnected
  pieces. Clustering will not produce "Vinayaka Layout Main Road" on its own.
  Landmark names group to **localities**, not roads. A road centreline network
  to snap to (Haji's, or OSM) is the open option.
- `placesJson` ward numbers carry **no scheme**. Infer from `publishedDate` and
  mark it as inferred, never as fact.
- Point-level locations from GPS burnt into site photos: ~57% yield in one test.
  Second test, 28 Oct 2026 (`out/ac166/alt_test/`): **EXIF GPS is gone** — 0 of
  2,690 images in BBMP photo PDFs. The **printed stamp, read by vision, pages
  1–8**, placed 10 of 16 works; 3 of 5 checkable works within 2 m of their Road
  History, 1 at 188 m, 1 at 813 m. The best option for works with no Road History.
- **Names do not place roads.** Bill description → OSM name: 13 of 68, median
  817 m (locality level). BBMP street names ("Om Shakthi Lyt 3rd Crs") → OSM
  street: 2 of 58, both wrong. Do not read estimates for road names to match OSM.
- **Completion Certificates are read** (29 Oct 2026, with the WO-6 run). 2,215
  files; 836 of 2,133 jobs have a completion date or final cost.
  `data/lists/extracted/02_completion_certificate.csv`.
- Measurement Book and Quality Control are classified but their **contents** are unread.

## Extraction rules learned the hard way
- **Placeholders exist in Kannada.** `kali.pdf` is ಖಾಲಿ, "empty". An English
  filter undercounts them. Also `Not App.pdf`, `LETTR.jpg`.
- A missing file returns an **Apache 404 page saved as `.pdf`** (~283 bytes).
  A file-size check does not catch it.
- **Deduplicate by SHA-256, not filename.** 12% of a 100-document sample were
  byte-identical duplicates.
- Never trust a text layer. Some are scanner OCR with mangled labels.
- Validate coordinates by arithmetic: distance between the two points must
  agree with the length printed on the same page. Never ask a model for its
  confidence.
- Skip documents whose filename says LETTER or is unclear — measured 0% yield
  across 34 such documents.
- **The hyphen between latitude and longitude breaks JSON two ways.** Models
  emit `13.04093905488-` (trailing) and `12.9491863-77.5219331` (fused pair).
  Repair both before parsing. A JSON number can never contain an internal
  hyphen, so neither repair can corrupt a good value.
- **`work_type` is a tick box.** "Others" means read `other_work` instead.
- **Place names: a consonant swap is a different place.** "Kundalahalli" ≠
  "Kundanahalli", "Ambalipura Kelagina" ≠ "Melina" (lower/upper lake).
  Merge spellings only on typos (letters dropped, vowel swaps). A plain
  similarity score merged both wrong pairs. `pipeline/parks_lakes/merge_lake_names.py`.
- **WO-9 lists a whole package.** Its asset names belong to other works too.
- **Never use `work_order_title` in `payments_live` to classify a bill.** On a
  contractor's bill it often carries the consultant's (DPR / PMC) work-order title
  for the same job. Classify by payee (`contractor_name`) instead. Found 31 Oct 2026.
- **Extracted dates are ISO (`YYYY-MM-DD`).** Parse with `format="%Y-%m-%d"`.
  `dayfirst=True` silently swaps day and month and wrecked an on-time count once.

## People
Ayush — road history lat-long. Sriram — geospatial overlay. Haji — digitized road networks.
Vivek Matthew — scraping.
