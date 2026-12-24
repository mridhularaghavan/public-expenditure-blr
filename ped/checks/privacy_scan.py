"""Check what a site serves for data that must never be published.

    python3 -m ped.checks.privacy_scan                 this repo (ped-map)
    python3 -m ped.checks.privacy_scan ../priya-html   another site folder

Run from ped-map. Scans the files the site serves: files tracked in git,
minus those its .vercelignore keeps off (a folder that is not a git repo:
every file). Exits 1 if anything is found. Matches are masked in the
output, so a CI log never repeats a phone number or a PAN.

Rules (CLAUDE.md, "Never publish"):
  file          source workbooks, job codes, citizens' questions, secrets files.
                Our own Excel downloads (OUR_DOWNLOADS) are allowed, but each
                one is opened and every cell is scanned by the rules below.
  doc-link      a link to an identity or bank paper (ped/privacy.py)
  pii-field     contractor phone or e-mail fields from the bills or job codes
  email         an e-mail address not on ALLOWED_EMAILS
  phone         an Indian mobile number in text
  pan           a PAN in text
  gstin         a GST number in text
  secret        an API key or private key
"""
from __future__ import annotations

import argparse
import fnmatch
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

from ped.privacy import private_doc

REPO = Path(__file__).resolve().parents[2]

# Addresses the site shows on purpose. Add one only with a reason.
ALLOWED_EMAILS = {
    "publicexpenditure2026@gmail.com",   # the site's own contact address (site/config.js)
}
# An e-mail within 30 lines below a copyright or licence notice credits an
# open-source author (libraries bundled in the live page), not a person we name.
CREDIT_LINE = re.compile(r"copyright|\(c\)|@author|licen[cs]ed|contributors?|without warranty", re.I)
CREDIT_WINDOW = 30

# Findings checked by hand and known to be safe: (rule, file, exact value, reason).
# Rupee amounts stored as text look like mobile numbers. Add one only after
# checking the value's column.
KNOWN_SAFE = {
    ("phone", "wiki/review.html", "8944592400", "amount before the % column, Basavanagudi Package-10"),
    ("phone", "wiki/review.html", "8600282250", "final_cost read from a completion certificate"),
    ("phone", "wiki/review.html", "6329702585", "agreement_value read from a WO-6 agreement"),
    # Made-up addresses the click check types into the waitlist box (Mridhula, 25 Dec 2026).
    ("email", "tests/click/site.spec.mjs", "test.ped@gmali.com", "made up: tests the typo hint"),
    ("email", "tests/click/site.spec.mjs", "test.ped@yahoo.com", "made up: tests the Gmail-only message"),
    ("email", "tests/click/site.spec.mjs", "test.ped@gmail.com", "made up: tests the thank-you; this Mac only, never saved"),
}

FORBIDDEN_FILES = [
    "*.parquet", "*.xlsx", "*.xls", "*job_codes*",   # source data; job codes carry phones and e-mails
    "chat/local_store.json", "chat/questions-*.csv",  # citizens' typed questions
    ".env", ".env.*", "*.pem", "*.key", ".pat",       # secrets
]
# Our own Excel downloads, made from the site's data (Mridhula, 14 Dec 2026).
# Only these paths, relative to the site folder. Every cell, link and name in
# them is scanned like a page; any other Excel file is still a "file" finding.
OUR_DOWNLOADS = [
    "work-xlsx/*.xlsx",   # a work page's "Download Excel" (pipeline/work_pages/build.py)
]
BINARY = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".webp", ".pdf", ".woff", ".woff2", ".ttf", ".zip", ".gz"}

# A BBMP document file name: slot (may be empty), file id, then the name a
# person typed, e.g. "WB-Ot--12345678-x.pdf", "-12345678-x.jpg", "-77579-x.pdf".
DOC_NAME = re.compile(r"[A-Za-z0-9-]*-\d{4,9}-[^\"'<>\\]{1,200}?\.(?:pdf|jpe?g|png)", re.I)
RULES = {
    "pii-field": re.compile(r"contractor_?mobile\w*|contractor_?e-?mail\w*|contractormobile\d*", re.I),
    "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}"),
    # Not a JSON number or list item (":", ",", "["), not part of a link id or a longer token.
    "phone": re.compile(r"(?<![\w.:,\[/#=-])(?:\+91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?![\w.])"),
    "pan": re.compile(r"\b[A-Z]{3}[PCHFATBLJG][A-Z]\d{4}[A-Z]\b"),
    "gstin": re.compile(r"\b\d{2}[A-Z]{3}[PCHFATBLJG][A-Z]\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]\b"),
    "secret": re.compile(r"AIza[0-9A-Za-z_-]{35}|-----BEGIN [A-Z ]*PRIVATE KEY-----|\bsk-[A-Za-z0-9]{32,}"),
}


@dataclass
class Finding:
    rule: str
    path: str
    line: int
    shown: str

    def __str__(self):
        return f"{self.rule:10s} {self.path}:{self.line}  {self.shown}"


