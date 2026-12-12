"""Labelled batch lineup sheet (system Python + Pillow).
Usage: python blender/mosshollow_town_lineup_sheet.py <batch_name> [title]"""
import json
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out/mosshollow_town/cast/_batches"
PAPER = "#F6F1E6"

def font(name, size):
    return ImageFont.truetype(str(Path("C:/Windows/Fonts") / name), size)

def main():
    batch = sys.argv[1]
    heading = sys.argv[2] if len(sys.argv) > 2 else batch.replace("_", " ").title()
    meta = json.loads((OUT / f"{batch}.json").read_text(encoding="utf-8"))
    front = Image.open(OUT / f"{batch}_front.png").convert("RGBA")
    tq = Image.open(OUT / f"{batch}_three_quarter.png").convert("RGBA")
    w, h = front.size
    alpha = tq.getchannel("A").point(lambda a: 255 if a >= 128 else 0)
    # Silhouette row: shrink so Willow (1.866 m) stands about 120 px tall.
    willow_px = 1.865825 * w / meta["orthoWidth"]
    sil_scale = 120 / willow_px
    sil = alpha.resize((max(1, int(w * sil_scale)), max(1, int(h * sil_scale))), Image.Resampling.LANCZOS)
    sil = sil.point(lambda a: 255 if a >= 128 else 0)
    top, label_h, sil_h = 92, 70, sil.height + 30
    sheet = Image.new("RGB", (w, top + h * 2 + label_h + sil_h + 20), PAPER)
    d = ImageDraw.Draw(sheet)
    d.text((24, 14), heading, font=font("georgia.ttf", 32), fill="#322C31")
    d.text((24, 58), "Shared scale with Willow (1.87 m) · front, three-quarter, 120 px silhouettes · unrigged look",
           font=font("segoeui.ttf", 17), fill="#56736B")
    d.line((24, 86, w - 24, 86), fill="#D4CBBC", width=1)
    sheet.paste(front, (0, top), front)
    y_lab = top + h
    for m in meta["members"]:
        x = int(m["u"] * w)
        d.text((x, y_lab + 18), m["title"], font=font("georgia.ttf", 22), fill="#322C31", anchor="mm")
        d.text((x, y_lab + 44), f'{m["subtitle"]} · {m["rel"]:.2f}× Willow', font=font("segoeui.ttf", 14),
               fill="#56736B", anchor="mm")
    sheet.paste(tq, (0, y_lab + label_h), tq)
    ys = y_lab + label_h + h + 10
    sheet.paste("black", ((w - sil.width) // 2, ys, (w - sil.width) // 2 + sil.width, ys + sil.height), sil)
    out = OUT / f"{batch}_sheet.png"
    sheet.save(out)
    print(out)

if __name__ == "__main__":
    main()
