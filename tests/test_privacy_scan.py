"""Privacy scan: planted leaks are caught; known look-alikes are not.

    python3 tests/test_privacy_scan.py      (from ped-map; also runs under pytest)

The leaks below are made up. None is a real person's number.
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ped.checks.privacy_scan import scan, scan_text  # noqa: E402
from ped.privacy import private_doc  # noqa: E402

FILES = "https://accounts.bbmp.gov.in/vssIFMS/Files1/"

LEAKS = {
    "doc-link": [
        f'"url":"{FILES}WB-Ot--12345678-Pan card Ramesh.pdf"',
        f'"url":"{FILES}WB-Ot--12345678-PAN%20CARD.jpg"',
        f'["", "Other", "{FILES}-12345678-GST CERTIFICATE.jpg"]',
        '"file":"WB-GSTInv--12345678-gst registration certificate.pdf"',
        '"file":"BA-L4L4-ifms612-12345678-4-pan cord.pdf"',
        '"file":"WB-Ot--12345678-Aadhar.jpg"',
        '"file":"WB-Ot--12345678-cancell cheque.jpeg"',
        '"file":"WB-RH--12345678-WO-12--87654321-GST Certificate.pdf"',
        '"file":"WB-GSTInv-L4-IFMS356-12345678-4-wo-12-l4-ifms356-87654321-4-pan & gst.pdf"',
        '"file":"WO-13--12345678-trade licence.pdf"',
        f'["", "Other", "{FILES}-77579-Ramesh%20pan%201.pdf"]',   # short file id (made up)
        '"file":"WB-Ot--12345678-licence copy.pdf"',            # contractor licence
        '"file":"BA-L4L4-ifms612-12345678-4-pwd license sandeep.pdf"',
        '"file":"WB-Ot--12345678-gst.pdf"',                     # GST file outside the invoice slot
        '"file":"WB-Ot--12345678-gst harish.jpg"',
    ],
    "pii-field": ['{"contractor_mobile": "x"}', "contractormobile1,contractoremail"],
    "email": ["Write to someone.private@example.org for details"],
    "phone": ["Contact: 9876501234", "Mob +91 98765 01234", '"contact":"9876501234"'],
    "pan": ["PAN ABCPE1234F on file"],
    "gstin": ["GSTIN 29ABCPE1234F1Z5"],
    "secret": ["key = AIza" + "A" * 35],
}

NOT_LEAKS = [
    '"paid_rs":9876501234,',                               # an amount, JSON number
    '[9876501234,6123456789]',                             # amounts in a list
    "kppp-becc-2025-26-ow-work-indent33-9869392338cf",     # a link id
    f'"url":"{FILES}WB-Ot--12345678-Mb cheque meas.pdf"',  # measurement-book check
    f'"url":"{FILES}WB-Ot--12345678-EMB EE CHEQUE MEASUREMENT.pdf"',
    f'"url":"{FILES}WB-Ot--12345678-Gangadhariah.jpeg"',   # a name containing "adhar"
    f'"url":"{FILES}WB-GSTInv--12345678-tax invoice.pdf"',  # an invoice, not a certificate
    f'"url":"{FILES}WB-GSTInv--12345678-completion certificate.pdf"',  # slot code + "certificate"
    '"note":"EE-/Lakes-Yel/WO-11/2023-24"',                # a work-order number, not slot WO-11
    f'"url":"{FILES}WB-GSTInv--12345678-gst.pdf"',          # in the GST-invoice slot: an invoice
    f'"url":"{FILES}WB-Ot--12345678-gst invoice.pdf"',      # says invoice
    f'"url":"{FILES}WB-Ot--12345678-modified estimate 18% gst.pdf"',
    "contact: 'publicexpenditure2026@gmail.com'",          # the site's own address
    " * Copyright (c) 2010-2021 James Hall <james@example.com>",  # library credit
]


def rules(text):
    return {f.rule for f in scan_text("t.json", text)}


def test_leaks_caught():
    for rule, samples in LEAKS.items():
        for s in samples:
            assert rule in rules(s), f"missed {rule}: {s}"


def test_look_alikes_pass():
    for s in NOT_LEAKS:
        assert not rules(s), f"false alarm {rules(s)}: {s}"


def test_masked_output():
    out = "\n".join(str(f) for f in scan_text("t.json", "Contact: 9876501234 PAN ABCPE1234F"))
    assert "9876501234" not in out and "ABCPE1234F" not in out, out


def test_credit_window_ends():
    text = "/* Copyright (c) 2020 Someone */\n" + "x\n" * 40 + "mail someone.private@example.org"
    assert "email" in rules(text)


def test_click_check_addresses_are_safe_only_there():
    spec = "tests/click/site.spec.mjs"
    for e in ("test.ped@gmali.com", "test.ped@yahoo.com", "test.ped@gmail.com"):
        assert scan_text(spec, f"['{e}']") == []
        assert [f.rule for f in scan_text("index.html", e)] == ["email"]      # same address, another file
    assert [f.rule for f in scan_text(spec, "someone.private@gmail.com")] == ["email"]   # another address, same file


def test_forbidden_files_and_clean_folder():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        (root / "index.html").write_text("<p>Paid Rs 1,23,456</p>")
        assert scan(root) == []
        (root / "data").mkdir()
        (root / "data" / "job_codes.parquet").write_bytes(b"PAR1")
        assert [f.rule for f in scan(root)] == ["file"]


def test_site_in_a_subfolder_uses_its_own_ignore_file():
    # The live site is web/, a Vercel project of its own. The repo-root
    # .vercelignore keeps web/ off the other site; it must not hide web/'s
    # files from web/'s own scan. Patterns with a path anchor to web/.
    import subprocess
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        files = {".vercelignore": "web/\n", "index.html": "x", "web/.vercelignore": "*.py\nwork/skip.json\n",
                 "web/index.html": "x", "web/fill.py": "x", "web/work/a.json": "{}", "web/work/skip.json": "{}"}
        for f, t in files.items():
            (root / f).parent.mkdir(parents=True, exist_ok=True)
            (root / f).write_text(t)
        git = ["git", "-C", d, "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(git + ["init", "-q"], check=True)
        subprocess.run(git + ["add", "-A"], check=True)
        subprocess.run(git + ["commit", "-qm", "t"], check=True)
        from ped.checks.privacy_scan import served_files
        assert served_files(root / "web") == [".vercelignore", "index.html", "work/a.json"]
        assert not any(f.startswith("web/") for f in served_files(root))


def test_mobile_only_in_contractor_fields():
    from ped.privacy import mobile_only
    assert mobile_only("9876501234") and mobile_only(" +91 98765 01234 ")
    assert not mobile_only("PWD/CL-1/2019") and not mobile_only("943488700")
    assert not mobile_only("Sri R Lokesh 9876501234")   # a name with a number is not blanked


def test_rule_shared_with_build():
    assert private_doc("WB-Ot--12345678-PAN%20-%20Someone.pdf")
    assert not private_doc("WO-6--12345678-Agreement.pdf")


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok  ", t.__name__)
    print(f"{len(tests)} tests passed")


# ---- Our own Excel downloads (14 Dec 2026): opened and scanned, not blocked ----

def _workbook(path: Path, rows):
    import openpyxl
    wb = openpyxl.Workbook()
    for r in rows:
        wb.active.append(r)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def test_our_clean_download_passes():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        _workbook(root / "work-xlsx/J1.xlsx", [["Job", "Amount (Rs)"], ["107-23-000012", 11000000]])
        assert scan(root) == []


def test_our_download_with_a_leak_is_caught():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        _workbook(root / "work-xlsx/J1.xlsx", [["Contact", "9876501234"],
                                               ["Paper", f"{FILES}WB-Ot--12345678-Pan card Ramesh.pdf"]])
        found = scan(root)
        assert {f.rule for f in found} == {"phone", "doc-link"}
        assert all(f.path == "work-xlsx/J1.xlsx" for f in found)
        assert "9876501234" not in "".join(map(str, found))   # masked


def test_excel_outside_our_download_folder_is_still_blocked():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        _workbook(root / "data/J1.xlsx", [["Job"], ["107-23-000012"]])
        _workbook(root / "J1.xlsx", [["Job"], ["107-23-000012"]])
        assert sorted((f.rule, f.path) for f in scan(root)) == [("file", "J1.xlsx"), ("file", "data/J1.xlsx")]


def test_unreadable_download_is_a_finding():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        (root / "work-xlsx").mkdir()
        (root / "work-xlsx/J1.xlsx").write_bytes(b"PAR1 not an Excel file")
        assert [(f.rule, f.shown) for f in scan(root)] == [("file", "not a readable Excel file")]


def test_blanked_paper_stays_private():
    # Names blanked from the history (14 Dec 2026) must still be left off the site.
    assert private_doc("[private paper removed]")
    assert private_doc("https://accounts.bbmp.gov.in/vssIFMS/Files1/%5Bprivate%20paper%20removed%5D")
