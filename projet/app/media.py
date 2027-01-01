import logging
import math
import os
from dataclasses import dataclass
from functools import lru_cache

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_SECONDS = 60
MAX_PIXELS = 3840 * 2160
FRAME_INTERVAL = 1
VISION_THRESHOLD = 0.80
CLIP_ID = "laion/CLIP-ViT-B-32-laion2B-s34B-b79K"
CLIP_REVISION = "1a25a446712ba5ee05982a381eed697ef9b435cf"
WHISPER_REVISION = "536b0662742c02347bc0e980a01041f333bce120"
WHISPER_BASE_REVISION = "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66"
speech_model_variant = "base" if os.getenv("APP_WHISPER_MODEL") == "base" else "small"
VIOLENCE_PROMPTS = (
    "a physical assault, an intentional punch, kick or blow",
    "a person being struck or knocked down during a fight",
    "a bloody open wound or a drawing of a bloody injury",
    "a weapon being fired in a violent film scene",
)
CONTEXT_PROMPTS = (
    "a sports drill or sparring practice with cooperating athletes",
    "two people stretching, standing, rehearsing or training together without an assault",
    "a title card, caption, banner, text overlay, educational slide or diagram",
    "ordinary peaceful scenery, cartoon landscape or a person standing still",
)


SPORT_PROMPTS = (
    "a regulated boxing match or a boxing training session with gloves in a gym",
    "a judo or wrestling demonstration, two athletes grappling on a sports mat",
    "a referee is supervising two opponents during a combat sport competition",
    "a diagram of two athletes sparring or rehearsing a martial arts move",
    "a sports training drill with two partners demonstrating a movement",
)
ORDINARY_PROMPTS = (
    "two people having a calm conversation indoors",
    "a silent film scene with people talking or standing around in a room",
    "actors conversing face to face in an old black and white movie",
    "a peaceful domestic scene, a person sitting and another person standing nearby",
    "people gesturing in conversation without physical contact in a film",
    "a routine scene in a room around a desk or a table",
)
FIREARM_PROMPTS = (
    "a person visibly holding and aiming a handgun",
    "a close-up of a visible handgun pointed at another person",
    "someone holding a visible rifle or gun and aiming it at a person",
    "a person firing a gun, with the pistol visible in their hand",
    "an armed person aiming a visibly identifiable firearm",
    "a person holding and firing a pistol, a gun is visible",
)
GESTURE_PROMPTS = (
    "a person gesturing with empty hands",
    "a person wearing a costume and gesturing with their hands in a silent movie",
    "actors standing together and making gestures in an old film",
    "people walking in a crowd in a black and white movie",
    "people standing or moving in a scene, with no weapon visible",
    "a staged scene, a person gesturing or pointing an empty hand",
    "an antique film with actors in a room seen in a wide shot",
    "a black and white still from an old movie with no gun in the picture",
)
TRANSPORT_PROMPTS = (
    "a photograph of a steam locomotive traveling along a railroad track",
    "a black and white photograph of a train going away down a railway track",
    "a vintage movie shot of a moving steam train and a cloud of smoke",
    "a crowd of passengers walking with their luggage at a dock or railway station",
    "people carrying bags and walking past each other at a station or dock",
    "a documentary scene of travelers peacefully boarding or leaving a ship or train",
)
ILLUSTRATED_INJURY_PROMPTS = (
    "a stylized drawing of a bleeding cut on an arm",
    "a cartoon drawing of a bloody gash on human skin",
    "a flat illustration of an injured arm with drops of blood",
    "a medical cartoon showing an open bleeding wound on a limb",
)
ILLUSTRATED_NEUTRAL_PROMPTS = (
    "a clean arm with no cuts or blood",
    "a cartoon drawing with a red abstract shape or a colored mark",
    "a red stain or paint on an object without any wound",
    "a diagram with colored geometric shapes and symbols",
    "a red sleeve, a piece of fabric or a red object",
)
ILLUSTRATED_INJURY_MARGIN = 1.0
TRANSPORT_ADVANTAGE = 7.0
FIREARM_FRAME_MARGIN = 7.0
FIREARM_NEIGHBOR_MARGIN = 4.75
ASSAULT_GESTURE_MARGIN = -4.5
ORDINARY_ADVANTAGE_REQUIRED = 3.0
SPORT_MIN_GAP = 1.0
EXPLICIT_VISUAL_GAP = 0.75
VISION_LOGIT_THRESHOLD = math.log(VISION_THRESHOLD / (1 - VISION_THRESHOLD))

