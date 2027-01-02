# DESIGN.md — how the live site looks and behaves

**Rewritten 12 Dec 2026 with Mridhula.** This is the rulebook for the live site,
https://public-expenditure-blr.vercel.app (files in `web/`, built by
`web/fill_ours.py`). It started from Priya's 27 Nov design.

- `styleguide.html` (same folder) shows these rules as a page. Rebuild it with
  `python3 docs/design/build_styleguide.py` after a rule changes.
- `DESIGN-LOG.md` keeps the history. The 8 Nov rulebook this file replaces is
  summarised there.
- Where the site does not yet follow a rule, the rule says **"Site: not yet"**.
  The rule wins. Fix the site, not the rule.
- Not covered yet, on purpose: explainers and section-question headings.
  Mridhula will decide when to add them.

## 1. What we want
- **Breathing room.** White space. One idea at a time.
- **Control.** Summary first. Detail opens on request ("Show more", a fold).
- **Phone first.** Design at 375 px wide first, then add columns on wider
  screens. *Site: not yet* — the live CSS is desktop first (`max-width`
  queries). Write new CSS phone first (`min-width`), and move old CSS over
  when a page is reworked.

## 2. Colour
Yellow is our colour.

| Token | Hex | Use |
|---|---|---|
| `--y` / `--yellow` | `#F8CE4F` | Page-top band, highlights, "in our timeline" step circles |
| `--y2` / `--butter` | `#FFF7C7` | Note boxes (Reviewer's Note) |
| `--k` / `--ink` | `#0E0F0F` | Text, outlines, filled buttons |
| `--k2` / `--ink-2` | `#33352F` | Body paragraphs |
| `--mu` / `--muted` | `#5C5F57` | Captions, source lines |
| `--ln` / `--line` | `#E2E1DA` | Rules and box borders |
| `--pa` / `--paper` | `#F5F5F1` | Paper panels |
| `--pink` | `#E72463` | Link underline, warnings |
| `--blue`, `--teal`, `--green`, `--mustard`, `--rose` | see `web/index.html` `:root` | Charts and map only |

- Cream page background (`#FCFBF4`); cards, boxes, buttons and forms are white.
  Light theme only.
- Text stays black or grey. Other colours carry meaning in charts and maps.
- Links: black text, pink underline.
- No new colours without Mridhula's OK. (12 Dec: a teal money block was tried
  and removed.)

### Colours before 31 Dec 2026 — how to go back
Mridhula changed these on 31 Dec 2026, from raredays.com. To go back, edit
`web/fill_ours.py` and run it.

| What | Now | Before | Where to change it |
|---|---|---|---|
| Yellow | `#F8CE4F` | `#FEDA0A` | Section 32: swap the two codes. Also 248,206,79 → 254,218,10 |
| Page background | cream `#FCFBF4` | white `#FFFFFF` | Section 33: remove `CREAM` and `CREAM_INDEX` |
| Top bar | yellow | white `#FFFFFF`, thin grey line | Section 33: remove `YELLOW_BAR` |
| Ward section headings | 01, 02, 03 and a thin line | no number, no line | Section 33: remove `NUMBERED` |
| Ward names | heavier letters (thickened Elizeth) | Elizeth 400, thin | Section 33: remove `HEAVY_NAME` |

## 3. Type
- **Text:** Raleway (Google Fonts), 400–800.
- **Big titles:** Elizeth serif (embedded in the page), 400.
- **Body text: 16 px**, line height about 1.55. *Site: not yet* — 15 px today.
- Make levels with weight, space and grey, not ever-bigger headings.

Sizes (the agreed 8 Nov scale, `new-8-nov/MOBILE-WARD-DESIGN-INSTRUCTION.md` §5.4):

| Role | Phone | Desktop | Treatment |
|---|---:|---:|---|
| Page title (ward name, work title) | 32–38 px | 40–52 px | Elizeth 400, line height about 1.1 |
| Section heading (H2) | 26–30 px | 32–40 px | 700, line height 1.15 |
| Subsection (H3) | 19–22 px | 20–24 px | 650–700 |
| Headline figure | 26–30 px | 28–34 px | 700, tabular numerals |
| Body | 16 px | 16–18 px | 400, line height 1.55–1.65 |
| Button / filter | 14–16 px | 14–16 px | 600–700 |
| Kicker | 12–13 px | 12–13 px | 700, caps, 0.12em |
| Caption / source | 12.5–14 px | 12.5–14 px | 400, muted |

*Site: not yet* — page titles go up to 56 px today.

## 4. Shape
- **Boxes and cards: rounded corners, 14 px.** *Site: not yet* on home and
  ward pages (square today); done on work pages.
- **Card shadow: a hard offset shadow**, `6px 6px 0` black, as in the 8 Nov
  reference (`PED_City_to_Ward.html`). *Site: not yet* — no shadows today.
