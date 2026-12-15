"""Compare les alertes vidéo avant et après confirmation visuelle, par extrait."""
import argparse
import json
from pathlib import Path

from app import media
from app.review import visual_alerts
from evaluation_sport import metrics

ROOT = Path(__file__).resolve().parent


def load_manifest(name):
    return json.loads((ROOT / name / "manifest.json").read_text(encoding="utf-8"))


def analyze(lot, row):
    path = ROOT / lot / "medias" / (row["id"] + ".mp4")
    frames, duration, _ = media.video_frames(path)
    images = [("image_vidéo", second, image) for second, image in frames]
    evidence = media.vision_evidence([image for _, image in frames])
    result = {"id": row["id"], "classe": row["label"], "source": row["source"]}
    for name, confirm in (("avant", False), ("apres", True)):
        alerts = visual_alerts(images, evidence, duration, require_confirmation=confirm, check_transport=False, check_illustrated_injury=False)
        result[name] = [[alert.debut_s, alert.fin_s] for alert in alerts]
    return result


def evaluate():
    results = {}
    fitted_urls = set()
    for name, phase in (("validation_ordinaire", "reglage"),
                        ("validation_sport", "regression_sport"),
                        ("validation_precision", "test_independant")):
        manifest = load_manifest(name)
        source_urls = {source["url"] for source in manifest["sources"].values()}
        if phase == "test_independant" and not fitted_urls.isdisjoint(source_urls):
            raise ValueError("Une source de test a déjà servi au réglage.")
        fitted_urls.update(source_urls)
        rows = []
        for row in manifest["clips"]:
            if row["split"] == "test":
                rows.append(analyze(name, row))
                print(row["id"], flush=True)
        results[phase] = {"avant": metrics(rows, "avant"), "apres": metrics(rows, "apres"), "details": rows}
    return {
        "marges": {
            "tir_isole": media.FIREARM_FRAME_MARGIN,
            "tir_sur_images_voisines": media.FIREARM_NEIGHBOR_MARGIN,
            "altercation_face_aux_gestes": media.ASSAULT_GESTURE_MARGIN,
        },
        "lots": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "resultats-precision.json")
    args = parser.parse_args()
    args.output.write_text(json.dumps(evaluate(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
