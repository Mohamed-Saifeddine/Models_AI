# TP7 · Intégration continue, surveillance et déploiement
16 décembre 2026 · Marwa Khabarate · Groupe G1

## Organisation de la remise

Les cinq fichiers de ce dossier sont les livrables du TP de Marwa Khabarate, groupe G1. Les essais cités dans ce compte rendu ont été exécutés dans le dépôt de test MaintAI.

| Fichier remis | Emplacement dans le projet complet |
|---|---|
| main.py | TP/TP7/maintai/api/main.py |
| verif.py | TP/TP7/verif.py |
| ci.yml | .github/workflows/ci.yml à la racine du dépôt |
| 006-deploiement.md | TP/TP7/docs/adr/006-deploiement.md |
| COMPTE_RENDU.md | TP/TP7/COMPTE_RENDU.md |

Les scripts utilisent le paquet MaintAI et le workflow attend le projet complet dans TP/TP7. Les liens vers les journaux GitHub du dépôt de test nécessitent un accès à ce dépôt.

## 1. Mise en place
Dépôt local, projet dans `TP/TP7`, workflow dans `.github/workflows/ci.yml`. Environnement Python 3.12 local, Python 3.11 dans la CI.

```text
python -m pytest
8 failed, 42 passed, 4 warnings in 12.25s
```

