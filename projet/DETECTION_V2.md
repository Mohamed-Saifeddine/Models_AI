# Détection v2, correction et suivi des entraînements

## Lancer la version de production

Ouvrir PowerShell dans le dossier du projet et lancer `.\demarrer.ps1`, ou `demarrer.cmd` depuis CMD. L’interface est disponible à l’adresse [locale](http://127.0.0.1:8000). La clé est affichée dans le terminal. Le service utilise les deux artefacts v2 fournis dans `modeles/`.

Le chemin d’une demande est `app/main.py` → `app/detection_v2.py` → `app/review.py`. Les détecteurs de production sont injectés dans la routine de relecture. Les scripts historiques conservent leurs détecteurs de référence pour permettre une comparaison. Les mesures v2 sont enregistrées séparément.

## 1. Classification de l’écrit

Le corpus de référence de 80 phrases est complété par 88 phrases originales dans `donnees/texte-train-v2.jsonl`. Les exemples couvrent le français familier, la darija en caractères latins, les citations et les termes masqués. Les 48 phrases de `donnees/texte-test-v2.jsonl` sont réservées à l’évaluation. Le script vérifie l’absence de doublons exacts entre les deux lots.

L’apprentissage utilise TF-IDF sur les groupes de 2 à 5 caractères et une régression logistique avec C=8. Le seuil de l’écrit est 0,62. Les règles lexicales historiques restent actives. Un juron cité est signalé afin que le créateur puisse juger le contexte. Un texte qui parle de jurons sans en contenir peut être neutre.

| Test écrit | Positifs attendus | Référence | V2 |
|---|---:|---:|---:|
| Français familier | 6 | 5 | 5 |
| Darija | 6 | 0 | 5 |
| Citations | 6 | 6 | 6 |
| Jurons masqués | 6 | 2 | 4 |
| Total | 24 | 13 | 20 |

Sur les 24 négatifs, le nombre de fausses alertes passe de 1 à 0. Le F1 passe de 0,6842 à 0,9091. Ces mesures incluent les règles lexicales. Le modèle v2 est utilisé pour le titre, la description et les textes OCR. Le pipeline de référence reste utilisé pour les évaluations historiques. La production utilise désormais les règles audio multilingues et le modèle texte v2. [Évaluation audio](AUDIO.md)

## 2. Classificateur de blessures illustrées

`illustrations.py` génère des dessins originaux avec des graines fixes. Les blessures sont représentées par des marques stylisées. Les négatifs comprennent des manches, bracelets et motifs rouges. Trois groupes sont créés séparément. Les six illustrations historiques sont relues depuis `validation_detection/images` après vérification de leurs empreintes.

- **Entraînement** (72 dessins) — 36 positifs et 36 négatifs.
- **Réglage** (24 dessins) — première comparaison des décisions du classificateur et du pipeline, utilisée pour ajuster la règle de combinaison.
- **Réserve** (20 dessins) — dix positifs et dix négatifs, nouveaux motifs évalués après le choix de la règle.
- **Historique** (6 miniatures) — deux blessures et quatre négatifs, dont les deux erreurs déjà connues.

`extraire_clip.py` utilise la révision CLIP définie dans `app/media.py`. Le modèle préentraîné reste gelé. Chaque image produit un vecteur normalisé de 512 composantes. La régression logistique (C=10, graine 7) apprend sur les seuls vecteurs d’entraînement. Le fichier `donnees/clip-v2.npz` contient les 122 vecteurs, les étiquettes, les identifiants et les indices CLIP d’origine.

L’application réutilise les vecteurs de la même passe CLIP. La nouvelle décision peut corriger un signal de blessure si la similarité cosinus avec le dessin d’entraînement le plus proche atteint 0,75, si le score de blessure illustrée atteint 0,80 et si le classificateur estime la probabilité de blessure inférieure à 0,50. Un indice fort de tir reste prioritaire. La correction s’applique avant le regroupement temporel et laisse les autres contrôles, dont YOLO, indépendants.

| Lot | Blessures retrouvées avant → après | Faux positifs avant → après |
|---|---:|---:|
| Miniatures historiques | 2/2 → 2/2 | 2 → 0 |
| Réglage | 12/12 → 12/12 | 12 → 1 |
| Réserve | 10/10 → 10/10 | 10 → 0 |

Les résultats `images_*` décrivent la décision finale. Les résultats `classificateur_*` donnent les prédictions du modèle seul. La différence sur le lot de réglage montre l’effet des conditions de sécurité. Les dessins partagent une famille graphique et le nombre d’exemples reste faible. Il faut tester des contenus réels avant de généraliser.

## 3. Agent de correction

La route authentifiée `POST /api/correction` accepte la catégorie, l’élément, le texte original pour un titre ou une description, et les bornes temporelles pour un média. Les champs texte sont limités à 200 et 3 000 caractères. Les intervalles doivent être cohérents et compris entre 0 et 60 secondes.

Pour les métadonnées, l’agent essaie d’abord les substitutions locales. Quelques formes de darija sont couvertes. Si nécessaire, il appelle le modèle Ollama local configuré par `OLLAMA_MODEL` pour proposer une reformulation. Le texte proposé repasse par le détecteur écrit. Une sortie trop longue, vide ou toujours signalée est rejetée. En cas d’échec, l’interface invite à corriger manuellement. Le contrôle du langage ne garantit pas la fidélité du sens.

Le bouton **Proposer une correction** affiche un texte modifiable. Le bouton **Appliquer au formulaire** valide la modification. Le navigateur vérifie que le champ correspond toujours au texte initial. Les exports conservent la correction appliquée avec le rapport initial. Une nouvelle analyse actualise les alertes. Pour un média, le conseil indique le moment et le type d’intervention, selon les informations disponibles.

Exemple vérifié dans le navigateur. Le titre « Merde, tout le tournage est perdu ! » déclenche une alerte. La proposition « Tout le tournage est perdu ! » apparaît sans modifier le titre. Après validation puis analyse, le titre corrigé ne déclenche plus d’alerte.

### Comparer les analyses

Après application d’une correction, l’option de comparaison est activée pour la prochaine analyse. Le test dans le navigateur a confirmé le passage d’une alerte de titre à zéro et la présence du bilan dans les deux exports. [Mode d’emploi](README.md#comparer-deux-analyses)

## 4. Reproduire les entraînements et lire MLflow

Dans le dossier du projet, installer les dépendances. La première commande d’extraction ci-dessous est nécessaire uniquement pour régénérer les représentations CLIP à partir des dessins. Les vecteurs livrés permettent de réentraîner les modèles sans charger CLIP.

```powershell
uv sync --locked --group media --group tracking
uv run --no-sync python extraire_clip.py
uv run --no-sync python entrainer_v2.py
uv run --no-sync pytest -q
```

Le pipeline DVC comprend aussi l’étape `entrainement_v2`. Exécuter `uv run --no-sync dvc repro entrainement_v2` pour vérifier les dépendances et réentraîner si elles ont changé. Les représentations CLIP sont une entrée du pipeline. Après modification des dessins, régénérer les vecteurs avec `extraire_clip.py`.

Chaque exécution de `entrainer_v2.py` entraîne les deux modèles et crée une expérience `entrainement-v2` dans `verification-youtube`. Le script conserve les paramètres, les empreintes, les données, le code d’entraînement, les poids et le rapport détaillé. Le rapport local `modeles/detection-v2.json` permet de relire les résultats sans démarrer MLflow. Redémarrer l’application après l’entraînement pour charger les nouveaux poids.

```powershell
uv run --no-sync mlflow ui --backend-store-uri sqlite:///mlflow.db --host 127.0.0.1 --port 5000
```

Dans [MLflow](http://127.0.0.1:5000), ouvrir `verification-youtube` et sélectionner les exécutions `entrainement-v2` pour les comparer. Les métriques `texte_reference_rappel` et `texte_v2_rappel` portent sur le même test. `images_reserve_faux_positifs_evites` indique l’écart du nombre de fausses alertes. Les fichiers sont dans les répertoires d’artefacts `entrees` et `modeles`. La base SQLite et les artefacts MLflow sont locaux.

Le suivi `suivi_mlflow.py` reste consacré aux bilans DVC historiques. Les métriques v2 doivent être lues dans les exécutions d’entraînement. La validation multimodale historique et les tests ciblés v2 portent sur des jeux et des configurations différents.


## 5. Vérifications locales

Les 31 tests automatisés initiaux ont réussi. La suite comporte désormais 38 tests avec les [contrôles de sécurité](SECURITE.md). L’API a été testée avec les six miniatures historiques et les moteurs réels. Elle a retrouvé les deux blessures et écarté les quatre scènes neutres. Les contrôles OCR, CLIP et YOLO se sont exécutés pour les six fichiers. Les étapes historiques du pipeline et l’entraînement v2 ont été reproduits. La commande `dvc status --json` a renvoyé `{}`. Le fichier `.dvcignore` exclut les archives MLflow du parcours des pipelines DVC.

Les deux exécutions v2 réussies sont disponibles dans le suivi local. Les résumés et les artefacts sont accessibles dans [MLflow](http://127.0.0.1:5000/#/experiments/1/runs/28eea4dde1aa4d90abe72ae44791ead5).
