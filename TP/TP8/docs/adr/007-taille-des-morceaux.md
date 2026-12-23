# ADR 007 : des morceaux de 60 mots, avec un chevauchement de 15

Date : 23/12/2026 · Auteur : Sara Hajdaoui

## Contexte
La recherche par le sens rend des morceaux de documents, pas des documents entiers : il faut choisir leur taille. En séance 11,
un petit modèle (`qwen2.5:1.5b`) lira les 3 morceaux trouvés pour répondre au technicien : la réponse doit y être, avec le
moins de texte inutile possible.

## Options étudiées
Mesures sur les 17 documents de `corpus/` et les 15 questions de `rag_eval/questions.jsonl` :

| Option | Morceaux | hit@1 | hit@3 | Texte lu par le LLM (3 morceaux) |
|---|---|---|---|---|
| 1. 30 mots, chevauchement 10 | 118 | 0,53 | 0,80 | 90 mots au plus |
| 2. **60 mots, chevauchement 15** | 55 | 0,53 | **0,87** | 180 mots au plus |
| 3. 150 mots, chevauchement 30 | 22 | **0,67** | **0,87** | 450 mots au plus |

1. **30 mots** : peu à lire, mais les phrases sont coupées de leur contexte (« Toutes les 4 000 heures : vidange » sans le nom de
   la machine) ; le plus mauvais hit@3.
2. **60 mots** : environ une section de procédure ; même hit@3 que 150 mots.
3. **150 mots** : le meilleur hit@1, mais plusieurs sujets par morceau : dans le manuel et le registre, une phrase précise se
   noie (« fût rouge » et « 14 avril » ratées au rang 4).

## Décision
**60 mots, chevauchement 15**, avec k = 3. Le LLM lira trois morceaux : c'est donc le hit@3 qui compte, et il est le même qu'à
150 mots (13 questions sur 15) pour 2,5 fois moins de texte à lire. Le temps d'index (1 à 2 s) ne départage pas les options.

## Conséquences
- **Facilite** : des consignes courtes en séance 11, donc des réponses plus rapides, et une source précise à montrer au technicien.
- **Coûte** : le bon passage n'est premier qu'une fois sur deux (hit@1 = 0,53) : il faut toujours donner 3 morceaux au LLM, jamais 1.
  Deux questions sur 15 n'ont pas leur réponse dans le top 3 : le LLM devra pouvoir dire « je ne sais pas ».
- **À surveiller** : 15 questions, c'est peu (une question = 0,07) ; l'écart entre 60 et 150 mots peut changer avec d'autres
  questions. Refaire la mesure si le corpus grandit. Changer la taille oblige à **reconstruire l'index**.
- **Piste** : ajouter le titre du document à chaque morceau.
