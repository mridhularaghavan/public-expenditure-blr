# Work page plan — 12 Dec 2026

The timeline is ours. It shows only what we read and checked.
BBMP's upload slots never decide what the page shows.

## Decided by Mridhula, 12 Dec 2026
1. **Steps across the top:** a step gets a tick only when our timeline has that event.
   Steps with no event in our timeline (Need, Design, Budget) stay on the strip, empty.
2. **Papers:** each paper sits at its step, but only once we have read the file and know what it is.
   - First a data job: read each file and record what it really is. Test a small batch first. Tell Mridhula the cost before the full run.
3. **Papers not yet read:** listed apart, under "Additional docs listed by BBMP, not verified".
4. **Every other section:** Mridhula marks keep or drop (table below). Nothing is removed without her OK.

## Sections on the work page today
Example page: job 107-23-000012. "Design" = the designer's 18 Nov or 27 Nov design.
The 28 Nov work page put these together from those designs.

| # | Section | Where it came from | What it shows today | The problem | Keep / drop |
|---|---|---|---|---|---|
| 1 | Title, contractor, status | Design | Short name, contractor, "Paid, completion not recorded" | — | |
| 2 | Official work description | Added 11 Dec (your rule: keep the official title) | The full official title | — | |
| 3 | "How long it took" (8 steps) | Design, 18 Nov | Ticks a step when BBMP filled an upload slot | Says "8 of 8" when we read only 1 paper | Keep, rebuild (decision 1) |
| 4 | What was done (road-layer picture) | Design, 18 Nov | A concrete-road drawing, guessed from the work's name | This job is a hall, cameras and roads; the drawing shows only a road | |
| 5 | Where | Design, filled with our ward split | Old ward and today's wards, by area share | — | |
| 6 | Worth knowing | Design, 18 Nov | Repair period end; "29 papers online" | The 29 is a count of uploads, not papers we checked | |
| 7 | What it cost | Design, filled with our bills | Total paid, number of bills | Same GST question as on the on-hold list | |
| 8 | Rating box ("Concept") | Design, 27 Nov | Star rating, "Today / Later" | A concept only; no ratings exist | |
| 9 | Photos filed with the bills | Design, 18 Nov | Before / During / After buttons | Labels come from BBMP's upload slots; files not checked | |
| 10 | What happened, in order | Our timeline (project notes: keep the work timeline) | Dated events with source and who checked | Ours. The steps and papers will follow it | Keep |
| 11 | Understand it: "How this surface works" | Design, 18 Nov | General explainer on road layers | Rests on the same guess as row 4 | |
| 12 | Understand it: "What if something is wrong" | Design, 18 Nov; your 17 Nov decision | Who must fix it; Sahaaya and "Report an issue" links | You decided to keep both report links | |
| 13 | The papers + What we could not find | Design, 18 Nov | Papers named by upload slot; list of what we did not read | Names come from the slot (job code certificate shown as "Tender papers") | Keep, rebuild (decisions 2–3) |
| 14 | Share on WhatsApp ("Coming soon") | Design, 18 Nov | A button that does nothing yet | — | |
| 15 | Beta banner, "Data Sources", "Back to the tenders" | Design, 27 Nov | Top bar | "Back to the tenders" on a work page may be the wrong label | |

## Trial page for job 107-23-000012 — approved by Mridhula, 12 Dec 2026
- Page: `web/trial/107-23-000012.html` (+ its Excel). Built by `pipeline/trial_work_page/build.py`.
- Order: title, actions (Download Excel, Share, Rate "coming soon", Add a photo), official description as one bullet per work, our note, fact cards, where the money came from, steps across, our timeline below it (with sources, time between events, bill bars), BBMP documents found, not verified, report links.
- Steps: "BBMP filed papers for N of 8 steps. N are in our timeline. The other N are filed but not verified." Three looks: in our timeline / paper filed, not verified / no paper filed.
- Approved wording: the note, its source line, "Not in our timeline yet" (now "Paper filed, not verified" / "No paper filed"), the documents lead line, "after the step before", the "Linked" tender card, "Budget head on the BBMP payment records."
- Agreement and work order dates were read by AI from the scans on 12 Dec 2026; not checked by a person.
