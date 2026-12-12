"""Data-driven field guide forms. Measurements are fractions of the card's height.
Additional species parts and props are ellipsoids or tapered cones in rest space,
with an explicit pivot bone, tint slot, and optional far-LOD detail flag.
"""
import math
import bpy
from mathutils import Vector
import mosshollow_chars as shapes
from mosshollow_bake import bake, select
from mosshollow_rig import prepare, morph, VISEMES

BUDGET = {"CROWD": (3000, 6000), "SUPPORT": (10000, 16000), "HERO": (18000, 25000)}

def build(card, folder):
    tier, name = card["tier"], card["slug"]
    p = card["proportions"]
    height, body, head, leg = (p[k] for k in ("height","bodyWidth","headWidth","legHeight"))
    shapes.PALETTES[name] = [card["coat"], card["cream"], card["accent"], card["trim"], "312632"]
    colors = shapes.palette(name)
    records = []
    recipes = []
    def part(name, bone, center, radius, color, detail=False, shape="oval", tilt=0, rotation=None):
        recipes.append((name,bone,center,radius,color,detail,shape,tilt,rotation))

    def mesh_part(name,bone,center,radius,color,detail,shape,tilt,rotation,segments):
        if shape == "oval":
            bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=segments//2, location=center)
        elif shape == "cone":
            bpy.ops.mesh.primitive_cone_add(vertices=segments, radius1=1, radius2=0, depth=2, location=center)
        else:
            raise ValueError("Unknown part shape " + shape)
        obj = bpy.context.object
        obj.name = name
        obj.scale = radius
        obj.rotation_euler = rotation or (0,tilt,0)
        obj.data.materials.append(colors[color])
        for face in obj.data.polygons:
            face.use_smooth = True
        obj["farDetail"] = detail
        records.append((obj, bone, Vector(center), name))
    part("Tunic","chest",(0,.01,(leg+.65)/2),(body/2,.167,(.68-leg)/2),2)
    part("Linen collar","chest",(0,-.01,.635),(body*.46,.154,.063),1)
    part("Head","head",(0,-.012,.775),(head/2,.178,.171),0)
    part("Muzzle","head",(0,-.149,.735),(head*.32,.093,.074),1)
    part("Nose","head",(0,-.234,.758),(.055,.027,.035),4)
    joints = {"root":(None,(0,0,0),(0,.07,0)), "hips":("root",(0,0,leg),(0,0,.435)),
              "chest":("hips",(0,0,.435),(0,0,.64)), "head":("chest",(0,0,.64),(0,0,.95))}
    rich = tier != "CROWD"
    if rich:
        joints["spine1"] = ("hips",(0,0,.36),(0,0,.435))
        joints["chest"] = ("spine1",(0,0,.435),(0,0,.61))
        joints["neck"] = ("chest",(0,0,.61),(0,0,.65))
        joints["head"] = ("neck",(0,0,.65),(0,0,.95))
        part("Mouth aperture","head",(0,-.232,.71),(.055,.009,.008),4)
    for sign,side in [(1,"L"),(-1,"R")]:
        x = sign*body*.5
        def joint(label,parent,start,end):
            joints[label+"_"+side] = (parent,start,end)
        arm, hand = "upperarm_"+side, "hand_"+side
        thigh, foot = "thigh_"+side, "foot_"+side
        joint("upperarm","chest",(x,0,.59),(x*1.13,-.01,.45))
        joint("thigh","hips",(x*.58,0,leg+.03),(x*.58,-.012,.12))
        if rich:
            joint("forearm",arm,(x*1.13,-.01,.45),(x*1.21,-.04,.35))
            joint("hand","forearm_"+side,(x*1.21,-.04,.35),(x*1.21,-.05,.30))
            joint("shin",thigh,(x*.58,-.012,.12),(x*.58,0,.055))
            joint("foot","shin_"+side,(x*.58,0,.055),(x*.58,-.11,.047))
        else:
            joint("foot",thigh,(x*.58,0,.09),(x*.58,-.11,.047))
        part("Sleeve",arm,(x,0,.52),(.074,.079,.112),2,tilt=sign*.21)
        if rich:
            part("Forearm","forearm_"+side,(x*1.16,-.025,.402),(.055,.06,.075),0)
        part("Paw",hand if rich else arm,(x*1.17,-.03,.39),(.057,.056,.082),0)
        part("Leg",thigh,(x*.56,.012,leg*.65),(.078,.071,leg*.58),0)
        part("Boot",foot,(x*.58,-.041,.068),(.086,.121,.068),3)
        part("Eye_"+side,"head",(sign*head*.23,-.16,.802),(.03,.023,.042),4)
        part("Glint_"+side,"head",(sign*head*.23-.007,-.18,.816),(.009,.008,.011),1,True)
        if rich:
            part("Brow_"+side,"head",(sign*head*.23,-.157,.856),(.04,.014,.009),4)
    for extra in card["speciesParts"] + card["prop"]:
        part(**extra)
    if tier=="HERO":
        for side in ("L","R"):
            for label,parent in (("toe","foot_"+side),("finger","hand_"+side),("clavicle","chest"),("ear","head")):
                at = Vector(joints[parent][2])
                joints[label+"_"+side] = (parent,at,at+Vector((.03 if side=="L" else -.03,-.025,.01)))
            n = "upperarm_"+side
            joints[n] = ("clavicle_"+side,*joints[n][1:])
    low, high = BUDGET[tier]
    spheres = sum(recipe[6]=="oval" for recipe in recipes)
    cones = len(recipes) - spheres
    choices = [n for n in range(8,66,2)
               if low <= spheres*n*(n-2) + cones*(2*n-2) <= high]
    if not choices:
        raise ValueError("Part count cannot meet the tier triangle budget")
    for recipe in recipes:
        mesh_part(*recipe,choices[-1])
    objects = [r[0] for r in records]
    prepare(objects)
    maps = bake(name, objects, folder)
    if tier=="CROWD":
        for img in maps.values():
            img.scale(512,512)
            img.save()
    arm_data = bpy.data.armatures.new(name+" bones")
    arm = bpy.data.objects.new(name+"_rig",arm_data)
    bpy.context.collection.objects.link(arm)
    select([arm])
    bpy.ops.object.mode_set(mode="EDIT")
    for n,(_,a,b) in joints.items():
        bone=arm_data.edit_bones.new(n)
        bone.head, bone.tail = a,b
    for n,(parent,_,_) in joints.items():
        if parent:
            arm_data.edit_bones[n].parent = arm_data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    for obj,bone,center,label in records:
        if bone not in joints:
            raise ValueError("Unknown attachment bone "+bone)
        obj.vertex_groups.new(name=bone).add(range(len(obj.data.vertices)),1,"REPLACE")
        obj.parent=arm
        obj.modifiers.new("Town skin","ARMATURE").object=arm
        if label.startswith(("Eye_", "Glint_")):
            morph(obj,"Blink",lambda v:(v.x,v.y,.802+(v.z-.802)*.06))
        if rich:
            face(obj,label,center,tier)
    arm.scale=(height,)*3
    if tier=="CROWD":
        clips(arm)
    return arm,objects,maps

