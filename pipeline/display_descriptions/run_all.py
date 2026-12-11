#!/usr/bin/env python3
"""Write display descriptions for every site work (CONTEXT.md publication step 6; Mridhula, 11 Dec 2026).

    RUN=test python3 pipeline/display_descriptions/run_all.py targets   40 works, a mix, to check the prompt
    RUN=test python3 pipeline/display_descriptions/run_all.py run       ask Gemini; resumable
    RUN=test python3 pipeline/display_descriptions/run_all.py merge     checks + review sheet
    RUN=all  ...                                                        every work that needs written text
    RUN=all  python3 pipeline/display_descriptions/run_all.py redo      list the descriptions that break a rule
                                                                        or share a label -> targets_redo.json
    RUN=redo python3 pipeline/display_descriptions/run_all.py run       ask again with the problem named
    RUN=all  python3 pipeline/display_descriptions/run_all.py merge     later passes replace earlier answers
    REDO=redo2 RUN=all ... redo, then RUN=redo2 ... run                 a further pass on what is still broken

Run from the ped-map folder. Text only: no downloads. Model: ped/models.py FLASH_LITE
(GEMINI_MODEL=<id> to override for one run; each record stamps the model and prompt).

Rule: ped/descriptions.py decides reuse / shorten / package, lists package components
and gives each package its component status. Gemini only writes text. Its text is then
checked here: word count, place names not in the official title, component count.
The 50 pilot works keep the pilot text (pilot_written.json). Reused titles need no model.

Outputs (pipeline/, so the older site never serves them):
  targets_{RUN}.json  state_{RUN}.json  display_descriptions_{RUN}.json  review_{RUN}.csv
All generated text is "unchecked". The site is not changed by this script.
"""
import concurrent.futures as cf
import csv
import glob
import json
import os
import sys
import threading
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
PED = HERE.parents[1]
sys.path.insert(0, str(PED))
sys.path.insert(0, str(HERE.parent))
from ped import descriptions as D, models  # noqa: E402

RUN = os.environ.get("RUN", "test")
TARGETS, STATE = HERE / f"targets_{RUN}.json", HERE / f"state_{RUN}.json"
OUT_JSON, OUT_CSV = HERE / f"display_descriptions_{RUN}.json", HERE / f"review_{RUN}.csv"
PARALLEL = int(os.environ.get("PARALLEL", "4"))
BATCH_CHARS = 6000          # official-title characters per request
PRICE = (0.10, 0.40)        # Gemini Flash-Lite list price, USD per million tokens (in, out), as in other runs
TEST_N = {"shorten": 25, "package": 15}
PASSES = ["redo", "redo2"]          # second and third passes, in order

PROMPT = """You write short labels for public works in Bengaluru, for citizens on a public website.
For each work below you get its official title (and, for a package, the works it lists).
Return JSON: {"works": [{"key": ..., "display_description": ..., "components": [...], "confidence": "high" | "low", "note": ...}]}
One entry per work, same keys, any order.

Rules for display_description:
- Plain English an 8th-grade reader understands. Say the work type and the place.
- Aim for 8-12 words. Never more than 15.
- Drop administrative wording: ward numbers (unless the title gives no place name), financial years,
  "surrounding area", "improvements to", "providing", order and GO references, package numbers, office or zone names
  (keep a zone only when it is the only place given).
- Spell every place exactly as the official title spells it. You may change capital letters and spacing only.
  Never correct or guess a spelling. Do not add places the title does not name.
- If you name only some of the places the title lists, end with "and nearby areas".
- No opinion, no judgement, no words the title does not support (never "poor", "delayed", "waste").
- kind "package": start with "Package of N <type> works" when the count is given (N = stated_total),
  then the area, e.g. "Package of 10 road and drain works across Amruthahalli and Hebbala Kempapura".
  If the count is not given, describe it without a number ("Several road and drain works across ...").
- "Balance works" means remaining works: write "remaining".

Rules for components (only when the work has "listed"): one short label per listed work, same order, same count.
Each label: work type and place, 4-12 words, same spelling rule, e.g. "Fencing and waste weir repairs at Chinnappanahalli Lake".
Otherwise return "components": [].

confidence "low" when the title is unclear, the place is unclear, or you could not keep to the rules; say why in note.
Otherwise "high" and note "".

Examples (official title -> display_description):
- "Improvements to Roads and Drains at Banasawadi Village Surrounding area in Ward No-100, Banasawadi" -> "Road and drain improvements around Banasawadi Village"
- "Maintenance of Road Drains and Foot path Work in Ward no 162 Girinagar for the year 2023-24" -> "Road, drain and footpath maintenance in Girinagar"
- "Replacement of Borewells Motor - pumps, cables, GI pipes & accessories in Ward No.104 Kadugudi" -> "Borewell pump and pipe replacements in Kadugudi"
- "Asphalting of bad reaches in Arterial and Sub Arterial roads in RI-East zone by using BBMP Batch Mix Plant" -> "Resurfacing bad stretches of arterial roads across the East zone"
- "Comprehensive Development of CC Road, drain and Footpath at Chinnappa Garden Link road, ... Madi masidhi, Chikka Baazar, Payappa Garden ... (Package No: 01)" -> "Concrete roads, drains and footpaths around Chinnappa Garden, Chikka Baazar and nearby areas"

Works:
"""

