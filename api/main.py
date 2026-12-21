
"""API REST de TestMate-ai.

Elle expose le code de src/ via HTTP, pour qu'un autre programme
(Streamlit, un script, Postman, un autre service...) puisse l'utiliser.

Lancer l'API :
    uvicorn api.main:app --reload

Puis ouvrir http://127.0.0.1:8000/docs pour la documentation interactive.
"""
from fastapi import FastAPI, HTTPException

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
from src.sandbox import run_in_sandbox

VERSION = "0.1.0"

app = FastAPI(
    title="TestMate-ai API",
    description="Analyse du code Python, génération de tests pytest par LLM "
    "et exécution dans un sandbox Docker.",
    version=VERSION,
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
    return {"status": "ok", "version": VERSION}


@app.post("/analyze", response_model=AnalyzeResponse, tags=["Tests"])
def analyze(req: SourceRequest) -> dict:
    """Analyse le code (AST) et renvoie ses fonctions, classes et imports.

    N'appelle pas le LLM : c'est rapide et gratuit.
    """
    try:
        return analyze_code(req.source)
    except SyntaxError as err:
        raise _syntax_error(err)


@app.post("/generate", response_model=GenerateResponse, tags=["Tests"])
def generate(req: SourceRequest) -> dict:
    """Génère des tests pytest pour le code, grâce au LLM configuré dans .env."""
    try:
        return generate_tests(req.source)
    except SyntaxError as err:
        raise _syntax_error(err)
    except Exception as err:  # clé API manquante, LLM injoignable, quota...
        raise HTTPException(status_code=502, detail=f"Erreur du LLM : {err}")


@app.post("/run", response_model=RunResponse, tags=["Tests"])
def run(req: RunRequest) -> dict:
    """Exécute les tests contre le code dans un conteneur Docker isolé.

    Renvoie toujours 200 : le champ `success` dit si les tests passent,
    et `stderr` explique le problème si Docker n'est pas disponible.
    """
    return run_in_sandbox(req.source, req.tests, timeout=req.timeout)
