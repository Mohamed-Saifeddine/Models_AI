import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path

import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "donnees"
TEXT_MODEL_PATH = ROOT / "modeles" / "texte.joblib"
TEXT_MODEL_METADATA = ROOT / "modeles" / "texte.json"
TEXT_THRESHOLD = 0.56
WRITTEN_THRESHOLD = 0.62
AUDIO_THRESHOLD = 0.74
EXPLICIT_SPEECH = re.compile(
    r"\b(?:bordel|merde|putain|saloperie|chi(?:er|ant|ante|ants|antes)|"
    r"conneries?|encul(?:é|ée|és|ées)|connard(?:s)?|connasse(?:s)?|"
    r"emmerd(?:e|es|er|ant|ante|ement)s?)\b",
    re.IGNORECASE,
)


MASKED_PROFANITY = re.compile(
    r"(?:\bm[\*#•_]rde\b|\bp[\*#•_]tain\b|\bb[\*#•_]rdel\b)", re.IGNORECASE,
)


def read_examples(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def make_text_model():
    return make_pipeline(
        TfidfVectorizer(analyzer="char", ngram_range=(2, 5), sublinear_tf=True),
        LogisticRegression(C=8, random_state=7),
    )


def model_signature():
    return {
        "sklearn": sklearn.__version__,
        "sha256_donnees": hashlib.sha256((DATA / "entrainement-texte.jsonl").read_bytes()).hexdigest(),
        "sha256_code": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }


def fit_text_model():
    examples = read_examples(DATA / "entrainement-texte.jsonl")
    return make_text_model().fit([row["texte"] for row in examples], [row["a_signaler"] for row in examples])


@lru_cache(maxsize=1)
def text_model():
    if TEXT_MODEL_PATH.exists() and TEXT_MODEL_METADATA.exists():
        import joblib

        metadata = json.loads(TEXT_MODEL_METADATA.read_text(encoding="utf-8"))
        if (metadata["signature"] == model_signature()
                and metadata["sha256_modele"] == hashlib.sha256(TEXT_MODEL_PATH.read_bytes()).hexdigest()):
            return joblib.load(TEXT_MODEL_PATH)
    return fit_text_model()


def text_scores(texts):
    return text_model().predict_proba(texts)[:, 1] if texts else []


def written_scores(texts):
    scores = text_scores(texts)
    return [
        1.0 if EXPLICIT_SPEECH.search(text) or MASKED_PROFANITY.search(text) else float(score)
        for text, score in zip(texts, scores, strict=True)
    ]


def audio_alert_candidates(segments):
    scores = text_scores([segment.text for segment in segments])
    for segment, score in zip(segments, scores, strict=True):
        words = [word for word in segment.words if EXPLICIT_SPEECH.search(word.text)]
        if words:
            for word in words:
                yield word.start, word.end, word.text, 1.0
        elif EXPLICIT_SPEECH.search(segment.text):
            yield segment.start, segment.end, segment.text, 1.0
        elif score >= AUDIO_THRESHOLD:
            yield segment.start, segment.end, segment.text, float(score)
