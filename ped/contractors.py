"""Who a contractor is: the one rule for grouping works and payments by contractor.

    python3 -m ped.contractors        rewrite 18 and 19 from 05_works and 08_bills

Most bills print a six-digit number before the payee's name
("023672 NIKSHEP INFRA PROJEC"). The payment system cuts the name at 20 or 40
letters and spellings vary, but the number stays the same. So a contractor is
its NUMBER, never its spelling (Mridhula, 29 Dec 2026). The bills do not say
what the number is; it looks like the payment system's own payee number.

- A work's main contractor is `contractor` in 05_works: the payee paid the
  most on it. Its number is the one on that work's bills under that name.
- Bills under that name print no number: use the number other bills print with
  exactly that name, only when there is one such number (`same_name`).
- No number found: the contractor keeps a "name:" id of its own.
- Two numbers with one name are never merged. They are listed in
  `same_name_numbers`: one contractor registered twice, or two contractors.

Output, in data/processed/:
  18_contractors.csv       one row per contractor that is a work's main contractor
  19_contractor_works.csv  one row per contractor and work it was paid on

The connector (web/api/_lib/ped_data.mjs) reads these. It never groups names.

The site shows a work's contractor by name. FullNames completes a cut name for
the site (ped/build/build_site.py), by number before spelling.
"""
from __future__ import annotations

import csv
import re
from collections import Counter, defaultdict
from pathlib import Path

NAME_CAPS = (20, 40)     # letters of a name the payment system keeps
CONTRACTOR_FIELDS = ["contractor_id", "contractor_number", "name", "name_status", "works", "paid_rs",
                     "other_works", "other_works_paid_rs", "other_spellings", "same_name_numbers"]
WORK_FIELDS = ["contractor_id", "work_key", "main_contractor", "paid_to_contractor_rs", "number_from"]
_ADDRESS = re.compile(r"\d{3}|#|\bno\b", re.I)     # a door number or PIN code in a name read from a paper
_PAYEE = re.compile(r"^\s*(?:(\d{6})\s+)?(.*?)\s*$", re.S)


def split_payee(payee) -> tuple[str, str]:
    """("023672", "NIKSHEP INFRA PROJEC") from the payee on a bill; number "" if none is printed."""
    m = _PAYEE.match(str(payee or ""))
    return m.group(1) or "", m.group(2)


def name_key(name) -> str:
    """Letters and digits only, capitals, without a leading M/s."""
    s = re.sub(r"^\s*M\s*/\s*S\b\.?", "", str(name or "").upper())
    return re.sub(r"[^A-Z0-9]", "", s)


def same_name(a: str, b: str) -> bool:
    """Two name keys on ONE work agree: equal, or one is the other cut short."""
    return bool(a and b) and (a.startswith(b) or b.startswith(a))


def _tidy(name) -> str:
    return re.sub(r"\s+", " ", str(name or "")).strip(" ,.")


def _start(name) -> str:
    """Name key for "begins with the same letters": also drops MS, M/S and Messrs."""
    n = re.sub(r"^(M/?S\.?|MESSRS\.?)\s*", "", str(name or "").upper().strip())
    return re.sub(r"[^A-Z0-9]", "", n)


def _begins(name, key) -> bool:
    k = _start(name)
    return len(k) > len(key) and k.startswith(key)


class FullNames:
    """Complete the contractor names the payment system cut (29 Dec 2026, Mridhula).

    bills  = (job number, payee as printed) pairs, every bill we hold
    papers = {job number: [(contractor name, the paper it is printed on)]}

    complete() tries, in order:
      1. this work's own papers;
      2. any other bill or paper, by spelling, when exactly one longer name
         begins with the same letters and no other contractor number prints
         the same cut name;
      3. papers of other works whose bills print the same contractor number:
         the name most of them print, else the shortest. Never one with an address.
    Else the cut name stays, marked as cut. Two numbers that share a cut name
    may be two contractors, so step 2 never guesses between them.
    """

    def __init__(self, bills, papers):
        self.numbers = defaultdict(set)      # cut name key -> contractor numbers that print it
        jobs, pool = defaultdict(set), []
        for job, payee in bills:
            num, name = split_payee(payee)
            if num:
                jobs[num].add(job)
                if len(name) in NAME_CAPS:
                    self.numbers[name_key(name)].add(num)
                    continue
            pool.append(name)
        self.by_number = {num: [n for j in sorted(js) for n, _ in papers.get(j, ())] for num, js in jobs.items()}
        pool += [n for rows in papers.values() for n, _ in rows]
        self.pool = defaultdict(set)         # first 12 letters -> longer names
        for n in pool:
            if len(_start(_tidy(n))) > NAME_CAPS[0]:
                self.pool[_start(_tidy(n))[:12]].add(_tidy(n))

    def complete(self, payee, own=()) -> tuple[str | None, str | None, bool]:
        """(name, where the full name is from, still cut). "match" = from another bill or paper."""
        num, name = split_payee(payee)
        cut = re.sub(r"\s+", " ", name).strip() or None
        numbers = self.numbers.get(name_key(name), set())
        # a bill with no number can still print a cut name: the one a numbered bill prints
        if not cut or len(name) not in NAME_CAPS or not (num or numbers):
            return cut, None, False
        key = _start(cut)
        for n, src in own:
            if _begins(_tidy(n), key):
                return _tidy(n), src, False
        if not num and len(numbers) == 1:
            num = next(iter(numbers))
        longer = {}
        for n in sorted(self.pool.get(key[:12], ())):   # sorted: the same pick every run
            if _begins(n, key):
                longer.setdefault(_start(n), n)
        if len(longer) == 1 and not numbers - {num}:
            return next(iter(longer.values())), "match", False
        seen = Counter(_tidy(n) for n in self.by_number.get(num, ()) if _begins(_tidy(n), key) and not _ADDRESS.search(str(n)))
        if seen:
            return max(seen, key=lambda n: (seen[n], -len(n), n)), "match", False
        return cut, None, True