[Exécution du projet de départ](https://github.com/marwa-khabarate/tp7/actions/runs/49855937489).

## 2. Sprint 1 · Intégration continue

```yaml
# Intégration continue de MaintAI (TP7).
# GitHub ne lit ce fichier qu'à la racine du dépôt : .github/workflows/ci.yml
# À chaque push sur main et à chaque pull request : lint, entraînement, tests, image Docker.
# À chaque tag v* (v0.5.0, v0.5.1...) : l'image est en plus publiée sur ghcr.io.

name: ci

on:
  push:
    branches: [main]
    tags: ["v*"]
  pull_request:

defaults:
  run:
    working-directory: TP/TP7          # le projet est dans ce dossier du dépôt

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
      - run: python -m pip install -r requirements.txt
      - run: python -m pip install -e .
      - run: ruff check maintai tests ui
      - run: python -m maintai.dataset
      - run: python -m maintai.train
      - run: python -m pytest
      - uses: actions/upload-artifact@v6       # 7. le modèle produit, téléchargeable depuis la page du run
        with:
          name: maintai-modele
          path: |
            TP/TP7/models/
            TP/TP7/data/sensors.csv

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

| Contrôle | Résultat |
|---|---|
| Lien et durée GitHub | [Premier run](https://github.com/marwa-khabarate/tp7/actions/runs/49850107595). Job test en 1 min 33 s. Pytest a terminé avec 5 échecs de surveillance et 45 tests réussis. |
| Étape en échec | python -m pytest |
| Étapes qui seraient ignorées | Envoi de l’artefact puis job image complet car needs exige la réussite de test |

```text
FAILED tests/test_monitoring.py::test_each_request_is_logged_with_its_status_and_duration
FAILED tests/test_monitoring.py::test_stats_count_requests_and_server_errors
FAILED tests/test_monitoring.py::test_each_prediction_is_written_to_the_log
FAILED tests/test_monitoring.py::test_hotter_machines_drift_on_temperature_only
FAILED tests/test_monitoring.py::test_drift_command_exit_code
5 failed, 45 passed, 4 warnings in 14.65s
```
GitHub ne découvre aucun nouveau workflow dans un sous-dossier TP/TP7/.github. Seul le dossier .github/workflows à la racine est lu. Fusionner avec ces échecs laisserait passer une API incapable de signaler la dérive attendue.

## 3. Sprint 2 · Surveillance

```text
ruff check maintai tests ui
All checks passed!
python -m pytest · GitHub Actions
50 passed, 4 warnings in 8.75s
```

Extrait du journal Uvicorn local. Le moteur Docker de ce PC refuse les connexions du terminal. Le [run du sprint 2](https://github.com/marwa-khabarate/tp7/actions/runs/49850690267) a validé les 50 tests. Le job test a duré 1 min 17 s et le job image 1 min 08 s.

```text
2026-12-16 15:54:05,065 INFO GET /health 200 28.1 ms
2026-12-16 15:54:05,291 INFO GET /openapi.json 200 94.1 ms
2026-12-16 15:54:22,570 INFO POST /v1/predict 200 170.6 ms
```

Commandes successives avec la clé en variable d’environnement. Le dernier dictionnaire est la réponse de GET /stats. Cette requête est comptabilisée après la construction de sa réponse.

```text
python -m maintai.simulate
python -m maintai.drift
python -m maintai.simulate --hotter 15 --seed 2
python -m maintai.drift
curl http://127.0.0.1:8017/stats

sprint2 http://127.0.0.1:8017 0.5.0 {'status': 'ok', 'model_loaded': True} 90.17 s
50 relevés envoyés à http://127.0.0.1:8017 : 10 alertes
50 relevés reçus, comparés à 5000 relevés d'entraînement
  temperature_c    écart  0.02   ok
  vibration_mm_s   écart  0.06   ok
  load_pct         écart  0.02   ok
  runtime_hours    écart  0.12   ok
Pas de dérive.
drift => code 0
50 relevés envoyés à http://127.0.0.1:8017 : 19 alertes
100 relevés reçus, comparés à 5000 relevés d'entraînement
  temperature_c    écart  0.76   DÉRIVE
  vibration_mm_s   écart  0.03   ok
  load_pct         écart  0.04   ok
  runtime_hours    écart  0.13   ok
Dérive sur : temperature_c. Vérifiez les capteurs, puis réentraînez si besoin.
drift => code 1
{'requests': 102, 'errors': 0, 'mean_latency_ms': 32.3, 'by_status': {'200': 102}}
```

## 4. Sprint 3 · Déployer et revenir en arrière

Image `ghcr.io/marwa-khabarate/maintai:v0.5.0` publiée dans GHCR. [Run du tag v0.5.0](https://github.com/marwa-khabarate/tp7/actions/runs/49851417279). Aucun second PC connecté. Les essais ci-dessous utilisent des processus Uvicorn distincts sur la boucle locale. Chaque durée va du lancement du processus à la première réponse de /health. La version vient de /openapi.json, utilisé par /docs.

```text
docker compose ps
permission denied while trying to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine

python -m maintai.simulate --hotter 15
python -m maintai.drift
sprint3 http://127.0.0.1:8017 0.5.0 {'status': 'ok', 'model_loaded': True} 83.83 s
50 relevés envoyés à http://127.0.0.1:8017 : 16 alertes
50 relevés reçus, comparés à 5000 relevés d'entraînement
  temperature_c    écart  1.48   DÉRIVE
  vibration_mm_s   écart  0.06   ok
  load_pct         écart  0.02   ok
  runtime_hours    écart  0.12   ok
Dérive sur : temperature_c. Vérifiez les capteurs, puis réentraînez si besoin.
drift => code 1
maj http://127.0.0.1:8017 0.5.1 {'status': 'ok', 'model_loaded': True} 76.97 s
retour http://127.0.0.1:8017 0.5.0 {'status': 'ok', 'model_loaded': True} 109.16 s
```

Le journal neuf ne contient que des machines plus chaudes. Au sprint 2, les 50 relevés normaux divisent approximativement par deux le déplacement moyen des 50 suivants. Les graines diffèrent aussi.

Sur le poste cible, choisir successivement les tags v0.5.0, v0.5.1 puis v0.5.0 dans MAINTAI_IMAGE. Il faut Docker avec Compose, le fichier de déploiement, le .env local, le modèle et les données du run. Le code, Python et les dépendances de service arrivent dans l’image. Aucun entraînement sur le poste.

Streamlit local a affiché 5 000 relevés, un taux de panne de 13,6 % et une moyenne de 59,8 °C. Une prédiction authentifiée sur le relevé de démonstration renvoie 0,9475 et une alerte.

### Vérification avec Docker Compose dans GitHub Actions

Le [run Compose](https://github.com/marwa-khabarate/tp7/actions/runs/49853314662) a téléchargé les deux images GHCR et l’artefact du tag v0.5.0. Le runner a lancé l’API et Streamlit, injecté les relevés chauds, mis à jour le service et vérifié le retour arrière.

| Étape | Version dans /docs | Durée mesurée jusqu’à /health |
|---|---|---|
| Déploiement | 0.5.0 | 13 s |
| Mise à jour | 0.5.1 | 4 s |
| Retour arrière | 0.5.0 | 4 s |

La mesure a été faite sur un runner GitHub. Un essai depuis un autre PC physique reste à réaliser.

```text
{'status': 'ok', 'model_loaded': True}
Version 0.5.0
Temps de démarrage pour v0.5.0 · 13 s
deploy-api-1   ghcr.io/marwa-khabarate/maintai:v0.5.0   "uvicorn maintai.api…"   api       11 seconds ago   Up 2 seconds   0.0.0.0:8000->8000/tcp, [::]:8000->8000/tcp
deploy-ui-1    ghcr.io/marwa-khabarate/maintai:v0.5.0   "python -m streamlit…"   ui        3 seconds ago    Up 2 seconds   8000/tcp, 0.0.0.0:8501->8501/tcp, [::]:8501->8501/tcp
Interface Streamlit · HTTP 200
  temperature_c    écart  1.48   DÉRIVE
{'status': 'ok', 'model_loaded': True}
Version 0.5.1
Temps de démarrage pour v0.5.1 · 4 s
deploy-api-1   ghcr.io/marwa-khabarate/maintai:v0.5.1   "uvicorn maintai.api…"   api       4 seconds ago   Up 2 seconds   0.0.0.0:8000->8000/tcp, [::]:8000->8000/tcp
deploy-ui-1    ghcr.io/marwa-khabarate/maintai:v0.5.1   "python -m streamlit…"   ui        3 seconds ago   Up 2 seconds   8000/tcp, 0.0.0.0:8501->8501/tcp, [::]:8501->8501/tcp
Interface Streamlit · HTTP 200
{'status': 'ok', 'model_loaded': True}
Version 0.5.0
Temps de démarrage pour v0.5.0 · 4 s
deploy-api-1   ghcr.io/marwa-khabarate/maintai:v0.5.0   "uvicorn maintai.api…"   api       4 seconds ago   Up 2 seconds   0.0.0.0:8000->8000/tcp, [::]:8000->8000/tcp
deploy-ui-1    ghcr.io/marwa-khabarate/maintai:v0.5.0   "python -m streamlit…"   ui        3 seconds ago   Up 2 seconds   8000/tcp, 0.0.0.0:8501->8501/tcp, [::]:8501->8501/tcp
Interface Streamlit · HTTP 200
```

## 5. Comparer les plateformes

| Critère | MaintAI | Kubeflow | Azure Machine Learning |
|---|---|---|---|
| Exécution | PC et runners GitHub | Cluster Kubernetes | Espace de travail Azure et ressources de calcul |
| Coût | Docker, stockage DVC, minutes CI | Administration, calcul et stockage du cluster | Calcul, stockage et services Azure consommés |
| Expériences | MLflow et empreinte des données | Expériences et runs de Pipelines | Runs et suivi MLflow |
| Planification | Ajouter schedule à Actions | Runs récurrents de Pipelines | Planification de jobs |
| Service | FastAPI derrière Compose | Service d’inférence avec KServe | Points de terminaison en ligne ou batch |
| Surveillance | Logs, stats et dérive par script | Métriques du cluster et contrôles métier à intégrer | Surveillance du modèle et alertes configurables |
| Usage adapté | Petite équipe, modèle unique | Plusieurs équipes sur un cluster existant | Exploitation gérée et gouvernance Azure |

Conserver la chaîne actuelle pour un modèle et un poste. Automatiser d’abord les contrôles de démarrage et de dérive. Réévaluer si plusieurs équipes partagent des GPU ou si le service doit être disponible en continu avec une gouvernance centralisée.

Sources · [Kubeflow](https://www.kubeflow.org/docs/components/) · [Azure ML](https://learn.microsoft.com/en-us/azure/machine-learning/overview-what-is-azure-machine-learning?view=azureml-api-2) · [Surveillance Azure](https://learn.microsoft.com/en-us/azure/machine-learning/concept-model-monitoring?view=azureml-api-2)

## 6. [ADR 006](006-deploiement.md)
Associer l’image GHCR au modèle et aux données issus du même run. Pour revenir en arrière, restaurer le couple précédent puis recréer et contrôler les services.

## 7. Compréhension
1. **CI.** Une machine neuve installe le projet, vérifie le style, entraîne, exécute les tests et construit l’image. Ces contrôles ne garantissent ni l’accès au poste cible, ni la justesse des prédictions futures.
2. **Tags.** Une version identifiée permet de déployer et de restaurer un état précis. Les commits ordinaires restent testés sans encombrer le registre.
3. **Authentification.** GitHub fournit au job un jeton temporaire GITHUB_TOKEN. Le job image peut lire le dépôt et écrire dans le registre. Le secret arrive par l’entrée standard.
4. **Qualité.** Le troisième niveau surveille les entrées du modèle. Une dérive est un signal indirect. Pour confirmer une dégradation il faut comparer les prédictions aux pannes observées, par exemple via le rappel et la précision. Un HTTP 200 ne mesure pas cette qualité.

## 8. Git
[Pull request TP7](https://github.com/marwa-khabarate/tp7/pull/1). Dépôt de test privé marwa-khabarate/tp7. Pull request fusionnée. Tags tp7 et v0.5.0 présents sur GitHub. Le contrôle avant commit exclut .env, models/, logs/ et data/*.csv.

## 9. Point à vérifier
La durée réelle de coupure et l’accès réseau depuis un autre poste restent à mesurer sur Docker Compose.

## Vérification depuis le terminal

Lancer python verif.py dans TP/TP7 lorsque l’API tourne, avec la même clé et le même dossier de journaux. Le script affiche /health, envoie les relevés, contrôle les compteurs de /stats et appelle maintai.drift. Le code 0 indique une absence de dérive, le code 1 une dérive détectée et le code 2 une vérification incomplète.

Sur un journal neuf, exécuter une série normale puis python verif.py --hotter 15 --seed 2 --last 50. Les sorties enregistrées se trouvent dans SORTIES_TERMINAL.txt.

Contrôle exécuté sur 100 prédictions. Les 50 normales donnent 0,02 écart-type et un code 0. Les 50 chaudes donnent 1,54 sur la fenêtre récente et un code 1. Le middleware enregistre 107 réponses HTTP 200, avec les contrôles intermédiaires, et aucune erreur 5xx.
