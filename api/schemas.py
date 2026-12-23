"""Formes des données échangées avec l'API (ce qu'on reçoit et ce qu'on renvoie).

Pydantic vérifie automatiquement chaque requête : si un champ manque ou a le
mauvais type, FastAPI répond tout seul une erreur 422 avec un message clair.
"""
from typing import Any

from pydantic import BaseModel, Field


class SourceRequest(BaseModel):
    """Corps de requête pour /analyze et /generate : le code Python à traiter."""

    source: str = Field(
        ...,
        min_length=1,
        description="Le code Python du module à analyser ou à tester.",
        examples=["def add(a, b):\n    return a + b\n"],
    )


class RunRequest(BaseModel):
    """Corps de requête pour /run : le code, ses tests et un délai maximum."""

    source: str = Field(..., min_length=1, description="Le code Python du module testé.")
    tests: str = Field(..., min_length=1, description="Le code pytest à exécuter.")
    timeout: int = Field(30, ge=1, le=120, description="Délai maximum en secondes.")


class AnalyzeResponse(BaseModel):
    """Structure du code trouvée par l'analyseur AST."""

    functions: list[dict[str, Any]]
    classes: list[dict[str, Any]]
    imports: list[str]


class GenerateResponse(BaseModel):
    """Tests générés par le LLM, avec l'analyse utilisée pour le prompt."""

    tests: str
    analysis: AnalyzeResponse
    raw_length: int


class RunResponse(BaseModel):
    """Résultat de l'exécution des tests dans le sandbox Docker."""

    stdout: str
    stderr: str
    returncode: int
    success: bool


class HealthResponse(BaseModel):
    """Réponse de /health : l'API est en vie."""

    status: str
    version: str
    sandbox_enabled: bool
