# TP6 · Conteneuriser MaintAI avec Docker

**Marwa Khabarate · Groupe G1 · 9 décembre 2026**

Développement et déploiement d’applications intelligentes · Séance 8

## 1. Mise en place

```text
> docker run --rm hello-world
Hello from Docker!

> docker version
Client: 29.6.2 (windows/amd64)
Server: Docker Desktop 4.83.0, moteur 29.6.2 (linux/amd64)

> python -m pytest
6 failed, 32 passed, 4 warnings in 255.98s (0:04:15)
```

Les cinq échecs Docker du starter étaient attendus. Un sixième test a dépassé son délai de 30 s lors du clic Streamlit sur ce poste. Le délai de cette action de test a été porté à 90 s pour les exécutions suivantes, avec les mêmes assertions.

L’environnement local utilise Python 3.13.12. Le générateur a produit 5 000 relevés synthétiques. L’entraînement a sauvegardé le modèle, ses métadonnées et ses métriques dans `models/`. Le modèle utilise scikit-learn 1.8.0, également installé dans l’image.

## 2. Image et conteneur

1. **Image et conteneur.** Une image est un ensemble de couches en lecture seule qui fournit le système de fichiers de départ et la configuration d’exécution. Un conteneur est une instance de cette image avec ses processus, son réseau et sa couche d’écriture. Plusieurs conteneurs peuvent démarrer depuis la même image.
2. **Ordre des copies.** Le manifeste des dépendances est copié seul avant leur installation. Si je modifie seulement le code, Docker peut réutiliser la couche de l’installation.
3. **Version de scikit-learn.** Le modèle sérialisé a été produit avec la version 1.8.0. La fixer réduit le risque d’incompatibilité au chargement et rend les déploiements reproductibles. Une contrainte `>=1.5` autoriserait des versions différentes de celle inscrite dans `model_info.json`.
4. **Dépendances de production.** MLflow suit les entraînements, DVC versionne les données et pytest exécute les tests. L’API et Streamlit utilisent les artefacts produits en amont. Retirer ces outils de l’image réduit sa taille et le nombre de dépendances installées au déploiement.

## 3. Sprint 1 · Construction de l’image

```dockerfile
FROM python:3.11-slim
WORKDIR /app

COPY requirements-docker.txt .
RUN pip install --no-cache-dir -r requirements-docker.txt

COPY maintai ./maintai
COPY ui ./ui

ENV MAINTAI_MODELS_DIR=/app/models \
    MAINTAI_DATA_PATH=/app/data/sensors.csv

EXPOSE 8000
CMD ["uvicorn", "maintai.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

| Build | Durée mesurée | Espace disque affiché par Docker |
|---|---:|---:|
| Premier build | 721,92 s | 1,13 Go |
| Après modification d’un commentaire dans `maintai/predict.py` | 28,11 s | 1,13 Go |

Docker indique aussi 260 Mo pour la taille du contenu de l’image dans les deux relevés.

`CACHED` indique que Docker a réutilisé le résultat d’une étape dont les entrées étaient identiques. Au second build, l’installation des dépendances est réutilisée et la copie du code MaintAI est recalculée. Le premier build a été lancé en parallèle de la suite intermédiaire. Le terminal intégré a aussi relancé la construction avant la modification du commentaire, en réutilisant le travail déjà réalisé. Après le sprint 1, la suite intermédiaire affiche `2 failed, 36 passed, 4 warnings in 330.52s (0:05:30)`.

## 4. Sprint 1 · API dans un conteneur

Commande exécutée depuis `TP/TP6` dans PowerShell.

```powershell
$montage = "type=bind,source=$((Resolve-Path models).Path),target=/app/models,readonly"
docker run -d --name maintai-api -p 8000:8000 --env-file .env --mount $montage maintai:0.4.0
```

| Essai | Réponse observée |
|---|---|
| `GET /health` | HTTP 200 · `{"status":"ok","model_loaded":true}` |
| `POST /v1/predict` sans clé | HTTP 401 · `{"detail":"Clé API absente ou invalide"}` |
| `POST /v1/predict` avec la clé | HTTP 200 · `{"failure_probability":0.9475,"alert":true,"threshold":0.3,"model_version":"2026-12-09T15:15:39Z"}` |

Le relevé utilisé est `releve.json`. J’ai ramené la température d’exemple de 500 °C à 72 °C pour respecter les limites acceptées par l’API et utiliser les mêmes valeurs que le formulaire Streamlit. La documentation interactive `/docs` a renvoyé HTTP 200.

**Piège 1 · Sans montage de `models/`**

`/health` répond HTTP 200 avec `{"status":"ok","model_loaded":false}`. La requête de prédiction avec la clé renvoie HTTP 503 · `{"detail":"Modèle non chargé : lancez python -m maintai.train puis redémarrez l'API"}`. Le processus démarre, mais il ne trouve pas le modèle dans `/app/models`.

**Piège 2 · Écoute sur `127.0.0.1`**

`docker logs tp6-test` confirme que Uvicorn écoute sur `http://127.0.0.1:8000` dans le conteneur. La requête à `http://localhost:8002/health` sur le PC échoue. Le port publié transmet vers l’interface réseau du conteneur, tandis que Uvicorn écoute seulement sur sa boucle locale. L’écoute sur `0.0.0.0` permet d’atteindre l’API par le port publié.

