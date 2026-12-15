""""See calculation" on every work that gives money to two or more wards (16 Dec 2026), and
"This job also appears on these ward pages" links to that ward's page at this job (#job-<job>)."""
import json
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web"


def test_split_works_link_to_the_job_on_each_ward_page():
    w = json.loads((WEB / "work" / "040-23-000011.json").read_text(encoding="utf8"))
    assert len(w["split"][1]) >= 2                       # Nagasandra's job, on 5 ward pages
    assert "#job-${encodeURIComponent(w.job)}" in (WEB / "work.html").read_text(encoding="utf8")
    page = (WEB / "index.html").read_text(encoding="utf8")
    assert "function jobOn(j)" in page and "if(jh)jobOn(" in page
    assert "geographical overlaps less than 10 metres wide are excluded" in page


def test_many_works_carry_the_calculation():
    n = sum(1 for f in (WEB / "work").glob("*.json") if '"split"' in f.read_text(encoding="utf8"))
    assert n > 3000                                      # 3,431 on 16 Dec 2026 (internal count)
