from types import SimpleNamespace

import pytest

from app.core import llm
from app.core.config import settings


class FakeCompletions:
    """Stands in for Groq: returns a scripted reply (or raises) per model name."""

    def __init__(self, replies: dict):
        self.replies = replies
        self.calls: list[str] = []

    async def create(self, model, **kwargs):
        self.calls.append(model)
        reply = self.replies[model]
        if isinstance(reply, Exception):
            raise reply
        message = SimpleNamespace(content=reply)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


@pytest.fixture
def fake_groq(monkeypatch):
    monkeypatch.setattr(settings, "groq_model", "primary")
    monkeypatch.setattr(settings, "groq_fallback_model", "fallback")

    def install(replies: dict) -> FakeCompletions:
        completions = FakeCompletions(replies)
        monkeypatch.setattr(
            llm, "_client", SimpleNamespace(chat=SimpleNamespace(completions=completions))
        )
        return completions

    return install


GOOD = '{"summary": "Backend dev", "titles": ["Intern"], "skills": ["Python"], "years_experience": 1}'


async def test_valid_output_uses_primary_only(fake_groq):
    groq = fake_groq({"primary": GOOD})

    profile = await llm.extract_profile("resume text")

    assert profile["skills"] == ["Python"]
    assert groq.calls == ["primary"]


async def test_nulls_become_empty_defaults(fake_groq):
    fake_groq({"primary": '{"summary": "x", "titles": null, "skills": null, "years_experience": null}'})

    profile = await llm.extract_profile("resume text")

    assert profile["titles"] == []
    assert profile["skills"] == []
    assert profile["years_experience"] == 0


async def test_invalid_output_falls_back(fake_groq):
    # skills must be a list; a plain string is rejected by validation
    groq = fake_groq({"primary": '{"skills": "Python"}', "fallback": GOOD})

    profile = await llm.extract_profile("resume text")

    assert profile["summary"] == "Backend dev"
    assert groq.calls == ["primary", "fallback"]


async def test_api_error_falls_back(fake_groq):
    groq = fake_groq({"primary": RuntimeError("model_not_found"), "fallback": GOOD})

    profile = await llm.extract_profile("resume text")

    assert profile["titles"] == ["Intern"]
    assert groq.calls == ["primary", "fallback"]


async def test_both_fail_raises_with_reasons(fake_groq):
    fake_groq({"primary": RuntimeError("model_not_found"), "fallback": "not json"})

    with pytest.raises(llm.LLMError) as exc_info:
        await llm.extract_profile("resume text")

    assert "primary: model_not_found" in str(exc_info.value)
    assert "fallback: invalid output" in str(exc_info.value)
