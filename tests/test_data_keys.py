"""Team data keys: the Python key maker and the site's key check must agree."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from ped import data_keys

REPO = Path(__file__).resolve().parents[1]


def test_entry_is_name_and_sha256():
    line = data_keys.entry("asha", "ped_abc")
    name, h = line.split(":")
    assert name == "asha" and len(h) == 64 and h == data_keys.key_hash("ped_abc")


def test_bad_name_refused():
    with pytest.raises(ValueError):
        data_keys.entry("Asha Rao", "ped_abc")


def test_keys_are_new_each_time():
    assert data_keys.make_key() != data_keys.make_key()


HARNESS = """
import mw from %s;
const cases = JSON.parse(process.argv[2]);
const out = [];
for (const c of cases) {
  if (c.env === null) delete process.env.PED_DATA_KEYS; else process.env.PED_DATA_KEYS = c.env;
  const r = await mw(new Request(c.url, { headers: c.headers || {} }));
  out.push(r === undefined ? 200 : r.status);
}
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_middleware_lets_only_good_keys_through(tmp_path):
    good, other = "ped_good", "ped_other"
    env = f"{data_keys.entry('asha', good)},{data_keys.entry('ravi', other)}"
    url = "https://x.test/data/latest/05_works.csv"
    cases = [
        {"env": None, "url": f"{url}?key={good}"},                      # no keys set: closed
        {"env": env, "url": url},                                       # no key
        {"env": env, "url": f"{url}?key=ped_wrong"},                    # wrong key
        {"env": env, "url": f"{url}?key={good}"},                       # URL key
        {"env": env, "url": url, "headers": {"x-ped-key": other}},      # header key
        {"env": env, "url": url, "headers": {"authorization": f"Bearer {good}"}},
        {"env": "asha:" + "0" * 64, "url": f"{url}?key={good}"},        # key removed
    ]
    harness = tmp_path / "h.mjs"
    harness.write_text(HARNESS % json.dumps((REPO / "web" / "middleware.ts").as_uri()))
    res = subprocess.run(["node", str(harness), json.dumps(cases)],
                         capture_output=True, text=True, check=True)
    assert json.loads(res.stdout) == [401, 401, 401, 200, 200, 200, 401]
