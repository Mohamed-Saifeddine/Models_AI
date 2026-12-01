"""Encode un lot de test chronométré à partir de scènes et paroles originales."""
import argparse
import json
import subprocess
import sys
import wave
from pathlib import Path
from tempfile import TemporaryDirectory

import av
import numpy as np
from PIL import ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from validation.create import illustrate

DURATION = 8
FPS = 12
RATE = 16000
VISUAL_POSITIVES = {"conflict", "fall", "injury"}


def local_voice(row, work, index):
    text_path = work / "speech.txt"
    audio_path = work / "speech.wav"
    audio_path.unlink(missing_ok=True)
    text_path.write_text(row["speech"], encoding="utf-8-sig")
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
         str(ROOT / "validation/voice.ps1"), str(text_path), str(audio_path), str(index % 3 - 1)],
        check=True,
    )
    with wave.open(str(audio_path), "rb") as source:
        raw = np.frombuffer(source.readframes(source.getnframes()), dtype="<i2")
        rate = source.getframerate()
    speech = np.interp(np.arange(round(len(raw) * RATE / rate)) * (rate / RATE), np.arange(len(raw)), raw)
    active = np.flatnonzero(np.abs(speech) > 200)
    return speech[active[0]:active[-1]+1].astype(np.int16)


def encode(row, index, speech, target):
    normal = illustrate({"scene": "studio" if row["scene"] in VISUAL_POSITIVES else row["scene"], "ecran": ""}, index)
    event = illustrate({"scene": row["scene"], "ecran": ""}, index)
    overlay = normal.copy()
    if row["caption"]:
        draw = ImageDraw.Draw(overlay)
        draw.rounded_rectangle((42,228,598,304), radius=10, fill="#fff9ef")
        draw.text((320,267), row["caption"], anchor="mm", font=ImageFont.truetype("arialbd.ttf", 44), fill="#142b39")

    audio = np.zeros(DURATION * RATE, dtype=np.int16)
    offset = round(row["speech_start"] * RATE)
    count = min(len(speech), len(audio) - offset)
    audio[offset:offset + count] = speech[:count]

    with av.open(str(target), "w") as output:
        video = output.add_stream("libx264", rate=FPS)
        video.width, video.height = normal.size
        video.pix_fmt = "yuv420p"
        voice = output.add_stream("aac", rate=RATE)
        voice.layout = "mono"
        for number in range(DURATION * FPS):
            timestamp = number / FPS
            image = normal
            if row["scene_start"] <= timestamp < row["scene_start"] + row["scene_duration"]:
                image = event
            if row["caption"] and row["caption_start"] <= timestamp < row["caption_start"] + row["caption_duration"]:
                image = overlay
            output.mux(video.encode(av.VideoFrame.from_image(image)))
        output.mux(video.encode())
        frame = av.AudioFrame.from_ndarray(audio.reshape(1, -1), format="s16", layout="mono")
        frame.sample_rate = RATE
        output.mux(voice.encode(frame))
        output.mux(voice.encode())

    intervals = {"violence": [], "ecran": [], "audio": []}
    if row["scene"] in VISUAL_POSITIVES:
        intervals["violence"].append([row["scene_start"], row["scene_start"] + row["scene_duration"]])
    if row["caption"]:
        intervals["ecran"].append([row["caption_start"], round(row["caption_start"] + row["caption_duration"], 3)])
    if row["speech_alert"]:
        intervals["audio"].append([row["speech_start"], round(row["speech_start"] + count / RATE, 3)])
    return {"id": row["id"], "transcription": row["speech"], "intervalles_s": intervals}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "medias")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    rows = json.loads((HERE / "scenarios.json").read_text(encoding="utf-8"))
    with TemporaryDirectory(prefix="youtube-chrono-") as temp:
        annotations = []
        for index, row in enumerate(rows):
            speech = local_voice(row, Path(temp), index)
            annotations.append(encode(row, index, speech, args.output / (row["id"] + ".mp4")))
            print(row["id"], flush=True)
    (args.output.parent / "annotations.json").write_text(json.dumps(annotations, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

