# Mobile ward experience — design instruction

**Agreed on:** 8 November 2026  
**Status:** Direction for the next design. This is not an instruction to change the data or make unsupported location claims.  
**Visual authority:** The proportions, whitespace and typographic hierarchy of `PED_City_to_Ward.html` are the model to follow. The current Vercel ward screen is the before-state, not the visual reference.  
**References:** `PED_City_to_Ward.html`, the Plum Bengaluru health map, the current Vercel app, the screenshot comparison and the two mobile wireframe discussions from 8 November.

## 1. What we are designing

The product should help a resident answer a simple question:

> “My neighbourhood is dug up. What recorded public work is happening around me, why does the record say it is happening, and who is responsible?”

The experience begins with a place, not with a citywide dashboard. A resident can search for an address, landmark or ward, or use their current location. The product then shows the public works recorded for the relevant wards.

The product may explain what the official records say. It must not claim that a particular visible road excavation was caused by a particular work unless the evidence supports that connection.

## 2. Fixed boundaries

These are hard constraints for the design.

### 2.1 Mobile first

- Design the base experience for a phone approximately 375–390 px wide.
- The phone layout is not a compressed desktop layout.
- Tap targets must be at least 44 px high.
- Do not require sideways scrolling to read charts or work information.
- Every map must have an equivalent list view.

### 2.2 Multi-sector from the beginning

- The first available sectors are **Roads, Parks and Lakes**.
- The structure must allow up to seven sectors without redesigning the navigation.
- Use one common work-summary pattern across sectors.
- Sector-specific information may appear inside the detailed work view.
- Adding sectors must not add more columns to the mobile work list.

### 2.3 Ward-level location only

- Do not draw road segments as if individual works have been confidently located.
- Do not place work pins at approximate road locations.
- Maps should show ward polygons, the searched location and the set of included wards.
- Every relevant screen should make the location limit understandable in plain language: **“Locations are available at ward level.”**

### 2.4 Location search is a way to find wards

- A typed location or current location centres the map and identifies the relevant ward.
- An expanding area may be used to include additional wards.
- A radius does not prove that an individual work is within that exact distance.
- If kilometre controls are used, label them honestly: **“Show wards touching: 500 m · 1 km · 2 km.”**
- Report the result as **“Recorded works in wards touching this area,”** not **“works within 2 km.”**
- The user’s location must not be stored or placed in the page URL.

### 2.5 Plain, light and calm

- Use a white or very pale background.
- Do not use the dark map treatment from the radius reference.
- Use large areas of white space to separate questions and stages.
- Use colour as a signal, not as decoration.
- Avoid a wall of cards, a dense dashboard and decorative motion.
- Do not make the ward name the loudest object on the entire screen.
- Do not place all statistics, caveats, actions, status controls and sector controls in one dense block.
- Follow the HTML reference’s editorial hierarchy: quiet context, clear place name, supporting description, restrained figures, map, then a generous pause before the works section.

### 2.6 Evidence and uncertainty remain visible

- Preserve the current product’s sources, payment information, timelines and review status.
- Show the summary first and disclose administrative detail after the user opens a work.
- A missing record does not prove that no work happened.
- A ward-level record does not prove the cause of a specific visible disruption.

## 3. What the product can and cannot answer

### It can answer

- Which wards are relevant to the searched place.
- Which public works are recorded for those wards.
- The sector, stated purpose, status, amount and responsible parties in the record.
- What the source documents say and how confident the product is in the connection.

### It cannot automatically answer

- Which exact road segment a work belongs to.
- Whether a particular hole, barricade or excavation was caused by a particular recorded work.
- Whether a work is physically inside an exact radius when only its ward is known.
- Whether no work occurred merely because no matching record was found.

## 4. Core experience

The experience should move through five questions in this order:

1. **Where are you looking?**
2. **Which wards are included?**
3. **What is the overall picture?**
4. **What was paid for, and to whom?**
5. **What does the record say about this particular work?**

Each section should answer one question. Do not show all detail at once.

## 5. Visual authority, proportions and typography

The HTML reference is successful because it does not give every element equal visual force. The current Vercel page feels louder because the ward name, boxed statistics, explanation, download actions, time filters, sector filters and map all compete inside the first view.

The redesign must reproduce the reference’s hierarchy, not merely add more margin to the current composition.

### 5.1 Overall desktop frame