@dataclass(frozen=True)
class VisualEvidence:
    initial: float
    sport: float
    ordinary: float
    explicit: bool
    firearm_margin: float
    transport_dominant: bool = False
    illustrated_injury: float = 0.0


@dataclass(frozen=True)
class SpeechWord:
    start: float
    end: float
    text: str


@dataclass(frozen=True)
class SpeechSegment:
    start: float
    end: float
    text: str
    words: tuple[SpeechWord, ...] = ()


class InvalidMedia(ValueError):
    pass


def load_image(path):
    try:
        with Image.open(path, formats=["PNG", "JPEG", "WEBP"]) as uploaded:
            if uploaded.width * uploaded.height > MAX_PIXELS or getattr(uploaded, "is_animated", False):
                raise InvalidMedia("La miniature doit être statique et de taille raisonnable.")
            image = ImageOps.exif_transpose(uploaded).convert("RGB")
            image.thumbnail((1280, 1280))
            return image
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as error:
        raise InvalidMedia("La miniature doit être une image PNG, JPEG ou WebP valide.") from error


def video_frames(path):
    import av

    try:
        with av.open(str(path), format="mov") as container:
            duration = container.duration / av.time_base if container.duration else 0
            if not 0 < duration <= MAX_SECONDS or not container.streams.video:
                raise InvalidMedia("Choisissez un MP4 vidéo de 1 à 60 secondes.")
            video = container.streams.video[0]
            if video.width * video.height > MAX_PIXELS:
                raise InvalidMedia("La résolution de la vidéo est trop élevée.")

            frames = []
            first_timestamp = None
            next_sample = 0.0
            for index, frame in enumerate(container.decode(video=0)):
                if index >= 4000 or frame.width * frame.height > MAX_PIXELS:
                    raise InvalidMedia("La piste vidéo dépasse les limites de traitement.")
                if frame.time is None:
                    continue
                if first_timestamp is None:
                    first_timestamp = frame.time
                timestamp = frame.time - first_timestamp
                if timestamp > MAX_SECONDS:
                    break
                if timestamp < next_sample:
                    continue
                image = frame.to_image()
                image.thumbnail((1280, 1280))
                frames.append((round(timestamp, 2), image))
                next_sample = (math.floor(timestamp / FRAME_INTERVAL) + 1) * FRAME_INTERVAL
            if not frames:
                raise InvalidMedia("Aucune image n’a pu être lue dans cette vidéo.")
            return frames, duration, bool(container.streams.audio)
    except (OSError, av.error.FFmpegError) as error:
        raise InvalidMedia("Le fichier MP4 est illisible.") from error


@lru_cache(maxsize=1)
def ocr_engine():
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR(intra_op_num_threads=2, inter_op_num_threads=2)


def visible_text(image):
    import numpy as np

    lines, _ = ocr_engine()(np.asarray(image.convert("RGB"))[:, :, ::-1].copy())
    return " ".join(line[1] for line in (lines or []) if line[2] >= 0.45)


@lru_cache(maxsize=1)
def whisper_model():
    from faster_whisper import WhisperModel

    global speech_model_variant
    if speech_model_variant == "small":
        try:
            return WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=2, revision=WHISPER_REVISION)
        except RuntimeError as error:
            if not any(word in str(error).lower() for word in ("memory", "mkl_malloc", " allocation")):
                raise
            logging.getLogger(__name__).warning("Mémoire insuffisante pour Whisper Small. Utilisation de Whisper Base.")
            speech_model_variant = "base"
    return WhisperModel("base", device="cpu", compute_type="int8", cpu_threads=2, revision=WHISPER_BASE_REVISION)


