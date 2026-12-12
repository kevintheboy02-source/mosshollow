"""Use -- --look nana_clover for the unrigged review scene."""
import argparse
import json
import re
import sys
from pathlib import Path
import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src/videos/mosshollow/blender"))
sys.path.insert(0, str(ROOT / "blender"))
import mosshollow_chars as shapes
import mosshollow_rig as rig
from mosshollow_bake import bake, select
from mosshollow_export import embed_mask

def generate(card, rig_only=False, verify_only=False):
    name = card["slug"]
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name):
        raise ValueError("Expected a filename-safe character slug")
    tier = card["tier"]
    if card.get("template") not in ("authored", "Tansy") and tier != "CROWD":
        raise ValueError("SUPPORT characters require a registered Python builder")
    dest = ROOT / "public/mosshollow_town/chars"
    dest.mkdir(exist_ok=True, parents=True)
    maps_dir = ROOT / "out/mosshollow_town/cast" / name / "maps"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if card.get("template") == "authored":
        from mosshollow_town_support import AUTHORED, save_rig, bake_saved, verify_saved
        card = AUTHORED[name][0]
        folder = maps_dir.parent / "v2"
        if verify_only:
            verify_saved(card, folder)
            return
        if rig_only:
            save_rig(card, folder)
            return
        arm, objects, maps = bake_saved(card, folder)
        maps_dir = folder / "maps"
    elif rig_only or verify_only:
        raise ValueError("Rig stage flags expect an authored SUPPORT card")
    elif card.get("template") == "Tansy":
        if tier != "HERO" or card["speciesParts"] != ["upright ear", "folded ear", "puff tail"] or card["prop"] != "leaf paddle":
            raise ValueError("The approved Tansy template requires her signature parts and paddle")
        shapes.PALETTES["Tansy"][2] = card["accent"].lstrip("#")
        shapes.colors = shapes.palette("Tansy")
        shapes.tansy()
        rig.make_mouth("Tansy", shapes.oval)
        objects = list(bpy.context.scene.objects)
        rig.prepare(objects)
        maps = bake(name, objects, maps_dir)
        arm = rig.attach("Tansy", objects, card["proportions"]["scale"])
    else:
        from mosshollow_town_parts import build
        arm, objects, maps = build(card, maps_dir)
    select([arm, *objects])
    bpy.context.view_layer.objects.active = arm
    stage = dest / (name + ".building.glb")
    bpy.ops.export_scene.gltf(filepath=str(stage), export_format="GLB", use_selection=True,
        export_skins=True, export_morph=True, export_morph_normal=False, export_attributes=True,
        export_animations=tier=="CROWD", export_extras=True, export_yup=True,
        export_rest_position_armature=True)
    embed_mask(stage, Path(maps["mask"].filepath_raw))
    if stage.stat().st_size >= (2000000 if tier == "CROWD" else 15000000):
        raise ValueError("Character exceeds GLB size budget")
    stage.replace(dest / (name + ".glb"))

if __name__ == "__main__":
    from mosshollow_town_support import AUTHORED
    parser = argparse.ArgumentParser()
    stages = parser.add_mutually_exclusive_group()
    for stage in ("look","rig-only","verify-rig","publish"):
        stages.add_argument("--"+stage, dest="stage", action="store_const", const=stage)
    parser.add_argument("characters", nargs="+")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    for target in args.characters:
        if target in AUTHORED:
            if args.stage == "look":
                from mosshollow_town_look import preview
                preview(target, ROOT/"out/mosshollow_town/cast"/target/"v2")
                continue
            if args.stage is None:
                parser.error("Select an authored stage, e.g. --look nana_clover")
            card = AUTHORED[target][0]
        else:
            if args.stage in ("look","rig-only","verify-rig"):
                parser.error("Select a registered Python character by name")
            card = json.loads(Path(target).read_text(encoding="utf-8-sig"))
            if card.get("template") == "authored":
                parser.error("Select the registered builder by name")
        generate(card, args.stage=="rig-only", args.stage=="verify-rig")

