"""Nana Clover, authored in metres, Z up and -Y forward."""
import math
import bpy
from mathutils import Vector
import mosshollow_chars as shapes
from mosshollow_chars import oval, stroke, lathe, block, eye
from mosshollow_town_feet import digging_claw
from mosshollow_town_feet_v3 import build_feet

SPEC = {
    "slug":"nana_clover", "tier":"SUPPORT", "template":"authored",
    "title":"Nana Clover", "subtitle":"Badger · baker", "silLabel":"Nana Clover · 60°",
    "palette":["A87543","F0E3D2","BF617C","3E3A44","302431","C58B63"],
    "heightRelativeToWillow":.95, "willowHeightMetres":1.865825,
    "spine":[.348,.60,.90,1.175,1.745], "eyeZ":1.496,
    "arm":[(.254,-.025,1.055),(.358,-.075,.92),(.38,-.258,.909)],
    "arm_R":[(-.247,-.025,1.055),(-.35,-.065,.882),(-.33,-.177,.728)],
    "leg":[(.162,.016,.348),(.17,-.025,.24),(.17,-.069,.102)],
    "tailTip":(.38,.457,.403), "mouth":(0,-.475,1.312,.049),
    "sockets":[{"name":"rolling_pin","bone":"hand_L","position":(.393,-.301,.918)},
               {"name":"bread_peel","bone":"hand_R","position":(-.33,-.177,.728)}],
}

def mark(obj, role, face=""):
    obj["weight_chain"]=role
    if face: obj["face_role"]=face
    return obj

def coat_head():
    # Warp the longitude columns before subdivision so the fleece and cheek
    # ribbons are continuous painted regions on the same uninterrupted head.
    head=mark(oval("Head",(0,-.064,1.457),(.393,.30,.294),0,detail=24),"head")
    head.data.materials.append(shapes.colors[5])
    head.data.materials.append(shapes.colors[3])
    for f in head.data.polygons:
        c=f.center
        angle=abs(math.atan2(c.x,-c.y))
        f.material_index=1 if angle<math.pi/4 else 2 if angle<math.pi/3 else 0
    for v in head.data.vertices:
        x,y,z=v.co
        a=math.atan2(x,-y)
        lat=math.asin(max(-1,min(1,z)))
        ring=math.cos(lat)
        # Narrow at the crown, sweep towards the ears, then taper under the jaw.
        border=1.25+.42*math.sin(1.55*lat)
        stripe=.065+.24*math.exp(-((lat+.25)/.79)**2)
        t=abs(a)
        if t<math.pi/4: target=t*border/(math.pi/4)
        elif t<math.pi/3: target=border+(t-math.pi/4)*stripe/(math.pi/12)
        else: target=border+stripe+(t-math.pi/3)*(math.pi-border-stripe)/(2*math.pi/3)
        target=math.copysign(target,a)
        # Sweep the stripe from the nose towards the ear, following the skull.
        y0=-math.cos(target)*ring
        pitch=-.78
        z1=y0*math.sin(pitch)+z*math.cos(pitch)
        v.co.x=math.sin(target)*ring*(.98+.045*z1)
        v.co.y=y0*math.cos(pitch)-z*math.sin(pitch)
        v.co.z=z1
    head.data.update()
    return head

PROFILE=[(.203,.115,.141,.049),(.316,.25,.222,.055),(.485,.318,.27,.050),
         (.675,.333,.275,.042),(.823,.30,.246,.026),(.972,.268,.22,.008),
         (1.091,.265,.199,-.010),(1.236,.159,.153,-.028)]

