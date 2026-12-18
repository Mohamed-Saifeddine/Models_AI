"""Entraîne et versionne le classificateur écrit utilisé en production."""
import hashlib
import json

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import make_pipeline
from sklearn.svm import LinearSVC

from app import text_model as text


def main():
    rows = text.read_examples(text.DATA / "entrainement-texte.jsonl")
    sentences, labels = [row["texte"] for row in rows], [row["a_signaler"] for row in rows]
    candidates = {
        "regression_logistique": text.make_text_model(),
        "naive_bayes": make_pipeline(TfidfVectorizer(analyzer="char", ngram_range=(2, 5), sublinear_tf=True),
                                     MultinomialNB()),
        "svm_lineaire": make_pipeline(TfidfVectorizer(analyzer="char", ngram_range=(2, 5), sublinear_tf=True),
                                      LinearSVC(random_state=7)),
    }
    split = StratifiedKFold(n_splits=5, shuffle=True, random_state=7)
    comparison = {}
    for name, pipeline in candidates.items():
        values = cross_val_score(pipeline, sentences, labels, cv=split, scoring="f1")
        comparison[name] = {"f1_moyen": round(float(values.mean()), 4),
                            "ecart_type": round(float(values.std()), 4)}
    model = text.fit_text_model()
    text.TEXT_MODEL_PATH.parent.mkdir(exist_ok=True)
    temporary = text.TEXT_MODEL_PATH.with_suffix(".tmp")
    joblib.dump(model, temporary, compress=3)
    temporary.replace(text.TEXT_MODEL_PATH)
    metadata = {"modele": "regression_logistique", "exemples": len(rows),
                "signature": text.model_signature(),
                "sha256_modele": hashlib.sha256(text.TEXT_MODEL_PATH.read_bytes()).hexdigest(),
                "comparaison_validation_croisee": comparison,
                "choix": "Régression logistique retenue pour son score continu compatible avec les seuils existants."}
    text.TEXT_MODEL_METADATA.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(comparison, ensure_ascii=False))


if __name__ == "__main__":
    main()
