"""The live site's "Site last updated" date is set on each Vercel deploy
(web/stamp_date.mjs, run by web/vercel.json "buildCommand"). 12 Dec 2026."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
NODE = shutil.which("node")


def test_vercel_runs_the_stamp():
    cfg = json.loads((WEB / "vercel.json").read_text())
    assert cfg["buildCommand"] == "node stamp_date.mjs"
    assert (WEB / "stamp_date.mjs").exists()


def test_built_page_has_the_line_the_stamp_looks_for():
    # If the wording changes, the stamp would silently stop updating the date.
    html = (WEB / "index.html").read_text(encoding="utf8")
    assert re.search(r"Site last updated \d{1,2} [A-Z][a-z]{2} \d{4}\.", html)


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_stamp_sets_today_on_a_copy(tmp_path):
    shutil.copy(WEB / "stamp_date.mjs", tmp_path)
    (tmp_path / "index.html").write_text("<p>Site last updated 27 Nov 2026.</p>", encoding="utf8")
    subprocess.run([NODE, "stamp_date.mjs"], cwd=tmp_path, check=True, capture_output=True)
    out = (tmp_path / "index.html").read_text(encoding="utf8")
    assert "27 Nov 2026" not in out and out.startswith("<p>Site last updated ")

