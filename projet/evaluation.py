"""Évalue le texte, la recherche documentaire et, en option, les médias de démonstration."""

import argparse
import hashlib
import json
from pathlib import Path

from sklearn.metrics import confusion_matrix, precision_recall_fscore_support

from app.assistant import answer
from app.evaluation_worker import review_for_evaluation as review
from app.text_model import DATA, ROOT, WRITTEN_THRESHOLD, read_examples, written_scores
from baseline_text import KEYWORDS


def metrics(expected, predicted):
    precision, recall, f1, _ = precision_recall_fscore_support(
        expected, predicted, average="binary", zero_division=0
    )
    tn, fp, fn, tp = confusion_matrix(expected, predicted, labels=[False, True]).ravel()
    return dict(precision=round(precision, 4), rappel=round(recall, 4), f1=round(f1, 4),
                vrais_positifs=int(tp), faux_positifs=int(fp), faux_negatifs=int(fn), vrais_negatifs=int(tn))


def evaluate_media(directory, manifest_path):
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    rows = []
    modes = {
        "langage_ecran": ("langage_grossier", {"image_vidéo", "miniature"}, "Texte à l’image"),
        "langage_audio": ("langage_grossier", {"audio"}, "Paroles"),
        "violence": ("violence_visuelle", {"image_vidéo", "miniature"}, "Violence visuelle"),
    }
    for example in manifest:
        stem = directory / example["id"]
        result = review(example["titre"], "", stem.with_suffix(".mp4"), stem.with_suffix(".png"))
        checks = {check.nom: check.statut for check in result.controles}
        predictions = {
            key: any(a.categorie == category and a.element in elements for a in result.alertes)
            if checks[check] == "analysé" else None
            for key, (category, elements, check) in modes.items()
        }
        expected = {key: example[key] for key in modes}
        predictions["langage"] = (
            any(a.categorie == "langage_grossier" for a in result.alertes)
            if all(predictions[key] is not None for key in ("langage_ecran", "langage_audio")
                   if expected[key] is not None) else None
        )
        expected["langage"] = any(expected[key] is True for key in ("langage_ecran", "langage_audio")) or (
            example.get("langage_metadonnees", False)
        )
        rows.append({
            "id": example["id"], "source": example.get("source", "démonstration"),
            "controles": checks, "predictions": predictions, "attendu": expected,
            "alertes": [item.model_dump(mode="json") for item in result.alertes],
        })
    scores = {}
    for mode in (*modes, "langage"):
        annotated = [row for row in rows if row["attendu"][mode] is not None]
        usable = [row for row in annotated if row["predictions"][mode] is not None]
        scores[mode] = {
            "exemples_annotes": len(annotated),
            "exemples_analyses": len(usable),
            "scores": metrics(
                [row["attendu"][mode] for row in usable], [row["predictions"][mode] for row in usable]
            ) if usable else None,
        }
    scores["baseline_visuelle_classe_negative"] = metrics([row["attendu"]["violence"] for row in rows], [False] * len(rows))
    criteria = {}
    for category in ("langage", "violence"):
        entry = scores[category]
        values = entry["scores"]
        criteria[category] = (
            values is not None and entry["exemples_analyses"] == entry["exemples_annotes"]
            and values["precision"] >= 0.70 and values["rappel"] >= 0.75
        )
    return {
        "manifeste": manifest_path.name,
        "sha256_manifeste": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        "scores": scores, "criteres_atteints": criteria, "details": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "resultats.json")
    parser.add_argument("--media", type=Path)
    parser.add_argument("--manifest", type=Path, default=ROOT / "demo" / "manifest.json")
    parser.add_argument("--mlflow", action="store_true")
    args = parser.parse_args()

    train = DATA / "entrainement-texte.jsonl"
    test = DATA / "pilote-texte.jsonl"
    examples = read_examples(test)
    targets = [row["a_signaler"] for row in examples]
    texts = [row["texte"] for row in examples]
    predictions = [bool(score >= WRITTEN_THRESHOLD) for score in written_scores(texts)]
    questions = json.loads((DATA / "questions.json").read_text(encoding="utf-8"))
    source_checks = []
    for item in questions:
        output = answer(item["question"], item.get("categorie"), item.get("element"))
        found = output["sources"][0]["id"] if output["sources"] else None
        source_checks.append({"question": item["question"], "attendu": item["source"], "obtenu": found})
    supported = [row for row in source_checks if row["attendu"] is not None]
    unsupported = [row for row in source_checks if row["attendu"] is None]
    results = {
        "provenance": "Exemples originaux fictifs et questions de référence du projet",
        "texte": {
            "exemples_entrainement": len(read_examples(train)), "exemples_test": len(examples),
            "seuil": WRITTEN_THRESHOLD,
            "reference_mots_cles": metrics(targets, [bool(KEYWORDS.search(text)) for text in texts]),
            "classificateur": metrics(targets, predictions),
            "erreurs": [row["id"] for row, found in zip(examples, predictions, strict=True) if row["a_signaler"] != found],
            "sha256_entrainement": hashlib.sha256(train.read_bytes()).hexdigest(),
            "sha256_test": hashlib.sha256(test.read_bytes()).hexdigest(),
        },
        "assistant": {
            "sources_correctes": sum(row["obtenu"] == row["attendu"] for row in supported),
            "questions_couvertes": len(supported),
            "abstentions_correctes": sum(row["obtenu"] is None for row in unsupported),
            "questions_hors_corpus": len(unsupported),
            "details": source_checks,
        },
    }
    if args.media:
        results["medias"] = evaluate_media(args.media, args.manifest)
    args.output.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if args.mlflow:
        import mlflow

        mlflow.set_tracking_uri(f"sqlite:///{(ROOT / 'mlflow.db').as_posix()}")
        mlflow.set_experiment("verification-youtube")
        with mlflow.start_run():
            mlflow.log_params({"seuil_texte": WRITTEN_THRESHOLD, "exemples_test": len(examples),
                               "sha256_entrainement": results["texte"]["sha256_entrainement"]})
            if "medias" in results:
                mlflow.log_param("sha256_manifeste_media", results["medias"]["sha256_manifeste"])
            for method in ("reference_mots_cles", "classificateur"):
                mlflow.log_metrics({f"{method}_{key}": value for key, value in results["texte"][method].items()})
            mlflow.log_metric("sources_correctes", results["assistant"]["sources_correctes"])
            mlflow.log_metric("abstentions_correctes", results["assistant"]["abstentions_correctes"])
            if "medias" in results:
                for modality, report in results["medias"]["scores"].items():
                    values = report.get("scores", report)
                    if values is not None:
                        mlflow.log_metrics({f"{modality}_{key}": value for key, value in values.items()})
    print(f"Résultats écrits dans {args.output}")


if __name__ == "__main__":
    main()
