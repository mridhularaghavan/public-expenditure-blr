"""What must never be published: one rule for the build and the privacy scan.

Contractor identity and bank papers (CLAUDE.md): PAN cards, GST certificates
and trade licences (slots WO-11, WO-12, WO-13), and the same papers, plus
Aadhaar and cancelled cheques, uploaded under any other slot.
"""
from __future__ import annotations

import re
import urllib.parse

PRIVATE_SLOTS = {"WO-11", "WO-12", "WO-13"}
# A PAN/GST/licence file can be uploaded under another slot; its name still
# carries the private slot, e.g. "WB-RH--38410343-WO-12--57553750-GST Certificate".
# Found 19 Nov 2026 on 11 work pages. Bill attachments write it "-wo-12-l4-".
PRIVATE_IN_NAME = re.compile(r"-WO-1[123]-", re.I)
# Identity and bank papers uploaded under an ordinary slot (WB-Ot, WB-GSTInv,
# WO-10, bill attachments): PAN, Aadhaar, cancelled cheque, GST certificate,
# trade licence. Matched on the part of the file name a person typed. Found
# 5 Dec 2026: 535 links on the work pages. "Mb cheque" is a measurement check.
ID_PAPER = re.compile(
    r"\bpan\b|\bpan\s*-?\s*c[ao]r[dt]|\bpancard"
    r"|\ba{1,2}dh+a{1,2}r"
    r"|cancel+(?:ed)?\s*che(?:que|ck)|(?<!mb\s)\bcheque\b(?!\s*meas)"
    r"|gst(?!inv)\w*[\s_-]*(?:reg|cert)|gst(?!inv)[^.]{0,30}certi|registration\s*cert\w*[^.]*gst"
    r"|trade\s*licen[cs]e",
    re.I)


def private_doc(name) -> bool:
    """True for a file that must not be linked: WO-11/12/13 or an identity paper."""
    name = urllib.parse.unquote(str(name or ""))
    if PRIVATE_IN_NAME.search(name) or any(f"{p}--" in name for p in PRIVATE_SLOTS):
        return True
    typed = re.sub(r"^.*?-\d{7,9}-(?:\d-)?", "", name, count=1)   # after slot and file id
    return bool(ID_PAPER.search(typed))


# A contractor field holding only a mobile number. The model read a phone
# into it (found 5 Dec 2026: contractor_reg_no of one Road History read).
MOBILE = re.compile(r"(?:\+91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}")


def mobile_only(value) -> bool:
    """True when a value is nothing but an Indian mobile number."""
    return bool(MOBILE.fullmatch(str(value or "").strip()))
