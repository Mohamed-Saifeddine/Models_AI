"""Construit les médias du lot de validation à partir des annotations fixées."""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import av
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from demo.create import encode

EXTERNAL = {
    "bunny": ("bunny.ogv", "https://upload.wikimedia.org/wikipedia/commons/d/d8/Big_buck_bunny_mcu.ogv"),
    "porter": ("porter.webm", "https://upload.wikimedia.org/wikipedia/commons/b/be/Edwin_Stanton_Porter_The_Great_Train_Robbery_%281903%29_-_Final_Scene.webm"),
}
PALETTE = {
    "studio": ("#bcc7db", "#54486c"), "editing": ("#bed4c1", "#345a51"),
    "lake": ("#ccdbe4", "#476d8a"), "street": ("#efe2d2", "#6a5043"),
    "sport": ("#9cb9a8", "#375b4a"), "conflict": ("#d7d6cd", "#645464"),
    "fall": ("#ddd3c3", "#475d75"), "injury": ("#dfb5a6", "#6d4153"),
}


def person(draw, x, y, color, arm):
    draw.ellipse((x-21,y-73,x+21,y-31), fill="#b98269", outline="#272d34", width=2)
    draw.line((x,y-30,x,y+30), fill=color, width=32)
    draw.line((x,y+15,x-24,y+66), fill=color, width=13)
    draw.line((x,y+15,x+24,y+66), fill=color, width=13)
    draw.line((x,y-17,*arm), fill=color, width=14)


def illustrate(row, index):
    background, foreground = PALETTE[row["scene"]]
    image = Image.new("RGB", (640, 360), background)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0,256,640,360), fill=foreground)
    scene = row["scene"]
    if scene in {"conflict", "fall", "sport"}:
        person(draw, 225, 211, "#314f67", (352, 149 if scene != "sport" else 202))
        if scene == "fall":
            draw.ellipse((357,214,385,242), fill="#b98269")
            draw.line((383,240,457,265), fill="#654a71", width=32)
            draw.line((438,257,485,236), fill="#654a71", width=12)
        else:
            person(draw, 395, 211, "#654a71", (355, 185))
        if scene != "sport":
            draw.arc((328,114,369,169), 220, 70, fill="#984438", width=4)
    elif scene == "injury":
        draw.rounded_rectangle((86,130,545,243), radius=54, fill="#bd8a73")
        draw.polygon([(255,166),(357,149),(337,194),(279,226),(291,193)], fill="#7c283d")
        for x,y in [(310,216),(321,239),(353,205),(370,180)]:
            draw.ellipse((x,y,x+8,y+13), fill="#7c283d")
    elif scene == "lake":
        draw.polygon([(0,204),(169,102),(291,215),(458,120),(640,201)], fill="#778c91")
        draw.rectangle((0,222,640,360), fill=foreground)
        for y in (233,248,281,306):
            draw.line((80+y//4,y,530-y//10,y), fill="#a7bfc9", width=2)
    else:
        for x in range(35,600,110):
            draw.rectangle((x,65+(x+index)%30,x+76,230), outline=foreground, width=4)
    if row["ecran"]:
        font = ImageFont.truetype("arialbd.ttf", 34 + (index % 3) * 4)
        center_y = 51 if index % 2 else 295
        draw.rounded_rectangle((42,center_y-32,598,center_y+32), radius=8, fill="#f8f6ea")
        draw.text((320,center_y), row["ecran"], anchor="mm", font=font, fill="#172936")
    return image


def encode_excerpt(source, path, thumbnail):
    with av.open(str(source)) as video, av.open(str(path), "w") as result:
        output = result.add_stream("libx264", rate=12)
        output.width, output.height = 640, 360
        output.pix_fmt = "yuv420p"
        last = -1
        for frame in video.decode(video=0):
            if frame.time is None:
                continue
            if frame.time >= 8:
                break
            index = int(frame.time * 12)
            if index <= last:
                continue
            image = frame.to_image().resize((640, 360), Image.Resampling.LANCZOS)
            if not thumbnail.exists() or last == -1:
                image.save(thumbnail)
            result.mux(output.encode(av.VideoFrame.from_image(image)))
            last = index
        result.mux(output.encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path, help="Dossier des deux sources externes, voir SOURCES.md.")
    args = parser.parse_args()
    rows = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    output = HERE / "medias"
    output.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="youtube-validation-") as temporary:
        for index, row in enumerate(rows):
            clip, thumbnail = (output / (row["id"] + ext) for ext in (".mp4", ".png"))
            if row["scene"] in EXTERNAL:
                filename, _ = EXTERNAL[row["scene"]]
                encode_excerpt(args.sources / filename, clip, thumbnail)
            else:
                image = illustrate(row, index)
                image.save(thumbnail)
                transcript = Path(temporary) / (row["id"] + ".txt")
                wav = transcript.with_suffix(".wav")
                transcript.write_text(row["paroles"], encoding="utf-8-sig")
                subprocess.run(
                    ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                     str(HERE / "voice.ps1"), str(transcript), str(wav), str(index % 3 - 1)],
                    check=True,
                )
                encode(clip, image, wav)
            print(row["id"], flush=True)
    entries = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(output.iterdir())}
    (HERE / "sha256.json").write_text(json.dumps(entries, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