PROMPT_REDO = PROMPT.replace("Works:\n", "") + """
SECOND PASS. Each work below already has a description ("previous") that breaks a rule ("problems").
Write a new one that keeps everything good about the previous one and fixes the problems:
- Never use: "providing", "installation", "erection", "supplying and fixing" (say what is built or fixed),
  "surrounding area(s)" (write "and nearby areas"), "&", package numbers, GO or order references,
  financial years, "horticulture works" (say garden or park work).
- A ward number may stay only when the title names no place at all.
- Never add a place the official title does not contain. Never turn a ward number into a ward name.
- "same_label_as" lists other works that got the same label. Make this label different from theirs,
  using a detail from THIS work's own official title: a street, layout, stretch, landmark, period or
  type of work. Use a package number only as a last resort, at the end ("..., package 3").
- Keep 8-12 words where you can; never more than 15.

Works:
"""

_lock = threading.Lock()


def site_works():
    ws = [json.loads(Path(f).read_text()) for f in sorted(glob.glob(str(PED / "data/site/work/*.json")))]
    assert len(ws) == 4246, len(ws)
    return ws


def pilot_text():
    return {k: v for k, v in json.loads((HERE / "pilot_written.json").read_text(encoding="utf8")).items()
            if not k.startswith("_")}


def target_of(w):
    t = w["title"]
    return {"key": w["key"], "job": w["job"], "sector": w["sector"], "kind": D.kind(t), "title": t,
            "listed": D.components(t), "stated_total": D.stated_total(t), "component_status": D.component_status(t)}


