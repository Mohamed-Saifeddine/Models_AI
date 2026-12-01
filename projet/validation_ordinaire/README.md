# Validation historique des scènes ordinaires

Ce document décrit la version qui annotait les alertes vidéo. La version actuelle ajoute une étape de confirmation, décrite dans le [protocole de précision](../validation_precision/README.md).

Le problème venait de deux scènes ordinaires que CLIP rapprochait d’une description de tir. Le nouveau contrôle compare cette description à six descriptions de dialogue, de scène domestique ou de réunion intérieure. Il ajoute une mention de contexte ordinaire possible lorsque le tir est le signal violent dominant et qu’une description ordinaire le devance de plus de trois points sur les scores bruts. Pour un passage vidéo, toutes les images à l’origine de l’alerte doivent satisfaire ce critère. Les alertes restent visibles.

Les deux fausses alertes connues ont servi à fixer la règle. Elles se trouvent dans le contrôle de régression de 10 clips. Le nouveau lot de test contient **7 extraits** provenant de **4 autres œuvres**, dont 4 scènes ordinaires et 3 scènes de violence fictive. Les labels et les intervalles source ont été écrits avant la comparaison. Plusieurs extraits du test partagent une œuvre. La séparation avec les sources du réglage est vérifiée par le script.

Les extraits livrés sont sans piste sonore. Ils ont été découpés, réencodés et redimensionnés lorsque nécessaire. Le [manifeste](manifest.json) indique les crédits, licences et intervalles. Les [empreintes SHA-256](sha256.json) identifient les fichiers utilisés.

## Reproduire

```powershell
uv run --no-sync dvc repro controle_ordinaire
```

L’évaluation compare les alertes effectivement visibles à la simulation qui omet les passages portant la mention. Les mêmes images CLIP servent aux deux mesures. Sur les sept extraits indépendants, l’application signale les trois scènes de violence et les quatre scènes ordinaires. La simulation aurait retiré deux fausses alertes et une vraie alerte de tir fictif. [Résultats par extrait](../resultats-contexte-ordinaire.json).

Pour régénérer les extraits, placer les sources originales sous les noms indiqués dans le manifeste, puis utiliser `uv run --no-sync python validation_sport/create.py <dossier_des_sources> --lot validation_ordinaire`.

## Crédits

- **Two Gun Gussie (1918)** · Alfred J. Goulding · Domaine public (États-Unis). [Fiche source](https://commons.wikimedia.org/wiki/File:Two_Gun_Gussie_(1918).webm)
- **Frankenstein (1910), extrait** · J. Searle Dawley et Edison Studios · Domaine public. [Fiche source](https://commons.wikimedia.org/wiki/File:Frankenstein1910-clip.ogv)
- **Le Voyage dans la Lune (1902)** · Georges Méliès · Domaine public. [Fiche source](https://commons.wikimedia.org/wiki/File:Le_Voyage_Dans_La_Lune.ogv)
- **Sortie des usines Lumière à Lyon (1895)** · Auguste et Louis Lumière · Domaine public. [Fiche source](https://commons.wikimedia.org/wiki/File:Auguste_%26_Louis_Lumi%C3%A8re-_Sortie_des_Usines_Lumi%C3%A8re_%C3%A0_Lyon_%281895%29.webm)
