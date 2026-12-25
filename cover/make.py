#!/usr/bin/env python3
"""Make the Wayback Labs tile cover (1200x630) from cover scans. Run: python3 cover/make.py"""
import pathlib
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
PICK = ["nucleartimefreez01unse", "nucleartimes01unse_2", "nucleartimes02unse_3", "nucleartimes04unse_1",
        "nucleartimes05unse_1", "nucleartimes06unse_1", "nucleartimes08unse"]
FONT = "/System/Library/Fonts/Supplemental/Arial Black.ttf"

canvas = Image.new("RGB", (1200, 630), (20, 20, 20))
w = 1200 // 4 - 8
for k, ident in enumerate(PICK[:4]):
    im = Image.open(ROOT / "docs/img/covers" / f"{ident}.jpg").convert("RGB")
    im = im.resize((w, round(w * im.height / im.width))).crop((0, 0, w, 390))
    canvas.paste(im, (6 + k * 300, 0))
d = ImageDraw.Draw(canvas)
d.rectangle((0, 390, 1200, 402), fill=(168, 20, 15))
d.text((600, 478), "NUCLEAR TIMES", font=ImageFont.truetype(FONT, 100), fill="white", anchor="mm")
d.text((600, 572), "1982–1990 · the movement to stop the arms race",
       font=ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 38), fill=(255, 190, 180), anchor="mm")
canvas.save(ROOT / "cover/nuclear-times-cover.jpg", quality=86, optimize=True)