def face(obj,label,c,tier):
    if label=="Mouth aperture":
        for key,(width,aperture,push) in VISEMES.items():
            if tier=="HERO" or key in ("AA","EE","OH","MBP","FV"):
                morph(obj,key,lambda v:(c.x+(v.x-c.x)*width,v.y-.055*push,c.z+(v.z-c.z)*aperture/.10-.018*aperture))
        for key,w,h,curve in [("Smile",1.2,.8,.016),("Frown",.85,.7,-.012),("Surprise",.65,2.4,0)]:
            morph(obj,key,lambda v:(c.x+(v.x-c.x)*w,v.y,c.z+(v.z-c.z)*h+curve*((v.x-c.x)/.055)**2))
    if label.startswith("Brow_"):
        for key,dy,tilt in [("Concern",.006,-.23),("Anger",-.009,.30),("Curiosity",.016,.12)]:
            morph(obj,key,lambda v:(v.x,v.y,v.z+dy+(v.x-c.x)*tilt*(1 if c.x>0 else -1)))
    if tier=="HERO" and label.startswith(("Brow_","Eye_","Glint_")):
        side=label.split("_")[-1]
        controls = ([("Raise",0,.026,1),("Lower",0,-.022,1),("TiltIn",0,0,1),("TiltOut",0,0,1)]
                    if label.startswith("Brow") else
                    [("Left",-.016,0,1),("Right",.016,0,1),("Up",0,.013,1),("Down",0,-.013,1),
                     ("Wide",0,0,1.24),("Squint",0,0,.54)])
        for key,dx,dz,sz in controls:
            shear={"TiltIn":.35,"TiltOut":-.35}.get(key,0)*(1 if c.x>0 else -1)
            morph(obj,key+"_"+side,lambda v:(v.x+dx,v.y,.802+(v.z-.802)*sz+dz+shear*(v.x-c.x)))

def clips(arm):
    scene = bpy.context.scene
    scene.render.fps=24
    arm.animation_data_create()
    for clip in ("Idle","Walk"):
        action=bpy.data.actions.new(clip)
        arm.animation_data.action=action
        for frame in range(1,26,3):
            phase=2*math.pi*(frame-1)/24
            for name in ("head","upperarm_L","upperarm_R","thigh_L","thigh_R","foot_L","foot_R"):
                bone=arm.pose.bones[name]
                amplitude={"head":.04,"upperarm":.52,"thigh":.58,"foot":-.24}[name.split("_")[0]]
                if clip=="Idle": amplitude*=.11
                bone.rotation_mode="XYZ"
                bone.rotation_euler.x=amplitude*math.sin(phase+math.pi*(name.endswith("R") ^ name.startswith("upperarm")))
                bone.keyframe_insert(data_path="rotation_euler",frame=frame)
        arm.animation_data.action=None
        track=arm.animation_data.nla_tracks.new()
        track.name=clip
        track.strips.new(clip,1,action)
    scene.frame_set(1)

