"""Four original, reusable hero assets needed by the dusk/night material gate."""
import sys
from pathlib import Path
from math import sin,cos,pi
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mosshollow_chars as art
from mosshollow_bake import bake,select
from mosshollow_export import embed_mask
from mosshollow_rig import prepare

def ring(name,z,radius,thick,color,shift=0):
    points=[(radius*cos(i*pi/20)+shift,radius*sin(i*pi/20),z) for i in range(41)]
    return art.stroke(name,points,thick,color,8,1)

def lantern():
    art.lathe("Folded paper lantern shade",[(.14,.16,.16,0,0),(.22,.205,.205,0,0),
        (.34,.231,.231,0,0),(.46,.225,.225,0,0),(.58,.196,.196,0,0),(.66,.14,.14,0,0)],1,16)
    for i in range(8):
        a=i*pi/4
        knots=[(r*cos(a),r*sin(a),z) for z,r in [(.13,.16),(.28,.225),(.42,.232),(.57,.202),(.67,.14)]]
        art.stroke("Steam bent wood rib",knots,[.012,.009,.009,.009,.012],0,8)
    for j in range(4):
        ring("Paper binding",.24+.103*j,[.212,.232,.23,.21][j],.004,2)
    for z,r in [(.09,.183),(.14,.171),(.655,.151),(.694,.179)]:
        ring("Brass rolled rim",z,r,.019,2)
    art.lathe("Brass foot",[(.01,.13,.13,0,0),(.02,.155,.155,0,0),(.078,.173,.173,0,0),(.105,.165,.165,0,0)],0)
    art.lathe("Brass rain cap",[(.665,.16,.16,0,0),(.698,.18,.18,0,0),(.71,.165,.165,0,0),(.76,.085,.085,0,0),(.78,.045,.045,0,0)],2)
    art.stroke("Brass hanging loop",[(-.07,0,.75),(-.082,0,.828),(-.06,0,.899),(0,0,.928),(.06,0,.899),(.082,0,.828),(.07,0,.75)],.014,0)
    for i in range(8):
        a=i*pi/4
        art.oval("Foot rivet",(.167*cos(a),.167*sin(a),.07),(.012,.012,.012),2,detail=12)

def teapot():
    art.lathe("Stoneware belly",[(.028,.13,.13,0,0),(.043,.17,.17,0,0),(.09,.221,.212,0,0),
          (.19,.248,.234,0,0),(.275,.236,.223,0,0),(.355,.181,.176,0,0),(.374,.145,.142,0,0)],0,48)
    ring("Foot glaze",.037,.146,.012,1)
    art.lathe("Stoneware lid",[(.37,.14,.14,0,0),(.384,.161,.161,0,0),(.402,.149,.149,0,0),(.439,.046,.046,0,0)],1,40)
    art.oval("Lid knob",(0,0,.454),(.047,.047,.029),2)
    art.stroke("Sweeping spout",[(.182,0,.16),(.25,0,.195),(.302,0,.25),(.332,0,.319),(.376,0,.343)],[.078,.068,.054,.043,.046],0,20,4)
    art.oval("Spout opening",(.394,-.001,.36),(.036,.035,.015),3,-.63)
    art.stroke("Bent wood handle",[(-.166,0,.32),(-.257,0,.382),(-.343,0,.344),(-.368,0,.238),(-.32,0,.143),(-.21,0,.133)],.026,2,12,5)
    for i in range(5):
        z=.198+i*.023
        art.oval("Cord handle wrap",(-.36,0,z),(.033,.034,.009),1,.12)
    for i in range(20):
        a=i*2*pi/20
        art.oval("Slip glaze petal",(.241*cos(a),.227*sin(a),.22+.017*sin(a*5)),(.011,.011,.026),1,.25)

