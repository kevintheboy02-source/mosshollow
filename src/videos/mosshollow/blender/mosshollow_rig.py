"""Mosshollow bind skeletons. Coordinates match the approved Blender mesh builders."""
import math
import bpy
from mathutils import Vector, Matrix
from mosshollow_bake import select

# Joint centres follow each sculpt's arms (left, right) and feet in its approval pose.
BODY={
 "Willow":(.49,1.17,1.365,1.87,.155,
    [[(.18,-.012,1.15),(.268,-.09,.987),(.302,-.225,1.006)],
     [(-.175,0,1.165),(-.258,-.05,1.035),(-.29,-.11,.854)]]),
 "Elder_Bramble":(.41,.75,.915,1.43,.22,
    [[(.37,-.12,.748),(.446,-.201,.67),(.524,-.28,.767)],
     [(-.371,-.125,.718),(-.427,-.216,.608),(-.348,-.312,.577)]]),
 "Tansy":(.38,.74,.864,1.28,.16,
    [[(.198,.004,.74),(.265,-.007,.595),(.324,-.159,.637)],
     [(-.198,.004,.74),(-.265,-.007,.595),(-.264,-.105,.522)]])}
SPINE=["hips","spine1","spine2","chest"]
MOUTHS={"Willow":(-.016,-.355,1.446,.073),"Elder_Bramble":(0,-.545,.941,.079),
        "Tansy":(0,-.271,.949,.044)}
# Width, aperture and forward rounding for independently blendable phonetic poses.
VISEMES={"AA":(.92,.49,0),"EE":(1.24,.18,0),"IH":(.98,.25,0),"OH":(.61,.50,.12),
         "OU":(.42,.28,.19),"FV":(.85,.13,.1),"MBP":(.85,.035,.09),
         "L":(.89,.35,.04),"TH":(1.04,.22,.07),"CH":(.69,.24,.14)}

def make_mouth(name,oval):
    if name in MOUTHS:
        x,y,z,w=MOUTHS[name]
        oval("Mouth aperture",(x,y,z),(w,.009,w*.038),4,detail=24)
        # Teeth and tongue start recessed just behind the closed mouth.
        oval("Front teeth",(x,y+.012,z),(w*.53,.002,w*.015),1,detail=16)
        oval("Tongue",(x,y+.014,z),(w*.42,.002,w*.014),3,detail=16)

def build_skeleton(name):
    data=bpy.data.armatures.new(name+" bones")
    arm=bpy.data.objects.new(name+"_rig",data)
    bpy.context.collection.objects.link(arm)
    select([arm])
    bpy.ops.object.mode_set(mode="EDIT")
    segments={}
    def chain(names,points,parent):
        for label,start,end in zip(names,points,points[1:]):
            b=data.edit_bones.new(label)
            b.head=Vector(start)
            b.tail=Vector(end)
            if parent: b.parent=data.edit_bones[parent]
            segments[label]=(b.head.copy(),b.tail.copy())
            parent=label
    chain(["root"],[(0,0,0),(0,.07,0)],None)
    ik=[]
    if name=="Pip":
        chain(["thorax","head"],[(0,0,.23),(0,-.03,.386),(0,-.05,.52)],"root")
        for side,sign in [("L",1),("R",-1)]:
            for label,z,end in [("Forewing",.37,.66),("Hindwing",.30,.20)]:
                chain([label+"_"+side],[(sign*.07,.04,z),(sign*.45,.15,end)],"thorax")
            chain(["sec_antenna_"+side+"_0","sec_antenna_"+side+"_1"],
                  [(sign*.052,-.038,.518),(sign*.12,-.034,.646),(sign*.205,-.021,.701)],"head")
    else:
        hip,shoulder,neck,top,leg_x,arms=BODY[name]
        trunk=[(0,0,hip+(shoulder-hip)*t) for t in (0,.30,.62,.82,1)]
        chain(SPINE+["neck","head"],trunk+[(0,-.032,neck),(0,-.04,top)],"root")
        for (side,sign),arm_pts in zip([("L",1),("R",-1)],arms):
            wrist=Vector(arm_pts[-1])
            chain([s+"_"+side for s in ["upperarm","forearm","hand"]],arm_pts+[wrist+Vector((0,-.042,-.032))],"chest")
            foot=(sign*leg_x,.012,.115)
            chain([s+"_"+side for s in ["thigh","shin","foot","toe"]],
                  [(sign*leg_x,.055,hip),(sign*leg_x,-.045,.24),foot,
                   (sign*leg_x,-.14,.07),(sign*leg_x,-.245,.059)],"hips")
            for end,eff,pt in [("forearm","hand",wrist),("shin","foot",Vector(foot))]:
                target="ik_"+eff+"_"+side
                chain([target],[pt,pt+Vector((0,-.05,0))],"root")
                data.edit_bones[target].use_deform=False
                ik.append((end+"_"+side,target))
        secondary={
          "Willow":[("scarf","neck",[(-.17,.03,1.335),(-.29,.15,1.22),(-.31,.20,1.06),(-.30,.21,.90)]),
                    ("tail","hips",[(0,.15,.48),(-.13,.46,.27),(-.40,.64,.13),(-.72,.56,.28)])],
          "Elder_Bramble":[("shawl","chest",[(0,-.24,.92),(0,-.34,.75),(0,-.40,.55)])],
          "Tansy":[("cape","chest",[(0,.08,.84),(0,.18,.64),(0,.24,.42)]),
                   ("tail","hips",[(0,.20,.34),(0,.38,.36)]),
                   ("ear_R","head",[(-.12,-.006,1.208),(-.178,.022,1.478),(-.229,.035,1.687)]),
                   ("ear_L","head",[(.119,.012,1.207),(.228,.032,1.412),(.413,-.021,1.205)])]}[name]
        for label,parent,pts in secondary:
            chain([f"sec_{label}_{i}" for i in range(len(pts)-1)],pts,parent)
    bpy.ops.object.mode_set(mode="OBJECT")
    for end,target in ik:
        c=arm.pose.bones[end].constraints.new("IK")
        c.name="Reach "+target
        c.target=arm
        c.subtarget=target
        c.chain_count=2
        c.use_stretch=False
    return arm,segments,ik

