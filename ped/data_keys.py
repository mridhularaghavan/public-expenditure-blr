"""Personal keys for the team data files on the live site (/data/).

    python3 -m ped.data_keys new <name>     make a key for one teammate

Prints the key once, for you to send to that teammate privately, and the
entry to add to PED_DATA_KEYS on Vercel (live site project, Settings ->
Environment Variables), comma-separated: "name:hash,name:hash". Then
redeploy. Vercel keeps only the hash; the key itself is stored nowhere.

To switch a key off: remove its entry from PED_DATA_KEYS and redeploy.
The check itself is web/middleware.ts.
"""
from __future__ import annotations

import hashlib
import re
import secrets
import sys

NAME = re.compile(r"^[a-z0-9][a-z0-9._-]{0,39}$")


def make_key() -> str:
    return "ped_" + secrets.token_urlsafe(32)


def key_hash(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def entry(name: str, key: str) -> str:
    if not NAME.match(name):
        raise ValueError("name: lowercase letters, digits, . _ - only (e.g. asha)")
    return f"{name}:{key_hash(key)}"


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] != "new":
        print(__doc__)
        return 2
    key = make_key()
    try:
        line = entry(argv[1], key)
    except ValueError as e:
        print(e)
        return 2
    print(f"Key for {argv[1]} (send privately; it is shown only now):\n  {key}\n")
    print(f"Add to PED_DATA_KEYS on Vercel, then redeploy:\n  {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
