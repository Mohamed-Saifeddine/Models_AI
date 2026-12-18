"""Localisation d'objets COCO par le modèle YOLOX-S officiel (Apache-2.0)."""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .media import FRAME_INTERVAL

MODEL = Path(__file__).resolve().parents[1] / "modeles" / "yolox_s.onnx"
INPUT_SIZE = 640
MIN_CONFIDENCE = 0.35
CLASSES = {43: "couteau", 76: "ciseaux"}


@dataclass(frozen=True)
class Detection:
    label: str
    confidence: float
    box: tuple[float, float, float, float]


@lru_cache(maxsize=1)
def session():
    import onnxruntime as ort

    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    return ort.InferenceSession(str(MODEL), sess_options=options, providers=["CPUExecutionProvider"])


@lru_cache(maxsize=1)
def anchors():
    import numpy as np

    grids, strides = [], []
    for stride in (8, 16, 32):
        size = INPUT_SIZE // stride
        y, x = np.indices((size, size))
        grids.append(np.stack((x, y), axis=-1).reshape(-1, 2))
        strides.append(np.full((size * size, 1), stride))
    return np.concatenate(grids), np.concatenate(strides)


def detect(image):
    import cv2
    import numpy as np

    width, height = image.size
    ratio = min(INPUT_SIZE / width, INPUT_SIZE / height)
    resized = cv2.resize(np.asarray(image.convert("RGB"))[:, :, ::-1],
                         (max(1, int(width * ratio)), max(1, int(height * ratio))))
    padded = np.full((INPUT_SIZE, INPUT_SIZE, 3), 114, dtype=np.float32)
    padded[:resized.shape[0], :resized.shape[1]] = resized
    tensor = np.ascontiguousarray(padded.transpose(2, 0, 1)[None])
    model = session()
    predictions = model.run(None, {model.get_inputs()[0].name: tensor})[0][0]
    grid, stride = anchors()
    centers = (predictions[:, :2] + grid) * stride
    sizes = np.exp(predictions[:, 2:4]) * stride
    corners = np.concatenate((centers - sizes / 2, centers + sizes / 2), axis=1) / ratio
    corners = np.clip(corners, 0, [width, height, width, height])
    scores = predictions[:, 4:5] * predictions[:, 5:]
    winners = scores.argmax(axis=1)

    detections = []
    for class_id, label in CLASSES.items():
        valid = (winners == class_id) & (scores[:, class_id] >= MIN_CONFIDENCE)
        boxes = corners[valid]
        confidences = scores[valid, class_id]
        positive = (boxes[:, 2] > boxes[:, 0]) & (boxes[:, 3] > boxes[:, 1])
        boxes, confidences = boxes[positive], confidences[positive]
        if not len(boxes):
            continue
        xywh = boxes.copy()
        xywh[:, 2:] -= xywh[:, :2]
        kept = cv2.dnn.NMSBoxes(xywh.tolist(), confidences.tolist(), MIN_CONFIDENCE, 0.45)
        for index in np.asarray(kept, dtype=int).reshape(-1)[:10]:
            normalized = boxes[index] / [width, height, width, height]
            detections.append(Detection(label, float(confidences[index]), tuple(map(float, normalized))))
    return sorted(detections, key=lambda detection: detection.confidence, reverse=True)


def passages(images, duration):
    """Regroupe les apparitions consécutives de chaque classe et garde la meilleure image."""
    active = {}
    completed = []
    for element, second, picture in images:
        by_label = {}
        for detection in detect(picture):
            by_label.setdefault(detection.label, []).append(detection)

        if element == "miniature":
            for boxes in by_label.values():
                completed.append((element, None, None, None, picture, boxes))
            continue
        for label in tuple(active):
            start, last, sample, best_image, best_boxes = active[label]
            if label not in by_label or second - last > FRAME_INTERVAL + 0.25:
                completed.append((element, start, min(duration, last + FRAME_INTERVAL), sample, best_image, best_boxes))
                del active[label]
        for label, boxes in by_label.items():
            if label not in active:
                active[label] = (second, second, second, picture, boxes)
                continue
            start, _, sample, best_image, best_boxes = active[label]
            if boxes[0].confidence > best_boxes[0].confidence:
                sample, best_image, best_boxes = second, picture, boxes
            active[label] = (start, second, sample, best_image, best_boxes)
    for start, last, sample, picture, boxes in active.values():
        completed.append(("image_vidéo", start, min(duration, last + FRAME_INTERVAL), sample, picture, boxes))
    return completed