def apron():
    # Sample the same spline as the body to drape the apron at a fixed clearance.
    radii=shapes.catmull([Vector((z,rx,ry)) for z,rx,ry,_ in PROFILE],3)
    centres=shapes.catmull([Vector((0,cy,0)) for _,_,_,cy in PROFILE],3)
    def cloth(u,t):
        half=.78+.51*t+.31*math.sin(math.pi*t)
        a=u*half
        z=1.075-.697*t-.028*u*u+.019*math.sin(a*2+.25)*t*t
        i=next(i for i in range(len(radii)-1) if radii[i+1].x>=z)
        mix=(z-radii[i].x)/(radii[i+1].x-radii[i].x)
        r=radii[i].lerp(radii[i+1],mix)
        cy=centres[i].lerp(centres[i+1],mix).y
        fold=.014+.009*t+.007*t*t*math.cos(5*a)
        return Vector(((r.y+fold)*math.sin(a),cy-(r.z+fold)*math.cos(a),z))
    us=[j/10 for j in range(-10,11)]
    ts=[0,.055,.18,.36,.50,.65,.78,.86,.88,.923,.94,1]
    verts=[cloth(u,t) for t in ts for u in us]
    w=len(us)
    faces=[(r*w+j,(r+1)*w+j,(r+1)*w+j+1,r*w+j+1) for r in range(len(ts)-1) for j in range(w-1)]
    fabric=mark(shapes.mesh("Rose canvas apron",verts,faces,2),"torso")
    fabric.data.materials.append(shapes.colors[1])
    for f in fabric.data.polygons: f.material_index=int(f.index//(w-1) in (7,9))
    mod=fabric.modifiers.new("Turned hem","SOLIDIFY")
    mod.thickness=.011
    for sign in (-1,1):
        at=cloth(sign*.81,.012)
        mark(stroke("Apron shoulder tape",[at,(sign*.173,-.121,1.18),(sign*.165,.026,1.208),
              (sign*.162,.154,1.06),(sign*.203,.226,.807)], [.016,.024,.024,.020,.016],2,8,3,(1,.55)),"torso")
    # The waist tie closes at the back, with two soft loops.
    mark(stroke("Apron waist tie",[(.272,-.109,.785),(.317,.046,.782),(.235,.211,.777),
          (.02,.297,.773),(-.219,.229,.778),(-.32,.045,.782),(-.272,-.109,.785)],
          [.015,.019,.021,.023,.021,.019,.015],2,8,3,(1,.68)),"torso")
    for sign in (-1,1):
        mark(stroke("Tied apron bow",[(.02,.297,.777),(.02+sign*.086,.307,.821),
              (.02+sign*.108,.295,.786),(.02,.3,.777),(.02+sign*.073,.303,.685)],
              [.013,.024,.019,.014,.016],2,8,3,(1,.52)),"torso")
    # Bevelled pocket follows the plane of the front panel.
    pocket=mark(block("Recipe pocket",(-.075,-.241,.678),(.154,.031,.111),2,.015),"torso")
    pocket.rotation_euler.z=-.19
    for j in range(4):
        x=-.137+j*.034
        y=-.262-(x+.075)*.19
        mark(stroke("Pocket blanket stitch",[(x,y,.714),(x+.009,y-.002,.706),(x+.015,y-.002,.716)],
                    [.0026,.003,.0026],1,5,2,caps=1),"torso")

def nana_clover():
    shapes.PALETTES["nana_clover"]=SPEC["palette"]
    shapes.colors=shapes.palette("nana_clover")
    mark(lathe("Baker coat",[(z,rx,ry,0,cy) for z,rx,ry,cy in PROFILE],0,28),"torso")
    mark(stroke("Badger brush tail",[(.06,.195,.472),(.125,.298,.456),(.215,.398,.401),
        (.328,.458,.376),(.418,.472,.400)],[.077,.106,.102,.071,.010],0,12,3,(1.12,.79)),"tail")
    for side,sign in (("L",1),("R",-1)):
        x=sign*.17
        mark(oval("Haunch",(x,-.01,.275),(.125,.155,.191),0,sign*.09),"leg_"+side)
        build_feet("nana_clover", mark, side, sign, x=sign*.17, y=-.015, z0=0.0, s=1.0)
    coat_head()
    for side,sign in (("L",1),("R",-1)):
        mark(oval("Low rounded ear",(sign*.303,-.02,1.651),(.072,.049,.076),0,sign*.35),"head")
        mark(oval("Ear lining",(sign*.306,-.06,1.658),(.044,.017,.046),5,sign*.35,14),"head")
        x=sign*.156
        # Match the original eye/glint proportions and retain labels for the facial rig.
        before=set(bpy.context.scene.objects)
        eye(x,-.324,1.496,1.0)
        for obj in set(bpy.context.scene.objects)-before:
            mark(obj,"head",("Glint_" if obj.name.startswith("Eye glint") else "Eye_")+side)
        lift=.009 if sign<0 else 0
        brow=stroke("Brow",[(sign*.109,-.313,1.568+lift),(sign*.155,-.299,1.588+lift),
                          (sign*.196,-.274,1.578-lift*.45)],[.008,.015,.005],4,8,3)
        mark(brow,"head","Brow_"+side)
    muzzle=mark(oval("Tapered muzzle",(0,-.302,1.386),(.191,.251,.121),5,detail=20),"head")
    for v in muzzle.data.vertices:
        # Narrow towards the nose and dip the profile to give a badger's long wedge.
        tip=max(0,-v.co.y)
        v.co.x*=1-.54*tip
        v.co.z-=.46*tip
    mark(oval("Velvet nose",(0,-.54,1.35),(.056,.035,.033),4,detail=12),"head")
    apron()
    for side,sign,elbow,wrist in [("L",1,(.358,-.075,.92),(.38,-.258,.909)),
                                  ("R",-1,(-.35,-.065,.882),(-.33,-.177,.728))]:
        mark(stroke("Baker forelimb",[(sign*.247,-.025,1.055),elbow,wrist],
                    [.093,.078,.055],0,12,4),"arm_"+side)
        mark(oval("Baker paw",wrist,(.072,.070,.078),0,sign*.1,16),"hand_"+side)
    # Turned pin held upright on a diagonal. One axial profile includes both
    # handles, sloped shoulders, rounded barrel and a carved lip at each end.
    profile=[(-.158,.015),(-.149,.030),(-.135,.032),(-.122,.024),(.016,.023),
             (.031,.027),(.036,.049),(.049,.058),(.067,.060),(.308,.060),
             (.325,.057),(.337,.047),(.341,.027),(.356,.023),(.426,.023),(.438,.031),(.453,.024)]
    pin=mark(lathe("Beech rolling pin",[(z,r,r,0,0) for z,r in profile],1,20,1),"socket_main")
    pin.data.materials.append(shapes.colors[2])
    for poly in pin.data.polygons:
        ring=poly.index//20
        poly.material_index=int(ring<=3 or ring in (6,10) or ring>=13)
    pin.location=(.395,-.308,.928)
    pin.rotation_euler.y=.42
    for i in range(3):
        z=.900+i*.022
        x=.383+i*.009
        mark(stroke("Wrapping digit",[(x-.028,-.286,z),(x-.016,-.327,z-.004),
                   (x+.01,-.335,z-.005),(x+.023,-.318,z+.002)],
                   [.017,.019,.016,.009],0,8,2,caps=1),"hand_L")
    return SPEC

