"""Réglages de l'API, lus dans les variables d'environnement.

En local, on ne règle rien : les valeurs par défaut gardent le comportement
habituel. En ligne, on active les protections chez l'hébergeur (voir docs/deploiement.md).

Ce sont des fonctions et non des constantes : la variable est relue à chaque
requête, ce qui permet aux tests de la changer facilement.
"""
import os


def sandbox_enabled() -> bool:
    """SANDBOX_ENABLED=false désactive /run (l'hébergeur n'a pas de Docker)."""
    return os.getenv("SANDBOX_ENABLED", "true").strip().lower() not in ("false", "0", "no")


def api_token() -> str:
    """API_TOKEN : mot de passe exigé par l'API. Vide = API ouverte (local)."""
    return os.getenv("API_TOKEN", "").strip()


def max_source_chars() -> int:
    """MAX_SOURCE_CHARS : taille maximum du code envoyé au LLM. 0 = sans limite."""
    return int(os.getenv("MAX_SOURCE_CHARS") or 0)
