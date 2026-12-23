# ADR 007 · Taille des morceaux pour la recherche

**Date** 23/12/2026 · **Auteur** Mohamed Saifeddine · **Statut** Accepté pour la séance 11

## Contexte

Le corpus MaintAI est découpé en passages avant la recherche par embeddings. La taille et le chevauchement influencent la présence de la réponse dans les passages classés et la quantité de texte que le LLM devra lire en séance 11.

## Options étudiées

Les deux configurations ont été évaluées avec `qwen3-embedding:0.6b` sur les mêmes quinze questions.

| Taille et chevauchement | Morceaux | Durée affichée de l'indexation | hit@1 | hit@3 |
|---|---:|---:|---:|---:|
| 30 mots et 10 mots | 118 | 2 s | 8/15 (0,53) | 12/15 (0,80) |
| 150 mots et 30 mots | 22 | 1 s | 10/15 (0,67) | 13/15 (0,87) |

Les morceaux de 30 mots donnent des extraits courts à lire. Les morceaux de 150 mots conservent davantage de contexte et produisent moins d'entrées dans l'index. Les durées sont celles affichées par la commande, arrondies à la seconde.

## Décision

Retenir **150 mots avec 30 mots de chevauchement** pour la séance 11. Sur les configurations comparées, c'est celle qui place le bon passage le plus souvent au premier rang, avec deux questions supplémentaires. Elle ajoute aussi une réponse dans les trois premiers résultats.

```bash
python -m maintai.rag.index --taille 150 --chevauchement 30
```

## Conséquences

- Trois passages peuvent totaliser jusqu'à 450 mots de corpus transmis au LLM, contre 90 avec des morceaux de 30 mots. Le contexte est plus riche et la consigne envoyée au modèle est plus longue.
- L'index contient 22 vecteurs de 1 024 composantes, contre 118 pour la configuration à 30 mots.
- Le chevauchement ne garantit pas qu'une date soit présente dans un passage bien classé. Pour la courroie de C1, le premier résultat vient du registre attendu, avec un score de 0,573, mais son premier mot se situe après « 14 avril ». Le jeu de quinze questions justifie ce choix pour la séance 11. Des questions supplémentaires permettront de vérifier sa robustesse.

Voir les sorties et l'exemple détaillé dans le [compte rendu](../../COMPTE_RENDU.md).
