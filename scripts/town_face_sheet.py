"""Contact sheet for face QA frames: python -I scripts/town_face_sheet.py <outPng> <cols> <scale> <dir> [frame frame ...]  (frames = frame numbers in the PNG sequence names)"""
import sys, re, glob
from PIL import Image, ImageDraw
out, cols, scale, d = sys.argv[1], int(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
files = sorted(glob.glob(d + "/element-*.*")) or sorted(glob.glob(d + "/*.png")) or sorted(glob.glob(d + "/*.jp*g"))
num = lambda p: int(re.findall(r"(\d+)\.(?:png|jpe?g)$", p)[0])
byn = {num(p): p for p in files}
want = [int(x) for x in sys.argv[5:]] or sorted(byn)
ims = []
for n in want:
    if n not in byn: continue
    im = Image.open(byn[n]).convert("RGB"); im = im.resize((int(im.width * scale), int(im.height * scale)))
    ImageDraw.Draw(im).text((6, im.height - 14), f"f{n}", fill=(40, 20, 30)); ims.append(im)
w, h = ims[0].size; rows = (len(ims) + cols - 1) // cols
sheet = Image.new("RGB", (w * cols, h * rows), (255, 255, 255))
for i, im in enumerate(ims): sheet.paste(im, ((i % cols) * w, (i // cols) * h))
sheet.save(out); print(out, len(ims), "frames", sheet.size)
