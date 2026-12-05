"""Team data release: copies exactly the files datapackage.json lists."""
import json

from ped import data_release


def _src(tmp_path):
    src = tmp_path / "data"
    (src / "processed").mkdir(parents=True)
    for n in ["01_a.csv", "10_d_part01.csv", "10_d_part02.csv"]:
        (src / "processed" / n).write_text("x\n1\n")
    (src / "processed" / "01_a 2.csv").write_text("stale copy\n")   # Finder duplicate
    (src / "DATA.md").write_text("# dictionary\n")
    pkg = {"resources": [{"name": "a", "path": "processed/01_a.csv"},
                         {"name": "d", "path": ["processed/10_d_part01.csv", "processed/10_d_part02.csv"]}]}
    (src / "datapackage.json").write_text(json.dumps(pkg))
    return src


def test_copies_listed_files_only(tmp_path):
    src, dest = _src(tmp_path), tmp_path / "out"
    dest.mkdir()
    (dest / "99_retired.csv").write_text("old\n")
    (dest / "_gate_test.csv").write_text("check\n")
    names = data_release.release(src, dest)
    assert names == ["01_a.csv", "10_d_part01.csv", "10_d_part02.csv"]
    assert sorted(p.name for p in dest.iterdir()) == sorted(
        names + ["datapackage.json", "DATA.md", "_gate_test.csv"])


def test_package_paths_are_flat(tmp_path):
    src, dest = _src(tmp_path), tmp_path / "out"
    data_release.release(src, dest)
    pkg = json.loads((dest / "datapackage.json").read_text())
    assert [r["path"] for r in pkg["resources"]] == ["01_a.csv", ["10_d_part01.csv", "10_d_part02.csv"]]


def test_missing_file_stops(tmp_path):
    src = _src(tmp_path)
    (src / "processed" / "01_a.csv").unlink()
    try:
        data_release.release(src, tmp_path / "out")
    except SystemExit as e:
        assert "01_a.csv" in str(e)
    else:
        raise AssertionError("expected a stop")
