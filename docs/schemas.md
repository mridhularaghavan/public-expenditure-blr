# Schemas for incoming data

A schema is the list of rules a new pull must pass before we use it.
Code: `ped/schemas/`. One file per kind of data. Agreed with Mridhula, 16 Dec 2026.

- **Stop**: the value is clearly broken. Nothing from that pull goes in until we look.
- **Flag**: unusual but could be real. It goes in, and is shown to Mridhula.
- Only new pulls are checked. Bills we already hold (to 31 Oct 2026, pulled
  16 Nov) are not re-checked.

## Bills (`ped/schemas/bills.py`)
Source: the IFMS citizen page, https://accounts.bbmp.gov.in/vssWB/, by payment date.

| Field | What it holds | Stop if | Flag if |
|---|---|---|---|
| All columns | The 11 below | A column is missing or a new one appears | — |
| `bill_id` | IFMS bill number | Missing, or two bills share one | — |
| `job_number` | The work, e.g. 040-23-000011 | Not that shape (a leading "o" is allowed) | — |
| `name_of_work` | Title of the work | Empty | — |
| `contractor` | Contractor name (code and name) | Empty, or holds a phone number or email | — |
| `gross_rs` | Bill amount, whole rupees | Not a whole number, or zero or less | Over ₹100 cr |
| `deduction_rs` | Deductions, whole rupees | Not a whole number, or more than the bill | Below zero: paid more than the bill, e.g. a deposit handed back (changed from stop, 16 Dec 2026) |
| `nett_rs` | Amount paid, whole rupees | Not a whole number | Not bill minus deduction |
| `rtgs_date` | Paid date | Not a real date, or outside the dates pulled | — |
| `rtgs_number` | Payment reference | Missing | — |
| `br_date`, `br_number` | Bill date and number; may be blank | Bill date not a real date, or after the paid date | Bill date before 2015 |

Why names are not limited to letters: real names use `.`, `/`, `&` and `-`
("M/s. Sri Sai & Co"). The check that matters is privacy: no phone or email.

Measured on the Aug–Oct 2026 pull (1,879 bills): 0 stops, 1 flag (one bill
is ₹1 off bill minus deduction). Largest bill ₹21.9 cr. These are working
figures, not `NUMBERS.md` figures.

## Tenders (`ped/schemas/tenders.py`)
Source: the Tendersir copy of KPPP tenders, `data/tenders_<date>.parquet`.
Agreed with Mridhula, 16 Dec 2026.

- **Stops look at every row.**
- **Flags look only at tenders that are new, or whose status or award date
  changed, since the last copy.** Otherwise old rows would raise the same
  flags with every pull.

| Field | Stop if | Flag if |
|---|---|---|
| All columns | A column is missing, or a new one appears (42, as on 1 Nov 2026) | — |
| `tenderNumber` | Missing, or two rows share one | A tender from the last copy is gone |
| `source`, `category` | Not one we know (eproc, kppp; WORKS, SERVICES, GOODS) | — |
| `status` | Missing | A status we have not seen before |
| `department`, `title` | Empty | — |
| `nitId` | Missing on a KPPP tender (needed to get its files) | — |
| `publishedDate` | Missing, not a real date, or after the file date | — |
| `closingDate` | Not a real date, or before the published date | — |
| `awardedDate` | Not a real date, before the published date, or after the file date | Changed or removed since the last copy; set when the status is not "Awarded" |
| Money (`value`, `estimatedValue`, `emd`, `tenderFee`) | Not a number, or below zero | Over ₹1,000 cr |
| Counts (`numBidders`, `numDocuments`, …) | Below zero | — |
| Lists (`biddersJson`, `placesJson`, `documentsJson`, …) | Broken | — |
| `contactPerson` | — | Holds a phone number or email. Never publish this field. |

Blank is allowed for the award date, closing date and money. 451 "Awarded"
tenders have no award date in the 16 Dec copy.

Measured on the 16 Dec 2026 copy (134,562 tenders), checked against the
1 Nov copy: 0 stops, 3 flags. All three are power-supply tenders (BESCOM,
BWSSB) with estimates of ₹1,508–6,638 cr. These are working figures, not
`NUMBERS.md` figures.

## Still to write
- Extraction: the fields each AI reading run fills in (readiness checklist T4).
