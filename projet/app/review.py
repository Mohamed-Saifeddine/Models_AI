import gc
import logging
import os
from base64 import b64encode
from io import BytesIO

from .assistant import alert_source

from . import media, objects
from .schemas import Alert, Check, ObjectBox, PublicationAlert, PublicationReview, Review
from .text_model import WRITTEN_THRESHOLD, audio_alert_candidates, written_scores

LOGGER = logging.getLogger(__name__)


def low_memory():
    return os.getenv("APP_LOW_MEMORY", "1" if os.name == "nt" else "0") == "1"


def release(*functions):
    if low_memory():
        for function in functions:
            function.cache_clear()
        gc.collect()

VISUAL_EVIDENCE = "Image rapprochée des exemples de violence par le modèle. Vérifier le contexte."


def visual_alerts(images, evidence, duration, *, require_confirmation=True, check_transport=True,
                  check_illustrated_injury=True):
    start = last = None
    peak = 0.0
    ordinary_context = False
    confirmed = False
    confirmations = media.confirm_visual_frames(images, evidence, check_transport=check_transport)
    for (element, timestamp, _), entry, corroborated in zip(images, evidence, confirmations, strict=True):
        illustrated_injury = (
            check_illustrated_injury and not entry.transport_dominant
            and entry.illustrated_injury >= media.VISION_THRESHOLD
        )
        score = max(entry.sport, entry.illustrated_injury) if illustrated_injury else entry.sport
        corroborated = corroborated or illustrated_injury
        match = score >= media.VISION_THRESHOLD
        ordinary_frame = not illustrated_injury and entry.ordinary < media.VISION_THRESHOLD
        if element == "miniature":
            if match:
                yield Alert(categorie="violence_visuelle", element=element,
                            score=round(score, 3), preuve=VISUAL_EVIDENCE,
                            contexte="ordinaire_possible" if ordinary_frame else None)
            continue
        if match:
            if start is None:
                start, peak = timestamp, score
                ordinary_context = ordinary_frame
                confirmed = corroborated
            else:
                ordinary_context = ordinary_context and ordinary_frame
                confirmed = confirmed or corroborated
            last = timestamp
            peak = max(peak, score)
        elif start is not None:
            if confirmed or not require_confirmation:
                yield visual_interval(start, timestamp, peak, ordinary_context)
            start = None
    if start is not None and (confirmed or not require_confirmation):
        yield visual_interval(start, min(duration, last + media.FRAME_INTERVAL), peak, ordinary_context)


def visual_interval(start, end, score, ordinary_context):
    return Alert(categorie="violence_visuelle", element="image_vidéo", debut_s=start, fin_s=round(end, 2),
                 score=round(score, 3), preuve=VISUAL_EVIDENCE,
                 contexte="ordinaire_possible" if ordinary_context else None)


def publication_alerts(alerts, images):
    thumbnails = [image for element, _, image in images if element == "miniature"]
    frames = [(second, image) for element, second, image in images if element == "image_vidéo"]
    encoded = {}
    for alert in alerts:
        timestamp = picture = None
        if alert.element == "miniature" and thumbnails:
            picture = thumbnails[0]
        elif alert.debut_s is not None and frames:
            timestamp, picture = min(frames, key=lambda sample: abs(sample[0] - alert.debut_s))
        if picture is not None and timestamp not in encoded:
            thumbnail = picture.copy()
            thumbnail.thumbnail((320, 180))
            with BytesIO() as buffer:
                thumbnail.save(buffer, format="JPEG", quality=65)
                encoded[timestamp] = b64encode(buffer.getvalue()).decode("ascii")
        yield PublicationAlert(
            **alert.model_dump(), source=alert_source(alert.categorie, alert.element),
            image_jpeg_base64=encoded.get(timestamp) if picture is not None else None,
            image_seconde=timestamp,
        )


def object_alerts(images, duration):
    from PIL import ImageDraw

    for element, start, end, sample, picture, detections in objects.passages(images, duration):
        thumbnail = picture.copy()
        thumbnail.thumbnail((640, 360))
        draw = ImageDraw.Draw(thumbnail)
        width, height = thumbnail.size
        for detection in detections:
            x1, y1, x2, y2 = detection.box
            draw.rectangle((x1 * width, y1 * height, x2 * width, y2 * height),
                           outline="#ffae00", width=3)
        with BytesIO() as buffer:
            thumbnail.save(buffer, format="JPEG", quality=80)
            encoded = b64encode(buffer.getvalue()).decode("ascii")
        first = detections[0]
        yield PublicationAlert(
            categorie="objet_sensible", element=element, debut_s=start, fin_s=end,
            score=round(first.confidence, 3),
            preuve=f"YOLOX a localisé un objet de type {first.label}. Examiner son usage et le contexte.",
            source=alert_source("objet_sensible", element),
            image_jpeg_base64=encoded, image_seconde=sample,
            objets=[ObjectBox(classe=box.label, confiance=round(box.confidence, 3),
                              cadre=tuple(round(value, 4) for value in box.box)) for box in detections],
        )


