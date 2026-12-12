"""Assemble the look approval sheets (argv[1] = slug, default nana_clover) from the Cycles RGBA previews (Python/Pillow)."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parents[1]
TOWN=ROOT/"out/mosshollow_town"
import sys
SLUG=sys.argv[1] if len(sys.argv)>1 else "nana_clover"
OUT=TOWN/"cast"/SLUG/"v2"
import json
_LEGACY={"rook":("Rook","Crow · Lantern Tower keeper","Rook · 48°"),"nana_clover":("Nana Clover","Badger baker","Nana Clover · 60°"),"ottilie_hush":("Ottilie Hush","Great grey owl · librarian and star-keeper","Ottilie Hush · 20°")}
if (OUT/"look.json").exists() and SLUG not in _LEGACY:
    _info=json.loads((OUT/"look.json").read_text(encoding="utf-8"))
    TITLE,SUB,SIL_LABEL=_info["title"],_info["subtitle"],_info["silLabel"]
else:
    TITLE,SUB,SIL_LABEL=_LEGACY[SLUG]

def font(name,size):
    return ImageFont.truetype(str(Path("C:/Windows/Fonts")/name),size)

def turnaround():
    paper="#F6F1E6"
    sheet=Image.new("RGB",(1312,425),paper)
    draw=ImageDraw.Draw(sheet)
    draw.text((25,14),TITLE,font=font("georgia.ttf",29),fill="#322C31")
    draw.text((25,55),SUB,font=font("segoeui.ttf",16),fill="#56736B")
    draw.line((24,83,1288,83),fill="#D4CBBC",width=1)
    for j,(slug,label) in enumerate([("front","Front"),("three_quarter","Three-quarter"),("side","Side"),("back","Back")]):
        with Image.open(OUT/(SLUG+"_"+slug+".png")) as img:
            img=img.convert("RGBA").resize((300,300),Image.Resampling.LANCZOS)
            x=20+j*322
            sheet.paste(img,(x,90),img)
            draw.text((x+150,402),label,font=font("segoeui.ttf",16),fill="#56736B",anchor="mm")
    sheet.save(OUT/"turnaround.png")

def silhouettes():
    with Image.open(TOWN/"style_ref/GOOD_original_four_silhouettes.png") as originals:
        w,h=originals.size
        sheet=Image.new("RGB",(w+230,h),"white")
        sheet.paste(originals,(0,0))
    with Image.open(OUT/(SLUG+"_silhouette_source.png")) as image:
        alpha=image.convert("RGBA").getchannel("A")
        alpha=alpha.point(lambda a:255 if a>=128 else 0)
        alpha=alpha.crop(alpha.getbbox())
        alpha=alpha.resize((round(120*alpha.width/alpha.height),120),Image.Resampling.LANCZOS)
    centre=w+115
    sheet.paste("black",(centre-alpha.width//2,10,centre-alpha.width//2+alpha.width,130),alpha)
    ImageDraw.Draw(sheet).text((centre,155),SIL_LABEL,font=font("segoeui.ttf",16),fill="#322C31",anchor="mm")
    sheet.save(OUT/"silhouettes_120px.png")

if __name__=="__main__":
    turnaround()
    silhouettes()



