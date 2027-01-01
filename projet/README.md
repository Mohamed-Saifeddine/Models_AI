# Agent de vérification YouTube avant publication

Le créateur soumet une vidéo, une miniature, un titre ou une description. Le rapport situe les passages à revoir pour langage grossier ou violence visuelle. Le créateur confirme ou écarte les alertes, consulte la règle associée et peut exporter un rapport HTML ou JSON avec les décisions, les sources YouTube et les images échantillonnées.

Les filtres par statut et par élément facilitent la relecture. Le bouton **Prochaine à vérifier** parcourt les alertes visibles. Les notes de relecture sont incluses dans les deux exports.

Le tableau de bord s’adapte au téléphone et affiche les compteurs de relecture ainsi que l’état de chaque contrôle.

La détection écrite reconnaît les jurons explicites et certaines formes masquées. La détection visuelle compare les blessures dessinées à des motifs rouges ordinaires. [Nouveau lot de contrôle](validation_detection/README.md)

## Version 2 — Deux classificateurs entraînés et correction assistée

Le serveur utilise désormais les modèles de [détection v2](app/detection_v2.py). Les résultats antérieurs restent disponibles comme référence. Sur une alerte, choisir **Proposer une correction**, modifier le texte proposé si nécessaire, puis cliquer sur **Appliquer au formulaire** ou **Ignorer**. Relancer l’analyse pour mesurer le résultat. Pour les médias, l’agent indique l’intervention et le passage concerné. Le fichier vidéo reste intact.

| Contrôle | Référence | Version 2 |
|---|---|---|
| 48 textes inédits | 13/24 positifs, 1 faux positif | 20/24 positifs, 0 faux positif |
| 6 miniatures historiques | 2/2 blessures, 2 faux positifs | 2/2 blessures, 0 faux positif |
| 24 dessins de réglage | 12/12 blessures, 12 faux positifs | 12/12 blessures, 1 faux positif |
| 20 dessins réservés | 10/10 blessures, 10 faux positifs | 10/10 blessures, 0 faux positif |

Les résultats concernent des exemples synthétiques. Les 40 tests Python et les 7 tests JavaScript passent et les six miniatures historiques ont été contrôlées directement via l’API. [Protocole, entraînement et limites](DETECTION_V2.md) · [Mesures par exemple](modeles/detection-v2.json)

## Audio français et darija, éditeur de passages

Charger un MP4, puis choisir **Français**, **Darija (arabe marocain)** ou **Détection automatique** sous **Langue des paroles**. Le mode darija utilise la transcription arabe de Whisper et des règles de repérage en arabe et en caractères latins. Le français reste le choix initial. Le rapport précise la variante Whisper et le mode choisi.

Sur chaque alerte minutée, ouvrir **Éditer le passage**. Ajuster le début et la fin, écouter avec deux secondes de contexte de chaque côté et choisir une action. **Enregistrer dans le plan** ajoute une instruction au plan de montage. **Exporter CSV** fournit une liste chronologique. Les exports HTML et JSON incluent le plan. Les fichiers source restent intacts.

[Protocole audio et comparaison MLflow](AUDIO.md) · [Origine des extraits](validation_audio/README.md)

## Comparer deux analyses

Après **Appliquer au formulaire**, relancer **Analyser**. L’option **Comparer la prochaine analyse à ce rapport** est cochée automatiquement. Pour une modification manuelle ou un nouveau média, cocher cette option avant la nouvelle analyse. Une analyse réussie réinitialise la case. Le rapport affiche les alertes disparues, persistantes, nouvelles et non comparables.

La comparaison reste dans l’onglet et figure dans les exports HTML et JSON. **Effacer la comparaison** retire le bilan et conserve le rapport courant. Les tests du module s’exécutent avec `node --test tests/comparison.test.mjs`.

## Sécurité de la session locale

Les routes métier vérifient la clé avant de lire le contenu. Les requêtes sont limitées par adresse cliente et les téléversements sont contrôlés pendant la réception. Les refus et dépassements sont visibles dans **Monitoring → Sécurité de la session serveur**. La commande **Déconnecter et effacer** réinitialise l’onglet. [Guide de sécurité](SECURITE.md)

## Modèles et exigences du cours

YOLOX-S localise les couteaux et ciseaux sur les miniatures et les images échantillonnées. Chaque objet détecté déclenche une alerte de contexte à vérifier avec une vignette encadrée. Les deux classificateurs entraînés sont livrés avec leurs poids. Le monitoring enregistre les métriques et compare deux fenêtres successives.

[Correspondance avec les consignes du professeur](CONFORMITE_PROF.md) · [Modèles](modeles/README.md) · [Validation YOLO](validation_yolo/README.md)

## Lancer le projet