def build(works, bills) -> tuple[list[dict], list[dict]]:
    """(contractor rows, contractor-work rows) from 05_works and 08_bills rows."""
    works = list(works)
    by_work, numbers_of, names_on_bills = defaultdict(list), defaultdict(set), defaultdict(set)
    for b in bills:
        num, name = split_payee(b["payee"])
        k = name_key(name)
        by_work[b["work_key"]].append((num, k, int(b["gross_rs"] or 0) if b["paid"] == "yes" else 0))
        if num:
            numbers_of[k].add(num)
            names_on_bills[num].add(name)

    main, got = {}, {}
    for w in works:
        c = name_key(w["contractor"])
        mine = [(n, k) for n, k, _ in by_work[w["work_key"]] if same_name(c, k)]
        nums, how = {n for n, _ in mine if n}, "bill"
        if not nums:
            nums, how = {n for _, k in mine for n in numbers_of.get(k, ())}, "same_name"
        if len(nums) != 1:
            nums, how = {f"name:{c}"}, "none"
        main[w["work_key"]], got[w["work_key"]] = nums.pop(), how

    paid = defaultdict(int)                       # (contractor id, work) -> rupees
    for w in works:
        key, c = w["work_key"], name_key(w["contractor"])
        paid[(main[key], key)] += 0
        for num, k, rs in by_work[key]:
            cid = num or (main[key] if same_name(c, k) else "")
            if cid:
                paid[(cid, key)] += rs
    ids = set(main.values())
    links = [{"contractor_id": cid, "work_key": key, "main_contractor": "yes" if main[key] == cid else "no",
              "paid_to_contractor_rs": rs, "number_from": got[key] if main[key] == cid else "bill"}
             for (cid, key), rs in sorted(paid.items()) if cid in ids]

    named, flagged_cut = defaultdict(Counter), defaultdict(set)
    for w in works:
        cid = main[w["work_key"]]
        named[cid][w["contractor"]] += 1
        if w["contractor_name_cut_in_source"] == "yes":
            flagged_cut[cid].add(w["contractor"])
    mine_, other_ = defaultdict(list), defaultdict(list)
    for r in links:
        (mine_ if r["main_contractor"] == "yes" else other_)[r["contractor_id"]].append(r["paid_to_contractor_rs"])

    rows = []
    for cid in sorted(ids):
        num = "" if cid.startswith("name:") else cid
        printed = names_on_bills.get(num, set())
        at_cap = {name_key(n) for n in printed if len(n) in NAME_CAPS}
        whole = [n for n in named[cid] if n not in flagged_cut[cid] and name_key(n) not in at_cap]
        name = max(whole or named[cid], key=lambda n: (named[cid][n], len(n), n))
        keys = {name_key(n) for n in printed} or {name_key(name)}
        rows.append({
            "contractor_id": cid, "contractor_number": num, "name": name,
            "name_status": "looks_complete" if whole else "may_be_cut",
            "works": len(mine_[cid]), "paid_rs": sum(mine_[cid]),
            "other_works": len(other_[cid]), "other_works_paid_rs": sum(other_[cid]),
            "other_spellings": " | ".join(sorted((set(named[cid]) | printed) - {name})),
            "same_name_numbers": " | ".join(sorted({n for k in keys for n in numbers_of.get(k, ())} - {num})),
        })
    return rows, links


def export(works, bills, out_dir) -> dict[str, int]:
    """Write both files. Returns {file: rows}."""
    rows, links = build(works, bills)
    n = {}
    for name, recs, fields in (("18_contractors.csv", rows, CONTRACTOR_FIELDS),
                               ("19_contractor_works.csv", links, WORK_FIELDS)):
        with (Path(out_dir) / name).open("w", newline="", encoding="utf-8") as fh:
            wr = csv.DictWriter(fh, fieldnames=fields + ["review_status"], lineterminator="\n")
            wr.writeheader()
            wr.writerows({**r, "review_status": "derived by rule"} for r in recs)
        n[name] = len(recs)
    return n


def main() -> int:
    out = Path(__file__).resolve().parents[1] / "data" / "processed"

    def read(name):
        with (out / name).open(newline="", encoding="utf-8") as fh:
            return list(csv.DictReader(fh))
    for name, n in export(read("05_works.csv"), read("08_bills.csv"), out).items():
        print(f"{name}: {n} rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
