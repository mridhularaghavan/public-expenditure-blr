"""The ward crosswalk: how each historical ward maps to the 369 wards of 2025.

The one place for this rule. Build it with
    python3 pipeline/crosswalk/build_crosswalk.py
Read it with load().

WHAT IT IS
* For each historical ward (198, 225 or 243 map) and each 369 ward it touches:
  the shared area, and the share of the historical ward that area is
  (allocation_weight). One more row per historical ward, current ward
  OUTSIDE_369, holds the share no 369 ward covers.
* Per historical ward, the weights (all rows, OUTSIDE_369 included) add to 1.
* A historical ward number means nothing without its map (boundary_version).

METHOD (agreed with Mridhula, 11 Dec 2026)
* Boundary files in data/boundaries/ are read, never written. Their SHA-256
  are recorded in the output.
* Geometry is projected from WGS84 lon/lat to UTM zone 43N (EPSG:32643),
  metres, before any area is taken.
* Invalid shapes are repaired with shapely.make_valid. Every repair is logged
  with the area before and after (repairs_<version>.csv).
* Exact polygon intersection. A piece smaller than ARTEFACT_M2 square metres
  AND smaller than ARTEFACT_SHARE of the historical ward is a boundary-drawing
  sliver along a shared border. Its area is added to the historical ward's
  largest piece (artefact_area_m2 on that row) and logged. Nothing is dropped.
* Narrow overlaps (xw-v2, Mridhula, 11 Dec 2026). A piece whose mean width
  (2 x area / perimeter) is under MIN_WIDTH_M is taken as a drawing error
  along a shared border. It keeps its row (hist_overlap_pct, mean_width_m,
  excluded_reason) but gets allocation_weight 0. Its share goes to the old
  ward's other in-city pieces, in proportion to their area:
      weight_i = share_i x (sum of all in-city shares) / (sum of kept shares)
  OUTSIDE_369 is unchanged. If every in-city piece is narrow, the largest is
  kept, so no old ward loses all its successors.
* hist_overlap_pct is geography (share of the old ward's area). The weight
  can be larger after the step above. overlap_band follows hist_overlap_pct.
* overlap_band describes a row; it is never an eligibility rule. Every row
  with weight > 0 carries money and listing (allocation.py).
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from pathlib import Path

from ped import config
from ped.wards import corp_key, ward_key

VERSION = "xw-v2"
CRS = "EPSG:32643"          # WGS 84 / UTM zone 43N: metres, fits Bengaluru
BOUNDARIES = config.REPO / "data" / "boundaries"
OUT_DIR = config.REPO / "data" / "crosswalk"
OUTSIDE = "OUTSIDE_369"

ARTEFACT_M2 = 100.0
ARTEFACT_SHARE = 0.0001     # 0.01% of the historical ward
MIN_WIDTH_M = 10.0          # narrower overlaps are drawing errors (xw-v2)

# Overlap bands, by the share of the historical ward's area (hist_overlap_pct / 100).
FULL = 0.999                # within drawing error of the whole ward
NEAR = 0.95
BANDS = ("full_containment", "near_complete", "majority", "secondary")

HIST = {
    "198": dict(file="datameet_BBMP_oldWards_198.geojson", no="WARD_NO", name="WARD_NAME",
                source="198 wards (2010), DataMeet Municipal_Spatial_Data, CC BY-SA 2.5 IN"),
    "225": dict(file="opencity_BBMP_225_wards_2023.geojson", no="id", name="name_en",
                source="225 wards (BBMP Final Wards Map 2023), OpenCity, fetched 31 Oct 2026"),
    "243": dict(file="datameet_BBMP_243.geojson", no="KGISWardNo", name="KGISWardName",
                source="243 wards (2022 delimitation), DataMeet, from KSRSAC KGIS, CC BY-SA 2.5 IN"),
}
CURRENT = dict(version="369", file="opencity_GBA_369_wards.geojson",
               source="GBA 2025 wards (369, five corporations), OpenCity")

FIELDS = ["hist_boundary_version", "hist_ward_id", "hist_ward_no", "hist_ward_name",
          "current_boundary_version", "current_ward_id", "current_ward_no", "current_ward_name",
          "current_corporation_id", "current_corporation_name",
          "hist_area_m2", "current_area_m2", "intersection_area_m2", "artefact_area_m2",
          "hist_overlap_pct", "current_overlap_pct", "mean_width_m", "excluded_reason", "allocation_weight",
          "overlap_band", "mapping_type", "mapping_version", "boundary_source"]


def hist_no(number) -> str | None:
    """'104' from 104, '104', 104.0 or '104.0'; None if not a ward number."""
    try:
        return str(int(float(number)))
    except (TypeError, ValueError):
        return None


def hist_id(scheme: str, number) -> str | None:
    """'198-104': a historical ward, qualified by its map. None if unknown."""
    n = hist_no(number)
    return f"{scheme}-{n}" if scheme in HIST and n else None


def band(weight: float) -> str:
    if weight >= FULL:
        return "full_containment"
    if weight >= NEAR:
        return "near_complete"
    if weight > 0.5:
        return "majority"
    return "secondary"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _strip_no(name: str) -> str:
    return re.sub(r"^\d+\s*-\s*", "", name or "").strip()


# --------------------------------------------------------------------- build
def _shapes(fname, project):
    """[(properties, repaired projected geometry, repair-or-None)] for a file."""
    from shapely import make_valid
    from shapely.geometry import shape
    from shapely.validation import explain_validity
    out = []
    for f in json.loads((BOUNDARIES / fname).read_text())["features"]:
        g = project(shape(f["geometry"]))
        rep = None
        if not g.is_valid:
            fixed = make_valid(g)
            # make_valid can return a collection with lines; keep the area parts
            if fixed.geom_type == "GeometryCollection":
                from shapely.geometry import MultiPolygon
                polys = [p for p in fixed.geoms if p.geom_type in ("Polygon", "MultiPolygon")]
                fixed = MultiPolygon([q for p in polys for q in getattr(p, "geoms", [p])])
            rep = dict(reason=explain_validity(g), area_before_m2=g.area, area_after_m2=fixed.area)
            g = fixed
        out.append((f["properties"], g, rep))
    return out


def build():
    """Compute the crosswalk. Returns (rows, repairs, coverage, sources).

    rows: list of dicts with FIELDS. repairs: geometry repairs and artefacts.
    coverage: per 369 ward and historical map, the share no historical ward covers.
    """
    import numpy as np
    import pyproj
    import shapely
    from shapely import STRtree
    from shapely.ops import unary_union

    tr = pyproj.Transformer.from_crs("EPSG:4326", CRS, always_xy=True)

    def project(g):
        return shapely.transform(g, lambda xy: np.column_stack(tr.transform(xy[:, 0], xy[:, 1])))

    sources = {CURRENT["version"]: dict(file=CURRENT["file"], sha256=sha256(BOUNDARIES / CURRENT["file"]),
                                        source=CURRENT["source"])}
    repairs = []
    cur = []
    for p, g, rep in _shapes(CURRENT["file"], project):
        k = ward_key(p["Corporation"], p["ward_id"])
        cur.append(dict(key=k, no=str(int(float(p["ward_id"]))), name=_strip_no(p["ward_name"]),
                        corp_id=str(p.get("corporation_id")), corp=corp_key(p["Corporation"]), geom=g))
        if rep:
            repairs.append(dict(boundary_version="369", ward_id=k, kind="make_valid", **rep))
    tree = STRtree([c["geom"] for c in cur])
    city = unary_union([c["geom"] for c in cur])

    rows, coverage = [], []
    for scheme, spec in HIST.items():
        sources[scheme] = dict(file=spec["file"], sha256=sha256(BOUNDARIES / spec["file"]), source=spec["source"])
        hist = _shapes(spec["file"], project)
        for p, g, rep in hist:
            n = hist_no(p[spec["no"]])
            hid = f"{scheme}-{n}"
            if rep:
                repairs.append(dict(boundary_version=scheme, ward_id=hid, kind="make_valid", **rep))
            area = g.area
            parts, slivers = [], []
            for j in tree.query(g, predicate="intersects"):
                c = cur[int(j)]
                ig = g.intersection(c["geom"])
                a = ig.area
                if a <= 0:
                    continue
                if a < ARTEFACT_M2 and a / area < ARTEFACT_SHARE:
                    slivers.append((c, a))
                    continue
                parts.append((c, a, 2 * a / ig.length if ig.length else 0.0))
            parts.sort(key=lambda t: (-t[1], t[0]["key"]))
            artefact = sum(a for _, a in slivers)
            for c, a in slivers:
                repairs.append(dict(boundary_version=scheme, ward_id=hid, kind="sliver_to_largest_part",
                                    reason=f"{a:.1f} m2 shared with {c['key']} added to "
                                           f"{parts[0][0]['key'] if parts else OUTSIDE}",
                                    area_before_m2=a, area_after_m2=0.0))
            base = dict(hist_boundary_version=scheme, hist_ward_id=hid, hist_ward_no=n,
                        hist_ward_name=p[spec["name"]], hist_area_m2=area,
                        mapping_version=VERSION, boundary_source=spec["source"])
            shares = [((a + (artefact if i == 0 else 0.0)) / area) for i, (_, a, _) in enumerate(parts)]
            narrow = [wd < MIN_WIDTH_M for _, _, wd in parts]
            if parts and all(narrow):
                narrow[0] = False           # keep the largest: no old ward loses all its successors
            total_w = sum(shares)
            kept = sum(s for s, n in zip(shares, narrow) if not n)
            for i, (c, a, wd) in enumerate(parts):
                share = shares[i]
                w = 0.0 if narrow[i] else share * total_w / kept
                if narrow[i]:
                    repairs.append(dict(boundary_version=scheme, ward_id=hid, kind="narrow_overlap_excluded",
                                        reason=f"{a:.1f} m2 shared with {c['key']}, mean width {wd:.2f} m",
                                        area_before_m2=a, area_after_m2=0.0))
                rows.append(dict(base, current_boundary_version="369", current_ward_id=c["key"],
                                 current_ward_no=c["no"], current_ward_name=c["name"],
                                 current_corporation_id=c["corp_id"], current_corporation_name=c["corp"],
                                 current_area_m2=c["geom"].area, intersection_area_m2=a,
                                 artefact_area_m2=artefact if i == 0 else 0.0, hist_overlap_pct=100 * share,
                                 current_overlap_pct=100 * a / c["geom"].area, mean_width_m=wd,
                                 excluded_reason=f"under_{MIN_WIDTH_M:g}m_wide" if narrow[i] else "",
                                 allocation_weight=w, overlap_band=band(share),
                                 mapping_type="full_containment" if share >= FULL else "partial_overlap"))
            # The closing row: what no 369 ward covers (outside the city outline).
            # Taken as 1 - sum so each ward adds to 1 exactly; the geometric
            # area is kept beside it to show the two agree.
            out_w = max(0.0, 1.0 - total_w)
            geo_out = g.difference(city).area + (0.0 if parts else artefact)
            rows.append(dict(base, current_boundary_version="369", current_ward_id=OUTSIDE,
                             current_ward_no="", current_ward_name="Outside the 369-ward outline",
                             current_corporation_id="", current_corporation_name="",
                             current_area_m2=0.0, intersection_area_m2=geo_out,
                             artefact_area_m2=0.0, hist_overlap_pct=100 * out_w, current_overlap_pct=0.0,
                             mean_width_m="", excluded_reason="", allocation_weight=out_w, overlap_band="",
                             mapping_type="unresolved" if out_w > 0 else "none"))
        union = unary_union([g for _, g, _ in hist])
        for c in cur:
            miss = c["geom"].difference(union).area
            coverage.append(dict(current_ward_id=c["key"], hist_boundary_version=scheme,
                                 current_area_m2=c["geom"].area, not_covered_m2=miss,
                                 not_covered_pct=100 * miss / c["geom"].area))
    return rows, repairs, coverage, sources


# ---------------------------------------------------------------------- read
def path(version: str = VERSION) -> Path:
    return OUT_DIR / f"ward_crosswalk_{version}.csv"


def load(version: str = VERSION) -> dict[str, list[dict]]:
    """{'198-104': [row, ...]} with numbers as floats. OUTSIDE_369 rows included."""
    out: dict[str, list[dict]] = {}
    with path(version).open(newline="") as fh:
        for r in csv.DictReader(fh):
            for k in ("hist_area_m2", "current_area_m2", "intersection_area_m2", "artefact_area_m2",
                      "hist_overlap_pct", "current_overlap_pct", "allocation_weight"):
                r[k] = float(r[k])
            r["mean_width_m"] = float(r["mean_width_m"]) if r.get("mean_width_m") else None
            out.setdefault(r["hist_ward_id"], []).append(r)
    return out