Depuis le dossier extrait avec Python 3.12 et `uv` disponibles, lancer `demarrer.cmd` dans l’invite de commandes Windows. Sous PowerShell, lancer `./demarrer.ps1`. Le script installe les dépendances de l’application et affiche la clé locale. Pour installer aussi les outils d’évaluation et lancer le serveur manuellement :

```powershell
uv sync --locked --group media --group tracking
$env:APP_API_KEY = [guid]::NewGuid().ToString('N')
Write-Host "Clé à saisir dans l’interface $env:APP_API_KEY"
$env:OLLAMA_MODEL = "qwen2.5:1.5b"
uv run --no-sync uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Ouvrir [l’interface locale](http://127.0.0.1:8000), connecter la clé et choisir **Exemple texte** ou charger un MP4. La [documentation OpenAPI](http://127.0.0.1:8000/docs) décrit aussi les opérations de l’assistant, des avis et du monitoring.

Les poids YOLOX et le classificateur texte sont inclus dans le dossier modeles. Au premier traitement d’un média, l’application télécharge les poids de CLIP et de Whisper, soit environ 1,1 Go au total. En cas de limite de mémoire, Whisper Base peut être utilisé et le rapport indique la variante. Garder une connexion Internet pour ce premier chargement. Les médias et les transcriptions restent sur le serveur. L’OCR essaie de lire le texte français et peut se tromper sur les accents ou les polices décoratives.

## Démonstration

```powershell
uv run --no-sync python demo/create.py --audio
```

Cette commande crée quatre vidéos MP4 et leurs miniatures dans `demo`, avec une voix française System.Speech sous Windows. Pour créer les vidéos sans piste audio sur une autre plateforme, omettre `--audio`. Le jeu est constitué d’illustrations et de scripts originaux du projet. Les étiquettes attendues figurent dans `demo/manifest.json`.

1. Charger `langage.mp4` et `langage.png`. Examiner le texte à l’image et les paroles transcrites. Sur une alerte minutée, cliquer sur **Voir le passage**.
2. Charger `altercation.mp4` pour présenter un exemple visuel annoté.
3. Ouvrir **Pourquoi cette alerte ?**, consulter la source et confirmer ou écarter l’alerte. Exporter le rapport JSON.
4. Poser une question hors sujet et vérifier que l’assistant indique l’absence de source.

## Évaluation et suivi

```powershell
uv run --no-sync pytest -q
uv run --no-sync dvc repro
uv run --no-sync python evaluation_chronometrage.py
uv run --no-sync python evaluation_sport.py
uv run --no-sync python evaluation_ordinaire.py
uv run --no-sync python evaluation_precision.py
uv run --no-sync python evaluation_transport.py
uv run --no-sync python evaluation_publication.py --output resultats-publication-final.json
uv run --no-sync python evaluation_yolo.py
uv run --no-sync dvc repro entrainement_texte
```

Les résultats distinguent les essais textuels et documentaires, les 4 clips de démonstration et le [lot indépendant de 14 clips](resultats-validation.json). Les résultats historiques des 14 clips concernent la version initiale. La dernière version mesure en plus [les faux signalements sportifs sur des extraits externes](resultats-sport.json), documentés dans le [protocole et les crédits](validation_sport/README.md). La commande `dvc repro` reproduit l’évaluation textuelle, les mesures actuelles sur le [lot de calibration](resultats-calibration-final.json), le [mesures chronométrées actuelles](resultats-chronometrage-final.json) ainsi que le [lot de sport](resultats-sport.json) et le [lot de scènes ordinaires](resultats-contexte-ordinaire.json). La version actuelle confirme les alertes vidéo par type d’indice visuel et vérifie le contexte de transport. [Évaluation du transport](resultats-transport.json) L’évaluation de la [précision](resultats-precision.json) sépare les essais de réglage et le [nouveau lot indépendant](validation_precision/README.md). Les fichiers de validation prêts à analyser et leurs attributions sont dans [validation](validation/SOURCES.md). DVC enregistre les empreintes des entrées de l’évaluation et de ses résultats. MLflow enregistre les paramètres et les scores dans une base SQLite locale. Pour ouvrir l’interface de suivi après une évaluation, lancer `uv run --no-sync mlflow ui --backend-store-uri sqlite:///mlflow.db`.

L’assistant recherche dans huit fiches sourcées. Le script `demarrer.ps1` utilise par défaut le modèle local `qwen2.5:1.5b` via Ollama sur `127.0.0.1:11434`. Pour un lancement manuel, définir `OLLAMA_MODEL` avant de lancer Uvicorn. Cette variable permet également de choisir un autre modèle installé. L’application transmet à Ollama le titre et le résumé de la fiche sélectionnée. Si Ollama est indisponible, l’assistant affiche directement le résumé et sa source.

