# Audio français et darija, comparaison Whisper et plan de montage

## Utilisation

Le formulaire propose la langue des paroles dès qu’un MP4 est sélectionné. Choisir **Français**, **Darija (arabe marocain)** ou **Détection automatique**. L’API accepte le champ multipart `langue` avec la valeur `fr`, `ar` ou `auto`. Le choix par défaut reste le français. La darija utilise la transcription arabe de Whisper. Le mode automatique s’appuie sur la langue estimée par Whisper pour la piste.

Le traitement conserve les temps des mots, les segments et les limites de durée. Le détecteur cherche d’abord les expressions explicites en français, en arabe et en translittération latine. Il normalise les signes diacritiques arabes et traite certaines variantes phonétiques. Un indice ambigu produit une mention « À réécouter ». En l’absence d’une règle, le modèle texte v2 traite le segment avec un seuil de 0,74. Le créateur peut confirmer ou écarter chaque alerte.

## Comparaison sur 46 extraits

Les deux variantes utilisent les mêmes fichiers vérifiés par SHA-256. Les captures ont été effectuées sur CPU en int8, avec deux threads, une recherche sur cinq hypothèses et les temps des mots activés. Le français et l’arabe ont été choisis explicitement. Les deux détecteurs sont évalués sur les mêmes transcriptions pour chaque variante. Le détecteur historique conserve le modèle texte initial. Le nouveau détecteur utilise la version 2 avec les règles audio.

| Lot | Positifs | Base avant → après | Small avant → après |
|---|---:|---:|---:|
| Français, vidéos chronométrées | 4 | 3 → 4 | 4 → 4 |
| Français, voix synthétiques | 4 | 3 → 4 | 2 → 3 |
| Français, nouvelles phrases | 2 | 0 → 1 | 2 → 2 |
| Darija, voix synthétique | 4 | 0 → 3 | 0 → 2 |
| Darija, lot de réglage complémentaire | 2 | 0 → 2 | 0 → 1 |
| Darija, confirmation réservée | 4 | 0 → 1 | 0 → 2 |
| Total | 20 | 6 → 15 | 8 → 14 |

Les 26 exemples négatifs n’ont produit aucune fausse alerte sur ce lot. Les 4 enregistrements naturels en darija sont tous négatifs. Les exemples positifs sont synthétiques. Les erreurs de transcription des deux modèles restent importantes en darija. Le lot de confirmation compte seulement quatre cas positifs. Les chiffres ne permettent pas d’estimer la qualité sur des conversations spontanées. [Corpus et crédits](validation_audio/README.md)

Le taux d’erreur de mots (WER) additionne les substitutions, suppressions et insertions, puis divise par le nombre de mots de référence. Il peut dépasser 100 %. Il mesure la transcription, tandis que le rappel mesure les alertes retrouvées.

| Mesure | Base | Small |
|---|---:|---:|
| WER français | 13,91 % | 13,04 % |
| WER darija | 89,16 % | 74,70 % |
| WER global | 45,45 % | 38,89 % |
| Rappel global des alertes v2 | 75 % | 70 % |
| Médiane de transcription par extrait | 3,51 s | 11,15 s |

Les temps incluent des évaluations concurrentes sur une machine à mémoire limitée. Ils donnent un ordre de grandeur, sans constituer un benchmark de vitesse isolé. Small transcrit mieux les mots sur ce lot. Base retrouve une alerte supplémentaire sur l’ensemble. La version Small reste le choix initial du service avec repli sur Base en cas de manque de mémoire. On peut fixer `APP_WHISPER_MODEL=base` avant le démarrage pour réduire la consommation.

## Reproduire et comparer dans MLflow

```powershell
uv sync --locked --group media --group tracking
$env:APP_WHISPER_MODEL = "base"
uv run --no-sync python evaluation_audio.py base
$env:APP_WHISPER_MODEL = "small"
uv run --no-sync python evaluation_audio.py small
uv run --no-sync mlflow ui --workers 1 --backend-store-uri sqlite:///mlflow.db --host 127.0.0.1 --port 5000
```

L’expérience [verification-youtube-audio](http://127.0.0.1:5000/#/experiments/2) enregistre les paramètres, mesures et rapports complets. Les exécutions de comparaison finale sont [Base](http://127.0.0.1:5000/#/experiments/2/runs/0b34a3b7f79044b0a64fe6a69bef81e3) et [Small](http://127.0.0.1:5000/#/experiments/2/runs/1b305cee495649a79b86cf2a5ac70193). Les résultats locaux sont aussi disponibles dans [Base](resultats-audio-base.json) et [Small](resultats-audio-small.json).

Les dernières expériences ont été complétées à partir des transcriptions enregistrées et des nouveaux extraits. L’option `--completer` vérifie les fichiers et transcrit ce qui manque. L’option `--rejouer` compare les règles sur les transcriptions déjà enregistrées. Les commandes sans option refont l’inférence. Si Small bascule sur Base, le script annule la mesure pour éviter de l’attribuer au mauvais modèle.

## Éditeur et export

Ouvrir **Éditer le passage** sur une alerte minutée. Le début et la fin partent du minutage détecté. Si l’OCR fournit seulement un début, le champ de fin propose une seconde supplémentaire dans les limites du clip. Le bouton **Écouter avec contexte** lit le passage avec deux secondes avant et après si la durée le permet. Ajuster les bornes et sélectionner **Couper**, **Couper le son**, **Flouter** ou **Revoir**. Enregistrer dans le plan, ou retirer le passage.

Le plan est une liste d’instructions de montage, sans traitement destructif du fichier. Il est associé au rapport courant. Il est inclus dans les exports HTML et JSON. Le CSV contient les secondes de début et de fin, l’action, l’élément et la catégorie, sans transcription ni notes. Les lignes sont triées par début de passage. Une nouvelle analyse produit son propre plan. Exporter le plan avant de relancer l’analyse.

```powershell
uv run --no-sync pytest -q
node --test tests/*.test.mjs
```
