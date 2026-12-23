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
(par défaut http://127.0.0.1:8000). Si l'API est protégée, son jeton se règle
avec API_TOKEN.
"""
from __future__ import annotations

import os
import time
from typing import Any

import httpx

DEFAULT_API_URL = "http://127.0.0.1:8000"

# Délais maximum d'attente (en secondes).
# Le LLM peut mettre du temps à répondre, donc /generate a droit à plus.
TIMEOUT_DEFAULT = 10.0
TIMEOUT_GENERATE = 120.0
RUN_MARGIN = 15.0  # temps en plus du timeout pytest, pour lancer Docker
# Un hébergeur gratuit endort l'API quand personne ne l'utilise. Render annonce
# environ une minute de réveil ; on garde de la marge.
TIMEOUT_WAKE_UP = 120.0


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

    def health(self, timeout: float = 3.0) -> dict[str, Any]:
        """GET /health : l'API est-elle en vie ?"""
        return self._request("GET", "/health", timeout=timeout)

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

    @property
    def is_local(self) -> bool:
        """True si l'API tourne sur cette machine, False si elle est hébergée."""
        return httpx.URL(self.base_url).host in ("127.0.0.1", "localhost")

    def wait_until_up(self, max_wait: float = TIMEOUT_WAKE_UP, pause: float = 2.0) -> bool:
        """Attend que l'API se réveille. True dès qu'elle répond, False sinon."""
        deadline = time.monotonic() + max_wait
        while (remaining := deadline - time.monotonic()) > 0:
            try:
                self.health(timeout=remaining)
                return True
            except ApiError:
                time.sleep(pause)
        return False

    # --- La mécanique commune ---------------------------------------------

    def _request(self, method: str, path: str, timeout: float = TIMEOUT_DEFAULT,
                 **kwargs: Any) -> dict[str, Any]:
        """Envoie la requête et transforme chaque problème en ApiError claire."""
        token = os.getenv("API_TOKEN", "").strip()
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        try:
            response = self._http.request(
                method, path, timeout=timeout, headers=headers, **kwargs
            )
        except httpx.ConnectError:
            hint = (
                "Est-elle lancée ? Dans un autre terminal : uvicorn api.main:app --reload"
                if self.is_local
                else "Réessaie dans une minute."
            )
            raise ApiError(f"Impossible de joindre l'API à {self.base_url}. {hint}") from None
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
