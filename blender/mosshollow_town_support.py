"""Authored SUPPORT geometry, rest rigs and production handoff for the town charkit."""
import bpy
from mathutils import Vector
from mosshollow_bake import select
from mosshollow_town_bake import bake_town
from mosshollow_town_enhance import (
    NO_TEETH_SLUGS,
    build_enhanced_face,
    contract_morphs,
    build_enhanced_skeleton,
    prepare_enhanced,
    weight_enhanced,
)
import mosshollow_chars as shapes

from mosshollow_town_nana import nana_clover, SPEC as NANA
from mosshollow_town_ottilie import ottilie_hush, SPEC as OTTILIE

from mosshollow_town_rook import rook, SPEC as ROOK

AUTHORED = {"rook": (ROOK, rook), "nana_clover": (NANA, nana_clover), "ottilie_hush": (OTTILIE, ottilie_hush)}

# Later town characters live in blender/mosshollow_town_<slug>.py and export SPEC plus a
# builder function named after the slug.
import importlib
TOWN_CAST = ["barnaby","lottie","mossback","thistle","vesper","ivy","sorrel","posy","kip",
             "nettle","odo","quill","heron","juniper","umber","wick","xyla","yarrow","zinnia"]
for _slug in TOWN_CAST:
    try:
        _module = importlib.import_module("mosshollow_town_" + _slug)
    except ModuleNotFoundError as _err:
        if _err.name != "mosshollow_town_" + _slug:
            raise
        continue
    AUTHORED[_slug] = (_module.SPEC, getattr(_module, _slug))


def authored_look(name):
    spec, builder = AUTHORED[name]
    before = set(bpy.context.scene.objects)
    builder()
    meshes = sorted(set(bpy.context.scene.objects)-before, key=lambda o:o.name)
    for obj in meshes:
        if obj.type != "MESH" or "weight_chain" not in obj:
            raise ValueError("Authored mesh needs a weight assignment: " + obj.name)
    return spec, meshes

def skeleton(card):
    data=bpy.data.armatures.new(card["slug"]+" skeleton")
    arm=bpy.data.objects.new(card["slug"]+"_rig",data)
    bpy.context.collection.objects.link(arm)
    select([arm])
    bpy.ops.object.mode_set(mode="EDIT")
    segments={}
    def chain(names,points,parent=None):
        for name,a,b in zip(names,points,points[1:]):
            bone=data.edit_bones.new(name)
            bone.head,bone.tail=a,b
            if parent:
                bone.parent=data.edit_bones[parent]
            segments[name]=(bone.head.copy(),bone.tail.copy())
            parent=name
    chain(["root"],[(0,0,0),(0,.05,0)])
    hip,waist,chest,neck,crown=card["spine"]
    chain(["hips","spine1","chest","neck","head"],
          [(0,0,hip),(0,0,waist),(0,0,chest),(0,-.018,neck),(0,-.03,neck+.032),(0,-.035,crown)],"root")
    chain(["tail"],[(0,.10,hip),card["tailTip"]],"hips")
    for side,sign in (("L",1),("R",-1)):
        for labels,joints,parent,end in [(("upperarm","forearm","hand"),"arm","chest",(0,-.042,-.015)),
                                         (("thigh","shin","foot"),"leg","hips",(0,-.081,-.024))]:
            pts=[Vector((sign*x,y,z)) for x,y,z in card[joints]]
            if joints+"_"+side in card:
                pts=[Vector(p) for p in card[joints+"_"+side]]
            chain([n+"_"+side for n in labels],[*pts,pts[-1]+Vector(end)],parent)
    for socket in card["sockets"]:
        pt=Vector(socket["position"])
        chain(["socket_"+socket["name"]],[pt,pt+Vector((0,0,.035))],socket["bone"])
    for extra in card.get("extraBones", ()):
        chain([extra["name"]],[Vector(extra["head"]),Vector(extra["tail"])],extra["parent"])
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm,segments


def chain_for(group,card):
    if group=="torso":
        return ["hips","spine1","chest"]
    if group=="socket_main":
        return ["socket_"+card["sockets"][0]["name"]]
    if group.startswith("arm_"):
        return [s+group[-2:] for s in ("upperarm","forearm")]
    if group.startswith("leg_"):
        return [s+group[-2:] for s in ("thigh","shin")]
    return [group]


def face_keys(obj,p,card):
    label=p["label"]
    if label.startswith(("Eye_","Glint_")):
        pivot=card["eyeZ"]
        morph(obj,"Blink",lambda v:(v.x,v.y,pivot+(v.z-pivot)*.06))
    if label.startswith("Brow_") or label=="Mouth aperture":
        face(obj,label,Vector(p["center"]),"SUPPORT")
    if label=="Lower jaw":
        # The lower mandible opens around its rear hinge on birds and mammals.
        ys=[v.co.y for v in obj.data.vertices]
        back=max(ys)
        for name,amount in {"AA":.32,"EE":.08,"OH":.23,"MBP":-.018,"FV":.045,
                            "Surprise":.40,"Smile":.05,"Frown":.025}.items():
            morph(obj,name,lambda v:(v.x,v.y,v.z-(back-v.y)*amount))


