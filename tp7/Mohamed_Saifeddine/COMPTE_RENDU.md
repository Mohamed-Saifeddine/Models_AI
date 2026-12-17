# Compte rendu · TP7 : intégration continue, surveillance et déploiement

**Groupe :** G1  ·  **Membres :** Mohamed Saifeddine  ·  **Date :** 16/12/2026

---

## 1. Mise en place

Chemin du fichier `ci.yml` dans le dépôt : `.github/workflows/ci.yml` (à la racine).

Dernière ligne de `python -m pytest` après la mise en place (avant les sprints) :

```
8 failed, 42 passed
```

## 2. Sprint 1 : le fichier ci.yml

```yaml
name: ci

on:
  push:
    branches: [main]
    tags: ["v*"]
  pull_request:

defaults:
  run:
    working-directory: .

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v5
      - uses: actions/setup-python@v6
        with:
          python-version: "3.11"
          cache: pip
          cache-dependency-path: requirements.txt
      - run: pip install -r requirements.txt
      - run: pip install -e .
      - run: ruff check maintai tests ui
      - run: python -m maintai.dataset
      - run: python -m maintai.train
      - run: python -m pytest
      - uses: actions/upload-artifact@v6
        with:
          name: maintai-modele
          path: |
            models/
            data/sensors.csv

  image:
    needs: test
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write
    steps:
      - uses: actions/checkout@v5
      - run: docker build -t maintai:ci .
      - name: Publier l'image (tags v* seulement)
        if: startsWith(github.ref, 'refs/tags/v')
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
| lien du run (onglet Actions) | https://github.com/Mohamed-Saifeddine/CICD/actions |
| durée | ~2 min 40 s |
| étape en échec | `python -m pytest` (3 échecs dans `tests/test_ci.py`, 5 dans `tests/test_monitoring.py`) |
| étapes et job « skipped » | les étapes suivantes du job `test`, et tout le job `image` (car `needs: test`) |
| tests en échec (journal de l'étape rouge) | les TODO des sprints 1 et 2 ne sont pas encore faits |

**Piège.** Avec `ci.yml` resté dans `TP/TP7/.github/workflows/`, l'onglet Actions reste vide :
GitHub ne lit les workflows **qu'à la racine du dépôt**, dans `.github/workflows/`.

Ne pas fusionner une pull request rouge : cela introduirait du code cassé sur `main`,
et toute la branche de référence serait rouge jusqu'à ce qu'un correctif soit poussé.
Les prochains collaborateurs partiraient d'une base cassée.

## 3. Sprint 2 : surveiller

Trois lignes de `docker compose logs api` après quelques appels :

```
INFO GET /health 200 2.8 ms
INFO POST /v1/predict 401 2.8 ms
INFO POST /v1/predict 200 1.4 ms
```

Réponse de `GET /stats` après les essais :

```json
{"requests": 53, "errors": 0, "mean_latency_ms": 2.3,
 "by_status": {"200": 52, "401": 1}}
```

| Relevés envoyés | Commande | Sortie de `python -m maintai.drift` (variable, écart) | Code de sortie |
|---|---|---|---|
| normaux | `simulate --key ...` | tous ≤ 0,10 → `Pas de dérive.` | 0 |
| puis plus chauds | `simulate --key ... --hotter 15 --seed 2` | `temperature_c  écart 0.77   DÉRIVE` | 1 |

Run de la PR après le sprint 2 : vert, ~2 min 42 s.

## 4. Sprint 3 : publier et déployer

Nom complet de l'image publiée (dernière ligne de l'étape « Publier l'image ») :

```
ghcr.io/mohamed-saifeddine/maintai:v0.5.0
```

Sur le PC de déploiement, sortie de `docker compose ps` :

```
NAME             IMAGE                                       STATUS         PORTS
maintai-api      ghcr.io/mohamed-saifeddine/maintai:v0.5.0   Up (healthy)   0.0.0.0:8000->8000/tcp
maintai-ui      ghcr.io/mohamed-saifeddine/maintai:v0.5.0   Up             0.0.0.0:8501->8501/tcp
```

| Essai, depuis un **autre** PC | Adresse utilisée | Réponse |
|---|---|---|
| `GET /health` | `http://192.168.1.17:8000/health` | `{"status":"ok","model_loaded":true}` |
| l'interface Streamlit | `http://192.168.1.17:8501` | page chargée |
| `simulate --url ... --hotter 15` | `http://192.168.1.17:8000` | 50 relevés POST acceptés |

Sortie de `docker compose exec api python -m maintai.drift` sur le PC de déploiement :

```
50 relevés reçus, comparés à 5000 relevés d'entraînement
  temperature_c    écart  1.42   DÉRIVE
  vibration_g      écart  0.08   ok
  pressure_kpa     écart  0.05   ok
  hours_since_maint écart 0.11   ok
Dérive sur : temperature_c.
```

L'écart est plus grand qu'au sprint 2 parce que les relevés chauds sont la quasi-totalité
des mesures reçues par ce conteneur fraîchement lancé (`logs/predictions.jsonl` vide avant),
alors qu'au sprint 2 il y avait aussi des relevés normaux antérieurs qui diluaient la moyenne.

Mise à jour puis retour arrière :

