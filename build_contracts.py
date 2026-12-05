#!/usr/bin/env python3
"""
Build the contract layer: what was actually agreed, against what was sanctioned.

    python3 build_contracts.py

Reads  pilot/tender_link/state.json   (vision output over WO-4, WO-6, WO-9)
       ped-map/data/roads.json        (the sanctioned amount per work)
Writes ped-map/data/contracts.json

THE FINDING THIS RESTS ON
-------------------------
Reading the agreements returned TWO money figures for most jobs. One equals
the sanctioned amount on the Road History sheet. The other is lower, and
consistently so:

    103-22-000013   87,39,043  of  1,00,00,000   87.4%
    128-20-000078  2,64,68,066 of  3,00,00,000   88.2%
    153-23-000001   34,05,360  of    40,00,000   85.1%
    152-23-000005  1,64,94,002 of  2,00,00,000   82.5%

That lower figure is the awarded contract value — the percentage below
estimate that the contractor bid. It is the number the KPPP export does NOT
have: in `tenders-filtered-2026-09-17.xlsx`, `value` is a byte-for-byte copy
of `estimatedValue` in 27,966 of 27,968 rows, so the awarded price is absent
there. The agreement carries it.

HOW A FIGURE IS ACCEPTED
------------------------
A model read these off a scan, so nothing is taken on trust. Each candidate
must pass arithmetic, not a confidence score:

  * A value equal to the sanctioned amount is the ESTIMATE restated, not the
    contract. Label it, do not use it.
  * The contract value must be at or below the sanctioned amount, and not
    absurdly below. Outside 0.50 to 1.02 it is rejected as a misread.
  * Where the bills are known, the contract value is compared with what was
    actually paid NET. Gross includes taxes and deductions — the median gross
    is 1.127x the contract while net is 1.027x — so comparing on gross
    manufactures an overrun that is not there.

WHEN THE SANCTION ITSELF IS WRONG
---------------------------------
Judging a candidate against the sanction alone assumes the sanction is right.
On 091-23-000013 it is not: the Road History sheet prints `Sanctioned Amount:
100000`, while the agreement says 8,79,379 and BBMP's own bills paid
10,36,037. The correct contract value scored 8.8x and was thrown out. A wrong
sanction deleted a right figure.

So a candidate rejected by the sanction gets a second, independent test
against the money that actually moved:

  * within 0.75 to 1.35 of NET paid -> it is this job's contract value, and
    the SANCTION is the figure out of step. Accept it, and record the clash.
  * 3x NET paid or more -> the agreement covers a family of sibling jobs and
    this is the family total. 150-21-000015 and -000016 each carry ~7.97 cr
    against a 99.99 lakh sanction, about 8 x it. 052-23-000001 carries
    8,77,77,126 — near enough the 8,77,10,806 accepted for its sibling
    052-23-000003. That is not a misread and must never be shown as one
    job's contract.

Nothing is corrected. Where the documents disagree, every figure is kept
with the document it is printed on, and the disagreement is published.

Every output carries `method` and `confidence`, per the standing rule.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from review_gate import held_jobs

ROOT = Path(__file__).resolve().parent


def _path(var: str, default: Path) -> Path:
    """Run-path override, as in the read steps."""
    import os
    v = os.environ.get(var)
    return Path(v).expanduser().resolve() if v else default


STATE = _path("TENDER_OUT", ROOT / "pipeline" / "tender_link_current") / "state.json"
# The unambiguous text-layer links: one indent per job, already checked
# against the real tenders workbook by tender_link.py's report step.
TENDER_LINKS = _path("TENDER_OUT", ROOT / "pipeline" / "tender_link_current") / "links.json"
# Links found the other way round: the work name on the Road History sheet
# matched to a tender title, then confirmed by the BBMP notification number
# printed in both the tender's documents and the job's. Most of these are old
# eProc tenders, which the job's own papers almost never cite by indent.
TITLE_LINKS = _path("TITLE_LINKS", ROOT / "pipeline" / "tender_title_links.json")
ROADS = _path("ROADS_OUT", ROOT / "data" / "roads.json")
DOCUMENTS = _path("DOCS_OUT", ROOT / "data" / "documents.json")
OUT = _path("CONTRACTS_OUT", ROOT / "data" / "contracts.json")
# Every completion-certificate run writes <run>/completion.json. There is more
# than one run and they do NOT overlap: the pilot read 17 works, the scale-up
# read a different 46. Reading only one silently drops the other's jobs. Glob.
CC_GLOB = _path("CC_GLOB", ROOT / "pipeline")
# A model misreading one scan is a TRANSCRIPTION error, not two documents
# disagreeing. The rule above — nothing is corrected, publish the disagreement
# — governs the second. This file governs the first: where a page was re-read
# by eye and the extraction was simply wrong, the right value is recorded here
# with its evidence. completion.json is regenerated output, so a hand edit
# there dies on the next run and the wrong value returns looking fresh.
CC_FIX = _path("CC_FIX", ROOT / "data" / "corrections" / "cc_corrections.json")
# The same rule for agreements: a signed agreement re-read by eye wins over
# the model's read of it, and records what the model said under "was".
AG_FIX = _path("AG_FIX", ROOT / "data" / "corrections" / "agreement_corrections.json")

# A contract is bid below the estimate, sometimes well below, but never a
# tenth of it and never above it by more than rounding. Outside this band the
# number was misread.
RATIO_MIN, RATIO_MAX = 0.50, 1.02
# Treat a value within this fraction of the sanction as "the same number".
SAME = 0.005
# Second gate, against money that actually moved. Net, not gross, for the
# reason in the docstring.
PAY_MIN, PAY_MAX = 0.75, 1.35
# At or above this multiple of net paid, the figure belongs to a family of
# jobs, not to this one.
PACKAGE_MIN = 3.0
# Paid this much more than sanctioned and the sanction cannot be trusted.
SANCTION_DOUBTED = 1.5


def num(v):
    try:
        f = float(v)
        return f if f > 0 else None
    except (TypeError, ValueError):
        return None


def clean_name(s):
    s = str(s or "").strip()
    return s if s and s.lower() not in ("null", "none", "n/a") else None


def load_completion() -> dict:
    """What the Completion Certificate says, across every CC run on disk.

    The CC is the fourth money figure and the only one written AFTER the work
    finished. It also carries the date the work was declared complete, which
    is the date the defect liability clock starts from.
    """
    out, seen = {}, []
    for f in sorted(CC_GLOB.glob("*/completion.json")):
        try:
            works = json.loads(f.read_text()).get("works") or []
        except (OSError, ValueError):
            continue
        seen.append(f"{f.parent.name}:{len(works)}")
        for w in works:
            job = w.get("job")
            if not job:
                continue
            prev = out.get(job)
            # A later run wins, but a run that found nothing must never blank
            # out a run that found something.
            if prev and w.get("completion_date") is None and prev.get(
                    "completion_date") is not None:
                continue
            out[job] = w
    if seen:
        print("completion runs read: " + ", ".join(seen))

    if CC_FIX.exists():
        fixes = json.loads(CC_FIX.read_text()).get("corrections") or {}
        for job, fix in fixes.items():
            rec = out.setdefault(job, {"job": job})
            for field in ("completion_date", "final_cost", "saving", "excess",
                          "verdict", "statement"):
                if field in fix:
                    rec[field] = fix[field]
            rec["corrected"] = {k: v for k, v in fix.items() if k not in (
                "completion_date", "final_cost", "saving", "excess",
                "verdict", "statement")}
        print(f"hand-verified corrections applied: {len(fixes)}")
    return out


def load_tender_links() -> dict:
    """The unambiguous tender for a job, read for free off the text layer of
    its own WO-4 (Schedule B/BoQ) and WO-9 (Tender notification) documents,
    and checked against the real tenders workbook — an indent matching no
    known tender is never accepted. Where a job was retendered, the workbook
    carries one row per call; the most recent is what BBMP is currently
    running the work under, so that is what is shown, with the earlier calls
    counted rather than dropped.
    """
    raw = json.loads(TENDER_LINKS.read_text()) if TENDER_LINKS.exists() else {}
    # A document-read link wins over a title match, except where the title
    # file names that exact link as wrong and says why (see "replaces").
    if TITLE_LINKS.exists():
        for job, rec in json.loads(TITLE_LINKS.read_text())["links"].items():
            held = raw.get(job)
            if held and held.get("indent") != (rec.get("replaces") or {}).get("indent"):
                continue
            raw[job] = rec
    out = {}
    for job, rec in raw.items():
        calls = rec.get("tenders") or []
        if not calls:
            continue
        current = calls[-1]
        ev = current.get("estimated_value")
        ev = num(ev) if ev not in (None, "") else None
        out[job] = {
            "indent": rec.get("indent"),
            "tender_number": current.get("tender_number"),
            "published": current.get("published"),
            "closes": current.get("closes"),
            "status": current.get("status"),
            "estimated_value": ev,
            "prior_calls": len(calls) - 1,
            "method": rec.get("method"),
            "confidence": rec.get("confidence"),
            "portal": current.get("source"),
            "replaces": rec.get("replaces"),
            "quoted_bid": rec.get("quoted_bid"),
        }
    return out


def build_disagreement(job, sanc, best, basis, paid_gross, rh, doc_url):
    """The figures BBMP printed, side by side, when they do not agree.

    Nothing here is corrected, averaged or ranked. Each amount is kept with
    the document it is printed on, and the reader decides. Publishing a
    figure BBMP never printed would be a worse error than publishing two
    that clash.
    """
    doubted = bool(sanc and paid_gross and paid_gross / sanc > SANCTION_DOUBTED)
    if not doubted and basis != "payment_match":
        return None

    figures = []
    if sanc:
        figures.append({"label": "Sanctioned", "value": sanc,
                        "source": "Road History sheet",
                        "slot": "WB-RH",
                        "doc": (rh or {}).get("filename"),
                        "url": (rh or {}).get("url")})
    if best:
        figures.append({"label": "Agreed", "value": int(round(best["value"])),
                        "source": "Agreement",
                        "slot": best.get("slot"),
                        "doc": best.get("doc"),
                        "url": doc_url.get(best.get("doc"))})
    if paid_gross:
        figures.append({"label": "Paid, gross", "value": paid_gross,
                        "source": "BBMP bill ledger",
                        "slot": None, "doc": None, "url": None})
    if len(figures) < 2:
        return None

    # Name which figure is the odd one out. Where the sheet and the agreement
    # agree with each other, it is the payment that stands apart, and saying
    # "the sanction is contradicted" would point at the wrong document.
    if basis == "sanction_band":
        kind = "payment_far_above_sheet_and_agreement"
        note = ("The sheet and the agreement agree. What BBMP paid does not "
                "match either.")
    elif doubted:
        kind = "sanction_contradicted_by_payment"
        note = ("The sanctioned amount on the sheet is far below both the "
                "agreement and what BBMP paid.")
    else:
        kind = "sanction_contradicted_by_agreement"
        note = ("The sanctioned amount on the sheet does not match the "
                "agreement or what BBMP paid.")

    return {
        "kind": kind,
        "figures": figures,
        "note": note,
        "adjudicated": False,
    }


def main() -> None:
    if not STATE.exists():
        raise SystemExit(f"{STATE} not found — run pilot/tender_link.py first")
    state = json.loads(STATE.read_text())
    roads = json.loads(ROADS.read_text())
    docs = json.loads(DOCUMENTS.read_text()) if DOCUMENTS.exists() else {"money": {}}
    money = docs.get("money", {})
    completion = load_completion()
    tender_links = load_tender_links()
    agreement_fix = (json.loads(AG_FIX.read_text()).get("corrections") or {}
                     if AG_FIX.exists() else {})

    # Every published figure has to name the document it is printed on, so
    # index the file list by filename, and remember each job's Road History
    # sheet — that is where the sanctioned amount is printed.
    doc_url, rh_doc = {}, {}
    for job, items in (docs.get("documents") or {}).items():
        for it in items:
            doc_url[it["filename"]] = it["url"]
            if it["slot"] == "WB-RH" and job not in rh_doc:
                rh_doc[job] = it

    sanctioned, contractor_rh = {}, {}
    for r in roads["roads"]:
        for w in r["works"]:
            if w.get("sanctioned"):
                sanctioned[w["job_number"]] = w["sanctioned"]
            if w.get("contractor"):
                contractor_rh.setdefault(w["job_number"], w["contractor"])

    seen = defaultdict(lambda: {"values": [], "dates": set(), "names": set(),
                                "notifs": set(), "indents": set()})
    for rec in state.values():
        job = rec["job"]
        for src in ("vision", "deep"):
            g = rec.get(src)
            if not isinstance(g, dict) or "error" in g:
                continue
            s = seen[job]
            v = num(g.get("agreement_value"))
            if v:
                s["values"].append({"value": v, "slot": rec["slot"],
                                    "doc": rec["filename"], "pass": src})
            if g.get("agreement_date"):
                s["dates"].add(str(g["agreement_date"])[:10])
            n = clean_name(g.get("contractor_name"))
            if n:
                s["names"].add(n)
            if g.get("tender_notification_number"):
                s["notifs"].add(str(g["tender_notification_number"]).strip())
        for ind in rec.get("indents_known") or []:
            seen[job]["indents"].add(ind)

    # A job earns a card entry from ANY of three sources — an agreement
    # record, a read completion certificate, or a verified tender — not
    # only the first. Without this, a job whose WO-6 was never run through
    # the agreement pipeline gets no entry at all, so its completion
    # certificate (already read, sitting right here) has nothing to attach
    # to. Touching seen[job] on a defaultdict creates its empty shape; the
    # loop below already treats an empty one as "no agreement data".
    for job in completion:
        seen[job]
    for job in tender_links:
        seen[job]
    # Held back on the review page: no card entry at all.
    held = held_jobs()
    for job in held:
        seen.pop(job, None)

    out, tally = {}, defaultdict(int)
    for job, s in sorted(seen.items()):
        sanc = sanctioned.get(job)
        # Compare against NET, not gross. Gross carries taxes and deductions
        # on top: across these jobs the median gross/contract is 1.127 while
        # net/contract is 1.027. Flagging on gross invents overruns.
        m = money.get(job) or {}
        paid_net, paid_gross = m.get("net_paid"), m.get("gross_paid")
        cands = []
        for c in s["values"]:
            v = c["value"]
            rec = dict(c)
            if sanc:
                ratio = v / sanc
                rec["ratio_to_sanctioned"] = round(ratio, 4)
                if abs(ratio - 1) <= SAME:
                    rec["verdict"] = "equals_sanctioned"     # the estimate
                elif RATIO_MIN <= ratio <= RATIO_MAX:
                    rec["verdict"] = "contract_value"
                else:
                    rec["verdict"] = "out_of_band"           # misread
            else:
                rec["ratio_to_sanctioned"] = None
                rec["verdict"] = "no_sanction_to_check"

            # The sanction gate assumes the sanction is right. Where it is
            # not, the bills say so. Only a candidate the sanction rejected
            # gets this second test — a value already inside the band needs
            # no rescuing.
            if rec["verdict"] == "out_of_band" and paid_net:
                to_net = v / paid_net
                rec["ratio_to_net_paid"] = round(to_net, 4)
                if PAY_MIN <= to_net <= PAY_MAX:
                    rec["verdict"] = "matches_payment"
                elif to_net >= PACKAGE_MIN:
                    rec["verdict"] = "package_level"
            cands.append(rec)

        # Several documents may restate the same figure. Take the lowest
        # accepted value: a contract is not bid upward.
        accepted = [c for c in cands if c["verdict"] == "contract_value"]
        basis = "sanction_band"
        if not accepted:
            accepted = [c for c in cands if c["verdict"] == "matches_payment"]
            basis = "payment_match" if accepted else basis
        best = min(accepted, key=lambda c: c["value"]) if accepted else None

        flag = None
        if best and paid_net:
            over = paid_net / best["value"]
            if over > 1.25:
                flag = f"net paid is {over:.2f}x the agreed amount — check"
            elif over < 0.5:
                flag = ("net paid is far below the agreed amount — part billed, "
                        "or the bills do not cover this contract")

        # A figure accepted because it matches the payment says nothing about
        # a discount: the sanction it would be measured against is the number
        # under doubt. Leave it empty rather than print a negative discount.
        by_sanction = bool(best) and basis == "sanction_band"

        disagreement = build_disagreement(
            job, sanc, best, basis, paid_gross, rh_doc.get(job), doc_url)

        entry = {
            "job_number": job,
            "sanctioned": sanc,
            "contract_value": best["value"] if best else None,
            "discount_pct": (round(100 * (1 - best["ratio_to_sanctioned"]), 1)
                             if by_sanction and best.get("ratio_to_sanctioned")
                             else None),
            "method": (None if not best else
                       "agreement_read_by_vision, checked against the sanctioned "
                       "amount" if by_sanction else
                       "agreement_read_by_vision, checked against the amount "
                       "actually paid — the sanctioned amount disagrees"),
            "confidence": ("none" if not best else
                           "medium" if by_sanction else "low"),
            "confidence_note": (
                "No agreement document has been read for this job — this is "
                "not evidence one does not exist."
                if not best and not cands else
                "No value in the agreement passed the arithmetic check."
                if not best else
                "A model read this from a scan. It is accepted only because it "
                "sits below the sanctioned amount and within a plausible band. "
                "It is not confirmed against a second document."
                if by_sanction else
                "This figure is far above the sanctioned amount on the Road "
                "History sheet, but within a plausible band of what BBMP "
                "actually paid. The two documents disagree and we have not "
                "decided which is right."),
            "disagreement": disagreement,
            "agreement_date": sorted(s["dates"])[0] if s["dates"] else None,
            "contractor_on_agreement": sorted(s["names"])[:4],
            "contractor_on_road_history": contractor_rh.get(job),
            "tender_notification_numbers": sorted(s["notifs"])[:4],
            "tender_indent": sorted(s["indents"])[0] if s["indents"] else None,
            "paid_net": paid_net,
            "paid_gross": paid_gross,
            "net_vs_contract": (round(paid_net / best["value"], 3)
                                if best and paid_net else None),
            "payment_flag": flag,
            "candidates": cands,
        }

        # --- the completion layer. Kept as its own named block so a CERTIFIED
        # final cost can never be mistaken for a value read off an agreement.
        # Different document, different date, different confidence.
        cc = completion.get(job)
        if cc:
            entry["completion"] = {
                "completed_on": cc.get("completion_date"),
                "final_cost": cc.get("final_cost"),
                "saving": cc.get("saving"),
                "excess": cc.get("excess"),
                "verdict": cc.get("verdict"),
                "stated": cc.get("statement"),
                "note": cc.get("note") or None,
                "method": "completion_certificate_read_by_vision",
                "confidence": ("low" if "inconsistent" in (cc.get("verdict") or "")
                               else "medium"),
                "source_slot": "WB-CC",
            }
            # extract_cc.py judged the final cost against whatever sanction it
            # had then, often the certificate's own. The card shows the Road
            # History sanction, so judge again against that one, with the same
            # 0.4-1.6 band. Outside it, the certificate is almost always a
            # package's or another work's: keep the date, drop the money.
            comp, sanc = entry["completion"], entry.get("sanctioned")
            final = comp["final_cost"]
            if final and sanc and not cc.get("corrected"):
                ratio = final / sanc
                if not 0.40 <= ratio <= 1.60:
                    comp.update(final_cost=None, saving=None, excess=None,
                                verdict="rejected", confidence="low",
                                note=f"final cost on the certificate is {ratio:.2f}x "
                                     f"this work's sanction: likely a package or "
                                     f"another work's figure")
                    tally["completion_money_rejected"] += 1
                elif "inconsistent" not in (comp["verdict"] or ""):
                    comp["verdict"] = "overran" if final > sanc else "under sanction"
            # A field checked against the page by eye is no longer a model
            # guess. Say so, and say why.
            fix = cc.get("corrected")
            if fix:
                entry["completion"]["corrected"] = fix
                entry["completion"]["method"] = fix.get("method") or "re-read by eye"
                entry["completion"]["confidence"] = fix.get("confidence") or "high"
            tally["with_completion"] += 1
        else:
            entry["completion"] = None

        # --- the tender. Read off the job's own WO-4/WO-9 text layer and
        # checked against the real tenders workbook, so a link here is never
        # a guess — but most jobs have none, because the two systems mostly
        # do not print a shared key. Absence is not evidence of no tender.
        entry["tender"] = tender_links.get(job)
        if entry["tender"]:
            tally["with_tender"] += 1

        # --- the signed agreement, re-read by eye. The date and the
        # notification number are the agreement's own, so they replace the
        # model's, which on a shared job number can come from the other
        # work's papers. The contract value is only confirmed, never
        # introduced: where the arithmetic gate rejected it (a package-level
        # price), a human read does not make it this job's contract.
        fix = agreement_fix.get(job)
        if fix:
            entry["agreement_date"] = fix.get("agreement_date") or entry["agreement_date"]
            if fix.get("tender_notification_number"):
                entry["tender_notification_numbers"] = [fix["tender_notification_number"]]
            if fix.get("contractor"):
                entry["contractor_on_agreement"] = [fix["contractor"]]
            if entry["contract_value"] and fix.get("contract_value") and abs(
                    entry["contract_value"] - fix["contract_value"]) <= 1:
                entry["method"] = fix["method"]
                entry["confidence"] = fix["confidence"]
                entry["confidence_note"] = ("Read by eye from the signed "
                                            "agreement. Not audited.")
            entry["agreement"] = {k: v for k, v in fix.items()}
            tally["agreement_read_by_eye"] += 1

        out[job] = entry
        tally["jobs"] += 1
        tally["with_contract_value"] += 1 if best else 0
        tally["with_indent"] += 1 if s["indents"] else 0
        tally["flagged"] += 1 if flag else 0
        tally["disagreements"] += 1 if disagreement else 0
        tally["package_level_rejected"] += 1 if any(
            c["verdict"] == "package_level" for c in cands) else 0

    payload = {
        "generated": roads["generated"],
        "scope": roads["scope"],
        "source": "WO-6 Agreement, WO-4 Schedule B and WO-9 Tender notification, "
                  "read by vision; every figure checked against the sanctioned "
                  "amount from the Road History sheet.",
        "caveat": "The contract value is read from a scanned document by a "
                  "model. It is checked by arithmetic, not confirmed by a "
                  "second source. Never present it as audited.",
        "counts": dict(tally),
        "contracts": out,
    }
    OUT.write_text(json.dumps(payload, indent=1))

    print(f"{tally['jobs']} jobs")
    print(f"  contract value accepted : {tally['with_contract_value']}")
    print(f"  tender indent linked    : {tally['with_indent']}")
    print(f"  payment flags raised    : {tally['flagged']}")
    print(f"  documents disagree      : {tally['disagreements']}")
    print(f"  package totals rejected : {tally['package_level_rejected']}")
    print(f"  completion cert read    : {tally['with_completion']}")
    print(f"  tender verified         : {tally['with_tender']}")
    print(f"\nwrote {OUT}\n")
    print(f"{'job':<16}{'sanctioned':>14}{'contract':>14}{'below':>8}  flag")
    for job, e in out.items():
        if not e["contract_value"]:
            print(f"{job:<16}{e['sanctioned'] or 0:>14,}{'—':>14}{'':>8}  "
                  f"no value passed")
            continue
        # A value can pass its own check while the discount is unknown,
        # because the discount needs a sanctioned amount and some sheets do
        # not print one. Show that as a dash rather than dying on the format.
        cut = f"{e['discount_pct']:>6}%" if e["discount_pct"] is not None else f"{'—':>7}"
        print(f"{job:<16}{e['sanctioned'] or 0:>14,}{e['contract_value']:>14,.0f}"
              f"{cut}  {e['payment_flag'] or ''}")


if __name__ == "__main__":
    main()
