"""When the second AI's answer on a work's sector counts as agreement (ped/sector_check.py)."""
from ped.sector_check import verdict


def v(ours, sector, *also):
    return verdict(ours, {"sector": sector, "also": list(also)})[0]


def test_same_answer_agrees():
    assert v("lakes", "lakes") == "agree"
    assert v("off the site", "buildings") == "agree"      # both keep it off the site


def test_mixed_road_package_stays_in_roads():
    assert v("roads", "drains", "roads") == "agree"
    assert v("drains", "drains", "roads") == "doubtful"   # may be a road package we filed as drains


def test_anything_else_goes_to_a_person():
    assert v("parks", "buildings") == "doubtful"          # a hall in "M.V. Garden"
    assert v("off the site", "parks") == "doubtful"       # would be left off the site silently
    assert v("parks", "unclear") == "doubtful"
    assert v("roads", "not a sector") == "doubtful"
    assert verdict("roads", None)[0] == "doubtful"        # no answer is never a pass
