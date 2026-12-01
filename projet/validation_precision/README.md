# Test indépendant de précision visuelle

Le lot comporte huit extraits de trois œuvres absentes du réglage. Les trois exemples positifs sont des scènes de tir ou de menace armée d’un seul western. Les cinq exemples négatifs montrent un train, des personnages costumés ou des passagers. Les labels et les intervalles source ont été fixés avant le calcul des scores.

Les médias livrés ont été découpés, réencodés et, lorsque nécessaire, redimensionnés. Leur piste audio a été retirée. Le [manifeste](manifest.json) décrit chaque intervalle. Les [empreintes SHA-256](sha256.json) identifient les fichiers évalués.

Le script évalue les deux versions sur les mêmes images et compte un signalement si au moins un passage produit une alerte. Le lot ordinaire précédent a servi au réglage. Le lot sportif précédent sert au contrôle de régression. [Résultats et minutages](../resultats-precision.json)

Pour reproduire les mesures, lancer la commande ci-dessous.

```powershell
uv run --no-sync dvc repro controle_precision
```

Pour régénérer les extraits, télécharger les sources ci-dessous sous les noms du manifeste puis utiliser `uv run --no-sync python validation_sport/create.py <dossier_des_sources> --lot validation_precision`.

## Sources et crédits

- **The Great Train Robbery (1903)** · Edwin S. Porter et Edison Manufacturing Co. · Domaine public. [Copie source](https://commons.wikimedia.org/wiki/File:The_Great_Train_Robbery_(1903)_-_yt.webm)
- **Alice in Wonderland (1903)** · Cecil Hepworth et Percy Stow, copie publiée par Public Domain Motion Pictures · CC BY 3.0 pour la copie. [Copie source](https://commons.wikimedia.org/wiki/File:Alice_In_Wonderland_(1903)_-_Public_Domain_Silent_Fantasy.webm) · [Licence de la copie](https://creativecommons.org/licenses/by/3.0/)
- **Emigrants Landing at Ellis Island (1903)** · Alfred C. Abadie et Edison, copie de la Library of Congress · Domaine public. [Copie source](https://commons.wikimedia.org/wiki/File:Emigrants_(i.e._immigrants)_landing_at_Ellis_Island_-.webm)
