# ADR 006 · Déployer une version reproductible de MaintAI

**16 décembre 2026 · Décision retenue pour le TP**

## Contexte

L’API et Streamlit doivent fonctionner sur un poste équipé de Docker Compose. Le modèle dépend des versions des bibliothèques et des données utilisées pour son entraînement. Un changement de code doit pouvoir être annulé sans réentraîner.

## Décision

1. Sur un tag de version, la CI entraîne et teste le projet, conserve `maintai-modele` et publie l’image sur GHCR après validation. Consigner ensemble le commit, le tag, le digest de l’image et l’identifiant du run. Conserver une copie des artefacts avant leur expiration.
2. Sur le poste cible, télécharger l’image et extraire les dossiers `models/` et `data/` du même run à côté de `deploy/compose.yaml`. Définir `MAINTAI_IMAGE` et la clé dans un fichier `.env` local. Monter le modèle et les données en lecture seule. Conserver les journaux séparément.
3. Valider avec `docker compose config -q`, puis `docker compose pull` et `docker compose up -d`. Vérifier `docker compose ps`, la version dans `/docs`, `model_loaded` dans `/health`, une prédiction authentifiée et l’accès à Streamlit depuis un autre poste.

## Retour arrière et coût

En cas d’échec, rétablir la référence précédente dans `.env` et restaurer son artefact si celui-ci a changé. Recréer les services, répéter les contrôles et conserver les journaux pour le diagnostic. Précharger l’image précédente limite la coupure.

Cette solution évite une installation Python sur le poste cible. Elle impose de conserver deux versions compatibles, de gérer les secrets localement et de coordonner la copie des fichiers. Une recréation sur un seul poste peut interrompre brièvement le service. Un déploiement automatisé serait utile si les mises à jour devenaient fréquentes.
