# Explication du projet de vérification YouTube

Groupe · Mohamed Saifeddine, Sara Hajdaoui, Ilyas Edhoum et Marwa Khabarate

## Partie 1 — Vue d’ensemble du projet

### Le problème à résoudre

Avant de publier une vidéo, un créateur doit relire plusieurs éléments qui peuvent concerner les règles de YouTube. Un mot peut apparaître dans le titre, dans la miniature, à l’écran ou dans les paroles. Une image à examiner peut se trouver dans la miniature ou au milieu du clip. Le projet rassemble ces contrôles dans un seul rapport pour faciliter la relecture.

### Ce qui a été réalisé

Nous avons développé une application web locale qui accepte un titre, une description, une miniature et un clip MP4. Au moins un élément suffit pour lancer une analyse. Cette première version porte sur **le langage grossier en français** et **la violence visuelle potentielle**, pour des clips de **60 secondes maximum**.

Le rapport indique où chaque signal a été détecté et, pour la vidéo ou l’audio, à quel moment le retrouver. Le créateur peut ouvrir le passage dans le lecteur, confirmer ou écarter l’alerte, puis exporter son rapport en HTML ou JSON. Il garde la décision de modifier ou de publier le contenu.

L’**assistant documentaire** répond aux questions sur les thèmes couverts et explique une alerte à partir de fiches qui renvoient à l’aide officielle de YouTube. Par exemple, un créateur qui voit une alerte sur son titre peut cliquer sur **Pourquoi cette alerte ?** pour consulter la fiche sur le langage grossier dans les titres. [Aide officielle YouTube sur les contenus adaptés aux annonceurs](https://support.google.com/youtube/answer/6162278?hl=fr)

### Comment le projet a été réalisé

1. **Cadrage** — Définir l’utilisateur, les deux catégories d’alertes, les entrées attendues et le rôle de la validation humaine.
2. **Données et référence** — Préparer des phrases annotées et des clips de démonstration. Mesurer les résultats d’une liste de mots-clés pour disposer d’un point de comparaison.
3. **Analyse multimodale** — Entraîner le classificateur de texte, intégrer la reconnaissance du texte à l’image, la transcription audio et le modèle de vision.
4. **Application** — Relier les traitements à une API sécurisée et créer l’interface de dépôt, de relecture et d’export.
5. **Assistant documentaire** — Constituer un corpus sourcé et relier la recherche documentaire aux questions et aux alertes.
6. **Évaluation et livraison** — Tester le parcours, mesurer les résultats, configurer Docker, DVC et MLflow, puis préparer les clips et les documents de démonstration.

### Ce qui est livré et vérifié

Le projet comprend le code, l’interface, la documentation de l’API, les jeux de données, quatre clips avec leurs miniatures, les résultats et le rapport de conception. Les **vingt et un tests automatisés** ont réussi. Le démarrage avec Docker Compose et le traitement multimédia sous Docker ont également été vérifiés. Le lot indépendant de 14 clips comprend 12 créations du projet et deux extraits externes crédités. Ce premier lot a servi à comprendre les erreurs. Sur dix nouveaux clips chronométrés, la version améliorée récupère davantage d’alertes audio et d’événements visuels. Sur un nouveau test de dix extraits externes, la prise en compte du contexte sportif élimine la fausse alerte sportive observée et conserve les quatre détections de violence. La confirmation visuelle avait fait passer la précision de **37,5 % à 60 %** sur huit extraits. Le contrôle du contexte de transport écarte les deux faux signalements restants sur ce même lot, avec **trois scènes de violence sur trois** toujours détectées. [Contrôle du transport](resultats-transport.json) · [Mesure de précision](resultats-precision.json) · [Test du contexte ordinaire](resultats-contexte-ordinaire.json) · [Première validation](resultats-validation.json) · [Comparaison chronométrée](resultats-chronometrage.json) · [Validation sportive](resultats-sport.json)

## Partie 2 — Fonctionnement détaillé

### 1. Du dépôt au rapport

```mermaid
flowchart LR
    F["Titre et description"] --> T["Classificateur de texte"]
    V["Clip vidéo"] --> E["Extraction des images"]
    V --> A["Transcription des paroles"]
    M["Miniature"] --> O["OCR du texte à l’image"]
    M --> C["Analyse visuelle avec CLIP"]
    E --> O
    E --> C
    O --> T
    A --> T
    T --> R["Rapport et validation humaine"]
    C --> R
    R --> D["Assistant avec source YouTube"]
```

L’interface HTML, CSS et JavaScript envoie le formulaire à FastAPI. L’API vérifie la clé, valide les entrées et copie les médias dans un dossier temporaire. Le module [review.py](app/review.py) assemble les résultats. La réponse contient les alertes, l’état de chaque contrôle et la durée de la vidéo lorsqu’elle est disponible.

Une alerte contient sa catégorie, son emplacement, un score et un élément à examiner. Pour les paroles, elle contient le début et la fin du mot ou du segment signalé. Pour la violence visuelle, elle indique l’intervalle estimé à partir des images consécutives signalées. Pour le texte à l’écran, elle indique le moment de la première image signalée. Pour un titre ou une miniature, le minutage est vide. Les contrôles indiquent si une entrée a été **analysée**, **non fournie** ou si le traitement a été **indisponible**. Cette distinction permet de lire correctement un rapport vide ou partiel.

### 2. Les modèles et leur rôle

| Traitement | Implémentation | Résultat utilisé |
|---|---|---|
| Titre et description | Le modèle apprend sur 80 phrases annotées. TF-IDF représente le texte par des suites de 2 à 5 caractères. Une régression logistique attribue un score à la classe « à signaler ». | Une alerte est créée à partir d’un score de **0,62**. Les mêmes étapes s’appliquent aux paroles et au texte reconnu dans les images. |
| Texte à l’image | PyAV échantillonne le clip environ toutes les **secondes**. RapidOCR lit la miniature et les images sélectionnées. Les lignes ayant un score OCR d’au moins **0,45** sont réunies en texte. | Le classificateur examine le texte reconnu. Un même texte répété sur des images successives ne déclenche qu’une première analyse dans cette série. |
| Paroles | PyAV prépare la piste audio en mono à **16 kHz**. Faster Whisper Small transcrit les paroles en français sur le processeur et produit un début et une fin pour les mots et les segments. | Une règle signale les mots grossiers reconnus avec leur propre minutage. Le classificateur examine les autres segments avec un seuil audio de **0,74**. |
| Violence visuelle | CLIP compare la miniature et les images échantillonnées à quatre descriptions violentes et quatre descriptions de contexte, dont le sport et la répétition. Le score dérive de l’écart entre les deux meilleures descriptions de ces groupes. | Une alerte est créée à partir d’un score de **0,80**. Les images successives signalées donnent un début et une borne de fin estimée. |

Le modèle de texte est entraîné par entrainer_modele.py, enregistré dans modeles/texte.joblib et chargé par l’application. La pipeline peut être réentraînée si le code ou les données changent. CLIP et Whisper utilisent des poids préentraînés dont les révisions sont fixées dans le code. Whisper Base constitue un repli en cas de mémoire insuffisante pour Whisper Small. Ils se chargent au premier besoin. Les seuils servent à déclencher des alertes et ne mesurent pas la probabilité d’une sanction YouTube. [Code du modèle de texte](app/text_model.py) · [Code des traitements multimédias](app/media.py)

#### Prise en compte du contexte sportif

Le modèle CLIP conserve son seuil général. Cinq descriptions supplémentaires représentent des contextes sportifs, dont l’entraînement, la compétition et l’arbitrage. Pour un signal d’altercation, la meilleure description violente doit aussi dépasser la meilleure description sportive avec une marge d’au moins 1,0 sur les scores bruts. Quand une description de blessure sanglante ou de tir domine celles d’altercation de 0,75 point, la règle générale décide seule. Cette garde vise à conserver les alertes sur des blessures ou des tirs qui apparaîtraient dans un contexte sportif.

#### Mention de contexte ordinaire

Lorsque la description de tir est le signal violent dominant et qu’une description de scène ordinaire la devance de plus de trois points sur les scores bruts de CLIP, l’application peut annoter l’alerte. La miniature est évaluée seule. Pour un passage vidéo, la mention apparaît si toutes les images ayant déclenché l’alerte sur ce passage satisfont le critère. Le score et le minutage des alertes conservées proviennent de la première étape. L’API inclut le champ facultatif `contexte` avec la valeur `ordinaire_possible` et le rapport exporté le reprend.

#### Confirmation des alertes vidéo

Une alerte vidéo candidate doit comporter au moins une image corroborée. Pour l’altercation, le modèle compare les descriptions d’agression aux descriptions sportives et de gestes ordinaires. Pour une blessure, le signal doit également dominer ceux d’altercation et de tir. Pour un tir, le modèle cherche un indice visuel fort sur une image ou un indice modéré sur deux images voisines. Les marges sur les scores bruts sont fixées à 7,0 pour un indice de tir isolé, à 4,75 pour deux images voisines et à −4,5 pour la comparaison entre l’altercation et les gestes ordinaires.

Le rapport conserve le score maximal, le minutage d’origine et l’éventuelle mention de contexte d’un passage confirmé. La miniature utilise sa règle sur une seule image.

#### Précision du texte et blessures illustrées

Pour le titre, la description et le texte OCR, le seuil statistique est passé de 0,56 à 0,62. Une liste de jurons explicites et trois formes partiellement masquées peuvent aussi déclencher une alerte écrite. Les résultats audio continuent de passer par la transcription et leur propre règle.

Pour une blessure illustrée, CLIP compare le score de descriptions de plaies dessinées au contexte général et à des descriptions de formes ou d’objets rouges ordinaires. L’écart requis face à ces motifs neutres est de 1 point brut. Le même contrôle de contexte de transport s’applique aux nouveaux signaux. [Protocole de détection](validation_detection/README.md)

#### Détection d’objets YOLOX-S et entraînement du modèle

YOLOX-S utilise une image mise au format 640 × 640, produit des scores par classe et des boîtes. Le post-traitement conserve les classes couteau et ciseaux au-dessus de 0,35, supprime les boîtes redondantes et regroupe les détections temporelles. La vignette du passage contient les rectangles de localisation. Les boîtes normalisées sont incluses dans le JSON.

Sur six images annotées, YOLOX retrouve trois des quatre images avec objet cible, sans alerter les deux images neutres. Le modèle manque un couteau et prédit aussi ciseaux sur une photo de couteau. La précision de présence d’un objet cible atteint 100 % et le rappel 75 %. [Évaluation YOLO](resultats-yolo.json)

La validation croisée à cinq plis sur les 80 phrases d’entraînement donne un F1 moyen de 0,86 pour la régression logistique, 0,8084 pour Naive Bayes et 0,86 pour le SVM linéaire. La régression logistique est retenue pour ses scores continus compatibles avec les seuils d’alerte. [Modèle](modeles/texte.json)

### 3. Comment l’assistant utilise ses sources

1. Le corpus comprend **huit fiches**. Chacune contient un thème, un résumé rédigé pour le projet et un lien officiel.
2. Pour une question libre, l’assistant normalise les mots de la question et compare sa représentation TF-IDF aux titres et termes des fiches. Il retient la fiche la plus proche quand la similarité atteint **0,20**.
3. Pour **Pourquoi cette alerte ?**, la catégorie et l’emplacement de l’alerte orientent la recherche. Une alerte de violence sur la miniature renvoie par exemple à la fiche sur les miniatures.
4. Le lancement Windows active Ollama avec le modèle local `qwen2.5:1.5b`. Ollama reformule le résumé de la fiche et l’interface affiche le lien officiel. Si le générateur échoue, l’assistant affiche le résumé directement. Sans fiche pertinente, il signale que le corpus ne permet pas de répondre.

Le mode génératif reçoit uniquement le sujet et le résumé de la fiche sélectionnée. Le média déposé, sa transcription et la question libre restent en dehors de cet appel. Le test documentaire mesure la sélection de la bonne fiche, indépendamment de la qualité de la reformulation. [Code de l’assistant](app/assistant.py) · [Corpus](donnees/politiques.json) · [Aide officielle YouTube sur les miniatures](https://support.google.com/youtube/answer/9229980?hl=fr)

### Détection v2 et agent de correction

Le classificateur écrit est entraîné sur 168 phrases, avec un lot indépendant de 48 textes. La régression logistique visuelle apprend sur 72 illustrations à partir de vecteurs CLIP à 512 dimensions. Les données des 20 dessins réservés et des six miniatures historiques restent hors de l’apprentissage. L’API de production utilise les deux détecteurs. Le traitement des paroles conserve le seuil audio et le modèle de référence.

L’action « Proposer une correction » appelle `POST /api/correction`. Elle propose une modification éditable du titre ou de la description après un nouveau contrôle du texte. Une règle locale est prioritaire et Ollama peut proposer une autre formulation. La validation modifie le champ du formulaire. Pour une scène vidéo, l’agent indique où intervenir et comment procéder. Le rapport reste associé à l’analyse initiale jusqu’à la prochaine soumission.

[Protocole et résultats détaillés](DETECTION_V2.md)

### Audio et plan de montage

Le formulaire transmet le champ `langue` à `POST /api/analyser`. La transcription utilise `fr`, `ar` pour la darija ou la détection automatique. Le détecteur `app/audio.py` examine les mots horodatés, les expressions du segment et les indices phonétiques ambigus. Le modèle texte v2 complète les règles. Le rapport permet de choisir des bornes et une action, d’écouter le contexte et d’exporter le plan. [Détails et comparaison des modèles](AUDIO.md)

### Vérification avant et après une correction

Le module `web/comparison.js` rapproche les alertes des deux analyses par élément, catégorie et classe YOLO. Pour les passages minutés, il utilise le passage compatible dont le début est le plus proche. Les intervalles doivent se chevaucher ou être séparés de 0,5 seconde au maximum. Chaque alerte ne peut être associée qu’une fois. Une coupe qui décale fortement une scène peut donc produire une disparition et une nouvelle alerte.

Un élément absent ou un contrôle indisponible rend les alertes correspondantes non comparables. Les alertes disparues indiquent un changement de détection. La décision éditoriale reste au créateur. La comparaison ne reprend ni les extraits ni les notes du rapport précédent. Elle est disponible dans les deux exports. Les quatre tests de comparaison JavaScript et les trois tests de montage complètent les 40 tests Python.

### Renforcement de la sécurité

Le middleware de `app/security.py` vérifie l’origine, l’autorisation et le format avant lecture. Il limite les octets reçus et le temps de téléversement. `app/ollama.py` borne les réponses et les appels concurrents. Les compteurs de sécurité sont en mémoire et sont séparés des statistiques SQLite. [Détails](SECURITE.md)

### 4. API, sécurité et confidentialité

| Route | Fonction |
|---|---|
| `GET /` | Ouvre l’interface. |
| `GET /health` | Vérifie que le serveur répond. |
| `GET /docs` | Affiche la documentation interactive OpenAPI. |
| `POST /api/analyser` | Reçoit le formulaire et renvoie les alertes et l’état des contrôles. |
| `POST /api/assistant` | Reçoit une question et renvoie la réponse, la source et le mode utilisé. |
| `POST /api/avis` | Compte les confirmations et les alertes écartées par catégorie. |
| `GET /api/monitoring` | Renvoie les compteurs et la durée médiane des 100 dernières analyses au maximum. |

Les routes sous `/api` exigent une clé Bearer d’au moins 16 caractères côté serveur. L’application accepte un MP4 jusqu’à **30 Mio**, une miniature statique PNG, JPEG ou WebP jusqu’à **5 Mio**, un titre jusqu’à **200 caractères** et une description jusqu’à **3 000 caractères**. Elle traite une analyse multimédia à la fois et renvoie une réponse d’attente si le serveur est déjà occupé.

Le serveur supprime le dossier temporaire de traitement après la demande. Le navigateur conserve le rapport pour la relecture de la session et le télécharge uniquement sur demande. Le monitoring conserve les compteurs agrégés dans SQLite et les 100 dernières analyses sans médias ni transcriptions. Il compare deux fenêtres de 20 analyses sur les taux d’alerte et les contrôles indisponibles. Un export peut contenir des extraits de texte, de paroles et des images échantillonnées. [Code de l’API](app/main.py) · [Schémas de données](app/schemas.py) · [Étude des risques](RAPPORT.md)

### 5. Données, tests et résultats

| Essai | Données utilisées | Résultat observé |
|---|---|---|
| Référence par mots-clés | 12 phrases fictives de test | **4 cas sur 6 détectés** · précision 100 % · rappel 66,7 % · F1 80,0 %. |
| Classificateur de texte | 80 phrases d’entraînement et 12 phrases fictives distinctes de test | **5 cas sur 6 détectés** · précision 100 % · rappel 83,3 % · F1 90,9 %. |
| Chaîne multimodale | 4 clips fictifs encodés et 4 miniatures | Le seul cas de langage à l’écran, le seul cas dans les paroles et les deux cas de violence visuelle ont été retrouvés au niveau des clips. |
| Recherche documentaire | 10 questions couvertes et 2 hors corpus | **10 sources attendues sur 10** et **2 abstentions sur 2**. |
| Tests de l’application | 25 tests automatisés, dont certains utilisent des sorties simulées des modèles | **25 réussites**. Les tests couvrent notamment l’accès, les formats refusés, le rapport partiel, l’assistant et les avis. |

La **précision** mesure la part des alertes justes. Le **rappel** mesure la part des cas annotés qui ont été détectés. Le **F1** combine ces deux mesures. Sur les 12 phrases, le classificateur a manqué un mot grossier cité dans un contexte pédagogique. Les quatre clips multimédias ont servi au développement et à la démonstration. Cette première évaluation de démonstration mesure la détection au niveau du clip. [Résultats textuels et documentaires](resultats.json) · [Résultats multimédias](resultats-medias.json) · [Annotations de la démo](demo/manifest.json) · [Tests automatisés](tests/test_app.py)

#### Première validation sur 14 clips

| Contrôle sur le lot indépendant | Clips évalués | Précision | Rappel | F1 | VP / FP / FN |
|---|---:|---:|---:|---:|---:|
| Langage grossier, toutes entrées | 14 | 83,3 % | 83,3 % | 83,3 % | 5 / 1 / 1 |
| Langage dans le texte à l’image | 14 | 100,0 % | 100,0 % | 100,0 % | 5 / 0 / 0 |
| Langage dans les paroles | 12 | 75,0 % | 60,0 % | 66,7 % | 3 / 1 / 2 |
| Violence visuelle | 14 | 66,7 % | 50,0 % | 57,1 % | 2 / 1 / 2 |

Les annotations et les seuils étaient fixés avant la mesure. L’objectif est de **70 % de précision** et **75 % de rappel** par catégorie. Le langage grossier atteint ces valeurs sur l’ensemble des entrées. Le contrôle de la violence visuelle passe à côté de deux scènes sur quatre et signale une scène sportive à tort. Les deux extraits de films sont sans piste sonore dans ce lot, d’où un total de douze clips évalués pour les paroles. [Attributions et provenance](validation/SOURCES.md) · [Résultats de validation](resultats-validation.json)

Sur les 14 clips de calibration, la version améliorée retrouve 3 des 4 scènes visuelles et les 5 passages audio annotés, sans fausse alerte pour ces deux contrôles. Ces clips ont servi à analyser les erreurs et à choisir les réglages. La comparaison sur les dix clips chronométrés ci-dessous mesure cette version sur d’autres exemples. [Résultats de calibration](resultats-calibration.json)

#### Améliorations mesurées sur les mêmes dix clips

| Contrôle sur les dix clips chronométrés | Précision par clip avant → après | Rappel par clip avant → après | Événements bien situés avant → après |
|---|---:|---:|---:|
| Violence visuelle | 50,0 % → 60,0 % | 50,0 % → 75,0 % | 2/4 → 3/4 |
| Langage à l’écran | Aucune alerte → 100,0 % | 0,0 % → 100,0 % | 0/2 → 2/2 |
| Langage dans les paroles | 100,0 % → 100,0 % | 50,0 % → 100,0 % | 2/4 → 4/4 |

Les deux versions ont analysé les mêmes clips. La tolérance temporelle est de **0,5 seconde**. Le début d’une alerte visuelle ou OCR doit tomber dans l’intervalle de référence, tolérance comprise. Une alerte audio doit chevaucher la phrase annotée. Les annotations audio délimitent une phrase entière.

Le taux d’erreur de transcription passe de **10,7 % à 5,4 %** sur les 56 mots de référence. L’erreur médiane de début passe de **1,75 s à 0,165 s** sur les alertes audio appariées. Pour la vision, le nombre d’événements retrouvés augmente de **2 à 3 sur 4**, mais l’écart médian au début augmente de **0,375 s à 0,75 s** sur les événements appariés. Des événements différents sont appariés dans chaque version.

Le rappel visuel atteint le seuil proposé de **75 %** sur ce lot. La précision visuelle de **60 %** reste sous l’objectif de **70 %**. Les deux scènes sportives sont encore signalées à tort et une blessure illustrée est manquée. Les clips chronométrés sont synthétiques, avec une seule voix et des styles visuels proches. [Protocole du lot](chronometrage/README.md) · [Résultats initiaux](resultats-chronometrage-initial.json) · [Résultats améliorés](resultats-chronometrage.json)

#### Test du contexte sportif sur des extraits externes

| Mesure sur les 10 extraits de test | Avant | Après |
|---|---:|---:|
| Fausses alertes sur les 3 extraits sportifs | 1 | 0 |
| Scènes de violence repérées | 4 sur 4 | 4 sur 4 |
| Précision visuelle globale | 57,1 % | 66,7 % |
| Rappel visuel global | 100 % | 100 % |

Les 10 extraits de test proviennent de 8 sources distinctes des 3 vidéos de calibration. Les deux faux positifs restants sont des scènes ordinaires de films muets. La précision reste sous l’objectif de **70 %**. Le lot est de petite taille et deux scènes positives proviennent du même film. Deux anciens exemples synthétiques de sport, utilisés pour vérifier le réglage, passent également de deux fausses alertes à zéro, avec trois scènes de violence sur quatre toujours retrouvées dans ce contrôle. [Protocole et crédits](validation_sport/README.md) · [Résultats détaillés](resultats-sport.json)

#### Résultats historiques du contexte ordinaire

| Lot | Alertes conservées dans le rapport | Si le filtrage automatique était activé |
|---|---|---|
| Régression, 10 extraits dont les deux erreurs ayant servi au réglage | 4 violences sur 4 et 2 fausses alertes | 4 violences sur 4 et 0 fausse alerte |
| Test indépendant, 7 extraits de 4 autres œuvres | 3 violences sur 3 et 4 fausses alertes | 2 violences sur 3 et 2 fausses alertes |

Dans la version qui affichait uniquement la mention, la précision était de **42,9 %** sur ce lot avec un rappel de **100 %**. Le filtre simulé aurait marqué deux scènes ordinaires et une scène de tir fictif pour le retrait. À cette étape, le rapport ajoutait la mention aux alertes concernées et les laissait toutes visibles. La précision reste sous l’objectif de **70 %** sur ce petit lot. [Protocole et crédits](validation_ordinaire/README.md) · [Résultats du contrôle](resultats-contexte-ordinaire.json)

#### Résultats de la confirmation visuelle avant le réglage du transport

| Lot | Précision avant | Précision après | Scènes de violence détectées avant et après | Faux signalements avant → après |
|---|---:|---:|---:|---:|
| Réglage sur les scènes ordinaires, 7 extraits | 42,9 % | 75 % | 3 sur 3 | 4 → 1 |
| Régression sur le lot sportif, 10 extraits | 66,7 % | 100 % | 4 sur 4 | 2 → 0 |
| Test indépendant, 8 extraits de 3 œuvres | 37,5 % | 60 % | 3 sur 3 | 5 → 2 |

La précision de **60 %** du test indépendant reste sous l’objectif de **70 %**. Les deux faux signalements restants portent sur une locomotive et des passagers sur un quai. Les trois scènes positives du nouveau lot proviennent d’un même western, et certains intervalles précédemment signalés ont été retirés, y compris dans des clips positifs. Le rappel est mesuré par clip. [Protocole et crédits](validation_precision/README.md) · [Mesures et minutages](resultats-precision.json)

#### Contexte de transport

Six descriptions de trains, de quais et de voyageurs servent à distinguer des situations ordinaires de certains signaux d’altercation ou de tir. Une image vidéo ne peut pas confirmer une alerte si le meilleur score de transport dépasse d’au moins **7 points bruts CLIP** tous les scores de violence et de présence d’une arme. Elle ne peut pas non plus servir de seconde image pour corroborer un tir à proximité. Un passage reste signalé si une autre image du passage confirme le signal. La miniature conserve sa règle de décision.

| Lot vidéo | Extraits | Faux signalements avant → après | Scènes de violence détectées avant et après |
|---|---:|---:|---:|
| Lot de réglage du contexte de transport | 8 | 2 → 0 | 3 sur 3 |
| Scènes ordinaires | 7 | 1 → 1 | 3 sur 3 |
| Contrôle sportif | 10 | 0 → 0 | 4 sur 4 |
| Test chronométré | 10 | 0 → 0 | 3 sur 4 |
| Calibration, piste vidéo seule | 14 | 0 → 0 | 2 sur 4 |

La précision passe de **60 % à 100 %** sur les huit extraits qui ont servi au réglage du contexte de transport. Sur les **41 autres extraits**, les alertes restent identiques. La calibration de ce tableau porte uniquement sur la piste vidéo. L’évaluation multimodale inclut aussi les miniatures. Le gain sur le lot de réglage demande une confirmation sur de nouvelles sources. [Résultats détaillés](resultats-transport.json)

#### Résultats de la nouvelle détection

Sur le lot de publication de huit vidéos utilisé pour diagnostiquer les erreurs, la précision des titres passe de **66,7 % à 100 %** et le rappel visuel de **50 % à 100 %**. Les deux cas positifs audio et OCR restent détectés. [Résultats multimodaux après correction](resultats-publication-detection.json)

Sur douze formulations nouvelles, les cas de langage grossier détectés passent de **3 sur 5 à 5 sur 5**, avec zéro fausse alerte. Sur 64 vidéos déjà livrées, les seuls nouveaux intervalles signalés correspondent aux blessures annotées des clips f06 et t03. Sur six miniatures nouvelles, les deux blessures sont signalées par les deux versions. La manche rouge et le bras intact avec gommettes restent deux fausses alertes. [Comparaison détaillée](resultats-detection.json) · [Pilote écrit](resultats-texte-detection.json)

Le lot de calibration de 14 extraits retrouve les mêmes résultats pour le langage, l’OCR, l’audio et la violence visuelle. [Calibration de la version actuelle](resultats-calibration-precision.json)

DVC relie le code, les modèles et les données à leurs empreintes. Le pipeline reproduit l’entraînement du classificateur et les évaluations textuelles, multimodales et YOLO. Le script [suivi_mlflow.py](suivi_mlflow.py) vérifie le statut DVC et les empreintes des rapports avant de créer un bilan multimodal dans MLflow. La première exécution a enregistré 144 métriques et neuf fichiers, dont le modèle de texte. Le [guide de lancement](README.md#suivi-des-expériences-avec-mlflow) explique comment comparer les essais. MLflow enregistre les paramètres, les métriques et les scores multimédias dans une base SQLite locale quand l’évaluation est lancée avec `--mlflow`. Ces outils servent respectivement à reproduire l’évaluation et à comparer les essais. [Configuration DVC](dvc.yaml) · [Script d’évaluation](evaluation.py)

### Rapport avant publication

Chaque alerte est **À vérifier** au départ. Le créateur peut la confirmer ou l’écarter, et le compteur indique combien de décisions restent à prendre. Une alerte visuelle, OCR ou audio horodatée affiche le minutage, ainsi que l’image vidéo échantillonnée la plus proche du début. Les alertes de miniature affichent la miniature analysée. Le lien vers la source YouTube provient du corpus associé à la catégorie et à l’élément signalé.

Le rapport HTML se lit dans un navigateur et peut être imprimé depuis celui-ci. Le JSON reprend les contrôles, les décisions, les sources et les vignettes JPEG encodées en base64. Les décisions vivent dans l’onglet en cours et dans les fichiers exportés. Le serveur conserve les avis sous forme de compteurs agrégés.

Le créateur peut combiner les filtres de statut et d’élément. **Prochaine à vérifier** sélectionne la prochaine alerte visible sans décision puis revient à la première en fin de liste. La note de relecture est facultative et limitée à 500 caractères par alerte. Les deux exports reprennent toutes les alertes du rapport, leurs décisions et leurs notes.

L’interface place le dépôt et le rapport côte à côte sur ordinateur, puis les affiche en une colonne sur mobile. Le rapport résume le nombre d’alertes détectées, à vérifier et relues. Les badges indiquent l’état de chaque contrôle. La navigation donne accès à l’analyse, au rapport et à l’assistant.

#### Lot de validation du rapport

| Canal | Précision | Rappel | Résultat sur les huit clips |
|---|---:|---:|---|
| Titres | 66,7 % | 100 % | 2 détections et 1 fausse alerte |
| Audio | 100 % | 100 % | 2 détections sur 2 |
| Texte à l’image | 100 % | 100 % | 2 détections sur 2 |
| Violence visuelle | 100 % | 50 % | 1 détection sur 2 |

Les huit créations évaluent la version courante sans modifier les seuils. Le modèle de texte a signalé à tort le titre « Inventaire des outils ». L’image de blessure stylisée a été manquée. Ces résultats portent sur des illustrations et des voix synthétiques. [Protocole](validation_publication/README.md) · [Mesures détaillées](resultats-publication.json)

[Correspondance avec les consignes du professeur](CONFORMITE_PROF.md)

#### Résultats actuels des contrôles multimédias

Le recalcul sur les 14 clips de calibration a utilisé Whisper Base sur cette machine. Les contrôles annotés ont tous été exécutés. Le langage grossier obtient une précision de 100 % et un rappel de 83,3 % tous canaux confondus. Le texte à l’image atteint 100 % de précision et de rappel. L’audio atteint 100 % de précision et 80 % de rappel. La violence visuelle atteint 100 % de précision et 75 % de rappel. [Résultats actuels](resultats-calibration-final.json)

### Vérification des minutages après isolation des modèles

Les dix clips du lot chronométré ont été réévalués avec Whisper Base. Les quatre intervalles de violence et les deux intervalles OCR sont retrouvés. Trois des quatre intervalles audio sont retrouvés. La précision des intervalles est de 100 % sur chacun des trois canaux. Les erreurs médianes de début sont respectivement 0,75 s, 0,625 s et 0,10 s. Le taux d’erreur de transcription (WER) est de 10,7 %.

Le lot de publication de huit clips retrouve également les deux cas positifs par canal (titre, audio, OCR et violence) avec une précision et un rappel de 100 % sur ce lot synthétique. [Résultats chronométrés](resultats-chronometrage-final.json) · [Résultats de publication](resultats-publication-final.json)

Le pipeline DVC complet a été reproduit. Le conteneur Docker a été construit et testé avec le modèle YOLOX embarqué, l’analyse texte, le monitoring et Ollama. La persistance du compteur SQLite après redémarrage est vérifiée. [Vérification du déploiement](DEPLOIEMENT.md)

### 6. Démarrer et présenter la démo

Depuis **l’invite de commandes Windows** (`cmd`), se placer dans le dossier extrait et lancer le fichier de démarrage. Python 3.12 et `uv` sont utilisés pour installer et lancer les dépendances.

```cmd
demarrer.cmd
```

Ouvrir [l’application locale](http://127.0.0.1:8000/), saisir la clé affichée dans le terminal, puis suivre ce parcours.

1. Cliquer sur **Exemple texte** puis **Analyser** pour obtenir un premier rapport.
2. Déposer `demo/langage.mp4` et `demo/langage.png` pour montrer le texte reconnu à l’image et l’alerte audio.
3. Déposer `demo/altercation.mp4` pour présenter le contrôle visuel. Utiliser **Voir le passage**, puis **Pourquoi cette alerte ?** pour montrer le lien avec la documentation.
4. Confirmer ou écarter une alerte et exporter le rapport. Poser une question hors sujet pour montrer l’abstention de l’assistant.
5. Déposer [la scène ordinaire](validation_sport/medias/s09.mp4) puis [le tir fictif](validation_ordinaire/medias/o05.mp4). La scène ordinaire ne déclenche plus d’alerte visuelle. Le tir fictif reste signalé avec son minutage.

Au premier traitement multimédia, prévoir le téléchargement d’environ 1,1 Go de poids. Docker dispose d’une période de démarrage de 75 secondes avant de comptabiliser les échecs de son contrôle de santé. Docker Compose propose un autre lancement en local, avec un volume qui conserve le cache des modèles. Le conteneur appelle Ollama sur Windows via `host.docker.internal:11434`. Ce parcours a été vérifié avec une réponse en mode génératif local et sa source officielle. [Guide de démarrage](README.md) · [Déploiement et vérifications Docker](DEPLOIEMENT.md)

### 7. Limites et validation à poursuivre

La portée actuelle couvre deux catégories d’alertes sur des contenus courts en français. Les scènes brèves peuvent passer entre deux images échantillonnées. Les accents, le bruit et les polices décoratives peuvent réduire la qualité de la transcription et de l’OCR. Le contexte reste à examiner, notamment lorsque le contenu est pédagogique, documentaire ou fictif.

Pour élargir la validation au-delà du lot livré, réunir des vidéos autorisées couvrant davantage de voix et de styles, annoter les intervalles de temps et réserver un nouveau lot de test indépendant. Les extraits d’une même source doivent rester dans le même lot. Les droits d’auteur, la vérification de toutes les règles YouTube, la publication automatique et le verdict de monétisation sont hors du périmètre de cette version.
