"""Meaning check: do the site's numbers add up, and what did a change move?

    python3 -m ped.checks.site_summary                 hard checks on data/site
    python3 -m ped.checks.site_summary --against REF   also compare with a commit (e.g. HEAD~1)

Run from ped-map. Reads only the committed site data (data/site), so it needs
no source data and runs on GitHub. Writes nothing.

Hard checks (exit 1 when one fails):
  city total       = the sum of every work's payments, and = N12 in NUMBERS.md
  city sectors     each sector's works and rupees in meta.json add up
  ward totals      each ward's sector totals = the works it counts (majority only)
  ward listing     every listed work has a work page; no work listed twice;
                   a work counts in a ward only above 50% (ped.rules)
  works            file name = key; required fields present, of the right type

Warnings (shown, never a failure): with --against, what moved between the two
commits: city total, works gone or added, works per sector, ward totals,
ward assignments, tender links, repair dates known. Thresholds: WARN below.

On GitHub the report also goes to the check's summary page.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from ped import config
from ped.rules import counts_in_ward

REPO = config.REPO
SITE = "data/site"
CRORE = 10_000_000

# Warning thresholds. A change at or below these is listed, not flagged.
WARN = {
    "works_added": 10,          # more new works than this
    "ward_moves": 10,           # more works changing counted ward than this
    "ward_total_pct": 10.0,     # a ward's total moving more than this %
    "rate_points": 1.0,         # tender-link or repair-date rate moving more than this
}

# Field: allowed types. Every work page must carry these.
WORK_FIELDS = {
    "key": str, "job": str, "sector": str, "status": str, "paid_rs": int, "bills": int,
    "wards": list, "tender": (dict, type(None)), "documents": list, "events": list,
}


@dataclass
class Site:
    meta: dict
    works: dict[str, dict]
    wards: dict[str, dict]
    names: dict[str, str] = field(default_factory=dict)   # work key -> file name


def load(root: Path) -> Site:
    site = root / SITE
    works, names = {}, {}
    for f in sorted((site / "work").glob("*.json")):
        w = json.loads(f.read_text())
        works[w["key"]] = w
        names[w["key"]] = f.stem
    wards = {}
    for f in sorted((site / "ward").glob("*.json")):
        w = json.loads(f.read_text())
        wards[w["key"]] = w
    return Site(json.loads((site / "meta.json").read_text()), works, wards, names)


def numbers_md(root: Path) -> Path:
    """docs/NUMBERS.md (moved from the top folder on 14 Dec 2026); older commits keep it at the top."""
    new = root / "docs" / "NUMBERS.md"
    return new if new.exists() else root / "NUMBERS.md"


def n12_crore(root: Path) -> int | None:
    m = re.search(r"^\| N12 \| ([\d,]+) \|", numbers_md(root).read_text(), re.M)
    return int(m.group(1).replace(",", "")) if m else None


# ------------------------------------------------------------------ hard checks

def rs(v) -> int:
    """An amount that can be added up; a wrong type counts 0 (and fails its own check)."""
    return v if isinstance(v, int) and not isinstance(v, bool) else 0


def hard_checks(s: Site, root: Path) -> list[str]:
    bad = []
    total = sum(rs(w.get("paid_rs")) for w in s.works.values())
    if total != s.meta["city_paid_rs"]:
        bad.append(f"city total: meta.json says {s.meta['city_paid_rs']}, works add up to {total}")
    n12 = n12_crore(root)
    if os.environ.get("PED_SAMPLE") == "1":
        pass                     # the 5-AC sample (ped/config.py) is not the city: no N12 check
    elif n12 is None:
        bad.append("NUMBERS.md: no N12 row found")
    elif round(s.meta["city_paid_rs"] / CRORE) != n12:
        bad.append(f"city total ₹{s.meta['city_paid_rs'] / CRORE:,.1f} cr does not round to N12 = ₹{n12:,} cr "
                   "(NUMBERS.md needs a dated change-log entry, or the build lost money)")

    by_sector = Counter()
    rs_sector = Counter()
    for w in s.works.values():
        by_sector[w.get("sector")] += 1
        rs_sector[w.get("sector")] += rs(w.get("paid_rs"))
    for sec, v in s.meta["city"].items():
        if v.get("works") != by_sector[sec] or v.get("paid_rs") != rs_sector[sec]:
            bad.append(f"city sector {sec}: meta.json {v.get('works')} works ₹{v.get('paid_rs')}, "
                       f"work pages {by_sector[sec]} works ₹{rs_sector[sec]}")
    for sec in set(by_sector) - set(s.meta["city"]):
        bad.append(f"city sector {sec}: {by_sector[sec]} works not in meta.json")

    for key, w in s.works.items():
        if s.names[key] != key.replace("~", "_"):
            bad.append(f"work {key}: file name {s.names[key]}.json does not match its key")
        for f, t in WORK_FIELDS.items():
            if f not in w:
                bad.append(f"work {key}: no field {f}")
            elif not isinstance(w[f], t) or (t is int and isinstance(w[f], bool)):
                bad.append(f"work {key}: {f} is {type(w[f]).__name__}")

    for wk, W in s.wards.items():
        rows = W.get("works") or []
        keys = [r["key"] for r in rows]
        for k, n in Counter(keys).items():
            if n > 1:
                bad.append(f"ward {wk}: work {k} listed {n} times")
        for r in rows:
            w = s.works.get(r["key"])
            if w is None:
                bad.append(f"ward {wk}: lists {r['key']}, which has no work page")
                continue
            pct = next((x.get("pct") for x in w.get("wards") or [] if x.get("ward") == wk), None)
            if pct is None:
                bad.append(f"ward {wk}: lists {r['key']}, whose page does not name this ward")
            elif r.get("majority") != counts_in_ward(pct):
                bad.append(f"ward {wk}: {r['key']} counted={r['majority']} but holds {pct}% of its old ward")
            if r.get("paid_rs") != w.get("paid_rs"):
                bad.append(f"ward {wk}: {r['key']} shows ₹{r.get('paid_rs')}, its page ₹{w.get('paid_rs')}")
        counted = [r for r in rows if r.get("majority")]
        for sec in {r.get("sector") for r in counted} | set(W.get("sectors") or {}):
            v = (W.get("sectors") or {}).get(sec, {})
            mine = [r for r in counted if r.get("sector") == sec]
            if v.get("works", 0) != len(mine) or v.get("paid_rs", 0) != sum(rs(r.get("paid_rs")) for r in mine):
                bad.append(f"ward {wk} {sec}: shows {v.get('works', 0)} works ₹{v.get('paid_rs', 0)}, "
                           f"counted works add up to {len(mine)} works ₹{sum(rs(r.get('paid_rs')) for r in mine)}")
        if (W.get("partial") or {}).get("works", 0) != len(rows) - len(counted):
            bad.append(f"ward {wk}: partial works {W['partial'].get('works')} ≠ {len(rows) - len(counted)} listed")
    return bad


# -------------------------------------------------------------------- summary

def summary(s: Site) -> dict:
    """The facts a reader relies on, small enough to compare."""
    ward_total = {k: sum(rs(r.get("paid_rs")) for r in W.get("works") or [] if r.get("majority")) for k, W in s.wards.items()}
    counted_in = {k: sorted(x.get("ward") for x in w.get("wards") or [] if counts_in_ward(x.get("pct") or 0))
                  for k, w in s.works.items()}
    n = len(s.works) or 1
    return {
        "city_rs": rs(s.meta.get("city_paid_rs")),
        "works": sorted(s.works),
        "sectors": dict(Counter(w.get("sector") for w in s.works.values())),
        "ward_total": ward_total,
        "ward_names": {k: W.get("name") for k, W in s.wards.items()},
        "counted_in": counted_in,
        "tender_rate": 100 * sum(1 for w in s.works.values() if w.get("tender")) / n,
        "dlp_rate": 100 * sum(1 for w in s.works.values() if w.get("dlp_to")) / n,
    }


def crore(rs: int) -> str:
    return f"₹{rs / CRORE:,.1f} cr"


def compare(old: dict, new: dict) -> tuple[list[str], int]:
    """Report lines (old -> new) and how many warnings among them."""
    lines, warn = [], 0

    def add(text, flag):
        nonlocal warn
        warn += bool(flag)
        lines.append(("⚠️ " if flag else "") + text)

    d = new["city_rs"] - old["city_rs"]
    pct = 100 * d / old["city_rs"] if old["city_rs"] else 0
    add(f"City total {crore(old['city_rs'])} → {crore(new['city_rs'])}"
        + (f" ({'+' if d > 0 else '−'}{crore(abs(d))}, {pct:+.2f}%)" if d else " (unchanged)"), d != 0)

    gone = sorted(set(old["works"]) - set(new["works"]))
    added = sorted(set(new["works"]) - set(old["works"]))
    add(f"Works {len(old['works']):,} → {len(new['works']):,}"
        + (f"; gone: {', '.join(gone[:15])}{' …' if len(gone) > 15 else ''}" if gone else "")
        + (f"; added: {len(added)}" if added else ""),
        bool(gone) or len(added) > WARN["works_added"])

    secs = sorted(set(old["sectors"]) | set(new["sectors"]))
    moved = [f"{s} {old['sectors'].get(s, 0)} → {new['sectors'].get(s, 0)}" for s in secs
             if old["sectors"].get(s, 0) != new["sectors"].get(s, 0)]
    add("Works per sector: " + ("; ".join(moved) if moved else "unchanged"), bool(moved))

    big = []
    for k in sorted(set(old["ward_total"]) | set(new["ward_total"])):
        a, b = old["ward_total"].get(k, 0), new["ward_total"].get(k, 0)
        if a == b:
            continue
        if a == 0 or abs(b - a) / a * 100 > WARN["ward_total_pct"]:
            big.append(f"{new['ward_names'].get(k) or old['ward_names'].get(k) or k} {crore(a)} → {crore(b)}")
    changed = sum(1 for k in set(old["ward_total"]) | set(new["ward_total"])
                  if old["ward_total"].get(k, 0) != new["ward_total"].get(k, 0))
    add(f"Ward totals: {changed} changed" + (f"; moved more than {WARN['ward_total_pct']:g}%: "
        + "; ".join(big[:15]) + (" …" if len(big) > 15 else "") if big else ""), bool(big))

    both = set(old["counted_in"]) & set(new["counted_in"])
    moves = sorted(k for k in both if old["counted_in"][k] != new["counted_in"][k])
    add(f"Works counted in a different ward: {len(moves)}"
        + (f" ({', '.join(moves[:10])}{' …' if len(moves) > 10 else ''})" if moves else ""),
        len(moves) > WARN["ward_moves"])

    for name, f in (("Works with a tender link", "tender_rate"), ("Works with repair dates", "dlp_rate")):
        a, b = old[f], new[f]
        add(f"{name}: {a:.1f}% → {b:.1f}%", abs(b - a) > WARN["rate_points"])
    return lines, warn


# ------------------------------------------------------------------ git access

def site_at(ref: str, dest: Path) -> Path | None:
    """data/site and NUMBERS.md as they were at a commit, unpacked into dest."""
    for numbers in ("docs/NUMBERS.md", "NUMBERS.md"):   # it moved to docs/ on 14 Dec 2026
        r = subprocess.run(["git", "-C", str(REPO), "archive", ref, SITE, numbers], capture_output=True)
        if r.returncode == 0:
            break
    else:
        return None
    tarfile.open(fileobj=io.BytesIO(r.stdout)).extractall(dest, filter="data")
    return dest


def report(text: str) -> None:
    print(text)
    out = os.environ.get("GITHUB_STEP_SUMMARY")
    if out:
        with open(out, "a") as f:
            f.write(text + "\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--against", metavar="REF", help="commit to compare with, e.g. HEAD~1")
    ap.add_argument("--root", default=str(REPO), help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    root = Path(a.root)
    site = load(root)
    bad = hard_checks(site, root)

    out = ["## Meaning check: data/site", ""]
    if bad:
        out += [f"❌ {len(bad)} hard check(s) failed:", ""] + [f"- {b}" for b in bad[:50]]
        if len(bad) > 50:
            out.append(f"- … and {len(bad) - 50} more")
    else:
        out.append(f"✅ Hard checks pass: {len(site.works):,} works, {len(site.wards)} wards, "
                   f"city total {crore(site.meta['city_paid_rs'])}.")
    if a.against:
        with tempfile.TemporaryDirectory() as d:
            before = site_at(a.against, Path(d))
            if before is None or not (before / SITE / "meta.json").exists():
                out += ["", f"No comparison: {a.against} is not available here."]
            else:
                lines, warn = compare(summary(load(before)), summary(site))
                out += ["", f"### Compared with {a.against}" + (f" — {warn} warning(s) to review" if warn else ""), ""]
                out += [f"- {x}" for x in lines]
    report("\n".join(out))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