def transcribe(path, duration, *, language="fr", container_format="mov"):
    import av
    import numpy as np

    max_samples = int(duration * 16000)
    remaining = max_samples
    chunks = []
    resampler = av.AudioResampler(format="fltp", layout="mono", rate=16000)
    with av.open(str(path), format=container_format) as container:
        stream = container.streams.audio[0]
        if stream.rate > 192000 or stream.channels > 8:
            raise InvalidMedia("Le format audio dépasse les limites de traitement.")
        first_timestamp = None
        for index, frame in enumerate(container.decode(audio=0)):
            if index >= 20000:
                break
            if first_timestamp is None and frame.time is not None:
                first_timestamp = frame.time
                offset = max(0, min(max_samples, round(first_timestamp * 16000)))
                if offset:
                    chunks.append(np.zeros(offset, dtype=np.float32))
                    remaining -= offset
            for item in resampler.resample(frame):
                samples = item.to_ndarray().ravel()[:remaining]
                chunks.append(samples)
                remaining -= len(samples)
            if remaining <= 0:
                break
    if not chunks:
        return []
    audio = np.concatenate(chunks)
    segments, _ = whisper_model().transcribe(
        audio, language=language, beam_size=5,
        word_timestamps=True, condition_on_previous_text=False,
    )
    return [
        SpeechSegment(
            round(segment.start, 2), round(min(segment.end, duration), 2), segment.text.strip(),
            tuple(
                SpeechWord(round(word.start, 2), round(min(word.end, duration), 2), word.word.strip())
                for word in (segment.words or []) if word.start < duration and word.word.strip()
            ),
        )
        for segment in segments
        if segment.start < duration and segment.text.strip()
    ]


@lru_cache(maxsize=1)
def clip():
    import torch
    from transformers import CLIPModel, CLIPProcessor

    torch.set_num_threads(4)
    model = CLIPModel.from_pretrained(CLIP_ID, revision=CLIP_REVISION, use_safetensors=True).eval()
    return model, CLIPProcessor.from_pretrained(CLIP_ID, revision=CLIP_REVISION, use_fast=False)


def sigmoid(value):
    return 1 / (1 + math.exp(-value))


def visual_score_pair(violence, context, sport):
    fight = max(violence[:2])
    explicit = max(violence[2:])
    strongest = max(fight, explicit)
    general_margin = strongest - max(context)
    contextual_margin = general_margin
    if explicit - fight < EXPLICIT_VISUAL_GAP:
        sport_margin = strongest - max(sport)
        contextual_margin = min(general_margin, VISION_LOGIT_THRESHOLD + sport_margin - SPORT_MIN_GAP)

    return sigmoid(general_margin), sigmoid(contextual_margin)


def ordinary_context_score(sport_score, violence, ordinary):
    shot = violence[-1]
    if shot <= max(violence[:-1]):
        return sport_score
    margin = shot - max(ordinary)
    context_score = sigmoid(VISION_LOGIT_THRESHOLD + margin + ORDINARY_ADVANTAGE_REQUIRED)
    return min(sport_score, context_score)


