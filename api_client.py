"""Client HTTP de l'API TestMate-ai.

C'est le seul fichier que l'interface Streamlit utilise pour parler au
"cerveau" de l'application. Streamlit n'importe plus rien de src/ : il envoie
des requêtes HTTP à l'API, exactement comme le ferait un autre programme
(script, application mobile, autre service...).

Avantages de ce découpage (« frontend » / « backend ») :
- on peut déployer l'interface et l'API sur deux machines différentes ;
- on peut remplacer Streamlit par autre chose sans toucher au backend ;
- chaque partie se teste séparément.

L'adresse de l'API se règle avec la variable d'environnement API_URL
(par défaut http://127.0.0.1:8000).
"""
from __future__ import annotations

import os
from typing import Any

import httpx

DEFAULT_API_URL = "http://127.0.0.1:8000"

# Délais maximum d'attente (en secondes).
# Le LLM peut mettre du temps à répondre, donc /generate a droit à plus.
TIMEOUT_DEFAULT = 10.0
TIMEOUT_GENERATE = 120.0
RUN_MARGIN = 15.0  # temps en plus du timeout pytest, pour lancer Docker


class ApiError(Exception):
    """Erreur lisible renvoyée à l'interface quand l'API ne répond pas bien."""


def get_api_url() -> str:
    """Lit l'adresse de l'API dans l'environnement, sans « / » final."""
    return os.getenv("API_URL", DEFAULT_API_URL).rstrip("/")


class ApiClient:
    """Petit client pour les 4 routes de l'API.

    Args:
        base_url: adresse de l'API. Si absente, on lit API_URL.
        http: un httpx.Client déjà prêt. Utile dans les tests pour brancher
            le client directement sur l'application FastAPI (TestClient)
            ou sur un faux serveur, sans réseau.
    """

    def __init__(self, base_url: str | None = None, http: httpx.Client | None = None):
        self.base_url = (base_url or get_api_url()).rstrip("/")
        self._http = http or httpx.Client(base_url=self.base_url)

    # --- Les routes -------------------------------------------------------

    def health(self) -> dict[str, Any]:
        """GET /health : l'API est-elle en vie ?"""
        return self._request("GET", "/health", timeout=3.0)

    def analyze(self, source: str) -> dict[str, Any]:
        """POST /analyze : structure du code (fonctions, classes, imports)."""
        return self._request("POST", "/analyze", json={"source": source})

    def generate(self, source: str) -> dict[str, Any]:
        """POST /generate : tests pytest générés par le LLM."""
        return self._request(
            "POST", "/generate", json={"source": source}, timeout=TIMEOUT_GENERATE
        )

    def run(self, source: str, tests: str, timeout: int = 30) -> dict[str, Any]:
        """POST /run : exécute les tests dans le sandbox Docker."""
        return self._request(
            "POST",
            "/run",
            json={"source": source, "tests": tests, "timeout": timeout},
            timeout=timeout + RUN_MARGIN,
        )

    def is_up(self) -> bool:
        """True si l'API répond, False sinon (ne lève jamais d'erreur)."""
        try:
            self.health()
            return True
        except ApiError:
            return False

    # --- La mécanique commune ---------------------------------------------

    def _request(self, method: str, path: str, timeout: float = TIMEOUT_DEFAULT,
                 **kwargs: Any) -> dict[str, Any]:
        """Envoie la requête et transforme chaque problème en ApiError claire."""
        try:
            response = self._http.request(method, path, timeout=timeout, **kwargs)
        except httpx.ConnectError:
            raise ApiError(
                f"Impossible de joindre l'API à {self.base_url}. "
                "Est-elle lancée ? Dans un autre terminal : "
                "uvicorn api.main:app --reload"
            ) from None
        except httpx.TimeoutException:
            raise ApiError(
                f"L'API n'a pas répondu à temps ({timeout:.0f} s) sur {path}."
            ) from None
        except httpx.HTTPError as err:
            raise ApiError(f"Erreur réseau en appelant {path} : {err}") from None

        if response.is_error:
            raise ApiError(_error_message(response))
        return response.json()


def _error_message(response: httpx.Response) -> str:
    """Construit un message lisible à partir d'une réponse d'erreur de l'API.

    FastAPI renvoie {"detail": "..."} pour nos erreurs, et
    {"detail": [{"loc": [...], "msg": "..."}, ...]} quand Pydantic refuse la requête.
    """
    try:
        detail = response.json().get("detail")
    except ValueError:  # pas du JSON (ex. page d'erreur d'un proxy)
        detail = response.text or response.reason_phrase

    if isinstance(detail, list):
        detail = " ; ".join(
            f"{'.'.join(str(p) for p in item.get('loc', [])[1:])} : {item.get('msg')}"
            for item in detail
        )
    return f"Erreur {response.status_code} de l'API : {detail}"
