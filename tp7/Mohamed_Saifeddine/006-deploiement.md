# ADR 006 : Déploiement de MaintAI par image Docker et artefact CI

Date : 16/12/2026 · Auteurs : Mohamed Saifeddine

## Contexte

Le PC de déploiement n'a ni Python, ni le code source du projet, ni accès au dépôt Git.
Il faut une procédure qui permette à un camarade de mettre MaintAI en service en quelques minutes,
avec la garantie que la version déployée est la même que celle qui a été testée par la CI,
et qu'un retour arrière est possible en une minute si une version introduit une régression.

## Options étudiées

1. **Image Docker publiée sur ghcr.io + artefact `maintai-modele` (modèle + données)** :
   - avantages : l'image contient uniquement le code et les bibliothèques (figées),
     elle est construite et publiée par la CI (donc testée), le modèle arrive séparément
     dans l'artefact du même run (cohérent avec l'image), aucune installation Python
     nécessaire sur le PC cible, rollback = changer une ligne du `.env` + `docker compose up -d`.
   - inconvénients : il faut Docker Desktop et un compte GitHub avec accès au package,
     le modèle n'est pas dans l'image (deux pas au lieu d'un).
2. **Copier le code source + installer Python + entraîner sur le PC cible** :
   - avantages : aucune dépendance à un registre d'images.
   - inconvénients : versions de bibliothèques non reproductibles, entraînement long,
     impossible de garantir que la version en service est celle qui a passé la CI,
     rollback complexe (il faut `git checkout` + réentraîner).

## Décision

Option 1 : image Docker publiée sur `ghcr.io/<compte>/maintai:<tag>` au moment où un tag `v*`
est poussé, et artefact `maintai-modele` (contenant `models/` et `data/sensors.csv`) téléchargé
depuis la page du run de la CI. La version en service est pilotée par la ligne `MAINTAI_IMAGE`
du fichier `.env` sur le PC de déploiement. Le retour arrière consiste à remettre l'ancien tag
dans `MAINTAI_IMAGE` et à relancer `docker compose up -d` (≈ 7 secondes mesurées).

## Conséquences

- **Facilité** : mise à jour et retour arrière en une ligne de `.env` + une commande.
- **Garantie de qualité** : seule une version qui a passé `ruff`, l'entraînement et `pytest`
  arrive dans le registre, car `needs: test` conditionne le job `image`.
- **Sécurité** : la clé API et l'image sont externes à ce qui est versionné dans Git
  (`.env` est dans `.gitignore`), le mot de passe `ghcr.io` est le `GITHUB_TOKEN` temporaire
  généré par GitHub à chaque run.
- **À surveiller** : la cohérence entre le modèle (artefact) et le code (image) — tous deux
  doivent venir du **même run** ; si la clé API fuite, régénérer et pousser un nouveau `.env` ;
  rendre le paquet ghcr.io public ou gérer les droits d'accès pour les camarades.
