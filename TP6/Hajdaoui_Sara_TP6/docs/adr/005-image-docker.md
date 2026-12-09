# ADR 005 : le modèle arrive par un volume, l'image ne porte que le code et ses bibliothèques

Date : 09/12/2026 · Auteurs : Mohamed Saifeddine, Sara Hajdaoui, Marwa Khabarate, Ilyass Edhoum

## Contexte
MaintAI doit tourner sur un serveur où personne ne prépare de `.venv` : on l'emballe dans une image Docker (`maintai:0.4.0`).
Il faut décider ce qui entre dans l'image et ce qui arrive au lancement, sachant que le modèle change plus souvent que le code
(nouveaux réglages au TP5, nouveau seuil), que les données sont lourdes et versionnées par DVC, et que la clé API est un secret.

## Options étudiées

**Décision 1 : où est le modèle ?**

1. **Modèle dans l'image** (`COPY models ./models`)
   - Gain : l'image est autonome, une seule chose à livrer ; image = code + modèle, donc la version du modèle est figée avec le tag.
   - Perte : chaque nouveau modèle oblige à reconstruire et republier l'image ; un même code ne peut pas servir deux modèles
     (exercice 5 : deux API, deux seuils, une seule image) ; le modèle part avec l'image partout où elle est publiée.
2. **Modèle par un volume** (`-v ./models:/app/models:ro`, `volumes:` dans `compose.yaml`) — *retenue*
   - Gain : on livre un modèle sans reconstruire l'image ; la même image sert plusieurs modèles ; le modèle reste un
     artefact à part, tracé par MLflow (TP5). `:ro` : le conteneur ne peut pas modifier le modèle.
   - Perte : l'image seule ne suffit pas, il faut aussi le dossier `models/` au bon endroit ; si le volume manque, l'API
     démarre quand même mais répond `"model_loaded": false` puis 503 (piège 1 du TP6, observé) ; il faut redémarrer
     l'API pour qu'elle relise le modèle (le chargement se fait une fois, dans `lifespan`).

**Décision 2 : ce que `.dockerignore` laisse dehors**

| Laissé dehors | Pourquoi |
|---|---|
| `.env` | le secret : une image se partage (registre, séance 9), une clé dedans serait lisible par tous ; elle arrive par `--env-file .env` / `env_file:` |
| `data/`, `models/` | lourds et changeants : ils arrivent par des volumes (décision 1) |
| `mlflow.db`, `mlruns/`, `.dvc/` | outils d'entraînement et de versionnement, inutiles pour servir le modèle |
| `.venv/`, `__pycache__/`, `.pytest_cache/`, `.git/`, `dist/`, `build/`, `*.egg-info/`, `tests/` | locaux au PC, compilés pour macOS/Windows, ou inutiles à l'exécution |

- Autre option : ne rien ignorer et compter sur des `COPY` précis (`COPY maintai`, `COPY ui`).
  - Gain : un fichier de moins à maintenir.
  - Perte : une seule faute (un `COPY . .`) suffit à mettre la clé et les données dans l'image ; le contexte de build envoyé
    au moteur grossit (`.venv`, données). Les deux protections ensemble demandent **deux** erreurs pour que la clé fuie
    (exercice 3).

## Décision
L'image contient Python 3.11-slim, les bibliothèques figées de `requirements-docker.txt` et le code (`maintai/`, `ui/`).
Le modèle et les données arrivent au lancement par des volumes en lecture seule ; la clé par `--env-file .env`.
Raison principale : le modèle change sans que le code change (TP5) — une nouvelle livraison de modèle ne doit pas
demander de reconstruire l'image, et un secret ne doit jamais entrer dans un objet qu'on peut partager.

## Conséquences
- Facilite : livrer un nouveau modèle = remplacer `models/` puis redémarrer l'API (`docker compose restart api`) ;
  plusieurs API avec des modèles différents à partir d'une seule image ; image publiable sans secret.
- Rend plus difficile : le déploiement doit fournir deux choses (l'image et le dossier du modèle) et les garder
  compatibles : le modèle doit avoir été écrit par `scikit-learn==1.8.0`, la version figée dans l'image.
- À surveiller : `/health` doit renvoyer `"model_loaded": true` après chaque déploiement (sinon le volume manque) ;
  `.dockerignore` et les `COPY` à chaque modification du Dockerfile (le test `test_secrets_data_and_models_stay_out_of_the_image`
  le vérifie) ; la taille de l'image (845 Mo, dont 695 Mo de bibliothèques).
