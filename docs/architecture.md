# Architecture de TestMate-ai

<p align="center">
  <img src="../assets/architecture.svg" alt="Architecture de TestMate-ai" width="900">
</p>

## Pourquoi séparer l'interface et l'API ?

- **Indépendance** : on peut remplacer Streamlit (par React, une extension VS Code,
  un script CI...) sans toucher au backend.
- **Déploiement** : les deux parties peuvent tourner sur des machines différentes.
  Il suffit de changer `API_URL`.
- **Sécurité** : la clé Groq et Docker restent côté API. L'interface n'en a pas besoin.
- **Tests** : chaque partie se teste seule (`tests/test_api.py`,
  `tests/test_api_client.py`, `tests/test_app.py`).

## Le client HTTP (`api_client.py`)

C'est le seul point de contact entre l'interface et l'API. Il :

- lit l'adresse de l'API dans `API_URL` ;
- fixe un délai maximum par route (120 s pour `/generate`, car le LLM peut être lent) ;
- transforme chaque problème (API éteinte, délai dépassé, erreur 422 ou 502)
  en une `ApiError` avec un message en français, que l'interface affiche tel quel.
