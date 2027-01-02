"""Hand corrections to extracted reads: the one place they are applied.

CLAUDE.md: "Hand fixes to scanned reads go in data/corrections/*.json, never
in regenerated output." A run overwrites its output; these files survive.

One rule for every kind: a value read by eye wins over the model's read of
the same paper. Where a fix records the model's value under "was", it applies
only while the read still says "was", so a re-read that changes the value
turns the fix off by itself.

Kinds (data/corrections/<kind>_corrections.json):
  cc         completion certificate: completion date and costs, by job
  agreement  agreement (WO-6): a full hand reading, by job; for a job
             number used by two works, by work key (job~scheme) and file
  origin     sanction "who asked for it": a wrong group, by job and file
  amount     timeline amounts misread, by work key and event; the check text
             says "100 times too high" unless the fix gives its own "check"
  ward_name  a 2025 ward's English name misspelt in the 369-ward map, by
             ward key (applied through ped.wards.name_369)

Applied to the reads before evidence is chosen (build_site.py), and by
build_contracts.py and pipeline/export_doc_csvs.py. Nothing edits built
output (data/site) any more.
"""
from __future__ import annotations

import json
import re

from ped import config
from ped.rules import iso_text

DIR = config.REPO / "data" / "corrections"
KINDS = ("cc", "agreement", "origin", "amount", "ward_name")


def load(kind: str):
    """The 'corrections' part of one kind's file ({} or [] when missing)."""
    if kind not in KINDS:
        raise ValueError(f"unknown correction kind: {kind}")
    f = DIR / f"{kind}_corrections.json"
    if not f.exists():
        return [] if kind == "origin" else {}
    return json.loads(f.read_text())["corrections"]


def _human(on) -> str:
    return f"human, {on}" if on else "human"


def hand_date(read_by) -> str | None:
    """The date in a read_by such as 'human, 2026-09-24 (wins over model rows)'."""
    m = re.search(r"\d{4}-\d{2}-\d{2}", str(read_by or ""))
    return m.group(0) if m else None


def is_hand(read_by) -> bool:
    return str(read_by or "").startswith("human")


# ---------------------------------------------------------------- completion
CC_VALUE_FIELDS = ("completion_date", "final_cost", "saving", "excess", "verdict", "statement")


def fix_completion_rows(cc: dict, fixes: dict | None = None) -> set:
    """cc = {job: [completion certificate rows]}, as read from
    02_completion_certificate.csv. A fix applies to the rows of its job whose
    completion date is still the model's 'was'. Those rows take the hand value
    and read_by 'human, <verified_on>'. Returns the jobs changed."""
    fixes = load("cc") if fixes is None else fixes
    changed = set()
    for job, fx in fixes.items():
        was = iso_text(fx.get("was"))
        for x in cc.get(job, []):
            if was and iso_text(x.get("completion_date")) == was:
                x["completion_date"] = fx["completion_date"]
                x["read_by"] = _human(fx.get("verified_on"))
                changed.add(job)
    return changed


def completion_records(out: dict, fixes: dict | None = None) -> int:
    """For build_contracts.py: {job: record} from the completion runs.
    Each fix sets its value fields and keeps the rest under 'corrected'."""
    fixes = load("cc") if fixes is None else fixes
    for job, fx in fixes.items():
        rec = out.setdefault(job, {"job": job})
        for field in CC_VALUE_FIELDS:
            if field in fx:
                rec[field] = fx[field]
        rec["corrected"] = {k: v for k, v in fx.items() if k not in CC_VALUE_FIELDS}
    return len(fixes)


# ---------------------------------------------------------------- agreement
def agreement_rows(jobs, fixes: dict | None = None) -> dict:
    """For export_doc_csvs.py: one 'Agreement' row per hand reading, in the
    05_agreement_wo6.csv shape. It carries no file name or periods."""
    fixes = load("agreement") if fixes is None else fixes
    return {job: {"document_type": "Agreement",
                  "agreement_no": c.get("agreement_no"),
                  "agreement_date": c.get("agreement_date"),
                  "agreement_value": c.get("contract_value"),
                  "rate_vs_estimate": c.get("rate_vs_estimate"),
                  "contractor_name": c.get("contractor"),
                  "work_indent": c.get("indent"),
                  "tender_notification_number": c.get("tender_notification_number"),
                  "read_by": "human, 2026-09-24 (wins over model rows)"}
            for job, c in fixes.items() if job in jobs}


