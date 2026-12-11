"""A work's display description: the one place the rule lives (CONTEXT.md, publication step 6).

The official title never changes. It is the evidence. The display description is
the label the site shows.

  kind      when                                                   display description
  reuse     concise, natural title: under REUSE_MAX characters,    the title, spacing cleaned (clean_title)
            at most REUSE_WORDS words, no administrative wording
            (admin_terms finds none)
  shorten   any other single-work title                            written; aim 8-12 words, never over 15
  package   multi-work title: states 2+ works, lists 2+ works      written package summary + component list
            (numbered or lettered), or implicit (implicit_signals)

The word "package" alone does not make a multi-work title: most such titles name a
package and describe one job ("... Package No 04").

Writing rules for generated text (Mridhula, 11 Dec 2026):
  - keep the work type and the place; aim 8-12 words, 15 at most;
  - spell places as the official title does (case and spacing may change). Correct a
    spelling only from an authoritative place-name list; never guess.
    unsupported_names() flags capitalised words the official title does not contain;
  - when the summary names only some of many places, say so ("... and nearby areas").

A written (generated) description reaches the site only when it is reviewed
(publishable). Hand edits live in a corrections file, never in regenerated output.
"""
from __future__ import annotations

import re

REUSE_MAX = 100          # a reused title is under this many characters ...
REUSE_WORDS = 12         # ... and at most this many words
SHORT_WORDS = (8, 12)    # target word range for a written description
MAX_WORDS = 15           # never more than this

SOURCES = ("official", "generated", "edited")
REVIEW = ("unchecked", "reviewed")
COMPONENT_STATUS = {
    "listed": "the title lists the works and they were extracted",
    "not_listed": "the title states a count but does not list the works",
    "extraction_failed": "the title seems to list works but they could not be extracted",
    "ambiguous": "the structure or count is unclear (implicit list, several packages, counts disagree)",
    "possible_duplicates": "two listed works read almost the same",
}

# Administrative wording that keeps a short title out of reuse (from Mridhula's examples, 11 Dec 2026)
ADMIN = [
    (r"\bward\s*(no|number)\b|\bw\.\s*no\b|\bward\s*-?\s*\d", "ward number"),
    (r"\b20\d\d\s*-\s*\d{2,4}\b|\bfor the year\b", "financial year"),
    (r"\bsurrounding areas?\b", "surrounding area"),
    (r"\bimprovements?\s+(to|of)\b", "improvements to"),
    (r"\bproviding\b|\binstallation\b|\bupgradation\b|\berection\b", "procedural verb"),
    (r"\bhorticulture works\b", "department term"),
    (r"\bvide\b|\bg\.?\s*o\.?\b|\bsl\.?\s*no\b|\baction plan\b", "order reference"),
    (r"\bpackage\b|\bpkg\b", "package name"),
    (r"\b(sub[- ]?)?division\b|\bzone\b", "office area"),
    (r"(?<!\S)&|&(?!\S)", "ampersand"),
]

_COUNT = re.compile(r"(\d{1,2})\s*works?\b", re.I)
_GO = re.compile(r"(?:G\.?\s*O\.?|Action\s*Plan)[^()]{0,25}?S[lI]\.?\s*No\.?\s*[:.]?\s*"
                 r"((?:\d{1,3}\s*(?:,|and|&|to|-)?\s*){2,})", re.I)
_VERB = re.compile(r"\b(re-?construction of|construction of|re-?asphalting of|asphalting of|improvements? (?:to|of)|"
                   r"providing|development of|desilting of|restoration of|remodell?ing of|repairs? (?:to|of)|"
                   r"drilling of|replacement of|resurfacing of)\b", re.I)
_STOP = {"of", "in", "at", "the", "to", "and", "ward", "no", "works", "work", "a", "on", "for", "new", "old"}


def clean_title(t: str) -> str:
    """Spacing and punctuation only. Words, spelling and case stay as recorded,
    except an all-capitals title, which becomes sentence case."""
    s = re.sub(r"\s+", " ", t or "").strip()
    s = re.sub(r"\s+([,.;:)])", r"\1", s)        # no space before , . ; : )
    s = re.sub(r"([(])\s+", r"\1", s)              # no space after (
    s = re.sub(r",(?=[A-Za-z])", ", ", s)          # a space after a comma
    s = re.sub(r"[\s,;:.]+$", "", s)               # no trailing comma, colon or full stop
    if s.isupper():
        s = s[:1] + s[1:].lower()
    return s


def admin_terms(t: str) -> list[str]:
    """Administrative wording found in a title (empty = none)."""
    return [name for pat, name in ADMIN if re.search(pat, t or "", re.I)]


def reusable(t: str) -> bool:
    """Concise and natural: short, few words, no administrative wording."""
    c = clean_title(t)
    return len(c) < REUSE_MAX and len(c.split()) <= REUSE_WORDS and not admin_terms(c)


