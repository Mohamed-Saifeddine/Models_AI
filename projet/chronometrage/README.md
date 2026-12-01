# Lot de test chronométré

Ce lot contient dix MP4 synthétiques de huit secondes, avec des événements placés à différents moments. Les scénarios et les intervalles de référence ont été fixés avant de mesurer la version améliorée. Les clips réutilisent les fonctions de dessin des exemples du projet, avec des combinaisons, dialogues et placements temporels nouveaux.

- **Image** · Quatre événements visuels positifs et deux scènes de sport comme cas difficiles.
- **Texte à l’écran** · Deux incrustations brèves avec langage grossier.
- **Audio** · Dix phrases de référence, dont quatre avec langage grossier. La voix est produite localement à différentes vitesses. Le corpus mesure le chevauchement avec la phrase annotée.

Le script `evaluation_chronometrage.py` mesure la détection par clip et par événement, avec une tolérance de **0,5 seconde**. Pour l’image et le texte à l’écran, le premier minutage signalé doit tomber dans l’intervalle annoté, avec la tolérance. Pour les paroles, le mot ou segment signalé doit chevaucher la phrase annotée, avec la même tolérance. Le script compare aussi la transcription à la phrase prévue et mesure le taux d’erreur sur les mots (WER).

Les médias sont livrés avec leurs [annotations](annotations.json). Pour les recréer sous Windows avec une voix de synthèse française, utiliser `uv run --no-sync python chronometrage/create.py`. Pour recalculer les mesures, utiliser `uv run --no-sync python evaluation_chronometrage.py`. L’option `--baseline-project` accepte le dossier extrait de l’ancienne remise pour reproduire les résultats de la version initiale sur les mêmes médias. [Résultats initiaux](../resultats-chronometrage-initial.json) · [Version intermédiaire](../resultats-chronometrage.json) · [Version avec contexte sportif](../resultats-chronometrage-sport.json)

