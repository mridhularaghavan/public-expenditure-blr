"""A work's sector and the rule that gave it (ped/sectors.py).

    pytest tests/test_sectors.py        (from ped-map)
"""
import pandas as pd

from ped import sectors


def test_rules_one_to_four_in_order():
    jl = pd.DataFrame({"job_number": ["A", "B", "C", "D", "E"],
                       "status": ["Non-road", "Mixed road package", "Non-road", "Non-road", "Non-road"]})
    cats = pd.DataFrame({"job_number": ["A", "B", "C", "D", "E"],
                         "category": ["Parks, trees and landscaping", "Parks, trees and landscaping",
                                      "Other", "Other", "Other"]})
    sl = pd.DataFrame({"job_number": ["A", "C", "D", "E"],
                       "primary_sector": ["Water supply and borewells", "Drains, SWD and flood control",
                                          "Lakes and water bodies", "Buildings and public facilities"]})
    got = sectors.job_sectors(jl, cats, sl).set_index("job_number").sector.to_dict()
    assert got["A"] == "parks"      # 1: category wins over the later list
    assert got["B"] == "roads"      # 2: the road list overrules the category
    assert got["C"] == "drains"     # 3: 8 Nov list fills a job with no sector
    assert got["D"] == "lakes"      # 4: late fill, parks and lakes only
    assert pd.isna(got["E"])        # off the site


def test_hand_fix_wins_for_a_single_work():
    assert sectors.work_sector("A", "parks", None, None, False, {"A": "buildings"}) == ("buildings", None)
    assert sectors.work_sector("B", "parks", None, None, False, {}) == ("parks", None)


def test_road_statuses_are_the_frozen_list():
    assert sectors.is_road(pd.Series(["Road", "Mixed road package", "Non-road", "Unclear"])).tolist() == \
        [True, True, False, False]
