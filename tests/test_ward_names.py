"""Ward-name fixes (data/corrections/ward_name_corrections.json, 16 Dec 2026).

The 369-ward map spells two wards "Kormangala"; the site says "Koramangala".
"""
from ped import corrections, wards


def props(no, name):
    return {"Corporation": "South", "ward_id": str(no), "ward_name": f"{no} - {name}"}


def test_misspelt_names_are_fixed():
    assert wards.name_369(props(28, "Kormangala East")) == "Koramangala East"
    assert wards.name_369(props(29, "Kormangala West")) == "Koramangala West"


def test_other_names_only_lose_their_number():
    assert wards.name_369(props(27, "Sri Lakshmi Devi Ward")) == "Sri Lakshmi Devi Ward"


def test_fix_turns_off_when_the_map_changes():
    fixes = {"south-28": {"was": "Kormangala East", "name": "Koramangala East"}}
    assert corrections.fix_ward_name("south-28", "Koramangala Purva", fixes) == "Koramangala Purva"


def test_old_addresses_still_open_the_ward():
    old = wards.old_ward_paths()
    assert old["/south/kormangala-east"] == "south-28"
    assert old["/south/kormangala-west"] == "south-29"
