"""Tests de l'API avec TestClient.

TestClient simule des requêtes HTTP sans lancer de vrai serveur.
On remplace (« mock ») le LLM et Docker par de fausses fonctions avec
monkeypatch : les tests sont rapides, gratuits et marchent sans Docker ni clé API.
"""
import pytest
from fastapi.testclient import TestClient

import api.main
from api.main import app
from src.llm import LLMQuotaError

client = TestClient(app)

CODE = "def add(a, b):\n    return a + b\n"
TESTS = "import module_under_test\n\ndef test_add():\n    assert module_under_test.add(1, 2) == 3\n"


# --- /health ---------------------------------------------------------------

def test_health_returns_ok():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


# --- /analyze --------------------------------------------------------------

def test_analyze_finds_function():
    r = client.post("/analyze", json={"source": CODE})
    assert r.status_code == 200
    data = r.json()
    assert [f["name"] for f in data["functions"]] == ["add"]
    assert data["functions"][0]["args"] == ["a", "b"]
    assert data["classes"] == []


def test_analyze_invalid_python_returns_422():
    r = client.post("/analyze", json={"source": "def oops(:\n"})
    assert r.status_code == 422
    assert "Code Python invalide" in r.json()["detail"]


def test_analyze_missing_source_returns_422():
    r = client.post("/analyze", json={})
    assert r.status_code == 422


def test_analyze_empty_source_returns_422():
    r = client.post("/analyze", json={"source": ""})
    assert r.status_code == 422


# --- /generate -------------------------------------------------------------

@pytest.fixture
def fake_llm(monkeypatch):
    """Remplace l'appel au LLM par une réponse fixe (sans réseau)."""
    calls = []

    def fake_ask_llm(prompt, system=None):
        calls.append(prompt)
        return "```python\ndef test_add():\n    assert module_under_test.add(1, 2) == 3\n```"

    monkeypatch.setattr("src.generator.ask_llm", fake_ask_llm)
    return calls


def test_generate_returns_cleaned_tests(fake_llm):
    r = client.post("/generate", json={"source": CODE})
    assert r.status_code == 200
    data = r.json()
    assert data["tests"].startswith("import module_under_test")
    assert "```" not in data["tests"]
    assert data["analysis"]["functions"][0]["name"] == "add"
    assert len(fake_llm) == 1  # le LLM a été appelé une seule fois


def test_generate_invalid_python_does_not_call_llm(fake_llm):
    r = client.post("/generate", json={"source": "def oops(:\n"})
    assert r.status_code == 422
    assert fake_llm == []


def test_generate_llm_error_returns_502(monkeypatch):
    def broken_llm(prompt, system=None):
        raise RuntimeError("GROQ_API_KEY manquante dans .env")

    monkeypatch.setattr("src.generator.ask_llm", broken_llm)
    r = client.post("/generate", json={"source": CODE})
    assert r.status_code == 502
    assert "GROQ_API_KEY" in r.json()["detail"]


# --- /run ------------------------------------------------------------------

def test_run_returns_sandbox_result(monkeypatch):
    received = {}

    def fake_sandbox(source, tests, timeout=30):
        received.update(source=source, tests=tests, timeout=timeout)
        return {"stdout": "1 passed", "stderr": "", "returncode": 0, "success": True}

    monkeypatch.setattr(api.main, "run_in_sandbox", fake_sandbox)
    r = client.post("/run", json={"source": CODE, "tests": TESTS, "timeout": 10})
    assert r.status_code == 200
    assert r.json()["success"] is True
    assert received == {"source": CODE, "tests": TESTS, "timeout": 10}


def test_run_without_docker_reports_error(monkeypatch):
    monkeypatch.setattr("src.sandbox._check_docker", lambda: "Docker n'est pas installé ou pas dans le PATH.")
    r = client.post("/run", json={"source": CODE, "tests": TESTS})
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is False
    assert "Docker" in data["stderr"]


def test_run_timeout_too_large_returns_422():
    r = client.post("/run", json={"source": CODE, "tests": TESTS, "timeout": 999})
    assert r.status_code == 422


def test_run_missing_tests_returns_422():
    r = client.post("/run", json={"source": CODE})
    assert r.status_code == 422


# --- Réglages de la version en ligne ----------------------------------------

def test_health_reports_sandbox_state(monkeypatch):
    monkeypatch.delenv("SANDBOX_ENABLED", raising=False)
    assert client.get("/health").json()["sandbox_enabled"] is True
    monkeypatch.setenv("SANDBOX_ENABLED", "false")
    assert client.get("/health").json()["sandbox_enabled"] is False


def test_run_disabled_returns_503_without_running_anything(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("le sandbox ne doit pas être appelé")

    monkeypatch.setenv("SANDBOX_ENABLED", "false")
    monkeypatch.setattr(api.main, "run_in_sandbox", forbidden)
    r = client.post("/run", json={"source": CODE, "tests": TESTS})
    assert r.status_code == 503
    assert "désactivée" in r.json()["detail"]


@pytest.mark.parametrize("route", ["/analyze", "/generate", "/run"])
@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer faux"}])
def test_token_required_when_configured(monkeypatch, fake_llm, route, headers):
    monkeypatch.setenv("API_TOKEN", "bon-jeton")
    r = client.post(route, json={"source": CODE, "tests": TESTS}, headers=headers)
    assert r.status_code == 401
    assert fake_llm == []


def test_good_token_is_accepted(monkeypatch, fake_llm):
    monkeypatch.setenv("API_TOKEN", "bon-jeton")
    r = client.post("/generate", json={"source": CODE},
                    headers={"Authorization": "Bearer bon-jeton"})
    assert r.status_code == 200


def test_health_stays_open_with_token(monkeypatch):
    """Render appelle /health sans jeton pour savoir si l'API est en vie."""
    monkeypatch.setenv("API_TOKEN", "bon-jeton")
    assert client.get("/health").status_code == 200


def test_generate_too_long_returns_413_without_calling_llm(monkeypatch, fake_llm):
    monkeypatch.setenv("MAX_SOURCE_CHARS", "10")
    r = client.post("/generate", json={"source": CODE})
    assert r.status_code == 413
    assert "maximum 10" in r.json()["detail"]
    assert fake_llm == []


def test_generate_quota_returns_429(monkeypatch):
    def quota(prompt, system=None):
        raise LLMQuotaError("Quota gratuit de Groq atteint.")

    monkeypatch.setattr("src.generator.ask_llm", quota)
    r = client.post("/generate", json={"source": CODE})
    assert r.status_code == 429
    assert "Quota" in r.json()["detail"]
