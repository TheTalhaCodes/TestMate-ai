"""Tests des erreurs de Groq, avec un faux serveur (aucun appel réel)."""
import httpx
import pytest
from openai import OpenAI

import src.llm
from src.llm import LLMQuotaError, _ask_groq


@pytest.fixture
def groq_answers(monkeypatch):
    """Fait répondre Groq avec le code HTTP voulu et un message privé."""
    def configure(status: int):
        def handler(request):
            return httpx.Response(status, json={"error": {"message": "organization org_secret"}})

        def fake_openai(**kwargs):
            http = httpx.Client(transport=httpx.MockTransport(handler))
            return OpenAI(**kwargs, http_client=http, max_retries=0)

        monkeypatch.setenv("GROQ_API_KEY", "fausse-cle")
        monkeypatch.setattr(src.llm, "OpenAI", fake_openai)

    return configure


@pytest.mark.parametrize("status, message", [(429, "Quota gratuit"), (413, "trop long")])
def test_quota_errors_are_readable(groq_answers, status, message):
    groq_answers(status)
    with pytest.raises(LLMQuotaError, match=message):
        _ask_groq("prompt", "system")


@pytest.mark.parametrize("status", [401, 413, 429, 500])
def test_groq_message_is_never_exposed(groq_answers, status):
    groq_answers(status)
    with pytest.raises(RuntimeError) as exc:
        _ask_groq("prompt", "system")
    assert "org_secret" not in str(exc.value)
