# Lot de validation avant publication

Le manifeste fixe les annotations de huit clips originaux, créés pour ce test après le réglage des modèles. Il contient des phrases françaises, des affichages à l’image, des scènes ordinaires et deux illustrations de violence. Les voix sont synthétisées avec System.Speech. Les scènes sont des illustrations statiques et le lot est de petite taille. Les résultats caractérisent les exemples de ce lot.

La mesure compte une décision par clip et par canal. Les métadonnées correspondent au titre. Le contrôle OCR porte sur les images de la vidéo. La mesure de l’audio utilise les transcriptions du modèle. L’évaluation visuelle concerne la piste vidéo. Chaque contrôle attendu doit avoir été exécuté pour que l’évaluation aboutisse.

Les empreintes du manifeste de contrôle identifient les médias utilisés. [Annotations](manifest.json) · [Empreintes des MP4](sha256.json) · [Résultats par canal et par clip](../resultats-publication.json)

Reproduire les mesures depuis la racine du projet.

```powershell
uv run --no-sync dvc repro controle_publication
```

Régénérer les créations sous Windows, avec une voix française System.Speech disponible.

```powershell
uv run --no-sync python -m validation_publication.create
```
