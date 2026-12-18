"""Évalue les classes couteau et ciseaux par photographie."""
import hashlib
import json
from pathlib import Path

from app import media, objects
from evaluation import metrics

ROOT = Path(__file__).resolve().parent
LOT = ROOT / "validation_yolo"


def main():
    rows = json.loads((LOT / "manifest.json").read_text(encoding="utf-8"))
    details = []
    for row in rows:
        path = LOT / "images" / row["file"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"]
        detected = objects.detect(media.load_image(path))
        details.append({"id": row["id"], "attendu": row["attendu"],
                        "detections": [{"classe": item.label, "score": round(item.confidence, 3),
                                        "cadre": item.box} for item in detected]})
    scores = {
        label: metrics([label in row["attendu"] for row in details],
                       [any(item["classe"] == label for item in row["detections"]) for row in details])
        for label in objects.CLASSES.values()
    }
    scores["objet_cible"] = metrics([bool(row["attendu"]) for row in details],
                                   [bool(row["detections"]) for row in details])
    report = {"modele": objects.MODEL.name, "sha256_modele": hashlib.sha256(objects.MODEL.read_bytes()).hexdigest(),
              "seuil_confiance": objects.MIN_CONFIDENCE, "images": len(details),
              "scores": scores, "details": details}
    (ROOT / "resultats-yolo.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8")


if __name__ == "__main__":
    main()
