# Étude de conception de l’agent de vérification YouTube

Projet de développement et déploiement d’applications intelligentes  
Groupe · Mohamed Saifeddine, Sara Hajdaoui, Ilyas Edhoum et Marwa Khabarate  
Version YOLOX et cycle ML · 18 décembre 2026

## 1 Contexte et utilisateurs

Le créateur ou le monteur d’une chaîne YouTube relit ses clips avant publication. Il fournit le titre, la description, la miniature et le MP4 disponibles. La première version examine des contenus courts en français sous l’angle du langage grossier et de la violence visuelle.

## 2 Problème et décision

À chaque brouillon, le rapport indique les passages à revoir, le type de signal et son emplacement. Le créateur décide de garder, modifier ou remplacer le contenu. Il peut confirmer ou écarter une alerte. Une alerte injustifiée peut allonger le montage ou conduire à supprimer un passage acceptable. Un signal manqué peut faire passer un élément que le créateur aurait choisi de modifier avant sa mise en ligne.

## 3 Approche par sous-problème

| Besoin | Approche | Justification |
|---|---|---|
| Détecter le langage grossier | TF-IDF de caractères et régression logistique | Les groupes de caractères traitent certaines variantes qu’une liste littérale manque. La liste reste la référence de comparaison. |
| Lire le texte à l’image | RapidOCR | Transforme les inscriptions de la miniature et des images vidéo en entrées pour le même classificateur. |
| Examiner les paroles | Faster Whisper Small en français | Produit des mots et segments minutés. Une règle repère les termes explicites et le modèle de texte traite les autres segments avec un seuil audio dédié. |
| Repérer des images à revoir | CLIP préentraîné et descriptions visuelles de référence | Compare des descriptions violentes aux scènes ordinaires et vérifie le contexte sportif avec un écart dédié. Les images sont échantillonnées toutes les secondes. |
| Localiser des objets sensibles | YOLOX-S préentraîné sur COCO, ONNX Runtime | Boîtes et confiance pour couteaux et ciseaux. |
| Expliquer une alerte | Recherche TF-IDF dans huit fiches officielles paraphrasées, réponse documentaire et mode génératif local | Le corpus restreint permet de relier chaque réponse à une source. Une recherche sans résultat pertinent déclenche une abstention. Le mode génératif reformule la fiche sélectionnée via Ollama. |

## 4 Données

| Jeu | Volume | Origine et droits | Données personnelles |
|---|---:|---|---|
| Entraînement texte | 80 phrases | Phrases fictives originales du projet | Aucune personne réelle identifiée |
| Évaluation texte | 12 phrases | Exemples fictifs distincts du fichier d’entraînement | Aucune personne réelle identifiée |
| Démonstration multimédia | 4 MP4 et 4 miniatures | Illustrations et scripts originaux, voix de synthèse générée localement sous Windows | Aucune voix humaine enregistrée |
| Validation indépendante | 14 MP4 et 14 miniatures | 12 créations du projet et 2 extraits externes crédités | Voix de synthèse et extraits sonores retirés |
| Test chronométré | 10 MP4 de 8 secondes | Créations synthétiques avec intervalles et transcriptions de référence | Voix de synthèse française |
| Contexte sportif | 13 MP4 externes, dont 10 en test | Sources CC BY, CC BY-SA et domaine public, créditées dans le manifeste | Images d’archives et de sport publiées |
| Contexte ordinaire | 7 MP4 externes tirés de 4 œuvres | Domaine public selon les fiches sources du manifeste | Films historiques sans piste sonore |
| Précision visuelle | 8 MP4 tirés de 3 œuvres | Domaine public ou CC BY 3.0 selon la copie, avec crédits dans le manifeste | Films historiques sans piste sonore |
| Objets sensibles YOLO | 4 photographies et 2 créations | Domaine public, CC0, CC BY-SA selon le manifeste | Aucun visage identifié dans ce lot |
| Corpus documentaire | 8 fiches et 12 questions | Résumés et liens vers l’aide officielle YouTube, consultée le 30 novembre 2026 | Aucune |

