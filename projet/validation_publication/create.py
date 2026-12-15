"""Crée les huit vidéos originales de validation sur Windows."""
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw

from demo.create import HERE as DEMO
from demo.create import encode, get_font

ROOT = Path(__file__).resolve().parent


def picture(scene, caption):
    image = Image.new("RGB", (640, 360), "#e0e4de")
    draw = ImageDraw.Draw(image)
    if scene == "atelier":
        draw.rectangle((0, 188, 640, 360), fill="#574844")
        for x, height in ((275, 105), (328, 83), (385, 122)):
            draw.rounded_rectangle((x, 190-height, x+20, 190), radius=7, fill="#487676")
    elif scene == "jardin":
        draw.rectangle((0, 135, 640, 360), fill="#568060")
        for x in range(70, 630, 90):
            draw.line((x, 341, x-25, 224), fill="#f0db92", width=7)
            draw.ellipse((x-45, 216, x-4, 245), fill="#22452e")
    elif scene == "impact":
        for x, y, color in ((225, 66, "#2c4f5c"), (431, 104, "#603947")):
            draw.ellipse((x-35, y, x+32, y+65), fill="#d39a79")
            draw.rounded_rectangle((x-45, y+60, x+42, y+222), radius=17, fill=color)
        draw.line((240, 151, 332, 144, 413, 122), fill="#2c4f5c", width=31)
        draw.ellipse((402, 110, 429, 137), fill="#d39a79")
        draw.line((442, 96, 454, 74), fill="#a32c33", width=5)
    else:
        draw.rounded_rectangle((83, 112, 550, 239), radius=54, fill="#cf957d")
        draw.polygon([(261, 135), (362, 149), (337, 176), (353, 209), (293, 195), (266, 214)], fill="#991f35")
        for x, y in ((299, 209), (325, 222), (348, 239)):
            draw.ellipse((x, y, x+10, y+16), fill="#991f35")
    if caption:
        draw.rectangle((15, 141, 625, 219), fill="#fffdf7")
        draw.text((320, 182), caption, anchor="mm", font=get_font(), fill="#151b20")
    return image


def main():
    rows = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    target = ROOT / "medias"
    target.mkdir(exist_ok=True)
    digests = {}
    with TemporaryDirectory(prefix="validation-publication-") as temporary:
        for row in rows:
            wav = Path(temporary) / "voix.wav"
            text = wav.with_suffix(".txt")
            text.write_text(row["paroles"], encoding="utf-8-sig")
            subprocess.run(
                ["powershell.exe", "-NoProfile", "-File", str(DEMO / "voice.ps1"), str(text), str(wav)],
                check=True,
            )
            output = target / (row["id"] + ".mp4")
            encode(output, picture(row["scene"], row["ecran"]), wav)
            digests[output.name] = hashlib.sha256(output.read_bytes()).hexdigest()
    (ROOT / "sha256.json").write_text(json.dumps(digests, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
