# Exercices · Séance 8 · Docker et Docker Compose

**Groupe :** Groupe 1  ·  **Membres :** Mohamed Saifeddine, Sara Hajdaoui, Marwa Khabarate, Ilyass Edhoum  ·  **Date :** 09/12/2026

> Méthode : pour chaque exercice, la prédiction a été écrite dans ce fichier **avant** d'exécuter la moindre commande
> de l'exercice. Les sorties collées sont les vraies sorties du terminal (raccourcies avec « … » quand elles étaient longues).
> Après chaque exercice, les fichiers ont été remis avec `git restore`.
>
> **Environnement.** macOS (Apple Silicon), Docker Desktop 4.95.0, Docker Compose v5.6.0. Les ports **8000 et 8501 de ce PC
> sont occupés par d'autres applications** : tous les ports **côté PC** sont décalés de 10000 (8000 → 18000, 8001 → 18001,
> 8002 → 18002, 8501 → 18501) ; dans les conteneurs, rien ne change. `compose.yaml` garde ses ports d'origine ; les essais passent
> un fichier d'override local, hors dépôt (`docker compose -f compose.yaml -f ports.yaml …`, avec `ports: !override [...]`).
> Les commandes Windows du sujet sont traduites : `%cd%\models` → `$(pwd)/models`, `set VAR=x` → `export VAR=x`.
>
> Les fichiers fournis s'appelaient `variantes\Dockerfile_A` … `variantes\Dockerfile_D` : sur macOS, l'antislash fait partie
> du **nom** du fichier (zip créé sous Windows), il n'y avait pas de dossier `variantes`. Ils ont été copiés dans un vrai dossier
> `variantes/` (`for f in "$SRC"/variantes\\Dockerfile_*; do cp "$f" "variantes/${f##*\\}"; done`).
>
> Les requêtes à l'API utilisent l'exemple de `/docs`, tel quel :
> `{"temperature_c": 72.5, "vibration_mm_s": 6.1, "load_pct": 85, "runtime_hours": 15000}`, envoyé avec `curl`
> (en-tête `X-API-Key` avec la clé de `.env`).

---

## Exercice 1 · Quatre Dockerfile en panne

### Prédiction (écrite avant d'exécuter)

Différences trouvées avec `diff Dockerfile variantes/Dockerfile_X` (hors commentaire de l'étape 6) :

| Fichier | La différence | Build ? | Le conteneur reste lancé ? | /health répond ? | Test qui échoue |
|---|---|---|---|---|---|
| Dockerfile_A | `CMD ... "--host", "127.0.0.1"` au lieu de `0.0.0.0` | oui | oui | **non** (connexion refusée/coupée depuis le PC) | `test_api_listens_on_all_interfaces` → `1 failed, 5 passed` |
| Dockerfile_B | `COPY ui ./ui` manque | oui | oui (l'API n'a pas besoin de `ui/`) | oui | aucun → `6 passed` |
| Dockerfile_C | `COPY maintai ./maintai_code` (mauvais dossier de destination) | oui | **non** : uvicorn ne trouve pas le module `maintai` → « Error loading ASGI app », le conteneur s'arrête (Exited (1)) | non | aucun (le test cherche une ligne qui *commence* par `COPY maintai`, ce qui est vrai) → `6 passed` |
| Dockerfile_D | `COPY maintai` et `COPY ui` **avant** `RUN pip install` | oui | oui | oui | `test_dockerfile_installs_libraries_before_copying_the_code` → `1 failed, 5 passed` |

Pour B avec Compose : l'API démarre, mais le service `ui` s'arrête tout de suite (Streamlit : fichier `ui/app.py`
introuvable), état `Exited` avec un code d'erreur.

Attention : `docker compose up -d --build` reconstruit `maintai:0.4.0` avec le Dockerfile_B (le service `api` a
`build: .` et `image: maintai:0.4.0`). Il faudra reconstruire la bonne image après.

### Exécution

Pour chaque copie : `cp variantes/Dockerfile_X Dockerfile`, puis les commandes du sujet (port PC 18002 au lieu de 8002),
`sleep 20`, `curl localhost:18002/health`, `docker rm -f exo`. À la fin : `git restore Dockerfile`.

**Dockerfile_A**
```
$ python -m pytest tests/test_docker.py
FAILED tests/test_docker.py::test_api_listens_on_all_interfaces - assert ('0....
========================= 1 failed, 5 passed in 0.53s ==========================
$ docker build -t maintai:exo .
[+] Building 1.3s (11/11) FINISHED
$ docker ps -a --filter name=exo
NAMES     STATUS          PORTS
exo       Up 20 seconds   0.0.0.0:18002->8000/tcp, [::]:18002->8000/tcp
$ docker logs exo
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
$ curl localhost:18002/health
curl: (56) Recv failure: Connection reset by peer
```

**Dockerfile_B**
```
$ python -m pytest tests/test_docker.py
============================== 6 passed in 0.47s ===============================
$ docker build -t maintai:exo .
[+] Building 0.7s (10/10) FINISHED
$ docker ps -a --filter name=exo
NAMES     STATUS          PORTS
exo       Up 20 seconds   0.0.0.0:18002->8000/tcp, [::]:18002->8000/tcp
$ docker logs exo
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
$ curl localhost:18002/health
{"status":"ok","model_loaded":true}

$ docker compose up -d --build
$ docker compose ps -a
NAME          IMAGE           COMMAND                  SERVICE   CREATED          STATUS                      PORTS
tp6-2-api-1   maintai:0.4.0   "uvicorn maintai.api…"   api       15 seconds ago   Up 15 seconds               0.0.0.0:18000->8000/tcp, [::]:18000->8000/tcp
tp6-2-ui-1    maintai:0.4.0   "python -m streamlit…"   ui        15 seconds ago   Exited (2) 14 seconds ago
$ docker compose logs ui
ui-1  | Usage: streamlit run [OPTIONS] [TARGET] [ARGS]...
ui-1  | Try 'streamlit run --help' for help.
ui-1  |
ui-1  | Error: Invalid value: File does not exist: ui/app.py
$ docker compose down
```

**Dockerfile_C**
```
$ python -m pytest tests/test_docker.py
============================== 6 passed in 0.48s ===============================
$ docker build -t maintai:exo .
[+] Building 0.3s (11/11) FINISHED
$ docker ps -a --filter name=exo
NAMES     STATUS                      PORTS
exo       Exited (1) 19 seconds ago
$ docker logs exo
Traceback (most recent call last):
  File "/usr/local/bin/uvicorn", line 8, in <module>
    sys.exit(main())
  …
  File "/usr/local/lib/python3.11/site-packages/uvicorn/importer.py", line 19, in import_from_string
ModuleNotFoundError: No module named 'maintai'
$ curl localhost:18002/health
curl: (7) Failed to connect to localhost port 18002 after 0 ms: Couldn't connect to server
$ docker run --rm maintai:exo ls /app
maintai_code
requirements-docker.txt
ui
```

**Dockerfile_D**
```
$ python -m pytest tests/test_docker.py
FAILED tests/test_docker.py::test_dockerfile_installs_libraries_before_copying_the_code
========================= 1 failed, 5 passed in 0.48s ==========================
$ docker build -t maintai:exo .
[+] Building 28.5s (11/11) FINISHED
$ docker ps -a --filter name=exo
NAMES     STATUS          PORTS
exo       Up 20 seconds   0.0.0.0:18002->8000/tcp, [::]:18002->8000/tcp
$ docker logs exo
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
$ curl localhost:18002/health
{"status":"ok","model_loaded":true}
```

Après la copie B avec Compose, `maintai:0.4.0` avait été reconstruite sans `ui/` : `git restore Dockerfile` puis
`docker build -t maintai:0.4.0 .` (0.3 s, tout en cache).

**Résultat observé**

| Fichier | Build ? | Le conteneur reste lancé ? | /health répond ? | Test qui échoue |
|---|---|---|---|---|
| Dockerfile_A | oui (1.3 s) | oui (`Up`) | non (`Connection reset by peer`) | `test_api_listens_on_all_interfaces` |
| Dockerfile_B | oui (0.7 s) | oui ; mais avec Compose, `ui` → `Exited (2)` | oui | aucun |
| Dockerfile_C | oui (0.3 s) | non (`Exited (1)`) | non (`Couldn't connect`) | aucun |
| Dockerfile_D | oui (28.5 s) | oui | oui | `test_dockerfile_installs_libraries_before_copying_the_code` |

### Écart avec la prédiction

Les quatre lignes du tableau étaient justes. Quelques détails diffèrent :
- C : je m'attendais au message `Error loading ASGI app. Could not import module "maintai.api.main"` ; uvicorn 0.54
  affiche en fait la trace Python complète, qui se termine par `ModuleNotFoundError: No module named 'maintai'`.
  Le sens est le même.
- B avec Compose : j'avais prédit « un code d'erreur » sans valeur ; c'est `2`, le code de Streamlit pour une erreur
  d'usage de la ligne de commande (fichier cible introuvable), et non `1` comme pour l'API en C.
- `curl` ne donne pas le même message pour A et C. En A, quelqu'un est derrière le port publié (le proxy de
  Docker accepte la connexion) mais personne n'écoute sur l'interface du conteneur : la connexion est coupée (`reset`).
  En C, le conteneur est arrêté, le port n'est plus publié : la connexion est refusée tout de suite.