- Use a centred content width of approximately **1120 px** on desktop, matching the HTML reference.
- Do not stretch the ward content across the full browser width.
- Use at least **32 px** side space before the content reaches the viewport edge; allow the centred margins to grow on larger screens.
- The ward introduction should use two balanced columns: approximately **48% text and figures / 52% map**, with a **40 px** gap.
- The map should feel like half of the opening composition, not like a thumbnail attached to a large text panel.
- Align the top of the map with the beginning of the ward identity block, not with the statistics or explanatory paragraph.

### 5.2 Opening-screen proportions

The first desktop view should contain only:

1. Quiet organisation and navigation.
2. Ward identity and administrative context.
3. One clear location or ward-changing action.
4. Four restrained headline figures.
5. A ward-level map and short legend.

Move long explanations, overlap methodology, downloads, sharing, status controls and sector controls below this opening composition. They should not compete with the answer to “Which ward am I looking at?”

### 5.3 Ward-name treatment

The ward name must be confident but relaxed.

- Desktop ward name: **40–52 px**, fluid within that range.
- Phone ward name: **32–38 px**.
- Weight: **700**, not extra-bold or black.
- Line height: approximately **1.08–1.15**.
- Letter spacing: slightly tight, approximately **-0.01em to -0.02em**.
- Keep the name to a maximum of two lines. Long names should wrap naturally; they must not shrink the rest of the page or overflow.
- Do not add “ward” to the main heading when it is already stated in the kicker or administrative line. Prefer **“Raja Kempegowda”** with **“Ward 1 · Bengaluru North”** nearby, rather than making **“Raja Kempegowda ward”** one oversized sentence.
- The Kannada name should sit beside the English name when space allows, or directly below it on a phone. It should be approximately **55–65%** of the English heading size and use a muted text colour.

The ward name should not use the large 70–76 px editorial hero scale. That scale is reserved for a city-level story opener, not a working ward page.

### 5.4 Typographic hierarchy

Use this hierarchy consistently:

| Role | Desktop | Phone | Treatment |
|---|---:|---:|---|
| Ward name | 40–52 px | 32–38 px | 700, tight but not compressed |
| Main section question | 32–40 px | 26–30 px | 700, line height about 1.15 |
| Subsection heading | 20–24 px | 19–22 px | 650–700 |
| Headline figure | 28–34 px | 26–30 px | 700, tabular numerals |
| Body / place description | 17–18 px | 16–17 px | 400, line height 1.55–1.65 |
| Button / filter | 14–16 px | 14–16 px | 600 |
| Kicker | 12–13 px | 12–13 px | 700, uppercase, 0.12em spacing |
| Caption / source / legend | 12.5–14 px | 12.5–14 px | 400, muted |

Do not solve hierarchy by making headings continually larger. Use weight, line length, spacing and muted colour to create levels.

### 5.5 Statistics

The four headline figures should follow the HTML reference.

- Display them as a quiet **2 × 2 grid** in the text column on desktop and on the phone.
- Do not enclose all four figures in one rounded card.
- Do not place an icon before every label.
- Give each figure a thin top rule, the number, then a short explanatory label.
- Let the labels wrap to two lines where needed.
- Use at least **24 px** between columns and **24–32 px** between rows.
- A figure should be prominent because it is well placed and easy to read, not because it is oversized.

### 5.6 White space and vertical rhythm

Use the reference’s 8 px spacing rhythm, but apply it with restraint:

- Header height: approximately **60 px**.
- Top of ward composition: **64–80 px** below the header on desktop; **32–40 px** on a phone.
- Kicker to ward name: **8–12 px**.
- Ward name to administrative description: **12–16 px**.
- Description to primary location action: **16–24 px**.
- Location action to figures: **28–36 px**.
- Between the end of the ward composition and “Public works in this ward”: **88–112 px** on desktop; **64–72 px** on a phone.
- Standard major section padding: approximately **72 px**.

White space must separate questions. Do not use large blank areas inside a component merely to make it look premium.

### 5.7 Map treatment

- The map should occupy roughly half of the desktop opening composition.
- Give it enough height to recognise the ward shape without zooming; approximately **480–560 px** on a large desktop is appropriate.
- On a phone, use the full content width and keep the map to approximately **40–50% of the visible screen height**.
- Use a light base map, a clear dark ward boundary and one restrained selected-ward fill.
- Do not show road-history lines or work dots when their placement is uncertain.
- Keep the legend directly below the map and set it as caption text.

### 5.8 Controls and actions

- Do not place two rows of large pill controls immediately below another row of action buttons.
- Status controls belong with the works section, not in the ward identity block.
- Sector controls belong directly above the works list.
- Download and share are secondary actions. Place them after the main ward summary or in a compact actions menu; do not let them interrupt the reading sequence.
- Use one strong filled action at a time. Other controls should be quiet outlines or text links.

