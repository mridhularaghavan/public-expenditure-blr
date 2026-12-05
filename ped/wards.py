"""Ward keys for the 369 wards of 2025: the one way to write them.

A key is "<corporation>-<ward number>", e.g. "north-12". The number repeats
across corporations, so the corporation is part of the key.
Sources write the corporation as "North", "Bengaluru North City Corporation"
or "North|12" (data/ward_overlap.json); all give the same key here.

Whether a work counts towards a ward's totals is ped.rules.counts_in_ward
(MAJORITY_PCT, the 10 Nov 2026 rule).
"""
from __future__ import annotations

import re

CORPS = ("central", "east", "north", "south", "west")


def corp_key(name) -> str | None:
    """'central' … 'west' from any spelling of a corporation, or None."""
    m = re.search(r"(central|east|north|south|west)", str(name or ""), re.I)
    return m.group(1).lower() if m else None


def ward_key(corporation, ward_id) -> str:
    """'north-12' from ('North', '12'), ('North', 12.0) or a long corporation name."""
    c = corp_key(corporation)
    if c is None:
        raise ValueError(f"not a corporation: {corporation!r}")
    return f"{c}-{int(float(ward_id))}"


def ward_key_from_overlap(k: str) -> str:
    """'north-12' from ward_overlap.json's 'North|12'."""
    corp, n = k.split("|")
    return ward_key(corp, n)
