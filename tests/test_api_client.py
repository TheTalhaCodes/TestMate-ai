"""Tests du client HTTP utilisé par Streamlit.

Deux techniques :
1. Brancher le client directement sur l'application FastAPI grâce à TestClient
   (qui EST un httpx.Client). On teste ainsi le vrai aller-retour
   client -> API -> src/, sans lancer de serveur.
2. Utiliser httpx.MockTransport pour simuler un serveur en panne ou éteint.
"""
import httpx
import pytest
from fastapi.testclient import TestClient

import api.main
from api.main import app
from api_client import DEFAULT_API_URL, ApiClient, ApiError, get_api_url

# TestClient ne gère pas les délais (timeout) qu'on lui passe : il les ignore
# et le signale par un avertissement, sans conséquence ici.
pytestmark = pytest.mark.filterwarnings("ignore:You should not use the 'timeout'")

CODE = "def add(a, b):\n    return a + b\n"
TESTS = "import module_under_test\n\ndef test_add():\n    assert module_under_test.add(1, 2) == 3\n"


@pytest.fixture
def client():
    """Client branché sur la vraie API, en mémoire."""
    return ApiClient(base_url="http://testserver", http=TestClient(app))


def mock_client(handler, base_url: str = "http://fake") -> ApiClient:
    """Client branché sur un faux serveur défini par `handler`."""
    http = httpx.Client(base_url=base_url, transport=httpx.MockTransport(handler))
    return ApiClient(base_url=base_url, http=http)


# --- Configuration ---------------------------------------------------------

def test_api_url_default(monkeypatch):
    monkeypatch.delenv("API_URL", raising=False)
    assert get_api_url() == DEFAULT_API_URL


def test_api_url_from_env_strips_trailing_slash(monkeypatch):
    monkeypatch.setenv("API_URL", "https://testmate.example.com/")
    assert get_api_url() == "https://testmate.example.com"
    assert ApiClient().base_url == "https://testmate.example.com"


# --- Aller-retour avec la vraie API -----------------------------------------

def test_health(client):
    assert client.health()["status"] == "ok"
    assert client.is_up() is True


def test_analyze(client):
    data = client.analyze(CODE)
    assert [f["name"] for f in data["functions"]] == ["add"]


def test_generate(client, monkeypatch):
    monkeypatch.setattr("src.generator.ask_llm", lambda prompt, system=None: "def test_x():\n    pass\n")
    data = client.generate(CODE)
    assert data["tests"].startswith("import module_under_test")
    assert data["analysis"]["functions"][0]["name"] == "add"


def test_run(client, monkeypatch):
    received = {}

    def fake_sandbox(source, tests, timeout=30):
        received.update(source=source, tests=tests, timeout=timeout)
        return {"stdout": "1 passed", "stderr": "", "returncode": 0, "success": True}

    monkeypatch.setattr(api.main, "run_in_sandbox", fake_sandbox)
    data = client.run(CODE, TESTS, timeout=10)
    assert data["success"] is True
    assert received == {"source": CODE, "tests": TESTS, "timeout": 10}


# --- Erreurs renvoyées par l'API --------------------------------------------

def test_invalid_python_raises_readable_error(client):
    with pytest.raises(ApiError, match=r"Erreur 422.*Code Python invalide"):
        client.analyze("def oops(:\n")


def test_llm_failure_raises_502(client, monkeypatch):
    def broken_llm(prompt, system=None):
        raise RuntimeError("GROQ_API_KEY manquante dans .env")

    monkeypatch.setattr("src.generator.ask_llm", broken_llm)
    with pytest.raises(ApiError, match=r"Erreur 502.*GROQ_API_KEY"):
        client.generate(CODE)


def test_pydantic_validation_error_is_flattened(client):
    with pytest.raises(ApiError) as exc:
        client.run(CODE, TESTS, timeout=999)
    message = str(exc.value)
    assert "Erreur 422" in message
    assert "timeout" in message  # le champ fautif est nommé


def test_non_json_error_body():
    c = mock_client(lambda request: httpx.Response(500, text="Internal Server Error"))
    with pytest.raises(ApiError, match=r"Erreur 500.*Internal Server Error"):
        c.health()


# --- API éteinte ou lente ---------------------------------------------------

def test_api_down_gives_helpful_message():
    def refuse(request):
        raise httpx.ConnectError("Connection refused", request=request)

    c = mock_client(refuse, base_url=DEFAULT_API_URL)
    with pytest.raises(ApiError, match="Impossible de joindre l'API") as exc:
        c.generate(CODE)
    assert "uvicorn api.main:app" in str(exc.value)
    assert c.is_up() is False


def test_api_timeout_gives_helpful_message():
    def slow(request):
        raise httpx.ReadTimeout("timed out", request=request)

    with pytest.raises(ApiError, match="n'a pas répondu à temps"):
        mock_client(slow).analyze(CODE)


# --- API hébergée en ligne ---------------------------------------------------

def test_token_is_sent_to_protected_api(client, monkeypatch):
    # Le client et l'API lisent la même variable : ici ils sont d'accord.
    monkeypatch.setenv("API_TOKEN", "bon-jeton")
    assert client.analyze(CODE)["functions"][0]["name"] == "add"


def test_no_authorization_header_without_token():
    seen = []

    def handler(request):
        seen.append(request.headers)
        return httpx.Response(200, json={"status": "ok"})

    mock_client(handler).health()
    assert "authorization" not in seen[0]


def test_wait_until_up_retries_while_api_wakes_up():
    answers = [httpx.Response(503), httpx.Response(503), httpx.Response(200, json={})]
    c = mock_client(lambda request: answers.pop(0))
    assert c.wait_until_up(max_wait=5, pause=0) is True
    assert answers == []


def test_wait_until_up_gives_up():
    c = mock_client(lambda request: httpx.Response(503))
    assert c.wait_until_up(max_wait=0.05, pause=0.01) is False


def test_hosted_api_down_does_not_mention_uvicorn():
    def refuse(request):
        raise httpx.ConnectError("Connection refused", request=request)

    with pytest.raises(ApiError) as exc:
        mock_client(refuse).generate(CODE)
    assert "uvicorn" not in str(exc.value)
