"""Compact QA strip per batch: rest / Joy / JoyLid100 / ClipBlinkGazeUp / Front_AA per slug -> face_qa/ASTRA_<tag>_SHEET.png"""
import sys
from pathlib import Path
from PIL import Image
ROOT = Path(__file__).resolve().parents[1]
tag, slugs = sys.argv[1], sys.argv[2:]
names = ["rest", "Joy", "JoyLid100", "Grumpy", "ClipBlinkGazeUp", "Front_AA"]
W = 240
im = Image.new("RGB", (W * len(names), W * len(slugs)), "white")
for r, s in enumerate(slugs):
    for c, n in enumerate(names):
        p = ROOT / f"out/mosshollow_town/cast/{s}/v2/face_keys/{n}.png"
        if p.exists():
            im.paste(Image.open(p).convert("RGB").resize((W, W)), (c * W, r * W))
out = ROOT / f"out/mosshollow_town/face_qa/ASTRA_{tag}_SHEET.png"
im.save(out)
print("BATCH SHEET", out)