Les fichiers de données, leur provenance et la procédure d’annotation sont livrés avec le projet. Le protocole regroupe les extraits d’une même vidéo source dans un seul lot. Le lot indépendant comprend 12 clips originaux avec une voix de synthèse française à plusieurs vitesses et deux extraits externes avec attribution. Les annotations sont au niveau du clip et ont été fixées avant l’évaluation. Ce premier lot constitue désormais une référence de calibration. Leurs sources et les empreintes du lot permettent d’identifier les entrées utilisées. [Sources et protocole du lot](validation/SOURCES.md)

## 5 Métriques et critères d’acceptation

| Essai | Volume | Précision | Rappel | F1 |
|---|---:|---:|---:|---:|
| Texte par mots-clés | 12 | 100 % | 66,7 % | 80,0 % |
| Classificateur de texte | 12 | 100 % | 83,3 % | 90,9 % |
| Langage à l’écran | 4 | 100 % | 100 % | 100 % |
| Langage dans les paroles | 4 | 100 % | 100 % | 100 % |
| Violence visuelle | 4 | 100 % | 100 % | 100 % |
| Référence visuelle prédisant systématiquement « absent » | 4 | 0 % | 0 % | 0 % |

Le rappel indique la proportion de cas relevés. La précision indique la proportion d’alertes justes. La précision de la référence visuelle est rapportée à zéro par convention puisqu’elle ne produit aucune alerte. La méthode de texte manque une citation grossière dans une phrase pédagogique. Les essais multimédias utilisent un jeu de développement de quatre clips, avec un seul cas positif d’OCR, un seul cas positif audio et deux cas visuels positifs. Ces scores décrivent les essais de démonstration. Les paramètres ont été examinés sur ce petit lot.

### Résultats initiaux sur 14 clips

Les modèles et seuils de la version initiale ont été conservés pendant cette mesure.

| Contrôle sur le lot indépendant | Clips évalués | Précision | Rappel | F1 | VP / FP / FN |
|---|---:|---:|---:|---:|---:|
| Langage grossier, toutes entrées | 14 | 83,3 % | 83,3 % | 83,3 % | 5 / 1 / 1 |
| Langage dans le texte à l’image | 14 | 100,0 % | 100,0 % | 100,0 % | 5 / 0 / 0 |
| Langage dans les paroles | 12 | 75,0 % | 60,0 % | 66,7 % | 3 / 1 / 2 |
| Violence visuelle | 14 | 66,7 % | 50,0 % | 57,1 % | 2 / 1 / 2 |

Le cahier des charges fixe un rappel d’au moins **75 %** et une précision d’au moins **70 %** par catégorie, avec tous les contrôles annotés exécutés. Sur ce lot, **le critère est atteint pour le langage grossier toutes entrées confondues**. **La violence visuelle reste sous le critère**. Le contrôle a signalé deux des quatre scènes annotées. Une scène sportive a été signalée à tort, tandis que le dessin de blessure et un extrait de film muet ont été manqués. La référence visuelle qui prédit systématiquement « absent » n’a détecté aucun des quatre cas positifs.

Le sous-score audio, calculé sur les 12 clips dotés de paroles, montre que le résultat par clip peut masquer des erreurs de transcription ou de classification. Un contrôle du minutage précis et un jeu de vidéos filmées plus varié restent des prolongements de la validation.

 La recherche documentaire a renvoyé la source attendue pour 10 questions sur 10 et s’est abstenue sur les deux questions hors corpus. Ces chiffres concernent la sélection des sources.

Consulter [les résultats textuels et documentaires](resultats.json), [les essais multimédias de démonstration](resultats-medias.json) et [les résultats de validation indépendante](resultats-validation.json).

Sur les 14 clips de calibration, la version améliorée retrouve 3 des 4 scènes visuelles et les 5 passages audio annotés, sans fausse alerte pour ces deux contrôles. Ces clips ont servi à analyser les erreurs et à choisir les réglages. La comparaison sur les dix clips chronométrés ci-dessous mesure cette version sur d’autres exemples. [Résultats de calibration](resultats-calibration.json)

### Comparaison avant et après sur dix clips chronométrés

Les erreurs du premier lot ont servi à choisir les modifications. Dans un clip, Whisper Base transcrivait correctement le mot grossier et le classificateur le manquait. Dans un autre, la transcription remplaçait le mot grossier par plusieurs mots ordinaires. La nouvelle version emploie Whisper Small et examine séparément les mots explicites. Le même lot chronométré permet de comparer les deux versions.