def review(title, description, video_path, thumbnail_path, *, audio_trace=None, publication=False,
           analyse_audio=True, analyse_visual=True, written_detector=written_scores, vision_detector=None,
           speech_detector=audio_alert_candidates, speech_language="fr"):
    inputs = [
        (element, text, None, None)
        for element, text in (("titre", title), ("description", description))
        if text.strip()
    ]
    checks = [Check(nom="Métadonnées", statut="analysé" if inputs else "non_fourni")]
    images = []
    duration = None
    has_audio = False
    if thumbnail_path:
        images.append(("miniature", None, media.load_image(thumbnail_path)))
    if video_path:
        frames, duration, has_audio = media.video_frames(video_path)
        images.extend(("image_vidéo", timestamp, image) for timestamp, image in frames)

    alerts = []
    if analyse_audio:
        if has_audio:
            release(media.clip, media.ocr_engine, objects.session)
            try:
                if speech_language == "fr":
                    segments = media.transcribe(video_path, duration)
                else:
                    segments = media.transcribe(video_path, duration, language=speech_language)
                if audio_trace is not None:
                    audio_trace.extend(segments)
                for start, end, text, score in speech_detector(segments):
                    alerts.append(Alert(
                        categorie="langage_grossier", element="audio", debut_s=start, fin_s=end,
                        score=round(score, 3), preuve=text[:500],
                    ))
                note = f"{len(segments)} segments transcrits. Whisper {media.speech_model_variant}."
                if speech_detector is not audio_alert_candidates:
                    note += f" Langue : {speech_language or 'auto'}."
                checks.append(Check(nom="Paroles", statut="analysé", note=note))
            except Exception:
                LOGGER.warning("Transcription indisponible")
                checks.append(Check(nom="Paroles", statut="indisponible"))
            finally:
                release(media.whisper_model)
        else:
            note = "Le MP4 ne contient pas de piste audio." if video_path else None
            checks.append(Check(nom="Paroles", statut="non_fourni", note=note))

    if analyse_visual:
        if images:
            try:
                ocr_inputs = []
                previous_video_text = None
                for element, timestamp, image in images:
                    text = media.visible_text(image).strip()
                    if text and (element == "miniature" or text != previous_video_text):
                        ocr_inputs.append((element, text, timestamp, None))
                    if element == "image_vidéo":
                        previous_video_text = text
                inputs.extend(ocr_inputs)
                checks.append(Check(nom="Texte à l’image", statut="analysé", note=f"{len(images)} images examinées."))
            except Exception:
                LOGGER.warning("OCR indisponible")
                checks.append(Check(nom="Texte à l’image", statut="indisponible"))
            try:
                scores = (vision_detector or media.vision_evidence)([image for _, _, image in images])
                alerts.extend(visual_alerts(images, scores, duration))
                checks.append(Check(nom="Violence visuelle", statut="analysé", note=f"{len(images)} images examinées."))
            except Exception:
                LOGGER.warning("Modèle visuel indisponible")
                checks.append(Check(nom="Violence visuelle", statut="indisponible"))
        else:
            checks.extend(Check(nom=name, statut="non_fourni") for name in ("Texte à l’image", "Violence visuelle"))

    for (element, text, start, end), score in zip(inputs, written_detector([row[1] for row in inputs]), strict=True):
        if score >= WRITTEN_THRESHOLD:
            alerts.append(Alert(
                categorie="langage_grossier", element=element, debut_s=start, fin_s=end,
                score=round(float(score), 3), preuve=text[:500],
            ))
    alerts.sort(key=lambda alert: (alert.debut_s is not None, alert.debut_s or 0, alert.categorie))
    duration = round(duration, 2) if duration else None
    if publication:
        enriched = list(publication_alerts(alerts, images))
        if analyse_visual:
            if images:
                try:
                    localized = list(object_alerts(images, duration))
                    enriched.extend(localized)
                    checks.append(Check(nom="Objets sensibles (YOLO)", statut="analysé",
                                        note=f"{len(images)} images examinées. Couteaux et ciseaux."))
                except Exception:
                    LOGGER.exception("Détecteur YOLO indisponible")
                    checks.append(Check(nom="Objets sensibles (YOLO)", statut="indisponible"))
            else:
                checks.append(Check(nom="Objets sensibles (YOLO)", statut="non_fourni"))
        release(media.clip, media.ocr_engine, objects.session)
        enriched.sort(key=lambda alert: (alert.debut_s is not None, alert.debut_s or 0, alert.categorie))
        return PublicationReview(alertes=enriched, controles=checks, duree_s=duration)
    release(media.clip, media.ocr_engine)
    return Review(alertes=alerts, controles=checks, duree_s=duration)
