"""Golden build: the code rebuilds data/site exactly as committed.

    pytest -m golden        (from ped-map; about 30 seconds; needs the build inputs)

Left out of a plain "pytest" run (see pyproject.toml). Skipped when the
inputs outside the repo are missing, e.g. on a machine without the data.
"""
import pytest

from ped.checks import golden_build


@pytest.mark.golden
def test_site_rebuilds_identically():
    gone = golden_build.missing_inputs()
    if gone:
        pytest.skip(f"build inputs missing: {', '.join(gone)}")
    diff = golden_build.run()
    shown = {k: v[:10] for k, v in diff.items() if v}
    assert not shown, f"data/site differs from a fresh build: {shown}"