## 5. Sprint 2 · Docker Compose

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
      - python
      - -m
      - streamlit
      - run
      - ui/app.py
      - --server.address=0.0.0.0
      - --server.port=8501
      - --server.headless=true
    environment:
      MAINTAI_API_URL: http://api:8000
    ports:
      - "8501:8501"
    volumes:
      - ./data:/app/data:ro
    depends_on:
      - api
```

```text
> docker compose ps
NAME        IMAGE           COMMAND                  SERVICE   CREATED          STATUS          PORTS
tp6-api-1   maintai:0.4.0   "uvicorn maintai.api…"   api       57 seconds ago   Up 54 seconds   0.0.0.0:8000->8000/tcp, [::]:8000->8000/tcp
tp6-ui-1    maintai:0.4.0   "python -m streamlit…"   ui        56 seconds ago   Up 51 seconds   0.0.0.0:8501->8501/tcp, [::]:8501->8501/tcp
```

La barre latérale de Streamlit affiche `http://api:8000`, fourni par `MAINTAI_API_URL` dans Compose et lu dans `ui/app.py`. Le port publié de Streamlit répond à `http://localhost:8501`. Le formulaire a affiché une probabilité de panne de **95 %** avec le relevé par défaut.

```text
# Depuis le conteneur ui
GET http://api:8000/health
{"status":"ok","model_loaded":true}

GET http://localhost:8000/health
httpx.ConnectError: [Errno 111] Connection refused
```

Compose fournit le nom DNS `api` sur le réseau partagé. Dans le conteneur `ui`, `localhost` désigne le conteneur de l’interface. Depuis le PC, `localhost:8000` désigne le port publié par Docker.

```text
> python -m pytest
38 passed, 4 warnings in 122.82s (0:02:02)
```

`docker compose down` a arrêté et supprimé les conteneurs ainsi que le réseau créé pour le projet. L’image, le modèle et les données montés restent disponibles.

## 6. Décision d’architecture

L’image contient le code et les dépendances d’exécution, et Compose monte le modèle et les données en lecture seule au démarrage. Le fichier `.dockerignore` exclut les artefacts locaux et le secret du contexte de build, et `.env` fournit uniquement la configuration nécessaire au service API. Voir l’[ADR 005](docs/adr/005-image-docker.md).

## 7. Questions de compréhension

1. **Construction et lancement.** `FROM` apporte Linux et Python, `RUN pip install` installe les dépendances et `COPY` ajoute le code. `volumes` fournit le modèle et les données, `env_file` fournit la clé au service API et `environment` fournit l’URL de l’API à Streamlit.
2. **Clé API.** Une valeur fixée pendant le build peut se retrouver dans les métadonnées ou les couches de l’image, que des tiers pourraient récupérer. L’injection au démarrage permet aussi de changer de clé sans reconstruire l’image.
3. **Livraison du modèle.** Le wheel fournit le code Python et le suivi MLflow documente l’entraînement. Docker ajoute un environnement d’exécution reproductible, avec Python, les bibliothèques, les commandes de démarrage et, avec Compose, les services, leur réseau et leurs montages.

## 8. Rendu Git

- Vérification avant commit avec `git status` et `git check-ignore`. `.env`, `models/`, `data/sensors.csv` et `mlflow.db` sont ignorés.
- Tag local `tp6`. La pull request et le tag sur GitHub restent à publier dans le dépôt de cours. Le ZIP fourni ne contient pas de configuration de dépôt distant.

## 9. Point à approfondir

Comment associer au déploiement l’empreinte exacte du modèle monté pour pouvoir retrouver l’association image-modèle et revenir à une version précédente ?

### Ticket de sortie · Séance 8

**Marwa Khabarate · G1**

1. L’image fournit l’environnement de départ. Le conteneur est une instance avec un réseau et des processus.
2. Le modèle est monté à l’exécution pour le remplacer sans reconstruire l’image.
3. `api` est le nom DNS du service FastAPI. `localhost` désigne le conteneur Streamlit depuis ce dernier.
4. Je souhaite approfondir l’identification de la version exacte du modèle lors du déploiement et d’un retour arrière.

### Preuves d’exécution

- [Mise en place](preuves/01-mise-en-place.txt)
- [Sprint 1](preuves/02-sprint-1.txt)
- [Premier build Docker](preuves/02a-premier-build.txt)
- [Sprint 2](preuves/03-sprint-2.txt)
- [Vérification Git](preuves/04-git.txt)
