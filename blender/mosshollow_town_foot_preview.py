"""Fast look-assert + low-angle foot close-up render (Cycles 8 spp, 480x360) for one or more characters.
Usage: blender -b --factory-startup --python-exit-code 1 -P blender/mosshollow_town_foot_preview.py -- <slug> [<slug> ...]
"""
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
from mosshollow_town_look import bounds


def render_foot_closeup(slug):
    bpy.ops.wm.read_factory_settings(use_empty=False)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    spec, objects = authored_look(slug)
    lo, hi, tris = bounds(objects)
    excluded = spec.get("heightExcludedChains", ())
    figure = [o for o in objects if o.get("weight_chain") not in excluded]
    flo, fhi, _ = bounds(figure)
    height = fhi[2] - flo[2]
    head = next(o for o in objects if o.name == spec.get("headObject", "Head"))
    body = next(o for o in objects if o.name == spec.get("bodyObject", "Baker coat"))
    a, b, _ = bounds([head])
    c, d, _ = bounds([body])
    scale = spec["willowHeightMetres"] * spec["heightRelativeToWillow"] / height
    print(
        "LOOK MEASURES", slug, tris, "triangles; height", round(height * scale, 4),
        "head fraction", round((b[2] - a[2]) / height, 4),
        "head/body width", round((b[0] - a[0]) / (d[0] - c[0]), 4),
        "hip fraction", round((spec["spine"][0] - lo[2]) / height, 4),
        flush=True,
    )
    lo_head, hi_head = spec.get("headFractionRange", (.30, .36))
    lo_ratio, hi_ratio = spec.get("headBodyRange", (1.1, 1.3))
    lo_hip, hi_hip = spec.get("hipRange", (.17, .22))
    assert 10000 <= tris <= 16000, f"{slug} tris {tris} out of [10000, 16000]"
    assert lo_head <= (b[2] - a[2]) / height <= hi_head, f"{slug} headFraction {(b[2]-a[2])/height}"
    assert lo_ratio <= (b[0] - a[0]) / (d[0] - c[0]) <= hi_ratio, f"{slug} head/body {(b[0]-a[0])/(d[0]-c[0])}"
    assert lo_hip <= (spec["spine"][0] - lo[2]) / height <= hi_hip, f"{slug} hipFraction {(spec['spine'][0]-lo[2])/height}"

    for obj in objects:
        bpy.context.view_layer.objects.active = obj
        for mod in list(obj.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)
        obj.location *= scale
        obj.scale *= scale
    bpy.context.view_layer.update()
    corners = [obj.matrix_world @ Vector(p) for obj in objects for p in obj.bound_box]
    low = min(v.z for v in corners)
    for obj in objects:
        obj.location.z -= low
    bpy.context.view_layer.update()

    foot_objs = [o for o in objects if str(o.get("weight_chain", "")).startswith(("foot_", "leg_"))]
    foot_pts = [o.matrix_world @ v.co for o in foot_objs for v in o.data.vertices if (o.matrix_world @ v.co).z <= max(0.32, (fhi[2] - flo[2]) * scale * 0.25)]
    if not foot_pts:
        foot_pts = [o.matrix_world @ v.co for o in foot_objs for v in o.data.vertices]
    fx0, fx1 = min(p.x for p in foot_pts), max(p.x for p in foot_pts)
    fy0, fy1 = min(p.y for p in foot_pts), max(p.y for p in foot_pts)
    fz0, fz1 = min(p.z for p in foot_pts), max(p.z for p in foot_pts)
    span = max(fx1 - fx0, fy1 - fy0, fz1 - fz0, 0.35)
    focus = Vector(((fx0 + fx1) * 0.5, (fy0 + fy1) * 0.5, max(0.06, (fz0 + fz1) * 0.45)))

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 8
    scene.cycles.use_denoising = True
    scene.render.film_transparent = False
    scene.render.resolution_x = 480
    scene.render.resolution_y = 360
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "Standard"
    scene.world.use_nodes = False
    scene.world.color = (0.90, 0.88, 0.82)

    # Cozy ground disc so sole contact and ankle grounding read clearly.
    bpy.ops.mesh.primitive_cylinder_add(vertices=36, radius=span * 1.4, depth=0.04, location=(focus.x, focus.y, -0.02))
    ground = bpy.context.object
    gmat = bpy.data.materials.new("PreviewGround")
    gmat.use_nodes = True
    bsdf = gmat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*shapes.srgb("8D9A78"), 1.0)
    bsdf.inputs["Roughness"].default_value = 0.95
    ground.data.materials.append(gmat)

    def light(label, offset, power, size):
        bpy.ops.object.light_add(type="AREA", location=focus + Vector(offset) * span)
        o = bpy.context.object
        o.name = label
        o.rotation_euler = (focus - o.location).to_track_quat("-Z", "Y").to_euler()
        o.data.energy = power * span ** 2
        o.data.shape = "DISK"
        o.data.size = size * span

    light("Softbox", (-1.8, -2.5, 2.2), 180, 2.2)
    light("Fill", (2.0, -1.6, 1.0), 80, 1.8)
    light("Rim", (0.5, 2.2, 1.5), 110, 1.5)

    bpy.ops.object.camera_add()
    cam = bpy.context.object
    scene.camera = cam
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = span * 1.45
    dir_v = Vector((math.sin(math.radians(34)), -math.cos(math.radians(34)), 0.34)).normalized()
    cam.location = focus + dir_v * (span * 6.0 + 1.0)
    cam.rotation_euler = (-dir_v).to_track_quat("-Z", "Y").to_euler()

    out = ROOT / "out/mosshollow_town/cast" / slug / "v2/foot_closeup.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    print("FOOT CLOSEUP", out, flush=True)


if __name__ == "__main__":
    slugs = sys.argv[sys.argv.index("--") + 1:]
    for s in slugs:
        render_foot_closeup(s)
