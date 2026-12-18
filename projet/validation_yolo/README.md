# Validation du détecteur YOLOX-S

Les quatre photographies positives représentent trois couteaux de cuisine et une paire de ciseaux. Deux créations du groupe servent de scènes négatives. Les photographies ont été redimensionnées et réencodées. Le manifeste indique les auteurs, licences, annotations et empreintes SHA-256.

- Couteau 1 · WLU · Domaine public. [Source](https://commons.wikimedia.org/wiki/File:Wiltshire_stay-sharp_8_inch_chef%27s_knife.JPG)
- Couteau 2 · KNF Italy · CC0 1.0. [Source](https://commons.wikimedia.org/wiki/File:Handmade_chef_knife.jpg)
- Couteau 3 · Donovan Govan · CC BY-SA 3.0. [Source](https://commons.wikimedia.org/wiki/File:Chopping_Board.jpg) · [Licence](https://creativecommons.org/licenses/by-sa/3.0/)
- Ciseaux · Evan-Amos · Domaine public. [Source](https://commons.wikimedia.org/wiki/File:Large-scissors.jpg)

YOLOX-S est préentraîné sur COCO. Le test utilise les poids ONNX officiels de la version 0.1.1rc0 avec un seuil de confiance de 0,35. Il mesure la présence des classes par image. Les objets sont des indices à examiner selon leur contexte. Une présence d’ustensile de cuisine ou de bricolage peut être légitime. La classe arme à feu est absente des 80 classes COCO. Le lot de six images est petit et le recouvrement avec le préentraînement est inconnu.

Commande de reproduction

    uv run --no-sync dvc repro controle_yolo

[Manifeste](manifest.json) · [Résultats et boîtes normalisées](../resultats-yolo.json) · [Dépôt du modèle](https://github.com/Megvii-BaseDetection/YOLOX/tree/0.1.1rc0)
