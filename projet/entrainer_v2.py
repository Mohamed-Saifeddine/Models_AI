"""Entraînement reproductible et évaluation des deux classificateurs supervisés."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
import numpy as np
import sklearn
from sklearn.linear_model import LogisticRegression

from app import media, text_model, detection_v2
from app.review import visual_alerts
from evaluation import metrics

ROOT = text_model.ROOT
DATA = text_model.DATA
TRAIN = DATA / "texte-train-v2.jsonl"
TEST = DATA / "texte-test-v2.jsonl"
FEATURES = DATA / "clip-v2.npz"
BASE = DATA / "entrainement-texte.jsonl"
FILES = (BASE, TRAIN, TEST, FEATURES, ROOT / "illustrations.py", ROOT / "extraire_clip.py",
         ROOT / "validation_detection/manifest.json", ROOT / "app/detection_v2.py", ROOT / "app/audio.py",
         ROOT / "app/text_model.py", ROOT / "app/media.py", ROOT / "app/review.py",
         ROOT / "entrainer_v2.py", ROOT / "uv.lock", ROOT / "modeles/texte.joblib",
         ROOT / "modeles/texte.json", ROOT / "evaluation.py")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compare(rows, before, after):
    target = [row["attendu"] for row in rows]
    return {
        "reference": metrics(target, before),
        "v2": metrics(target, after),
        "details": [dict(row, reference=bool(old), v2=bool(new))
                    for row, old, new in zip(rows, before, after, strict=True)],
    }


def train_text():
    training = text_model.read_examples(BASE) + text_model.read_examples(TRAIN)
    test = text_model.read_examples(TEST)
    if {r["texte"].casefold() for r in training} & {r["texte"].casefold() for r in test}:
        raise ValueError("Une phrase de test figure dans l'entraînement.")
    model = text_model.make_text_model().fit(
        [r["texte"] for r in training], [r["a_signaler"] for r in training]
    )
    texts = [r["texte"] for r in test]
    rows = [{"id": r["id"], "groupe": r["groupe"], "attendu": r["a_signaler"]} for r in test]
    old = np.array(text_model.written_scores(texts)) >= text_model.WRITTEN_THRESHOLD
    new = np.array(detection_v2.written_scores(texts, model)) >= text_model.WRITTEN_THRESHOLD
    result = {"texte": compare(rows, old, new)}
    for group in sorted({r["groupe"] for r in rows}):
        subset = [i for i, r in enumerate(rows) if r["groupe"] == group]
        result[f"texte_{group}"] = compare([rows[i] for i in subset], old[subset], new[subset])
    return model, result, len(training)


def visual_decisions(evidence):
    return [bool(list(visual_alerts([("miniature", None, None)], [score], None)))
            for score in evidence]


def train_vision():
    with np.load(FEATURES, allow_pickle=False) as archive:
        if archive["revision"].item() != media.CLIP_REVISION:
            raise ValueError("La révision CLIP ne correspond pas.")
        features = archive["features"]
        rows = json.loads(archive["metadata"].item())
    if len(features) != len(rows) or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Jeu d'images incohérent.")
    train = [i for i, row in enumerate(rows) if row["lot"] == "train"]
    if not train or not np.isfinite(features).all() or features.shape[1] != 512:
        raise ValueError("Représentations CLIP invalides.")
    model = LogisticRegression(C=10, random_state=7).fit(
        features[train], [rows[i]["attendu"] for i in train]
    )
    model.illustration_vectors_ = features[train]
    results = {}
    for split in ("test", "historique", "reserve"):
        if not any(r["lot"] == split for r in rows):
            raise ValueError(f"Lot absent : {split}")
        indices = [i for i, row in enumerate(rows) if row["lot"] == split]
        test = [rows[i] for i in indices]
        evidence = [media.VisualEvidence(**r["indice"]) for r in test]
        refined = detection_v2.refine_illustrations(evidence, features[indices], model)
        labels = [{"id": r["id"], "attendu": r["attendu"]} for r in test]
        results[f"images_{split}"] = compare(labels, visual_decisions(evidence), visual_decisions(refined))
        results[f"classificateur_{split}"] = compare(
            labels, visual_decisions(evidence), model.predict(features[indices])
        )
    return model, results, len(train)


def record(metadata, directory):
    import mlflow

    mlflow.set_tracking_uri(f"sqlite:///{(ROOT / 'mlflow.db').as_posix()}")
    mlflow.set_experiment("verification-youtube")
    with mlflow.start_run(run_name="entrainement-v2", tags={"origine": "entrainement", "version": "v2"}) as run:
        mlflow.log_params(metadata["parametres"])
        mlflow.log_params({f"taille_{lot}": len(report["details"])
                           for lot, report in metadata["resultats"].items()})
        mlflow.log_params({f"sha256_{name}": sha(path) for name, path in
                           (("train", TRAIN), ("test", TEST), ("clip", FEATURES))})
        mlflow.log_params({f"sha256_{name}": digest for name, digest in metadata["poids"].items()})
        for lot, report in metadata["resultats"].items():
            if lot.startswith("images_") or lot == "texte":
                mlflow.log_metrics({
                    f"{lot}_faux_positifs_evites": report["reference"]["faux_positifs"] - report["v2"]["faux_positifs"],
                    f"{lot}_positifs_supplementaires": report["v2"]["vrais_positifs"] - report["reference"]["vrais_positifs"],
                })
            for version in ("reference", "v2"):
                mlflow.log_metrics({f"{lot}_{version}_{k}": v for k, v in report[version].items()})
        for path in FILES:
            folder = Path("entrees") / path.relative_to(ROOT).parent
            mlflow.log_artifact(str(path), artifact_path=folder.as_posix())
        mlflow.log_artifacts(str(directory), artifact_path="modeles")
        print("MLflow", run.info.run_id, flush=True)


def main():
    text, text_results, n_text = train_text()
    vision, vision_results, n_images = train_vision()
    metadata = {
        "parametres": {"texte_train": n_text, "images_train": n_images, "clip": media.CLIP_ID,
                       "revision": media.CLIP_REVISION, "seuil_texte": text_model.WRITTEN_THRESHOLD,
                       "seuil_blessures": detection_v2.INJURY_THRESHOLD,
                       "similarite_min": detection_v2.MIN_SIMILARITY, "C_texte": 8, "C_vision": 10, "graine": 7,
                       "ngrammes": "2-5", "sklearn": sklearn.__version__},
        "donnees": {p.relative_to(ROOT).as_posix(): sha(p) for p in FILES},
        "resultats": {**text_results, **vision_results},
        "poids": {},
    }
    with TemporaryDirectory(dir=detection_v2.MODELS) as tmp:
        directory = Path(tmp)
        for name, model in (("texte", text), ("blessures", vision)):
            artifact = directory / f"{name}-v2.joblib"
            joblib.dump(model, artifact, compress=3)
            metadata["poids"][name] = sha(artifact)
        report = directory / detection_v2.METADATA.name
        report.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
        for lot, result in metadata["resultats"].items():
            print(lot, [(result[v]["vrais_positifs"], result[v]["faux_positifs"]) for v in ("reference", "v2")])
        record(metadata, directory)
        for artifact in sorted(directory.glob("*.joblib")):
            artifact.replace(detection_v2.MODELS / artifact.name)
        report.replace(detection_v2.METADATA)


if __name__ == "__main__":
    main()