def assignment(name,label,side):
    s="_"+side
    if name=="Pip":
        if label.startswith(("Forewing","Hindwing")): return [label]
        if label=="Lantern seed marking": return ["Forewing"+s]
        if label in ("Feathery feeler","Feeler barb"): return ["sec_antenna"+s+"_0","sec_antenna"+s+"_1"]
        if label in ("Moth eye","Glint","Head"): return ["head"]
        return ["thorax"]
    if label in ("Root walking stick","Root spur","Brass oil can","Curved pouring spout","Carry handle",
                 "Leaf paddle blade","Paddle grip","Blade rib","Paddle shaft"): return ["hand_L"]
    if label in ("Can-carrying forepaw","Resting forepaw","Left arm","Stick arm","Foreleg"):
        return ["upperarm"+s,"forearm"+s]
    if label in ("Mitten paw","Paw","Stick paw","Resting paw"): return ["hand"+s]
    if label in ("Webbed foot","Long rabbit foot","Slipper foot"): return ["foot"+s,"toe"+s]
    if label=="Toe": return ["toe"+s]
    if label in ("Haunch","Hopping haunch"): return ["thigh"+s,"shin"+s]
    if label in ("Tapered swimming tail","Powder puff tail"):
        return ["sec_tail_0"] if name=="Tansy" else ["sec_tail_"+str(i) for i in range(3)]
    if label in ("Woven scarf end","Scarf fringe"): return ["sec_scarf_"+str(i) for i in range(3)]
    if label in ("Scarf knot","Scarf wrap","Folded storm collar"): return ["neck"]
    if label in ("Woven shoulder shawl","Shawl clasp","Shawl fringe","Herringbone stitch"):
        return ["sec_shawl_0","sec_shawl_1"]
    if label in ("Upright listening ear","Folded listening ear"): return ["sec_ear"+s+"_0","sec_ear"+s+"_1"]
    if label in ("Waxed ferry cape","Hood folded on back","Pocket welt","Folded letter","Envelope fold","Wax seal","Letter pocket","Cape front binding","Wood toggle"):
        return ["sec_cape_0","sec_cape_1"]
    if label in ("Long otter coat","Pale chest","Round coat","Cottontail body","Crossbody strap"): return SPINE
    if label in ("Satchel","Mended patch","Patch stitch","Folded flap"): return ["hips"]
    return ["head"]

def weight(obj,chain,segments):
    groups=[obj.vertex_groups.new(name=n) for n in chain]
    if len(chain)==1:
        groups[0].add(list(range(len(obj.data.vertices))),1,"REPLACE")
        return
    # Project to cumulative length along the rest chain, as in Pebble weight_chain.
    starts=[0.]
    vectors=[]
    for n in chain:
        a,b=segments[n]
        delta=b-a
        vectors.append((a,delta,delta.length))
        starts.append(starts[-1]+delta.length)
    centers=[(a+b)/2 for a,b in zip(starts,starts[1:])]
    for v in obj.data.vertices:
        candidates=[]
        for i,(a,d,length) in enumerate(vectors):
            u=max(0,min(1,(v.co-a).dot(d)/d.length_squared))
            candidates.append(((a+d*u-v.co).length_squared,starts[i]+u*length))
        t=min(candidates)[1]
        i=next((k for k,c in enumerate(centers) if c>=t),len(centers)-1)
        if i==0 or t>=centers[-1]:
            groups[i].add([v.index],1,"REPLACE")
        else:
            u=(t-centers[i-1])/(centers[i]-centers[i-1])
            u=u*u*(3-2*u)
            groups[i-1].add([v.index],1-u,"REPLACE")
            groups[i].add([v.index],u,"REPLACE")

