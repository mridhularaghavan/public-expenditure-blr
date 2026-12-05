# How a road work is tendered in Karnataka

**In short**
- A **tender** is an open call for contractors to quote a price for a work. By law, most public works in Karnataka must go to tender, on the state portal (KPPP).
- The steps: approve the work, publish a notice, collect bids, open and check them, pick the lowest valid bid, sign the agreement, issue the work order.

*Draft, 31 Oct 2026. [P] primary, [N] news, [D] our own data. Numbers point to Sources. Copies of [1] and [2] are in `explainers/sources/`.*

## The law
| Karnataka | What it does | Tamil Nadu equivalent |
|---|---|---|
| **KTPP Act, 1999** (Karnataka Act 29 of 2000) | Says when a tender is required, who invites and accepts it, and the exceptions [P 1] | TN Transparency in Tenders Act, 1998 |
| **KTPP Rules, 2000** | The step-by-step procedure [P 2] | TN Transparency in Tenders Rules, 2000 |
| No PPP procurement rules | Karnataka uses a policy instead: Infrastructure Policy 2007, PPP Policy 2018 [N 4] | TN Transparency in Tenders (PPP Procurement) Rules, 2012 |

- KTPP stands for **Karnataka Transparency in Public Procurements**.
- Section 5: no office may buy works except by tender, unless an exception applies [P 1]. See the tender exemptions note.

## The steps

| # | Step | What happens | Rule | Document in our data |
|---|---|---|---|---|
| 1 | **Estimate and approval** | Engineers estimate the cost. An officer approves spending (administrative sanction) and the engineering (technical sanction). | — | WO-1, WO-2, WO-3 |
| 2 | **Notice inviting tenders (NIT)** | The office publishes the work, cost, deposit, last date and opening date. | Rule 9 [P 2] | WO-9; KPPP tender |
| 3 | **Time to bid** | At least **15 days** up to ₹2 crore, **30 days** above. A senior officer may shorten it, with written reasons, but **never below 7 days**. | Rule 17 [P 6] | KPPP dates |
| 4 | **Bids come in** | Each bidder pays an **earnest money deposit (EMD)**, a deposit that shows the bid is serious. | Rule 12 [P 2] | — |
| 5 | **Two covers** for works over ₹50 lakh | Cover 1: experience, staff, machines, money. Cover 2: price. Only bidders who pass cover 1 have their price opened. | Rule 28 [P 2] | — |
| 6 | **Opening** | Bids are opened at the stated time. Bidder names and prices are read out. Minutes are kept. | Rules 18–19 [P 2] | — |
| 7 | **Scrutiny** | A **tender scrutiny committee** checks the bids. It is compulsory for public works over ₹5 crore. | Rule 20 [P 2] | — |
| 8 | **Lowest valid bid** | The lowest **evaluated** price wins, after correcting arithmetic errors. Where words and figures differ, the lower counts. | Rule 25 [P 2] | — |
| 9 | **Negotiation** | The accepting officer may negotiate with the lowest bidder only, subject to government orders. | Sec 13 [P 1] | — |
| 10 | **Acceptance** | The **Tender Accepting Authority** accepts the bid. It must publish a comparison of bids and its reasons. Who this is depends on the value. See the approval powers note. | Sec 13, Rule 26 [P 1, 2] | — |
| 11 | **Agreement** | The winner signs the contract. If not in time, the EMD is forfeited. | Rule 26(3)–(4) [P 2] | WO-6 |
| 12 | **Work order** | The office tells the contractor to start. | — | WO-7 |
| — | **Appeal** | A bidder who disagrees can appeal within 30 days. The appeal should be decided within 30 days. | Sec 16 [P 1] | — |
| — | **No bids** | The tender is called again: "CALL-2", "CALL-3". | — | KPPP |

- All tenders must run on the **Karnataka Public Procurement Portal (KPPP)**, since 2019 [P 1].
- Works over ₹10 crore must also be advertised in the Indian Trade Journal [P 2, Rule 10].

## What our data shows (471 road tenders, 6 months to 23 Oct 2026) [D 3]
- **Time to bid: median 8 days.**
- **No tender went below the 7-day floor.**
- **424 of 471 (90%) used a shortened window:** 353 of 400 tenders up to ₹2 crore gave under 15 days. All 71 above ₹2 crore gave under 30 days.
- Shortening is lawful with a senior officer's written approval [P 6, 7]. The rule treats it as the exception. Here it is the norm. The approvals are not public, so we cannot check them.
- **60 tenders (13%) are re-calls.** The first call drew no valid bid.
- **Size:** 342 are ₹5–50 lakh. So most are single-cover tenders. 65 are over ₹5 crore and need a scrutiny committee.
- **Bidder count:** the KPPP file records only the winner, not every bidder. We cannot yet say how many firms bid.

## Open questions
- **When did Rule 17 change?** A Jan 2020 ruling quotes 30 / 60 days with no floor [P 8]. A Mar 2025 ruling quotes 15 / 30 days with a 7-day floor [P 6]. The amendment notification between them is not yet found.
- **Shortening approvals.** Not published. Could be asked for under RTI for a sample of tenders.
- **Publication date.** We measure from the KPPP published date to the closing date. Rule 17 counts from publication in the tender bulletin. These are usually the same day on KPPP, but not checked.
- **Current Rules text.** Our copy is the 2004 compendium. Amendments to 2024 exist (e.g., e-reverse auction, Rule 25A, 2024) [N 5]. A consolidated current text is not yet found.
- **Who accepts at each value** for the five corporations: see the approval powers note (17 Sep 2025 order).
- **Bidder counts** need the KPPP bid-opening data, not the summary file.

## Sources
1. KTPP Act 1999, with amendments to 2024, PRS compilation. [P] https://prsindia.org/files/bills_acts/acts_states/karnataka/2000/Act29of2000Karnataka.pdf — copy: `sources/KTPP_Act_1999_amended_to_2024_PRS.pdf`
2. KTPP Act, Rules 2000 and circulars to 2004, KEONICS compendium. Rules notified 24 Oct 2000, No. PWD/154/FC-III/2000. [P] https://www.keonics.in/assets/act_policies_pdf/act_policies15058059181.pdf — copy: `sources/KTPP_Act_Rules_compendium_to_2004_KEONICS.pdf`
3. Our upcoming-tenders file: `ped-map/data/upcoming_tenders.json` (tendersir copy of KPPP, 29 Oct 2026). [D]
4. World Bank PPP Legal Resource Center, "Amendments to the Karnataka Infrastructure Policy 2007". [S] https://ppp.worldbank.org/node/5672
5. LegitQuest, "Karnataka Transparency in Public Procurements (Second Amendment) Rules, 2024". [S] https://www.legitquest.com/act/karnataka-transparency-in-public-procurements-second-amendment-rules-2024/107FA
6. High Court of Karnataka, R.B. Constructions v. State of Karnataka, W.P. 6054/2025, 14 Mar 2025, NC: 2025:KHC:10746, para 7 (quotes current Rule 17). [P] https://indiankanoon.org/doc/11405030/
7. High Court of Karnataka, Transvision Software v. State of Karnataka, W.P. 14210/2021, 9 Jan 2025, NC: 2025:KHC:5413 (shortening with superior approval upheld). [P] https://indiankanoon.org/doc/14654777/
8. High Court of Karnataka (Dharwad), Archana Saradana Scuba Diving Academy v. State of Karnataka, W.P. 121757/2020, 24 Jan 2020 (quotes older Rule 17: 30 / 60 days). [P] https://indiankanoon.org/doc/19741918/
