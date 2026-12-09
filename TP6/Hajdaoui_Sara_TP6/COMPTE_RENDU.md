# Compte rendu · TP6 : conteneuriser MaintAI (Docker, Docker Compose)

**Groupe :** Groupe 1  ·  **Membres :** Mohamed Saifeddine, Sara Hajdaoui, Marwa Khabarate, Ilyass Edhoum  ·  **Date :** 09/12/2026

> Remplissez chaque partie dans ce fichier, puis rendez-le avec la pull request du TP6.
> Collez les sorties du terminal entre les lignes ``` (trois accents graves).

> **Note sur l'environnement.** Le TP a été fait sur macOS (Apple Silicon, Docker Desktop 4.95.0), pas sous Windows :
> `%cd%\models` devient `$(pwd)/models`, `copy` devient `cp`, `.venv\Scripts\activate.bat` devient `source .venv/bin/activate`.
> Sur ce PC, les ports **8000 et 8501 étaient déjà occupés** par d'autres applications. Les essais ont donc publié l'API
> sur **18000** et l'interface sur **18501** (ports côté PC seulement ; dans les conteneurs, toujours 8000 et 8501).
> `compose.yaml` garde `"8000:8000"` et `"8501:8501"` ; pour les essais, un fichier d'override local (hors dépôt) remplaçait
> les ports : `docker compose -f compose.yaml -f ports.yaml ...` avec `ports: !override ["18000:8000"]`.

---

## 1. Mise en place (dans `TP/TP6`)

Sortie de `docker run hello-world` (première ligne) et de `docker version` (lignes Client et Server) :

```
$ docker run hello-world
Hello from Docker!

$ docker version
Client:
 Version:           29.8.2
 API version:       1.56
 OS/Arch:           darwin/arm64
 Context:           desktop-linux
Server: Docker Desktop 4.95.0 (242831)
 Engine:
  Version:          29.8.2
  API version:      1.56 (minimum version 1.40)
  OS/Arch:          linux/arm64
```

Dernière ligne de `python -m pytest` après la mise en place :

```
$ python -m pytest
FAILED tests/test_docker.py::test_dockerfile_installs_libraries_before_copying_the_code
FAILED tests/test_docker.py::test_api_listens_on_all_interfaces - StopIteration
FAILED tests/test_docker.py::test_secrets_data_and_models_stay_out_of_the_image
FAILED tests/test_docker.py::test_compose_mounts_the_model_and_names_the_api
FAILED tests/test_docker.py::test_ui_reads_the_api_url_from_the_environment
=================== 5 failed, 33 passed, 4 warnings in 7.64s ===================
```

(Mise en place : venv Python 3.11.17 créé avec `uv venv -p 3.11 .venv`, `uv pip install -r requirements.txt`, `pip install -e .`,
`python -m maintai.dataset` → 5000 relevés (taux de panne 13.6 %), `python -m maintai.train` → accuracy 0.904, recall 0.75
au seuil 0.3, `cp .env.example .env` puis une clé choisie.)

Après le sprint 1 (Dockerfile et `.dockerignore`), trois des cinq tests passent :

```
=================== 2 failed, 36 passed, 4 warnings in 7.10s ===================
```

## 2. Image et conteneur (pendant le premier build)

1. Quelle différence entre une image et un conteneur ?
   L'image est le résultat figé et nommé de la recette (`maintai:0.4.0`) : un système de fichiers en couches, en lecture
   seule, qu'on peut copier et partager. Le conteneur est une copie de cette image **qui tourne**, isolée (ses processus,
   ses fichiers, son réseau). On peut lancer plusieurs conteneurs à partir d'une même image (`maintai-api`, `test`, puis
   les services `api` et `ui` de Compose) ; supprimer un conteneur ne supprime pas l'image.
2. Pourquoi `COPY requirements-docker.txt` est-il placé avant `COPY maintai` ?
   Chaque instruction crée une couche, et Docker réutilise les couches jusqu'à la première qui change. Le `pip install`
   est lent (25.9 s ici, plusieurs minutes avec une connexion de salle) et change rarement ; le code change souvent.
   En copiant d'abord le fichier des bibliothèques seul, une modification du code n'invalide que les couches `COPY maintai`
   et `COPY ui` : le second build passe de 27.8 s à 0.3 s.
3. Pourquoi `requirements-docker.txt` contient-il `scikit-learn==1.8.0` et pas `scikit-learn>=1.5` ?
   Le modèle `model.joblib` a été écrit par scikit-learn 1.8.0 (`"sklearn_version": "1.8.0"` dans `model_info.json`).
   Un pickle scikit-learn n'est garanti que dans la même version : avec `>=1.5`, l'image prendrait la dernière version au
   moment du build, différente selon le jour du build, et le modèle risquerait de ne plus se charger ou de prédire
   autrement (TP4). Figer toutes les versions rend aussi le build reproductible.
4. Pourquoi ni `mlflow`, ni `dvc`, ni `pytest` dans l'image ?
   L'image sert le modèle (API et interface) : elle n'entraîne pas, ne versionne pas les données et ne lance pas les tests.
   Ces bibliothèques sont lourdes (mlflow tire des dizaines de dépendances) : elles grossiraient l'image, rallongeraient le
   build et ajouteraient du code (donc des failles possibles) sans servir à rien en production.

## 3. Sprint 1 : le Dockerfile

Votre `Dockerfile` :

```dockerfile
# Image de MaintAI : le code et ses bibliothèques, sans les données ni le modèle.
# Construire : docker build -t maintai:0.4.0 .