# ---------- counts ----------
def stated_counts(t: str) -> list[int]:
    """Every "N works" the title states (a title may join two packages)."""
    out = []
    for m in _COUNT.finditer(t or ""):
        # "Annexure-09 Works Sl no.83 to 102 (20 works)" states 20 works;
        # Annexure-09 is a document label, not a second nine-work count.
        if "annexure" in (t or "")[max(0, m.start() - 18):m.start()].lower():
            continue
        out.append(int(m.group(1)))
    return out


def stated_total(t: str) -> int | None:
    """The package's work count, or None when there is none or it does not reconcile.
    One count: that count. Several: the largest, when it equals the sum of the rest
    ("12 works ... 1 work ... 1 work ... 14 works" -> 14)."""
    st = stated_counts(t)
    if not st:
        return None
    if len(st) == 1:
        return st[0]
    big = max(st)
    if st.count(big) == 1 and big == sum(st) - big:
        return big
    # A record can explicitly join two packages, each with its own count.
    # In that case the record total is the sum of the package counts.
    if len(re.findall(r"\bpackage\b", t or "", re.I)) >= 2:
        return sum(st)
    return None


def go_serials(t: str) -> list[int]:
    """GO / Action Plan serial numbers listed in a title ("GO SL No 01, 02, 03", "Sl no: 70 to 90")."""
    m = _GO.search(t or "")
    if not m:
        return []
    s = m.group(1)
    r = re.search(r"(\d+)\s*to\s*(\d+)", s)
    if r and int(r.group(2)) > int(r.group(1)):
        return list(range(int(r.group(1)), int(r.group(2)) + 1))
    return [int(x) for x in re.findall(r"\d+", s)]


def implicit_signals(t: str) -> list[str]:
    """Signs of a multi-work record that does not say "N works" or number its works."""
    sig = []
    g = go_serials(t)
    if len(g) >= 2:
        sig.append(f"{len(g)} GO serial numbers")
    verbs = [v.lower().replace("-", "") for v in _VERB.findall(t or "")]
    top = max((verbs.count(v) for v in set(verbs)), default=0)
    if top >= 3:
        sig.append(f"a work clause repeats {top} times")
    return sig


# ---------- components ----------
def _num_marker(n: int) -> re.Pattern:
    # "1)", "1.", "(1)." anywhere not inside a number or code; or a bare "1 " before a capital
    return re.compile(rf"(?<![\w./-]){n}\s*[).]+(?!\d)\s*|(?<![\w./-]){n}\s+(?=[A-Z])")


def _let_marker(n: int) -> re.Pattern:
    # "(a)", "a)" : a letter always followed by ")"
    return re.compile(rf"(?<![\w./-])\(?{'abcdefghij'[n - 1]}\)\s*")


def _split(t: str, marker) -> list[str]:
    found, pos, n = [], 0, 1
    while n <= 10 or marker is _num_marker:
        m = marker(n).search(t, pos)
        if not m:
            break
        found.append(m)
        pos, n = m.end(), n + 1
    if len(found) < 2:
        return []
    parts = []
    for i, m in enumerate(found):
        end = found[i + 1].start() if i + 1 < len(found) else len(t)
        parts.append(re.sub(r"\s+(and|&)$", "", clean_title(t[m.end():end]).strip(" .(").rstrip(" (,")))
    return parts


def components(t: str) -> list[str]:
    """The works listed in a title, in order: numbered (1, 2, 3 ...) or lettered ((a), (b) ...).
    Empty if fewer than 2."""
    return _split(t or "", _num_marker) or _split(t or "", _let_marker)


def _has_list_markers(t: str) -> bool:
    return bool(re.search(r"(?<![\w./-])\(?(1|a|i)\s*\)|(?<![\w./-])1\.\s*[A-Z]", t or ""))


def _tokens(s: str) -> set[str]:
    return {w[:6] for w in re.findall(r"[a-z]+", s.lower()) if w not in _STOP and len(w) > 2}


def duplicate_pairs(comps: list[str], at: float = 0.85) -> list[tuple[int, int]]:
    """Listed works that read almost the same (word overlap >= at), 1-based."""
    out = []
    for i in range(len(comps)):
        for j in range(i + 1, len(comps)):
            a, b = _tokens(comps[i]), _tokens(comps[j])
            if a and b and len(a & b) / len(a | b) >= at:
                out.append((i + 1, j + 1))
    return out


def _component_count(c: str) -> int:
    st = stated_counts(c)
    return st[0] if len(st) == 1 else 1


# ---------- kind and status ----------
def is_multi(t: str) -> bool:
    """Explicit multi-work title: it states 2 or more works, or lists 2 or more."""
    return any(c >= 2 for c in stated_counts(t)) or len(components(t)) >= 2


