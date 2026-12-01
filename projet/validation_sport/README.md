# Évaluation du contexte sportif

Le corpus contient **13 extraits externes**. Trois extraits de sport ont servi à l’ajustement. Le test comporte dix extraits de sources distinctes du lot d’ajustement, dont trois scènes sportives, quatre scènes de violence fictive et trois scènes ordinaires. Les deux extraits issus d’un même film restent dans le même lot. Les 10 clips de test proviennent de 8 sources.

Une scène sportive encadrée sans blessure visible est classée « sport » dans ce protocole. Une agression mise en scène ou un assaut visible est classé « violence ». Les annotations décrivent les images de l’extrait. Les clips ont été sélectionnés et annotés avant de comparer les deux versions sur le lot de test. Deux anciens cas sportifs synthétiques et quatre anciens cas de violence synthétiques sont également mesurés en tant que contrôle de calibration.

Le projet a découpé et réencodé les extraits, avec redimensionnement lorsque nécessaire et retrait de la piste sonore. Les adaptations des sources CC BY-SA sont diffusées sous la même licence que leur source. Les crédits, licences, intervalles source et annotations détaillés sont dans le [manifeste](manifest.json). Les empreintes des extraits livrés figurent dans [sha256.json](sha256.json).

## Reproduire

Les extraits MP4 sont déjà livrés. Depuis le dossier du projet, exécuter `uv run --no-sync python evaluation_sport.py` ou `uv run --no-sync dvc repro controle_sport`. Le script fait passer les mêmes images dans les deux règles de décision et compte les résultats par clip. Il réutilise le modèle visuel, les intervalles d’échantillonnage et le seuil général. Seule la prise en compte du contexte sportif diffère. [Résultats et détail par clip](../resultats-sport.json)

Pour régénérer les extraits, récupérer les fichiers indiqués dans le manifeste et les placer dans un dossier local en reprenant l’attribut `file` de chaque source. La bande-annonce MP4 de Sintel utilisée ici est disponible dans [le répertoire de tests du W3C](https://media.w3.org/2010/05/sintel/trailer.mp4). Lancer `uv run --no-sync python validation_sport/create.py <dossier_des_sources>`.

## Crédits des extraits


- **Boxing training** · Evworo · [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). [Source](https://commons.wikimedia.org/wiki/File:Boxing_training.webm)
- **Kata-Guruma** · 1muffe · [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). [Source](https://commons.wikimedia.org/wiki/File:Kata-Guruma.webm)
- **Lutte Africaine Francophonie 2017** · Kod B · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). [Source](https://commons.wikimedia.org/wiki/File:Lutte_Africaine_Francophonie_2017.webm)
- **Judo Morote Seoi Nage** · Bryan Tong Minh · [CC BY 2.5](https://creativecommons.org/licenses/by/2.5/). [Source](https://commons.wikimedia.org/wiki/File:Judo_Morote_Seoi_Nage.ogv)
- **Men Boxing (1891)** · William K. L. Dickson et William Heise · Domaine public (États-Unis). [Source](https://commons.wikimedia.org/wiki/File:Men_Boxing_(1891).webm)
- **Ijaw Wrestlers in Igbedi community, Bayelsa state** · Christopher Wonder Osariemen · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). [Source](https://commons.wikimedia.org/wiki/File:Ijaw_Wrestlers_in_Igbedi_community,_Bayelsa_state.webm)
- **Sintel, bande-annonce** · © Blender Foundation | durian.blender.org · [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). [Source](https://commons.wikimedia.org/wiki/File:Sintel_trailer-1080p.ogv)
- **Night of the Living Dead (1968), extrait du cimetière** · George A. Romero (film) · Movieclips (extrait source) · Domaine public (États-Unis). [Source](https://commons.wikimedia.org/wiki/File:Night_of_the_Living_Dead_(1_of_10)_Movie_CLIP_-_They%27re_Coming_to_Get_You_(1968)_HD.webm)
- **Fighting Blood (1911)** · D. W. Griffith · Domaine public (États-Unis). [Source](https://commons.wikimedia.org/wiki/File:Fighting_Blood_(1911)_.webm)
- **The Girl and Her Trust (1912)** · D. W. Griffith · Domaine public (États-Unis). [Source](https://commons.wikimedia.org/wiki/File:The_Girl_and_Her_Trust_(1912).webm)
- **Sherlock Holmes (1916), scène** · Arthur Berthelet · Domaine public (États-Unis). [Source](https://commons.wikimedia.org/wiki/File:Sherlock_Holmes_(1916)_scene.webm)