# 1. Une image de départ : Linux + Python 3.11, la même version que sur nos PC
FROM python:3.11-slim

# 2. Le dossier de travail dans l'image
WORKDIR /app

# 3. Les bibliothèques d'abord : cette étape reste en cache tant que requirements-docker.txt ne change pas
COPY requirements-docker.txt .
RUN pip install --no-cache-dir -r requirements-docker.txt

# 4. Le code ensuite (il change plus souvent)
COPY maintai ./maintai
COPY ui ./ui

# 5. Où l'API cherche le modèle et les données : des dossiers montés au lancement (-v ou volumes)
ENV MAINTAI_MODELS_DIR=/app/models \
    MAINTAI_DATA_PATH=/app/data/sensors.csv

# 6. Le port de l'API, et la commande lancée par défaut (0.0.0.0 : joignable depuis l'extérieur du conteneur)
EXPOSE 8000
CMD ["uvicorn", "maintai.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

Et les lignes ajoutées à `.dockerignore` :

```
data/
models/
.env
mlflow.db
mlruns/
.dvc/
```

| Build | Durée | Taille de l'image (`docker images`) |
|---|---|---|
| premier build (`docker build --no-cache`, image `python:3.11-slim` déjà téléchargée) | 27.8 s (`[4/6] RUN pip install` : 25.9 s) | 845 MB |
| après une modification de `maintai/predict.py` | 0.3 s | 845 MB |

```
$ docker build --no-cache -t maintai:0.4.0 .
[+] Building 27.8s (11/11) FINISHED
 => [1/6] FROM docker.io/library/python:3.11-slim@sha256:7032841967d07aa3     0.0s
 => CACHED [2/6] WORKDIR /app                                                 0.0s
 => [3/6] COPY requirements-docker.txt .                                      0.0s
 => [4/6] RUN pip install --no-cache-dir -r requirements-docker.txt          25.9s
 => [5/6] COPY maintai ./maintai                                              0.0s
 => [6/6] COPY ui ./ui                                                        0.0s

$ echo "# modification TP6 sprint 1 (test du cache)" >> maintai/predict.py
$ docker build -t maintai:0.4.0 .
[+] Building 0.3s (11/11) FINISHED
 => [1/6] FROM docker.io/library/python:3.11-slim@sha256:7032841967d07aa3     0.0s
 => CACHED [2/6] WORKDIR /app                                                 0.0s
 => CACHED [3/6] COPY requirements-docker.txt .                               0.0s
 => CACHED [4/6] RUN pip install --no-cache-dir -r requirements-docker.tx     0.0s
 => [5/6] COPY maintai ./maintai                                              0.0s
 => [6/6] COPY ui ./ui                                                        0.0s

$ docker images maintai:0.4.0
IMAGE           ID             DISK USAGE   CONTENT SIZE   EXTRA
maintai:0.4.0   302e66128120        845MB             0B

$ docker history maintai:0.4.0      (extrait)
695MB   RUN /bin/sh -c pip install --no-cache-dir -r…
53.3kB  COPY maintai ./maintai # buildkit
2.94kB  COPY ui ./ui # buildkit
```

Remarque : le tout premier `docker build` (sans `--no-cache`) a duré environ 1 s, parce que le cache de Docker Desktop
contenait déjà la couche `pip install` d'un build précédent sur ce PC (mêmes `requirements-docker.txt` et même image de départ).
Pour mesurer un vrai premier build, l'image a été reconstruite avec `--no-cache`. `[2/6] WORKDIR /app` est marqué `CACHED` même
avec `--no-cache` : c'est un comportement de BuildKit pour `WORKDIR`, qui n'exécute aucune commande.

Que signifie `CACHED` dans le journal du second build ?

Docker n'a pas réexécuté l'étape : il a réutilisé la couche du build précédent, parce que l'instruction et tout ce
qu'elle lit (ici `requirements-docker.txt`, comparé octet par octet) sont identiques, ainsi que toutes les couches
au-dessus d'elle. La première étape dont l'entrée change (`COPY maintai`, puisque `predict.py` a changé) est refaite,
ainsi que toutes celles qui la suivent (`COPY ui`), même si elles n'ont pas changé.

## 4. Sprint 1 : lancer un conteneur

Votre commande `docker run` :

```
$ docker run -d --name maintai-api -p 18000:8000 --env-file .env -v "$(pwd)/models:/app/models:ro" maintai:0.4.0
c3f809cb970b64d8d11fa8577061bdd23bd1163ac8d0d80abcb92b35bcf4e11d

$ docker ps --filter name=maintai-api
CONTAINER ID   IMAGE           COMMAND                  CREATED         STATUS                  PORTS                                           NAMES
c3f809cb970b   maintai:0.4.0   "uvicorn maintai.api…"   6 seconds ago   Up Less than a second   0.0.0.0:18000->8000/tcp, [::]:18000->8000/tcp   maintai-api

$ docker logs maintai-api
INFO:     Started server process [1]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
```

(Équivalent Windows du polycopié : `-p 8000:8000 ... -v "%cd%\models:/app/models:ro"` ; ici 18000 car 8000 était pris.
L'API a répondu au bout d'environ 1 s sur ce PC, et non 20 s.)

Requêtes envoyées avec `curl` et l'exemple de `/docs` : `{"temperature_c": 72.5, "vibration_mm_s": 6.1, "load_pct": 85, "runtime_hours": 15000}`.

| Essai | Réponse |
|---|---|
| `GET /health` | `{"status":"ok","model_loaded":true}` (HTTP 200) |
| `POST /v1/predict` sans clé | `{"detail":"Clé API absente ou invalide"}` (HTTP 401) |
| `POST /v1/predict` avec la clé | `{"failure_probability":0.9553,"alert":true,"threshold":0.3,"model_version":"2026-12-09T16:40:15Z"}` (HTTP 200) |

**Piège 1.** Sans l'option `-v ...models...`, que répondent `/health` et `/v1/predict` ? Pourquoi ?

```
$ docker run -d --name maintai-api -p 18000:8000 --env-file .env maintai:0.4.0
GET  /health                -> {"status":"ok","model_loaded":false} [HTTP 200]
POST /v1/predict sans clé   -> {"detail":"Clé API absente ou invalide"} [HTTP 401]
POST /v1/predict avec clé   -> {"detail":"Modèle non chargé : lancez python -m maintai.train puis redémarrez l'API"} [HTTP 503]

$ docker exec maintai-api ls -la /app
drwxr-xr-x 1 root root 4096 Dec  9 16:41 maintai
-rw-r--r-- 1 root root  323 Nov 22 18:56 requirements-docker.txt
drwxr-xr-x 2 root root 4096 Nov 22 19:04 ui
```

Le conteneur démarre et l'API répond, mais sans modèle : `/app/models` n'existe pas dans l'image, puisque `models/` est
dans `.dockerignore` et qu'aucun `COPY` ne le copie. Au démarrage, `lifespan` attrape le `FileNotFoundError` et met le
prédicteur à `None`. `/health` répond donc `"model_loaded": false` et `/v1/predict` 503. Sans clé, on reçoit 401 avant
même le 503 : la vérification de la clé (dépendance du routeur `/v1`) passe avant la fonction de prédiction. C'est
« sans bruit » : rien ne plante, il faut lire `/health`.

**Piège 2.** Avec `--host 127.0.0.1`, que disent `docker logs test` et `http://localhost:8002/health` ? Pourquoi ?

```
$ docker run -d --name test -p 18002:8000 maintai:0.4.0 uvicorn maintai.api.main:app --host 127.0.0.1 --port 8000
$ docker logs test
INFO:     Started server process [1]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
$ curl localhost:18002/health
curl: (56) Recv failure: Connection reset by peer
$ docker exec test python -c "import httpx; print(httpx.get('http://127.0.0.1:8000/health').text)"
{"status":"ok","model_loaded":false}
$ docker ps --filter name=test
test Up 5 seconds 0.0.0.0:18002->8000/tcp, [::]:18002->8000/tcp
```

Les journaux semblent normaux et le conteneur tourne, mais rien ne répond depuis le PC. Dans un conteneur, `127.0.0.1`
veut dire « ce conteneur seulement » : uvicorn n'écoute que sur l'interface de boucle locale du conteneur. Le port publié
`-p 18002:8000` fait arriver les connexions par l'interface réseau du conteneur (eth0), où personne n'écoute : la
connexion est refusée (« Connection reset by peer »). Depuis l'intérieur du conteneur, l'API répond. D'où
`--host 0.0.0.0` dans le `CMD` : écouter sur toutes les interfaces.

## 5. Sprint 2 : Docker Compose

Votre `compose.yaml` :

```yaml
# MaintAI en deux conteneurs : l'API et l'interface Streamlit.
# Lancer : docker compose up --build      Arrêter : docker compose down

services:
  api:
    build: .
    image: maintai:0.4.0
    env_file: .env                     # MAINTAI_API_KEY, comme au TP2
    ports:
      - "8000:8000"                    # PC:conteneur
    volumes:
      - ./models:/app/models:ro        # le modèle vient du PC, en lecture seule

  ui:
    image: maintai:0.4.0               # la même image, une autre commande
    command: ["python", "-m", "streamlit", "run", "ui/app.py",
              "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
    environment:
      MAINTAI_API_URL: http://api:8000 # l'API vue depuis ce conteneur : le nom du service
    ports:
      - "8501:8501"
    volumes:
      - ./data:/app/data:ro            # les données de l'onglet « Données »
    depends_on:
      - api
```

Et dans `ui/app.py` :

```python
    url = st.text_input("URL de l'API", os.getenv("MAINTAI_API_URL", "http://localhost:8000"))
```

Sortie de `docker compose ps` (ports 18000/18501 côté PC, voir la note en tête) :

```
$ docker compose up -d --build
 Network tp6-2_default Created
 Container tp6-2-api-1 Started
 Container tp6-2-ui-1 Started
$ docker compose ps
NAME          IMAGE           COMMAND                  SERVICE   CREATED                  STATUS                  PORTS
tp6-2-api-1   maintai:0.4.0   "uvicorn maintai.api…"   api       Less than a second ago   Up Less than a second   0.0.0.0:18000->8000/tcp, [::]:18000->8000/tcp
tp6-2-ui-1    maintai:0.4.0   "python -m streamlit…"   ui        Less than a second ago   Up Less than a second   0.0.0.0:18501->8501/tcp, [::]:18501->8501/tcp
$ docker compose logs api
api-1  | INFO:     Started server process [1]
api-1  | INFO:     Waiting for application startup.
api-1  | INFO:     Application startup complete.
api-1  | INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
```

Quelle URL affiche la barre latérale de l'interface ? D'où vient-elle ?

`http://api:8000`. Elle vient de la variable d'environnement `MAINTAI_API_URL`, définie dans le service `ui` de
`compose.yaml` et lue par `os.getenv` dans `ui/app.py` (hors Compose, sans la variable, la valeur reste `http://localhost:8000`).

L'interface n'a **pas** été vérifiée dans un navigateur : l'application Streamlit réelle a été pilotée avec `AppTest`
**dans le conteneur `ui`**, avec sa vraie variable d'environnement et le vrai réseau Compose. La prédiction a été faite
avec les valeurs par défaut des curseurs (72 °C, 6 mm/s, 85 %, 15000 h) :

```
$ curl localhost:18501/_stcore/health
ok
$ docker compose exec ui python -c "...AppTest.from_file('ui/app.py')... saisie de la clé, clic sur Prédire..."
Barre latérale, URL de l API : http://api:8000
Onglet Données, métriques : [('Relevés', '5000'), ('Taux de panne', '13.6%'), ('Température moyenne', '59.8 °C')]
Prédiction : Probabilité de panne = 95 %
Message : ['ALERTE : au-dessus du seuil 0.3']
$ docker compose logs api | tail -1
api-1  | INFO:     172.22.0.3:43892 - "POST /v1/predict HTTP/1.1" 200 OK
```

Captures d'écran dans le navigateur, avec la pile lancée par `docker compose up -d` (interface publiée sur
http://localhost:18501 et API sur http://localhost:18000, car 8501 et 8000 étaient occupés sur ce PC) :

- la barre latérale affiche `http://api:8000`, et l'onglet « Données » montre 5000 relevés, un taux de panne de 13.6 % et une température moyenne de 59.8 °C :
  ![Interface, onglet Données](docs/captures/ui-donnees.png)
- les graphiques de l'onglet « Données » :
  ![Interface, graphiques](docs/captures/ui-graphiques.png)
- l'onglet « Prédiction » (72 °C, 6 mm/s, 85 %, 15000 h) affiche une probabilité de panne de **95 %** et « ALERTE : au-dessus du seuil 0.3 » :
  ![Interface, prédiction](docs/captures/ui-prediction.png)
- la documentation de l'API servie par le conteneur (`/docs`, MaintAI API 0.4.0) :
  ![API /docs](docs/captures/api-docs.png)

Résultat des deux commandes `docker compose exec ui ...` (avec `api` puis avec `localhost`). Pourquoi la seconde échoue-t-elle ?

```
$ docker compose exec ui python -c "import httpx; print(httpx.get('http://api:8000/health').text)"
{"status":"ok","model_loaded":true}

$ docker compose exec ui python -c "import httpx; print(httpx.get('http://localhost:8000/health').text)"
Traceback (most recent call last):
  ...
  File "/usr/local/lib/python3.11/site-packages/httpx/_transports/default.py", line 118, in map_httpcore_exceptions
    raise mapped_exc(message) from exc
httpx.ConnectError: [Errno 111] Connection refused

$ docker compose exec ui python -c "import socket; ..."
ui voit api = 172.22.0.2 ; localhost = 127.0.0.1 ; mon IP = 172.22.0.3
```

Chaque conteneur a sa propre pile réseau : dans le conteneur `ui`, `localhost` (127.0.0.1) désigne le conteneur `ui`
lui-même, où rien n'écoute sur le port 8000 (seul Streamlit écoute, sur 8501). L'API est dans un autre conteneur, à
l'adresse 172.22.0.2 sur le réseau `tp6-2_default` créé par Compose. Le DNS de Compose donne cette adresse au nom
`api`. Dans le navigateur, `localhost` désigne le PC, où Docker publie le port 8000 de l'API (`ports:`), d'où la
différence.

`docker compose down` : que supprime-t-elle ?

```
$ docker compose down
 Container tp6-2-ui-1 Stopping
 Container tp6-2-ui-1 Stopped
 Container tp6-2-ui-1 Removing
 Container tp6-2-ui-1 Removed
 Container tp6-2-api-1 Stopping
 Container tp6-2-api-1 Stopped
 Container tp6-2-api-1 Removing
 Container tp6-2-api-1 Removed
 Network tp6-2_default Removing
 Network tp6-2_default Removed
$ docker images maintai:0.4.0
maintai:0.4.0   036c0a935677        845MB             0B
$ ls models
metrics.json  model.joblib  model_info.json
```

Elle arrête et supprime les conteneurs des services et le réseau créé par Compose. Elle garde l'image `maintai:0.4.0`
(il faudrait `--rmi`), les dossiers du PC montés en volumes (`models/`, `data/`) et `.env`.

Dernière ligne de `python -m pytest` à la fin du sprint 2 :

```
======================== 38 passed, 4 warnings in 7.44s ========================
```

## 6. Décision : l'ADR 005

Dans `docs/adr/005-image-docker.md`. Résumez ici votre décision en deux phrases :

L'image `maintai:0.4.0` ne contient que Python, les bibliothèques figées et le code ; le modèle et les données arrivent
au lancement par des volumes en lecture seule, et la clé par `--env-file .env`. Livrer un nouveau modèle ne demande donc
pas de reconstruire l'image, et l'image peut être partagée sans exposer ni le secret ni les données.

## 7. Questions de compréhension

1. Qu'est-ce qui entre dans l'image, et qu'est-ce qui arrive au lancement ? Donnez le moyen pour chaque élément.
   - Dans l'image (`docker build`) : Linux et Python 3.11 (`FROM python:3.11-slim`), les bibliothèques
     (`COPY requirements-docker.txt` + `RUN pip install`), le code (`COPY maintai`, `COPY ui`), les réglages fixes
     (`ENV MAINTAI_MODELS_DIR`, `MAINTAI_DATA_PATH`) et la commande par défaut (`CMD`).
   - Au lancement (`docker run` / `compose.yaml`) : le modèle (`-v ./models:/app/models:ro` / `volumes:`), les données
     (`./data:/app/data:ro`, service `ui`), la clé API et les origines CORS (`--env-file .env` / `env_file:`), l'URL de
     l'API pour l'interface (`environment: MAINTAI_API_URL`), les ports publiés (`-p` / `ports:`), et la commande quand
     elle diffère (`command:` du service `ui`).
2. Pourquoi la clé API n'est-elle jamais dans l'image ?
   Une image se copie, se partage et se publie sur un registre (séance 9) : tout ce qu'elle contient se lit avec
   `docker run ... cat` ou dans ses couches, même un fichier supprimé dans une couche plus haute. Une clé dedans serait
   donc lisible par tous ceux qui ont l'image, et la changer obligerait à reconstruire l'image. Passée au lancement,
   elle reste sur le serveur et peut être différente par environnement.
3. Livrer un modèle (TP4, TP5) : qu'est-ce que Docker ajoute à la liste ?
   En plus du modèle, de `model_info.json` et des versions figées : une image construite à partir du Dockerfile, avec un
   tag de version (`maintai:0.4.0`) ; les bibliothèques de l'image figées comme celles qui ont écrit le modèle
   (`scikit-learn==1.8.0`) ; le dossier du modèle monté au bon chemin (`/app/models`) ; la clé dans `.env` sur le serveur ;
   le redémarrage du conteneur de l'API pour qu'elle recharge le modèle ; la vérification `/health` → `"model_loaded": true`.

## 8. Le rendu Git

- Lien de la pull request : https://github.com/Mohamed-Saifeddine/Models_AI/pull/8 (branche `sara/tp6` → `main`, fusionnée le 09/12/2026) ; le dossier a ensuite été réduit aux fichiers rendus par la pull request https://github.com/Mohamed-Saifeddine/Models_AI/pull/10
- Le tag `tp6` existe sur GitHub : **oui**, sur le commit de `main` qui contient ce rendu final (les fichiers rendus uniquement)
- `git status` avant le commit : `.env`, `models/` ou `data/*.csv` apparaissaient-ils ? **non**

```
$ git status --short --untracked-files=all
 M .dockerignore
 M Dockerfile
 M compose.yaml
 M ui/app.py
$ git status --ignored --short        (extrait)
!! .env
!! data/sensors.csv
!! mlflow.db
!! mlruns/
!! models/
```

(Le travail a été fait dans un dépôt local contenant tout le projet, avec les 38 tests verts. Dans le dépôt du groupe
(https://github.com/Mohamed-Saifeddine/Models_AI), `TP6/Hajdaoui_Sara_TP6/` ne contient que les fichiers rendus :
`Dockerfile`, `requirements-docker.txt`, `.dockerignore`, `compose.yaml`, `ui/app.py`, `COMPTE_RENDU.md`,
`docs/adr/005-image-docker.md` et les captures d'écran (`docs/captures/`). `.env`, `models/`, `data/sensors.csv`, `mlflow.db` et `mlruns/` n'ont jamais été poussés.)

## 9. Ce qui reste flou

[à compléter par le groupe]
