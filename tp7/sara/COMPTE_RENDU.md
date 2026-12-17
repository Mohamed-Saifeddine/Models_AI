# Compte rendu · TP7 : intégration continue, surveillance et déploiement

**Nom :** Sara Hajdaoui (dépôt personnel)  ·  **Dépôt :** https://github.com/Sara-hjd/maintai-tp7  ·  **Date :** 16/12/2026

> Machine : macOS (Apple Silicon), Docker Desktop 29.8, Python 3.11. Sur ce PC, les ports 8000 et 8501 sont pris
> par d'autres programmes : l'API de développement répond sur **8010**, celle du « PC de déploiement » sur **8020**
> (fichiers d'override locaux, hors dépôt). Travail individuel : le « PC de déploiement » et l'« autre PC » sont
> simulés sur la même machine, l'autre PC passant par l'adresse réseau `192.168.173.118`.

---

## 1. Mise en place (dans `TP/TP7`)

Où se trouve votre fichier `ci.yml` dans le dépôt (chemin complet depuis la racine) ?

`.github/workflows/ci.yml`, à la **racine du dépôt** (déplacé hors de `TP/TP7/.github`).

Dernière ligne de `python -m pytest` après la mise en place :

```
8 failed, 42 passed, 4 warnings in 58.29s
```

(3 échecs dans `tests/test_ci.py`, 5 dans `tests/test_monitoring.py`, comme annoncé.) Après le sprint 1 :
`5 failed, 45 passed` ; après le sprint 2 : `50 passed`.

## 2. Sprint 1 : le fichier ci.yml

Votre fichier `ci.yml` (les deux jobs) :

```yaml
jobs:
  test:
    runs-on: ubuntu-latest             # une machine Linux neuve, prêtée par GitHub
    steps:
      - uses: actions/checkout@v5      # 1. récupérer le code du commit
      - uses: actions/setup-python@v6  # 2. installer Python, comme sur nos PC
        with:
          python-version: "3.11"
          cache: pip
          cache-dependency-path: TP/TP7/requirements.txt
      - run: pip install -r requirements.txt   # 3. les bibliothèques, versions figées
      - run: pip install -e .                  #    puis le package maintai
      - run: ruff check maintai tests ui       # 4. le style et les erreurs simples
      - run: python -m maintai.dataset         # 5. les données, puis le modèle
      - run: python -m maintai.train
      - run: python -m pytest                  # 6. les tests : un seul échec et la CI est rouge
      - uses: actions/upload-artifact@v6       # 7. le modèle produit, téléchargeable depuis la page du run
        with:
          name: maintai-modele
          path: |
            TP/TP7/models/
            TP/TP7/data/sensors.csv

  image:
    needs: test                        # seulement si les tests sont verts
    runs-on: ubuntu-latest
    permissions:
      contents: read                   # lire le code
      packages: write                  # publier l'image sur ghcr.io
    steps:
      - uses: actions/checkout@v5
      - run: docker build -t maintai:ci .
      - name: Publier l'image (tags v* seulement)
        if: startsWith(github.ref, 'refs/tags/v')   # refs/tags/v0.5.0 pour un tag
        run: |
          IMAGE=ghcr.io/${GITHUB_REPOSITORY_OWNER,,}/maintai:${GITHUB_REF_NAME}
          echo "${{ secrets.GITHUB_TOKEN }}" | docker login ghcr.io -u "${{ github.actor }}" --password-stdin
          docker tag maintai:ci "$IMAGE"
          docker push "$IMAGE"
          echo "Image publiée : $IMAGE"
```

Le premier run de la pull request :

| Question | Réponse |
|---|---|
| lien du run (onglet Actions) | https://github.com/Sara-hjd/maintai-tp7/actions/runs/49850694374 (PR #1) |
| durée | 1 min 25 s |
| étape en échec | `Run python -m pytest` (job `test`) |
| étapes et job « skipped » | étape `actions/upload-artifact@v6` (pas de modèle publié) ; tout le job `image` (`needs: test`) |
| tests en échec (journal de l'étape rouge) | `5 failed, 45 passed` : `test_each_request_is_logged_with_its_status_and_duration` (StopIteration), `test_stats_count_requests_and_server_errors` (assert 0 == 0 + 3), `test_each_prediction_is_written_to_the_log` (FileNotFoundError), `test_hotter_machines_drift_on_temperature_only`, `test_drift_command_exit_code` (assert 0 == 1) |

**Piège.** Avec `ci.yml` resté dans `TP/TP7/.github/workflows/`, que montre l'onglet Actions ? Pourquoi ?

L'onglet Actions reste **vide** : aucun run. GitHub ne lit les workflows que dans `.github/workflows/` **à la racine
du dépôt** ; ailleurs, c'est un fichier YAML comme un autre. En local, `test_ci.py` le signale : 10 échecs au lieu de 8,
avec le message « déplacez le dossier .github à la racine du dépôt ».

Pourquoi ne faut-il pas fusionner une pull request rouge ?

Parce que `main` doit toujours passer les tests : c'est la branche d'où partent les tags, donc les images publiées.
Fusionner du rouge met dans `main` un code dont on sait qu'il est cassé, et chacun qui part de `main` hérite de la
panne. Le run rouge est justement le garde-fou : on corrige sur la branche, on repousse, on fusionne quand c'est vert.

## 3. Sprint 2 : surveiller

Trois lignes de `docker compose logs api` :

```
api-1  | 2026-12-16 17:06:09,696 INFO GET /health 200 6.6 ms
api-1  | 2026-12-16 17:06:09,790 INFO GET /openapi.json 200 18.5 ms
api-1  | 2026-12-16 16:58:51,141 INFO POST /v1/predict 200 3.5 ms
```

Réponse de `GET /stats` après vos essais (50 normaux + 50 chauds, plus un `/stats`) :

```
{"requests":101,"errors":0,"mean_latency_ms":2.2,"by_status":{"200":101}}
```

| Relevés envoyés | Commande | Sortie de `python -m maintai.drift` (variable, écart) | Code de sortie |
|---|---|---|---|
| normaux | `simulate --key demo-tp7` | 50 relevés : `temperature_c 0.02 ok`, `vibration_mm_s 0.06`, `load_pct 0.02`, `runtime_hours 0.12` ; « Pas de dérive. » | 0 |
| puis plus chauds | `simulate --key demo-tp7 --hotter 15 --seed 2` | 100 relevés : **`temperature_c 0.76 DÉRIVE`**, les autres ≤ 0,13 ok | 1 |

Le run de la pull request après le sprint 2 : https://github.com/Sara-hjd/maintai-tp7/actions/runs/49851081373 ,
**2 min 23 s**, **vert** (job `test` 1 min 23 s, job `image` 53 s, artefact `maintai-modele`).

## 4. Sprint 3 : publier et déployer

Le nom complet de l'image publiée (dernière ligne de l'étape « Publier l'image ») :

```
Image publiée : ghcr.io/sara-hjd/maintai:v0.5.0
```

(Run du tag : https://github.com/Sara-hjd/maintai-tp7/actions/runs/49851704153 . La première tentative a échoué sur
`error from registry: denied` au moment de créer le paquet ; relancée, elle est passée. Le paquet est lisible sans
compte : `{"name":"sara-hjd/maintai","tags":["v0.5.0"]}`.)

Sur le PC de déploiement (`~/maintai-prod` : `compose.yaml`, `.env`, `models/`, `data/` de l'artefact), sortie de `docker compose ps` :

```
NAME                 IMAGE                             COMMAND                  SERVICE   CREATED         STATUS         PORTS
maintai-prod-api-1   ghcr.io/sara-hjd/maintai:v0.5.0   "uvicorn maintai.api…"   api       4 seconds ago   Up 3 seconds   0.0.0.0:8020->8000/tcp
maintai-prod-ui-1    ghcr.io/sara-hjd/maintai:v0.5.0   "python -m streamlit…"   ui        3 seconds ago   Up 3 seconds   0.0.0.0:8521->8501/tcp
```

| Essai, depuis un **autre** PC | Adresse utilisée | Réponse |
|---|---|---|
| `GET /health` | `http://192.168.173.118:8020/health` | `{"status":"ok","model_loaded":true}` |
| l'interface Streamlit | `http://192.168.173.118:8521` | HTTP 200, page de l'interface |
| `simulate --url ... --hotter 15` | `http://192.168.173.118:8020` | `50 relevés envoyés à http://192.168.173.118:8020 : 16 alertes` |

Sortie de `docker compose exec api python -m maintai.drift` sur le PC de déploiement :

```
50 relevés reçus, comparés à 5000 relevés d'entraînement
  temperature_c    écart  1.48   DÉRIVE
  vibration_mm_s   écart  0.06   ok
  load_pct         écart  0.02   ok
  runtime_hours    écart  0.12   ok
Dérive sur : temperature_c. Vérifiez les capteurs, puis réentraînez si besoin.
```

Pourquoi l'écart de `temperature_c` est-il plus grand ici qu'au sprint 2, pour des relevés aussi chauds ?

Parce que `drift` compare la **moyenne de tout le journal** à celle de l'entraînement. Au sprint 2, le journal
contenait 50 normaux **puis** 50 chauds : la moyenne ne monte que d'environ 7,5 °C (écart ≈ 0,76). Sur le PC de
déploiement, le journal est neuf et ne contient **que** les 50 chauds : la moyenne monte de 15 °C (écart ≈ 1,5).
Mêmes relevés chauds, mais pas dilués par des relevés normaux.

Mise à jour puis retour arrière (durée : de la modification du `.env` à la première réponse de `/health`) :

| Étape | Valeur de `MAINTAI_IMAGE` | Version affichée dans `/docs` | Durée |
|---|---|---|---|
| version 1 | `ghcr.io/sara-hjd/maintai:v0.5.0` | MaintAI API **0.5.0** | 31 s (premier téléchargement) |
| version 2 | `ghcr.io/sara-hjd/maintai:v0.5.1` | MaintAI API **0.5.1** | 71 s (téléchargement de la nouvelle image) |
| retour arrière | `ghcr.io/sara-hjd/maintai:v0.5.0` | MaintAI API **0.5.0** | **4,4 s** (image déjà sur le disque) |

Remarque : ce Mac est en ARM et l'image est construite en amd64 ; `docker compose up` a d'abord échoué
(`no matching manifest for linux/arm64/v8`) ; il a fallu `platform: linux/amd64` (émulation), ce qui allonge les durées.

Que faut-il sur le PC de déploiement ? Qu'est-ce qui n'y est **pas** ?

**Il faut :** Docker ; `compose.yaml` (copié de `deploy/`) ; un `.env` écrit à la main (`MAINTAI_IMAGE`, la clé
`MAINTAI_API_KEY`) ; `models/` et `data/` de l'artefact `maintai-modele` **du même run** que l'image ; un accès à ghcr.io.
**Il n'y a pas :** Python, le code source, `requirements.txt`, Git, les tests, MLflow ou DVC. Le code arrive dans l'image ;
le modèle et la clé arrivent au lancement (volumes, `env_file`).

## 5. Comparaison : MLflow + Docker + GitHub Actions, Kubeflow, Azure ML

| Critère | Notre chaîne (MLflow, DVC, Docker, Actions) | Kubeflow | Azure ML |
|---|---|---|---|
| Où ça tourne | nos PC + les machines prêtées par GitHub ; l'API sur un PC avec Docker | un cluster Kubernetes (chez soi ou dans un cloud) | le cloud Microsoft (Azure) |
| Ce qu'il faut installer ou payer | rien de payant : outils libres, Actions et ghcr.io gratuits pour un dépôt public | installer et maintenir Kubernetes + Kubeflow ; des machines (GPU) ; une équipe pour l'exploiter | un abonnement Azure ; on paie le calcul à la minute et le stockage ; rien à installer |
| Suivi des expériences | MLflow (`mlflow ui`), local, un fichier `mlflow.db` | Kubeflow Pipelines garde les exécutions et artefacts ; souvent couplé à MLflow | intégré (jobs, métriques, registre de modèles ; compatible MLflow) |
| Pipeline d'entraînement planifié | à la main ou par un `schedule:` dans GitHub Actions (petites machines, 6 h max) | son point fort : pipelines `@dsl.pipeline` en conteneurs, planifiés, sur le cluster | pipelines et jobs planifiés sur des « compute clusters » gérés |
| Mise en service du modèle | image Docker publiée par tag, `docker compose up -d` sur un PC ; retour arrière par le `.env` | KServe : service sur Kubernetes, mise à l'échelle, versions en parallèle | « managed online endpoints » : déploiement, mise à l'échelle et répartition du trafic entre versions |
| Surveillance | `/health`, journal, `/stats`, `drift` maison, lancés à la main | Prometheus/Grafana à monter soi-même ; outils de dérive à ajouter | intégrée : métriques des endpoints, alertes, surveillance de dérive des données |
| Quand ça vaut la complexité | un modèle, une petite équipe, peu de trafic : **aujourd'hui** | beaucoup de modèles, réentraînements fréquents, gros volumes, GPU partagés, une équipe plateforme | l'entreprise est déjà sur Azure, on veut du géré sans administrer de serveurs |

Pour MaintAI aujourd'hui, que recommandez-vous, et à partir de quand changeriez-vous d'avis ?

**Garder notre chaîne.** Un modèle léger (régression logistique, quelques ms par prédiction), un PC de déploiement,
une équipe de quelques personnes : tout est gratuit, compris par toute l'équipe, et le retour arrière prend 5 s.
Je changerais d'avis : vers **Azure ML** si MaintAI passait en production pour un client déjà sur Azure, avec des
exigences de disponibilité (plusieurs instances, trafic réparti) et une surveillance qu'on ne veut plus coder ; vers
**Kubeflow** si l'on avait des dizaines de modèles (un par type de machine), réentraînés chaque semaine sur de gros
volumes, avec une équipe capable d'exploiter Kubernetes.

## 6. Décision : l'ADR 006

Dans `docs/adr/006-deploiement.md` : comment l'image et le modèle arrivent sur le PC de déploiement, et comment revenir en arrière. Résumez en deux phrases :

La CI publie l'image sur ghcr.io pour chaque tag `v*`, seulement si les tests sont verts, et le PC de déploiement la
télécharge (`MAINTAI_IMAGE` dans `.env`) avec le modèle de l'artefact `maintai-modele` du même run, monté en lecture
seule. Pour revenir en arrière, on remet l'ancien tag dans `MAINTAI_IMAGE` puis `docker compose up -d` : 4,4 s mesurées.

## 7. Questions de compréhension

1. Intégration continue : que vérifie-t-elle, et que ne vérifie-t-elle pas ?
   Elle vérifie, sur une machine neuve, que le code **s'installe** avec les versions figées, respecte le style
   (`ruff`), que les données et le modèle **se reproduisent**, que les **50 tests passent** et que l'image **se
   construit**. Elle ne vérifie pas que l'image **démarre** et répond (aucun test ne lance la commande du Dockerfile :
   voir l'exercice 5), ni le déploiement réel (réseau, `.env`, architecture ARM/amd64), ni la **qualité des
   prédictions** sur les données réelles, ni la dérive : uniquement ce que les tests décrivent.
2. Pourquoi l'image n'est-elle publiée que pour un tag `v*`, et pas à chaque push ?
   Parce qu'une image publiée est une **version** qu'on peut déployer : elle doit avoir un nom stable et choisi
   (`v0.5.0`), venir de `main` après revue, et ne pas changer ensuite. À chaque push, on remplirait le registre
   d'images de travail sans nom parlant, et on ne saurait plus laquelle déployer ou à laquelle revenir.
3. Le mot de passe de ghcr.io n'apparaît nulle part dans `ci.yml`. D'où vient-il ?
   De `secrets.GITHUB_TOKEN` : un jeton **temporaire** que GitHub crée pour chaque run et qui expire à sa fin. Ses
   droits sont ceux de `permissions:` (ici `packages: write`). GitHub masque sa valeur dans les journaux.
4. `/health` répond `ok` mais les prédictions sont fausses. Lequel des trois niveaux de surveillance peut le voir ?
   Le **niveau 3, le modèle** : le journal des prédictions et `python -m maintai.drift`. `/health` dit seulement que le
   service répond, `/stats` que les requêtes aboutissent vite et sans 5xx. Seule la comparaison des entrées reçues aux
   données d'entraînement montre que le monde a changé (exemple : capteur de vibration décalé, exercice 8).

## 8. Le rendu Git

- Lien de la pull request : https://github.com/Sara-hjd/maintai-tp7/pull/3 (compte rendu et ADR 006) ; avant elle,
  PR #1 (sprints 1 et 2) et PR #2 (version 0.5.1), fusionnées vertes.
- La CI est verte sur la pull request : oui
- Le tag `tp7` existe sur GitHub : oui (posé après la fusion de la PR #3)
- `git status` avant le commit : `.env`, `models/`, `logs/` ou `data/*.csv` apparaissaient-ils ? non (ils sont dans `.gitignore`)

## 9. Ce qui reste flou

- Comment livrer image et modèle **ensemble** sans les mettre dans la même image (registre de modèles MLflow ? image
  « modèle » séparée ?) : aujourd'hui, rien n'empêche de monter le modèle d'un autre run.
- Comment faire une mise à jour **sans coupure** (deux conteneurs et un répartiteur ?) avec Docker Compose seul.
- Le refus `denied` au premier push vers ghcr.io, passé à la relance : lié à la création du paquet ?
