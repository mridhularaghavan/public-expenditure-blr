# DESIGN.md — how the public site looks and behaves

Started 8 Nov 2026 on branch `redesign-2026-11-08`.
Reference: `docs/design/new-8-nov/PED_City_to_Ward.html` (the "city to ward" story page).
The previous design is kept on branch `archive/frontend-v1-2026-11-08`.
`DESIGN-LOG.md` keeps the history of past decisions. This file is the current rulebook.

## 1. What we want
- **Breathing room.** Lots of white space. One idea per screen.
- **Control.** The reader never sees everything at once. Detail opens on request.
- **Questions lead.** Each section answers a question a citizen has. It ends
  with the next question. This part comes from the v1 design.
- **Mobile first.** Design at 375 px wide first. Add columns only on wider screens.

## 2. Principles
1. **One section = one question.** A kicker, a heading that states the answer,
   one short paragraph, then one visual or one list.
2. **Big vertical gaps, small horizontal ones.** 72 px between sections on
   every screen size. 16 px side gutter on a phone.
3. **The heading carries the finding.** "Of every ₹100, schools and health got ₹2",
   not "Sector split".
4. **Progressive disclosure.** Summary first. "Show more", tabs or a
   step-through card for the rest. Never a wall of rows.
5. **Every number has a source line** under it, in small grey text.
6. **Explainers are links, not inline essays.** Keep them one tap away.
7. **Navigable.** Every long page has a contents list ("Jump to a question").
   The v1 site's weak point was getting lost; fix it here.

## 3. Tokens (taken from the reference)
### Colour
| Token | Hex | Use |
|---|---|---|
| `--k` | `#0E0F0F` | Text, primary buttons |
| `--k2` | `#3a3b37` | Body paragraphs |
| `--mu` | `#6b6d66` | Captions, source lines |
| `--ln` | `#d9d8d1` | Rules, borders |
| `--ln2` | `#ecebe5` | Soft dividers |
| `--pa` | `#f6f6f2` | Paper panels, zebra rows |
| `--y` | `#FEDA0A` | Highlight dot, key accent |
| `--y2` | `#FFF4B0` | Highlight background |
| `--blue` | `#2ACAD9` | Band background, own revenue |
| `--teal` | `#138f9b` | Links on light ground |
| `--green` | `#49B171` | Grants, positive |
| `--mustard` | `#F6A424` | Extraordinary items |
| `--pink` | `#E72463` | Emphasis text, warnings |
| `--rose` | `#F0858C` | Soft warning |

- Background is white. Light theme only (as in v1).
- Colour carries meaning in charts only. Text stays black or grey.

### Type
- Font stack: `"Segoe UI","Segoe UI Variable",system-ui,-apple-system,"Helvetica Neue",Arial,sans-serif`.
- Body 16–17 px, line height 1.6.
Ward page scale (from `docs/design/new-8-nov/MOBILE-WARD-DESIGN-INSTRUCTION.md` §5.4, agreed 8 Nov):
| Role | Phone | Desktop | Treatment |
|---|---:|---:|---|
| Ward name (H1) | 32–38 px | 40–52 px | 700, line height 1.1, -0.015em. Name only, no "ward" |
| Kannada name | ~60% of H1 | ~60% of H1 | 400, `--mu` |
| Section question (H2) | 26–30 px | 32–40 px | 700, line height 1.15 |
| Subsection (H3) | 19–22 px | 20–24 px | 650–700 |
| Headline figure | 26–30 px | 28–34 px | 700, tabular numerals |
| Body | 16–17 px | 17–18 px | 400, line height 1.6 |
| Button / filter | 14–16 px | 14–16 px | 600 |
| Kicker | 12–13 px caps, 0.12em, yellow dot | same | 700 |
| Caption / source | 12.5–14 px | same | 400, `--mu` |
- The 70–76 px hero size is for a city-level story opener only. Never on a ward page.
- Make levels with weight, measure, space and grey. Not with ever-bigger headings.

### Space
- Base step 8 px. Section padding 72 px top and bottom.
- Side gutter: `max(16px, (100vw - 1120px)/2)`. Content max 1120 px.
- Paragraph measure: about 60 characters.

