"""Ask Gemini to read document pages and answer with one JSON record.

One copy of the request, retry and stamp code that every run script used to
carry. Behaviour is the same as those copies (tests/test_extract_gemini.py).

    rec, tokens_in, tokens_out = ask_json(pages, prompt, client=ec.client)

- The model is ped.models.model(): pinned, or GEMINI_MODEL for one run.
- After a reply, models.note() stamps model and prompt; the caller adds
  **models.last_stamp() to the record it saves.
- Temperature 0; the reply must be JSON.
- Retries: up to `attempts` tries in all. Rate limits and server errors
  (429, 503, 500, timeouts) wait 5 s, 10 s, … and try again; a reply that is
  not JSON tries again at once; any other error stops.
- Copy filter: Gemini blanks a reply (RECITATION) when long text would be
  copied word for word. With on_recitation=(rewrite, flag), the next try
  sends rewrite(prompt) (e.g. "summarise the work name") and the record gets
  flag: True. This uses one of the tries.
"""
from __future__ import annotations

import json
import time
from collections.abc import Callable
from pathlib import Path

from ped import models

RETRY_ON = ("429", "RESOURCE_EXHAUSTED", "503", "500", "timed out", "Timeout")


def ask_json(pages: list[Path], prompt: str, *, client: Callable, max_tokens: int = 2000,
             timeout_ms: int | None = 120_000, attempts: int = 3, retry_on: tuple[str, ...] = RETRY_ON,
             on_recitation: tuple[Callable[[str], str], str] | None = None,
             parse: Callable[[str], dict] | None = None) -> tuple[dict, int, int]:
    """One record from the pages, and the tokens used (in, out).

    timeout_ms: None sends no timeout (the older extract_cc / extract_sanction).
    retry_on: error texts that are worth another try.
    parse: turns the reply text into the record. Default: json.loads, and
    anything that is not an object becomes {}.
    """
    from google.genai import types
    model = models.model()
    parts = [types.Part.from_bytes(data=p.read_bytes(), mime_type="image/png") for p in pages]
    sent = prompt
    last = None
    for attempt in range(attempts):
        try:
            r = client().models.generate_content(
                model=model, contents=parts + [types.Part.from_text(text=sent)],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json", temperature=0, max_output_tokens=max_tokens,
                    **({"http_options": types.HttpOptions(timeout=timeout_ms)} if timeout_ms else {})))
            if on_recitation and sent is prompt and r.text is None and r.candidates \
                    and "RECITATION" in str(r.candidates[0].finish_reason):
                sent = on_recitation[0](prompt)
                continue
            models.note(model, sent)
            u = r.usage_metadata
            raw = parse(r.text) if parse else json.loads(r.text)
            rec = raw if parse or isinstance(raw, dict) else {}
            if on_recitation and sent is not prompt and isinstance(raw, dict):
                rec[on_recitation[1]] = True
            return rec, (u.prompt_token_count or 0) if u else 0, (u.candidates_token_count or 0) if u else 0
        except json.JSONDecodeError as e:
            last = f"non-JSON: {e}"
        except Exception as e:
            last = str(e)
            if any(c in last for c in retry_on):
                time.sleep(5 * (attempt + 1))
                continue
            break
    raise RuntimeError(last or "unknown failure")
