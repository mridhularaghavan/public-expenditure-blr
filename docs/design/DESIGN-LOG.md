# Design log

Every UI/visual decision made on this project, pulled from git history.
One line per interaction; the commit hash is there if you want the full
reasoning (`git show <hash>`).

## Phase 1 — first prototype (18 Sep 2026)

| Date | Commit | What changed |
|---|---|---|
| 18 Sep | `5711936` | First map: 19 works, clickable segments, a detail card |
| 18 Sep | `53421b8` | Switched basemap to OpenStreetMap — names local areas Esri doesn't |

## Phase 2 — road-first rebuild (19 Sep, early)

| Date | Commit | What changed |
|---|---|---|
| 19 Sep | `6873d53` | Rebuilt around the **road**, not the work order — the citizen's actual question |
| 19 Sep | `204f6a6` | Added the contract layer: agreed value next to sanctioned value |
| 19 Sep | `9417c44` | Completion certificates read and shown |

## Phase 3 — the design system (19 Sep)

| Date | Commit | What changed |
|---|---|---|
| 19 Sep | `c53821d` | First bento layout + first favicon (road + marker, navy/orange) |
| 19 Sep | `fb4daf3` | Collapsed three duplicate views of a road into one map + one panel |
| 19 Sep | `a58a27e` | **frontend-design skill pass** — stripped AI-generated tells (tracked-out eyebrows, middle-dot strings, system font, tinted black), introduced asphalt/paper/graphite/marking/survey palette, Archivo variable type |
| 19 Sep | `44a3741` | Brought back bento surfaces + timeline spine after the strip-down; fixed wording on liability ("stopped being answerable" → explains the consequence) |
| 19 Sep | `b6b222f` | **Formal design system defined**: `design-tokens.css` + `styleguide.html`. Monochrome (one red, reserved for one meaning). Serif (Source Serif 4) because this is a record, not a dashboard |
| 19 Sep | `806845c` | Design system applied to the map itself — zero literal colours/sizes left in `style.css` |

## Phase 4 — scale-up (19 Sep)

| Date | Commit | What changed |
|---|---|---|
| 19 Sep | `8718cae` | Scaled 19 → 63 works, 16 wards |
| 19 Sep | `01607e6` | Contract + completion money on the map for the wider set |
| 19 Sep | `d2bf0cb` | Made the map map-first (search/filters float over it, not beside it) |
| 19 Sep | `5262f74` | **Re-skinned as a printed register.** Palette sampled from a municipal atlas: cream paper `#F7F6F0`, navy ink `#101920`, terracotta (worked twice), teal (still liable). Instrument Serif for names, Work Sans for body/numbers |
| 19 Sep | `bceff77` | Renamed `alias` → `typed` — a misspelling used for search must not read as an alternative name |
| 19 Sep | `be0880f` | Completion certificate surfaced on the card, directly above liability (declared finished, then the clock starts) |

## Phase 5 — wording and trust (20 Sep, morning)

| Date | Commit | What changed |
|---|---|---|
| 20 Sep | `93050fc` | Normalised free-text fields (zone, ward, contractor) so search stops missing things over capitalisation |
| 20 Sep | `7b08463` | Fixed road naming — landmarks were winning ties over actual road names by read order |
| 20 Sep | `0b267e7` | Budget head and instalment breakdown added to the card |
| 20 Sep | `e5f63bb` | Second tranche of works recovered from a stash |
| 20 Sep | `8b07f53` | **Stopped implying waste the record doesn't show** — "paid for again" → neutral wording; "Where the money came from" → "Budget head" |

## Phase 6 — this session (20 Sep, afternoon)

| What changed | Why |
|---|---|
| Favicon redrawn in the site's own ink/paper palette | Old one was navy/orange — off-system since the monochrome redesign |
| Budget Head redesigned: `P3075` as a compact code chip, official wording split into a quiet metadata line, the synthesized "chose this work" sentence dropped | It read as an editorial claim sitting above the actual source text, not a calm key/value fact |
| Multiple works on one road now connected by a single vertical pipe with a node per work | Was a stack of bordered sections; read as unrelated entries instead of one history |
| Fixed a real bug found along the way: the "…cut off" truncation note (on names the payments sheet cuts at 20 characters) had no styling at all and rendered as plain black text | `.cut` was used in two places with no matching CSS rule |


## Phase 7 — the 8 Nov rulebook (older site), replaced 12 Dec 2026

The first `DESIGN.md` (8–9 Nov, branch `redesign-2026-11-08`) set rules for the
older ward-first site (`site/v2.css`). Full text: `git show b9d1063d:docs/design/DESIGN.md`.
Summary of what it said and what became of it:

| 8 Nov rule | 12 Dec decision |
|---|---|
| Phone first, `min-width` queries | Kept |
| System font (Segoe UI) | Replaced by Raleway + Elizeth serif (live site) |
| Body 16–17 px | Kept: 16 px |
| Ward type scale (§5.4) | Kept for all page titles |
| Pill buttons | Replaced by rounded rectangles (live site) |
| Hard offset shadow on cards | Kept |
| Blue band for story steps | Replaced by the yellow page-top band |
| Teal links | Replaced by black links with a pink underline |
| Ward maps: outlines only, no road lines | Replaced: home map has roads, metro, railway, lakes |
| Ward tabs Past · Ongoing · Upcoming | Now Ongoing · Past · Upcoming, under two more tab rows |
| "Jump to a question" contents list | Open question |
| Explainers as links; section-question headings | Left out for now |
| Step card with Play, "next question" block, explainer chips | Not on the live site; dropped |

## Phase 8 — work page rework (12 Dec 2026, live site)

| Date | Commit | What changed |
|---|---|---|
| 12 Dec | `0c78429f` | Two-column work page tried on job 107-23-000012 only |
| 12 Dec | `a5713852` | Reviewer's Note (with the CC camera question), buttons under the description, rounded corners, plain money block, black "Report an issue" button |
| 12 Dec | `810ac822` | The new layout on all 4,246 work pages; Excel made in the browser |
| 12 Dec | — | `DESIGN.md` rewritten for the live site with Mridhula |

---
*Generated 20 Sep 2026. Re-run `git log --all --no-merges --reverse --pretty=format:'%ad|%h|%s'` to extend it.*
