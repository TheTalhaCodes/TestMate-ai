"""Prépare l'environnement avant chaque test.

Les réglages de ton .env (jeton, sandbox désactivé...) ne doivent pas changer le
résultat des tests : on les retire, et chaque test règle ce dont il a besoin.
"""
import pytest


@pytest.fixture(autouse=True)
def clean_settings(monkeypatch):
    # Une valeur vide, et non une suppression : app.py relit .env, mais
    # load_dotenv ne remplace pas une variable qui existe déjà.
    for name in ("API_TOKEN", "SANDBOX_ENABLED", "MAX_SOURCE_CHARS"):
        monkeypatch.setenv(name, "")
