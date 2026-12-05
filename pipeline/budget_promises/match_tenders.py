"""Match budget-speech promises of one corporation to that corporation's
KPPP tenders published since 1 April 2026 (the budget year).

Method: one Gemini call sees every works promise and every tender title, and
proposes matches with a reason and a strength. The model only proposes.
Every link carries method = "gemini_title_match" and needs human review.

A retendered or recalled work appears as several tenders. All copies are
kept; the promise status uses the best one (awarded > in evaluation > other).

Usage: python3 match_tenders.py West
Output: matches_<corp>.json (raw), promise_status_<corp>.csv
"""
import json, sys
from pathlib import Path
import re
import pandas as pd
from google import genai
from google.genai import types

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import extract_cc  # noqa: E402  (load_key)

sys.path.append(str(Path(__file__).resolve().parents[2]))  # repo, for ped.config
from ped import config  # noqa: E402
from ped import models  # noqa: E402
TENDERS = config.DATA_DIR / "data" / "tenders_2026-10-29.parquet"
MODEL = models.FLASH
FROM = "2025-11-01"     # whole tender copy; earlier tenders are flagged
# Date printed on each speech. Central prints none: assumed 27 Mar (the others are 27-28 Mar).
SPEECHES_DATE = {"West": "2026-03-27", "East": "2026-03-27", "South": "2026-03-28",
                 "North": "2026-03-28", "Central": "2026-03-27"}
WORKS_KINDS = {"new_allocation", "plan_only", "ongoing"}
SKIP_SECTORS = {"it_systems", "welfare", "education", "health"}
SHARED = {"Greater Bengaluru Authority": "GBA", "Bengaluru Smart Infrastructure Limited": "B-SMILE",
          "Bruhat Bengaluru Mahanagara Palike": "BBMP", "Greater Bengaluru Development Authority": "GBDA"}
NUMBER_ONLY = re.compile(r"^[A-Za-z()]+(/[A-Za-z0-9() .-]+)+$")   # e.g. EE/BWCC/SD/TEND/07/2026-27/Call-2
STATUS_RANK = {"AWARDED": 4, "EVALUATION_COMPLETED": 3, "UNDER_EVALUATION": 3, "PUBLISHED": 2, "CLOSED": 2,
               "EVALUATION_SUSPENDED": 1, "RETENDERED": 1, "RECALLED": 0, "NO_BIDS_RECEIVED": 0}

PROMPT = """Below are (A) promises from the 2026-27 budget speech of the Bengaluru {corp} City Corporation,
and (B) tenders that corporation published on the KPPP portal from 1 April 2026.

For each promise, find the tenders that carry out THAT promise.
- "strong": the tender names the same specific work AND the same place (or the same named asset).
- "medium": the same specific kind of work (e.g. rainwater harvesting in parks, lake fencing, Miyawaki forest),
  no place named in the promise, or the place fits.
- "programme": the promise is a corporation-wide programme of one kind of work (e.g. "park maintenance works
  for 2026-27", "lake development works", "annual SWD maintenance") and the tender is one ward- or
  constituency-level piece of exactly that kind of work. List at most 15 such tenders, preferring the latest live ones.
- Do NOT match on a broad sector alone. "Road maintenance in ward 40" does not match "Rs 667 crore arterial roads".
- Broad money pots (all capital works, municipal bonds, all ward roads) get no matches: mark them "too_broad".
- A tender can match more than one promise.
- Tenders marked [GBA], [B-SMILE], [BBMP] or [GBDA] are by city-wide agencies, not the corporation. Match them
  only when the place or project fits this corporation's promise.

Return JSON: {{"results": [{{"promise_id": "...", "too_broad": true/false,
  "matches": [{{"tender": "<tender id>", "strength": "strong|medium|programme", "reason": "<max 15 words>"}}]}}]}}
Give one result for every promise, even with no matches.

(A) PROMISES
{promises}

(B) TENDERS  (id | published | status | estimated value Rs | title, with the description where the title is only a reference number)
Tenders published before {speech} came before the speech. Match them too: they can be the work the speech reports.
{tenders}
"""


