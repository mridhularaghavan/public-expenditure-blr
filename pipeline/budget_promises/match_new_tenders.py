"""Add-on match: tenders that appeared after the 29 Oct 2026 copy, against the
works promises already on the review sheet. The existing sheet is not re-run
(Gemini's matches shift between runs; the hand verdicts must stay put).

New tenders = in the 1 Nov mirror copy but not the 29 Oct copy, plus the KPPP
pull of works tenders published 29 Oct - 8 Nov (data/kppp_works_*.csv) that the
1 Nov copy lacks. KPPP rows have no value and no description: title only.

Also lists tenders already matched on the sheet whose status changed between
the 29 Oct and 1 Nov copies (no model call).

Usage: python3 match_new_tenders.py
Output: new_tenders_2026-11-08.csv (one row per promise x new tender match),
        status_changes_2026-11-01.csv, raw/new_matches_<corp>.json
"""
import json, re, sys
from pathlib import Path
import pandas as pd
from google import genai
from google.genai import types

from match_tenders import HERE, MODEL, SHARED, NUMBER_ONLY, extract_cc

sys.path.append(str(Path(__file__).resolve().parents[2]))  # repo, for ped.config
from ped import config  # noqa: E402
from ped import models  # noqa: E402
DATA = config.DATA_DIR / "data"
OLD = DATA / "tenders_2026-10-29.parquet"
NEW = DATA / "tenders_2026-11-01.parquet"
KPPP = DATA / "kppp_works_2026-10-29_to_11-08.csv"
CORPS = ["Central", "East", "North", "South", "West"]

PROMPT = """Below are (A) promises from the 2026-27 budget speech of the Bengaluru {corp} City Corporation,
and (B) NEW tenders published on the KPPP portal between 29 October and 8 November 2026.

For each tender, say which promises (if any) it carries out.
- "strong": the tender names the same specific work AND the same place (or the same named asset).
- "medium": the same specific kind of work (e.g. rainwater harvesting in parks, lake fencing, Miyawaki forest),
  no place named in the promise, or the place fits.
- "programme": the promise is a corporation-wide programme of one kind of work (e.g. "park maintenance works
  for 2026-27", "lake development works") and the tender is one ward-level piece of exactly that kind of work.
- Do NOT match on a broad sector alone. "Road maintenance in ward 40" does not match "Rs 667 crore arterial roads".
- Broad money pots (all capital works, municipal bonds, all ward roads) get no matches.
- Tenders marked [GBA], [B-SMILE], [BBMP] or [GBDA] are by city-wide agencies. Match them only when the place
  or project fits this corporation's promise.
- Most tenders will match nothing. That is fine.

Return JSON: {{"matches": [{{"tender": "<tender id>", "promise_id": "...", "strength": "strong|medium|programme",
  "reason": "<max 15 words>"}}]}}
List only matches.

(A) PROMISES
{promises}

(B) NEW TENDERS  (id | published | status | title, with the description where the title is only a reference number)
{tenders}
"""


def new_tenders():
    old = pd.read_parquet(OLD, columns=["tenderNumber", "status"])
    new = pd.read_parquet(NEW, columns=["tenderNumber", "department", "publishedDate", "status",
                                        "estimatedValue", "title", "description"])
    keep = [f"Bengaluru {c} City Corporation" for c in CORPS] + list(SHARED)
    new = new[new.department.isin(keep)]
    a = new[~new.tenderNumber.isin(old.tenderNumber)].copy()
    a["source"] = "mirror 1 Nov"
    k = pd.read_csv(KPPP)
    k = k[~k.tender_number.isin(new.tenderNumber)]
    b = pd.DataFrame({"tenderNumber": k.tender_number, "department": k.department, "publishedDate": k.published,
                      "status": k.status, "estimatedValue": None, "title": k.title, "description": "",
                      "source": "KPPP pull"})
    t = pd.concat([a, b], ignore_index=True)
    changed = new.merge(old, on="tenderNumber", suffixes=("", "_29oct"))
    changed = changed[changed.status != changed.status_29oct]
    return t, changed


