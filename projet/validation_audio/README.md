# Corpus audio francophone et darija

Le lot est destiné à l’évaluation de la parole et du repérage du langage grossier. Aucun de ces fichiers n’est utilisé pour entraîner le classificateur de texte. Les pistes sont courtes, sans musique.

- Les 10 vidéos de `chronometrage/medias` utilisent les annotations de `chronometrage/annotations.json`. La voix est synthétique.
- `phrases.json` contient huit phrases françaises et huit phrases en darija. Elles ont été synthétisées sous Windows à partir de textes originaux. Les voix françaises sont Julie et Paul. La voix arabe Naayf utilise une prononciation ar-SA. Ce lot a servi à l’ajustement des règles de repérage des erreurs de transcription.
- `reserve.json` contient huit nouvelles phrases synthétiques, quatre par langue, évaluées après l’ajustement. Ce lot a révélé des erreurs de reconnaissance sur deux expressions en darija et a servi au réglage des variantes. Les voix françaises sont Hortense, Julie et Paul. La voix arabe est Naayf. La prononciation synthétique ne représente pas l’ensemble des accents marocains.
- `confirmation.json` contient huit nouvelles phrases en darija, quatre positives et quatre neutres, réservées au contrôle après le second réglage. La synthèse utilise Naayf.
- `naturel.json` décrit quatre extraits de parole naturelle en darija, tous neutres du point de vue du langage grossier. La source est [mohamedmou/DATASET-darija](https://huggingface.co/datasets/mohamedmou/DATASET-darija), partition train, lignes 2, 4, 5 et 6. Les extraits et transcriptions originales sont attribués à mohamedmou, sous [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Les fichiers WAV sont repris sans modification, avec les identifiants et empreintes SHA-256 dans le manifeste. Ces quatre exemples ne suffisent pas pour mesurer un rappel sur la parole naturelle.

Les phrases synthétiques positives sont annotées à l’échelle de la phrase. Le minutage d’un mot s’évalue séparément sur les vidéos chronométrées. Un résultat sur une phrase ne garantit pas la localisation exacte d’un mot. Les transcriptions arabes sont évaluées en écriture arabe, sans translittération automatique.

Les fichiers audio sont fournis. Pour refaire la synthèse, utiliser PowerShell 7 avec les voix citées et le composant System.Speech.

```powershell
.\validation_audio\creer.ps1 -Lot phrases
.\validation_audio\creer.ps1 -Lot reserve
.\validation_audio\creer.ps1 -Lot confirmation
```

Après toute régénération, refaire les deux inférences. Les versions des voix peuvent modifier les fichiers audio et les résultats.