L’[étude de conception](RAPPORT.md) contient les choix d’architecture, les critères d’acceptation et les huit questions de risques. La [procédure de déploiement](DEPLOIEMENT.md) décrit Docker et le monitoring.

## Suivi des expériences avec MLflow

Depuis le dossier du projet, installer les outils puis lancer le suivi. Pour entraîner les deux modèles et enregistrer automatiquement une expérience MLflow, exécuter `uv run --no-sync python entrainer_v2.py`. L’exécution `entrainement-v2` contient la comparaison avec la référence. Le bilan historique ci-dessous reste disponible séparément.

```powershell
uv sync --locked --group media --group tracking
uv run --no-sync dvc status
uv run --no-sync python suivi_mlflow.py
uv run --no-sync mlflow ui --backend-store-uri sqlite:///mlflow.db --host 127.0.0.1 --port 5000
```

Ouvrir [MLflow](http://127.0.0.1:5000), choisir l’expérience `verification-youtube` et ouvrir l’exécution `bilan-multimodal`. Chaque lancement crée une nouvelle exécution. Le script importe les résultats DVC existants. Si le pipeline est périmé, exécuter `uv run --no-sync dvc repro` avant de relancer le suivi.

- **Metrics** rassemble les résultats du pilote, la validation croisée, la calibration, le minutage, la publication, YOLO et la recherche documentaire. Les préfixes distinguent les lots. Par exemple, `calibration_violence_rappel` mesure les clips et `chronometrage_audio_rappel_temporel` mesure les intervalles.
- **Parameters** indique les seuils, les tailles des jeux et les empreintes du verrou DVC et des modèles.
- **Artifacts** contient les six fichiers JSON, le classificateur texte et les deux fichiers DVC. Les résultats sont locaux dans `mlflow.db` et `mlruns/`.

Pour recalculer le pilote texte et les questions documentaires dans une exécution distincte, utiliser `uv run --no-sync python evaluation.py --mlflow --output resultats.json`. Le tableau de bord MLflow sert à comparer les expériences. Le monitoring de l’application suit les analyses des utilisateurs.

## Annoter un clip

1. Utiliser un clip réalisé par le groupe avec l’accord des participants ou un extrait dont la licence autorise la réutilisation. Noter un identifiant de la vidéo source, l’origine, la licence et la durée réelle.
2. Relever le titre, la description, le texte visible et les paroles. Pour chaque passage dans le clip, enregistrer le début et la fin en secondes. Pour le titre, la description et la miniature, indiquer l’élément concerné.
3. Relever le langage grossier, y compris les mots partiellement masqués qui restent reconnaissables. Pour la violence visuelle, relever une agression ou une blessure visible à examiner. Noter le contexte, par exemple une citation ou une fiction. Un texte qui décrit une agression ne constitue pas une preuve visuelle.
4. Utiliser les états « présent », « absent » ou « à arbitrer ». Faire relire les cas à arbitrer avant de les utiliser pour l’évaluation. Les annotations décrivent les signaux observés. Le contexte et la décision du créateur figurent dans le rapport.
5. Attribuer les extraits d’une même vidéo source au même lot. Réserver le lot de test avant d’ajuster les modèles ou les mots-clés. Vérifier que les deux catégories disposent de cas positifs et négatifs dans ce lot.

Exemple fictif d’annotation d’un passage audio, à recopier après vérification du minutage réel.

```json
{
  "clip_id": "clip-001",
  "source_id": "video-source-001",
  "origine": "tournage du groupe",
  "licence": "autorisation documentée par le groupe",
  "duree_s": 14,
  "annotations": [
    {"categorie": "langage_grossier", "element": "audio", "etat": "présent", "debut_s": 4.2, "fin_s": 5.0, "preuve": "Merde !", "contexte": "réaction spontanée"}
  ]
}
```

## Premier essai reproductible

Depuis ce dossier, exécuter `python baseline_text.py`. Le script compare une liste de mots-clés à 12 exemples **fictifs et écrits** dans `donnees/pilote-texte.jsonl`. Les paroles et le texte à l’écran y sont fournis directement. Le score sert à vérifier le protocole et à repérer les limites de la liste, par exemple les mots masqués ou les variantes. Il faudra refaire cette mesure sur le jeu de test composé de vrais clips.

La démonstration vérifie le parcours. La première validation a utilisé quatorze clips annotés avant les mesures, dont deux extraits externes. Après analyse des erreurs de ce lot, une nouvelle mesure a été effectuée sur [dix clips chronométrés](chronometrage/README.md) avec des transcriptions et intervalles de référence. Pour généraliser à des vidéos de créateurs, élargir le jeu à davantage de voix et de contextes filmés.
