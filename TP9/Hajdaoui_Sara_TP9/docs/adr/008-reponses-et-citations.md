# ADR 008 : trois morceaux, un seuil de 0,35, des sources vérifiées par le code

Date : 30/12/2026 · Auteur : Sara Hajdaoui

## Contexte
L'assistant répond aux techniciens avec un petit modèle (`qwen2.5:1.5b`) qui se trompe et qui peut inventer. Il faut décider ce
qu'on lui donne à lire, ce qu'on garde de sa réponse, et ce qu'il dit quand les documents ne contiennent pas la réponse.

## Options étudiées
Mesures avec le rôle technicien, sur les 15 questions de `rag_eval/questions.jsonl` (réponse dans le corpus) et les 5 de
`rag_eval/hors_corpus.jsonl` (réponse absente). Morceaux de 150 mots, chevauchement 30. Réponses jugées à la main.

**Combien de morceaux (k)**

| k | hit@k | Justes | Fausses mais citées | Abandons | Refus hors corpus |
|---|---|---|---|---|---|
| 1 | 10/15 | 8 | 3 | 4 | 4/5 |
| **3** | 13/15 | **10** | 3 | 2 | 4/5 |
| 5 | **15/15** | 9 | 5 | 1 | 4/5 |

1. **k = 1** : le bon passage manque une fois sur trois ; le modèle abandonne plus souvent.
2. **k = 3** : le plus de réponses justes.
3. **k = 5** : le bon passage est toujours là, mais le modèle mélange les documents : deux réponses fausses de plus.

**Le seuil (`SCORE_MIN`)** : le meilleur cosinus de chaque question

| Famille | Du plus bas au plus haut |
|---|---|
| Dans le corpus | 0,415 (graisses) à 0,735 (vibration) |
| Hors corpus | 0,196 (capitale), 0,342 (directeur), 0,393 (prix), 0,494 (batterie), 0,618 (couple de serrage) |

1. **0,35** : garde les 15 bonnes questions, écarte 2 questions hors corpus sur 5.
2. **0,45** : écarte 3 questions hors corpus, mais perd 2 bonnes questions (graisses 0,415, chiffons 0,437).
3. **Aucun seuil** ne sépare les deux familles : elles se chevauchent de 0,415 à 0,618.

**Les citations**
1. Dans le texte de la réponse : naturel à lire, difficile à vérifier par le code.
2. **Un champ `sources` à part, obligatoire** : une liste de noms de fichiers, que le code compare aux morceaux donnés.

## Décision
- **k = 3** et **`SCORE_MIN` = 0,35**. Une bonne question perdue coûte plus cher qu'une question sans rapport envoyée au LLM, que la règle 2
  de la consigne peut encore refuser.
- **`sources: list[str]`, sans valeur par défaut.** Avec `= []`, le modèle ne remplissait jamais le champ : 20 abandons sur 20. Le code
  retire les sources que le modèle n'a pas reçues, et les doublons.
- **Rien de pertinent** : la phrase exacte « Je ne trouve pas la réponse dans les documents. » Trois cas viennent du code : aucun morceau
  au-dessus du seuil (le LLM n'est pas appelé), JSON invalide, aucune source vérifiable. Sinon, c'est le modèle qui la rend (règle 2).

## Conséquences
- **Facilite** : le technicien sait quel document relire ; une question sans rapport reçoit son refus en 0,2 s.
- **Ne garantit pas** : la vérité. Trois réponses sur 15 sont fausses avec une source valide, dont une dangereuse (« le moteur ne doit pas
  être arrêté » alors qu'il est brûlant). L'assistant affiche, il n'agit jamais, et le document fait foi.
- **Défaut connu** : quand le modèle écrit lui-même « Je ne trouve pas », il cite parfois des documents, et l'interface les affiche. À
  corriger en vidant `sources` dans ce cas.
- **Écart avec l'ADR 007 du TP8** : j'y avais choisi 60 mots ; le TP9 fixe 150 mots, et ces mesures ne valent que pour cette taille.
- **À surveiller** : 20 questions, c'est peu ; un écart d'une question entre k = 3 et k = 5 peut changer. Refaire la mesure si le corpus, le modèle ou la taille des morceaux change.
