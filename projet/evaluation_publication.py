"""Évalue le rapport enrichi sur un lot original sans réglage du détecteur."""
import argparse
import json
from pathlib import Path

from app.evaluation_worker import review_batch_for_evaluation
from evaluation import metrics

HERE = Path(__file__).resolve().parent
LOT = HERE / "validation_publication"
MODES = {
    "metadonnees": ("Métadonnées", "langage_grossier", "titre"),
    "audio": ("Paroles", "langage_grossier", "audio"),
    "ocr": ("Texte à l’image", "langage_grossier", "image_vidéo"),
    "violence": ("Violence visuelle", "violence_visuelle", "image_vidéo"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "resultats-publication.json")
    args = parser.parse_args()
    manifest = json.loads((LOT / "manifest.json").read_text(encoding="utf-8"))
    details = []
    jobs = [(row["titre"], "", LOT / "medias" / (row["id"] + ".mp4"), None) for row in manifest]
    results = review_batch_for_evaluation(jobs, publication=True)
    for row, (report, _) in zip(manifest, results, strict=True):
        controls = {check.nom: check.statut for check in report.controles}
        decisions = {}
        for mode, (check, category, element) in MODES.items():
            if controls[check] != "analysé":
                raise RuntimeError(f"Contrôle {check} indisponible pour {row['id']}")
            decisions[mode] = any(
                (alert.categorie, alert.element) == (category, element) for alert in report.alertes
            )
        for alert in report.alertes:
            assert alert.source.url.startswith("https://support.google.com/youtube/")
            if alert.debut_s is not None:
                assert alert.image_jpeg_base64 and alert.image_seconde is not None
        details.append({"id": row["id"], "attendu": row["attendu"], "predictions": decisions})
        print(row["id"], flush=True)
    scores = {
        mode: metrics([row["attendu"][mode] for row in details],
                      [row["predictions"][mode] for row in details])
        for mode in MODES
    }
    result = {"clips": len(details), "scores": scores, "details": details}
    args.output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )


if __name__ == "__main__":
    main()
