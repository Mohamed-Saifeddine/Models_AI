"""Évaluation de Whisper sur des pistes identiques, avec suivi MLflow local."""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import statistics
import time
import wave

from app import audio, media, text_model
from evaluation import metrics
from evaluation_chronometrage import matches, word_errors

ROOT = Path(__file__).resolve().parent
LOT = ROOT / "validation_audio"
CHRONO = ROOT / "chronometrage"
MODELS = {"base": media.WHISPER_BASE_REVISION, "small": media.WHISPER_REVISION}


def read_json(path):
    return json.loads(path.read_text(encoding="utf8"))


def samples():
    for row in read_json(CHRONO / "annotations.json"):
        path = CHRONO / "medias" / (row["id"] + ".mp4")
        yield "fr_chronometrage", "fr", path, row["transcription"], row["intervalles_s"]["audio"]
    for file, source in (("phrases.json", "synthese"), ("naturel.json", "naturel"), ("reserve.json", "reserve"), ("confirmation.json", "confirmation")):
        for row in read_json(LOT / file):
            path = LOT / (row["id"] + ".wav")
            if source == "naturel" and hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
                raise ValueError(f"Fichier modifié : {path}")
            with wave.open(str(path)) as stream:
                duration = stream.getnframes() / stream.getframerate()
            intervals = [[0, duration]] if row.get("expected") else []
            yield row["language"] + "_" + source, row["language"], path, row["transcription"], intervals


def summarize(rows):
    result = {
        "clips": len(rows), "duree_s": sum(r["duree_s"] for r in rows),
        "erreurs_mots": sum(r["erreurs_mots"] for r in rows),
        "mots": sum(r["mots"] for r in rows),
        "latence_mediane_s": statistics.median(r["latence_s"] for r in rows),
    }
    result["wer"] = result["erreurs_mots"] / result["mots"]
    result["temps_reel"] = sum(r["latence_s"] for r in rows) / result["duree_s"]
    for version in ("reference", "ameliore"):
        expected = [bool(row["attendu"]) for row in rows]
        predicted = [bool(row[version]) for row in rows]
        values = metrics(expected, predicted)
        if not any(expected):
            # Un lot uniquement négatif ne permet pas de mesurer le rappel.
            for key in ("rappel", "precision", "f1"):
                values.pop(key)
        result.update({version + "_" + k: v for k, v in values.items()})
        true_intervals = sum(len(matches(r["attendu"], r[version], compare_start=False)) for r in rows)
        result[version + "_intervalles_retrouves"] = true_intervals
        result[version + "_intervalles_predits"] = sum(len(r[version]) for r in rows)
    result["intervalles_attendus"] = sum(len(r["attendu"]) for r in rows)
    return result


def score_rows(rows):
    for row in rows:
        row["erreurs_mots"], row["mots"] = word_errors(row["cible"], row["transcription"])
        segments = [media.SpeechSegment(s["start"], s["end"], s["text"],
                    tuple(media.SpeechWord(**word) for word in s["words"])) for s in row["segments"]]
        for name, detector in (("reference", text_model.audio_alert_candidates), ("ameliore", audio.candidates)):
            row[name] = [[start, end] for start, end, _, _ in detector(segments)]
    groups = {name: summarize([r for r in rows if r["lot"] == name]) for name in sorted({r["lot"] for r in rows})}
    groups["total"] = summarize(rows)
    return groups