def main(corp):
    SPEECH = SPEECHES_DATE[corp]
    pr = pd.DataFrame([json.loads(l) for l in open(HERE / f"promises_{corp.lower()}.jsonl")])
    works = pr[pr.kind.isin(WORKS_KINDS) & ~pr.sector.isin(SKIP_SECTORS)].copy()

    t = pd.read_parquet(TENDERS, columns=["tenderNumber", "department", "publishedDate", "awardedDate", "status",
                                          "estimatedValue", "title", "description", "placesJson"])
    # The corporation's own tenders, plus city-wide agencies that tender works for all five
    # (GBA, B-SMILE, old BBMP label, GBDA). BSWML (waste) is left out.
    own = f"Bengaluru {corp} City Corporation"
    t = t[t.department.eq(own) | t.department.isin(SHARED)]
    t = t[pd.to_datetime(t.publishedDate, utc=True, errors="coerce") >= pd.Timestamp(FROM, tz="UTC")].copy()
    t["tid"] = [f"T{i:04d}" for i in range(len(t))]

    plines = "\n".join(
        f'{r.item_id} | {r.kind} | {r.sector} | {r.what} | places: {", ".join(r.places) or "-"}'
        f' | count: {r["count"] if pd.notna(r["count"]) else "-"} | quote: {r.quote}'
        for _, r in works.iterrows())
    def label(r):
        title = " ".join(str(r.title).split())
        desc = " ".join(str(r.description or "").split())
        if NUMBER_ONLY.match(title) or len(title) < 25:
            return f"{title} :: {desc[:220]}"
        return title[:220]
    t["label"] = t.apply(label, axis=1)
    t["label"] = [f"[{SHARED[d]}] {l}" if d in SHARED else l for d, l in zip(t.department, t.label)]
    tlines = "\n".join(f"{r.tid} | {str(r.publishedDate)[:10]} | {r.status} | {int(r.estimatedValue or 0)} | {r.label}"
                       for _, r in t.iterrows())

    raw = HERE / f"matches_{corp.lower()}.json"
    if raw.exists():
        ans = json.loads(raw.read_text())
    else:
        client = genai.Client(api_key=extract_cc.load_key())
        prompt = PROMPT.format(corp=corp, promises=plines, tenders=tlines, speech=SPEECH)
        for attempt in range(3):
            r = client.models.generate_content(
                model=MODEL, contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0,
                                                   max_output_tokens=65000))
            try:
                json.loads(r.text)  # a cut-off answer is not saved
                break
            except (TypeError, ValueError) as e:
                print("  retry: answer not valid JSON:", e, file=sys.stderr)
        else:
            sys.exit(f"{corp}: no valid answer after 3 tries")
        ans = {"model": MODEL, "prompt_sha": models.stamp(MODEL, prompt)["prompt_sha"],
               "text": r.text, "usage": r.usage_metadata.model_dump() if r.usage_metadata else None}
        raw.write_text(json.dumps(ans, ensure_ascii=False, indent=1))
    res = {x["promise_id"]: x for x in json.loads(ans["text"])["results"]}
    tix = t.set_index("tid")

    rows = []
    for _, p in works.iterrows():
        x = res.get(p.item_id, {"matches": [], "too_broad": False})
        ms = [m for m in x.get("matches", []) if m["tender"] in tix.index]
        best = max((STATUS_RANK.get(tix.loc[m["tender"], "status"], 0) for m in ms), default=None)
        if x.get("too_broad"):
            status = "Too broad to match"
        elif not ms:
            status = "No tender found"
        elif best == 4:
            status = "Awarded"
        elif best >= 2:
            status = "Tendered, not yet awarded"
        else:
            status = "Tendered, failed or retendered"
        rows.append({
            "promise_id": p.item_id, "page": p.page, "kind": p.kind, "sector": p.sector, "what": p.what,
            "places": "; ".join(p.places), "count": p["count"], "amount_rs": p.amount_rs, "quote": p.quote,
            "status": status, "n_tenders": len(ms),
            "strengths": "; ".join(sorted({m["strength"] for m in ms})),
            "tender_value_rs": int(sum(tix.loc[m["tender"], "estimatedValue"] or 0 for m in ms)),
            "n_before_speech": sum(str(tix.loc[m["tender"], "publishedDate"])[:10] < SPEECH for m in ms),
            "tenders": " || ".join(f'{tix.loc[m["tender"], "tenderNumber"]} [{str(tix.loc[m["tender"], "publishedDate"])[:10]}, {tix.loc[m["tender"], "status"]}, '
                                   f'{m["strength"]}] {tix.loc[m["tender"], "label"][:140]}'
                                   f' -- {m["reason"]}' for m in ms),
            "method": "gemini_title_match", "human_reviewed": "",
        })
    out = pd.DataFrame(rows)
    out.to_csv(HERE / f"promise_status_{corp.lower()}.csv", index=False)
    print(len(t), "tenders since", FROM, "|", len(works), "works promises")
    print(pd.crosstab(out.kind, out.status, margins=True).to_string())
    return out


if __name__ == "__main__":
    main(sys.argv[1])
