# What we did — 19 September 2026

Plain summary of one working session. Scope: **19 road works** in
Govindarajanagar, the original pilot set. Nothing here is scaled yet.

---

## The headline

- The map was **rebuilt around the road**, not the work order.
- The old map was **wrong**, and we found out exactly how.
- We now know **what each work was agreed for**, not just what was approved.
- **Every completed work came in under its sanctioned amount.** None overran.
- The tender link is **still mostly missing**, and we now know why.

---

## 1. The old map was broken. Three faults.

**Fault 1 — it used the wrong street number.**

- The BBMP sheet prints "Street ID" **twice**.
- Near the top it lists **every street in the ward** — up to 25 of them.
- Lower down, in the contractor section, it prints **one** street. That is the road.
- The old map stored the long list. You cannot group roads by a list of 25.
- **Wrong for 5 of the 19 works.**

**Fault 2 — whole pages were being thrown away.**

- One PDF can hold **two complete Road History sheets**, one after the other.
- The old reader took the first and dropped the second, silently.
- **7 segments recovered** once fixed.

**Fault 3 — a road was treated as belonging to one work.**

- It does not. **All 19 works touch several roads each.** One touches seven.
- So the road now lives on the **segment**, not on the work.

---

## 2. We found a rule for naming a road, and checked it

- The street number appears in two different places on the same sheet.
- `Segment_No` reads `103/S-W0316/S12667`. The contractor section says `W0316`.
- On every sheet we could check by machine, **the two agreed — 5 out of 5**.
- So we accept a road name **only when both agree**. Otherwise we say so.
- Where no sheet names a stretch, it gets a `GEO-` label and the card admits
  the road was found by position alone. **We never borrow a street number.**

---

## 3. The new map

- **19 works became 88 roads.** 7 of them carry more than one work.
- Click a road, get its **whole history**, oldest first.
- A red badge appears **only** on the 7 roads with a history.
- All 103 segments passed the coordinate check. None dropped.

**The card writes one honest sentence from the data.** On one road:

> 2 works here, 7 months apart.
> The 2023 work began while the 2022 contractor was still liable for defects here.

That second line is **checked, not phrased** — the 2023 work order falls inside
the 2022 work's defect liability window.

---

## 4. We can now see what was actually agreed

Four money figures now exist for each work:

| Figure | Where it comes from | What it means |
|---|---|---|
| Sanctioned | Road History sheet | What was approved |
| **Agreed** | **Agreement (new)** | **What the contractor bid** |
| Final cost | Completion certificate (new) | What it closed at |
| Paid | Bills | What left the treasury |

- **16 of 17 works now have the agreed amount.**
- Contractors bid between **10.4% and 35.3% below** the sanctioned figure.
- **This number is missing from the official tender export.** There, the
  "value" column is a copy of the estimate on all 27,966 rows.
- So we can read awarded prices **without** solving the tender link.

---

## 5. Completion certificates — did anything overrun?

**No. Every work that stated a figure came in under its sanction.**

- 17 of 19 works have a completion certificate. Two have none.
- **15 came in under sanction. Zero overran.**
- The gap ranges from **2.9% to 12.6%** under.
- Every certificate that used a word used the word **saving**. Not one said excess.

**And the numbers check out independently.**

- The certificate's final cost matches the separate bills export **exactly, in
  12 of 15 works** — to the rupee.
- Two different sources, one read by a model off a scan, the other a
  spreadsheet. They agree. That is the strongest check we have made.

**One thing to be careful about.** The final cost sits *above* the agreed
contract figure, by 4% to 18%. That is **not** an overrun. It is tax and
deductions, which the contract figure excludes and the bill includes.

---

## 6. The tender link — measured, and mostly not there

We tried five routes to connect a road work to its tender.

| Route | Result |
|---|---|
| Filenames | 1 of 19 |
| Contractor + ward + date | **0 of 19** |
| Text inside the documents | **0** — 62 of 73 are scans |
| Reading the documents, 3 pages | **2 of 19** |
| Reading them again, 10 pages + last page | **no improvement** |

**Why it fails is now clear.** The BBMP documents print **BBMP's own notice
number**. The tender system uses a different one. Almost nothing carries both.

- The e-procurement key appears in only **2 of 64** documents.
- BBMP's own notice number appears in **39 of 64** — but it does not match the
  tender records either, and where it does, one notice covers **21 tenders**.

**This is a finding, not a failure.** The two systems do not print each other's
keys. An unlinked work is **not** a work without a tender.

---

## 7. Two false alarms we caught before publishing

**"68% of tenders had a single bidder."** Wrong.

- The tender export never records more than one bidder. Ever. For any tender.
- That field means "we captured the winner", not "one firm bid".
- Competition is simply not in the data.

**"Twelve works were paid more than agreed."** Wrong.

- We compared against the **gross** bill, which includes tax and deductions.
- Against the **net** bill, payment matches the contract almost exactly — 1.03.
- Flags dropped from 12 to 3. Those 3 still look worth a look.

Both would have been public claims. Both were checked first.

---

## 8. What we will not publish

- **Contractor PAN cards, GST certificates and trade licences.**
- 16,583 files across the full dataset.
- A PAN card carries a photograph and a date of birth.
- BBMP published them. That is not a reason for us to.
- Contractor **names** and registration numbers stay — those are on the
  public Road History sheet.

---

## 9. A free thing we discovered

- Every BBMP file name begins with a **slot code** — `WB-RH`, `WO-6`, `WO-4`.
- The code says what the document is.
- It sorts **99% of 132,288 files** with no model and no downloads.
- That gave us the whole document catalogue for nothing.

---

## Where things stand

**Done**

- Road-first data model, built and tested on 19 works
- Road-first map, live-ready
- Document catalogue, 1,026 documents typed
- Contract values, 16 of 17
- Completion certificates, 17 of 19
- Note written for Vivek on the two scrape gaps

**Not done**

- The other ~1,200 works. Nothing scaled yet.
- Measurement Books. Untouched.
- A real per-road cost. Every work spans several roads, so no road's exact
  spend is visible. Best current estimate splits by length, and says so.
- The tender link, beyond 2 of 19.

**The next real decision**

Roads are still short, disconnected stretches. BBMP records them that way.
To get a whole named road — "Vinayaka Layout Main Road" rather than five
fragments — the segments need snapping to a proper road network. Haji's
digitised roads, or OpenStreetMap.

That is the one change that would make the map feel like a map.
