"""Extrait les représentations CLIP gelées des dessins et des six miniatures historiques."""
import hashlib
import json
from pathlib import Path

import numpy as np

from app import media
from illustrations import examples, reserved_examples

ROOT = Path(__file__).resolve().parent
LOT = ROOT / "validation_detection"


def dataset():
    for split in ("train", "test"):
        for row, image in examples(split):
            yield split, row, image
    for row in json.loads((LOT / "manifest.json").read_text(encoding="utf8"))["images"]:
        path = LOT / "images" / (row["id"] + ".png")
        if hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError(f"Miniature modifiée : {path.name}")
        yield "historique", row, media.load_image(path)


def main():
    samples = list(dataset()) + [("reserve", row, image) for row, image in reserved_examples()]
    vectors = []

    def capture(batch, embeddings):
        vectors.extend(embeddings)
        print(f"CLIP : {len(vectors)}/{len(samples)}", flush=True)
        return batch

    evidence = media.vision_evidence([image for _, _, image in samples], classifier=capture)
    metadata = [
        {"lot": split, "id": row["id"], "attendu": row["attendu"], "indice": vars(score)}
        for (split, row, _), score in zip(samples, evidence, strict=True)
    ]
    np.savez_compressed(ROOT / "donnees/clip-v2.npz", features=np.asarray(vectors),
                        metadata=json.dumps(metadata), revision=media.CLIP_REVISION)


if __name__ == "__main__":
    main()
