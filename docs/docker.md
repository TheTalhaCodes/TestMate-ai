# Docker Compose et CI

## Démarrer

Docker Desktop doit être lancé, et `.env` doit contenir `GROQ_API_KEY`.

```bash
docker compose up --build
```

- Interface : http://localhost:8501
- API : http://localhost:8000/docs

`Ctrl+C` arrête tout ; `docker compose down` supprime aussi les conteneurs.
Si le port 8000 ou 8501 est déjà pris, arrête d'abord `uvicorn` ou `streamlit`.

## Les trois services

| Service | Rôle |
|---|---|
| `sandbox-image` | Construit l'image `pytestsandbox`, puis s'arrête. Le voir « Exited (0) » est normal. |
| `api` | L'API FastAPI. Démarre quand l'image du sandbox est prête. |
| `ui` | L'interface Streamlit. Démarre quand l'API répond sur `/health`. |

`ui` joint l'API à l'adresse `http://api:8000` : dans Compose, le nom d'un service
sert de nom de machine. Elle ne reçoit ni la clé Groq ni l'accès à Docker.

## Comment l'API lance le sandbox

L'API est dans un conteneur, et elle doit elle-même lancer des conteneurs. Deux
choix rendent cela possible :

1. **Le socket Docker est partagé** (`/var/run/docker.sock`). L'API contient
   seulement la commande `docker` et s'adresse au moteur de ta machine. Le sandbox
   est donc un conteneur voisin de l'API, pas un conteneur dans l'API.
2. **Le code est envoyé par l'entrée standard**, dans une archive tar. L'ancien
   montage `-v dossier:/workspace` ne marcherait pas : Docker chercherait sur ta
   machine un dossier qui n'existe que dans le conteneur de l'API.

Le même code marche aussi sans Compose, avec `uvicorn` lancé à la main.

## Sécurité

Partager le socket donne à l'API le contrôle complet de Docker, donc en pratique
de la machine. C'est acceptable en local, parce que les ports ne sont ouverts que
sur `127.0.0.1`. **Il ne faut pas déployer ce fichier tel quel sur un serveur public** :
pour la mise en ligne, voir [deploiement.md](deploiement.md).

Le code testé, lui, n'a jamais accès au socket : il tourne dans le sandbox, sans
réseau ni privilèges.

## La CI

`.github/workflows/ci.yml` contient deux jobs, lancés à chaque push et pull
request sur `main` :

| Job | Ce qu'il vérifie |
|---|---|
| `test` | Les tests unitaires (`pytest`), avec un LLM et un Docker simulés. |
| `docker` | Construit les images, lance Compose, puis exécute `scripts/smoke_test.py`, qui appelle la vraie API et le vrai sandbox. |

Aucun secret n'est nécessaire sur GitHub : la CI n'appelle pas Groq.
Pour lancer la même vérification chez toi, pendant que Compose tourne :

```bash
python scripts/smoke_test.py
```
