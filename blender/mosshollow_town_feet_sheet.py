"""Assemble a labelled close-up catalog of all 22 town character foot archetypes.
Reads out/mosshollow_town/cast/<slug>/v2/foot_closeup.png and writes
out/mosshollow_town/cast/_batches/foot_types_sheet.png.
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
CAST = ROOT / "out/mosshollow_town/cast"
OUT = CAST / "_batches/foot_types_sheet_v3.png"
PAPER = "#F6F1E6"

ENTRIES = [
    ("yarrow", "Yarrow · Deer", "Cloven hooves, sharp V-cleft + fetlock ring"),
    ("ottilie_hush", "Ottilie Hush · Owl", "Zygodactyl 2+2 talons + puffed feather cuff"),
    ("rook", "Rook · Crow", "3+1 knuckled toes + feathered collar"),
    ("kip", "Kip · Kingfisher", "Fused toes + dart nails + blue cuff"),
    ("heron", "Prof. Heron · Heron", "Stilt toes, basal web + quill nails"),
    ("zinnia", "Mayor Zinnia · Goose", "Scalloped full web + paddle nails"),
    ("barnaby", "Barnaby · Beaver", "4-toe paddle web + chisel nails"),
    ("ivy", "Ivy · Duckling", "Rain boots + yellow pull loop"),
    ("lottie", "Lottie · Frog", "Suction discs + U-scallop web"),
    ("thistle", "Thistle · Toad", "Stubby callused toes + warts"),
    ("vesper", "Vesper · Salamander", "Gold-bead toes + gold spots"),
    ("wick", "Wick · Newt", "Wax-drip tips, toes in, left wax ring"),
    ("juniper", "Juniper · Mole", "Spade nails + digging spur"),
    ("nana_clover", "Nana Clover · Badger", "Tight toes + short trench claws"),
    ("quill", "Quill · Porcupine", "Parallel toes + walnut claws"),
    ("sorrel", "Sorrel · Squirrel", "Compact springy toes + cinnamon claws"),
    ("posy", "Posy · Harvest mouse", "Pink toes + nail domes + fur puff"),
    ("nettle", "Nettle · Fox", "Canine oval paw + pebble nails"),
    ("odo", "Odo · Raccoon", "4 fingers + thumb-toe + oval nails"),
    ("mossback", "Old Mossback · Turtle", "Flared pillar + horn wedges + moss"),
    ("umber", "Umber · Bat", "115° C-hook toes on knuckles"),
    ("xyla", "Xyla · Dragonfly", "Y-fork prongs + caliper cleats + lime cuff"),
]


def font(name, size):
    return ImageFont.truetype(str(Path("C:/Windows/Fonts") / name), size)


def main():
    cols = 5
    rows = (len(ENTRIES) + cols - 1) // cols
    tw, th = 330, 248
    pad, cap_h, top_h = 18, 56, 92
    w = pad + cols * (tw + pad)
    h = top_h + rows * (th + cap_h + pad) + pad
    sheet = Image.new("RGB", (w, h), PAPER)
    d = ImageDraw.Draw(sheet)
    d.text((24, 14), "Mosshollow Town · Bespoke Feet v3.1 (22 characters)", font=font("georgia.ttf", 30), fill="#322C31")
    d.text((24, 54), "Art-director spec + v3.1 compact pass 2026-12-09 · low-angle Cycles close-ups · unrigged", font=font("segoeui.ttf", 16), fill="#56736B")
    d.line((24, 82, w - 24, 82), fill="#D4CBBC", width=1)

    for idx, (slug, title, sub) in enumerate(ENTRIES):
        r, c = divmod(idx, cols)
        x = pad + c * (tw + pad)
        y = top_h + r * (th + cap_h + pad)
        img_path = CAST / slug / "v2/foot_closeup.png"
        if img_path.exists():
            with Image.open(img_path) as im:
                im = im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
                sheet.paste(im, (x, y))
        else:
            d.rectangle((x, y, x + tw, y + th), fill="#E4DDD0", outline="#C2B8A6")
            d.text((x + tw // 2, y + th // 2), f"MISSING {slug}", font=font("segoeui.ttf", 15), fill="#8A3B3B", anchor="mm")
        d.rectangle((x, y + th, x + tw, y + th + cap_h), fill="#EDE6D8", outline="#D4CBBC")
        d.text((x + 10, y + th + 10), title, font=font("georgia.ttf", 16), fill="#322C31")
        d.text((x + 10, y + th + 33), sub, font=font("segoeui.ttf", 13), fill="#56736B")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(OUT)
    print("WROTE", OUT)


if __name__ == "__main__":
    main()
