"""Assemble face_keys/*.png of one or more slugs into out/mosshollow_town/cast/<slug>/v2/face_keys_sheet.png (Pillow)."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
for slug in sys.argv[1:]:
    folder = ROOT / "out/mosshollow_town/cast" / slug / "v2"
    shots = sorted((folder / "face_keys").glob("*.png"), key=lambda p: p.stat().st_mtime)
    cols = 6
    rows = (len(shots) + cols - 1) // cols
    W, H = 300, 324
    sheet = Image.new("RGB", (cols * W, rows * H + 44), "#F6F1E6")
    d = ImageDraw.Draw(sheet)
    try:
        f1, f2 = ImageFont.truetype("georgia.ttf", 26), ImageFont.truetype("segoeui.ttf", 16)
    except OSError:
        f1 = f2 = ImageFont.load_default()
    d.text((12, 8), f"{slug} face keys", font=f1, fill="#322C31")
    for i, p in enumerate(shots):
        x, y = (i % cols) * W, (i // cols) * H + 44
        with Image.open(p) as im:
            sheet.paste(im.convert("RGB").resize((W, W)), (x, y))
        d.text((x + W // 2, y + W + 11), p.stem, font=f2, fill="#322C31", anchor="mm")
    sheet.save(folder / "face_keys_sheet.png")
    print("SHEET", folder / "face_keys_sheet.png")
