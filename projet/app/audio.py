"""Détection des expressions orales françaises et marocaines avec minutage."""
import re
import unicodedata

from .text_model import AUDIO_THRESHOLD, EXPLICIT_SPEECH

# Formes arabes et translittérations. Conserver les frontières de mots pour éviter
# les correspondances à l'intérieur d'un mot neutre.
DARIJA = re.compile(
    r"\b(?:و?(?:ال|ل)?خرا|و?(?:ال|ل)?ت[قڨگ]ا?و[دض]|و?مكلخ|و?(?:ال|ل)حمار|"
    r"(?:l)?khra|t(?:9|q|g)aw(?:e|a)?d|mkelakh|l7mar)\b", re.IGNORECASE
)


# Indices phonétiques ambigus. Ils déclenchent une réécoute, jamais une correction automatique.
AMBIGUOUS = re.compile(
    r"\bbord[éeè]les?\b|\bquelle\s+salle?\s+(?:au|aux|o)\s+pri(?:x|s)?\b|"
    r"\bه(?:ا)?[ي]?د(?:ش(?:ي)?|ا)?\s+(?:ال|ل)?خ[و]ر[اة]\b|"
    r"\bسير(?:و)?\s*تا\s*قول\b|\bسير(?:و)?ت\s+قدوم\b|\bو?ما\s+كليلخ\b"
)


def normalized(text):
    plain = unicodedata.normalize("NFKC", text.casefold())
    return re.sub(r"[\u0640\u064b-\u065f\u0670]", "", plain)


def explicit(text):
    value = normalized(text)
    return bool(EXPLICIT_SPEECH.search(value) or DARIJA.search(value))


def candidates(segments):
    from .detection_v2 import load_model

    if not segments:
        return
    scores = load_model("texte").predict_proba([segment.text for segment in segments])[:, 1]
    for segment, score in zip(segments, scores, strict=True):
        matches = [word for word in segment.words if explicit(word.text)]
        if matches:
            for word in matches:
                yield word.start, word.end, word.text, 1.0
        elif explicit(segment.text):
            yield segment.start, segment.end, segment.text, 1.0
        elif AMBIGUOUS.search(normalized(segment.text)):
            yield segment.start, segment.end, "À réécouter · " + segment.text, AUDIO_THRESHOLD
        elif score >= AUDIO_THRESHOLD:
            yield segment.start, segment.end, segment.text, float(score)
