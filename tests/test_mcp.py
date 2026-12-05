"""PED connector (web/api/_lib/): ward totals must equal what the site shows."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]

HARNESS = """
import { load, callTool } from %s;
const db = load();
const out = {};
for (const w of db.wards) {
  const r = callTool('ward_spending', { ward: w.ward_key });
  out[w.ward_key] = Object.fromEntries(Object.entries(r.counted.sectors).map(([k, v]) => [k, [v.works, v.paid.rs]]));
}
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_ward_totals_match_site(tmp_path):
    h = tmp_path / "h.mjs"
    h.write_text(HARNESS % json.dumps((REPO / "web" / "api" / "_lib" / "ped_data.mjs").as_uri()))
    res = subprocess.run(["node", str(h)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    ours = json.loads(res.stdout)
    assert len(ours) == 369
    for key, sectors in ours.items():
        site = json.loads((REPO / "data" / "site" / "ward" / f"{key}.json").read_text())["sectors"]
        site = {k: [v["works"], v["paid_rs"]] for k, v in site.items() if v.get("works")}
        assert sectors == site, key