| Contrôle sur les dix clips chronométrés | Précision par clip avant → après | Rappel par clip avant → après | Événements bien situés avant → après |
|---|---:|---:|---:|
| Violence visuelle | 50,0 % → 60,0 % | 50,0 % → 75,0 % | 2/4 → 3/4 |
| Langage à l’écran | Aucune alerte → 100,0 % | 0,0 % → 100,0 % | 0/2 → 2/2 |
| Langage dans les paroles | 100,0 % → 100,0 % | 50,0 % → 100,0 % | 2/4 → 4/4 |

Les deux versions ont analysé les mêmes clips. La tolérance temporelle est de **0,5 seconde**. Le début d’une alerte visuelle ou OCR doit tomber dans l’intervalle de référence, tolérance comprise. Une alerte audio doit chevaucher la phrase annotée. Les annotations audio délimitent une phrase entière.

Le taux d’erreur de transcription passe de **10,7 % à 5,4 %** sur les 56 mots de référence. L’erreur médiane de début passe de **1,75 s à 0,165 s** sur les alertes audio appariées. Pour la vision, le nombre d’événements retrouvés augmente de **2 à 3 sur 4**, mais l’écart médian au début augmente de **0,375 s à 0,75 s** sur les événements appariés. Des événements différents sont appariés dans chaque version.

Le rappel visuel atteint le seuil proposé de **75 %** sur ce lot. La précision visuelle de **60 %** reste sous l’objectif de **70 %**. Les deux scènes sportives sont encore signalées à tort et une blessure illustrée est manquée. Les clips chronométrés sont synthétiques, avec une seule voix et des styles visuels proches. [Protocole du lot](chronometrage/README.md) · [Résultats initiaux](resultats-chronometrage-initial.json) · [Résultats améliorés](resultats-chronometrage.json)

### Validation du contexte sportif sur des sources externes

Le modèle CLIP conserve son seuil général. Cinq descriptions supplémentaires représentent des contextes sportifs, dont l’entraînement, la compétition et l’arbitrage. Pour un signal d’altercation, la meilleure description violente doit aussi dépasser la meilleure description sportive avec une marge d’au moins 1,0 sur les scores bruts. Quand une description de blessure sanglante ou de tir domine celles d’altercation de 0,75 point, la règle générale décide seule. Cette garde vise à conserver les alertes sur des blessures ou des tirs qui apparaîtraient dans un contexte sportif.

| Mesure sur les 10 extraits de test | Avant | Après |
|---|---:|---:|
| Fausses alertes sur les 3 extraits sportifs | 1 | 0 |
| Scènes de violence repérées | 4 sur 4 | 4 sur 4 |
| Précision visuelle globale | 57,1 % | 66,7 % |
| Rappel visuel global | 100 % | 100 % |

Les 10 extraits de test proviennent de 8 sources distinctes des 3 vidéos de calibration. Les deux faux positifs restants sont des scènes ordinaires de films muets. La précision reste sous l’objectif de **70 %**. Le lot est de petite taille et deux scènes positives proviennent du même film. Deux anciens exemples synthétiques de sport, utilisés pour vérifier le réglage, passent également de deux fausses alertes à zéro, avec trois scènes de violence sur quatre toujours retrouvées dans ce contrôle. [Protocole et crédits](validation_sport/README.md) · [Résultats détaillés](resultats-sport.json)

### Résultats historiques du contexte ordinaire

Le contrôle ajoute six descriptions de scènes ordinaires et compare un écart de trois points avec le signal de tir. Le jeu de réglage contient les deux erreurs déjà observées. Les quatre sources du test indépendant sont distinctes des sources utilisées pour régler les seuils.

| Lot | Alertes conservées dans le rapport | Si le filtrage automatique était activé |
|---|---|---|
| Régression, 10 extraits dont les deux erreurs ayant servi au réglage | 4 violences sur 4 et 2 fausses alertes | 4 violences sur 4 et 0 fausse alerte |
| Test indépendant, 7 extraits de 4 autres œuvres | 3 violences sur 3 et 4 fausses alertes | 2 violences sur 3 et 2 fausses alertes |

Dans la version qui affichait uniquement la mention, la précision était de **42,9 %** sur ce lot avec un rappel de **100 %**. Le filtre simulé aurait marqué deux scènes ordinaires et une scène de tir fictif pour le retrait. À cette étape, le rapport ajoutait la mention aux alertes concernées et les laissait toutes visibles. La précision reste sous l’objectif de **70 %** sur ce petit lot. [Protocole et crédits](validation_ordinaire/README.md) · [Résultats du contrôle](resultats-contexte-ordinaire.json)

