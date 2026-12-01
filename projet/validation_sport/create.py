"""Prépare les extraits vidéo annotés à partir de fichiers réutilisables locaux."""
import argparse
import hashlib
import json
from fractions import Fraction
from pathlib import Path

import av

HERE = Path(__file__).resolve().parent
FPS = 12


def cut(source, destination, start, end):
    with av.open(str(source)) as original, av.open(str(destination), "w") as output:
        video = original.streams.video[0]
        original.seek(round(start * 1_000_000), backward=True)
        encoder = output.add_stream("libx264", rate=FPS)
        ratio = min(1.0, 640 / max(video.width, video.height))
        encoder.width = max(2, round(video.width * ratio / 2) * 2)
        encoder.height = max(2, round(video.height * ratio / 2) * 2)
        encoder.pix_fmt = "yuv420p"
        next_time = start
        frames = 0
        for frame in original.decode(video):
            when = frame.time
            if when is None or when + 0.001 < next_time:
                continue
            if when >= end:
                break
            cooked = frame.reformat(width=encoder.width, height=encoder.height, format="yuv420p")
            cooked.time_base = Fraction(1, FPS)
            cooked.pts = frames
            output.mux(encoder.encode(cooked))
            frames += 1
            next_time = start + frames / FPS
        if not frames:
            raise ValueError(f"Aucune image dans {source.name} entre {start} et {end}")
        output.mux(encoder.encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path)
    parser.add_argument("--lot", type=Path, default=HERE)
    args = parser.parse_args()
    manifest = json.loads((args.lot / "manifest.json").read_text(encoding="utf-8"))
    target = args.lot / "medias"
    target.mkdir(exist_ok=True)
    digests = {}
    for row in manifest["clips"]:
        source = args.sources / manifest["sources"][row["source"]]["file"]
        clip = target / (row["id"] + ".mp4")
        cut(source, clip, row["start"], row["end"])
        digests[clip.name] = hashlib.sha256(clip.read_bytes()).hexdigest()
        print(clip.name, flush=True)
    (args.lot / "sha256.json").write_text(json.dumps(digests, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

