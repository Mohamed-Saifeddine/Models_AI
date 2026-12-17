# ADR 006 : déployer MaintAI par une image publiée sur ghcr.io et un compose.yaml

Date : 16/12/2026 · Auteur : Sara Hajdaoui

## Contexte
Le chef de projet veut que la version en service soit une version **testée**, et qu'on puisse la remplacer par la
précédente **en une minute**. Le PC de déploiement n'a ni Python, ni le code : seulement Docker.

## Options étudiées
1. **Copier le code et construire l'image sur le PC de déploiement** (`docker compose up --build`) :
   simple, mais l'image en service n'est pas celle que la CI a testée, il faut le code et Internet pour `pip`,
   et revenir en arrière veut dire reconstruire une ancienne version.
2. **La CI publie une image par tag `v*` sur ghcr.io ; le PC la télécharge** (`deploy/compose.yaml`, `.env`) :
   l'image en service est exactement celle construite après des tests verts ; une version = un tag immuable ;
   mais il faut un registre, des droits de publication, et un modèle livré à part.
3. **Un service géré (Azure ML, Kubernetes)** : mises à jour progressives, mais un coût et une complexité hors de
   proportion pour une API et un modèle.

## Décision
Option 2. **L'image** est construite et publiée par GitHub Actions, seulement pour un tag `v*` et seulement si le
job `test` est vert (`needs: test`) ; le mot de passe est le `GITHUB_TOKEN` temporaire du run, jamais écrit.
**Le modèle** (`models/`, `data/sensors.csv`) est l'artefact `maintai-modele` du **même run**, téléchargé et monté
en lecture seule (`./models:/app/models:ro`) : il n'est pas dans l'image. **La version en service** est une ligne du
`.env` : `MAINTAI_IMAGE=ghcr.io/sara-hjd/maintai:v0.5.1`.

**Retour arrière :** remettre l'ancien tag dans `MAINTAI_IMAGE`, puis `docker compose up -d`. Mesuré : **4,4 s**
jusqu'à la première réponse de `/health` (l'ancienne image est déjà sur le disque).

## Conséquences
- Facilite : savoir ce qui tourne (`docker compose ps`, titre de `/docs`) ; revenir en arrière en quelques secondes ;
  déployer sur une machine sans Python.
- Coûte : la première installation d'une version télécharge l'image (71 s mesurées pour `v0.5.1` sur un Mac ARM,
  émulation amd64 comprise) ; l'image et le modèle voyagent séparément, il faut garder **le modèle du même run** que
  l'image ; le `.env` et la clé sont recopiés à la main sur chaque machine.
- À surveiller : l'image est construite pour **amd64** ; une machine ARM l'émule (plus lent) ou demande une image
  multi-plateforme. Le service est coupé quelques secondes pendant `docker compose up -d` (pas de bascule progressive).
