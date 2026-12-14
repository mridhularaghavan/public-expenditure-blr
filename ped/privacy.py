"""What must never be published: one rule for the build and the privacy scan.

Contractor identity and bank papers (CLAUDE.md): PAN cards, GST certificates
and trade licences (slots WO-11, WO-12, WO-13), and the same papers, plus
Aadhaar, cancelled cheques, contractor licences and GST files that are not
invoices, uploaded under any other slot.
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


# Contractor licence copies (BBMP / PWD contractor licence), under any slot:
# the same paper as WO-13. And a GST file outside the GST-invoice slot whose
# name does not say it is an invoice ("gst.pdf", "gst copy", "gst harish"):
# it may be the GST registration certificate (WO-12). Invoices stay linked;
# they are covered by the privacy policy. Mridhula, 5 Dec 2026: 119 licence
# and 120 GST links on the work pages.
LICENCE = re.compile(r"licen[cs]e|lisence", re.I)
GST = re.compile(r"gst", re.I)
INVOICE_SLOT = re.compile(r"^WB-GSTInv", re.I)
INVOICE_WORD = re.compile(r"inv|bill|estimate|\best\b|%|tax|abstract|\bmb\b|measurement|chart", re.I)


# The marker that replaced every identity-paper name in the repo's history
# (14 Dec 2026). A blanked paper is still a private paper: never list it.
REMOVED = "[private paper removed]"


def private_doc(name) -> bool:
    """True for a file that must not be linked: WO-11/12/13 or an identity paper."""
    name = urllib.parse.unquote(str(name or ""))
    if REMOVED in name:   # blanked from the history before the repo went public (14 Dec 2026)
        return True
    if PRIVATE_IN_NAME.search(name) or any(f"{p}--" in name for p in PRIVATE_SLOTS):
        return True
    typed = re.sub(r"^.*?-\d{7,9}-(?:\d-)?", "", name, count=1)   # after slot and file id
    if ID_PAPER.search(typed):
        return True
    typed = re.sub(r"^.*?-\d{4,9}-(?:\d-)?", "", name, count=1)   # also short file ids
    if LICENCE.search(typed):
        return True
    return bool(GST.search(typed) and not INVOICE_SLOT.search(name) and not INVOICE_WORD.search(typed))


# A contractor field holding only a mobile number. The model read a phone
# into it (found 5 Dec 2026: contractor_reg_no of one Road History read).
MOBILE = re.compile(r"(?:\+91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}")


def mobile_only(value) -> bool:
    """True when a value is nothing but an Indian mobile number."""
    return bool(MOBILE.fullmatch(str(value or "").strip()))
