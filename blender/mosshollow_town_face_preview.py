"""Face-key contact sheet for one authored town character (low-quality Workbench previews).

Usage: blender -b --factory-startup --python-exit-code 1 -P blender/mosshollow_town_face_preview.py -- <slug>
Reads out/mosshollow_town/cast/<slug>/v2/rig.blend, renders the head at 300x300 for each face state and
writes out/mosshollow_town/cast/<slug>/v2/face_keys/<state>.png (assembled into a sheet by face_sheet.py).
"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "blender"))
sys.path.insert(0, str(ROOT / "src/videos/mosshollow/blender"))
from mosshollow_town_enhance import SPECIES  # noqa: E402

slug = sys.argv[sys.argv.index("--") + 1]
folder = ROOT / "out/mosshollow_town/cast" / slug / "v2"
bpy.ops.wm.open_mainfile(filepath=str(folder / "rig.blend"))
arm = bpy.data.objects[slug + "_rig"]
meshes = [o for o in arm.children if o.type == "MESH"]
sp = SPECIES.get(slug, "mammal")

STATES = [
    ("rest", {}),
    ("LowerLidUp", {"LowerLidUp_L": 1, "LowerLidUp_R": 1}),
    ("UpperLidAngle", {"UpperLidAngle_L": 1, "UpperLidAngle_R": 1}),
    ("UpperLidSad", {"UpperLidSad_L": 1, "UpperLidSad_R": 1}),
    ("LidWide", {"LidWide_L": 1, "LidWide_R": 1}),
    ("BrowPinch", {"BrowPinch": 1}),
    ("BrowSquash+", {"BrowSquash_L": 1, "BrowSquash_R": 1}),
    ("BrowSquash-", {"BrowSquash_L": -1, "BrowSquash_R": -1}),
    ("ChinTuck", {"ChinTuck": 1}),
    ("Joy", {"Smile": 1, "LowerLidUp_L": .7, "LowerLidUp_R": .7, "CheekLift_L": 1, "CheekLift_R": 1, "BrowSquash_L": .6, "BrowSquash_R": .6, "BeakCorner_L": 1, "BeakCorner_R": 1}),
    ("Grumpy", {"UpperLidAngle_L": 1, "UpperLidAngle_R": .8, "BrowPinch": 1, "BrowSquash_L": -.8, "BrowSquash_R": -1, "Frown": .7, "NoseScrunch": .6, "BeakCorner_L": -1, "BeakCorner_R": -1}),
    ("Worried", {"UpperLidSad_L": .8, "UpperLidSad_R": .8, "BrowPinch": .8, "Concern": 1, "BrowSquash_L": .5, "BrowSquash_R": .5}),
    ("Startle", {"LidWide_L": 1, "LidWide_R": 1, "BrowRaise_L": 1, "BrowRaise_R": 1, "BrowSquash_L": 1, "BrowSquash_R": 1, "Surprise": 1, "ChinTuck": .6}),
]
if sp in ("mammal", "bird"):
    STATES.append(("CheekLift", {"CheekLift_L": 1, "CheekLift_R": 1}))
if sp == "mammal":
    STATES.append(("NoseScrunch", {"NoseScrunch": 1}))
if sp == "bird":
    STATES += [("BeakCorner+", {"BeakCorner_L": 1, "BeakCorner_R": 1}), ("BeakCorner-", {"BeakCorner_L": -1, "BeakCorner_R": -1})]
if sp == "amphibian":
    STATES.append(("ThroatPuff", {"ThroatPuff": 1, "JawOpen": .3}))
# Joy lids exactly as the runtime should drive them: h = min(Blink, LowerLidUp) goes to HappyClose, the rest stays.
for lu in (0.45, 0.7, 1.0):
    h = min(1.0, lu)
    STATES.append((f"JoyLid{int(lu*100):03d}", {"Blink_L": 1 - h, "Blink_R": 1 - h, "HappyClose_L": h, "HappyClose_R": h, "Smile": 1, "CheekLift_L": 1, "CheekLift_R": 1}))
STATES.append(("JoyLid070_open", {"LowerLidUp_L": .7, "LowerLidUp_R": .7, "Smile": 1, "CheekLift_L": 1, "CheekLift_R": 1}))
STATES += [("ClipBlinkGazeUp", {"Blink": 1, "GazeY": 1}), ("ClipBlinkGazeSide", {"Blink": 1, "GazeX": 1}),
           ("ClipJawSpeechMax", {"JawOpen": 1, "AA": .5, "Teeth": 1, "Tongue": 1})]

scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.light = "STUDIO"
scene.display.shading.color_type = "MATERIAL"
scene.display.shading.show_cavity = True
scene.render.resolution_x = scene.render.resolution_y = 300
scene.render.film_transparent = False
scene.world = scene.world or bpy.data.worlds.new("w")

head = arm.pose.bones["head"]
hp = arm.matrix_world @ head.head
ht = arm.matrix_world @ head.tail
center = hp.lerp(ht, 0.45)
size = (ht - hp).length
cam_data = bpy.data.cameras.new("face_cam")
cam_data.type = "ORTHO"
cam_data.ortho_scale = size * 1.55
cam = bpy.data.objects.new("face_cam", cam_data)
scene.collection.objects.link(cam)
yaw = math.radians(28)
cam.location = center + Vector((math.sin(yaw), -math.cos(yaw), 0.08)) * 6
cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
scene.camera = cam

out = folder / "face_keys"
out.mkdir(parents=True, exist_ok=True)
for label, vals in STATES:
    for o in meshes:
        ks = o.data.shape_keys
        if ks:
            for kb in ks.key_blocks[1:]:
                kb.value = vals.get(kb.name, 0.0)
    scene.render.filepath = str(out / (label + ".png"))
    bpy.ops.render.render(write_still=True)
# Far-eye vs snout check at head yaw (camera swung to the other side, 35 deg)
for label, vals in (("Yaw35_rest", {}), ("Yaw35_AA", {"AA": 1, "JawOpen": .5}), ("Front_AA", {"AA": 1, "JawOpen": .5})):
    yaw2 = math.radians(0 if label.startswith("Front") else -35)
    cam.location = center + Vector((math.sin(yaw2), -math.cos(yaw2), 0.08)) * 6
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
    for o in meshes:
        ks = o.data.shape_keys
        if ks:
            for kb in ks.key_blocks[1:]:
                kb.value = vals.get(kb.name, 0.0)
    scene.render.filepath = str(out / (label + ".png"))
    bpy.ops.render.render(write_still=True)
print("FACE PREVIEW", slug, len(STATES), flush=True)
