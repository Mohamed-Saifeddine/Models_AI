"""Publie les résultats vérifiés par DVC dans une exécution MLflow locale."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys

import mlflow
import yaml


ROOT = Path(__file__).resolve().parent
REPORTS = {
    "pilote": "resultats-texte-final.json",
    "calibration": "resultats-calibration-final.json",
    "chronometrage": "resultats-chronometrage-final.json",
    "publication": "resultats-publication-final.json",
    "yolo": "resultats-yolo.json",
    "modele": "modeles/texte.json",
}


def collect_metrics(reports):
    metrics = {}

    def add_scores(prefix, scores):
        for name, value in scores.items():
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                metrics[f"{prefix}_{name}"] = value

    pilot = reports["pilote"]
    for method in ("reference_mots_cles", "classificateur"):
        add_scores(method, pilot["texte"][method])
    add_scores("assistant", pilot["assistant"])
    for name, values in reports["modele"]["comparaison_validation_croisee"].items():
        add_scores(f"cv_{name}", values)
    for name, row in reports["calibration"]["medias"]["scores"].items():
        values = row.get("scores", row)
        if values is not None:
            add_scores(f"calibration_{name}", values)
    for lot in ("chronometrage", "publication", "yolo"):
        for name, values in reports[lot]["scores"].items():
            add_scores(f"{lot}_{name}", values)
    add_scores("transcription", reports["chronometrage"]["transcription"])
    return metrics


def main():
    status = subprocess.check_output(
        [sys.executable, "-m", "dvc", "status", "--json"], cwd=ROOT
    )
    if json.loads(status):
        raise SystemExit("Résultats DVC périmés. Exécutez dvc repro avant le suivi MLflow.")

    lock = ROOT / "dvc.lock"
    stages = yaml.safe_load(lock.read_text(encoding="utf-8"))["stages"]
    outputs = {row["path"]: row["md5"] for stage in stages.values() for row in stage.get("outs", [])}
    reports = {}
    for name, relative in REPORTS.items():
        content = (ROOT / relative).read_bytes()
        if hashlib.md5(content).hexdigest() != outputs[relative]:
            raise SystemExit(f"Le fichier {relative} diffère de dvc.lock.")
        reports[name] = json.loads(content)

    model = ROOT / "modeles/texte.joblib"
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    if digest != reports["modele"]["sha256_modele"]:
        raise SystemExit("Le modèle texte diffère de ses métadonnées.")

    metrics = collect_metrics(reports)
    params = {
        "sha256_dvc_lock": hashlib.sha256(lock.read_bytes()).hexdigest(),
        "sha256_modele_texte": digest,
        "sha256_modele_yolo": reports["yolo"]["sha256_modele"],
        "seuil_texte": reports["pilote"]["texte"]["seuil"],
        "seuil_yolo": reports["yolo"]["seuil_confiance"],
        "tolerance_s": reports["chronometrage"]["tolerance_s"],
        "exemples_entrainement": reports["modele"]["exemples"],
        "exemples_test": reports["pilote"]["texte"]["exemples_test"],
        "clips_chronometrage": reports["chronometrage"]["clips"],
        "clips_publication": reports["publication"]["clips"],
        "images_yolo": reports["yolo"]["images"],
    }
    mlflow.set_tracking_uri(f"sqlite:///{(ROOT / 'mlflow.db').as_posix()}")
    mlflow.set_experiment("verification-youtube")
    with mlflow.start_run(run_name="bilan-multimodal", tags={"origine": "resultats_dvc"}) as run:
        mlflow.log_params(params)
        mlflow.log_metrics(metrics)
        for relative in REPORTS.values():
            mlflow.log_artifact(str(ROOT / relative), artifact_path="resultats")
        mlflow.log_artifact(str(model), artifact_path="modele")
        mlflow.log_artifact(str(lock), artifact_path="reproductibilite")
        mlflow.log_artifact(str(ROOT / "dvc.yaml"), artifact_path="reproductibilite")
        print(f"MLflow {run.info.run_id} — {len(metrics)} métriques enregistrées")


if __name__ == "__main__":
    main()
