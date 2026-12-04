"""Which Gemini model reads the documents. One place; fixed versions, never "-latest".

A "-latest" name is moved to a new model by Google (2 weeks' e-mail notice to
the key owner), so two runs a month apart could use different models. Fixed
names do not move. Chosen 5 Dec 2026: Google's stable models, no shutdown
date announced (aistudio.google.com/docs/deprecations, read 5 Dec 2026).

    FLASH_LITE  document reads (was gemini-flash-lite-latest)
    FLASH       budget promises and origin re-reads (was gemini-flash-latest)

Override for one run with GEMINI_MODEL=<id>; the record stamps what was used.
Reads made before 5 Dec 2026 carry no stamp: their model is not known.

Each new record carries:
    model       the model id sent to the API
    prompt_sha  first 12 hex of the SHA-256 of the prompt text sent
"""
from __future__ import annotations

import hashlib
import os
import threading

FLASH_LITE = "gemini-3.5-flash-lite"
FLASH = "gemini-3.8-flash"


def model(default: str = FLASH_LITE) -> str:
    """The model to call: GEMINI_MODEL if set, else the pinned default."""
    return os.environ.get("GEMINI_MODEL") or default


def stamp(model_id: str, prompt: str) -> dict:
    """What a record carries about how it was read."""
    return {"model": model_id, "prompt_sha": hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:12]}


# ask() runs in a worker thread and the same thread then saves the record, so
# ask() notes the stamp here and the caller collects it with last_stamp().
_local = threading.local()


def note(model_id: str, prompt: str) -> None:
    _local.stamp = stamp(model_id, prompt)


def last_stamp() -> dict:
    s, _local.stamp = getattr(_local, "stamp", None), None
    return s or {}
