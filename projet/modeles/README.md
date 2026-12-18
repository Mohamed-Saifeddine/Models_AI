# Modèles servis par l’application

- **texte.joblib** contient le classificateur TF-IDF et régression logistique entraîné sur les 80 phrases du groupe. texte.json contient la comparaison, les empreintes de code et de données. Le serveur charge l’artefact dans un environnement compatible et peut réentraîner la même pipeline si les entrées changent.
- **yolox_s.onnx** contient les poids COCO du détecteur YOLOX-S officiel (35,9 Mo), exportés par Megvii en version 0.1.1rc0. SHA-256 c5c2d13e59ae883e6af3b45daea64af4833a4951c92d116ec270d9ddbe998063. Le code de décodage local s’appuie sur sa documentation ONNXRuntime. [Poids officiels](https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_s.onnx) · [Licence Apache 2.0](LICENSE-YOLOX.txt)

Réentraîner après modification des annotations avec la commande.

    uv run --no-sync dvc repro entrainement_texte

Les poids de vision CLIP et de transcription Whisper sont identifiés par leurs révisions dans app/media.py.