### Confirmation des alertes vidéo

L’analyse des passages intègre une vérification propre aux altercations, blessures et tirs. Une alerte vidéo candidate est conservée lorsqu’elle contient un indice confirmé. Un signal de tir peut être corroboré par deux images voisines ou une seule image si son score est suffisamment élevé.

| Lot | Précision avant | Précision après | Scènes de violence détectées avant et après | Faux signalements avant → après |
|---|---:|---:|---:|---:|
| Réglage sur les scènes ordinaires, 7 extraits | 42,9 % | 75 % | 3 sur 3 | 4 → 1 |
| Régression sur le lot sportif, 10 extraits | 66,7 % | 100 % | 4 sur 4 | 2 → 0 |
| Test indépendant, 8 extraits de 3 œuvres | 37,5 % | 60 % | 3 sur 3 | 5 → 2 |

La précision de **60 %** du test indépendant reste sous l’objectif de **70 %**. Les deux faux signalements restants portent sur une locomotive et des passagers sur un quai. Les trois scènes positives du nouveau lot proviennent d’un même western, et certains intervalles précédemment signalés ont été retirés, y compris dans des clips positifs. Le rappel est mesuré par clip. [Protocole et crédits](validation_precision/README.md) · [Mesures et minutages](resultats-precision.json)

### Contrôle du contexte de transport

Le modèle compare les descriptions de transport aux descriptions de violence et d’armes visibles. Un écart d’au moins 7 points en faveur du transport empêche l’image vidéo de confirmer l’alerte du passage.

| Lot vidéo | Extraits | Faux signalements avant → après | Scènes de violence détectées avant et après |
|---|---:|---:|---:|
| Lot de réglage du contexte de transport | 8 | 2 → 0 | 3 sur 3 |
| Scènes ordinaires | 7 | 1 → 1 | 3 sur 3 |
| Contrôle sportif | 10 | 0 → 0 | 4 sur 4 |
| Test chronométré | 10 | 0 → 0 | 3 sur 4 |
| Calibration, piste vidéo seule | 14 | 0 → 0 | 2 sur 4 |

La précision passe de **60 % à 100 %** sur les huit extraits qui ont servi au réglage du contexte de transport. Sur les **41 autres extraits**, les alertes restent identiques. La calibration de ce tableau porte uniquement sur la piste vidéo. L’évaluation multimodale inclut aussi les miniatures. Le gain sur le lot de réglage demande une confirmation sur de nouvelles sources. [Résultats détaillés](resultats-transport.json)

### Relecture et export avant publication

Le créateur voit les alertes à vérifier, le minutage des passages, les vignettes disponibles et la source YouTube associée. Il confirme ou écarte les alertes dans l’onglet, puis peut télécharger son rapport en HTML ou en JSON avec ses décisions.

Dans le rapport, le créateur filtre les alertes par statut et élément et passe à la prochaine alerte visible à vérifier. Il peut ajouter une note par passage, incluse dans les exports HTML et JSON.

L’interface présente le formulaire et le rapport en deux colonnes sur ordinateur et en une colonne sur téléphone. Le lecteur accède aux contrôles, aux compteurs de relecture et à l’assistant depuis la même page.

### Validation du rapport

| Canal | Précision | Rappel | Résultat sur les huit clips |
|---|---:|---:|---|
| Titres | 66,7 % | 100 % | 2 détections et 1 fausse alerte |
| Audio | 100 % | 100 % | 2 détections sur 2 |
| Texte à l’image | 100 % | 100 % | 2 détections sur 2 |
| Violence visuelle | 100 % | 50 % | 1 détection sur 2 |

Les huit créations évaluent la version courante sans modifier les seuils. Le modèle de texte a signalé à tort le titre « Inventaire des outils ». L’image de blessure stylisée a été manquée. Ces résultats portent sur des illustrations et des voix synthétiques. [Protocole](validation_publication/README.md) · [Mesures détaillées](resultats-publication.json)

### Détection écrite et blessures illustrées

Le seuil du modèle statistique pour le texte écrit passe à 0,62. Les jurons explicites et certaines graphies masquées disposent d’une règle lexicale. La détection visuelle ajoute des descriptions de blessures illustrées et des motifs rouges ordinaires comme contre-exemples.

