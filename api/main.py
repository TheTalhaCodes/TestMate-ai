"""API REST de TestMate-ai.

Elle expose le code de src/ via HTTP, pour qu'un autre programme
(Streamlit, un script, Postman, un autre service...) puisse l'utiliser.

Lancer l'API :
    uvicorn api.main:app --reload

Puis ouvrir http://127.0.0.1:8000/docs pour la documentation interactive.
"""
import secrets

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from api import settings

from api.schemas import (
    AnalyzeResponse,
    GenerateResponse,
    HealthResponse,
    RunRequest,
    RunResponse,
    SourceRequest,
)
from src.analyzer import analyze_code
from src.generator import generate_tests
from src.llm import LLMQuotaError
from src.sandbox import run_in_sandbox

VERSION = "0.2.0"

app = FastAPI(
    title="TestMate-ai API",
    description="Analyse du code Python, génération de tests pytest par LLM "
    "et exécution dans un sandbox Docker.",
    version=VERSION,
)


# Lit l'en-tête « Authorization: Bearer <jeton> » et ajoute le bouton
# « Authorize » dans /docs. auto_error=False : on renvoie nous-mêmes l'erreur 401.
_bearer = HTTPBearer(auto_error=False)


def check_token(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> None:
    """Refuse la requête si API_TOKEN est réglé et que le jeton est faux ou absent."""
    expected = settings.api_token()
    if not expected:
        return
    received = credentials.credentials if credentials else ""
    # compare_digest met toujours le même temps à répondre : on ne peut donc pas
    # deviner le jeton lettre par lettre en chronométrant l'API.
    if not secrets.compare_digest(received.encode(), expected.encode()):
        raise HTTPException(
            status_code=401,
            detail="Jeton d'accès manquant ou incorrect.",
            headers={"WWW-Authenticate": "Bearer"},
        )


def _syntax_error(err: SyntaxError) -> HTTPException:
    """Transforme une erreur de syntaxe Python en réponse HTTP 422 lisible."""
    return HTTPException(
        status_code=422,
        detail=f"Code Python invalide (ligne {err.lineno}) : {err.msg}",
    )


@app.get("/health", response_model=HealthResponse, tags=["Système"])
def health() -> dict:
    """Vérifie que l'API répond."""
    return {
        "status": "ok",
        "version": VERSION,
        "sandbox_enabled": settings.sandbox_enabled(),
    }


@app.post("/analyze", response_model=AnalyzeResponse, tags=["Tests"],
          dependencies=[Depends(check_token)])
def analyze(req: SourceRequest) -> dict:
    """Analyse le code (AST) et renvoie ses fonctions, classes et imports.

    N'appelle pas le LLM : c'est rapide et gratuit.
    """
    try:
        return analyze_code(req.source)
    except SyntaxError as err:
        raise _syntax_error(err)


@app.post("/generate", response_model=GenerateResponse, tags=["Tests"],
          dependencies=[Depends(check_token)])
def generate(req: SourceRequest) -> dict:
    """Génère des tests pytest pour le code, grâce au LLM configuré dans .env."""
    limit = settings.max_source_chars()
    if limit and len(req.source) > limit:
        raise HTTPException(
            status_code=413,
            detail=f"Fichier trop long : {len(req.source)} caractères, maximum {limit}.",
        )
    try:
        return generate_tests(req.source)
    except SyntaxError as err:
        raise _syntax_error(err)
    except LLMQuotaError as err:
        raise HTTPException(status_code=429, detail=str(err))
    except Exception as err:  # clé API manquante, LLM injoignable, quota...
        raise HTTPException(status_code=502, detail=f"Erreur du LLM : {err}")


@app.post("/run", response_model=RunResponse, tags=["Tests"],
          dependencies=[Depends(check_token)])
def run(req: RunRequest) -> dict:
    """Exécute les tests contre le code dans un conteneur Docker isolé.

    Le champ `success` dit si les tests passent, et `stderr` explique le
    problème si Docker n'est pas disponible. Renvoie 503 si l'exécution est
    désactivée sur ce serveur (SANDBOX_ENABLED=false).
    """
    if not settings.sandbox_enabled():
        raise HTTPException(
            status_code=503,
            detail="L'exécution des tests est désactivée sur ce serveur.",
        )
    return run_in_sandbox(req.source, req.tests, timeout=req.timeout)
