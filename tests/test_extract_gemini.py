"""ped.extract.gemini.ask_json, with a fake Gemini: no network, no key, no cost.

    pytest tests/test_extract_gemini.py        (from ped-map)
"""
import types

import pytest

from ped import models
from ped.extract import gemini


class Reply:
    def __init__(self, text=None, reason=None, err=None):
        self.text, self.err = text, err
        self.candidates = [types.SimpleNamespace(finish_reason=reason)] if reason else []
        self.usage_metadata = types.SimpleNamespace(prompt_token_count=11, candidates_token_count=7)


class FakeGemini:
    def __init__(self, *replies):
        self.replies, self.sent = list(replies), []
        self.models = self

    def generate_content(self, model, contents, config):
        self.sent.append({"model": model, "prompt": contents[-1].text, "max_tokens": config.max_output_tokens,
                          "timeout": config.http_options.timeout, "temperature": config.temperature})
        r = self.replies.pop(0)
        if r.err:
            raise Exception(r.err)
        return r


@pytest.fixture
def page(tmp_path, monkeypatch):
    monkeypatch.setattr(gemini.time, "sleep", lambda s: None)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    models.last_stamp()
    p = tmp_path / "p.png"
    p.write_bytes(b"\x89PNG")
    return [p]


def ask(page, fake, prompt="Read it.", **kw):
    return gemini.ask_json(page, prompt, client=lambda: fake, **kw)


def test_record_tokens_and_stamp(page):
    fake = FakeGemini(Reply('{"a": 1}'))
    assert ask(page, fake, max_tokens=4000, timeout_ms=180_000) == ({"a": 1}, 11, 7)
    assert fake.sent == [{"model": models.FLASH_LITE, "prompt": "Read it.", "max_tokens": 4000,
                          "timeout": 180_000, "temperature": 0}]
    assert models.last_stamp() == models.stamp(models.FLASH_LITE, "Read it.")


def test_not_an_object_becomes_empty(page):
    assert ask(page, FakeGemini(Reply("[1, 2]")))[0] == {}


@pytest.mark.parametrize("first", [Reply("not json"), Reply(err="429 RESOURCE_EXHAUSTED"),
                                   Reply(err="503 unavailable"), Reply(err="Request timed out")])
def test_retries_then_succeeds(page, first):
    fake = FakeGemini(first, Reply('{"a": 2}'))
    assert ask(page, fake)[0] == {"a": 2} and len(fake.sent) == 2


def test_other_error_stops_at_once(page):
    fake = FakeGemini(Reply(err="400 bad request"), Reply('{"a": 2}'))
    with pytest.raises(RuntimeError, match="400 bad request"):
        ask(page, fake)
    assert len(fake.sent) == 1


def test_gives_up_after_attempts(page):
    fake = FakeGemini(*[Reply(err="429")] * 3)
    with pytest.raises(RuntimeError, match="429"):
        ask(page, fake)
    assert len(fake.sent) == 3


def test_copy_filter_retries_with_summary_prompt(page):
    fake = FakeGemini(Reply(None, "FinishReason.RECITATION"), Reply('{"work_name": "x"}'))
    rec, _, _ = ask(page, fake, on_recitation=(lambda p: p + " Summarise.", "is_summary"))
    assert rec == {"work_name": "x", "is_summary": True}
    assert [s["prompt"] for s in fake.sent] == ["Read it.", "Read it. Summarise."]
    assert models.last_stamp() == models.stamp(models.FLASH_LITE, "Read it. Summarise.")


def test_copy_filter_without_handler_fails(page):
    with pytest.raises(RuntimeError):
        ask(page, FakeGemini(Reply(None, "FinishReason.RECITATION")))


def test_custom_parse_keeps_its_shape(page):
    rec, _, _ = ask(page, FakeGemini(Reply('{"sheets": []}')), parse=lambda t: {"parsed": t})
    assert rec == {"parsed": '{"sheets": []}'}


def test_model_override_for_one_run(page, monkeypatch):
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test")
    fake = FakeGemini(Reply("{}"))
    ask(page, fake)
    assert fake.sent[0]["model"] == "gemini-test"


def test_no_timeout_sends_none(page):
    fake = FakeGemini(Reply("{}"))
    fake.generate_content = lambda model, contents, config: (fake.sent.append(config.http_options), Reply("{}"))[1]
    ask(page, fake, timeout_ms=None)
    assert fake.sent == [None]


def test_own_retry_list(page):
    fake = FakeGemini(Reply(err="Request timed out"), Reply("{}"))
    with pytest.raises(RuntimeError, match="timed out"):
        ask(page, fake, retry_on=("429",))
    assert len(fake.sent) == 1
