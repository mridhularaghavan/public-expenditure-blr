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

Every output carries `method` and `confidence`, per the standing rule.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _path(var: str, default: Path) -> Path:
    """Run-path override, as in the read steps."""
    import os
    v = os.environ.get(var)
    return Path(v).expanduser().resolve() if v else default


STATE = _path("TENDER_OUT", ROOT / "pipeline" / "tender_link") / "state.json"
ROADS = _path("ROADS_OUT", ROOT / "data" / "roads.json")
DOCUMENTS = _path("DOCS_OUT", ROOT / "data" / "documents.json")
OUT = _path("CONTRACTS_OUT", ROOT / "data" / "contracts.json")

# A contract is bid below the estimate, sometimes well below, but never a
# tenth of it and never above it by more than rounding. Outside this band the
# number was misread.
RATIO_MIN, RATIO_MAX = 0.50, 1.02
# Treat a value within this fraction of the sanction as "the same number".
SAME = 0.005


def num(v):
    try:
        f = float(v)
        return f if f > 0 else None
    except (TypeError, ValueError):
        return None


def clean_name(s):
    s = str(s or "").strip()
    return s if s and s.lower() not in ("null", "none", "n/a") else None


def main() -> None:
    if not STATE.exists():
        raise SystemExit(f"{STATE} not found — run pilot/tender_link.py first")
    state = json.loads(STATE.read_text())
    roads = json.loads(ROADS.read_text())
    docs = json.loads(DOCUMENTS.read_text()) if DOCUMENTS.exists() else {"money": {}}
    money = docs.get("money", {})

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

    out, tally = {}, defaultdict(int)
    for job, s in sorted(seen.items()):
        sanc = sanctioned.get(job)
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
            cands.append(rec)

        accepted = [c for c in cands if c["verdict"] == "contract_value"]
        # Several documents may restate the same figure. Take the lowest
        # accepted value: a contract is not bid upward.
        best = min(accepted, key=lambda c: c["value"]) if accepted else None

        # Compare against NET, not gross. Gross carries taxes and deductions
        # on top: across these 16 jobs the median gross/contract is 1.127
        # while net/contract is 1.027. Flagging on gross invented an overrun
        # on 10 jobs that do not have one.
        m = money.get(job) or {}
        paid_net, paid_gross = m.get("net_paid"), m.get("gross_paid")
        flag = None
        if best and paid_net:
            over = paid_net / best["value"]
            if over > 1.25:
                flag = f"net paid is {over:.2f}x the agreed amount — check"
            elif over < 0.5:
                flag = ("net paid is far below the agreed amount — part billed, "
                        "or the bills do not cover this contract")

        entry = {
            "job_number": job,
            "sanctioned": sanc,
            "contract_value": best["value"] if best else None,
            "discount_pct": (round(100 * (1 - best["ratio_to_sanctioned"]), 1)
                             if best and best.get("ratio_to_sanctioned") else None),
            "method": ("agreement_read_by_vision, checked against the sanctioned "
                       "amount" if best else None),
            "confidence": ("medium" if best else "none"),
            "confidence_note": (
                "A model read this from a scan. It is accepted only because it "
                "sits below the sanctioned amount and within a plausible band. "
                "It is not confirmed against a second document."
                if best else
                "No value in the agreement passed the arithmetic check."),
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
        out[job] = entry
        tally["jobs"] += 1
        tally["with_contract_value"] += 1 if best else 0
        tally["with_indent"] += 1 if s["indents"] else 0
        tally["flagged"] += 1 if flag else 0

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
    print(f"\nwrote {OUT}\n")
    print(f"{'job':<16}{'sanctioned':>14}{'contract':>14}{'below':>8}  flag")
    for job, e in out.items():
        if not e["contract_value"]:
            print(f"{job:<16}{e['sanctioned'] or 0:>14,}{'—':>14}{'':>8}  "
                  f"no value passed")
            continue
        print(f"{job:<16}{e['sanctioned']:>14,}{e['contract_value']:>14,.0f}"
              f"{e['discount_pct']:>7}%  {e['payment_flag'] or ''}")


if __name__ == "__main__":
    main()
