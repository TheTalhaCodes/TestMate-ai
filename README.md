<div align="center">

<img src="assets/logo.svg" alt="Logo TestMate-ai" width="120">

# TestMate-ai

**Génère des tests pytest pour un fichier Python avec un LLM, puis les exécute dans un conteneur Docker isolé.**

[![CI](https://github.com/TheTalhaCodes/TestMate-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/TheTalhaCodes/TestMate-ai/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-UI-FF4B4B?logo=streamlit&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-API%20REST-009688?logo=fastapi&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-sandbox-2496ED?logo=docker&logoColor=white)
![pytest](https://img.shields.io/badge/pytest-tests-0A9EDC?logo=pytest&logoColor=white)
![Groq](https://img.shields.io/badge/LLM-Groq%20%7C%20Ollama-F55036)
![Status](https://img.shields.io/badge/statut-PoC-orange)

[Architecture](#architecture) •
[Fonctionnement](#fonctionnement) •
[Sandbox](#sandbox) •
[Installation](#installation) •
[Utilisation](#utilisation) •
[Limites](#limites)

</div>

---

> [!NOTE]
> Projet en cours (PoC). Ça fonctionne de bout en bout, mais il reste des choses à
> améliorer : voir [Limites](#limites) et [Pistes](#pistes).

## 💡 Pourquoi

Écrire des tests est souvent la partie qu'on repousse. L'idée ici est d'obtenir
rapidement une première suite de tests (cas normaux, cas limites, exceptions)
qu'on relit et corrige ensuite, plutôt que de partir d'une page blanche.

Comme le code généré par un LLM n'est pas fiable par défaut, il n'est **jamais
exécuté sur la machine hôte** : tout tourne dans un conteneur sans réseau.

## ✨ Fonctionnalités

- 📂 Upload d'un fichier `.py` depuis une interface Streamlit
- 🔌 API REST FastAPI (`/analyze`, `/generate`, `/run`) utilisable par n'importe quel programme
- 🔍 Analyse du module avec `ast` : fonctions, classes, méthodes, signatures, docstrings, imports
- 🤖 Génération des tests par LLM (Groq dans le cloud ou Ollama en local)
- 🧹 Nettoyage automatique de la réponse (balises markdown, texte parasite)
- ⬇️ Téléchargement du fichier `test_generated.py`
- 🐳 Exécution des tests dans un conteneur Docker verrouillé
- 📦 Tout se lance avec une seule commande : `docker compose up --build`

<a id="architecture"></a>

## 🏗️ Architecture

<div align="center">
<img src="assets/architecture.svg" alt="Architecture de TestMate-ai : Streamlit appelle l'API FastAPI en HTTP" width="900">
</div>

L'interface Streamlit (frontend) ne contient aucune logique : elle appelle l'API
FastAPI (backend) en HTTP via `api_client.py`. C'est l'API qui parle au LLM et à
Docker. Les deux parties peuvent donc tourner sur des machines différentes.
Détails dans [docs/architecture.md](docs/architecture.md).

<a id="fonctionnement"></a>

## ⚙️ Fonctionnement

```mermaid
flowchart LR
    A[📂 Fichier .py] --> B[🔍 Analyse AST]
    B --> C[📝 Prompt]
    C --> D[🤖 LLM]
    D --> E[🧹 Nettoyage]
    E --> F[🧪 Tests pytest]
    F --> G[🐳 Sandbox Docker]
    G --> H[✅ / ❌ Résultat]
```

1. On dépose un fichier `.py` dans l'interface.
2. `analyzer.py` en extrait la structure avec le module `ast`.
3. Le code et cette structure (en JSON) sont envoyés au LLM avec des consignes
   précises : pytest uniquement, pas de réseau, pas de fichiers, ne pas inventer de fonctions.
4. La réponse est nettoyée puis affichée à côté du code source.
5. On peut télécharger les tests ou les lancer dans le sandbox.

<a id="sandbox"></a>

## 🔒 Le sandbox

Les tests sont exécutés avec `docker run` et les restrictions suivantes :

| Option | Effet |
|---|---|
| `--network none` | 🌐 aucun accès réseau |
| `--memory 512m`, `--cpus 1`, `--pids-limit 128` | 📉 ressources limitées |
| `--read-only` + dossiers en mémoire (`--tmpfs`) | 📄 rien n'est écrit sur le disque |
| `--user nobody`, `--cap-drop ALL`, `no-new-privileges` | 🚫 aucun privilège |
| timeout de 30 s | ⏱️ une boucle infinie ne bloque pas l'application |

Le code et les tests sont envoyés au conteneur par son entrée standard : aucun dossier
de la machine n'est partagé, et tout disparaît avec le conteneur.

<a id="installation"></a>

## 🚀 Installation

### Avec Docker Compose (le plus simple)

**Prérequis :** Docker et une clé API Groq (ou Ollama en local).

```bash
git clone https://github.com/TheTalhaCodes/TestMate-ai.git
cd TestMate-ai
cp .env.example .env             # puis renseigner GROQ_API_KEY
docker compose up --build
```

L'interface est sur http://localhost:8501 et l'API sur http://localhost:8000/docs.
Détails et limites de sécurité dans [docs/docker.md](docs/docker.md).

### Sans Compose (pour développer)

**Prérequis :** Python 3.11+, Docker, et une clé API Groq (ou Ollama en local).

```bash
git clone https://github.com/TheTalhaCodes/TestMate-ai.git
cd TestMate-ai

python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
```

Construire l'image du sandbox (une seule fois) :

```bash
docker build -t pytestsandbox sandbox/
```

Créer le fichier de configuration :

```bash
cp .env.example .env
```

puis renseigner au minimum :

```env
LLM_PROVIDER=groq
GROQ_API_KEY=ta_cle
```

`API_URL` (adresse de l'API pour l'interface) est facultatif : par défaut
`http://127.0.0.1:8000`. Ne le change que si l'API tourne ailleurs.

> [!IMPORTANT]
> Sans l'image `pytestsandbox`, le bouton « Exécuter dans le sandbox » échoue.
> Pense à lancer le `docker build` ci-dessus avant le premier essai.

### En ligne, gratuitement

L'API se déploie sur Vercel (ou Render) et l'interface sur Streamlit Community Cloud. Guide pas à pas : [docs/deploiement.md](docs/deploiement.md).

<a id="utilisation"></a>

## ▶️ Utilisation

Avec Compose, tout est déjà lancé. Sinon, il faut **deux terminaux**, ouverts dans le dossier du projet avec l'environnement activé.

```bash
# Terminal 1 : l'API (backend)
uvicorn api.main:app --reload

# Terminal 2 : l'interface (frontend)
streamlit run app.py
```

La barre latérale de l'interface indique si l'API est joignable.
La documentation interactive de l'API est sur http://127.0.0.1:8000/docs
(voir [docs/api.md](docs/api.md)).

Pour un premier essai, utilise `examples/simple_math.py`.

> [!TIP]
> Ce fichier contient un bug volontaire : `add` renvoie `a - b`. Si les tests
> générés le détectent, tout fonctionne comme prévu.

## 🤖 Fournisseurs LLM

| Provider | Modèle | Remarque |
|---|---|---|
| `groq` | `openai/gpt-oss-120b` | ✅ par défaut, nécessite `GROQ_API_KEY` |
| `ollama` | `qwen3:8b` | ✅ local, Ollama doit tourner sur le port 11434 |
| `gemini` | — | 🚧 prévu, pas encore branché |

## 📁 Structure

```
.
├── app.py              # interface Streamlit (frontend)
├── api_client.py       # client HTTP : seul lien entre l'interface et l'API
├── api/
│   ├── main.py         # API FastAPI : /health /analyze /generate /run
│   ├── settings.py     # réglages : jeton, sandbox, taille maximum
│   └── schemas.py      # formes des requêtes et réponses (Pydantic)
├── src/
│   ├── analyzer.py     # analyse du code avec ast
│   ├── prompts.py      # prompt système et prompt utilisateur
│   ├── llm.py          # appel au provider choisi
│   ├── generator.py    # analyse → prompt → LLM → nettoyage
│   └── sandbox.py      # exécution des tests dans Docker
├── sandbox/Dockerfile  # image python:3.11-slim + pytest
├── Dockerfile          # images de l'API et de l'interface
├── docker-compose.yml  # lance l'API, l'interface et prépare le sandbox
├── vercel.json         # déploiement de l'API sur Vercel
├── pyproject.toml      # point d'entrée et dépendances de l'API pour Vercel
├── render.yaml         # variante : déploiement de l'API sur Render
├── scripts/            # vérification de bout en bout (smoke test)
├── examples/           # fichiers pour tester l'outil
├── docs/               # architecture, API, Docker et CI, déploiement
├── assets/             # logo et schéma d'architecture
└── tests/              # tests du projet lui-même
```

## 🧪 Tests du projet

```bash
pytest
```

À chaque push et pull request sur `main`, la CI GitHub Actions lance ces tests, puis
construit les images, démarre Compose et exécute de vrais tests dans le sandbox.

<a id="limites"></a>

## ⚠️ Limites

- Un seul fichier à la fois, et il doit être importable sans dépendances externes :
  l'image du sandbox ne contient que pytest et coverage, et n'a pas de réseau.
- Les tests générés peuvent être faux. Un test qui échoue peut signaler un bug
  dans le code… ou une erreur du LLM. Il faut relire.
- En ligne, l'exécution des tests est désactivée : elle demande Docker, que les
  hébergeurs gratuits ne fournissent pas. Elle marche en local.
- La couverture de code n'est pas encore mesurée.
- Les variables `SANDBOX_*` du `.env.example` ne sont pas encore lues par le code.

<a id="pistes"></a>

## 🗺️ Pistes

- [ ] Mesurer la couverture avec `coverage` et l'afficher dans l'interface
- [ ] Renvoyer les erreurs au LLM pour qu'il corrige ses propres tests
- [ ] Ajouter Gemini
- [ ] Accepter plusieurs fichiers ou un projet entier

---

<div align="center">

Fait par [TheTalhaCodes](https://github.com/TheTalhaCodes) · ⭐ Une étoile si le projet t'est utile

</div>
