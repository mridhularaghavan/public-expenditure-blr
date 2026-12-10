import pytest

from ped import wards


def test_slug_lower_case_hyphens():
    assert wards.slug("K.R Pura") == "k-r-pura"
    assert wards.slug("Da.Ra. Bendre Ward") == "da-ra-bendre-ward"
    assert wards.slug("  J.P PARK ") == "j-p-park"


def test_ward_path_uses_corporation_and_name():
    assert wards.ward_path("North-1", "Raja Kempegowda Ward") == "/north/raja-kempegowda-ward"
    assert wards.corp_path("Bengaluru West City Corporation") == "/west"


def test_ward_paths_unique():
    with pytest.raises(ValueError):
        wards.ward_paths([("north-1", "Hebbal"), ("north-2", "HEBBAL")])
    # same name in two corporations is fine
    assert len(wards.ward_paths([("north-1", "Hebbal"), ("east-1", "Hebbal")])) == 2


def test_all_369_wards_have_unique_addresses():
    import csv
    from pathlib import Path
    rows = list(csv.DictReader(open(Path(__file__).resolve().parents[1] / "data/processed/02_wards.csv", encoding="utf8")))
    paths = wards.ward_paths((r["ward_key"], r["ward_name"]) for r in rows)
    assert len(paths) == len(set(paths.values())) == 369
