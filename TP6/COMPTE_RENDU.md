# Compte rendu · TP6 : conteneuriser MaintAI (Docker, Docker Compose)

**Groupe :** Groupe 1· **Membres :** ilyass edhoum · **Date :** 09/12/2026

---

## 1. Mise en place (dans `TP/TP6`)

Sortie de `docker run hello-world` (première ligne) et de `docker version` (lignes Client et Server) :

```
Hello from Docker!
Client:
 Version:           29.9.2
 API version:       1.56
 OS/Arch:           darwin/arm64
Server: Docker Desktop 4.97.0 (244584)
 Engine:
  Version:           29.9.2
  API version:       1.56
  OS/Arch:           linux/arm64
```

Dernière ligne de `python -m pytest` après la mise en place :

```
38 passed, 4 warnings in 6.80s
```

## 2. Image et conteneur (pendant le premier build)

1. Quelle différence entre une image et un conteneur ?
   Une image est un modèle immuable contenant le système de fichiers et les métadonnées nécessaires au démarrage. Un conteneur est une instance en cours d'exécution créée à partir de cette image.
2. Pourquoi `COPY requirements-docker.txt` est-il placé avant `COPY maintai` ?
   Docker met en cache les couches. Les dépendances ne changent pas à chaque modification du code, donc leur installation reste une couche mise en cache si `COPY maintai` intervient ensuite.
3. Pourquoi `requirements-docker.txt` contient-il `scikit-learn==1.8.0` et pas `scikit-learn>=1.5` ?
   Une version exacte reproduit l'environnement ayant produit le modèle et évite qu'une mise à jour de scikit-learn modifie la sérialisation ou les prédictions.
4. Pourquoi ni `mlflow`, ni `dvc`, ni `pytest` dans l'image ?
   Ce sont des outils d'entraînement, de suivi ou de test. L'image de production ne doit contenir que le code de service et les bibliothèques nécessaires à l'exécution.

## 3. Sprint 1 : le Dockerfile

Votre `Dockerfile` :

```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements-docker.txt .
RUN pip install --no-cache-dir -r requirements-docker.txt

COPY maintai ./maintai
COPY ui ./ui

ENV MAINTAI_MODELS_DIR=/app/models
ENV MAINTAI_DATA_PATH=/app/data/sensors.csv

EXPOSE 8000

CMD ["uvicorn", "maintai.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

| Build | Durée | Taille de l'image (`docker images`) |
|---|---|---|
| premier build | 39,20 s | 1,16 GB (contenu 253 MB) |
| après Docker Compose | 1,1 s | 1,16 GB |

Que signifie `CACHED` dans le journal du second build ?

`CACHED` indique que Docker a réutilisé une couche identique à celle déjà créée. Les dépendances et le code dont les entrées n'ont pas changé ne sont pas reconstruits.

## 4. Sprint 1 : lancer un conteneur

Votre commande `docker run` :

```
docker run -d --name test -p 8002:8000 --env-file .env -v "$(pwd)/models:/app/models:ro" maintai:0.4.0
```

| Essai | Réponse |
|---|---|
| `GET /health` | `{"status":"ok","model_loaded":true}` |
| `POST /v1/predict` sans clé | HTTP 401, `Clé API absente ou invalide` |
| `POST /v1/predict` avec la clé | HTTP 200, avec `failure_probability` et `alert` |

Exemple obtenu avec la clé :

```json
{"failure_probability":0.9475,"alert":true,"threshold":0.3,"model_version":"2026-12-09T15:31:10Z"}
```

**Piège 1.** Sans l'option `-v ...models...`, que répondent `/health` et `/v1/predict` ? Pourquoi ?

Le conteneur ne reçoit pas `/app/models/model.joblib`. Lors du démarrage, le modèle ne peut donc pas être chargé. `/health` doit indiquer `model_loaded:false` ou un service peut rester actif selon la gestion de l'erreur, tandis que `/v1/predict` ne peut pas produire une prédiction valide. Le volume monte le modèle depuis l'hôte et le rend disponible au chemin attendu.

**Piège 2.** Avec `--host 127.0.0.1`, que disent `docker logs test` et `http://localhost:8002/health` ? Pourquoi ?

Le conteneur écoute alors uniquement sur l'interface locale du conteneur. `127.0.0.1` n'est pas accessible depuis l'hôte Docker ni depuis les autres conteneurs. L'URL publiée par Docker ne peut pas atteindre le port. Pour être joignable, le serveur doit écouter sur `0.0.0.0` dans le conteneur, tandis que `-p 8002:8000` effectue la traduction vers l'hôte.