- **Buttons:** rounded rectangles with a 1.5 px black outline. One filled
  (black) button for the main action in a block, such as "Report an issue".
- **Back buttons: one look everywhere** (Mridhula, 16 Dec 2026). A white
  button with the black Phosphor left arrow (fill weight), no words. The
  words ("Back to the ward page") stay as its hover label and screen-reader
  label. Code: `BACK_ARROW` in `web/fill_ours.py`.
- **Borders:** 1 px light grey (`--line`). No heavy black borders on boxes
  (Mridhula, 12 Dec).
- **Bands:** the yellow band at the top of a page holds the title.

## 5. Space and width
- Base step 8 px. 16 px side gutter on a phone.
- Content width about 1,180 px on desktop.
- Paragraph measure about 60–75 characters.

## 6. Phone rules
- Tap targets at least 44 px.
- No sideways-swipe charts or tables. Stack them.
- Two-column pages become one column. Say the order for each page (below).

## 7. Pages

### Top bar — the same on every page (Mridhula, 16 Dec 2026)
**The most basic rule on the site.** "Public Works Bengaluru" and the top bar
sit in exactly the same place, at the same size, on every page. Moving from
one page to another must never make the bar jump.

- **Every page** means every public page: home, ward, work, sign-in
  (`/login`), privacy, and any page added later.
- **One bar, one source.** The bar is written once, in `web/fill_ours.py`
  (section 24 `NAV` and its styles). Other pages copy it from there
  (section 25 for the work page, section 26 for sign-in and privacy). Never
  hand-write a header on a new page.
- **Same parts, same order:** beta note on top; then the site name on the
  left; then Data sources, Report an issue, Sign in on the right. "Change
  ward" is added on a ward page only. On a phone the links fold into "Menu".
- **Same place:** the bar's column is the page's 1,180 px column plus a
  16 px side padding (1,212 px). So the site name lines up with the page
  text at every width. The page keeps room for a scrollbar
  (`scrollbar-gutter: stable`), so a short page does not shift sideways.
- **Checked by a test:** `tests/test_top_bar.py` fails if any page's bar
  differs. A new page must be added to that test.

### Home
- Title, "Use my location", ward search, and a city map of bills paid per ward.
- The map may show main roads, metro, railway and lakes as reference layers.

### Ward page
- Opening: ward name, corporation, the older wards it is made of.
- Tabs: **Public expenditure / Ward information**, then **City Corporation /
  BWSSB**, then **Ongoing · Past · Upcoming**.
- Ward card (11 Dec, design A): "Primary ward attribution" and "Additional
  estimated expenditure", equal size; bar; "Total attributed expenditure".
- A short section list (Ward overview, Tenders in your ward, Roles and
  responsibilities, Get your needs in the budget). *Open:* it is built but
  hidden; whether long pages need one is not yet decided.

### Work page (12 Dec 2026, every work)
Two columns on desktop.

| Left (main) | Right (side) |
|---|---|
| Official work description, no border. Bullets for a package's works. | **Where the money came from**: budget head, plain line. No colour block. |
| Buttons: Download Excel · Share · Rate · Add a photo | Facts card, no heading: amount paid, contractor, tender, who asked for it, completion, repair period. Each has a source line. |
| **Reviewer's Note**, only where a person wrote one (pale yellow box) | |
| **How long it took**: 8 step circles, then our timeline with icons | |
| **BBMP source documents**: folded, grouped by kind, "not verified" | |
| **Something wrong on this page?** box with a black "Report an issue" button; Sahaaya link under it | |

- **The timeline is ours.** A step is filled only from an event we read. A
  BBMP upload slot never ticks a step.
- Step circles have 3 looks: yellow = in our timeline; solid outline = paper
  filed, not verified; dashed = no paper filed.
- Each event shows its date, time since the step before, source link and how
  it was checked (AI / rule / person). Bills get a bar sized to the largest.
- Download Excel is made in the browser: sheet 1 timeline, sheet 2 BBMP
  documents not verified.
- Phone order: description, buttons, note, money, facts, steps and timeline,
  documents, report.
- The right column does not stick while scrolling (it is taller than a screen).

## 8. Rules that do not change
- The top bar is the same, in the same place, on every page (§7, "Top bar").
- Numbers come only from `NUMBERS.md`. Quote the ID and base.
- Never show WO-11, WO-12 or WO-13 documents.
- A matched link is never shown as fact. Show the method and confidence.
- The user's location is never put in a URL or stored.
- New site wording needs Mridhula's OK. Plain words, 8th-grade level.

## 9. Open questions
- Section list on long pages: keep, show or drop? (Example: the ward page is
  11 phone screens tall.)
- The reference's offset shadow comes with a 2 px black border. With light
  borders, does the shadow still look right? Try on one page first.
