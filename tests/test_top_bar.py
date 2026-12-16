"""The top bar is the same, in the same place, on every page (Mridhula, 16 Dec 2026).

docs/design/DESIGN.md §7 "Top bar". Every public page in web/ must carry the one
bar written in web/fill_ours.py (section 24), with the same layout rules. A new
page in web/ is checked automatically: give it the bar (fill_ours.py section 26).
"""
import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web"
# Not public pages: Priya's design file is the build's source; it is filled into index.html.
NOT_PAGES = {"priya-original.html"}

# The rules that fix the bar's place and size. Any change must be made once, in
# fill_ours.py, and then holds on every page.
PLACE = ".pnavi{max-width:1212px;margin:0 auto;padding:0 16px;height:56px;"
NAME = (".pnb{font-family:var(--f);font-weight:700;font-size:17px;color:#0B0F14;"
        "text-decoration:none;white-space:nowrap;margin-right:auto}")
BETA = ".betai{padding:7px 16px;max-width:1212px;margin:0 auto}"
NO_SHIFT = "html{scrollbar-gutter:stable}"


def pages():
    found = sorted(p for p in WEB.glob("*.html") if p.name not in NOT_PAGES)
    assert {"index.html", "work.html", "account.html", "privacy.html"} <= {p.name for p in found}
    return found


def test_every_page_has_the_one_top_bar():
    for p in pages():
        html = p.read_text(encoding="utf8")
        plain = html.replace('\\"', '"')          # the work page writes its bar from a script string
        assert 'class="pnav"' in plain, f"{p.name}: no top bar"
        assert re.search(r'<a class="pnb" href="/"[^>]*>Public Works Bengaluru</a>', plain), \
            f"{p.name}: the site name is missing from the top bar"
        for rule, what in ((PLACE, "bar position"), (NAME, "site name size"), (BETA, "beta note position"),
                           (NO_SHIFT, "scrollbar room")):
            assert rule in html, f"{p.name}: {what} differs from the other pages ({rule})"


def test_no_hand_written_header():
    # the old sign-in header (its own small bar) must not come back
    for p in pages():
        html = p.read_text(encoding="utf8")
        assert '<div class="bar"><div class="inner"><a href="/">' not in html, p.name
        assert '<a class="home" href="/">' not in html, p.name