### Shape
- Buttons: pill (`border-radius: 999px`), 12 × 20 px padding, min 44 px tall.
- Cards: white, 1 px border, hard offset shadow (the "Stage 1 of 8" card).
- Bands: full-width colour block for a story step (blue band).

## 4. Mobile-first rules
- Write base CSS for the phone. Use `min-width` media queries only
  (600 px, 960 px). The reference uses `max-width` (desktop first); we flip it.
- **No sideways-swipe charts.** Re-draw wide charts vertically on a phone
  (e.g. the income/spend flow becomes two stacked bar lists).
- **Tables become stacked cards** under 600 px. No four-column tables on a phone.
- Tap targets at least 44 px. Map zoom buttons too.
- Sticky header stays. On a phone it gets a menu button so sections are reachable.
- Maps: full width, max 45% of screen height on a phone, with a "list" alternative.
- Ward maps show ward polygons only. No road lines, no work pins. Caption:
  "Locations are available at ward level."

## 3a. Reference values used in `site/v2.css` (9 Nov)
Taken from the reference's own stylesheet, not re-invented:
| Part | Value |
|---|---|
| Kicker | 12.5 px, 700, 0.12em caps, grey, 10 px yellow dot |
| Section heading | clamp(26px, 3.2vw, 40px), line height 1.15; lede 17 px, 12 px below |
| Section padding | 72 px top and bottom, every screen size |
| Figures | one 1 px rule over the row; number clamp(22–32 px); label 13.5 px |
| Buttons and tabs | 1 px black outline pill; chosen tab black, count yellow |
| Tables | 14 px; 11.5 px caps headers; alternate rows `--pa` |
| Fine print | 12.5 px grey |
| City opener (/big) | H1 clamp(38px, 5.4vw, 76px). Ward page stays 40–52 px |
| Sankey (/big) | Reference drawing code (`site/sankey.js`). On a phone: two bar lists, no sideways scroll |

## 4a. Ward page layout (8 Nov)
- Opening block only: kicker, ward name, admin line, one "Change location"
  action, 2 × 2 figures, map with caption. Desktop: 1120 px frame,
  48% text / 52% map, 40 px gap, map 480–560 px tall, top aligned with kicker.
- Then a short old-ward caveat (full method on request).
- Then a 88–112 px pause (64–72 px on a phone), then "Public works in this ward".
- Tabs **Past · Ongoing · Upcoming** and sector chips sit with the works list.
  Ongoing = repair period running (a repair duty, not construction).
  Upcoming = awarded tenders; ward inferred from the tender's place list where possible.
- Download and Share come after the works list. One filled button at a time.
- Controls (8 Nov, second pass): time = quiet text tabs, underlined when chosen.
  Sector = chips on 600 px and wider (empty sectors hidden); one "Sector"
  select on a phone. Sort = a quiet "Sorted by" line above the list.
- Group headings: plain H3, a grey count line, one sentence. No icon tiles,
  no uppercase labels inside the list.
- Phone: work cards. Desktop: table. Job number only on desktop and in the work view.

## 5. Components to build
| Component | From | Note |
|---|---|---|
| Kicker + heading + lede | Reference | Section opener |
| Stat grid | Reference | Always 2 × 2. No box. Thin top rule per figure |
| Pill button (dark, light) | Reference | Main actions |
| Step card with Prev / Play / Next | Reference | "How one work gets paid for" |
| Colour band | Reference | Story step backgrounds |
| Ward picker (search + map) | Both | Search first, map second |
| Works list | v1 table | Stacked cards on phone, table on desktop |
| "Next question" link block | v1 | End of each section |
| Explainer link chip | v1 | Opens the explainer page |
| Source / review status line | v1 | AI-extracted, auto-checked, human-reviewed |

## 6. Keep from v1
- The question-led flow and explainers (DLP, ward schemes, uncertain placement).
- Ward page data: works, payments, contractor, completion, repair period.
- Timeline and Excel download with sources and review status.
- The map page ("works near a place").

## 7. Rules that do not change
- Numbers come only from `NUMBERS.md`. Quote ID and base.
- Never show WO-11, WO-12 or WO-13 documents.
- A fuzzy link is never shown as fact. Show method and confidence.
- The user's location is never put in a URL or stored.