def twin_agreement(rows: list, job: str, key: str, fixes: dict | None = None) -> tuple[list, str | None]:
    """One job number, two works (key "job~scheme"). A hand reading keyed by
    work key names the agreement file that belongs to that work. That work
    keeps only that file, with the hand values; the other twin drops it.
    The fix applies only while the model still reads the 'was' value.
    Returns (rows, date of the hand reading or None)."""
    fixes = load("agreement") if fixes is None else fixes
    human_on = None
    for wk, fx in fixes.items():
        if "~" not in wk or wk.split("~")[0] != job or "~" not in key:
            continue
        f = fx["file"]
        was = (fx.get("was") or {}).get("agreement_value")
        hit = [x for x in rows if x.get("filename") == f
               and (was is None or str(x.get("agreement_value")).split(".")[0] == str(was))]
        if not hit:
            continue
        if key != wk:
            rows = [x for x in rows if x.get("filename") != f]
            continue
        rows = [{**hit[0], "agreement_no": fx.get("agreement_no"),
                 "agreement_date": fx.get("agreement_date"),
                 "agreement_value": fx.get("contract_value"),
                 "rate_vs_estimate": fx.get("rate_vs_estimate"),
                 "contractor_name": fx.get("contractor"),
                 "read_by": _human(fx.get("read_on"))}]
        human_on = fx.get("read_on")
    return rows, human_on


def prefer_hand_reading(rows: list, filled) -> tuple[list, str | None]:
    """A hand reading wins over model rows. It has no file name or periods,
    so take those from the model read of the same paper (same agreement
    date), when there is one. filled(v) says whether a value is present.
    Returns (rows, date of the hand reading or None)."""
    hand = [x for x in rows if is_hand(x.get("read_by"))]
    if not hand:
        return rows, None
    h = hand[0]
    same = [x for x in rows if x is not h and x.get("agreement_date") == h.get("agreement_date")]
    return [{**(same[0] if same else {}), **{k: v for k, v in h.items() if filled(v)}}], hand_date(h.get("read_by"))


# ---------------------------------------------------------------- origin
def fix_origin_rows(sn: dict, fixes: list | None = None, value=lambda v: v) -> None:
    """sn = {job: [sanction rows]}. A wrong "who asked for it" group, read by
    eye, is cleared while the read still says 'was'."""
    fixes = load("origin") if fixes is None else fixes
    for fx in fixes:
        for x in sn.get(fx["job"], []):
            if x.get("filename") == fx["file"] and value(x.get("request_source")) == fx["was"]:
                x["request_source"] = None


# ---------------------------------------------------------------- amounts
def amount_check_text(why: str) -> str:
    """Rule text shown under the event, from the correction's 'why'."""
    m = re.search(r"agrees with (.+?) \(Rs", why)
    return ("the amount read was 100 times too high (decimal point dropped); "
            f"divided by 100, it matches {m.group(1) if m else 'another document'}")


def fix_amounts(pages: dict, fixes: dict | None = None) -> set:
    """pages = {work key: page}, before they are written. Returns the keys changed."""
    fixes = load("amount") if fixes is None else fixes
    changed = set()
    for key, by_event in fixes.items():
        page = pages.get(key)
        if not page:
            continue
        for e in page["events"]:
            fx = by_event.get(e["type"])
            if not fx or e.get("value") != fx["was"]:
                continue
            e["value"] = fx["value"]
            rv = e.setdefault("review", {})
            rv["auto_checked"] = True
            rv["check"] = "; ".join(c for c in [rv.get("check"), fx.get("check") or amount_check_text(fx["why"])] if c)
            changed.add(key)
    return changed


# ---------------------------------------------------------------- ward names
def fix_ward_name(key: str, name: str, fixes: dict | None = None) -> str:
    """The corrected English name of 2025 ward `key`, while the map still says 'was'."""
    fixes = load("ward_name") if fixes is None else fixes
    f = fixes.get(str(key).lower())
    return f["name"] if f and f.get("was") == name else name