## 5. Sprint 2 : Docker Compose

Votre `compose.yaml` :

```yaml
services:
  api:
    build: .
    image: maintai:0.4.0
    env_file: .env
    ports:
      - "8000:8000"
    volumes:
      - ./models:/app/models:ro

  ui:
    image: maintai:0.4.0
    command:
      ["python", "-m", "streamlit", "run", "ui/app.py",
       "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
    environment:
      MAINTAI_API_URL: http://api:8000
    ports:
      - "8501:8501"
    volumes:
      - ./data:/app/data:ro
    depends_on:
      - api
```

Sortie de `docker compose ps` :

```
NAME            IMAGE           SERVICE   STATUS                  PORTS
tp6copy-api-1   maintai:0.4.0   api       Up Less than a second   0.0.0.0:8000->8000/tcp
tp6copy-ui-1   maintai:0.4.0   ui        Up Less than a second   0.0.0.0:8501->8501/tcp
```

Quelle URL affiche la barre latérale de l'interface ? D'où vient-elle ?

La barre latérale affiche `http://api:8000`. Cette URL vient de `MAINTAI_API_URL` dans `environment` du service `ui`. Compose crée un réseau interne dans lequel `api` est le nom DNS du conteneur API.

Résultat des deux commandes `docker compose exec ui ...` (avec `api` puis avec `localhost`). Pourquoi la seconde échoue-t-elle ?

```
Depuis ui vers api :
{"status":"ok","model_loaded":true}

Depuis ui vers localhost :
ConnectionRefusedError: [Errno 111] Connection refused
```

Dans le premier test, `api` est le nom du service résolu par le réseau Docker Compose. Dans le second, `localhost` désigne le conteneur `ui` lui-même, qui n'exécute pas l'API sur son port 8000.

Dernière ligne de `python -m pytest` à la fin du sprint 2 :

```
38 passed, 4 warnings in 6.80s
```

## 6. Décision : l'ADR 005

Nous livrons MaintAI dans une image Docker isolée, fondée sur `python:3.11-slim`, pour reproduire les bibliothèques et le service sur tous les environnements. Les données, le modèle entraîné et la clé API restent injectés au lancement par des volumes ou des variables d'environnement, afin de ne pas les intégrer ni les diffuser dans l'image.

## 7. Questions de compréhension

1. Qu'est-ce qui entre dans l'image, et qu'est-ce qui arrive au lancement ? Donnez le moyen pour chaque élément.
   L'image contient le code `maintai`, l'interface `ui`, Python 3.11 et les dépendances Docker épinglées. Au lancement arrivent le modèle via le volume `./models:/app/models:ro`, les données via le volume `./data:/app/data:ro`, et la clé ainsi que la configuration via `.env` et `env_file`.
2. Pourquoi la clé API n'est-elle jamais dans l'image ?
   Une image peut être copiée ou publiée. Intégrer une clé exposerait le secret à toute personne ayant accès à l'image. Elle doit être fournie au démarrage et adaptée à chaque environnement.
3. Livrer un modèle (TP4, TP5) : qu'est-ce que Docker ajoute à la liste ?
   Docker ajoute l'isolation de l'exécution, une version précise de Python et des bibliothèques, ainsi que des mécanismes reproductibles de configuration et de réseau. Il faut néanmoins livrer séparément le fichier du modèle entraîné et ses métadonnées.

## 8. Le rendu Git

- Lien du dépôt GitHub : https://github.com/Mohamed-Saifeddine/Models_AI
- Lien de la pull request : À compléter après sa création
- Le tag `tp6` existe sur GitHub : non (les tags distants actuellement trouvés sont `tp2` et aucun tag `tp6`)
- `git status` avant le commit : impossible à vérifier depuis ce dossier, car aucun dépôt `.git` local n'est présent directement dans `TP6 copy`
- `.dockerignore` exclut notamment `.env`, `models/`, `data/`, `mlruns/`, `mlflow.db`, `.venv/` et `tests/`.

## 9. Ce qui reste flou

- Ajouter le lien exact de la pull request après sa création.
- Créer et pousser le tag `tp6` si l'enseignant demande sa présence sur GitHub.
- Ajouter la taille exacte du conteneur Docker après une modification volontaire de `maintai/predict.py`, si cette démonstration est exigée par l'enseignant.
