"""The second opinion on a work's sector: what the second AI is asked, and when it agrees.

ped/sectors.py decides the sector by word rules. Before new works reach the site, a second
AI reads only the title, without our answer. verdict() compares the two:
  agree     same sector; or ours is roads and the title also has road work (a mixed
            package stays in roads: CONTEXT.md, "Mixed stays in")
  doubtful  anything else. A person decides, and the answer goes in
            data/lists/sector_overrides.csv (rule 6 of ped/sectors.py), which ends the doubt.
"""
from __future__ import annotations

from ped.sectors import SITE_SECTORS

OFF = "off the site"
OTHER = ("buildings", "waste", "labour_vehicles", "consultancy", "other")
CHOICES = (*sorted(SITE_SECTORS), *OTHER, "unclear")

PROMPT = """You sort public works of the Bengaluru city corporation by what is being built, repaired or maintained.
For each work below, read the title and give:
- "sector": the ONE main kind of work.
- "also": other kinds of work the title clearly names (may be empty).
- "why": at most 12 words, quoting the deciding words.

Kinds of work:
- roads: roads, footpaths, asphalting, potholes, pavers, medians, flyovers, underpasses, bridges for traffic.
- drains: roadside drains, culverts, stormwater drains (SWD, rajakaluve), desilting of drains, flood control.
- water: drinking water, borewells, water pipelines, pumps, tankers, RO plants, rainwater harvesting.
- streetlights: street lights, high mast lights, poles, electrical works outdoors, road signs, name boards, CCTV.
- parks: parks, playgrounds, open gyms, trees, gardens, landscaping.
- lakes: lakes and lake beds, fencing, bunds, desilting of a lake.
- buildings: offices, schools, hospitals, community halls, toilets, crematoria, statues, bus shelters.
- waste: garbage, composting, sweeping, debris.
- labour_vehicles: hiring of staff, tractors or vehicles for general upkeep.
- consultancy: surveys, project reports, project management, advisors, audits.
- other: a clear kind of work that is none of these.
- unclear: the title does not say what the work is, for example only "Package No 3".

Rules:
- Judge the work, not the address. "Drain at 5th Main Road" is drains. "Wilson Garden", "S.K. Garden" and
  "Lake View Layout" are place names. "Tank" may be a water tank or an idol immersion tank (other), not a lake.
- A package of several works: "sector" is the kind most of the works belong to; put the rest in "also".
- "Improvements to roads and drains" is roads, with drains in "also".
- A consultant hired for a street light project is consultancy, with streetlights in "also".

Return JSON only: {"works": [{"id": "...", "sector": "...", "also": ["..."], "why": "..."}]}, one entry for every id.

WORKS
"""


def verdict(ours: str, second: dict | None) -> tuple[str, str]:
    """(agree | doubtful, reason). ours: a sector, or "off the site"."""
    if not second or second.get("sector") not in CHOICES:
        return "doubtful", "no usable second answer"
    got, also = second["sector"], set(second.get("also") or [])
    if got == "unclear":
        return "doubtful", "the title does not say what the work is"
    if got == ours or (ours not in SITE_SECTORS and got not in SITE_SECTORS):
        if ours != "roads" and "roads" in also and ours in SITE_SECTORS:
            return "doubtful", f"both say {ours}, but it also names road work"
        return "agree", ""
    if ours == "roads" and "roads" in also:
        return "agree", "mixed package, stays in roads"
    return "doubtful", f"rules say {ours}, second AI says {got}"
