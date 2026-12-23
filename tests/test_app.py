"""Tests de l'interface Streamlit avec AppTest.

AppTest exécute app.py sans navigateur et permet d'inspecter ce qui s'affiche.
Ici on pointe API_URL vers un port où rien n'écoute, pour vérifier que
l'interface explique clairement que l'API est éteinte au lieu de planter.
"""
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from api_client import ApiClient, ApiError


@pytest.fixture
def app_api_down(monkeypatch):
    monkeypatch.setenv("API_URL", "http://127.0.0.1:9")  # port 9 : personne n'écoute
    at = AppTest.from_file("../app.py", default_timeout=15)
    at.run()
    return at


def test_app_starts_without_crashing(app_api_down):
    assert not app_api_down.exception
    assert "Générateur de tests" in app_api_down.title[0].value


def test_app_shows_api_down_in_sidebar(app_api_down):
    errors = [e.value for e in app_api_down.sidebar.error]
    assert "API injoignable" in errors
    assert "127.0.0.1:9" in app_api_down.sidebar.caption[0].value


def test_app_no_longer_imports_src():
    """Le frontend ne doit parler au backend que par HTTP."""
    from pathlib import Path

    code = (Path(__file__).parent.parent / "app.py").read_text(encoding="utf-8")
    assert "from src" not in code
    assert "import src" not in code


# --- API hébergée en ligne ---------------------------------------------------

@pytest.fixture
def hosted_app(monkeypatch):
    """L'interface face à une API hébergée qui dort au premier appel."""
    calls = []

    def fake_health(self, timeout=3.0):
        calls.append(timeout)
        if len(calls) == 1:
            raise ApiError("endormie")
        return {"status": "ok", "sandbox_enabled": False}

    monkeypatch.setenv("API_URL", "https://testmate.example.com")
    monkeypatch.setattr(ApiClient, "health", fake_health)
    st.cache_resource.clear()  # sinon le client du test précédent est réutilisé
    at = AppTest.from_file("../app.py", default_timeout=15)
    yield at, calls
    st.cache_resource.clear()


def test_app_waits_for_sleeping_api(hosted_app):
    at, calls = hosted_app
    at.run()
    assert not at.exception
    assert [s.value for s in at.sidebar.success] == ["API en ligne"]
    assert calls[1] > 60  # le deuxième appel laisse le temps du réveil