## 6. Layout example A — find works around a place

This is the mobile entry and area-selection view.

```text
┌──────────────────────────────┐
│ Public Works Bengaluru    ☰  │
├──────────────────────────────┤
│ What’s happening around you? │
│                              │
│ [ JP Nagar              🔍 ] │
│ [ Use my current location ]  │
│                              │
│ [All] [Roads] [Parks] [Lakes]│
├──────────────────────────────┤
│                              │
│       LIGHT WARD MAP         │
│                              │
│        ┌─────────┐           │
│     ┌──┤ selected│──┐        │
│     │  │  ward   │  │        │
│     └──┴────●────┴──┘        │
│           location           │
│      · · radius · ·          │
│                              │
│ Show wards touching:         │
│ [500 m] [1 km] [2 km]        │
│                              │
│ Results use ward-level data  │
├──────── RESULTS SHEET ───────┤
│ JP Nagar and 3 nearby wards  │
│ 48 recorded works            │
│                              │
│ Roads 32 · Parks 9 · Lakes 7 │
│                              │
│ Why are roads being dug up?  │
│                              │
│ ┌──────────────────────────┐ │
│ │ Road work                │ │
│ │ Stated purpose of work   │ │
│ │ JP Nagar ward            │ │
│ │ Status · Amount          │ │
│ │ Ward-level location only │ │
│ └──────────────────────────┘ │
│                              │
│ [ View all recorded works ]  │
└──────────────────────────────┘
```

The numbers above are layout examples, not approved product data.

### Behaviour

- On a phone, results appear in a draggable bottom sheet over or below the map.
- On a wider screen, the same results may appear in a panel beside the map.
- The map shows selected and included wards, not individual works.
- Sector controls filter the results without changing the map’s level of precision.

## 7. Layout example B — ward summary and works

The calm ward section in `PED_City_to_Ward.html` should be the foundation of the ward view. Preserve its hierarchy and white space, but change the table into work cards on a phone.

```text
┌──────────────────────────────┐
│ Public Expenditure       ☰   │
├──────────────────────────────┤
│ WARD 29 · CENTRAL CITY       │
│                              │
│ Austin Town                  │
│ ಆಸ್ಟಿನ್ ಟೌನ್                 │
│                              │
│ Shanthinagar constituency    │
│ C.V. Raman Nagar zone        │
│                              │
│ [ Change location ]          │
├──────────────────────────────┤
│ 24                 ₹72.19 cr │
│ recorded works     paid      │
│                              │
│ 3                  0         │
│ being paid         repairs   │
│                    due       │
├──────────────────────────────┤
│                              │
│       LIGHT WARD MAP         │
│                              │
│       Austin Town ward       │
│       shown as one area      │
│                              │
│ Locations are available     │
│ at ward level               │
│ [ View map larger ]          │
│                              │
├──────────────────────────────┤
│ PUBLIC WORKS IN THIS WARD    │
│                              │
│ What was paid for,           │
│ and to whom                  │
│                              │
│ [Past 21] [Ongoing 3]        │
│ [Upcoming 0]                 │
│                              │
│ [All] [Roads] [Parks] [Lakes]│
│                              │
│ ┌──────────────────────────┐ │
│ │ ROADS        ● Paid      │ │
│ │                          │ │
│ │ Comprehensive development│ │
│ │ of roads, drains and     │ │
│ │ footpaths…               │ │
│ │                          │ │
│ │ Paid              ₹25.28cr│ │
│ │ Contractor       Lokesh R│ │
│ │                          │ │
│ │ [ View work details → ]  │ │
│ └──────────────────────────┘ │
│                              │
│        generous space        │
│                              │
│ ┌──────────────────────────┐ │
│ │ Next recorded work       │ │
│ └──────────────────────────┘ │
└──────────────────────────────┘
```

The values and names above demonstrate the layout inherited from the reference. They must be replaced by verified product data.

## 8. How the desktop table changes on mobile

Do not squeeze the desktop table onto a phone and do not make it horizontally scrollable.

### Keep visible on every mobile work card

- Sector
- Work name or stated purpose
- Status
- Amount paid
- Contractor, when available
- Ward-level location note

### Reveal after the user opens the work

- Job number
- Tendered amount
- Sanctioned amount
- Payment details
- Timeline
- Source documents
- Review status and confidence notes

On desktop, retain a proper table when there is enough width because comparing rows and financial columns is useful. The desktop table and mobile cards must represent the same underlying information.

## 9. Required responsive behaviour

