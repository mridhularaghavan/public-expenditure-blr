"""Display descriptions (ped/descriptions.py; CONTEXT.md publication step 6)."""
from ped import descriptions as D

PKG_LIST = ("Package No. 04 (Package Consists of 04 Works Rs. 1000.00 Lakhs) 1. Construction of 2nd floor "
            "in Bangalore One building. 2. Improvement of roads at Sahakaranagar C block. 3. Improvements to "
            "Roads and Drains at Sapthagiri Layout. 4. Improvements to Roads and Drains at Singapura.")
PKG_BARE = ("Improvements to Roads and Drains at Different Layouts of Ward No 53 Basavanapura Consisting of 2 Works "
            "Package11 GO Sl No 22 23. 1 Muneshwara Layout and surrounding areas. 2 Devasandra, Kuvempu Layout")
PKG_NAME_ONLY = ("Improvements and asphalting of roads in Govindrajnagara Constituency RI West zone-WZ 2022-23-"
                 "Package No 04")


def test_short_clear_title_is_reused():
    assert D.kind("Maintenance of Begur Lake") == "reuse"


def test_long_title_is_shortened():
    t = "Improvements to Roads and Drains at Krishnappa Lane and Surrounding area in Ward No.103, Maruthisevanagara"
    assert len(t) >= D.REUSE_MAX and D.kind(t) == "shorten"


def test_the_word_package_alone_is_not_multi_work():
    assert not D.is_multi(PKG_NAME_ONLY)
    assert D.kind(PKG_NAME_ONLY) == "shorten"


def test_numbered_list_is_a_package_with_components():
    c = D.components(PKG_LIST)
    assert D.kind(PKG_LIST) == "package" and len(c) == 4
    assert c[0].startswith("Construction of 2nd floor") and c[3].endswith("Singapura")
    assert D.count_flags(PKG_LIST) == []


def test_bare_numbers_after_a_code_still_split():
    c = D.components(PKG_BARE)
    assert len(c) == 2 and c[0].startswith("Muneshwara") and c[1].startswith("Devasandra")


def test_bracketed_numbers_split_cleanly():
    t = ("Package No 1-(1).Providing CC Camera in Bommanahalli Constituency. (2) Providing Sign Board in "
         "Bommanahalli Constituency. (3) Providing Street Light in Bommanahalli Constituency.")
    assert D.components(t) == ["Providing CC Camera in Bommanahalli Constituency",
                               "Providing Sign Board in Bommanahalli Constituency",
                               "Providing Street Light in Bommanahalli Constituency"]


def test_stated_count_without_list_is_a_package_not_a_flag():
    t = "Comprehensive development of roads in Ward No 123 & 124 (Comprising of 10 Works) Package-02"
    assert D.kind(t) == "package" and D.components(t) == [] and D.count_flags(t) == []


def test_counts_that_disagree_are_flagged():
    t = "Roads (Consisting of 3 Works) 1) Alpha Layout 2) Beta Layout"
    assert D.count_flags(t) == ["title says 3 works, 2 listed"]
    assert D.stated_total("Package 03 (7 Works) and Package 04 (6 Works)") == 13


def test_clean_title_changes_spacing_only():
    assert D.clean_title("  Maintenance  of Ulsoor lake ,") == "Maintenance of Ulsoor lake"
    assert D.clean_title("Roads,drains and culverts") == "Roads, drains and culverts"
    assert D.clean_title("DESILTING OF DRAINS") == "Desilting of drains"
    assert D.clean_title("Horticulture works at Basavanagudi constituency.") == "Horticulture works at Basavanagudi constituency"


def test_generated_text_needs_review_before_the_site():
    assert D.publishable({"description_source": "official", "review_status": "unchecked"})
    assert not D.publishable({"description_source": "generated", "review_status": "unchecked"})
    assert D.publishable({"description_source": "generated", "review_status": "reviewed"})


# ---------- round 2 (Mridhula's pilot review, 11 Dec 2026) ----------
def test_short_title_with_admin_wording_is_not_reused():
    for t in ["Improvements to Roads and Drains at Banasawadi Village Surrounding area in Ward No-100, Banasawadi",
              "Maintenance of Road Drains and Foot path Work in Ward no 162 Girinagar for the year 2023-24",
              "Replacement of Borewells Motor - pumps, cables, GI pipes & accessories in Ward No.104 Kadugudi"]:
        assert len(t) < D.REUSE_MAX and D.admin_terms(t) and D.kind(t) == "shorten"
    assert D.reusable("Maintenance of Begur Lake")


