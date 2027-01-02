"""A month of bills (pipeline/bills_month/): which ward map BBMP's own ward list means."""
import importlib.util
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "pipeline/bills_month/ward_maps.py"


def test_ward_map_from_bbmp_ward_name():
    spec = importlib.util.spec_from_file_location("ward_maps", SRC)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.scheme_of("001 Kempegowda") == "225"
    assert m.scheme_of("225 Anything") == "225"
    assert m.scheme_of("o187 Adugodi") == "243"
    assert m.scheme_of("oo193 Arakere") == "198"
    assert m.scheme_of("000 Common") == "special"
    assert m.scheme_of("307 CE SWD") == "special"
