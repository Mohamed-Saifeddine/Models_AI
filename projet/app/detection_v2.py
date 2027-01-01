"""Détecteurs de production. Les évaluations historiques conservent leur référence."""
from dataclasses import replace
from functools import lru_cache
import hashlib
import json

import joblib
import numpy as np

from . import audio, media, text_model
from .review import review

MODELS = text_model.ROOT / "modeles"
METADATA = MODELS / "detection-v2.json"
MIN_SIMILARITY = 0.75
INJURY_THRESHOLD = 0.5


@lru_cache(maxsize=2)
def load_model(name):
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    path = MODELS / f"{name}-v2.joblib"
    if hashlib.sha256(path.read_bytes()).hexdigest() != metadata["poids"][name]:
        raise RuntimeError(f"Empreinte du modèle {name} invalide.")
    return joblib.load(path)


def written_scores(texts, model=None):
    if not texts:
        return []
    if model is None:
        model = load_model("texte")
    return [
        1.0 if text_model.EXPLICIT_SPEECH.search(text) or text_model.MASKED_PROFANITY.search(text)
        else float(score)
        for text, score in zip(texts, model.predict_proba(texts)[:, 1], strict=True)
    ]


def refine_illustrations(evidence, embeddings, model=None):
    if model is None:
        model = load_model("blessures")
    vectors = np.asarray(embeddings)
    probabilities = model.predict_proba(vectors)[:, 1]
    similarities = (vectors @ model.illustration_vectors_.T).max(axis=1)
    result = []
    for signal, probability, similarity in zip(evidence, probabilities, similarities, strict=True):
        # La correction est limitée aux dessins proches du corpus et aux signaux de blessure.
        if (similarity >= MIN_SIMILARITY and probability < INJURY_THRESHOLD
                and signal.illustrated_injury >= media.VISION_THRESHOLD
                and signal.firearm_margin < media.FIREARM_FRAME_MARGIN):
            result.append(replace(signal, illustrated_injury=0.0, sport=0.0))
        else:
            result.append(signal)
    return result


def vision_detector(images):
    return media.vision_evidence(images, classifier=refine_illustrations)


def analyse_publication(title, description, video, thumbnail, language='fr'):
    return review(title, description, video, thumbnail, publication=True,
                  written_detector=written_scores, vision_detector=vision_detector,
                  speech_detector=audio.candidates, speech_language=language)
