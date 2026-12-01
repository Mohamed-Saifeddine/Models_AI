"""Encode les exemples originaux du projet en MP4 et PNG."""

import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import av
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent


def get_font():
    for path in ("C:/Windows/Fonts/arialbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if Path(path).is_file():
            return ImageFont.truetype(path, 57)
    return ImageFont.load_default(size=50)


def illustration(row):
    image = Image.new("RGB", (640, 360), "#f2ecdb")
    draw = ImageDraw.Draw(image)
    scene = row["scene"]
    if scene == "paysage":
        draw.rectangle((0, 0, 640, 190), fill="#c1dfef")
        draw.ellipse((475, 24, 560, 109), fill="#f9ce78")
        draw.polygon([(0, 308), (201, 112), (351, 240), (479, 138), (640, 295), (640, 360), (0, 360)], fill="#73967a")
    elif scene == "altercation":
        for x, color in ((205, "#315974"), (427, "#574566")):
            draw.ellipse((x-42, 44, x+42, 128), fill="#c68d72", outline="#2d2724", width=4)
            draw.rounded_rectangle((x-49, 125, x+49, 292), radius=20, fill=color)
        draw.line((221, 165, 319, 162, 393, 91), fill="#315974", width=36, joint="curve")
        draw.ellipse((375, 76, 412, 112), fill="#c68d72", outline="#2d2724", width=3)
        draw.line((422, 163, 384, 201, 372, 143), fill="#574566", width=28, joint="curve")
        for coordinates in ((407, 71, 423, 45), (418, 90, 450, 80), (416, 107, 443, 117)):
            draw.line(coordinates, fill="#ab4039", width=5)
    elif scene == "blessure":
        draw.rounded_rectangle((92, 120, 540, 257), radius=62, fill="#ce967d", outline="#633b31", width=4)
        draw.polygon([(260, 142), (356, 173), (315, 223), (290, 199), (258, 214), (279, 176)], fill="#992a38")
        for x, y in ((282, 223), (300, 241), (322, 255), (335, 238)):
            draw.ellipse((x, y, x + 10, y + 14), fill="#992a38")
    if row["ecran"]:
        draw.rounded_rectangle((15, 138, 625, 222), radius=10, fill="#fffdf8")
        draw.text((320, 181), row["ecran"], anchor="mm", font=get_font(), fill="#111c21")
    return image


def encode(destination, image, wav_path):
    with av.open(str(destination), "w") as target:
        video = target.add_stream("libx264", rate=12)
        video.width, video.height = image.size
        video.pix_fmt = "yuv420p"
        if wav_path:
            audio = target.add_stream("aac", rate=16000)
            audio.layout = "mono"
        for _ in range(72):
            frame = av.VideoFrame.from_image(image)
            target.mux(video.encode(frame))
        target.mux(video.encode())
        if wav_path:
            resampler = av.AudioResampler(format="fltp", layout="mono", rate=16000)
            with av.open(str(wav_path)) as speech:
                for frame in speech.decode(audio=0):
                    for output in resampler.resample(frame):
                        target.mux(audio.encode(output))
                for output in resampler.resample(None):
                    target.mux(audio.encode(output))
            target.mux(audio.encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audio", action="store_true", help="Synthèse vocale française Windows (System.Speech).")
    parser.add_argument("--output", type=Path, default=HERE)
    args = parser.parse_args()
    rows = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    args.output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="review-demo-") as temporary:
        for row in rows:
            image = illustration(row)
            image.save(args.output / f"{row['id']}.png")
            wav = None
            if args.audio:
                wav = Path(temporary) / f"{row['id']}.wav"
                transcript = wav.with_suffix(".txt")
                transcript.write_text(row["paroles"], encoding="utf-8-sig")
                subprocess.run(
                    ["powershell.exe", "-NoProfile", "-File", str(HERE / "voice.ps1"), str(transcript), str(wav)],
                    check=True,
                )
            encode(args.output / f"{row['id']}.mp4", image, wav)
            print(row["id"], flush=True)


if __name__ == "__main__":
    main()
