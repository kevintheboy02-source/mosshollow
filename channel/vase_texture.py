"""Hand-painted vase texture for the Blender v3 banner: cream glaze with colour variation, green leaf sprigs
around the body, thin painted bands at the base and neck. u = around the vase, v = base (bottom of image) -> rim."""
import math, random, sys
from PIL import Image, ImageDraw, ImageFilter

out = sys.argv[1]
W, H = 2400, 1000
random.seed(7)
img = Image.new("RGB", (W, H), (239, 228, 203))
# glaze variation: soft warm/cool blotches + pooling darker toward the base
blot = Image.new("RGB", (W, H))
d = ImageDraw.Draw(blot)
for _ in range(260):
    x, y, r = random.uniform(0, W), random.uniform(0, H), random.uniform(30, 140)
    c = random.choice([(246, 236, 212), (230, 216, 186), (242, 230, 200), (226, 214, 190)])
    for dx in (-W, 0, W):
        d.ellipse((x + dx - r, y - r, x + dx + r, y + r), fill=c)
blot = blot.filter(ImageFilter.GaussianBlur(40))
img = Image.blend(img, blot, 0.55)
d = ImageDraw.Draw(img)
for y in range(H):
    t = y / H  # 0 = top (rim) .. 1 = base
    if t > 0.8:
        a = (t - 0.8) / 0.2 * 0.12
        d.line([(0, y), (W, y)], fill=(int(239 * (1 - a) + 190 * a), int(228 * (1 - a) + 168 * a), int(203 * (1 - a) + 130 * a)))
green, dark = (88, 128, 60), (60, 96, 44)

def brush_band(yc, th, col):
    for x in range(0, W, 3):
        w = th * (0.8 + 0.35 * math.sin(x * 0.013) + 0.15 * random.random())
        yy = yc + 2.5 * math.sin(x * 0.004)
        d.line([(x, yy - w / 2), (x, yy + w / 2)], fill=col, width=4)

brush_band(H * 0.11, 14, green)      # neck band (image top = rim)
brush_band(H * 0.15, 5, dark)
brush_band(H * 0.93, 16, green)      # base band
brush_band(H * 0.885, 5, dark)

def leaf(cx, cy, ang, ln, wd, col):
    pts = []
    for i in range(21):
        t = i / 20
        s = math.sin(math.pi * t) * wd
        pts.append((t * ln, s))
    for i in range(20, -1, -1):
        t = i / 20
        s = -math.sin(math.pi * t) * wd * 0.85
        pts.append((t * ln, s))
    ca, sa = math.cos(ang), math.sin(ang)
    poly = [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts]
    d.polygon(poly, fill=col)

def sprig(cx, base_y, height, lean):
    # stem: gentle curve, painted
    pts = [(cx + lean * math.sin(t * 1.6) * 40, base_y - t * height) for t in [i / 30 for i in range(31)]]
    d.line(pts, fill=dark, width=7, joint="curve")
    for i in range(1, 8):
        t = i / 8.5
        x, y = cx + lean * math.sin(t * 1.6) * 40, base_y - t * height
        sz = 1 - t * 0.45
        col = green if i % 2 else (102, 142, 70)
        leaf(x, y, math.radians(-150 + random.uniform(-8, 8)), 70 * sz, 20 * sz, col)
        leaf(x, y, math.radians(-30 + random.uniform(-8, 8)), 70 * sz, 20 * sz, col)
    leaf(pts[-1][0], pts[-1][1], math.radians(-90), 62, 18, green)

n = 5
for i in range(n):
    cx = (i + 0.5) * W / n + random.uniform(-25, 25)
    sprig(cx, H * 0.8, H * 0.52, random.choice((-1, 1)) * random.uniform(0.6, 1.0))
    # small dotted accents between sprigs
    for k in range(3):
        x = cx + W / n / 2 + random.uniform(-15, 15)
        y = H * (0.42 + 0.1 * k)
        d.ellipse((x - 6, y - 6, x + 6, y + 6), fill=(102, 142, 70))
img = img.filter(ImageFilter.GaussianBlur(1.2))
img.save(out)
print("vase texture", out)