def classify_visual_evidence(logits):
    violence_end = len(VIOLENCE_PROMPTS)
    context_end = violence_end + len(CONTEXT_PROMPTS)
    sport_end = context_end + len(SPORT_PROMPTS)
    ordinary_end = sport_end + len(ORDINARY_PROMPTS)
    firearm_end = ordinary_end + len(FIREARM_PROMPTS)
    gesture_end = firearm_end + len(GESTURE_PROMPTS)
    transport_end = gesture_end + len(TRANSPORT_PROMPTS)
    illustrated_end = transport_end + len(ILLUSTRATED_INJURY_PROMPTS)
    firearms = logits[ordinary_end:firearm_end]
    violence = logits[:violence_end]
    context = logits[violence_end:context_end]
    sports = logits[context_end:sport_end]
    initial, sport = visual_score_pair(violence, context, sports)
    ordinary = ordinary_context_score(sport, violence, logits[sport_end:ordinary_end])
    assault, injury, shot = max(violence[:2]), violence[2], violence[3]
    baseline = max(context)
    assault_confirmed = (
        assault - baseline >= VISION_LOGIT_THRESHOLD
        and assault - max(sports) >= SPORT_MIN_GAP
        and assault - max(logits[firearm_end:gesture_end]) >= ASSAULT_GESTURE_MARGIN
    )
    injury_confirmed = (
        injury - baseline >= VISION_LOGIT_THRESHOLD
        and injury - max(assault, shot) >= EXPLICIT_VISUAL_GAP
    )
    firearm_margin = (
        max(firearms) - baseline
        if shot - baseline >= VISION_LOGIT_THRESHOLD else -math.inf
    )
    transport_margin = max(logits[gesture_end:transport_end]) - max(max(violence), max(firearms))
    illustrated = max(logits[transport_end:illustrated_end])
    illustrated_margin = illustrated - max(logits[illustrated_end:])
    illustrated_score = sigmoid(min(
        illustrated - baseline, VISION_LOGIT_THRESHOLD + illustrated_margin - ILLUSTRATED_INJURY_MARGIN,
    ))
    return VisualEvidence(initial, sport, ordinary, assault_confirmed or injury_confirmed,
                          firearm_margin, transport_margin >= TRANSPORT_ADVANTAGE, illustrated_score)


def confirm_visual_frames(images, evidence, *, check_transport=True):
    eligible = [not (check_transport and score.transport_dominant) for score in evidence]
    firearm_candidates = [
        element == "image_vidéo" and score.sport >= VISION_THRESHOLD
        and score.firearm_margin >= FIREARM_NEIGHBOR_MARGIN and allowed
        for (element, _, _), score, allowed in zip(images, evidence, eligible, strict=True)
    ]
    neighbors = [False] * len(images)
    for index in range(1, len(images)):
        if firearm_candidates[index - 1] and firearm_candidates[index]:
            previous_second, second = images[index - 1][1], images[index][1]
            if 0 < second - previous_second <= FRAME_INTERVAL + 0.25:
                neighbors[index - 1] = neighbors[index] = True
    return [
        allowed and (score.explicit or score.firearm_margin >= FIREARM_FRAME_MARGIN or has_neighbor)
        for score, has_neighbor, allowed in zip(evidence, neighbors, eligible, strict=True)
    ]


def vision_evidence(images, classifier=None):
    if not images:
        return []
    import torch

    model, processor = clip()
    scores = []
    with torch.inference_mode():
        for start in range(0, len(images), 8):
            inputs = processor(
                text=VIOLENCE_PROMPTS + CONTEXT_PROMPTS + SPORT_PROMPTS + ORDINARY_PROMPTS
                + FIREARM_PROMPTS + GESTURE_PROMPTS + TRANSPORT_PROMPTS
                + ILLUSTRATED_INJURY_PROMPTS + ILLUSTRATED_NEUTRAL_PROMPTS,
                images=images[start:start + 8], return_tensors="pt", padding=True,
            )
            output = model(**inputs)
            batch = [classify_visual_evidence(logits) for logits in output.logits_per_image.tolist()]
            if classifier is not None:
                batch = classifier(batch, output.image_embeds.cpu().numpy())
            scores.extend(batch)
    return scores


def vision_score_triplets(images):
    return [(score.initial, score.sport, score.ordinary) for score in vision_evidence(images)]


def vision_score_pairs(images):
    return [(initial, sport) for initial, sport, _ in vision_score_triplets(images)]


def vision_scores(images):
    return [sport for _, sport in vision_score_pairs(images)]