def build(card):
    assert card["tier"] == "SUPPORT"
    name = card["slug"]
    spec, records = authored_look(name)
    before = set(bpy.context.scene.objects)
    mx, my, mz, mw = spec["mouth"]
    mouth_obj = shapes.oval("Mouth aperture", (mx, my, mz), (mw, 0.009, mw * 0.038), 4, detail=16)
    for obj in set(bpy.context.scene.objects) - before:
        obj["weight_chain"] = "head"
        obj["face_role"] = obj.name
        records.append(obj)
    prepare_enhanced(records)
    arm, segments = build_enhanced_skeleton(card, records)
    for obj in records:
        weight_enhanced(obj, obj["weight_chain"], card, segments)
        obj.parent = arm
        obj.modifiers.new("Town skin", "ARMATURE").object = arm
        if obj["weight_chain"] == "socket_main":
            obj["held_prop"] = card["sockets"][0]["name"]
    build_enhanced_face(card, records, arm, segments)
    zs = [v.co.z for obj in records if not obj.get("held_prop") for v in obj.data.vertices]
    scale = card["willowHeightMetres"] * card["heightRelativeToWillow"] / (max(zs) - min(zs))
    arm.scale = (scale,) * 3
    arm.location.z = -min(zs) * scale
    arm["height_relative_to_willow"] = card["heightRelativeToWillow"]
    bpy.context.view_layer.update()
    return arm, records


def verify(card, arm, objects):
    tris = 0
    keys = set()
    for obj in objects:
        obj.data.calc_loop_triangles()
        tris += len(obj.data.loop_triangles)
        assert obj.parent == arm and any(m.type == "ARMATURE" and m.object == arm for m in obj.modifiers)
        for v in obj.data.vertices:
            assert 1 <= len(v.groups) <= 4 and abs(sum(g.weight for g in v.groups) - 1) < 1e-4, obj.name
        if obj.data.shape_keys:
            basis = obj.data.shape_keys.key_blocks[0]
            for key in list(obj.data.shape_keys.key_blocks)[1:]:
                keys.add(key.name)
                assert max((a.co - b.co).length for a, b in zip(key.data, basis.data)) > 1e-5, key.name
    assert 10000 <= tris <= 34000, (card["slug"], tris)
    assert 22 <= len(arm.data.bones) <= 38, (card["slug"], len(arm.data.bones))
    required_bones = {
        "root", "hips", "spine1", "spine2", "chest", "neck", "head",
        "upperarm_L", "forearm_L", "hand_L", "upperarm_R", "forearm_R", "hand_R",
        "thigh_L", "shin_L", "foot_L", "toe_L", "thigh_R", "shin_R", "foot_R", "toe_R", "sec_tail_0",
    }
    bone_names = {b.name for b in arm.data.bones}
    assert required_bones.issubset(bone_names), (card["slug"], required_bones - bone_names)
    required_keys = {
        "Blink", "Blink_L", "Blink_R", "Squint_L", "Squint_R", "GazeX", "GazeY", "EyeSize",
        "BrowRaise_L", "BrowRaise_R", "BrowTilt_L", "BrowTilt_R", "JawOpen",
        "Smile", "Frown", "Surprise", "Concern", "Anger", "Curiosity",
        "Corner_L", "Corner_R", "Width",
        "AA", "EE", "IH", "OH", "OU", "FV", "MBP", "L", "TH", "CH", "Tongue",
    }
    if card["slug"] not in NO_TEETH_SLUGS:
        required_keys.add("Teeth")
    required_keys |= contract_morphs(card["slug"])
    assert required_keys.issubset(keys), (card["slug"], required_keys - keys)
    for socket in card["sockets"]:
        bone = arm.data.bones["socket_" + socket["name"]]
        assert bone.parent.name == socket["bone"]
        assert (bone.head_local - Vector(socket["position"])).length < 1e-5
    assert not arm.animation_data
    print("SUPPORT VERIFIED", card["slug"], tris, len(arm.data.bones), len(keys), flush=True)
    return tris


def save_rig(card,folder):
    folder.mkdir(exist_ok=True,parents=True)
    arm,objects=build(card)
    verify(card,arm,objects)
    select([arm])
    arm.show_in_front=True
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/"rig.blend"),check_existing=False)


def bake_saved(card, folder):
    """Rebuild enhanced rig + bake 2048x2048 PBR+Toon atlases onto clean skinned topology."""
    save_rig(card, folder)
    arm, objects = verify_saved(card, folder)
    maps = bake_town(card["slug"], objects, folder / "maps", size=2048)
    return arm, objects, maps


def verify_saved(card,folder):
    bpy.ops.wm.open_mainfile(filepath=str(folder/"rig.blend"))
    arm=bpy.data.objects[card["slug"]+"_rig"]
    objects=[o for o in arm.children if o.type=="MESH"]
    verify(card,arm,objects)
    deps=bpy.context.evaluated_depsgraph_get()
    def points(obj):
        mesh=obj.evaluated_get(deps)
        return [mesh.matrix_world @ v.co for v in mesh.data.vertices]
    zs=[p.z for o in objects if not o.get("held_prop") for p in points(o)]
    assert abs(min(zs))<.0001
    assert abs(max(zs)-card["willowHeightMetres"]*card["heightRelativeToWillow"])<.0001
    for s in card["sockets"]:
        wrist=arm.pose.bones[s["bone"]]
        joint=arm.pose.bones["socket_"+s["name"]]
        start=arm.matrix_world @ joint.head
        held=[o for o in objects if o.get("held_prop")==s["name"]]
        before=[points(o) for o in held]
        rest=wrist.location.copy()
        wrist.location.x+=.045
        bpy.context.view_layer.update()
        delta=arm.matrix_world @ joint.head-start
        assert delta.length>.04*arm.scale.x, (card["slug"], delta.length, arm.scale.x)
        for o,old in zip(held,before):
            assert max((q-p-delta).length for p,q in zip(old,points(o)))<.0001
        wrist.location=rest
        bpy.context.view_layer.update()
    return arm,objects

