# Mettre TestMate-ai en ligne gratuitement

| Partie | Hébergeur | Offre gratuite (vérifiée en décembre 2026) |
|---|---|---|
| API FastAPI | [Vercel](https://vercel.com/docs/plans/hobby), offre Hobby | 1 million d'appels et 4 h de calcul par mois, usage personnel et non commercial |
| Interface Streamlit | [Streamlit Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud) | gratuit, s'endort après 12 h sans visite |
| LLM | [Groq](https://console.groq.com/docs/rate-limits) | 100 requêtes par jour et 8 000 tokens par minute pour `gpt-oss-120b` |

L'API peut aussi tourner sur Render : voir [la dernière partie](#variante--lapi-sur-render).
L'interface ne va pas sur Vercel, car Streamlit garde une connexion ouverte que Vercel
coupe au bout de quelques minutes.

Hugging Face Spaces n'est pas retenu : depuis juillet 2026, des utilisateurs signalent
que les Spaces Docker y demandent un compte payant.

## Avant de commencer

- Le code de l'étape 4 est sur la branche `main` de GitHub, et la CI est verte.
- Ta clé Groq est prête ([console.groq.com/keys](https://console.groq.com/keys)).
- Ne mets jamais cette clé dans un fichier envoyé sur GitHub. Tu la saisiras
  uniquement chez l'hébergeur de l'API.

## 1. L'API sur Vercel

1. Invente le jeton qui protégera l'API, et garde-le de côté pour l'étape 2 :

   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```

2. Ouvre [vercel.com/new](https://vercel.com/new), connecte-toi avec GitHub et choisis
   l'offre **Hobby**. Importe le dépôt TestMate-ai. S'il n'apparaît pas, clique sur
   **Adjust GitHub App Permissions** et autorise ce dépôt.
3. Ne change ni le framework (FastAPI) ni le dossier racine. Ajoute ces variables
   d'environnement **avant** de déployer :

   | Nom | Valeur |
   |---|---|
   | `GROQ_API_KEY` | ta clé Groq |
   | `API_TOKEN` | le jeton créé au point 1 |
   | `SANDBOX_ENABLED` | `false` |
   | `MAX_SOURCE_CHARS` | `8000` |

4. Clique sur **Deploy** et attends la fin du build.
5. Sur la page du projet, copie l'adresse affichée sous **Domains**, par exemple
   `https://testmate-ai.vercel.app`. Ne prends pas l'adresse longue propre à un
   déploiement : Vercel peut y demander une connexion.
6. Ouvre cette adresse avec `/health` à la fin. Tu dois lire `"status":"ok"` et
   `"sandbox_enabled":false`. L'adresse seule affiche « Not Found » : c'est normal,
   l'API n'a pas de page d'accueil.

Si tu modifies une variable plus tard, il faut redéployer (**Redeploy**).

Deux fichiers règlent ce déploiement : `pyproject.toml` indique où est l'API et ses
dépendances, et `vercel.json` fixe la durée maximum à 120 s et exclut les fichiers inutiles.

## 2. L'interface sur Streamlit Community Cloud

1. Ouvre [share.streamlit.io](https://share.streamlit.io) et connecte-toi avec GitHub.
   Pour un dépôt privé, autorise l'accès aux dépôts privés.
2. Clique sur **Create app**, puis **Yup, I have an app**.
3. Choisis le dépôt, la branche `main` et le fichier `app.py`.
4. Dans **Advanced settings**, choisis Python **3.11** et colle dans **Secrets** :

   ```toml
   API_URL = "https://testmate-ai.vercel.app"
   API_TOKEN = "le même jeton que sur Vercel"
   ```

5. Clique sur **Save**, puis déploie.
6. Si le dépôt est privé, l'application l'est aussi. Pour la montrer à un recruteur,
   clique sur **Share**, puis **Make this app public**. Le code reste privé.

## 3. Vérifier

Dépose `examples/simple_math.py` et génère les tests. Après une période sans visite,
l'interface peut afficher « L'API se réveille » : c'est normal.

## Ce qui change par rapport à la version locale

Les trois protections sont des variables d'environnement. En local, elles sont
inactives et rien ne change.

| Variable | En ligne | Pourquoi |
|---|---|---|
| `SANDBOX_ENABLED` | `false` | Ces hébergeurs ne donnent pas accès à Docker, et exécuter le code d'inconnus sans sandbox serait dangereux. L'interface explique comment lancer les tests chez soi. |
| `API_TOKEN` | aléatoire | L'adresse de l'API est publique. Sans jeton, n'importe quel programme pourrait consommer ton quota Groq. |
| `MAX_SOURCE_CHARS` | `8000` | Un fichier plus long risque de dépasser les 8 000 tokens par minute de Groq. |

Le jeton protège l'API, pas l'interface : une fois publique, tout visiteur peut
l'utiliser. Au pire, le quota Groq du jour est épuisé et l'interface l'explique.

## En cas de problème

| Message | Solution |
|---|---|
| « API injoignable » | Vérifie `API_URL` dans les Secrets de Streamlit et les **Logs** de l'hébergeur de l'API. |
| « Erreur 401 » | `API_TOKEN` n'est pas le même des deux côtés. Corrige, puis redémarre l'application (**Reboot**). |
| « GROQ_API_KEY manquante » | Ajoute la clé dans les **Environment Variables** de Vercel, puis redéploie. |
| « Groq a répondu avec une erreur 401 » | La clé Groq est fausse ou supprimée. |
| « Quota gratuit de Groq atteint » | Attends une minute, ou le lendemain. |

Ensuite, chaque push sur `main` met à jour l'interface et l'API. Vercel n'attend pas la
CI : vérifie avec `pytest` avant de pousser.

## Variante : l'API sur Render

À la place de l'étape 1, si Vercel ne convient pas.
L'[offre gratuite](https://render.com/docs/free) donne 750 h par mois et 512 Mo de RAM, mais
l'API s'endort après 15 minutes sans visite et met environ une minute à se réveiller.

1. Ouvre [dashboard.render.com](https://dashboard.render.com) et connecte-toi avec GitHub.
2. Clique sur **New > Blueprint**, puis sur **Connect** à côté du dépôt TestMate-ai.
   Render lit `render.yaml`, qui contient déjà tous les réglages.
3. Donne un nom, garde la branche `main`, et colle ta clé quand Render demande
   `GROQ_API_KEY`.
4. Clique sur **Deploy Blueprint** et attends la fin du build.
5. Ouvre le service `testmate-api`. Son adresse est affichée en haut, par exemple
   `https://testmate-api-xxxx.onrender.com`. Ajoute `/health` à la fin : tu dois lire
   `"status":"ok"` et `"sandbox_enabled":false`.
6. Dans l'onglet **Environment**, copie la valeur de `API_TOKEN`. Render l'a inventée,
   et l'interface en a besoin dans ses Secrets.

**Si Render demande une carte bancaire**, n'en donne pas. Passe par
**New > Web Service**, choisis le dépôt et remplis à la main :

| Champ | Valeur |
|---|---|
| Language | Python 3 |
| Branch | `main` |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `uvicorn api.main:app --host 0.0.0.0 --port $PORT` |
| Plan | Free |
| Health check path (dans Advanced) | `/health` |

Ajoute aussi les variables d'environnement de `render.yaml`. Pour `API_TOKEN`, invente
un long mot de passe, par exemple avec
`python -c "import secrets; print(secrets.token_urlsafe(32))"`.

`render.yaml` redéploie l'API à chaque push, une fois la CI verte.