def test_go_serial_list_and_repeated_clauses_make_an_implicit_package():
    t = ("Reconstruction of Concrete road at A road, Reconstruction of Concrete road at B road, Construction of RCC "
         "Drain at C road, Construction of Concrete road at D road, Construction of Culvert at E road "
         "(GO SL No 01, 02, 03, 04, 05)")
    assert D.go_serials(t) == [1, 2, 3, 4, 5]
    assert D.kind(t) == "package" and D.component_status(t) == "ambiguous"
    assert D.count_flags(t) == []
    assert D.go_serials("GO Sl no: 70 to 73 works") == [70, 71, 72, 73]
    assert D.kind("Desilting of Drains and Construction of tank and providing pumpset in ward no 06") == "shorten"


def test_counts_that_reconcile_are_not_flagged():
    t = ("Package 1 (a) Selected Roads in Ward Nos. 16, 37, 73 (12 Works) & Surrounding Areas, (b) New CC Road in "
         "Ward No.73 (1 Work) and (c) Pathway in Ward No. 73 (1 Work) - Total (14 Works)")
    assert D.stated_total(t) == 14 and D.count_flags(t) == []
    assert len(D.components(t)) == 3 and D.component_status(t) == "listed"
    assert D.stated_total("Package 03 (7 Works) and Package 04 (6 Works)") == 13


def test_annexure_number_is_not_a_work_count():
    t = "Annexure-09 Works Sl no.83 to 102 (20 works - Package-26)"
    assert D.stated_counts(t) == [20]


def test_implicit_package_uncertainty_is_kept_in_status_not_a_blocking_flag():
    t = "Construction of roads at A, Construction of drains at B, Construction of culverts at C"
    assert D.kind(t) == "package" and D.component_status(t) == "ambiguous"
    assert D.count_flags(t) == []


def test_component_status_explains_a_missing_list():
    assert D.component_status("Roads in Ward 26 Consisting of 3 Works Package 5") == "not_listed"
    assert D.component_status("Package 14 1 Developmental works in Doddanekundi lake 2 Development of Doddanekundi "
                              "lake in ward no 85 Doddanekundi") == "possible_duplicates"
    assert D.component_status("Maintenance of Begur Lake") is None


def test_written_text_keeps_official_spellings():
    off = "Improvements to Roads and Drains at Krishnappa Lane in Ward No.103, Maruthisevanagara"
    assert D.unsupported_names("Road and drain improvements around Krishnappa Lane in Maruthisevanagar", off) == ["Maruthisevanagar"]
    assert D.unsupported_names("Road and drain improvements around Krishnappa Lane in Maruthisevanagara", off) == []
    assert D.unsupported_names("Roads in BSV Reddy Layouts", "B S V Reddy layout roads") == []


def test_display_problems_catch_banned_wording():
    off = "Providing CC Camera for surrounding area at ward no.108 Doddanekkundi"
    assert D.display_problems("Providing CCTV cameras in Doddanekkundi and surrounding area", off) == \
        ["banned wording: surrounding area, procedural verb"]
    assert D.display_problems("CCTV cameras in Doddanekkundi and nearby areas", off) == []
    assert D.display_problems("Energy efficient LED street lights in ward 177", "LED lights in ward no 177") == []
    assert D.display_problems("Resurfacing bad stretches of arterial roads across the East zone", "x") == []
    assert D.display_problems("Package of 3 road works in Hoodi", "x", is_package=True) == []
    assert D.display_problems("LED street lights and accessories in Horamavu", "x") == []
    assert D.display_problems("Road maintenance at P&T Layout", "x") == []
    assert D.display_problems("Pothole filling in RBI Layout, ward 207 for 2025-26", "x",
                              distinguishing=True) == []


def test_joined_official_place_word_is_supported():
    off = "works at various locations ofMahadevapura Constituency"
    assert D.unsupported_names("Storm water drains across Mahadevapura Constituency", off) == []


def test_repeated_labels():
    r = D.repeated_labels({"a": "Pothole filling in Hoodi", "b": "pothole filling in hoodi", "c": "Other"})
    assert r == {"a": ["b"], "b": ["a"]}