def morph(obj,name,transform):
    if not obj.data.shape_keys: obj.shape_key_add(name="Basis")
    shape=obj.shape_key_add(name=name,from_mix=False)
    for v,p in zip(obj.data.vertices,shape.data):
        p.co=transform(v.co)
    shape.value=0
    return shape

def facial_keys(actor,obj,label,center,side):
    x,y,z=center
    if actor=="Pip":
        if label=="Lantern spark":
            morph(obj,"GlowPulse",lambda p:center+(p-center)*1.25)
        return
    if label in ("Eye","Eye glint"):
        # A common pivot closes the catchlight with the eye.
        eye_z={"Willow":1.625,"Elder_Bramble":1.12,"Tansy":1.065}[actor]
        morph(obj,"Blink_"+side,lambda p:(p.x,p.y,eye_z+(p.z-eye_z)*.07))
        for axis,delta in [("GazeX",(.025,0,0)),("GazeY",(0,0,.017))]:
            morph(obj,axis,lambda p:p+Vector(delta)).slider_min=-1
        morph(obj,"EyeSize",lambda p:(x+(p.x-x)*1.24,p.y,eye_z+(p.z-eye_z)*1.22)).slider_min=-1
    if label in ("Silvered brow","Brow"):
        morph(obj,"BrowRaise_"+side,lambda p:(p.x,p.y,p.z+.035)).slider_min=-1
        morph(obj,"BrowTilt_"+side,lambda p:(p.x,p.y,p.z+(p.x-x)*(.45 if side=="L" else -.45))).slider_min=-1
    if label=="Mouth aperture":
        _,_,_,w=MOUTHS[actor]
        for key,(width,height,push) in dict(VISEMES,JawOpen=(1,.45,0),Smile=(1.18,.06,0)).items():
            def reshape(p):
                dx=p.x-x
                dz=p.z-z
                return (x+dx*width,p.y-push*w,z+dz*height/.038-w*(height-.038)*.52+
                        (dx/w)**2*w*.20*(key=="Smile"))
            morph(obj,key,reshape)
        for s,sign in [("L",1),("R",-1)]:
            morph(obj,"Corner_"+s,lambda p:(p.x,p.y,p.z+max(0,(p.x-x)/w*sign)**1.4*w*.32)).slider_min=-1
        morph(obj,"Width",lambda p:(x+(p.x-x)*1.25,p.y,p.z)).slider_min=-1
    if label in ("Front teeth","Tongue"):
        w=MOUTHS[actor][3]
        def reveal(p):
            return (p.x,p.y-.025,z+(p.z-z)*8-w*(.06 if label=="Front teeth" else .25))
        morph(obj,"Teeth" if label=="Front teeth" else "Tongue",reveal)
    if label in ("Cream muzzle","Whisker pad","Tapered muzzle"):
        morph(obj,"CheekPuff",lambda p:center+(p-center)*1.12)
    if label in ("Chin","Lower lip"):
        morph(obj,"JawOpen",lambda p:(p.x,p.y,p.z-.035))

def prepare(objects):
    for o in objects:
        select([o])
        for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
        o.data.transform(o.matrix_world)
        o.matrix_world=Matrix.Identity(4)
        o.data.update()
        attr=o.data.attributes.new("_SMOOTHNORMAL","FLOAT_VECTOR","POINT")
        for i,v in enumerate(o.data.vertices):
            n=v.normal
            attr.data[i].vector=(n.x,n.z,-n.y)

def attach(actor,objects,scale):
    arm,segments,ik=build_skeleton(actor)
    for o in objects:
        label=o.name.split(".")[0]
        mid=sum((v.co for v in o.data.vertices),Vector())/len(o.data.vertices)
        side="L" if mid.x>=0 else "R"
        weight(o,assignment(actor,label,side),segments)
        facial_keys(actor,o,label,mid,side)
        o.parent=arm
        mod=o.modifiers.new("Cast skin","ARMATURE")
        mod.object=arm
    low=min(v.co.z for o in objects for v in o.data.vertices)
    arm.scale=(scale,)*3
    arm.location.z=-low*scale
    bpy.context.view_layer.update()
    for lower,target in ik:
        control=arm.pose.bones[target]
        bone=arm.pose.bones[lower]
        original=bone.tail.copy()
        # Move slightly inward to keep the target reachable for every limb.
        delta=(bone.parent.head-original)*.12
        control.location=control.bone.matrix_local.to_3x3().inverted()@delta
        bpy.context.view_layer.update()
        assert (bone.tail-control.head).length<.002 and (bone.tail-original).length>.007,(actor,target)
        control.location.zero()
        control.location=(0,0,0)
        bpy.context.view_layer.update()
    return arm