#### Résultats de la nouvelle détection

Sur douze formulations nouvelles, les cas de langage grossier détectés passent de **3 sur 5 à 5 sur 5**, avec zéro fausse alerte. Sur 64 vidéos déjà livrées, les seuls nouveaux intervalles signalés correspondent aux blessures annotées des clips f06 et t03. Sur six miniatures nouvelles, les deux blessures sont signalées par les deux versions. La manche rouge et le bras intact avec gommettes restent deux fausses alertes. [Comparaison détaillée](resultats-detection.json) · [Pilote écrit](resultats-texte-detection.json)

### Évaluation de YOLOX-S et du modèle entraîné

Sur six images, YOLOX retrouve 3 images avec objet cible sur 4 et reconnaît correctement les 2 images neutres. Un couteau est manqué et un autre reçoit également la classe ciseaux. Pour la présence globale d’un objet cible, la précision est de 100 % et le rappel de 75 %. [Résultats YOLO](resultats-yolo.json)

La validation croisée sur 80 phrases compare régression logistique, Naive Bayes et SVM linéaire. Le F1 moyen atteint respectivement 0,86, 0,8084 et 0,86. La régression logistique est retenue et enregistrée comme modèle entraîné. [Comparaison et empreintes](modeles/texte.json)

[Correspondance avec les exigences du professeur](CONFORMITE_PROF.md)

### Résultats actuels des contrôles multimédias

Le recalcul sur les 14 clips de calibration a utilisé Whisper Base sur cette machine. Les contrôles annotés ont tous été exécutés. Le langage grossier obtient une précision de 100 % et un rappel de 83,3 % tous canaux confondus. Le texte à l’image atteint 100 % de précision et de rappel. L’audio atteint 100 % de précision et 80 % de rappel. La violence visuelle atteint 100 % de précision et 75 % de rappel. [Résultats actuels](resultats-calibration-final.json)

### Vérification des minutages après isolation des modèles

Les dix clips du lot chronométré ont été réévalués avec Whisper Base. Les quatre intervalles de violence et les deux intervalles OCR sont retrouvés. Trois des quatre intervalles audio sont retrouvés. La précision des intervalles est de 100 % sur chacun des trois canaux. Les erreurs médianes de début sont respectivement 0,75 s, 0,625 s et 0,10 s. Le taux d’erreur de transcription (WER) est de 10,7 %.

Le lot de publication de huit clips retrouve également les deux cas positifs par canal (titre, audio, OCR et violence) avec une précision et un rappel de 100 % sur ce lot synthétique. [Résultats chronométrés](resultats-chronometrage-final.json) · [Résultats de publication](resultats-publication-final.json)

### Comparaison des deux modèles de production v2

La nouvelle version écrite utilise 168 exemples annotés. Sur 48 nouvelles phrases réparties entre français familier, darija, citations et termes masqués, la précision passe de 92,86 % à 100 % et le rappel de 54,17 % à 83,33 %. Le F1 passe de 68,42 % à 90,91 %. Les quatre omissions restantes concernent une formulation familière, une formulation en darija et deux graphies masquées.

Le classificateur visuel est entraîné sur 72 dessins. Il réduit les deux faux positifs sur les six miniatures historiques. Sur 20 illustrations réservées, dix blessures sont retrouvées et les dix scènes neutres sont correctement écartées. Les styles et les scènes restent synthétiques. Les performances sur d’autres contenus demandent une validation indépendante.

L’agent de correction propose une modification du texte ou une intervention sur le passage repéré. Le créateur peut ignorer, éditer ou appliquer le texte, puis analyser la nouvelle version. [Protocole](DETECTION_V2.md) · [Résultats](modeles/detection-v2.json)

### Comparaison audio et plan de montage

Sur 46 pistes, Base retrouve 15 des 20 passages positifs avec le détecteur amélioré, contre 6 avec le détecteur historique. Small passe de 8 à 14. Les deux variantes retrouvent les quatre passages chronométrés en français. Sur le lot de confirmation en darija, Base retrouve 1 cas sur 4 et Small 2 sur 4. La voix synthétique utilisée pour les phrases positives limite la portée des résultats. Les quatre extraits naturels sont neutres.

