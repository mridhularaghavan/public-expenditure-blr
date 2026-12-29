"""The Ward information map shows five layers only (Mridhula, 29 Dec 2026)."""
import base64
import gzip
import json
import re
from pathlib import Path

PAGE = (Path(__file__).resolve().parents[1] / 'web/index.html').read_text(encoding='utf8')
FIVE = {'Parks', 'Lakes', 'Primary_Stormwater_Drains', 'Secondary_Stormwater_Drains_Map', 'Flood_Prone_Locations'}


def test_layer_list_is_the_five():
    block = re.search(r'\nvar WG=\[(.*?)\];\n', PAGE, re.S).group(1)
    assert set(re.findall(r"\['([A-Z]\w+)','", block)) == FIVE


def test_page_carries_no_other_layer_data():
    packs = json.loads(re.search(r'id="wlud"[^>]*>(.*?)</script>', PAGE, re.S).group(1))
    assert len(packs) == 369
    seen = set()
    for b in packs.values():
        seen |= set(json.loads(gzip.decompress(base64.b64decode(b)))['L'])
    assert seen == FIVE