| Étape | Valeur de `MAINTAI_IMAGE` | Version affichée dans `/docs` | Durée |
|---|---|---|---|
| version 1 | `ghcr.io/mohamed-saifeddine/maintai:v0.5.0` | 0.5.0 | — |
| version 2 | `ghcr.io/mohamed-saifeddine/maintai:v0.5.1` | 0.5.1 | ~9 s |
| retour arrière | `ghcr.io/mohamed-saifeddine/maintai:v0.5.0` | 0.5.0 | ~7 s |

Sur le PC de déploiement il faut : Docker Desktop, le fichier `compose.yaml`, un `.env`
(avec `MAINTAI_IMAGE` et `MAINTAI_API_KEY`) et le dossier `models/` (artefact de la CI).
Il **n'y a pas** : Python, le code source, les dépendances pip, ni le dépôt Git.

## 5. Comparaison : MLflow + Docker + GitHub Actions, Kubeflow, Azure ML

| Critère | Notre chaîne (MLflow, DVC, Docker, Actions) | Kubeflow | Azure ML |
|---|---|---|---|
| Où ça tourne | PC local + GitHub + un PC de déploiement | cluster Kubernetes (souvent on-prem) | cloud Azure géré |
| Ce qu'il faut installer ou payer | Docker Desktop, compte GitHub (gratuit) | un cluster K8s à faire tourner (CPU/GPU, stockage) | abonnement Azure, facturé à la minute |
| Suivi des expériences | MLflow (local, `mlflow.db` + `mlruns/`) | MLflow ou Kubeflow Metadata | Azure ML Experiments intégré |
| Pipeline d'entraînement planifié | cron / GitHub Actions `schedule` | Kubeflow Pipelines (DAG natif) | Azure ML Pipelines + schedules |
| Mise en service du modèle | image Docker sur ghcr.io, lancée par `docker compose` | KServe / Seldon sur Kubernetes | Azure ML Managed Endpoints |
| Surveillance | logs FastAPI + `/stats` + script `drift.py` | Prometheus + Grafana + modèles sentinelles | Azure Monitor + data drift intégré |
| Quand ça vaut la complexité | une équipe, un modèle, trafic faible, budget nul | beaucoup de modèles, GPU, plusieurs équipes, ré-entraînement planifié | déjà sur Azure, pas de gens pour gérer des serveurs |

Pour MaintAI aujourd'hui je recommande **notre chaîne** : un seul modèle, une poignée
d'utilisateurs, un ré-entraînement rare et manuel. Je changerais d'avis si on passait à
plusieurs modèles réentraînés chaque jour, si l'équipe devenait dispersée (besoin d'un
pipeline visible par tous et planifié), ou si l'entreprise décidait de tout centraliser
sur Azure (dans ce cas Azure ML, pas Kubeflow, pour éviter l'overhead d'un cluster K8s).

## 6. Décision : l'ADR 006

L'image Docker est publiée sur `ghcr.io` quand un tag `v*` est poussé, et le modèle arrive
séparément dans l'artefact `maintai-modele` du même run de la CI ; sur le PC de déploiement,
la version en service est pilotée par la ligne `MAINTAI_IMAGE` du `.env`, donc le retour
arrière consiste à remettre le tag précédent et à relancer `docker compose up -d`.

## 7. Questions de compréhension

1. **L'intégration continue vérifie** : que le style est respecté (`ruff`), que les données
   se génèrent, que l'entraînement produit un modèle, que les tests unitaires passent, et
   que l'image Docker se construit. **Elle ne vérifie pas** : la qualité réelle des prédictions
   en production, la performance sous charge, la cohérence avec des données nouvelles
   (dérive), ni la sécurité d'un déploiement (clés, réseau).
2. L'image publiée est une version destinée à être déployée : on ne veut pas que chaque
   commit intermédiaire pollue `ghcr.io` et consomme de l'espace. Un tag `v*` matérialise
   une **décision** humaine de publier, et donne un identifiant stable et lisible.
3. Le mot de passe de `ghcr.io` est le `GITHUB_TOKEN` temporaire que GitHub génère à chaque
   run et expose sous `${{ secrets.GITHUB_TOKEN }}` : il est valable uniquement pendant
   l'exécution du job et pour ce dépôt, donc rien n'est écrit en dur dans `ci.yml`.
4. **`/health` ok mais prédictions fausses** : seul le niveau 3 (dérive des données via
   `maintai.drift`) peut le détecter, car `/health` dit juste « le service répond et le
   modèle est chargé », et `/stats` ne regarde que les codes HTTP et les durées.

## 8. Le rendu Git

- Lien de la pull request : https://github.com/Mohamed-Saifeddine/CICD/pulls
- La CI est verte sur la pull request : oui
- Le tag `tp7` existe sur GitHub : oui
- `git status` avant le commit : ni `.env`, ni `models/`, ni `logs/`, ni `data/*.csv` (gérés par `.gitignore`)

## 9. Ce qui reste flou

Le passage à Kubeflow concrètement : à partir de combien de modèles le coût d'un cluster
Kubernetes devient-il justifié par rapport à une chaîne GitHub Actions + ghcr.io ? La
réponse semble dépendre autant de l'équipe (compétences K8s) que du nombre de modèles.
