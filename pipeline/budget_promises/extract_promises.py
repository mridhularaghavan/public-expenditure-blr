"""Read the English part of each 2026-27 corporation budget speech with Gemini
and list every item it announces: one row per promise or reported work.

Text layer only (no images). The PDFs are in ../data/budgets_2026_27/.
Pages go to the model in chunks with page markers, so every row keeps its page.

Output: raw/<corp>_<chunk>.json (model answers, kept for audit) and
promises.jsonl (one row per item, with corporation, page and exact quote).
The quote is checked against the page text; rows whose quote is not found
are kept but marked quote_found = false.
"""
import json, re, sys, time
from pathlib import Path
import fitz
from google import genai
from google.genai import types

HERE = Path(__file__).resolve().parent
sys.path.append(str(Path(__file__).resolve().parents[2]))  # repo, for ped.config
from ped import config  # noqa: E402
from ped import models  # noqa: E402
SRC = config.DATA_DIR / "data" / "budgets_2026_27"
RAW = HERE / "raw"
RAW.mkdir(exist_ok=True)

# file, corporation, first page of the English part (1-based). Checked by eye:
# East, South and North print Kannada first, then English.
SPEECHES = [
    ("bccc-revised-new-english-speech-2026-27.pdf", "Central", 1),
    ("becc_speech_bud2026-27.pdf", "East", 42),
    ("english-bwcc-budget-speech-print-final.pdf", "West", 1),
    ("budget-speech-bscc-final.pdf", "South", 41),
    ("north-budget.pdf", "North", 50),
]
CHUNK = 6
MODEL = models.model(models.FLASH)
LIG = {"Ɵ": "ti", "ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "’": "'", "‘": "'", "“": '"', "”": '"', " ": " "}

PROMPT = """You are reading the English budget speech 2026-27 of the Bengaluru {corp} City Corporation.
Pages are marked === PAGE n ===. Ignore Kannada text and page headers.

List EVERY item in these pages that names spending, a work, a project, a scheme or a plan.
One item per distinct work or allocation. If one paragraph names three works, give three items.
Skip pure revenue items (tax, fees, advertisement income) and pure background text.

Return JSON: {{"items": [ ... ]}}. Each item:
- "page": page number where the item starts (integer)
- "para_no": the paragraph number printed in the speech, or null
- "kind": one of
    "new_allocation"  - money reserved in 2026-27 for a work or scheme
    "plan_only"       - "we will plan / formulate / take steps", no amount for it
    "ongoing"         - a work started earlier and said to be in progress
    "completed"       - a work said to be completed
    "scheme_service"  - a recurring service, welfare scheme, staff, IT system, event (not a built asset)
- "sector": one of roads, footpaths, flyovers_bridges, drains, lakes, parks, playgrounds, trees_greening,
    buildings, streetlights, water_supply, waste, health, education, welfare, it_systems, traffic_mobility, other
- "what": short plain description, max 15 words
- "asset_type": the physical thing (e.g. "lake fencing", "park", "white-topped road", "skywalk"), or null
- "count": number of assets if printed (e.g. 20 parks), else null
- "amount": the amount exactly as printed for THIS item (e.g. "Rs. 2.00 Crores"), or null
- "amount_rs": that amount as an integer number of rupees (1 crore = 10000000, 1 lakh = 100000), or null
- "financial_year": the year the amount or work belongs to as printed ("2026-27", "2025-26"), or null
- "places": list of named places for THIS item: lake, park, road, locality, junction names. [] if none
- "constituencies": assembly constituency names named for this item. [] if none
- "wards": ward numbers named for this item (integers). [] if none
- "quote": an exact short quote (max 30 words) copied from the page that supports this item

Do not invent places or amounts. If unsure about the kind, choose plan_only only when no money is named.

{pages}
"""


def page_texts(path, start):
    doc = fitz.open(path)
    out = []
    for i in range(start - 1, doc.page_count):
        t = doc[i].get_text()
        for a, b in LIG.items():
            t = t.replace(a, b)
        t = "\n".join(l for l in t.splitlines() if not re.search(r"[ಀ-೿]", l))
        out.append((i + 1, t))
    return out


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def main():
    sys.path.insert(0, str(HERE.parent))
    import extract_cc
    client = genai.Client(api_key=extract_cc.load_key())
    only = sys.argv[1:]  # e.g. West
    rows = []
    for fname, corp, start in SPEECHES:
        if only and corp not in only:
            continue
        pages = page_texts(SRC / fname, start)
        for c in range(0, len(pages), CHUNK):
            chunk = pages[c:c + CHUNK]
            raw_path = RAW / f"{corp}_{chunk[0][0]:03d}.json"
            if raw_path.exists():
                ans = json.loads(raw_path.read_text())
            else:
                body = "\n".join(f"=== PAGE {p} ===\n{t}" for p, t in chunk)
                prompt = PROMPT.format(corp=corp, pages=body)
                for attempt in range(4):
                    try:
                        r = client.models.generate_content(
                            model=MODEL, contents=prompt,
                            config=types.GenerateContentConfig(response_mime_type="application/json",
                                                               temperature=0, max_output_tokens=16000))
                        ans = {"model": MODEL, "prompt_sha": models.stamp(MODEL, prompt)["prompt_sha"],
                               "pages": [p for p, _ in chunk], "text": r.text,
                               "usage": r.usage_metadata.model_dump() if r.usage_metadata else None}
                        json.loads(r.text)
                        break
                    except Exception as e:
                        print("  retry", corp, chunk[0][0], e, file=sys.stderr)
                        time.sleep(5 * (attempt + 1))
                else:
                    print("FAILED", corp, chunk[0][0]); continue
                raw_path.write_text(json.dumps(ans, ensure_ascii=False, indent=1))
            items = json.loads(ans["text"]).get("items", [])
            pagenorm = {p: norm(t) for p, t in chunk}
            alltext = "".join(pagenorm.values())
            for k, it in enumerate(items):
                q = norm(it.get("quote") or "")
                it["quote_found"] = bool(q) and q[:60] in alltext
                it["corporation"] = corp
                it["source_file"] = fname
                it["item_id"] = f"{corp}-p{int(it.get('page') or chunk[0][0]):03d}-{k:02d}"
                rows.append(it)
        print(corp, sum(r["corporation"] == corp for r in rows), "items")
    with open(HERE / (f"promises_{only[0].lower()}.jsonl" if len(only) == 1 else "promises.jsonl"), "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("total", len(rows), "quote not found", sum(not r["quote_found"] for r in rows))


if __name__ == "__main__":
    main()
