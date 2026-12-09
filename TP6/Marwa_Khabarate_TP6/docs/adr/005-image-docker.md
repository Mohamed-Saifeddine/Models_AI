# ADR 005 — Périmètre de l’image Docker de MaintAI

**Date** 9 décembre 2026 · **Autrice** Marwa Khabarate · **Groupe** G1

## Contexte

MaintAI doit fonctionner sur une machine équipée de Docker sans installation Python locale. Le code, le modèle et les relevés évoluent à des rythmes différents. L’image doit pouvoir circuler sans exposer la clé API.

## Options étudiées

1. **Inclure le modèle et les données dans l’image.** Le déploiement est autonome et le tag identifie un ensemble figé. Chaque réentraînement ou changement de données impose une reconstruction et une nouvelle distribution de l’image. L’image grossit et les données sont accessibles à quiconque peut télécharger ses couches.
2. **Monter le modèle et les données au démarrage.** L’image est réutilisable et les artefacts se remplacent indépendamment du code. Le déploiement doit fournir les deux dossiers et sélectionner des artefacts compatibles avec les bibliothèques de l’image.

## Décision

L’image `maintai:0.4.0` contient Python 3.11, les dépendances d’exécution figées, l’API et l’interface. Compose monte `models/` dans l’API et `data/` dans Streamlit en lecture seule. Le déploiement fournit la clé à l’API par `.env`, en dehors du contexte de build.

Le `.dockerignore` exclut notamment `data/`, `models/`, `.env`, `mlflow.db`, `mlruns/`, `.dvc/`, `.venv/`, `.git/`, les caches, les tests et les journaux de preuve. Les inclure rendrait ces fichiers disponibles pendant le build, ce qui pourrait faciliter certaines opérations de diagnostic mais augmenterait le volume à transférer et le risque de copie accidentelle. MLflow, DVC et les tests restent disponibles dans l’environnement de développement.

## Conséquences

- Un nouvel artefact modèle compatible se déploie en remplaçant les fichiers montés, puis en redémarrant l’API pour recharger le modèle.
- Le serveur doit disposer de la version attendue des fichiers modèle et des données. La version de scikit-learn inscrite dans `model_info.json` permet de comparer l’environnement d’entraînement à l’environnement d’exécution.
- L’API expose `model_loaded` sur `/health`. Une prédiction authentifiée renvoie HTTP 503 tant que le modèle est absent.
