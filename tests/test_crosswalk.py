"""The ward crosswalk (ped/crosswalk.py, data/crosswalk/): geometry, weights, provenance."""
import csv
import json
from collections import defaultdict

import pytest

from ped import crosswalk as xw

CSV = xw.path()


@pytest.fixture(scope="module")
def rows():
    with CSV.open(newline="") as fh:
        return list(csv.DictReader(fh))


@pytest.fixture(scope="module")
def meta():
    return json.loads((xw.OUT_DIR / f"ward_crosswalk_{xw.VERSION}.json").read_text())


def test_boundary_files_unchanged(meta):
    """The crosswalk was built from the boundary files now on disk, byte for byte."""
    for scheme, src in meta["sources"].items():
        assert xw.sha256(xw.BOUNDARIES / src["file"]) == src["sha256"], scheme


def test_every_historical_ward_present(rows):
    ids = defaultdict(set)
    for r in rows:
        ids[r["hist_boundary_version"]].add(r["hist_ward_no"])
    assert {k: len(v) for k, v in ids.items()} == {"198": 198, "225": 225, "243": 243}


def test_weights_add_to_one_per_historical_ward(rows):
    tot = defaultdict(float)
    for r in rows:
        tot[r["hist_ward_id"]] += float(r["allocation_weight"])
    bad = {k: v for k, v in tot.items() if abs(v - 1) > 1e-9}
    assert not bad


def test_each_historical_ward_has_one_outside_row(rows):
    n = defaultdict(int)
    for r in rows:
        n[r["hist_ward_id"]] += r["current_ward_id"] == xw.OUTSIDE
    assert set(n.values()) == {1}


def test_weights_and_areas_valid(rows):
    for r in rows:
        w = float(r["allocation_weight"])
        assert 0 <= w <= 1 + 1e-12, r["hist_ward_id"]
        if r["current_ward_id"] == xw.OUTSIDE:
            continue
        a, h, c = (float(r[k]) for k in ("intersection_area_m2", "hist_area_m2", "current_area_m2"))
        assert 0 < a <= h * (1 + 1e-9) and a <= c * (1 + 1e-9)
        assert abs(float(r["hist_overlap_pct"]) / 100 - (a + float(r["artefact_area_m2"])) / h) < 1e-9


def test_every_row_qualified_by_boundary_version(rows):
    for r in rows:
        assert r["hist_boundary_version"] in xw.HIST
        assert r["hist_ward_id"] == f"{r['hist_boundary_version']}-{r['hist_ward_no']}"
        assert r["mapping_version"] == xw.VERSION and r["boundary_source"]


def test_current_wards_are_369_keys(rows):
    keys = {r["current_ward_id"] for r in rows} - {xw.OUTSIDE}
    assert len(keys) == 369
    for r in rows:
        if r["current_ward_id"] != xw.OUTSIDE:
            assert r["current_ward_id"] == f"{r['current_corporation_name']}-{r['current_ward_no']}"


def test_bands_describe_area_share(rows):
    """Bands (and so primary ward attribution) follow geography, not the redistributed weight."""
    for r in rows:
        if r["current_ward_id"] != xw.OUTSIDE:
            assert r["overlap_band"] == xw.band(float(r["hist_overlap_pct"]) / 100)


def _by_old(rows):
    out = defaultdict(list)
    for r in rows:
        out[r["hist_ward_id"]].append(r)
    return out


def test_narrow_overlaps_get_no_weight(rows):
    """Under MIN_WIDTH_M mean width: weight 0, reason given; wider: weight kept. Rows are never deleted."""
    n = 0
    for r in rows:
        if r["current_ward_id"] == xw.OUTSIDE:
            continue
        wd, w = float(r["mean_width_m"]), float(r["allocation_weight"])
        if r["excluded_reason"]:
            n += 1
            assert wd < xw.MIN_WIDTH_M and w == 0 and float(r["intersection_area_m2"]) > 0
        else:
            assert w > 0
            assert wd >= xw.MIN_WIDTH_M or all(  # kept only because every piece was narrow
                float(x["mean_width_m"]) < xw.MIN_WIDTH_M for x in _by_old(rows)[r["hist_ward_id"]]
                if x["current_ward_id"] != xw.OUTSIDE)
    assert n > 0


def test_no_old_ward_loses_all_successors(rows):
    for hid, rs in _by_old(rows).items():
        assert any(float(r["allocation_weight"]) > 0 for r in rs if r["current_ward_id"] != xw.OUTSIDE) or \
            all(r["current_ward_id"] == xw.OUTSIDE for r in rs), hid


def test_redistribution_is_pro_rata(rows):
    """weight = share x (all in-city shares) / (kept shares); OUTSIDE_369 keeps its share."""
    for hid, rs in _by_old(rows).items():
        inside = [r for r in rs if r["current_ward_id"] != xw.OUTSIDE]
        if not inside:
            continue
        tot = sum(float(r["hist_overlap_pct"]) for r in inside)
        kept = sum(float(r["hist_overlap_pct"]) for r in inside if not r["excluded_reason"])
        for r in inside:
            want = 0 if r["excluded_reason"] else float(r["hist_overlap_pct"]) / 100 * tot / kept
            assert abs(float(r["allocation_weight"]) - want) < 1e-9, (hid, r["current_ward_id"])
        out = [r for r in rs if r["current_ward_id"] == xw.OUTSIDE][0]
        assert abs(float(out["allocation_weight"]) - float(out["hist_overlap_pct"]) / 100) < 1e-12


def test_previous_version_kept_for_audit():
    assert xw.path("xw-v1").exists()


@pytest.mark.parametrize("w,b", [(1.0, "full_containment"), (0.999, "full_containment"), (0.98, "near_complete"),
                                 (0.95, "near_complete"), (0.51, "majority"), (0.5, "secondary"), (0.001, "secondary")])
def test_band_edges(w, b):
    assert xw.band(w) == b


@pytest.mark.parametrize("scheme,number,out", [("198", 104, "198-104"), ("243", "7.0", "243-7"),
                                               ("special", "301", None), ("198", None, None), (None, "5", None)])
def test_historical_id_needs_its_map(scheme, number, out):
    assert xw.hist_id(scheme, number) == out


def test_repairs_logged(meta):
    """Every repair row names a ward and keeps the area before and after."""
    with (xw.OUT_DIR / f"repairs_{xw.VERSION}.csv").open(newline="") as fh:
        reps = list(csv.DictReader(fh))
    assert reps
    for r in reps:
        assert r["kind"] in ("make_valid", "sliver_to_largest_part", "narrow_overlap_excluded")
        assert r["ward_id"] and r["area_before_m2"] != ""


def test_rebuild_is_identical(rows, tmp_path):
    """The generator reproduces the committed crosswalk (skips without shapely)."""
    pytest.importorskip("shapely")
    pytest.importorskip("pyproj")
    new, *_ = xw.build()
    got = {(r["hist_ward_id"], r["current_ward_id"]): r["allocation_weight"] for r in new}
    want = {(r["hist_ward_id"], r["current_ward_id"]): float(r["allocation_weight"]) for r in rows}
    assert got.keys() == want.keys()
    assert max(abs(got[k] - want[k]) for k in got) < 1e-9