def cmd_targets():
    pilot = pilot_text()
    todo = [target_of(w) for w in site_works() if D.kind(w["title"]) != "reuse" and w["key"] not in pilot]
    if RUN == "test":
        pick = []
        for k, n in TEST_N.items():
            pool = sorted((x for x in todo if x["kind"] == k), key=lambda x: x["key"])
            pick += pool[:: max(1, len(pool) // n)][:n]
        todo = pick
    TARGETS.write_text(json.dumps(todo, ensure_ascii=False, indent=1), encoding="utf8")
    print(RUN, "targets", len(todo), dict(Counter(x["kind"] for x in todo)), "->", TARGETS.name)


def batches(todo):
    b, n = [], 0
    for x in todo:
        size = len(x["title"]) + sum(map(len, x["listed"]))
        if b and n + size > BATCH_CHARS:
            yield b
            b, n = [], 0
        b.append(x)
        n += size
    if b:
        yield b


def ask(batch):
    import extract_cc as ec
    from ped.extract.gemini import ask_json
    items = [{"key": x["key"], "kind": x["kind"], "official_title": x["title"],
              **({"stated_total": x["stated_total"]} if x["kind"] == "package" else {}),
              **({"listed": x["listed"]} if x["listed"] else {}),
              **({k: x[k] for k in ("previous", "problems", "same_label_as") if x.get(k)})} for x in batch]
    prompt = (PROMPT_REDO if RUN.startswith("redo") else PROMPT) + json.dumps(items, ensure_ascii=False, indent=0)
    rec, ti, to = ask_json([], prompt, client=ec.client, max_tokens=12000)
    return rec, ti, to, models.last_stamp()


def cmd_run():
    todo = json.loads(TARGETS.read_text(encoding="utf8"))
    state = json.loads(STATE.read_text(encoding="utf8")) if STATE.exists() else {}
    left = [x for x in todo if x["key"] not in state]
    bs = list(batches(left))
    print(f"{RUN}: {len(todo)} targets, {len(state)} done, {len(left)} to go in {len(bs)} requests, model {models.model()}")
    tot = [0, 0]

    def one(b):
        try:
            rec, ti, to, st = ask(b)
        except Exception as e:  # noqa: BLE001 - keep going; the batch stays undone for the next run
            print("  batch failed:", str(e)[:120])
            return
        got = {w.get("key"): w for w in (rec.get("works") or []) if isinstance(w, dict)}
        with _lock:
            tot[0] += ti
            tot[1] += to
            for x in b:
                if x["key"] in got:
                    state[x["key"]] = {**got[x["key"]], **st}
            STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf8")
            print(f"  {len(state)}/{len(todo)} done")

    with cf.ThreadPoolExecutor(PARALLEL) as ex:
        list(ex.map(one, bs))
    print(f"\ntokens in {tot[0]:,} out {tot[1]:,}  ~${tot[0] / 1e6 * PRICE[0] + tot[1] / 1e6 * PRICE[1]:.2f}")
    missing = len(todo) - len(state)
    print("missing", missing, "- run again to fill them" if missing else "")


def load_state():
    """state_{RUN}.json; for RUN=all each later pass (state_redo.json, state_redo2.json) replaces earlier answers."""
    state = json.loads(STATE.read_text(encoding="utf8")) if STATE.exists() else {}
    if RUN == "all":
        for i, name in enumerate(PASSES):
            f = HERE / f"state_{name}.json"
            if f.exists():
                for k, v in json.loads(f.read_text(encoding="utf8")).items():
                    state[k] = {**v, "pass": i + 2}
    return state


def tie_break_keys():
    """Works whose label was the same as another's in an earlier pass (package number or year may stay)."""
    out = set()
    for name in PASSES:
        f = HERE / f"targets_{name}.json"
        if f.exists():
            out |= {x["key"] for x in json.loads(f.read_text(encoding="utf8"))
                    if any(p.startswith("same label") for p in x.get("problems", []))}
    return out


def build_records():
    pilot = pilot_text()
    state = load_state()
    tie = tie_break_keys()
    keys = {x["key"] for x in json.loads(TARGETS.read_text(encoding="utf8"))}
    recs = []
    for w in site_works():
        x = target_of(w)
        if RUN == "test" and x["key"] not in keys:
            continue
        t, flags, comp_disp = x["title"], list(D.count_flags(x["title"])), []
        if x["component_status"] == "extraction_failed":
            flags.append("components listed but not extracted")
        if x["kind"] == "reuse":
            disp, src, rev = D.clean_title(t), "official", "unchecked"
        elif x["key"] in pilot:
            p = pilot[x["key"]]
            disp, comp_disp = p["d"], p.get("components") or []
            src, rev = ("edited", "reviewed") if p.get("by") == "mridhula" else ("generated", "unchecked")
            if p.get("flag"):
                flags.append(p["flag"])
        elif x["key"] in state:
            s = state[x["key"]]
            disp, comp_disp, src, rev = (s.get("display_description") or "").strip(), s.get("components") or [], "generated", "unchecked"
            if s.get("confidence") == "low":
                flags.append("model unsure: " + (s.get("note") or "no reason given"))
        else:
            disp, src, rev = "", "missing", "unchecked"
            flags.append("no description yet")
        if src in ("generated", "edited"):
            n = D.word_count(disp)
            if not disp:
                flags.append("empty description")
            elif n > D.MAX_WORDS:
                flags.append(f"{n} words, over the {D.MAX_WORDS}-word maximum")
            if comp_disp and len(comp_disp) != len(x["listed"]):
                flags.append(f"{len(comp_disp)} component labels for {len(x['listed'])} listed works")
                comp_disp = []
            for text in [disp] + comp_disp:
                bad = D.unsupported_names(text, t)
                if bad:
                    flags.append("check spelling, not in the official title: " + ", ".join(bad))
            flags += D.display_problems(disp, t, x["kind"] == "package", x["key"] in tie)
        recs.append({
            "key": x["key"], "job": x["job"], "sector": x["sector"], "kind": x["kind"],
            "display_description": disp, "official_title": t,
            "is_package": x["kind"] == "package",
            "package_work_count": x["stated_total"] if D.stated_counts(t) else (len(x["listed"]) or None),
            "component_status": x["component_status"],
            "package_components": [{"n": i + 1, "official": c, "display": comp_disp[i] if comp_disp else None}
                                   for i, c in enumerate(x["listed"])],
            "description_source": src, "review_status": rev,
            "needs_review": bool(flags), "review_note": " | ".join(flags),
            "publishable": D.publishable({"description_source": src, "review_status": rev}),
            **({k: state[x["key"]][k] for k in ("model", "prompt_sha", "pass") if k in state.get(x["key"], {})}),
        })
    rep = D.repeated_labels({r["key"]: r["display_description"] for r in recs
                             if r["description_source"] in ("generated", "edited") and r["display_description"]})
    for r in recs:
        if r["key"] in rep:
            r["same_label_as"] = rep[r["key"]]
            note = f"same label as {len(rep[r['key']])} other work(s)"
            r["review_note"] = " | ".join(x for x in (r["review_note"], note) if x)
            r["needs_review"] = True
    return recs


def cmd_redo():
    """Descriptions to ask again: Gemini text (not the pilot) that breaks a rule or shares a label."""
    assert RUN == "all", "build the redo list from RUN=all"
    pilot, recs = pilot_text(), build_records()
    by = {r["key"]: r for r in recs}
    todo = []
    for r in recs:
        if r["description_source"] != "generated" or r["key"] in pilot:
            continue
        probs = [p for p in r["review_note"].split(" | ")
                 if p.startswith(("banned wording", "check spelling", "same label", "empty", "over the")) or "words, over" in p]
        if not probs:
            continue
        x = target_of({"key": r["key"], "job": r["job"], "sector": r["sector"], "title": r["official_title"]})
        x.update(previous=r["display_description"], problems=probs,
                 same_label_as=[by[o]["official_title"][:200] for o in r.get("same_label_as", [])][:6])
        todo.append(x)
    todo.sort(key=lambda x: (x["previous"].lower(), x["key"]))      # a repeated group goes in one request
    out = HERE / f"targets_{os.environ.get('REDO', 'redo')}.json"
    assert out.name != "targets_redo.json" or not (HERE / "state_redo.json").exists(), \
        "pass 2 already ran: build the next pass with REDO=redo2"
    out.write_text(json.dumps(todo, ensure_ascii=False, indent=1), encoding="utf8")
    print("redo targets", len(todo), "->", out.name)
    print(Counter(p.split(":")[0].split(" as ")[0] for x in todo for p in x["problems"]))


def cmd_merge():
    recs = build_records()
    OUT_JSON.write_text(json.dumps({"about": f"Display descriptions, run {RUN}. Not used by the site until reviewed. "
                                    "Rule: ped/descriptions.py.", "component_status": D.COMPONENT_STATUS,
                                    "works": recs}, ensure_ascii=False, indent=1), encoding="utf8")
    with OUT_CSV.open("w", newline="", encoding="utf8") as f:
        wr = csv.writer(f)
        wr.writerow(["key", "job", "sector", "kind", "official_chars", "display_description", "display_words",
                     "description_source", "review_status", "needs_review", "review_note", "package_work_count",
                     "component_status", "components_display", "official_title"])
        for r in recs:
            wr.writerow([r["key"], r["job"], r["sector"], r["kind"], len(r["official_title"]), r["display_description"],
                         D.word_count(r["display_description"]), r["description_source"], r["review_status"],
                         "yes" if r["needs_review"] else "", r["review_note"], r["package_work_count"] or "",
                         r["component_status"] or "",
                         " | ".join(f"{c['n']}. {c['display']}" for c in r["package_components"] if c["display"]),
                         r["official_title"]])
    print(RUN, "works", len(recs), dict(Counter(r["kind"] for r in recs)), "sources", dict(Counter(r["description_source"] for r in recs)))
    print("flagged", sum(r["needs_review"] for r in recs), "publishable now", sum(r["publishable"] for r in recs),
          "->", OUT_CSV.name)


if __name__ == "__main__":
    {"targets": cmd_targets, "run": cmd_run, "merge": cmd_merge, "redo": cmd_redo}[sys.argv[1] if len(sys.argv) > 1 else "targets"]()