def label(r):
    title = " ".join(str(r.title).split())
    desc = " ".join(str(r.description or "").split())
    l = f"{title} :: {desc[:220]}" if (NUMBER_ONLY.match(title) or len(title) < 25) and desc else title[:260]
    return f"[{SHARED[r.department]}] {l}" if r.department in SHARED else l


def main():
    t, changed = new_tenders()
    t["label"] = t.apply(label, axis=1)
    sheet = pd.read_csv(HERE / "review_all.csv")
    client = None
    rows = []
    for corp in CORPS:
        works = sheet[sheet.corporation == corp]
        tc = t[t.department.eq(f"Bengaluru {corp} City Corporation") | t.department.isin(SHARED)].reset_index(drop=True)
        tc["tid"] = [f"N{i:03d}" for i in range(len(tc))]
        plines = "\n".join(f"{r.promise_id} | {r.sector} | {r.what} | places: {r.places if pd.notna(r.places) else '-'}"
                           f" | quote: {r.quote}" for _, r in works.iterrows())
        tlines = "\n".join(f"{r.tid} | {str(r.publishedDate)[:10]} | {r.status} | {r.label}" for _, r in tc.iterrows())
        raw = HERE / "raw" / f"new_matches_{corp.lower()}.json"
        if raw.exists():
            ans = json.loads(raw.read_text())
        else:
            client = client or genai.Client(api_key=extract_cc.load_key())
            prompt = PROMPT.format(corp=corp, promises=plines, tenders=tlines)
            for _ in range(3):
                r = client.models.generate_content(
                    model=MODEL, contents=prompt,
                    config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0,
                                                       max_output_tokens=30000))
                try:
                    json.loads(r.text)
                    break
                except (TypeError, ValueError) as e:
                    print("  retry:", e, file=sys.stderr)
            else:
                sys.exit(f"{corp}: no valid answer")
            ans = {"model": MODEL, "prompt_sha": models.stamp(MODEL, prompt)["prompt_sha"],
                   "text": r.text, "usage": r.usage_metadata.model_dump() if r.usage_metadata else None}
            raw.write_text(json.dumps(ans, ensure_ascii=False, indent=1))
        tix = tc.set_index("tid")
        wix = works.set_index("promise_id")
        n = 0
        for m in json.loads(ans["text"])["matches"]:
            if m["tender"] not in tix.index or m["promise_id"] not in wix.index:
                continue
            tr, p = tix.loc[m["tender"]], wix.loc[m["promise_id"]]
            n += 1
            rows.append({"corporation": corp, "promise_id": m["promise_id"], "what": p.what,
                         "current_verdict": p.verdict, "tender_number": tr.tenderNumber,
                         "published": str(tr.publishedDate)[:10], "status": tr.status, "source": tr.source,
                         "strength": m["strength"], "tender_title": tr.label, "reason": m["reason"],
                         "claude_check": "", "claude_note": ""})
        print(f"{corp}: {len(tc)} new tenders, {n} matches")
    out = pd.DataFrame(rows)
    out.to_csv(HERE / "new_tenders_2026-11-08.csv", index=False)

    # status changes of tenders already on the sheet
    on_sheet = set(re.findall(r"([A-Z]+/\d{4}-\d{2}/[^\s\[]+)", " ".join(sheet.model_matched_tenders.dropna())))
    ch = changed[changed.tenderNumber.isin(on_sheet)][["tenderNumber", "department", "status_29oct", "status", "title"]]
    ch.to_csv(HERE / "status_changes_2026-11-01.csv", index=False)
    print(len(t), "new tenders;", len(out), "matches;", len(ch), "of", len(changed), "status changes touch the sheet")


if __name__ == "__main__":
    main()
