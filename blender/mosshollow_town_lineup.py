"""Batch lineup: Willow plus town characters at shared scale (Blender part).
Usage: blender -b --factory-startup --python-exit-code 1 -P blender/mosshollow_town_lineup.py -- <batch_name> <slug> [<slug> ...]
Writes out/mosshollow_town/cast/_batches/<batch_name>_{front,three_quarter}.png and <batch_name>.json;
then run python blender/mosshollow_town_lineup_sheet.py <batch_name> for the labelled review sheet."""
import json
import math
import sys
from pathlib import Path
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src/videos/mosshollow/blender"))
sys.path.insert(0, str(ROOT / "blender"))
import mosshollow_chars as shapes
from mosshollow_town_support import authored_look

NAMES = {"nana_clover": ("Nana Clover", "Badger · baker"), "ottilie_hush": ("Ottilie Hush", "Owl · star-keeper"),
         "rook": ("Rook", "Crow · tower keeper"), "willow": ("Willow", "Otter · reference")}
OUT = ROOT / "out/mosshollow_town/cast/_batches"

def evaluated_bounds(objects):
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in objects:
        m = o.evaluated_get(deps)
        pts.extend(m.matrix_world @ v.co for v in m.data.vertices)
    return Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)])

def group(objects, label):
    empty = bpy.data.objects.new(label + " lineup", None)
    bpy.context.collection.objects.link(empty)
    for o in objects:
        o.parent = empty
    return empty

def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    batch, slugs = args[0], args[1:]
    bpy.ops.wm.read_factory_settings(use_empty=False)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    members = []
    before = set(bpy.context.scene.objects)
    shapes.colors = shapes.palette("Willow")
    shapes.willow()
    willow = list(set(bpy.context.scene.objects) - before)
    lo, hi = evaluated_bounds(willow)
    willow_h = hi.z - lo.z
    members.append(("willow", willow, willow, 1.865825 / willow_h, {"title": "Willow", "subtitle": "Otter · reference", "heightRelativeToWillow": 1.0}))
    for slug in slugs:
        spec, objects = authored_look(slug)
        excluded = spec.get("heightExcludedChains", ())
        figure = [o for o in objects if o.get("weight_chain") not in excluded]
        flo, fhi = evaluated_bounds(figure)
        scale = spec["willowHeightMetres"] * spec["heightRelativeToWillow"] / (fhi.z - flo.z)
        members.append((slug, objects, figure, scale, spec))
    groups = []
    for slug, objects, figure, scale, spec in members:
        empty = group(objects, slug)
        empty.scale = (scale,) * 3
        groups.append((slug, empty, objects, spec))
    bpy.context.view_layer.update()
    widths = []
    for slug, empty, objects, spec in groups:
        lo, hi = evaluated_bounds(objects)
        empty.location.z -= lo.z
        empty.location.x -= (lo.x + hi.x) / 2
        empty.location.y -= (lo.y + hi.y) / 2
        widths.append(max(hi.x - lo.x, hi.y - lo.y))
    gap = .35
    total = sum(widths) + gap * (len(widths) - 1)
    x = -total / 2
    centres = []
    for (slug, empty, objects, spec), w in zip(groups, widths):
        empty.location.x += x + w / 2
        centres.append(x + w / 2)
        x += w + gap
    bpy.context.view_layer.update()
    allobj = [o for _, _, objs, _ in groups for o in objs]
    lo, hi = evaluated_bounds(allobj)
    tallest = hi.z
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"
    scene.world.color = (.42, .42, .42)
    centre = Vector((0, 0, tallest * .5))
    def light(label, offset, power, size):
        bpy.ops.object.light_add(type="AREA", location=centre + Vector(offset) * max(tallest, total * .35))
        o = bpy.context.object
        o.name = label
        o.rotation_euler = (centre - o.location).to_track_quat("-Z", "Y").to_euler()
        o.data.energy = power * max(tallest, total * .35) ** 2
        o.data.shape = "DISK"
        o.data.size = size * max(tallest, total * .35)
    light("Softbox", (-1.4, -2, 2), 140, 2)
    light("Fill", (1.6, -1.1, .75), 60, 1.7)
    light("Rim", (.4, 1.8, 1.6), 160, 1.4)
    bpy.ops.object.camera_add()
    cam = bpy.context.object
    scene.camera = cam
    cam.data.type = "ORTHO"
    margin = 1.10
    view_w, view_h = total + 2 * gap, tallest * 1.12
    px_h = 760
    px_w = int(round(px_h * view_w / view_h / 2) * 2)
    scene.render.resolution_x, scene.render.resolution_y = px_w, px_h
    scene.render.resolution_percentage = 100
    cam.data.ortho_scale = max(view_w, view_h * px_w / px_h)
    OUT.mkdir(parents=True, exist_ok=True)
    cam.location = Vector((0, -30, tallest * .5 + .0))
    cam.rotation_euler = (math.pi / 2, 0, 0)
    for view, yaw in (("front", 0), ("three_quarter", 35)):
        for slug, empty, objects, spec in groups:
            empty.rotation_euler.z = math.radians(yaw)
        scene.render.filepath = str(OUT / f"{batch}_{view}.png")
        bpy.ops.render.render(write_still=True)
    meta = {"batch": batch, "px": [px_w, px_h], "orthoWidth": cam.data.ortho_scale, "members": []}
    for (slug, empty, objects, spec), cx in zip(groups, centres):
        title, sub = spec.get("title"), spec.get("subtitle")
        if not title:
            title, sub = NAMES.get(slug, (slug, ""))
        meta["members"].append({"slug": slug, "title": title, "subtitle": sub,
                                "u": .5 + cx / cam.data.ortho_scale,
                                "height": round(spec.get("heightRelativeToWillow", 1) * 1.865825, 3),
                                "rel": spec.get("heightRelativeToWillow", 1)})
    (OUT / f"{batch}.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    print("LINEUP DONE", batch, px_w, px_h, flush=True)

main()
