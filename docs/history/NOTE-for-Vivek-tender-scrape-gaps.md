# Two gaps in the KPPP tender scrape

For Vivek Matthew. Written 19 Sep 2026.
Source checked: `tenders-filtered-2026-09-17.xlsx`, 41,401 rows.

Both gaps are in the scrape, not in your code's correctness — the fields are
populated and internally consistent. They just do not hold what their names
promise, and that is easy to act on downstream. Everything below is
reproducible from the workbook alone.

---

## Gap 1 — the bid table is reduced to the winner

`biddersJson` holds a list. That list is **never longer than one**.

| Check | Result |
|---|---|
| Rows with a `biddersJson` value | 16,684 |
| Rows where the list has exactly 1 name | **16,684** |
| Rows where the list has 2 or more | **0** |

`numBidders` is derived from that list — it equals the list length in
**16,684 of 16,684** rows, and the only values it ever takes are 0 and 1.

So `numBidders` does not mean "how many firms bid". It means "was an awardee
captured". The pattern by status is exactly what that implies:

```
AWARDED                1,897 of  1,900   have a name
EVALUATION_COMPLETED  14,787 of 22,630
RETENDERED                 0 of 11,804
RECALLED                   0 of  2,492
NO_BIDS_RECEIVED           0 of  1,202
UNDER_EVALUATION           0 of  1,127
```

**Why it matters.** We were one step from publishing "68% of awarded BBMP
tenders had a single bidder". That number is false. It is 68% *had a captured
awardee*. Competition is the single most important thing a procurement
dataset can show, and right now the file cannot show it.

**What would fix it.** The KPPP bid-opening / comparative statement page lists
every participant and their quoted price. Capturing that table would give
a real bidder count and the spread of quotes.

---

## Gap 2 — the awarded value is missing, and the estimate is written twice

`value` and `estimatedValue` are the same number.

| Check | Result |
|---|---|
| Rows with both populated | 27,968 |
| **Identical to the rupee** | **27,966 (100.0%)** |
| `value` below estimate | 0 |
| `value` above estimate | 0 |
| ratio min / median / max | 1.0000 / 1.0000 / 1.0000 |

`estimatedValue` is the primary field. It is present **4,291 times where
`value` is absent**, and it is present for tenders in states that cannot have
a bid at all — `RETENDERED`, `RECALLED`, `UNDER_EVALUATION`.

So `value` is a copy of the estimate, not an awarded amount.

**Why it matters.** Estimate against awarded price is how you see a tender
awarded above estimate, or a suspiciously exact match. With one number in two
columns, that comparison silently returns "always equal" instead of "unknown".

**What would fix it.** Capture the awarded amount as its own field, and leave
it null when there is none. A null is useful; a duplicated estimate is not.

---

## Smaller things

- `awardedDate` is present on **1,753 of 41,401** rows (4%). Low, but it does
  look real where it appears.
- `placesJson` is good coverage (95%) but the place named is often a
  constituency or locality, not the BBMP ward. It does not join to a ward
  number, so we cannot use it to match a tender to a work.
- Tender `source_document_urls` is present on 15% of rows. We checked 2,000 of
  them for a BBMP job number in the filename and found **zero**. So the tender
  documents do not point back at works either.

---

## What we are doing meanwhile

The tender-to-work join has to come from the BBMP side. `WORK_INDENT<n>` is
printed inside two BBMP document types — the Schedule B / BoQ (upload slot
`WO-4`) and the tender notification (`WO-9`). We have confirmed it by eye in
one of each. We are now reading those for a 19-work test set.

If the KPPP scrape ever captures a work or job reference on the tender side,
that would join the two datasets directly and this would become unnecessary.
Worth a look if the field exists on the portal.

---

## How to reproduce

```python
import pandas as pd, json
t = pd.read_excel("tenders-filtered-2026-09-17.xlsx", dtype=str)

# Gap 1
bl = t.biddersJson.dropna().map(lambda x: len(json.loads(x)))
print(bl.value_counts())          # -> {1: 16684}

# Gap 2
v = pd.to_numeric(t.value, errors="coerce")
e = pd.to_numeric(t.estimatedValue, errors="coerce")
m = v.notna() & e.notna()
print((v[m] == e[m]).mean())      # -> 1.0
```
