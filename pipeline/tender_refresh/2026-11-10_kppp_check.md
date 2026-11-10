# Tender mirror vs KPPP — check of 10 Nov 2026

## The mirror
- Source: Vivek Matthew's tendersir copy of KPPP,
  `https://pub-37c5c5d356924d7d80e254639d875a14.r2.dev/tenders/tenders.parquet`
- File last modified: **Sun 1 Nov 2026, 23:45 GMT**.
- Saved as `data/tenders_2026-11-01.parquet` (outside git). 132,676 tenders.
- Newest tender published: 1 Nov 2026, 12:03. Newest award: 31 Oct 2026.
- Earlier copies we hold: 19 Oct, 29 Oct.

## KPPP spot-check (by hand, after Mridhula passed the CAPTCHA)
Search: category **Works**, status **Published** (open for bids), one search per body.
Pages read through the portal's own search screen. No API calls outside the page.

| Body | Open works tenders | Published 2–8 Nov | Published before 2 Nov | After 8 Nov |
|---|---:|---:|---:|---:|
| West City Corporation | 52 | 51 | 1 | 0 |
| East City Corporation | 32 | 32 | 0 | 0 |
| South City Corporation | 26 | 20 | 0 | 6 |
| Central City Corporation | 15 | 15 | 0 | 0 |
| North City Corporation | 13 | 7 | 2 | 4 |
| B-SMILE | 10 | 0 | 10 | 0 |
| GBA | 0 | 0 | 0 | 0 |
| **All** | **148** | **125** | **13** | **10** |

- **The 125 tenders published 2–8 Nov are not in the mirror.** The 13 published
  before 2 Nov are (checked: e.g. BWCC OW/805, BNCC OW/685-686, BSMILE FL/41-43).
- Not counted: tenders published 2–8 Nov that already closed or moved on,
  Goods and Services tenders, and awards made 2–8 Nov. The real gap is larger.
- Examples: West re-called Kumbalagodu crematorium (BD/732 CALL-2) and Ganesha
  playground (OW/733 CALL-2) on 7 Nov; North re-called its three recalled
  arterial-road tenders (RD/335-337 CALL-2) on 9 Nov.

## Full pull, 29 Oct – 8 Nov (10 Nov 2026)
- File: `data/kppp_works_2026-10-29_to_11-08.csv` (outside git). 134 works
  tenders, one row each. Fields: tender number, department, location, status,
  published, bid closure, work category, tender type, inviting, title.
- Search: category Works, **all 10 statuses**, five corporations + GBA + B-SMILE.
  Results come newest first; paging stopped once dates went before 29 Oct.
- Copied out of the page in two parts and checked against a fingerprint
  computed in the page (135 lines, 39,017 characters, hash 2389994519).
- Status: 130 open for bids, 2 closed, 2 under evaluation, **0 awarded**.
- Against the mirror (1 Nov copy): 9 of 134 are in it, all published 29 Oct –
  2 Nov. **125 are not.** No tender was published on Sun 8 Nov.
- The mirror has 9 tenders in the window that this pull lacks. All are
  services tenders (`SE` numbers), outside the Works search.
- Not in the pull: estimated value, award date, bidders. The search list does
  not show them.

## KPPP cannot be an automatic fallback
The public tender search sits behind a CAPTCHA. We do not solve or get round
CAPTCHAs, so KPPP is a manual spot-check only: a person passes the CAPTCHA,
then the search runs in the browser pane.

## Note for Vivek (draft)
> Hi Vivek — the tendersir `tenders.parquet` was last updated Sun 1 Nov
> (newest tender published 1 Nov). KPPP already shows at least 125 open works
> tenders from the five Bengaluru city corporations published 2–8 Nov.
> Could you refresh it? We pull it every Sunday for the PED weekly update.
> Is there a schedule we can plan around? Thanks!
