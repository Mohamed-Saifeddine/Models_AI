# Audit M7 — Sécurité de MaintAI

Marwa Khabarate · G1 · TP9 · 30/12/2026

Les preuves renvoient au projet complet utilisé pour les [102 tests locaux](docs/tests-102.png). Les quatre modules modifiés sont joints au [compte rendu](COMPTE_RENDU.md).

| Domaine | État | Preuve et suite à donner |
|---|---|---|
| Authentification | À corriger | `maintai/api/security.py` reconnaît deux clés distinctes, une par rôle. Sans clé, la requête renvoie 401. Deux applications utilisant le même rôle partagent la même clé. Il faut une clé révocable par application pour les distinguer. |
| Autorisation | OK | La réindexation renvoie [403 au technicien](docs/reindex-403.png) et [200 à l’administrateur](docs/reindex-200.png). Dans `chercher`, les extraits du contrat sont exclus avant la sélection des passages transmis au modèle. |
| Secrets | À corriger | Les deux valeurs d’exemple ont été remplacées dans `.env`. Les règles de `.gitignore` et `.dockerignore` excluent ce fichier. Le Dockerfile ne le copie pas. Le rendu exclut les fichiers de configuration secrets. L’historique complet du dépôt partagé reste à contrôler. |
| Entrées | OK | Dans `maintai/api/schemas.py`, Pydantic borne les quatre mesures et refuse les champs inconnus. Les questions acceptent 3 à 500 caractères et les incidents 3 à 1 000. La question de 600 caractères a donné 422. |
| Protection des données | OK | `maintai/dataset.py` génère les relevés fictifs. Dans `maintai/api/main.py`, le journal applicatif conserve méthode, chemin, statut et durée. `maintai/monitoring.py` enregistre l’heure, les mesures et le résultat de prédiction. Ces fonctions ne consignent ni clés ni questions. |
| Dépendances et modèles | À corriger | Les dépendances directes sont figées dans les deux fichiers requirements. Le montage de modèles est en lecture seule dans `compose.yaml`. Dans `maintai/predict.py`, le chargement du fichier local par joblib ne vérifie pas sa provenance. Aucun `models/model.joblib` local à contrôler lors de l’audit. Avant déploiement, utiliser un artefact issu de l’entraînement contrôlé et vérifier son origine. |

## Corrections et limites

Les sprints ont introduit les deux rôles, le filtrage des documents et le retrait des phrases suspectes. Pendant l’audit, j’ai vérifié les protections existantes. La gestion des clés par application et la validation des modèles restent ouvertes car elles nécessitent d’identifier les clients et la source de distribution des artefacts.

Le code de l’API ne limite pas le débit des routes publiques `/health` et `/stats`. Une limite reste à prévoir avant exposition réseau. Sur ce poste, `netstat -ano` montre une écoute d’Ollama sur `127.0.0.1:11434` uniquement. Cette observation concerne la configuration locale au moment de l’audit.