def barrel():
    for i in range(16):
        a=2*pi*i/16
        zs=[(.045,.280),(.10,.297),(.29,.324),(.49,.324),(.68,.295),(.72+.006*sin(7*a),.285)]
        verts=[]
        for z,r in zs:
            for rad,angle in [(r-.031,a-.19),(r,a-.19),(r,a+.19),(r-.031,a+.19)]:
                verts.append((rad*cos(angle),rad*sin(angle),z))
        faces=[(k*4+j,k*4+(j+1)%4,(k+1)*4+(j+1)%4,(k+1)*4+j) for k in range(5) for j in range(4)]
        stave=art.mesh("Barrel oak stave",verts,faces+[(3,2,1,0),(20,21,22,23)],i%2)
        bevel=stave.modifiers.new("Stave bevel","BEVEL")
        bevel.width=.008
        bevel.segments=3
    for z,r in [(.107,.30),(.142,.305),(.607,.308),(.643,.304)]:
        ring("Rope hoop",z,r,.016,2)
    art.lathe("Barrel wood counter",[(.70,.27,.27,0,0),(.723,.277,.277,0,0),(.734,.267,.267,0,0)],1,48)
    for x in [-.15,-.05,.05,.15]:
        y=(.261**2-x*x)**.5
        art.stroke("Board join",[(x,-y,.735),(x+.001,0,.735),(x,y,.735)],.002,3,6)
    # A glazed noodle bowl and two resting chopsticks identify the stall at thumbnail size.
    art.lathe("Glazed serving bowl",[(.736,.063,.063,0,0),(.752,.085,.085,0,0),(.818,.143,.143,0,0),
       (.849,.155,.155,0,0),(.856,.15,.15,0,0),(.845,.142,.142,0,0),(.784,.069,.069,0,0)],4,40)
    for i in range(3):
        ring("Noodle curl",.814+i*.006,.078-i*.015,.008,2)
    for shift in [-.015,.015]:
        art.stroke("Wood chopstick",[(-.17,shift,.859),(.163,shift+.058,.876)],[.005,.009],1,9)

def oil_can():
    # Same oiler Willow carries, built standalone.
    art.oil_can(0,0,0)
    art.oval("Brass filler cap",(0,0,.143),(.019,.019,.007),3,detail=20)
    ring("Reservoir seam",.07,.079,.004,3)
    for i in range(8):
        a=i*pi/4
        art.oval("Brass seam rivet",(.079*cos(a),.079*sin(a),.03),(.004,.004,.004),3,detail=12)

def build(name,draw,hues):
    bpy.ops.wm.read_factory_settings(use_empty=False)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    art.PALETTES[name]=hues
    art.colors=art.palette(name)
    if name=="Lantern":
        bulb=art.colors[1].node_tree.nodes.get("Principled BSDF")
        bulb.inputs["Emission Strength"].default_value=1.7
    draw()
    objects=list(bpy.context.scene.objects)
    prepare(objects)
    vs=[v.co for o in objects for v in o.data.vertices]
    offset=Vector(((min(v.x for v in vs)+max(v.x for v in vs))*.5,
                   (min(v.y for v in vs)+max(v.y for v in vs))*.5,min(v.z for v in vs)))
    for o in objects:
        for v in o.data.vertices: v.co-=offset
        o.data.update()
    texdir=art.PROJECT/"public/mosshollow/textures"/name
    bake(name,objects,texdir)
    select(objects)
    out=art.PROJECT/"public/mosshollow/props"
    out.mkdir(exist_ok=True)
    tmp=out/(name+".building.glb")
    bpy.ops.export_scene.gltf(filepath=str(tmp),export_format="GLB",use_selection=True,export_attributes=True,export_animations=False)
    embed_mask(tmp,texdir/(name+"_mask.png"))
    tmp.replace(out/(name+".glb"))

if __name__=="__main__":
    wanted=set(sys.argv[sys.argv.index("--")+1:]) if "--" in sys.argv else set()
    for name,draw,hues in [("Lantern",lantern,["684D40","FFD080","B78348","302431"]),
                           ("OilCan",oil_can,art.PALETTES["Willow"]),
                           ("Teapot",teapot,["487D75","E2CB9A","99623F","332834"]),
                           ("Barrel",barrel,["905A39","BB8050","D1A76C","624536","57948A"])]:
        if not wanted or name in wanted:
            build(name,draw,hues)