### Réfléchir

- **Les deux erreurs qui laissent tous les tests verts : B et C.** Les tests de `tests/test_docker.py` lisent des
  fichiers texte, ils ne construisent pas l'image et ne lancent pas de conteneur. Aucun test ne vérifie `COPY ui`
  (B), et `test_dockerfile_installs_libraries_before_copying_the_code` cherche une ligne qui *commence* par
  `COPY maintai`, ce qui est vrai aussi de `COPY maintai ./maintai_code` (C) : la destination n'est pas vérifiée.
  `test_ui_reads_the_api_url_from_the_environment` lance `ui/app.py`, mais celui du PC, pas celui de l'image.
  Seul un test qui lance l'image (`docker run` puis `/health`, ou `docker compose up` puis `ps -a`) les verrait.
- **Où chaque erreur se voit :** A à la première requête (le conteneur a l'air sain : `Up`, journaux normaux) ;
  B seulement quand on lance l'interface (l'API va bien) ; C au démarrage du conteneur (`Exited (1)`) ; D seulement
  dans les tests, et dans la durée des builds.
- **Celle qui ne casse rien aujourd'hui mais fait perdre du temps à chaque build : D.** Le code est copié avant le
  `pip install` : toute modification du code invalide la couche `COPY maintai`, donc aussi le `RUN pip install` qui suit.
  Son build a pris 28.5 s, contre 0.3 s pour les autres copies qui réutilisaient la couche `pip install` en cache
  (mesuré plus précisément à l'exercice 2).

---

## Exercice 2 · Le cache, chronométré

### Prédiction (écrite avant d'exécuter)

Étapes : [1/6] FROM, [2/6] WORKDIR, [3/6] COPY requirements-docker.txt, [4/6] RUN pip install, [5/6] COPY maintai, [6/6] COPY ui.
Le `pip install` complet sans cache a pris 27.8 s au TP6 (sprint 1).

| Cas | Docker refait le travail à partir de | Étapes CACHED | Durée |
|---|---|---|---|
| 1. `# exercice 2` à la fin de `maintai/predict.py` | [5/6] COPY maintai | [2/6], [3/6], [4/6] | quelques secondes (< 1 s) |
| 2. `# exercice 2` à la fin de `requirements-docker.txt` | [3/6] COPY requirements-docker.txt | [2/6] seulement | plusieurs dizaines de secondes (~ 30 s ici, plusieurs minutes avec une connexion lente) : tout se réinstalle |
| 3a. Dockerfile_D, premier build | rien : la copie D a déjà été construite à l'exercice 1 avec les mêmes fichiers | toutes | < 1 s |
| 3b. Dockerfile_D, après la modification de `predict.py` | [4/6] COPY maintai (dans D, la 4e étape) | [2/6], [3/6] | ~ 30 s : le `pip install`, placé après le code, est refait |

(Sans le build de l'exercice 1, le cas 3a referait tout à partir de [4/6], ~ 30 s.)

### Exécution

```
######## Cas 1 : echo "# exercice 2" >> maintai/predict.py ; docker build -t maintai:exo .
[+] Building 2.7s (11/11) FINISHED
 => [internal] load metadata for docker.io/library/python:3.11-slim            2.6s
 => [1/6] FROM docker.io/library/python:3.11-slim@sha256:7032841967d07aa3      0.0s
 => CACHED [2/6] WORKDIR /app                                                  0.0s
 => CACHED [3/6] COPY requirements-docker.txt .                                0.0s
 => CACHED [4/6] RUN pip install --no-cache-dir -r requirements-docker.tx      0.0s
 => [5/6] COPY maintai ./maintai                                               0.0s
 => [6/6] COPY ui ./ui                                                         0.0s
$ git restore maintai/predict.py

######## Cas 2 : echo "# exercice 2" >> requirements-docker.txt ; docker build -t maintai:exo .
[+] Building 28.3s (11/11) FINISHED
 => [1/6] FROM docker.io/library/python:3.11-slim@sha256:7032841967d07aa3      0.0s
 => CACHED [2/6] WORKDIR /app                                                  0.0s
 => [3/6] COPY requirements-docker.txt .                                       0.0s
 => [4/6] RUN pip install --no-cache-dir -r requirements-docker.txt           26.8s
 => [5/6] COPY maintai ./maintai                                               0.0s
 => [6/6] COPY ui ./ui                                                         0.0s
$ git restore requirements-docker.txt

######## Cas 3a : cp variantes/Dockerfile_D Dockerfile ; docker build -t maintai:exo .
[+] Building 0.3s (11/11) FINISHED
 => CACHED [2/6] WORKDIR /app                                                  0.0s
 => CACHED [3/6] COPY requirements-docker.txt .                                0.0s
 => CACHED [4/6] COPY maintai ./maintai                                        0.0s
 => CACHED [5/6] COPY ui ./ui                                                  0.0s
 => CACHED [6/6] RUN pip install --no-cache-dir -r requirements-docker.tx      0.0s

######## Cas 3b : echo "# exercice 2" >> maintai/predict.py ; docker build -t maintai:exo .
[+] Building 33.0s (11/11) FINISHED
 => CACHED [2/6] WORKDIR /app                                                  0.0s
 => CACHED [3/6] COPY requirements-docker.txt .                                0.0s
 => [4/6] COPY maintai ./maintai                                               0.0s
 => [5/6] COPY ui ./ui                                                         0.0s
 => [6/6] RUN pip install --no-cache-dir -r requirements-docker.txt           31.5s
$ git restore Dockerfile maintai/predict.py
```

| Cas | Durée (`Building …s FINISHED`) | Étapes CACHED | Refait à partir de |
|---|---|---|---|
| 1. commentaire dans `predict.py` | **2.7 s** (dont 2.6 s pour relire les métadonnées de `python:3.11-slim` sur Docker Hub ; les étapes elles-mêmes : 0.0 s) | [2/6], [3/6], [4/6] | [5/6] COPY maintai |
| 2. commentaire dans `requirements-docker.txt` | **28.3 s** (pip : 26.8 s) | [2/6] | [3/6] COPY requirements-docker.txt |
| 3a. Dockerfile_D, premier build | **0.3 s** | toutes ([2/6] à [6/6]) | — (déjà construit à l'exercice 1) |
| 3b. Dockerfile_D, après modification de `predict.py` | **33.0 s** (pip : 31.5 s) | [2/6], [3/6] | [4/6] COPY maintai |

### Écart avec la prédiction

Les étapes refaites et les étapes CACHED sont exactement celles prédites, dans les quatre builds. Un écart sur une
durée : le cas 1 a pris 2.7 s au lieu de moins d'une seconde. Le temps n'est pas dans les étapes du Dockerfile
(toutes à 0.0 s) mais dans `load metadata for docker.io/library/python:3.11-slim` (2.6 s) : Docker a demandé à Docker
Hub si l'étiquette `python:3.11-slim` pointait toujours sur la même image, et cette requête réseau a été lente cette
fois-là (0.3 s pour les autres builds). Les durées « longues » sont ~ 30 s et non plusieurs minutes, parce que ce PC a
une bonne connexion et que les roues (wheels) arm64 de toutes les bibliothèques existent ; en salle, compter plusieurs minutes.

### Réfléchir

- **Cas 2 : un commentaire, et tout se réinstalle.** Docker ne lit pas le sens du fichier : pour décider si une étape
  `COPY` est en cache, il compare une empreinte (somme de contrôle) du **contenu** des fichiers copiés, octet par octet.
  Une ligne de plus, même un commentaire que pip ignore, change l'empreinte : la couche [3/6] est refaite, et donc
  toutes les couches qui la suivent, dont le `RUN pip install` (Docker ne peut pas savoir que la commande donnerait le
  même résultat : il ne réexécute pas pour comparer, il invalide toute la suite).
- **Pourquoi les bibliothèques avant le code, avec les trois durées :** avec le bon ordre, modifier le code coûte
  2.7 s (0.0 s d'étapes) ; avec l'ordre de D, la même modification coûte 33.0 s, parce que le `pip install` placé
  après `COPY maintai` est invalidé à chaque changement du code. On modifie le code des dizaines de fois par jour, et
  `requirements-docker.txt` rarement : seul le cas 2 (changer les bibliothèques) doit payer les ~ 30 s. Sur une journée
  de 30 builds, l'ordre de D ferait perdre environ un quart d'heure ici, beaucoup plus avec une connexion lente.

---

## Exercice 3 · La clé dans l'image ?

### Prédiction (écrite avant d'exécuter)

| Cas | Les fichiers | `.env` dans l'image ? |
|---|---|---|
| 1 | `COPY . .` à la place des deux COPY du code ; `.dockerignore` d'origine | **non** : `.dockerignore` le retire du contexte de build, `COPY . .` ne peut pas le voir |
| 2 | `COPY . .` ; la ligne `.env` retirée de `.dockerignore` | **oui** : la clé fuit (`cat /app/.env` affiche `MAINTAI_API_KEY=…`) |
| 3 | les deux COPY d'origine ; la ligne `.env` retirée de `.dockerignore` | **non** : `.env` est dans le contexte, mais aucun `COPY` ne le prend |

Pour `ls -A /app` : dans les cas 1 et 2, tout le dossier du projet sauf ce que `.dockerignore` exclut. On verra donc
`Dockerfile`, `compose.yaml`, `README.md`, `COMPTE_RENDU.md`, `EXERCICES.md`, `.env.example`, `.gitignore`, `docs/`,
`web/`, `releve.json`, `pyproject.toml`… et aussi les deux PDF du cours, qui ne sont pas dans `.dockerignore`. On ne
verra pas `.venv/`, `data/`, `models/`, `tests/`, `.git/`, `mlflow.db`, `mlruns/`. Dans le cas 3 : seulement
`maintai`, `requirements-docker.txt`, `ui`. Quand `.env` n'est pas là : `cat: /app/.env: No such file or directory`.

### Exécution

Cas 1 et 2 : `COPY maintai ./maintai` et `COPY ui ./ui` remplacés par `COPY . .`. Cas 2 et 3 : la ligne `.env`
supprimée de `.dockerignore`. Après chaque cas : `git restore Dockerfile .dockerignore`.

```
######## Cas 1  (COPY . . ; .dockerignore d'origine)
$ docker build -t maintai:fuite .
#9 [5/5] COPY . .
#10 naming to docker.io/library/maintai:fuite done
$ docker run --rm maintai:fuite ls -A /app
.dockerignore
.env.example
.gitignore
COMPTE_RENDU.md
Cours-S8.pdf
Dockerfile
EXERCICES.md
README.md
S8_exercices.pdf
compose.yaml
docs
maintai
pyproject.toml
pytest.ini
releve.json
requirements-docker.txt
requirements.txt
ui
web
$ docker run --rm maintai:fuite cat /app/.env
cat: /app/.env: No such file or directory

######## Cas 2  (COPY . . ; ligne .env retirée de .dockerignore)
$ docker build -t maintai:fuite .
#9 [5/5] COPY . .
#10 naming to docker.io/library/maintai:fuite done
$ docker run --rm maintai:fuite ls -A /app
.dockerignore
.env
.env.example
.gitignore
COMPTE_RENDU.md
Cours-S8.pdf
Dockerfile
EXERCICES.md
README.md
S8_exercices.pdf
compose.yaml
docs
maintai
pyproject.toml
pytest.ini
releve.json
requirements-docker.txt
requirements.txt
ui
web
$ docker run --rm maintai:fuite cat /app/.env
# Copiez ce fichier en .env et changez les valeurs. Ne commitez jamais .env.
MAINTAI_API_KEY=tp6-████████████████        ← la vraie clé s'affichait en clair ; masquée ici pour ne pas la mettre dans Git
MAINTAI_CORS_ORIGINS=http://localhost:5500,http://127.0.0.1:5500

######## Cas 3  (COPY d'origine ; ligne .env retirée de .dockerignore)
$ docker build -t maintai:fuite .
#9 [5/6] COPY maintai ./maintai
#10 [6/6] COPY ui ./ui
#11 naming to docker.io/library/maintai:fuite done
$ docker run --rm maintai:fuite ls -A /app
maintai
requirements-docker.txt
ui
$ docker run --rm maintai:fuite cat /app/.env
cat: /app/.env: No such file or directory
```

Après l'exercice : `docker rmi maintai:fuite`, et la clé de `.env` a été **changée**, puisqu'elle avait été écrite
dans une image (restée locale, jamais publiée).

| Cas | `.env` dans l'image ? |
|---|---|
| 1 | non |
| 2 | **oui, la clé fuit** |
| 3 | non |

### Écart avec la prédiction

Aucun : les trois réponses et le contenu de `ls -A /app` sont ceux prédits, y compris les deux PDF du cours, entrés
dans l'image dans les cas 1 et 2. (Le premier essai de cet exercice a échoué à cause de l'outil qui me servait à
chronométrer les builds, pas de Docker ; refait avec `docker build` directement.)

### Réfléchir

- **La clé fuit dans le cas 2 seulement.** Il faut deux erreurs à la fois : un `COPY` trop large (`COPY . .`, qui
  prend tout le contexte de build) **et** `.env` absent de `.dockerignore` (qui décide de ce qui entre dans le
  contexte). Chaque protection suffit seule : dans le cas 1, `.dockerignore` retire `.env` avant le `COPY` ; dans le
  cas 3, `.env` est dans le contexte mais aucun `COPY` ne le prend. Le cas 1 montre aussi que `COPY . .` fait entrer
  des fichiers inutiles (PDF, compte rendu, `docs/`, `web/`) : les `COPY` précis gardent l'image petite et sûre.
- **Si l'image du cas 2 était publiée sur un registre public** : n'importe qui peut la télécharger
  (`docker pull`) et lire la clé (`docker run --rm image cat /app/.env`, ou en lisant les couches avec
  `docker save` / `docker history`). Il faut aussi compter avec ceux qui l'ont déjà téléchargée, et avec les
  copies (miroirs, caches, robots qui cherchent des secrets dans les images publiques).
- **Supprimer l'image du registre ne suffit pas** : les copies déjà téléchargées gardent la clé pour toujours. Il faut
  **révoquer la clé** : en choisir une nouvelle dans `.env` sur le serveur, redémarrer l'API pour qu'elle la lise, et
  donner la nouvelle clé aux clients légitimes (interface, machines). L'ancienne ne doit plus rien ouvrir. Ensuite :
  reconstruire une image propre, la republier, vérifier les journaux de l'API pour des appels suspects avec
  l'ancienne clé, et corriger les deux erreurs (`COPY` précis, `.env` dans `.dockerignore`, que le test
  `test_secrets_data_and_models_stay_out_of_the_image` surveille).

---

## Exercice 4 · Le modèle change, le conteneur non

### Prédiction (écrite avant d'exécuter)

- Après `python -m maintai.train --model forest`, conteneur toujours lancé : **`model_version` ne change pas**, ni
  `failure_probability`. Le fichier `models/model.joblib` change bien dans le conteneur (le volume est un lien vers le
  dossier du PC, pas une copie), mais l'API a chargé le modèle **en mémoire** au démarrage et ne relit pas le fichier.
- Après `docker compose restart api` : **`model_version` change** (nouvelle date `trained_at`) et la probabilité
  change aussi (forêt aléatoire au lieu de la régression logistique ; une forêt donne des probabilités par vote
  d'arbres, plus « en paliers »). L'alerte devrait rester vraie pour cet exemple (72.5 °C, 15000 h : ~ 0.96 aujourd'hui).
- Interruption de `/health` pendant le redémarrage : courte, **1 à 3 secondes** (l'API a démarré en ~ 1 s au TP6).

### Exécution

Port PC 18000 au lieu de 8000. L'interruption est mesurée par un script qui interroge `/health` toutes les 0.1 s
pendant le `restart` (`curl -s -m 1 -f localhost:18000/health`) et chronomètre la période sans réponse.

```
######## 1. docker compose up -d
 Container tp6-2-api-1 Started
 Container tp6-2-ui-1 Started
POST /v1/predict -> {"failure_probability":0.9553,"alert":true,"threshold":0.3,"model_version":"2026-12-09T16:40:15Z"} [HTTP 200]

######## 2. python -m maintai.train --model forest   (sur le PC, conteneur toujours lancé)
    "accuracy": 0.886,
    "recall": 0.728,
    "precision": 0.562,
    "threshold": 0.3
Modèle sauvegardé dans /Users/hajdaoui/Downloads/TP6-2/models/model.joblib
$ grep trained_at models/model_info.json
  "trained_at": "2026-12-09T16:53:19Z",
POST /v1/predict -> {"failure_probability":0.9553,"alert":true,"threshold":0.3,"model_version":"2026-12-09T16:40:15Z"} [HTTP 200]

######## 3. docker compose restart api
 Container tp6-2-api-1 Restarting
 Container tp6-2-api-1 Started
/health sans réponse pendant 1.2 s
POST /v1/predict -> {"failure_probability":0.91,"alert":true,"threshold":0.3,"model_version":"2026-12-09T16:53:19Z"} [HTTP 200]

######## 4. python -m maintai.train ; docker compose restart api
Modèle sauvegardé dans /Users/hajdaoui/Downloads/TP6-2/models/model.joblib
$ docker compose exec api grep trained_at /app/models/model_info.json      (avant le restart)
  "trained_at": "2026-12-09T16:53:36Z",
POST /v1/predict -> {"failure_probability":0.91,"alert":true,"threshold":0.3,"model_version":"2026-12-09T16:53:19Z"} [HTTP 200]
$ docker compose restart api
/health sans réponse pendant 1.0 s
POST /v1/predict -> {"failure_probability":0.9553,"alert":true,"threshold":0.3,"model_version":"2026-12-09T16:53:36Z"} [HTTP 200]
$ docker compose logs api   (extrait)
api-1  | INFO:     Shutting down
api-1  | INFO:     Application shutdown complete.
api-1  | INFO:     Finished server process [1]
api-1  | INFO:     Started server process [1]
api-1  | INFO:     Application startup complete.
```

| Moment | `failure_probability` | `model_version` |
|---|---|---|
| 1. au départ (régression logistique) | 0.9553 | 2026-12-09T16:40:15Z |
| 2. forêt entraînée, conteneur non redémarré | 0.9553 | 2026-12-09T16:40:15Z (inchangé) |
| 3. après `docker compose restart api` | 0.91 | 2026-12-09T16:53:19Z (la forêt) |
| 4. modèle d'origine réentraîné + restart | 0.9553 | 2026-12-09T16:53:36Z |

Durée de l'interruption : **1.2 s** (puis 1.0 s à l'étape 4).

### Écart avec la prédiction

Prédiction juste sur le fond. La forêt donne 0.91 : la probabilité *baisse*, l'alerte reste. L'étape 4 montre
aussi ce que je n'avais vérifié qu'en théorie : avant le redémarrage, le conteneur **voit** déjà le nouveau
`model_info.json` par le volume (16:53:36Z), alors que l'API répond encore avec l'ancien modèle (16:53:19Z). Remarque :
le modèle réentraîné à l'étape 4 donne exactement la même probabilité qu'au départ (0.9553) : même données, même
graine, même algorithme ; seule la date (`model_version`) change.

### Réfléchir

- **Quand le modèle est-il chargé ?** Dans `lifespan` (`maintai/api/main.py`), une seule fois, au démarrage
  d'uvicorn : `state["predictor"] = Predictor.load(get_settings())`. Ensuite, chaque requête utilise l'objet en
  mémoire. Le fichier n'est relu qu'au prochain démarrage du processus.
- **Pourquoi c'est bon pour la vitesse :** charger un modèle (lire le fichier, désérialiser le pickle, ici
  quelques Mo pour une forêt de 200 arbres) prend bien plus de temps qu'une prédiction (quelques millisecondes). Le
  faire à chaque requête multiplierait la latence et la charge disque. En plus, la version servie reste stable pendant
  toute la vie du processus : un fichier à moitié écrit pendant un entraînement ne peut pas être lu par erreur.
- **En production, à chaque livraison de modèle :** déposer le nouveau `model.joblib` et `model_info.json` dans le
  dossier monté (entraîné avec la même version de scikit-learn que l'image), **redémarrer l'API**
  (`docker compose restart api`), puis vérifier `/health` (`"model_loaded": true`) et le `model_version` renvoyé par une
  prédiction. Garder l'ancien modèle pour pouvoir revenir en arrière. Prévenir que l'API sera coupée environ 1 s
  (davantage sur un serveur plus lent) : les requêtes envoyées pendant ce temps échouent.

---

## Exercice 5 · Une image, deux API

### Prédiction (écrite avant d'exécuter)

- **La probabilité sera la même** sur les deux API : `python -m maintai.train --threshold 0.97` entraîne la même
  régression logistique, sur les mêmes données, avec la même graine ; le seuil ne sert qu'à décider l'alerte, pas
  à entraîner. Seul `model_version` (la date) diffère.
- **L'alerte sera différente** : avec l'exemple de `/docs`, p ≈ 0.9553. API normale (seuil 0.3) : `"alert": true`.
  API stricte (seuil 0.97) : 0.9553 < 0.97, donc `"alert": false`.
- Une seule image (`maintai:0.4.0`), aucun build : `api_strict` n'a pas de `build:`.

### Exécution

Le service ajouté à `compose.yaml` (entre `api` et `ui`) ; port PC 18001 au lieu de 8001 pour l'essai :

```yaml
  api_strict:                          # exercice 5 : la même image, un autre dossier de modèle
    image: maintai:0.4.0               # pas de build : on réutilise l'image de api
    env_file: .env
    ports:
      - "8001:8000"
    volumes:
      - ./models_strict:/app/models:ro # le modèle entraîné avec --threshold 0.97
```

```
######## 1. Le second modèle   (Windows : set MAINTAI_MODELS_DIR=models_strict ; macOS : export)
$ export MAINTAI_MODELS_DIR=models_strict
$ python -m maintai.train --threshold 0.97
    "recall": 0.081,
    "threshold": 0.97
Modèle sauvegardé dans models_strict/model.joblib
$ unset MAINTAI_MODELS_DIR
$ grep -E "threshold|trained_at" models_strict/model_info.json
  "threshold": 0.97,
  "trained_at": "2026-12-09T16:54:21Z",

######## 3. docker compose up -d
 Container tp6-2-ui-1 Running
 Container tp6-2-api-1 Running
 Container tp6-2-api_strict-1 Created
 Container tp6-2-api_strict-1 Started
$ docker compose ps
NAME                 IMAGE           COMMAND                  SERVICE      CREATED              STATUS              PORTS
tp6-2-api-1          maintai:0.4.0   "uvicorn maintai.api…"   api          About a minute ago   Up 53 seconds       0.0.0.0:18000->8000/tcp, [::]:18000->8000/tcp
tp6-2-api_strict-1   maintai:0.4.0   "uvicorn maintai.api…"   api_strict   2 seconds ago        Up 1 second         0.0.0.0:18001->8000/tcp, [::]:18001->8000/tcp
tp6-2-ui-1           maintai:0.4.0   "python -m streamlit…"   ui           About a minute ago   Up About a minute   0.0.0.0:18501->8501/tcp, [::]:18501->8501/tcp

--- API normale  (POST localhost:18000/v1/predict, exemple de /docs)
{"failure_probability":0.9553,"alert":true,"threshold":0.3,"model_version":"2026-12-09T16:53:36Z"}
--- API stricte  (POST localhost:18001/v1/predict, exemple de /docs)
{"failure_probability":0.9553,"alert":false,"threshold":0.97,"model_version":"2026-12-09T16:54:21Z"}

$ docker inspect tp6-2-api-1 tp6-2-api_strict-1 --format '{{.Name}} image={{.Image}} mounts=...'
/tp6-2-api-1        image=sha256:c0e42729470d… mounts=./models->/app/models
/tp6-2-api_strict-1 image=sha256:c0e42729470d… mounts=./models_strict->/app/models
```

Ensuite : `docker compose down`, `git restore compose.yaml`, `rm -rf models_strict`.

### Écart avec la prédiction

Aucun : même probabilité (0.9553), alerte `true` d'un côté, `false` de l'autre, deux `model_version` différents.
Une chose à laquelle je n'avais pas pensé : **`models_strict/` n'est pas dans `.gitignore`** (seul `models/` l'est).
Après l'étape 1, `git status` l'affichait comme non suivi (`?? models_strict/`) : un `git add -A` aurait mis le
modèle dans Git. Il faudrait ajouter `models_*/` à `.gitignore` si on gardait ce dossier. (Il n'est pas un risque
pour l'image : les `COPY` précis ne le prennent pas.)

### Réfléchir

- **Combien d'images ?** **Zéro construite** pour cet exercice : `docker compose up -d` n'a rien construit (pas
  de `--build`, et `api_strict` n'a pas de `build:`). Les trois conteneurs tournent sur la même image
  `maintai:0.4.0` (même identifiant `sha256:c0e42729470d…`).
- **Ce qui distingue les deux conteneurs :** uniquement ce qui arrive au lancement : le dossier monté sur
  `/app/models` (`./models` ou `./models_strict`, donc le modèle et son `model_info.json` avec le seuil) et le port
  publié (8000 ou 8001). Même code, mêmes bibliothèques, même clé.
- **Changer le seuil sans réentraîner :** aujourd'hui le seuil de l'API vient de `model_info.json`
  (`Predictor.load` lit `info["threshold"]`), et `MAINTAI_THRESHOLD` de `maintai/config.py` ne sert qu'à
  l'entraînement (valeur par défaut de `--threshold`). Il faudrait modifier `Predictor.load` (dans
  `maintai/predict.py`) pour que la variable d'environnement, si elle est définie, l'emporte sur le fichier, par
  exemple `threshold = float(os.environ["MAINTAI_THRESHOLD"]) if "MAINTAI_THRESHOLD" in os.environ else info["threshold"]`
  (ou passer par `settings.threshold` en distinguant « défini » de « valeur par défaut »). Ensuite, dans
  `compose.yaml`, `api_strict` monterait le **même** `./models` avec `environment: MAINTAI_THRESHOLD: "0.97"`, sans
  second entraînement. (Non fait ici : l'exercice demande seulement ce qu'il faudrait modifier.)

---

## Exercice 6 · Démarré ne veut pas dire prêt

### Prédiction (écrite avant l'étape 2)

- **L'interface ne démarrera pas.** Le test du healthcheck appelle `curl`, et je pense que `curl` n'est pas dans
  `python:3.11-slim` (image « slim » : Python et le strict minimum de Debian). Chaque test échoue donc, quel que soit
  l'état de l'API, et `api` finit `unhealthy`. Compose refuse alors de lancer `ui`
  (« dependency failed to start: container … is unhealthy ») ; `ui` reste `Created`.
- **Au bout de combien de secondes ?** Pendant `start_period` (10 s), les échecs ne comptent pas ; ensuite il faut
  `retries` = 5 échecs, un toutes les `interval` = 5 s : 10 + 5 × 5 ≈ **35 s** avant que `api` soit déclaré
  `unhealthy` et que `docker compose up -d` rende la main avec une erreur.
- Après correction (un test en Python avec `httpx`, présent dans l'image) : l'API répond en ~ 1 s, mais le premier
  test n'a lieu qu'au bout d'`interval` = 5 s. `api` passe `healthy` vers **5 s**, puis `ui` démarre.
  `docker compose up -d` devrait rendre la main en ~ 6 s.

### Exécution

Étape 1 : ajouts dans `compose.yaml` (`git diff`) :

```diff
     volumes:
       - ./models:/app/models:ro        # le modèle vient du PC, en lecture seule
+    healthcheck:
+      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
+      interval: 5s
+      timeout: 3s
+      retries: 5
+      start_period: 10s
 ...
     depends_on:
-      - api
+      api:
+        condition: service_healthy
```

Étape 2, avec `curl` :

```
$ docker compose down
$ docker compose up -d
 Container tp6-2-api-1 Started
 Container tp6-2-api-1 Waiting
 Container tp6-2-api-1 Error dependency api failed to start
dependency failed to start: container tp6-2-api-1 is unhealthy
(code de retour 1 ; la commande a rendu la main après 30.8 s)
$ docker compose ps -a
NAME          IMAGE           COMMAND                  SERVICE   CREATED          STATUS                      PORTS
tp6-2-api-1   maintai:0.4.0   "uvicorn maintai.api…"   api       31 seconds ago   Up 30 seconds (unhealthy)   0.0.0.0:18000->8000/tcp, [::]:18000->8000/tcp
tp6-2-ui-1    maintai:0.4.0   "python -m streamlit…"   ui        31 seconds ago   Created
```

Étape 3, la cause :

```
$ docker inspect tp6-2-api-1 --format "{{json .State.Health}}"
{
    "Status": "unhealthy",
    "FailingStreak": 5,
    "Log": [
        {
            "Start": "2026-12-09T16:55:24.419611088Z",
            "End": "2026-12-09T16:55:24.450070297Z",
            "ExitCode": -1,
            "Output": "OCI runtime exec failed: exec failed: unable to start container process: exec: \"curl\": executable file not found in $PATH"
        },
        … (4 autres essais identiques, à 16:55:29, 34, 39, 44)
    ]
}
$ docker inspect tp6-2-api-1 --format 'StartedAt={{.State.StartedAt}}'
StartedAt=2026-12-09T16:55:14.418836542Z
$ curl localhost:18000/health          # pendant ce temps, l'API, elle, répondait
{"status":"ok","model_loaded":true}
$ docker exec tp6-2-api-1 sh -c 'command -v curl wget || echo "ni curl ni wget dans l image"'
ni curl ni wget dans l image
```

Étape 4, la ligne `test` corrigée, puis l'étape 2 recommencée :

```yaml
      test: ["CMD", "python", "-c", "import httpx; httpx.get('http://localhost:8000/health').raise_for_status()"]
```

```
$ docker compose down
$ docker compose up -d
 Container tp6-2-api-1 Started
 Container tp6-2-api-1 Waiting
 Container tp6-2-api-1 Healthy
 Container tp6-2-ui-1 Starting
 Container tp6-2-ui-1 Started
(code de retour 0 ; la commande a rendu la main après 5.8 s)
$ docker compose ps -a
NAME          IMAGE           COMMAND                  SERVICE   CREATED         STATUS                   PORTS
tp6-2-api-1   maintai:0.4.0   "uvicorn maintai.api…"   api       5 seconds ago   Up 5 seconds (healthy)   0.0.0.0:18000->8000/tcp, [::]:18000->8000/tcp
tp6-2-ui-1    maintai:0.4.0   "python -m streamlit…"   ui        5 seconds ago   Up Less than a second    0.0.0.0:18501->8501/tcp, [::]:18501->8501/tcp
$ docker inspect …
api StartedAt=16:56:02.08  ·  premier test réussi à 16:56:07.13 (exit 0)  ·  ui StartedAt=16:56:07.66
```

Ensuite : `docker compose down`, `git restore compose.yaml`.

| `test` du healthcheck | `docker compose up -d` rend la main après | `api` | `ui` |
|---|---|---|---|
| `curl -f …` | **30.8 s**, avec une erreur | `unhealthy` | `Created` (jamais lancée) |
| `python -c "import httpx; …raise_for_status()"` | **5.8 s** | `healthy` | lancée |

### Écart avec la prédiction

- `curl` absent, `api` `unhealthy`, `ui` jamais lancée : juste.
- **30.8 s au lieu de ~ 35 s.** D'après les horodatages : conteneur démarré à 14.4 s ; tests à 19.4 s (5 s, dans
  `start_period`, non compté), puis 24.4, 29.4, 34.5, 39.5, 44.5 s. Le test de 24.4 s, **pile à 10 s**, compte déjà :
  `start_period` s'est terminé à cet instant. Cinq échecs comptés ont donc suffi au bout de 10 + 4 × 5 = 30 s, et non
  10 + 5 × 5. Règle plus juste : ≈ `start_period` + (`retries` − 1) × `interval`.
- Avec `httpx` : 5.8 s, comme prédit (premier test à 5 s, réussi ; `ui` lancée 0.5 s après).

### Réfléchir

- **Pourquoi `curl` n'est-il pas dans l'image ?** `python:3.11-slim` est une Debian réduite au minimum pour faire
  tourner Python : pas de `curl`, pas de `wget` (vérifié). On n'a ajouté que les bibliothèques Python de
  `requirements-docker.txt`. Python et `httpx` y sont, d'où le test corrigé.
- **Installer `curl` dans le Dockerfile** (`RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*`) :
  - on gagne un test court, standard et lisible, et un outil de diagnostic dans le conteneur ;
  - on perd de la place (curl et ses bibliothèques : quelques Mo), du temps de build (un `apt-get` en plus) et de la
    sécurité : un programme de plus, avec ses failles possibles et ses mises à jour à suivre. Et c'est une couche de
    plus à maintenir, pour un besoin que Python couvre déjà.
- **Dans le TP6 sans healthcheck**, `depends_on: - api` attend seulement que le conteneur `api` soit *lancé*.
  Si on ouvrait l'interface et cliquait « Prédire » avant qu'uvicorn écoute, `httpx` recevait un refus de connexion :
  l'interface affichait « API injoignable : uvicorn est-il lancé ? » ; un nouveau clic quelques secondes plus tard
  marchait. (Raisonnement, non observé ici : l'API démarre en ~ 1 s sur ce PC, avant même Streamlit, et la fenêtre est
  trop courte pour la voir à la main.) Le cas `"model_loaded": false` / 503 n'arrive pas pendant le démarrage :
  `lifespan` charge le modèle *avant* qu'uvicorn accepte les connexions.

---

## Exercice 7 · Le conteneur qui s'arrête

### Prédiction (écrite avant d'exécuter)

uvicorn installe un gestionnaire pour SIGTERM : il s'arrête proprement (« Shutting down ») et se termine avec le
code 0. Comme c'est le processus n° 1, le conteneur s'arrête avec lui.

| Cas | Le conteneur `api` après 10 s | `/health` |
|---|---|---|
| (a) sans rien ajouter | `Exited (0)`, et il le reste (pas de politique de redémarrage : `restart: "no"` par défaut) | ne répond plus |
| (b) `restart: unless-stopped` | Docker le relance tout de suite : `Up` quelques secondes, `RestartCount` = 1 | coupé ~ 1 à 2 s, puis répond |
| (c) `restart: unless-stopped` + `docker compose stop api` | `Exited (0)`, **pas** relancé : un arrêt demandé par l'utilisateur est respecté | ne répond plus |

### Exécution

Port PC 18000. Pour (b) et (c), `compose.yaml` reçoit une ligne dans le service `api` :

```diff
     env_file: .env                     # MAINTAI_API_KEY, comme au TP2
+    restart: unless-stopped            # exercice 7
```

```
######## (a) sans rien ajouter
$ docker compose up -d
$ docker compose exec api python -c "import os, signal; os.kill(1, signal.SIGTERM)"
(attente 10 s)
$ docker compose ps -a
NAME          IMAGE           COMMAND                  SERVICE   CREATED          STATUS                     PORTS
tp6-2-api-1   maintai:0.4.0   "uvicorn maintai.api…"   api       12 seconds ago   Exited (0) 9 seconds ago
$ curl localhost:18000/health
(aucune réponse, HTTP 000)
$ docker inspect tp6-2-api-1
RestartCount=0  ExitCode=0  RestartPolicy=no
$ docker compose logs api | tail -4
api-1  | INFO:     Shutting down
api-1  | INFO:     Waiting for application shutdown.
api-1  | INFO:     Application shutdown complete.
api-1  | INFO:     Finished server process [1]

######## (b) restart: unless-stopped
$ docker compose up -d
 Container tp6-2-api-1 Recreated
 Container tp6-2-api-1 Started
$ docker compose exec api python -c "import os, signal; os.kill(1, signal.SIGTERM)"
/health sans réponse pendant 1.0 s          (mesuré toutes les 0.1 s)
(attente 10 s)
$ docker compose ps -a
NAME          IMAGE           COMMAND                  SERVICE   CREATED          STATUS          PORTS
tp6-2-api-1   maintai:0.4.0   "uvicorn maintai.api…"   api       12 seconds ago   Up 9 seconds    0.0.0.0:18000->8000/tcp, [::]:18000->8000/tcp
$ curl localhost:18000/health
{"status":"ok","model_loaded":true}
$ docker inspect tp6-2-api-1 --format 'RestartCount={{.RestartCount}} …'
RestartCount=1  ExitCode=0  RestartPolicy=unless-stopped

######## (c) restart: unless-stopped + docker compose stop api
$ docker compose up -d
 Container tp6-2-api-1 Running
$ docker compose stop api
 Container tp6-2-api-1 Stopping
 Container tp6-2-api-1 Stopped
(attente 10 s)
$ docker compose ps -a
NAME          IMAGE           COMMAND                  SERVICE   CREATED          STATUS                      PORTS
tp6-2-api-1   maintai:0.4.0   "uvicorn maintai.api…"   api       28 seconds ago   Exited (0) 10 seconds ago
$ curl localhost:18000/health
curl: (7) Failed to connect to localhost port 18000 after 0 ms: Couldn't connect to server
$ docker inspect tp6-2-api-1
RestartCount=1  ExitCode=0  RestartPolicy=unless-stopped
```

Ensuite : `docker compose down`, `git restore compose.yaml`.

| Cas | Ligne `api` de `docker compose ps -a` (après 10 s) | `/health` |
|---|---|---|
| (a) | `Exited (0) 9 seconds ago` | ne répond pas |
| (b) | `Up 9 seconds` — interruption **1.0 s**, `RestartCount` = **1** | répond |
| (c) | `Exited (0) 10 seconds ago` | ne répond pas |

(En (c), `RestartCount=1` est celui du cas (b) : `up -d` a gardé le même conteneur (`Running`), le compteur n'a
pas bougé pendant (c).)

### Écart avec la prédiction

Aucun : les trois états, le code de sortie 0 et `RestartCount` = 1 sont ceux prédits ; l'interruption (1.0 s) est
dans la fourchette prévue. La commande `docker compose exec … os.kill(1, …)` elle-même se termine sans erreur
(code 0) : le signal est envoyé avant que le conteneur s'arrête.

### Réfléchir

- **Pourquoi Docker ne relance-t-il pas l'API dans le cas (c) ?** C'est le sens de `unless-stopped` : « relancer
  toujours, *sauf* si le conteneur a été arrêté volontairement » (`docker stop` / `docker compose stop`). Docker sait
  que l'arrêt vient de l'utilisateur, et non d'une panne, et le respecte (sinon on ne pourrait jamais arrêter le
  service). En (b), rien n'indique à Docker que l'arrêt était voulu : pour lui, le processus n° 1 s'est terminé, donc
  il relance. (Différence avec `restart: always` : après un redémarrage de Docker lui-même, `always` relance aussi un
  conteneur arrêté à la main, `unless-stopped` non ; non testé ici, cela aurait arrêté tous les conteneurs du PC.)
- **Pendant l'interruption du cas (b), les relevés envoyés par les machines** ne sont pas reçus : connexion refusée
  ou coupée, et aucune prédiction (ni alerte) pour ces relevés. Rien ne les garde : l'API n'a pas de file d'attente.
  Sauf si le client réessaie (`MaintaiClient` ne le fait pas aujourd'hui), ils sont perdus. Le redémarrage
  automatique *limite* la panne (1 s au lieu de « jusqu'à ce que quelqu'un s'en aperçoive », cas a), il ne l'évite pas.
- **Durée d'une livraison de nouveau modèle**, d'après mes mesures : l'entraînement se fait à côté, sans couper
  l'API (exercice 4 : elle continue de servir l'ancien modèle) ; la coupure se limite au redémarrage, **1.0 à 1.2 s**
  sans réponse (exercices 4 et 7). Avec la vérification (`/health`, puis une prédiction pour lire `model_version`),
  une livraison prend quelques secondes, dont ~ 1 s de service interrompu. Pour ne rien couper du tout, il faudrait
  deux conteneurs derrière un répartiteur de charge et les redémarrer l'un après l'autre (hors du TP).

---

## Bilan

| N° | Exercice | Fait | Prédiction |
|---|---|---|---|
| 1 | Quatre Dockerfile en panne | oui | juste (détails de messages) |
| 2 | Le cache, chronométré | oui | juste, sauf 2.7 s au lieu de < 1 s au cas 1 (requête réseau vers Docker Hub) |
| 3 | La clé dans l'image ? | oui | juste |
| 4 | Le modèle change, le conteneur non | oui | juste |
| 5 | Une image, deux API | oui | juste (+ `models_strict/` non ignoré par Git) |
| 6 | Démarré ne veut pas dire prêt | oui | juste, sauf 30.8 s au lieu de ~ 35 s |
| 7 | Le conteneur qui s'arrête | oui | juste |

[à compléter : la question à l'oral (règle 3), le jour de la séance, par le membre choisi par l'enseignant]
