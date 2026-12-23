# API REST de TestMate-ai

L'API rend TestMate-ai utilisable par n'importe quel programme via HTTP,
pas seulement par l'interface Streamlit.

## Les fichiers

| Fichier | Rôle |
|---|---|
| `api/main.py` | Crée l'application FastAPI et définit les 4 routes. Chaque route appelle le code existant de `src/`. |
| `api/settings.py` | Lit les réglages dans l'environnement : jeton, sandbox, taille maximum. |
| `api/schemas.py` | Décrit la forme des données reçues et renvoyées (modèles Pydantic). Une requête mal formée est refusée automatiquement avec une erreur 422. |
| `tests/test_api.py` | Teste chaque route avec `TestClient`, en remplaçant le LLM et Docker par des faux. |

## Les routes

| Méthode | Route | Reçoit | Renvoie |
|---|---|---|---|
| GET | `/health` | rien | `status`, `version`, et `sandbox_enabled` : l'exécution est-elle disponible ? |
| POST | `/analyze` | `{"source": "..."}` | fonctions, classes, imports (AST, sans LLM) |
| POST | `/generate` | `{"source": "..."}` | les tests pytest générés par le LLM |
| POST | `/run` | `{"source": "...", "tests": "...", "timeout": 30}` | stdout, stderr, success (sandbox Docker) |

Codes d'erreur : **422** si le code Python est invalide ou si un champ manque,
**429** si le quota de Groq est atteint, **502** si le LLM échoue autrement
(clé API manquante, réseau).

Trois autres codes n'apparaissent que si on active les réglages de la version en
ligne (voir [deploiement.md](deploiement.md)) : **401** sans le bon jeton, **413** si
le fichier est trop long, **503** sur `/run` quand le sandbox est désactivé.

Si `API_TOKEN` est réglé, chaque requête (sauf `/health`) doit contenir l'en-tête
`Authorization: Bearer <jeton>`. Dans `/docs`, clique sur **Authorize** pour le saisir.

## Lancer l'API

```bash
pip install -r requirements.txt
uvicorn api.main:app --reload
```

`--reload` relance le serveur à chaque modification du code.
L'API tourne alors sur http://127.0.0.1:8000.

## Tester à la main

Ouvre **http://127.0.0.1:8000/docs** : c'est la page Swagger générée
automatiquement. Clique sur une route, puis **Try it out**, remplis le JSON et
clique **Execute**.

En ligne de commande :

```bash
curl http://127.0.0.1:8000/health

curl -X POST http://127.0.0.1:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{"source": "def add(a, b):\n    return a + b\n"}'
```

## Lancer les tests automatiques

```bash
pytest
```

Les tests de l'API n'ont besoin ni de clé Groq ni de Docker.
