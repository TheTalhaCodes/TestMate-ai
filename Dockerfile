# Une seule recette pour les deux services : même base Python, mêmes dépendances.
# Chaque service choisit ensuite son étape (« target ») dans docker-compose.yml.

# --- Base commune ---------------------------------------------------------
FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# requirements.txt est copié avant le code : tant qu'il ne change pas, Docker
# réutilise les dépendances déjà installées et le build prend quelques secondes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# --- API FastAPI ----------------------------------------------------------
FROM base AS api

# L'API lance le sandbox avec la commande « docker ». On ne prend que le client :
# le moteur Docker reste celui de la machine hôte (voir docs/docker.md).
COPY --from=docker:29-cli /usr/local/bin/docker /usr/local/bin/docker

COPY api/ api/
COPY src/ src/

EXPOSE 8000
# 0.0.0.0 : sinon l'API n'écouterait que l'intérieur de son propre conteneur.
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]

# --- Interface Streamlit --------------------------------------------------
FROM base AS ui

COPY app.py api_client.py ./

# L'interface n'a besoin d'aucun privilège.
RUN useradd --create-home appuser
USER appuser

EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true", "--browser.gatherUsageStats=false"]
