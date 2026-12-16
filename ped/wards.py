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


def name_369(props: dict) -> str:
    """A 2025 ward's English name from the 369-ward map's properties: the
    "27 - " number prefix dropped, and a known misspelling corrected
    (data/corrections/ward_name_corrections.json, 16 Dec 2026)."""
    from ped import corrections   # late: corrections reads files, wards stays light
    name = re.sub(r"^\d+\s*-\s*", "", props.get("ward_name") or "").strip()
    return corrections.fix_ward_name(ward_key(props["Corporation"], props["ward_id"]), name)


def old_ward_paths() -> dict[str, str]:
    """{address before a name fix: ward key}, so old links still open the ward."""
    from ped import corrections
    return {ward_path(k, f["was"]): k for k, f in corrections.load("ward_name").items()}


# ---------- public page addresses (Mridhula, 11 Dec 2026) ----------
# Live site: /<corporation>/<ward-name>, e.g. /north/raja-kempegowda-ward.
# Both parts are the ward's official corporation and name, lower case, hyphens.
# The ward key ("north-12") stays the data join key; the address is for people.

def slug(text) -> str:
    """'K.R Pura' -> 'k-r-pura': lower case, every run of other characters -> one hyphen."""
    return re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")


def corp_path(corporation) -> str:
    """'/north' from any spelling of a corporation."""
    c = corp_key(corporation)
    if c is None:
        raise ValueError(f"not a corporation: {corporation!r}")
    return f"/{c}"


def ward_path(key: str, name: str) -> str:
    """'/north/raja-kempegowda-ward' from ('north-1', 'Raja Kempegowda Ward')."""
    s = slug(name)
    if not s:
        raise ValueError(f"ward {key!r} has no name to use in its address")
    return f"{corp_path(key.split('-')[0])}/{s}"


def ward_paths(wards) -> dict[str, str]:
    """{ward key: address} for (key, name) pairs. Stops if two wards share an address."""
    out: dict[str, str] = {}
    seen: dict[str, str] = {}
    for key, name in wards:
        k = str(key).lower()
        p = ward_path(k, name)
        if p in seen:
            raise ValueError(f"{k} and {seen[p]} share the address {p}")
        seen[p] = k
        out[k] = p
    return out
