"""Tests de l'interface Streamlit avec AppTest.

AppTest exécute app.py sans navigateur et permet d'inspecter ce qui s'affiche.
Ici on pointe API_URL vers un port où rien n'écoute, pour vérifier que
l'interface explique clairement que l'API est éteinte au lieu de planter.
"""
import pytest
from streamlit.testing.v1 import AppTest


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