def evaluate(variant, saved=None):
    if media.speech_model_variant != variant:
        raise ValueError("Définir APP_WHISPER_MODEL avant le lancement.")
    start = time.perf_counter()
    media.whisper_model()
    load_time = time.perf_counter() - start
    if media.speech_model_variant != variant:
        raise RuntimeError("Repli mémoire détecté. Mesure annulée pour éviter une attribution erronée.")
    rows = []
    cached = {row["id"]: row for row in saved["details"]} if saved else {}
    for group, language, path, reference, expected in samples():
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        previous = cached.get(path.stem)
        if previous and previous["sha256"] == digest and previous["langue"] == language:
            rows.append({**previous, "attendu": expected, "cible": reference})
            continue
        if path.suffix == ".wav":
            with wave.open(str(path)) as stream:
                duration = stream.getnframes() / stream.getframerate()
            fmt = "wav"
        else:
            import av
            with av.open(str(path)) as container:
                duration = container.duration / av.time_base
            fmt = "mov"
        start = time.perf_counter()
        segments = media.transcribe(path, duration, language=language, container_format=fmt)
        elapsed = time.perf_counter() - start
        hypothesis = " ".join(s.text for s in segments)
        errors, count = word_errors(reference, hypothesis)
        row = {"id": path.stem, "lot": group, "langue": language, "duree_s": duration,
               "sha256": digest, "attendu": expected,
               "transcription": hypothesis, "cible": reference, "erreurs_mots": errors, "mots": count,
               "latence_s": round(elapsed, 4), "segments": [asdict(s) for s in segments]}
        rows.append(row)
        print(path.stem, hypothesis, flush=True)
    media.whisper_model.cache_clear()
    return {"modele": variant, "revision": MODELS[variant], "chargement_s": load_time, "details": rows}


def track(result, path):
    import mlflow

    mlflow.set_tracking_uri(f"sqlite:///{(ROOT / 'mlflow.db').as_posix()}")
    mlflow.set_experiment("verification-youtube-audio")
    model = result["modele"]
    with mlflow.start_run(run_name=f"whisper-{model}", tags={"source": result["source"]}) as run:
        mlflow.log_params({"modele": model, "revision": result["revision"], "device": "cpu", "int8": True,
                           "threads": 2, "beam_size": 5, "seuil": text_model.AUDIO_THRESHOLD,
                           "language": "fr/ar explicite", "clips": len(result["details"]),
                           "sha256_detecteur": hashlib.sha256((ROOT / "app/audio.py").read_bytes()).hexdigest(),
                           "sha256_modele_texte": hashlib.sha256((ROOT / "modeles/texte-v2.joblib").read_bytes()).hexdigest()})
        mlflow.log_metrics({f"{group}_{key}": value for group, scores in result["scores"].items()
                            for key, value in scores.items()})
        mlflow.log_metric("chargement_s", result["chargement_s"])
        mlflow.log_artifact(str(path), "resultats")
        for file in (LOT / "naturel.json", LOT / "phrases.json", LOT / "reserve.json", LOT / "confirmation.json", CHRONO / "annotations.json",
                     ROOT / "app/audio.py", ROOT / "app/media.py", Path(__file__)):
            mlflow.log_artifact(str(file), "protocole")
        print("MLflow", run.info.experiment_id, run.info.run_id, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("variant", choices=MODELS)
    parser.add_argument("--rejouer", action="store_true", help="Réévaluer les détecteurs sans refaire la transcription")
    parser.add_argument("--completer", action="store_true", help="Transcrire les nouveaux extraits et réutiliser les résultats vérifiés")
    args = parser.parse_args()
    path = ROOT / f"resultats-audio-{args.variant}.json"
    result = read_json(path) if args.rejouer or args.completer else evaluate(args.variant)
    if result["revision"] != MODELS[args.variant] or result["modele"] != args.variant:
        raise ValueError("Version Whisper incohérente.")
    if args.completer:
        result = evaluate(args.variant, result)
    result["source"] = "transcriptions_enregistrees" if args.rejouer else "complement" if args.completer else "inference"
    if len(result["details"]) != len(list(samples())):
        raise ValueError("Jeu incomplet. Utilisez --completer.")
    result["scores"] = score_rows(result["details"])
    result["scores"]["fr"] = summarize([row for row in result["details"] if row["langue"] == "fr"])
    result["scores"]["ar"] = summarize([row for row in result["details"] if row["langue"] == "ar"])
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    track(result, path)
