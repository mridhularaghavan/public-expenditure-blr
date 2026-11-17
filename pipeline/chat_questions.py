"""Read or delete the questions people typed into "Ask about your ward".

Run from ped-map:
    python3 pipeline/chat_questions.py                 # write chat/questions-<date>.csv
    python3 pipeline/chat_questions.py --delete 3 7    # delete rows 3 and 7 (row numbers from the CSV)
    python3 pipeline/chat_questions.py --delete-all    # delete every saved question (asks first)

Reads UPSTASH_REDIS_REST_URL and UPSTASH_REDIS_REST_TOKEN (or KV_REST_API_URL /
KV_REST_API_TOKEN) from ped-map/.env.local. With no keys, it reads the local
prototype store, chat/local_store.json.

The saved text has phone numbers and emails masked, and no IP address or name.
Kept until someone deletes it (agreed 12 Nov 2026). The CSV is git-ignored.
"""
import csv
import datetime as dt
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIST = "chat:questions"
LOCAL = ROOT / "chat" / "local_store.json"


def load_env():
    f = ROOT / ".env.local"
    if f.exists():
        for line in f.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip("'\""))


def redis(*cmd):
    url = os.environ.get("UPSTASH_REDIS_REST_URL") or os.environ.get("KV_REST_API_URL")
    tok = os.environ.get("UPSTASH_REDIS_REST_TOKEN") or os.environ.get("KV_REST_API_TOKEN")
    req = urllib.request.Request(url, data=json.dumps(list(cmd)).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["result"]


def upstash():
    return bool((os.environ.get("UPSTASH_REDIS_REST_URL") or os.environ.get("KV_REST_API_URL"))
                and (os.environ.get("UPSTASH_REDIS_REST_TOKEN") or os.environ.get("KV_REST_API_TOKEN")))


def read_all():
    if upstash():
        return redis("LRANGE", LIST, 0, -1)
    if LOCAL.exists():
        return json.loads(LOCAL.read_text())["list"]
    return []


def delete(values):
    if upstash():
        for v in values:
            redis("LREM", LIST, 1, v)
        return
    s = json.loads(LOCAL.read_text())
    for v in values:
        s["list"].remove(v)
    LOCAL.write_text(json.dumps(s, indent=1))


def main():
    load_env()
    raw = read_all()
    where = "Upstash" if upstash() else "local prototype store"
    if "--delete-all" in sys.argv:
        if input(f"Delete all {len(raw)} saved questions from the {where}? This cannot be undone. Type yes: ") == "yes":
            delete(raw)
            print(f"Deleted {len(raw)}.")
        return
    if "--delete" in sys.argv:
        rows = [int(x) for x in sys.argv[sys.argv.index("--delete") + 1:]]
        pick = [raw[i - 1] for i in rows if 1 <= i <= len(raw)]
        for v in pick:
            print("  ", json.loads(v)["text"])
        if input(f"Delete these {len(pick)} from the {where}? This cannot be undone. Type yes: ") == "yes":
            delete(pick)
            print(f"Deleted {len(pick)}. Row numbers have changed; download a fresh CSV before deleting more.")
        return
    out = ROOT / "chat" / f"questions-{dt.date.today().isoformat()}.csv"
    with out.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["row", "saved_at_utc", "typed_text_masked", "question", "place"])
        for i, v in enumerate(raw, 1):
            r = json.loads(v)
            w.writerow([i, r.get("at"), r.get("text"), r.get("question"), r.get("place")])
    print(f"{len(raw)} questions from the {where} → {out.relative_to(ROOT)} (newest first)")


if __name__ == "__main__":
    main()
