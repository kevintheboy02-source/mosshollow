"""Contact sheet for the Mosshollow Town look stills (PLAN 3.7).
Usage: python scripts/town_sheet.py <frames_dir> <out.jpg> [cols]
Reads element-NN.png and render.log (TOWN SHOT lines) from frames_dir, labels each tile with the shot name and
view triangles, and prints the Willow probe luma (median of the torso box, 0-255) where a probe was logged."""
import re
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

src, out = Path(sys.argv[1]), Path(sys.argv[2])
cols = int(sys.argv[3]) if len(sys.argv) > 3 else 5
log = (src/"render.log").read_text(encoding="utf-8", errors="ignore") if (src/"render.log").exists() else ""
info = {}
for m in re.finditer(r"TOWN SHOT (\d+) (\S+) viewTris (\d+) drawnTris \d+(?: probe (-?\d+),(-?\d+),(-?\d+),(-?\d+))?", log):
    info[int(m.group(1))] = (m.group(2), int(m.group(3)), [int(g) for g in m.groups()[3:]] if m.group(4) else None)
files = sorted(src.glob("element-*.png"))
tw, th = 270, 480
rows = (len(files)+cols-1)//cols
sheet = Image.new("RGB", (cols*tw, rows*(th+34)), (24, 22, 28))
draw = ImageDraw.Draw(sheet)
try:
    font = ImageFont.truetype("arial.ttf", 15)
except OSError:
    font = ImageFont.load_default()
for i, f in enumerate(files):
    n = int(re.search(r"(\d+)", f.stem).group(1))
    im = Image.open(f).convert("RGB")
    name, tris, probe = info.get(n, (f.stem, 0, None))
    lum = ""
    if probe:
        x0, y0, x1, y1 = probe
        w, h = x1-x0, y1-y0
        box = (max(0, int(x0+w*.35)), max(0, int(y0+h*.42)), min(im.width, int(x0+w*.65)), min(im.height, int(y0+h*.62)))
        head = (max(0, int(x0+w*.38)), max(0, int(y0+h*.08)), min(im.width, int(x0+w*.62)), min(im.height, int(y0+h*.16)))
        if box[2] > box[0] and box[3] > box[1] and x0 >= 0 and x1 <= im.width:
            px = sorted(int(.299*r+.587*g+.114*b) for r, g, b in im.crop(box).get_flattened_data())
            hx = sorted(int(.299*r+.587*g+.114*b) for r, g, b in im.crop(head).get_flattened_data())
            lum = " torso %d fur %d" % (px[len(px)//2], hx[len(hx)//2])
            print("PROBE", name, "torso luma median", px[len(px)//2], "head fur luma median", hx[len(hx)//2])
        else:
            print("PROBE", name, "Willow partly outside the frame; no luma")
    x, y = (i % cols)*tw, (i//cols)*(th+34)
    sheet.paste(im.resize((tw, th)), (x, y+34))
    draw.text((x+6, y+2), name, fill=(240, 230, 210), font=font)
    draw.text((x+6, y+18), "%dk tris%s" % (tris//1000, lum), fill=(190, 190, 200), font=font)
sheet.save(out, quality=90)
print("sheet", out, sheet.size)