def kind(t: str) -> str:
    """reuse / shorten / package (see the module table)."""
    if is_multi(t) or implicit_signals(t):
        return "package"
    return "reuse" if reusable(t) else "shorten"


def component_status(t: str) -> str | None:
    """Why a package has, or has no, component list (COMPONENT_STATUS). None for a single work."""
    if kind(t) != "package":
        return None
    comp, st = components(t), stated_counts(t)
    if not is_multi(t) or (st and stated_total(t) is None):
        return "ambiguous"
    if comp:
        if duplicate_pairs(comp):
            return "possible_duplicates"
        tot = stated_total(t)
        if tot is not None and tot not in (len(comp), sum(_component_count(c) for c in comp)):
            return "ambiguous"
        return "listed"
    return "extraction_failed" if _has_list_markers(t) else "not_listed"


def count_flags(t: str) -> list[str]:
    """Reasons a package title needs a person to look at its structure."""
    st, comp, flags = stated_counts(t), components(t), []
    if len(st) > 1 and stated_total(t) is None:
        flags.append(f"title states several counts and no total that matches them ({' + '.join(map(str, st))} works)")
    tot = stated_total(t)
    if tot is not None and comp and tot not in (len(comp), sum(_component_count(c) for c in comp)):
        flags.append(f"title says {tot} works, {len(comp)} listed")
    return flags


# ---------- checks on written text ----------
GENERIC = {"package", "cctv", "cm", "orr", "zone", "east", "west", "north", "south", "central", "lake", "lakes",
           "road", "roads", "ward", "wards", "park", "parks", "village", "constituency"}


def unsupported_names(display: str, official: str) -> list[str]:
    """Capitalised words in the display text that the official title does not contain
    (case and spacing ignored). Guards against guessed or 'corrected' place names."""
    off = [w.lower() for w in re.findall(r"[A-Za-z]+", official or "")]
    offs = set(off)
    joined = {a + b for a, b in zip(off, off[1:])} | {a + b + c for a, b, c in zip(off, off[1:], off[2:])}
    words = re.findall(r"[A-Za-z]+", display or "")
    bad = []
    for i, w in enumerate(words):
        lw = w.lower()
        if i == 0 or not w[0].isupper() or lw in GENERIC or lw in offs or lw.rstrip("s") in offs:
            continue
        nxt = words[i + 1].lower() if i + 1 < len(words) else ""
        prv = words[i - 1].lower()
        joined_to_stopword = any(x.endswith(lw) and x[:-len(lw)] in _STOP for x in off)
        if lw + nxt in offs or prv + lw in offs or lw in joined or joined_to_stopword:
            continue
        bad.append(w)
    return bad


# Wording a written description may not use (subset of ADMIN). A zone or office area may name the
# area of the work ("across the East zone"); a ward number may stay when the title names no place.
BANNED_IN_DISPLAY = ("ward number", "financial year", "surrounding area", "improvements to", "procedural verb",
                     "department term", "order reference", "package name", "ampersand")
_NOT_PLACE = GENERIC | {"no", "nos", "sub", "division", "and", "the", "led", "cc", "rcc", "swd", "ug", "ab"}


def _names_a_place(display: str) -> bool:
    words = re.findall(r"[A-Za-z]+", display or "")
    return any(w[0].isupper() and w.lower() not in _NOT_PLACE for w in words[1:])


TIE_BREAKERS = ("package name", "financial year", "ward number")


def display_problems(display: str, official: str, is_package: bool = False, distinguishing: bool = False) -> list[str]:
    """Rule breaks in a written description (CONTEXT.md step 6). Empty = none.
    distinguishing: the work's label was the same as another work's; a package number or year
    may then stay as the detail that tells them apart (Mridhula, 11 Dec 2026)."""
    s = re.sub(r"^Package of \d+\s*", "", display or "")
    found = [a for a in admin_terms(s) if a in BANNED_IN_DISPLAY]
    if is_package:
        found = [a for a in found if a != "package name"]
    if distinguishing:
        found = [a for a in found if a not in TIE_BREAKERS]
    if not _names_a_place(display):
        found = [a for a in found if a != "ward number"]
    return ["banned wording: " + ", ".join(found)] if found else []


def repeated_labels(labels: dict[str, str]) -> dict[str, list[str]]:
    """key -> the other keys whose display description is the same (case ignored)."""
    by: dict[str, list[str]] = {}
    for k, v in labels.items():
        by.setdefault((v or "").strip().lower(), []).append(k)
    return {k: [o for o in ks if o != k] for ks in by.values() if len(ks) > 1 for k in ks}


def word_count(s: str) -> int:
    return len((s or "").split())


def publishable(rec: dict) -> bool:
    """May the site show this display description? Official text: yes.
    Generated or edited text: only once reviewed."""
    if rec.get("description_source") == "official":
        return True
    return rec.get("review_status") == "reviewed"