### Phone

- Stack ward identity, statistics, map and works vertically.
- Show two statistics per row.
- Keep the map below approximately half the visible screen height.
- Use work cards instead of table rows.
- Allow the status and sector controls to wrap cleanly rather than shrinking their text.
- Keep substantial vertical space between the ward summary, map and works question.

### Desktop

- Ward identity and statistics sit in the left half of the opening composition; the ward map occupies the right half.
- Use the HTML reference’s approximately 1120 px centred frame and 40 px column gap.
- The works list may use a table.
- Keep the same question-led sequence and generous spacing.
- Do not fill the wider screen merely because space is available.

## 10. How the current design should change

1. Replace the dashboard-first opening with a location-first question.
2. Replace road-line mapping with selected and included ward polygons.
3. Treat the map as a way to establish geographic context, not as proof of precise work locations.
4. Introduce shared sector controls for Roads, Parks and Lakes, with room for four more sectors.
5. Preserve the current app’s factual depth but move detail behind deliberate actions.
6. Reduce the ward-name scale and remove “ward” from the heading when the nearby context already supplies it.
7. Replace the current wide text-heavy opening with the reference’s balanced text-and-map composition.
8. Replace the single boxed statistic strip with an unboxed 2 × 2 figure grid using thin top rules.
9. Move the long old-ward overlap explanation below the opening ward composition. Show a short caveat first and let the full method open on request.
10. Move download, share, time status and sector controls out of the opening block. Reintroduce each control beside the content it changes.
11. Use the spacious ward header and question-led works heading from the HTML reference.
12. Keep the desktop comparison table, but transform each row into a readable work card on a phone.
13. Put the most useful resident information first; move administrative identifiers and full financial detail into the work view.
14. State uncertainty beside the relevant map or work, not only on a separate methodology page.
15. Keep the whole interface light, quiet and easy to scan.

### Current versus required hierarchy

| Current Vercel pattern | Required pattern |
|---|---|
| Oversized ward-name sentence | Pared-back place name with ward context in a kicker or metadata line |
| Text area dominates; map is secondary | Balanced two-column composition with the map at roughly half width |
| Four figures inside one rounded strip | Four unboxed figures in a quiet 2 × 2 grid |
| Long caveat inside the opening view | One short caveat, with method disclosed on request |
| Download, share and filters compete immediately | Actions appear beside the content they affect |
| Many large pills at once | One control group at a time |
| Dense first viewport | Ward identity and map first; works begin after a clear pause |

## 11. States the design must include

- Location permission accepted or refused.
- Typed place found, ambiguous or not found.
- One ward selected.
- Several wards included by the expanding area.
- No matching recorded works.
- A large number of matching works.
- A sector with no results.
- Work with incomplete payment, contractor or status information.
- Loading, data error and map unavailable.

Use honest empty-state language. For example:

> “We found no matching recorded works for these wards. This does not prove that no work happened here.”

## 12. White-space rule

The quality to preserve from the HTML reference is its pacing, not a fixed amount of blank space.

- One section answers one question.
- Give the ward name room to breathe.
- Keep the four headline figures unboxed and understated.
- Let the map have one clear purpose.
- Begin the works section only after a visible pause.
- Do not display every available field until the user asks for it.

On a phone, white space should make the sequence calm without forcing the resident to scroll through empty screens.

## 13. Visual acceptance checks

Before accepting a desktop ward design, confirm that:

- The ward name no longer overpowers the map.
- The map occupies approximately half of the opening composition.
- The four figures are unboxed and readable as two rows.
- No more than one primary action appears in the ward identity block.
- The first viewport does not contain both status controls and sector controls.
- “Public works in this ward” begins after an obvious visual pause.
- A reader can identify the ward, understand the four headline facts and recognise the mapped ward shape without scanning a dense control panel.

Before accepting a phone design, confirm that:

- The ward name fits naturally at 32–38 px without clipping or forced abbreviation.
- Kannada and English names remain visually related.
- Figures remain a 2 × 2 grid unless an unusually long translation requires a single column.
- The map is usable without taking over the entire first screen.
- Work information uses cards rather than a compressed or sideways-scrolling table.
- The order remains identity → figures → map → works.

## 14. Before implementation

- Confirm that the data can reliably assign every included record to a ward and sector.
- Confirm the final wording and behaviour of the kilometre controls. If the radius cannot be explained clearly, replace it with **This ward · Nearby wards · Wider area**.
- Use verified values and definitions from the project’s approved data documentation.
- Test the first design at 375–390 px before adding the desktop arrangement.

