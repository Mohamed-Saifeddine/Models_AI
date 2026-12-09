# ADR 005 : Livrer MaintAI dans une image Docker

Date : 25/11/2026 · Auteurs : Groupe TP6

## Contexte
MaintAI dépend d'une version précise de Python, des bibliothèques et du modèle entraîné. Nous devons pouvoir démarrer l'API et l'interface de manière reproductible sur le poste de développement et sur un serveur, sans installer les outils d'entraînement dans l'environnement de production.

## Options étudiées
1. **Exécuter directement sur l'hôte** : simple en développement, mais sensible aux versions, aux dépendances installées et à l'environnement.
2. **Créer une image Docker générale, avec données, modèle et clés ajoutés au lancement** : reproductible, isolée et compatible avec tous les environnements Docker.

## Décision
Nous livrons l'application et ses dépendances dans une image basée sur `python:3.11-slim`, tandis que les données, le modèle et la clé API sont montés ou injectés au démarrage avec Docker Compose. Cette séparation évite d'intégrer les secrets et les artefacts locaux dans l'image.

## Conséquences
L'image peut être reconstruite rapidement grâce au cache des dépendances, mais elle ne démarre pas correctement sans un volume contenant le modèle et une clé API valide. Les données et les fichiers de suivi restent hors de l'image et doivent être fournis par l'environnement d'exécution.
