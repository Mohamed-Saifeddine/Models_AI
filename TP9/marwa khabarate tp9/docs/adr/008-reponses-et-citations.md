# ADR 008 — Réponses et citations

30/12/2026 · Marwa Khabarate · G1

## Contexte

L’assistant doit citer les documents accessibles au technicien et s’abstenir si aucun passage ne justifie la réponse. Une forte similarité peut simplement indiquer que la question et la notice parlent de la même machine.

### Mesures

Après réindexation, la recherche a été exécutée avec le rôle technicien sur les 15 questions du corpus et les 5 questions hors corpus, avec `qwen3-embedding:0.6b`. Le meilleur cosinus varie de 0,415 à 0,733 pour les 15 premières. Voici les meilleurs scores hors corpus pour ce rôle.

| Sujet | Cosinus maximal | Au moins un passage à 0,35 |
|---|---:|---|
| Serrage des boulons | 0,616 | Oui |
| Prix du roulement 6205 | 0,394 | Oui |
| Capitale du Maroc | 0,198 | Non |
| Durée de vie de la batterie | 0,488 | Oui |
| Directeur de l’usine | 0,341 | Non |

Les cinq réponses jugées au sprint 1 comprennent une réponse complète sur la vidange, deux réponses partielles sur la vibration et la pompe, et deux abstentions justifiées. Un sixième essai a produit une réponse fausse et citée sur les chiffons. Les 20 scores mesurent la recherche seule. Ils ne constituent pas 20 évaluations de réponses générées.

## Options étudiées

1. Avec un seuil de 0,45, seules deux questions hors corpus conservent des passages. Deux questions du corpus sont aussi perdues, sur les graisses (0,415) et les chiffons (0,434).
2. Avec un seuil de 0,35, les 15 questions du corpus conservent au moins un passage. Trois questions hors corpus en conservent aussi. Le modèle doit donc pouvoir refuser de répondre.
3. Limiter la recherche à un passage réduit le texte fourni, mais peut écarter une précision complémentaire. Trois passages permettent de rapprocher la notice et la note fournisseur. Le risque de confusion entre documents demeure.

## Décision

Conserver `k = 3` et `SCORE_MIN = 0.35` à titre de réglage initial. Les essais comparent les seuils sur les scores observés. Ils ne démontrent pas que trois passages constituent le meilleur choix possible.

Après filtrage par rôle, transmettre au maximum trois passages au-dessus ou au niveau du seuil. Exiger un objet JSON contenant `reponse` et `sources`. Afficher les noms de fichiers transmis au modèle et cités par lui, sans doublons, dans l’ordre des citations.

Sans passage pertinent, renvoyer « Je ne trouve pas la réponse dans les documents. » avec une liste vide, sans appel au modèle de génération. Adopter la même réponse si le JSON est invalide ou si aucune citation ne correspond aux fichiers fournis.

## Conséquences

La capitale et le directeur sont écartés dès la recherche. Le couple de serrage atteint 0,616 malgré l’absence de réponse. Vérifier les citations reste nécessaire et la fidélité doit être évaluée séparément. Pour les prochaines mesures, comparer les mêmes questions avec un puis trois passages et compter les réponses complètes, les erreurs et les abstentions.
