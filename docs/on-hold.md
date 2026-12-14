# On hold — to revisit

Questions we parked on purpose. Nothing here is decided.
Add a line when something is parked. Move it out when it is decided.

## Parked 14 Dec 2026

### 9. Next-phase spec: interview in progress
- Method: write a detailed plan, have Claude interview Mridhula one question at a time, then make clickable mockups.
- **Answered so far:**
  - Q1. Who comes first? **Residents first, then ward reps / ward committees.**
- **Q2, parked: what is the one thing a resident should be able to do that they cannot do well today?**
  - A. Find the work on *my street*, not only my ward. Hard: road locations are patchy.
  - B. "This road is broken. Is the contractor still liable, and who do I tell?" Medium: repair-period dates exist for many works.
  - C. Understand my ward's money at a glance. Easy: the data is already on the site.
  - D. See what is coming next in my ward. Medium: tender-to-ward placement is a guess.
  - Claude's suggestion: **B**. It turns the site into something a resident can act on, and it helps ward reps, who get these complaints. Mridhula: "this is good". Not yet chosen.
- **Next:** pick up from Q2, then go on to the core flow, then mockups.

## Parked 12 Dec 2026

### 1. Do the bill amounts include GST?
- A tender's portal value leaves out GST. The tender papers add 18% GST on top.
  - Example: job 107-23-000012. Portal value ₹93.14 lakh. Tender papers ₹110 lakh.
  - Same 1.18 ratio in 42 of the 77 tenders where both figures exist.
- So "paid as a share of the tender value" may compare amounts with GST against amounts without it.
  - Job 107-23-000012: paid ₹69.87 lakh. That is 75% of ₹93.14 lakh, or 64% of ₹110 lakh.
- **To find out:** do BBMP bill amounts include GST?

### 2. Show matched tenders on the work page?
- Today the site links a tender only when its number is printed on the job's own papers.
- Some jobs have a tender we matched by work name, contractor and dates. The number is not printed on any of their papers.
  - Example: job 107-23-000012 → BBMP/2022-23/OW/WORK_INDENT56369, high confidence. The page says "no tender linked".
- **To decide:** show these, clearly marked "matched, not printed"? Or keep printed only?

### 5. Keep or drop each work-page section
- The list of 15 sections, where each came from, is in `docs/work-page-plan.md`.
- **To decide:** keep or drop each one. Meanwhile, a trial page for job 107-23-000012 shows only the parts Mridhula chose.

### 6. Read the work order and agreement for 192 missed road jobs
- 192 of the 2,133 road jobs fell between our two reading runs. Neither run read their work order or agreement.
  - The October run read jobs on BBMP's job-code list. These jobs are not on it.
  - The 17 Nov run read jobs where we held no paper at all. We already held one paper for these.
- Example: job 107-23-000012. Its work order prints the tender's indent (56369). We found it only by reading it by hand on 12 Dec.
- Our own count, not in `NUMBERS.md`. Do not quote outside.
- **To do:** a small run on the other Mac, like the 17 Nov run. Test a few files first and report the cost.

### 7. Why were the CCTV cameras dropped from job 107-23-000012?
- The job was approved and tendered as 4 works for ₹1.10 crore. One of them was CC cameras (₹30 lakh).
  - Cameras are in: the modified technical sanction (3 Jan 2023), the tender (Feb 2023) and the agreement (29 Mar 2023).
  - Cameras are gone from: the approved Schedule B (list of items) and the work order (2 Nov 2023). Both name only the 3 civil works.
- So they dropped out between Mar and Nov 2023. None of the papers we read says why.
- A camera-only tender for this ward (INDENT54199, 30 Nov 2022) was recalled. No later camera job or tender for ward 107 found.
- All reads by AI from scans; no person has checked them.
- **Leads:** the supplementary Schedule B, the full estimate, the PMC work order. Or an RTI to BBMP quoting tender INDENT56369 and agreement 326/2022-23.

### 8. Move the FAQs to the live site, then remove the older site's code
- The older site (public-expenditure.vercel.app) was switched off in Vercel on 12 Dec 2026. Nobody outside had the link.
- Its code stays in the repo only so the FAQs can move.
  - FAQ text: the older site's FAQ page (`older-site/site/`) and `explainers/`.
  - To look at it: open the older site on this Mac (`python3 -m http.server 4173` from the repo folder, then http://localhost:4173/older-site/).
- **To decide:** which FAQs to carry over, and where they sit on the live site.
- **Then:** remove the older site's folder (`older-site/`) and `chat/`. Keep `build_site.py` and `data/site/`: the live site is filled from them.
  - `older-site/api/` holds the older copy of the Ask service. The live copy is `web/api/ask.mjs`.

## Parked earlier (from project notes)

### 3. Show when a work finished late (parked 19 Sep 2026)
- Completion certificates leave all three delay clauses standing. They do not say whether a penalty was charged.
- If shown later: arithmetic only, e.g. "allowed 90 days, took 172".

### 4. Site wording accepted "for now" (17 Nov 2026)
- Older site: timeline step names and speed labels, road-layer text, FAQ answers, budget promises text, Ask page note.
- **To do:** review line by line.