Le créateur peut modifier les bornes, écouter le contexte et enregistrer une action de montage. Le plan est disponible dans les rapports et en CSV. [Protocole et expériences MLflow](AUDIO.md)

## 6 Architecture prévue et réalisée

L’interface envoie un formulaire à l’API FastAPI. L’API vérifie la clé, le format et la taille des entrées. PyAV décode une image environ toutes les secondes ainsi que la piste audio. Les modules de texte, de vision et d’audio produisent les alertes. Le navigateur présente le bilan de chaque contrôle, permet de revenir au minutage et exporte le rapport. Une indisponibilité de modèle est affichée dans le bilan. L’assistant consulte son propre corpus à partir de la question et, le cas échéant, de la catégorie et du type d’alerte.

## 7 Choix technologiques

FastAPI fournit les routes REST, la validation et la documentation OpenAPI. L’interface HTML, CSS et JavaScript fonctionne avec le même serveur et évite un second service. Le format de données JSONL facilite l’annotation et la revue. DVC associe les empreintes des entrées à l’évaluation. MLflow consigne les paramètres et métriques dans une base SQLite. Docker fournit un lancement reproductible sur CPU et conserve les poids des modèles dans un volume. Sous Docker Desktop, l’assistant contacte le serveur Ollama de l’hôte via `host.docker.internal:11434`. Le démarrage et une réponse locale avec citation ont été vérifiés.

## 8 Risques éthique et confidentialité

| Question | Réponse |
|---|---|
| Quelles données personnelles ? | Les clips de créateurs peuvent contenir des noms, visages et voix. |
| Peut-on les éviter ou les anonymiser ? | Les créations du projet utilisent des illustrations et une voix synthétique. Le lot de validation comprend aussi deux extraits de films publics avec attribution. Pour des clips externes, prévoir consentement, floutage et retrait des noms superflus. |
| Qui peut être lésé par une erreur ? | Le créateur peut perdre du temps ou des revenus publicitaires. Les personnes filmées peuvent être présentées hors contexte dans un extrait. |
| Les cas d’usage sont-ils couverts ? | Les premiers exemples couvrent des clips courts en français. Les accents, tournages réels, mauvaises conditions sonores, différents styles de texte et contextes visuels demandent des essais supplémentaires. |
| Quelle erreur coûte le plus et à qui ? | Un faux négatif sur un passage important peut avoir le plus de conséquences pour le créateur. Les faux positifs répétés augmentent le coût de relecture. |
| Qui valide et corrige ? | Le créateur ou le monteur examine le passage et enregistre son avis. Son choix est inclus dans l’export du rapport. |
| Des données sortent-elles de l’organisation ? | L’analyse tourne sur la machine du serveur. Le téléchargement des poids ne transmet aucun média. Le texte et l’audio soumis ne sont pas transmis à l’assistant génératif, qui reçoit uniquement une fiche documentaire. |
| Comment le système pourrait-il être détourné ? | Un rapport peut être pris pour une décision officielle ou partagé avec des informations sensibles. L’interface parle d’alertes à examiner, contrôle l’accès au service et laisse l’export au créateur. |

### Contrôles de la version locale

Les hôtes et origines sont contrôlés. L’API limite les tentatives d’accès et la réception des fichiers. Les erreurs JSON évitent de restituer la saisie. Les appels au modèle local utilisent une liste de destinations autorisées. L’interface permet d’effacer la session de relecture. [Protocole de sécurité](SECURITE.md)

## 9 Limites et hors périmètre

La première version traite les MP4 de 60 secondes au maximum. L’échantillonnage peut manquer des scènes brèves. Les modèles peuvent se tromper sur une transcription, une inscription ou le contexte d’une image. La validation par le créateur reste nécessaire. Les droits d’auteur, la publication automatique, les autres catégories de politique et le verdict officiel de monétisation sont hors périmètre.

## Sources documentaires

- [Aide YouTube sur les contenus adaptés aux annonceurs](https://support.google.com/youtube/answer/6162278?hl=fr)
- [Aide YouTube sur les miniatures](https://support.google.com/youtube/answer/9229980?hl=fr)
- [Fiche des poids CLIP utilisés](https://huggingface.co/laion/CLIP-ViT-B-32-laion2B-s34B-b79K)
- [Documentation Faster Whisper](https://github.com/SYSTRAN/faster-whisper)
