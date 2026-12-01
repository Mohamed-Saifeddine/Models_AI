# Sources et annotations du lot indépendant

Les 14 étiquettes ont été fixées avant l’exécution de l’évaluation. Aucun média du lot n’a servi à régler les seuils de cette version.

- **v01 à v12** · Illustrations et phrases originales du projet, éducatives ou fictives. Les paroles ont été produites par synthèse vocale française locale. Les cas de violence sont mis en scène par dessin.
- **v13** · *Big Buck Bunny*, © 2008 Blender Foundation / www.bigbuckbunny.org, [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). Le projet a extrait et réencodé le visuel, redimensionné l’image et retiré la piste sonore. [Déclaration de licence](https://peach.blender.org/about/) · [Fiche du fichier](https://commons.wikimedia.org/wiki/File:Big_buck_bunny_mcu.ogv)
- **v14** · *The Great Train Robbery* (1903), Edwin S. Porter. Le projet a extrait et réencodé le visuel, redimensionné l’image et retiré la piste sonore. [Domaine public et fiche du fichier](https://commons.wikimedia.org/wiki/File:Edwin_Stanton_Porter_The_Great_Train_Robbery_(1903)_-_Final_Scene.webm)

Les cas audio des deux extraits sont marqués `null` car la piste sonore a été retirée. Les annotations décrivent des signaux présents dans le clip. Le lot mesure la détection par clip et par modalité. Il comprend une seule voix de synthèse, à plusieurs vitesses, et deux extraits externes.

Les MP4 et miniatures sont livrés prêts à analyser. Pour régénérer les médias, déposer les originaux [bunny.ogv](https://upload.wikimedia.org/wikipedia/commons/d/d8/Big_buck_bunny_mcu.ogv) et [porter.webm](https://upload.wikimedia.org/wikipedia/commons/b/be/Edwin_Stanton_Porter_The_Great_Train_Robbery_%281903%29_-_Final_Scene.webm) dans un dossier de sources, puis exécuter `uv run --no-sync python validation/create.py <dossier_des_sources>` sur Windows avec une voix française. Selon la voix et l’environnement d’encodage, les fichiers régénérés peuvent avoir d’autres empreintes.

