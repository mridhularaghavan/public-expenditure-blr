"""The team's bills file holds every bill the site counts (Mridhula, 25 Dec 2026).

On 17 Dec 2026 the November bills reached the site but not 08_bills.csv: 395 bills,
Rs 321 cr, on 333 works. Every file had the right shape, so no check failed.
"""
import csv
import json
import re
from collections import Counter
from pathlib import Path

from ped import bills

ROOT = Path(__file__).resolve().parents[1]
META = json.loads((ROOT / "data/site/meta.json").read_text())


def _rows(name, folder="data/processed"):
    with open(ROOT / folder / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_every_works_bills_add_up_to_its_total():
    rs, n = Counter(), Counter()
    for b in _rows("08_bills.csv"):
        if b["paid"] == "yes":
            rs[b["work_key"]] += int(b["gross_rs"])
            n[b["work_key"]] += 1
    works = _rows("05_works.csv")
    wrong = [w["work_key"] for w in works
             if int(w["paid_rs"] or 0) != rs[w["work_key"]] or int(w["bills_paid"] or 0) != n[w["work_key"]]]
    assert not wrong, f"{len(wrong)} works whose listed bills do not match their total, e.g. {wrong[:5]}"
    assert not set(rs) - {w["work_key"] for w in works}, "bills on a work that is not in 05_works.csv"


def test_bills_add_up_to_the_city_total():
    assert sum(int(b["gross_rs"]) for b in _rows("08_bills.csv") if b["paid"] == "yes") == META["city_paid_rs"]


def test_signed_in_copy_is_the_same_file():
    assert (ROOT / "web/data/latest/08_bills.csv").read_bytes() == (ROOT / "data/processed/08_bills.csv").read_bytes()


def test_every_batch_on_disk_is_in_the_one_list():
    on_disk = {p for p in ROOT.glob("pipeline/*/site_bills_*.json") if "held" not in p.name}
    on_disk |= set(ROOT.glob("pipeline/bills_month/*/site_bills.json"))      # one folder per month since Dec 2026
    assert on_disk == {p for p in bills.BATCHES if p.suffix == ".json"}, "add the new batch to ped/bills.py"


def test_site_and_team_files_list_no_batches_of_their_own():
    for f in ("ped/build/build_site.py", "pipeline/build_processed.py"):
        code = (ROOT / f).read_text()
        assert "bills.load(" in code, f
        assert not re.search(r"site_bills_\w+\.json|data/payments_live\.parquet", code), f


def test_bills_to_date():
    assert META["bills_to"] == bills.BILLS_TO
    last = max(b["rtgs_date"] for b in _rows("08_bills.csv"))
    assert last[:7] == bills.BILLS_TO[:7] and last <= bills.BILLS_TO


def test_data_notes_give_the_same_bill_date():
    from datetime import date
    d = date.fromisoformat(bills.BILLS_TO)
    want = f"{d.day} {d:%b %Y}"
    for r in json.loads((ROOT / "data/datapackage.json").read_text())["resources"]:
        for got in re.findall(r"bills to (\d+ \w+ \d{4})", r["x_data_as_of"]):
            assert got == want, f"{r['name']}: says {got}, bills run to {want}"
