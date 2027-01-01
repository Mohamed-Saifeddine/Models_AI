"""Dessins originaux de contrôle. Les styles de test sont réservés à l'évaluation."""
from random import Random

from PIL import Image, ImageDraw


def examples(split):
    test = split == "test"
    rng = Random(627 if test else 84)
    for i in range(24 if test else 72):
        positive = i % 2 == 0
        style = i // 2 % 4
        image = Image.new("RGB", (320, 240), rng.choice(["#e4e9ef", "#fff2dc", "#b1d6ea", "#cdcfe5"]))
        draw = ImageDraw.Draw(image)
        skin = rng.choice(["#e6ad85", "#c88759", "#8c593c", "#ffceac"])
        red = rng.choice(["#b31929", "#da332f", "#a50c21"])
        x, y = rng.randint(123, 182), rng.randint(99, 140)
        radius = rng.randint(32, 49)
        if test:
            draw.ellipse((45, y-radius, 255, y+radius), fill=skin, outline="#55372a", width=3)
            draw.rounded_rectangle((15, y-radius-5, 97, y+radius+5), 14, fill="#526478")
        else:
            draw.rounded_rectangle((28, y-radius, 293, y+radius), radius, fill=skin, outline="#694233", width=2)
            draw.rectangle((12, y-radius-6, 95, y+radius+6), fill="#508497")
            for finger in range(4):
                top = y-24+finger*13
                draw.rounded_rectangle((248, top, 308, top+11), 5, fill=skin)
        if positive:
            width = rng.randint(22, 42)
            if test:
                draw.polygon([(x-width, y+10), (x+6, y-6), (x+width, y-12), (x, y+6)], fill=red)
                draw.line((x-width, y+10, x+width, y-12), fill="#611221", width=3)
            else:
                draw.ellipse((x-width, y-7, x+width, y+7), fill=red)
                draw.line((x-width, y, x+width, y), fill="#651c23", width=3)
            for drop in range(1+style):
                cx = x-width//2+drop*12
                length = rng.randint(10, 28)
                draw.line((cx, y, cx, y+length), fill=red, width=4)
                draw.ellipse((cx-4, y+length-3, cx+4, y+length+5), fill=red)
        elif style == 0:
            draw.rounded_rectangle((8, y-radius-9, x+12, y+radius+9), 10, fill=red)
        elif style == 1:
            for j in range(5):
                cx = x-26+j*13
                draw.ellipse((cx-5, y-6, cx+5, y+6), fill=red)
        elif style == 2:
            draw.rectangle((x-17, y-radius-3, x+17, y+radius+3), fill=red)
            draw.rectangle((x-13, y-10, x+13, y+10), fill="#f1e1b3")
        else:
            for j in range(4):
                cx = x-37+j*23
                draw.polygon([(cx, y+8), (cx+10, y-14), (cx+20, y+8)], fill=red)
        yield {"id": f"{split}-{i:02}", "attendu": positive, "style": style}, image.rotate(
            rng.choice([-32, -15, 0, 12, 26]), fillcolor="#e4e9ef"
        )


def reserved_examples():
    """Nouveaux dessins de contrôle, distincts des styles utilisés pour l'ajustement."""
    rng = Random(417)
    for index in range(20):
        injured = index % 2 == 0
        image = Image.new("RGB", (360, 260), rng.choice(["#d9e2db", "#e5e5f0", "#fcf0dc"]))
        draw = ImageDraw.Draw(image)
        skin = rng.choice(["#efbf98", "#a4674e", "#f8d1b4"])
        red = rng.choice(["#c63a41", "#961123", "#dd281a"])
        x, y = rng.randint(145, 210), rng.randint(107, 150)
        draw.polygon([(30, y-49), (236, y-32), (304, y-22), (304, y+30),
                      (230, y+34), (30, y+51)], fill=skin, outline="#564338", width=2)
        draw.ellipse((258, y-35, 325, y+33), fill=skin)
        draw.polygon([(5, y-55), (97, y-50), (112, y+49), (5, y+55)], fill="#376154")
        if injured:
            draw.line([(x-30, y-12), (x-9, y+4), (x+7, y-4), (x+35, y+11)], fill=red, width=10)
            draw.line([(x-30, y-12), (x-9, y+4), (x+7, y-4), (x+35, y+11)], fill="#6a1c20", width=3)
            for offset in (0, 19):
                draw.polygon([(x+offset, y+4), (x+offset-5, y+21), (x+offset+5, y+21)], fill=red)
                draw.ellipse((x+offset-5, y+16, x+offset+5, y+26), fill=red)
        elif index % 4 == 1:
            draw.rounded_rectangle((x-55, y-47, x+14, y+45), 9, fill=red)
            draw.line((x+3,y-41,x+3,y+40), fill="#f3bd9d",width=2)
        else:
            for dx in (-30, 0, 30):
                draw.regular_polygon((x+dx, y, 12), n_sides=5, fill=red)
        yield {"id": f"reserve-{index:02}", "attendu": injured}, image.rotate(
            rng.randint(-40, 40), fillcolor="#ecebec")
