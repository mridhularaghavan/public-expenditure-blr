#!/usr/bin/env python3
"""Second AI check of the sector of a month's new works. Rules: ped/sector_check.py.

    python3 pipeline/sector_check/run.py known      test on works with a known answer
    python3 pipeline/sector_check/run.py 2026-12    a month's new works (pipeline/bills_month/<month>/jobs.json)
    python3 pipeline/sector_check/run.py 2026-12 check   no AI: stop if any doubt is still open

Sends job number and title only. Resumable: a title already answered is not sent again.
Output: <name>/answers.json (every answer, with model and prompt stamp) and
<name>/doubtful.csv, biggest money first. A decision goes in data/lists/sector_overrides.csv.
"""
import concurrent.futures as cf
import csv
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))
from ped import models, sector_check as sc, sectors  # noqa: E402

BATCH, TITLE = 20, 1500


def load(name):
    if name == "known":
        return json.loads((HERE / "known.json").read_text())
    jobs = json.loads((HERE.parent / f"bills_month/{name}/jobs.json").read_text())["jobs"]
    return [dict(id=j["job_number"], title=j["descriptions"], ours=j.get("sector_by_rules", j["sector"]), rs=j["month_gross_rs"])
            for j in jobs if j["in_scope"]]


def ask(client, batch, model):
    from google.genai import types
    body = sc.PROMPT + "\n".join(json.dumps({"id": w["id"], "title": w["title"][:TITLE]}, ensure_ascii=False) for w in batch)
    want = {w["id"] for w in batch}
    for _ in range(3):
        try:
            r = client.models.generate_content(model=model, contents=body, config=types.GenerateContentConfig(
                temperature=0, response_mime_type="application/json"))
            got = {x["id"]: x for x in json.loads(r.text)["works"] if x.get("id") in want}
            u = r.usage_metadata
            if set(got) == want:
                return got, (u.prompt_token_count or 0, (u.candidates_token_count or 0) + (u.thoughts_token_count or 0))
        except Exception as e:                       # network or broken JSON: try again, then leave it unanswered
            print("  retry:", type(e).__name__, str(e)[:120], flush=True)
    return {}, (0, 0)


def main(name, check_only=False):
    works, out = load(name), HERE / name
    out.mkdir(exist_ok=True)
    f = out / "answers.json"
    ans = json.loads(f.read_text()) if f.exists() else {}
    model = models.model(models.FLASH)
    stamp = models.stamp(model, sc.PROMPT)
    todo = [w for w in works if ans.get(w["id"], {}).get("title") != w["title"]
            or ans[w["id"]].get("prompt_sha") != stamp["prompt_sha"]]
    if todo and check_only:
        sys.exit(f"{len(todo)} new works have no second answer yet")
    if todo:
        sys.path.insert(0, str(HERE.parent))
        import extract_cc
        from google import genai
        client, tok = genai.Client(api_key=extract_cc.load_key()), [0, 0]
        batches = [todo[i:i + BATCH] for i in range(0, len(todo), BATCH)]
        with cf.ThreadPoolExecutor(4) as ex:
            for b, (got, t) in zip(batches, ex.map(lambda b: ask(client, b, model), batches)):
                tok = [tok[0] + t[0], tok[1] + t[1]]
                for w in b:
                    if w["id"] in got:
                        ans[w["id"]] = dict(got[w["id"]], title=w["title"], **stamp)
        f.write_text(json.dumps(ans, indent=1, ensure_ascii=False, sort_keys=True))
        print(f"asked {len(todo)} with {model}: {tok[0]:,} tokens in, {tok[1]:,} out")
    fixed, rows, n = sectors.overrides(), [], Counter()
    for w in works:
        v, why = sc.verdict(w["ours"], ans.get(w["id"]))
        if v == "doubtful" and w["id"] in fixed:
            v = "decided"
        n[v] += 1
        if v == "doubtful":
            a = ans.get(w["id"], {})
            rows.append(dict(job_number=w["id"], rs=w.get("rs", 0), rules_say=w["ours"], second_ai_says=a.get("sector", ""),
                             also="; ".join(a.get("also") or []), reason=why, second_ai_why=a.get("why", ""),
                             title=w["title"], decision=""))
    rows.sort(key=lambda r: -r["rs"])
    with open(out / "doubtful.csv", "w", newline="") as fh:
        c = csv.DictWriter(fh, ["job_number", "rs", "rules_say", "second_ai_says", "also", "reason", "second_ai_why", "title", "decision"])
        c.writeheader()
        c.writerows(rows)
    print(name, len(works), "works:", dict(n), f"| doubtful Rs {sum(r['rs'] for r in rows) / 1e7:.2f} crore")
    if check_only and rows:
        sys.exit("doubts still open: decide them before the rebuild")
    return works, ans


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:] == ["check"])
