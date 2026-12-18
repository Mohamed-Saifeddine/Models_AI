# Correspondance avec les consignes du professeur

Groupe · Mohamed Saifeddine, Sara Hajdaoui, Ilyas Edhoum et Marwa Khabarate

## Sujet proposé

Application de contrôle avant publication de contenus YouTube. Le créateur vérifie le langage, les images de violence et les objets sensibles puis prend lui-même la décision de publication. Cette adaptation du sujet 8 reprend la détection d’objets par YOLO préentraîné. Elle reprend également la classification supervisée du sujet 5. L’assistant documentaire sourcé correspond au bonus RAG annoncé dans le cours.

## Cycle de vie

| Exigence des photos de cours | Réalisation et preuve |
|---|---|
| Problème et utilisateur | Décision de relecture d’un créateur. [Étude de conception](RAPPORT.md) |
| Données, source, licence, annotation | Phrases originales et jeux de médias documentés. Test YOLO avec photos créditées. [Validation YOLO](validation_yolo/README.md) |
| Modèle ML | Classificateur entraîné et artefact versionné, YOLOX-S préentraîné, CLIP, OCR et Whisper. [Modèles](modeles/README.md) |
| Évaluation | Baseline, validation croisée des trois classificateurs et métriques par canal. [Résultats YOLO](resultats-yolo.json) · [Comparaison texte](modeles/texte.json) |
| Réception et validation des entrées | Formulaire, API multipart, clé d’accès, validation des formats, taille, résolution et durée. [API](app/main.py) |
| Prétraitement | Échantillonnage vidéo, conversion et extraction audio, OCR, représentation TF-IDF, mise au format YOLOX. [Vision](app/media.py) · [Objets](app/objects.py) |
| Prédiction et post-traitement | Classification, scores, suppression des rectangles redondants, regroupement temporel et rapport. [Logique applicative](app/review.py) |
| API REST documentée et sécurisée | FastAPI et OpenAPI sur /docs, authentification Bearer et limites de requêtes. |
| Interface utilisateur | Formulaire, lecteur vidéo, filtres, alertes avec rectangles, avis, notes, exports, assistant et monitoring. [Interface](web/index.html) |
| Tests | Tests pytest, essais multimédias reproductibles. [Tests](tests) |
| Versionnement | Git, poids et empreintes, DVC et suivi MLflow. [Pipeline](dvc.yaml) |
| Docker et déploiement | Image, configuration Compose et procédure de lancement. [Déploiement](DEPLOIEMENT.md) |
| Stockage, sécurité et logs | Métriques SQLite locales, journaux de fonctionnement, suppression des médias temporaires et clé d’accès. [Suivi](app/monitoring.py) |
| Monitoring et mise à jour | Compteurs persistants, comparaison de fenêtres de 20 analyses, seuil de variation de 25 points de pourcentage. Réannotation de cas puis réentraînement DVC. |
| Assistant RAG bonus | Recherche TF-IDF, source YouTube et génération locale Qwen via Ollama. [Assistant](app/assistant.py) |
| Rapport | Étude de conception en neuf sections et explication en deux parties. [Rapport](RAPPORT.md) · [Explication](EXPLICATION_PROJET.md) |

## Architecture applicative

```mermaid
flowchart TD
    A["Formulaire de dépôt"] --> B["API REST et validation"]
    B --> C["Prétraitement des entrées"]
    C --> D["Prédiction ML"]
    D --> E["Post-traitement et alertes"]
    E --> F["Interface et décision du créateur"]
    F --> G["Export HTML ou JSON"]
    F --> H["SQLite et journaux"]
    E --> H
    H --> I["Monitoring des variations"]
    I --> J["Analyse des erreurs et annotation"]
    J --> K["Réentraînement et évaluation DVC"]
    K --> D
    F --> L["Recherche documentaire et Ollama"]
    L --> F
```

Le faible nombre de photographies YOLO limite les conclusions. Le monitoring détecte des variations de fréquence, qui demandent une vérification humaine avant une mise à jour des modèles. 


## État des vérifications du 18 décembre 2026

Les 24 tests automatisés passent. Le classificateur entraîné, son évaluation textuelle, le lot de calibration de 14 clips et le détecteur YOLOX ont été reproduits avec DVC. Les contrôles audio de la calibration utilisent Whisper Base. Le recalcul de tous les anciens lots s’est interrompu au contrôle chronométré sur un arrêt natif du processus Windows. Les résultats précédents sont fournis avec le projet. La configuration Docker Compose a été validée et le moteur Docker était indisponible lors du contrôle de cette version.