def mask(s: str) -> str:
    s = s.strip()
    if "@" in s:
        user, _, host = s.partition("@")
        return f"{user[:1]}***@{host}"
    return s[:2] + "*" * max(len(s) - 4, 1) + s[-2:] if len(s) > 4 else "****"


def served_files(root: Path) -> list[str]:
    """Files the site serves: tracked in git, minus .vercelignore."""
    root = root.resolve()
    git = ["git", "-C", str(root)]
    if subprocess.run(git + ["rev-parse"], capture_output=True).returncode != 0:
        return sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())
    tracked = subprocess.run(git + ["ls-files", "-z"], capture_output=True, check=True).stdout.decode().split("\0")
    kept_off = set()
    if (root / ".vercelignore").exists():
        # git reads --exclude-from patterns from the repo's top folder. For a
        # site in a subfolder (web/), anchor patterns that name a path to it.
        top = Path(subprocess.run(git + ["rev-parse", "--show-toplevel"], capture_output=True, check=True,
                                  text=True).stdout.strip()).resolve()
        sub = root.relative_to(top).as_posix()
        lines = []
        for line in (root / ".vercelignore").read_text().splitlines():
            t = line.strip()
            if sub != "." and t and not t.startswith("#") and "/" in t.rstrip("/"):
                neg, t = ("!", t[1:]) if t.startswith("!") else ("", t)
                t = f"{neg}/{sub}/{t.lstrip('/')}"
            lines.append(t)
        with tempfile.NamedTemporaryFile("w", suffix=".ignore", delete=False) as f:
            f.write("\n".join(lines) + "\n")
        try:
            out = subprocess.run(git + ["ls-files", "-z", "-i", "-c", f"--exclude-from={f.name}"],
                                 capture_output=True, check=True).stdout.decode()
        finally:
            os.unlink(f.name)
        kept_off = set(out.split("\0"))
    return sorted(f for f in tracked if f and f not in kept_off)


def scan_text(path: str, text: str) -> list[Finding]:
    found = []
    lines = text.splitlines()
    credit_at = -CREDIT_WINDOW - 1          # last line number with a credit notice
    for n, line in enumerate(lines, 1):
        if CREDIT_LINE.search(line):
            credit_at = n
        for m in DOC_NAME.finditer(line):
            if private_doc(m.group(0)):
                found.append(Finding("doc-link", path, n, m.group(0)[:60]))
        for rule, rx in RULES.items():
            for m in rx.finditer(line):
                hit = m.group(0)
                if rule == "email" and (hit.lower() in ALLOWED_EMAILS or n - credit_at <= CREDIT_WINDOW):
                    continue
                if any(r == rule and f == path and v == hit for r, f, v, _ in KNOWN_SAFE):
                    continue
                if rule == "pii-field":
                    found.append(Finding(rule, path, n, hit))
                else:
                    found.append(Finding(rule, path, n, mask(hit)))
    return found


def xlsx_text(path: Path) -> str | None:
    """Every cell value, sheet name and link in an Excel file, one per line.
    None when the file is not a readable Excel file."""
    try:
        z = zipfile.ZipFile(path)
        parts = [n for n in z.namelist() if n.endswith((".xml", ".rels"))]
        xml = [z.read(n).decode("utf-8", errors="replace") for n in parts]
    except (zipfile.BadZipFile, OSError):
        return None
    out = []
    for x in xml:
        out += re.findall(r"<(?:\w+:)?[tv][^>]*>([^<]*)</", x)       # cell text and values
        out += re.findall(r'\b(?:Target|name|location)="([^"]*)"', x)  # links, sheet names
    unescape = {"&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&apos;": "'"}
    return "\n".join(re.sub(r"&\w+;", lambda m: unescape.get(m.group(0), m.group(0)), v) for v in out)


def scan(root: Path) -> list[Finding]:
    found = []
    for f in served_files(root):
        if any(fnmatch.fnmatch(f, p) for p in OUR_DOWNLOADS):
            text = xlsx_text(root / f) if (root / f).is_file() else ""
            if text is None:
                found.append(Finding("file", f, 0, "not a readable Excel file"))
            else:
                found += scan_text(f, text)
            continue
        if any(fnmatch.fnmatch(f, p) or fnmatch.fnmatch(Path(f).name, p) for p in FORBIDDEN_FILES):
            found.append(Finding("file", f, 0, "this file must not be served"))
            continue
        if Path(f).suffix.lower() in BINARY:
            continue
        p = root / f
        if not p.is_file():
            continue
        found += scan_text(f, p.read_text(encoding="utf-8", errors="replace"))
    return found


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("root", nargs="?", default=str(REPO), help="site folder (default: this repo)")
    a = ap.parse_args(argv)
    root = Path(a.root)
    found = scan(root)
    for x in found:
        print(x)
    n = len(served_files(root))
    print(f"privacy scan: {n} served files in {root.resolve().name}, {len(found)} finding(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
