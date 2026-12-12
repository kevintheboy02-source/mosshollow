"""Face-geometry audit for published Mosshollow Town GLBs (FACE_SYSTEM_BRIEF criteria 1-4, 7).

Usage: blender -b --factory-startup --python-exit-code 1 -P blender/mosshollow_town_face_audit.py -- <out.json> slug [slug ...]
Imports each public/mosshollow_town/chars/<slug>.glb and records:
  - triangles, joints, morph names (union over meshes), contract morph/bone presence
  - face parts found (eyes, lids, brows, glasses, whiskers, crest/tufts, ears, throat, teeth, tongue, beak/jaw)
  - extreme-pose clipping counts (BVH triangle overlaps) for eye vs lid, glasses vs brow, teeth/tongue vs head shell
"""
import json
import re
import sys
from pathlib import Path

import bpy
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[1]
CONTRACT_MORPHS = ["LowerLidUp_L", "LowerLidUp_R", "UpperLidAngle_L", "UpperLidAngle_R", "LidWide_L", "LidWide_R",
                   "BrowPinch", "BrowSquash_L", "BrowSquash_R", "CheekLift_L", "CheekLift_R", "NoseScrunch",
                   "BeakCorner_L", "BeakCorner_R", "ThroatPuff", "ChinTuck"]
CONTRACT_BONES = ["sec_ear_L_0", "sec_ear_R_0", "sec_whisker_L", "sec_whisker_R", "sec_crest_0",
                  "sec_antenna_L", "sec_antenna_R", "sec_glasses"]
PARTS = {
    "eye": r"^eye(?!lid| glint| patch)", "lid": r"eyelid|heavy lid", "brow": r"brow", "glasses": r"spectacle|glasses|monocle|lens|goggle",
    "whisker": r"whisker", "crest": r"crest|tuft|crown feather|antenna|feeler|quill crown|plume", "ear": r"(^|\s)ear|ear(\s|$)",
    "throat": r"throat|chin pouch|dewlap|gular", "teeth": r"teeth|tooth|incisor|tusk", "tongue": r"tongue",
    "jaw": r"lower jaw|lower beak|lower bill|^chin|lower lip", "beak": r"beak|bill", "mouth": r"mouth",
    "hat": r"hat|cap|hood|bonnet|beret|crown(?! feather)", "collar": r"collar|scarf|bandana|wrap|shoulder wrap|shawl|cape|ruff",
}


def tris(o):
    o.data.calc_loop_triangles()
    return len(o.data.loop_triangles)


def bvh(o, deps):
    ev = o.evaluated_get(deps)
    me = ev.to_mesh()
    verts = [o.matrix_world @ v.co for v in me.vertices]
    polys = [tuple(p.vertices) for p in me.polygons]
    ev.to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys) if polys else None


def set_keys(meshes, values):
    for o in meshes:
        ks = o.data.shape_keys
        if not ks:
            continue
        for kb in ks.key_blocks[1:]:
            kb.value = values.get(kb.name, 0.0)
    bpy.context.view_layer.update()


def overlaps(a_objs, b_objs, deps):
    n = 0
    trees_b = [t for t in (bvh(o, deps) for o in b_objs) if t]
    for a in a_objs:
        ta = bvh(a, deps)
        if not ta:
            continue
        for tb in trees_b:
            n += len(ta.overlap(tb))
    return n


def audit(slug):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(ROOT / "public/mosshollow_town/chars" / (slug + ".glb")))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    arm = next((o for o in bpy.context.scene.objects if o.type == "ARMATURE"), None)
    bones = [b.name for b in arm.data.bones] if arm else []
    morphs = sorted({kb.name for o in meshes if o.data.shape_keys for kb in o.data.shape_keys.key_blocks[1:]})

    def find(pat):
        return [o for o in meshes if re.search(pat, o.name, re.I)]

    parts = {k: sorted({o.name.split(".")[0] for o in find(p)}) for k, p in PARTS.items()}
    eyes = [o for o in meshes if re.match(r"^eye", o.name, re.I) and not re.search(r"glint|lid|patch|brow|lash", o.name, re.I)]
    lids = find(PARTS["lid"])
    brows = find(PARTS["brow"])
    glasses = find(PARTS["glasses"])
    inner = find(r"teeth|tooth|tongue")
    shell = [o for o in meshes if re.search(r"head|muzzle|snout|beak|bill|face|cheek|jaw|chin", o.name, re.I) and o not in inner and o not in eyes and o not in lids]
    deps = bpy.context.evaluated_depsgraph_get()
    clips = {}
    poses = {
        "rest": {},
        "blink_gaze_up": {"Blink": 1.0, "GazeY": 1.0},
        "blink_gaze_side": {"Blink": 1.0, "GazeX": 1.0},
        "squint_eyesize": {"Squint_L": 1.0, "Squint_R": 1.0, "EyeSize": 1.0},
        "brow_max": {"BrowRaise_L": 1.0, "BrowRaise_R": 1.0, "Curiosity": 1.0},
        "jaw_max": {"JawOpen": 1.0, "AA": 1.0, "Surprise": 1.0, "Teeth": 1.0, "Tongue": 1.0},
        "jaw_speech": {"JawOpen": 1.0, "AA": 0.5, "Teeth": 1.0, "Tongue": 1.0},
    }
    base = {}
    for pname, vals in poses.items():
        set_keys(meshes, vals)
        deps = bpy.context.evaluated_depsgraph_get()
        r = {}
        if eyes and lids and pname.startswith(("rest", "blink", "squint")):
            r["eye_vs_lid"] = overlaps(eyes, lids, deps)
        if glasses and brows and pname in ("rest", "brow_max"):
            r["glasses_vs_brow"] = overlaps(glasses, brows, deps)
        if inner and shell and pname in ("rest", "jaw_max", "jaw_speech"):
            r["mouth_inner_vs_shell"] = overlaps(inner, shell, deps)
        clips[pname] = r
    set_keys(meshes, {})
    return {
        "slug": slug,
        "triangles": sum(tris(o) for o in meshes),
        "joints": len(bones),
        "morph_count": len(morphs),
        "morphs": morphs,
        "contract_morphs_present": [m for m in CONTRACT_MORPHS if m in morphs],
        "contract_bones_present": [b for b in CONTRACT_BONES if b in bones],
        "sec_bones": [b for b in bones if b.startswith("sec_")],
        "parts": parts,
        "clip_overlaps": clips,
    }


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    out, slugs = Path(args[0]), args[1:]
    results = []
    for s in slugs:
        r = audit(s)
        results.append(r)
        print("AUDIT", s, r["triangles"], "tris", r["joints"], "joints", r["morph_count"], "morphs", json.dumps(r["clip_overlaps"]), flush=True)
    out.write_text(json.dumps(results, indent=1), encoding="utf-8")
