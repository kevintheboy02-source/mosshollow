"""Barnaby, the Reed Docks boat-builder (beaver). Unrigged look in the authored approval pose.
Metres-ish authoring units, Z up, face toward -Y; the look stage scales him to 1.10 x Willow."""
import math
import bmesh
import bpy
from mathutils import Vector
import mosshollow_chars as shapes
from mosshollow_chars import eye, lathe, oval, stroke, block
from mosshollow_town_feet import waterfowl_web
from mosshollow_town_feet_v3 import build_feet

SPEC = {
    "slug":"barnaby", "template":"authored", "tier":"SUPPORT",
    "title":"Barnaby", "subtitle":"Beaver · boat-builder", "silLabel":"Barnaby · 55°",
    "palette":["8A5A3C","F0DFC2","B38631","A46F4E","302431"],
    "heightRelativeToWillow":1.1, "willowHeightMetres":1.865825,
    "spine":[.37,.62,.98,1.30,1.98], "eyeZ":1.685, "bodyObject":"Pear coat",
    # Round-bodied exception like Elder Bramble: head narrower than the low belly.
    "headBodyRange":(.78,.92),
    "heightExcludedChains":["socket_main"], "footRadius":.14, "silhouetteAngle":55,
    "arm":[(.26,-.02,1.17),(.40,-.07,.86),(.42,-.20,.58)],
    "arm_R":[(-.26,-.02,1.17),(-.42,-.12,.94),(-.36,-.27,1.01)],
    "leg":[(.20,.0,.37),(.20,-.04,.22),(.20,-.10,.095)],
    "tailTip":(0,1.0,.16), "mouth":(0,-.41,1.47,.05),
    "sockets":[{"name":"adze","bone":"hand_R","position":(-.356,-.276,1.016)}],
}

# z, rx, ry, cy : a soft bottom-heavy pear, widest at a quarter of his height.
PROFILE=[(.24,.16,.15,.05),(.34,.33,.29,.04),(.50,.42,.36,.02),(.68,.415,.355,.005),
         (.90,.365,.315,-.01),(1.10,.305,.265,-.02),(1.27,.245,.215,-.03),(1.40,.15,.15,-.04)]

CLOSE_UP={"Head","Cream muzzle","Chin","Pale chest","Velvet nose","Eye","Eye glint","Brow",
          # Silhouette forms keep their full smooth density (decimation facets them).
          "Pear coat","Haunch","Broad foot","Resting forelimb","Adze forelimb","Working paw",
          "Furred tail root","Round cheek","Ear nub"}

def mark(obj, role, face=""):
    obj["weight_chain"]=role
    if face: obj["face_role"]=face
    # SUPPORT budget: thin out everything except the close-up face, chest, and authored low-poly feet.
    if not role.startswith("foot_") and obj.name.split(".")[0] not in CLOSE_UP and len(obj.data.polygons)>32:
        reduction=obj.modifiers.new("Support mesh density","DECIMATE")
        reduction.ratio=.26
    return obj

def ring_at(z):
    """Interpolated body section (rx, ry, cy) at height z."""
    for a,b in zip(PROFILE,PROFILE[1:]):
        if z<=b[0]:
            t=(z-a[0])/(b[0]-a[0])
            return tuple(a[i]*(1-t)+b[i]*t for i in (1,2,3))
    return PROFILE[-1][1:]

def surface(angle,z,gap):
    rx,ry,cy=ring_at(z)
    return Vector(((rx+gap)*math.sin(angle),cy-(ry+gap)*math.cos(angle),z))

def tool_belt():
    # A thick band that hugs the belly just under its widest point, tilted lower on his left (+X).
    rings=[]
    for z in (.43,.445,.53,.545):
        rx,ry,cy=ring_at(z)
        g=.022 if z in (.445,.53) else .010
        rings.append((z,rx+g,ry+g,0,cy))
    belt=mark(lathe("Mustard tool belt",rings,2,40,1),"torso")
    belt.rotation_euler.y=.06
    for z,name in ((.448,"Belt lower edge"),(.527,"Belt upper edge")):
        pts=[surface(2*math.pi*j/40,z,.024) for j in range(41)]
        edge=mark(stroke(name,pts,.0075,3,6,1),"torso")
        edge.rotation_euler.y=.06
    for j in range(22):
        a=-1.25+j*.115
        st=mark(stroke("Belt stitch",[surface(a,.488,.033),surface(a+.05,.488,.033)],.0035,3,5,1),"torso")
        st.rotation_euler.y=.06
    # Square buckle frame, a little off-centre to his right.
    a=-.20
    p=surface(a,.486,.034)
    back=mark(block("Buckle leather edge",p,(.128,.022,.112),3,.012),"torso")
    back.rotation_euler=(0,.06,a)
    front=mark(block("Mustard buckle frame",p+Vector((math.sin(a),-math.cos(a),0))*.012,(.108,.016,.094),2,.012),"torso")
    front.rotation_euler=(0,.06,a)
    slot=mark(block("Buckle slot",p+Vector((math.sin(a),-math.cos(a),0))*.021,(.052,.010,.044),3,.008),"torso")
    slot.rotation_euler=(0,.06,a)
    # (Empty tool loops dropped: at phone size they read as a fringe.)

def _unused_loops():
    for a in (-1.15,-.95):
        loop=mark(block("Empty tool loop",surface(a,.46,.04),(.032,.018,.11),3,.008),"torso")
        loop.rotation_euler=(0,.06,a)

def hip_pouch():
    a=.98
    c=surface(a,.405,.085)
    pouch=mark(block("Overfilled hip pouch",c,(.165,.12,.16),2,.045),"torso")
    pouch.rotation_euler=(0,.06,a)
    # Overfilled: bulge the front and sides softly.
    for v in pouch.data.vertices:
        v.co.x*=1+.10*(1-min(1,abs(v.co.z)/.08))
        v.co.y-=.018*max(0,-v.co.y/.06)*(1-min(1,abs(v.co.z)/.08))
    pouch.data.update()
    n=Vector((math.sin(a),-math.cos(a),0))
    t=Vector((math.cos(a),math.sin(a),0))
    flap=mark(block("Pouch flap",c+n*.035+Vector((0,0,.068)),(.175,.035,.07),3,.016),"torso")
    flap.rotation_euler=(-.32,.06,a)
    for j in range(5):
        q=c+n*.068+t*(-.06+j*.03)+Vector((0,0,.052))
        mark(stroke("Flap stitch",[q,q+Vector((0,0,-.016))],.003,1,4,1),"torso")
    mark(stroke("Pencil end",[c+t*.035+n*.02+Vector((0,0,.06)),c+t*.045+n*.012+Vector((0,0,.165))],[.013,.013],1,10,1),"torso")
    mark(oval("Pencil tip",c+t*.0455+n*.0115+Vector((0,0,.17)),(.012,.012,.014),4,detail=10),"torso")
    mark(stroke("Rolled measuring rule",[c-t*.04+n*.025+Vector((0,0,.07)),c-t*.04+n*.025+Vector((0,0,.13))],[.028,.028],3,14,1),"torso")
    mark(oval("Rule end",c-t*.04+n*.025+Vector((0,0,.132)),(.027,.027,.008),2,detail=14),"torso")

def paddle_tail():
    # Thin rounded-oval paddle, flat to the ground and lifting at the far end, with a soft
    # pressed crosshatch on top (shallow grooves, not ridges).
    W,L=.30,.34
    n,m=30,22
    verts=[];faces=[]
    def grid(top):
        base=len(verts)
        for j in range(m+1):
            s=-1+2*j/m
            for i in range(n+1):
                r=-1+2*i/n
                x=r*math.sqrt(max(0,1-s*s/2)); y=s*math.sqrt(max(0,1-r*r/2))
                rr=min(1,x*x+y*y)
                body=(1-rr)**.35
                z=.034*body if top else -.022*body
                if top:
                    u,v=x*W,y*L
                    period=.085
                    g=math.exp(-math.sin(math.pi*(u+v)/period)**2/.09)+math.exp(-math.sin(math.pi*(u-v)/period)**2/.09)
                    z-=.0055*g*body
                t=(y+1)/2
                verts.append((x*W,(y+1)*L,z+.13*t**2.4))
        for j in range(m):
            for i in range(n):
                a=base+j*(n+1)+i
                q=(a,a+1,a+n+2,a+n+1)
                faces.append(q if top else tuple(reversed(q)))
    grid(True);grid(False)
    tail=mark(shapes.mesh("Paddle tail",verts,faces,3),"tail")
    bm=bmesh.new();bm.from_mesh(tail.data)
    bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-4)
    bm.to_mesh(tail.data);bm.free()
    for f in tail.data.polygons: f.use_smooth=True
    tail.location=(0,.36,.055)
    tail.rotation_euler.x=.05
    mark(stroke("Furred tail root",[(0,.24,.40),(0,.36,.25),(0,.43,.11)],[.12,.09,.065],0,14,3,(1.25,.8)),"tail")

def adze():
    bottom=Vector((-.34,-.32,.93)); top=Vector((-.42,-.10,1.36))
    d=(top-bottom).normalized()
    mark(stroke("Leather-brown handle",[bottom,top],[.022,.02],3,12,1),"socket_main")
    mark(oval("Handle knob",bottom-d*.008,(.027,.027,.027),3,detail=12),"socket_main")
    grip=bottom+(top-bottom)*.2
    mark(stroke("Mustard grip wrap",[grip+d*.05,grip+d*.13],[.026,.026],2,12,1),"socket_main")
    for k in range(4):
        q=grip+d*(.058+k*.022)
        mark(stroke("Wrap seam",[q+Vector((.0,-.026,0)),q+Vector((.0,-.028,.004))],.0035,3,4,1),"socket_main")
    # Low offset head: a mustard collar and a cream blade set at a right angle to the handle,
    # reaching outward so the tool reads as an L in the front view.
    mark(block("Adze collar",top+d*.005,(.06,.05,.06),2,.014),"socket_main")
    blade=mark(block("Cream adze blade",top+Vector((-.10,-.01,-.02)),(.17,.028,.11),1,.011),"socket_main")
    blade.rotation_euler.y=-.38
    # Curved, bevelled cutting edge.
    for v in blade.data.vertices:
        if v.co.x<-.05:
            v.co.x-=.02*(1-min(1,(v.co.z/.055)**2))
    blade.data.update()
    bpy.context.view_layer.update()
    edge=[blade.matrix_world@Vector((-.085-.02*(1-s*s),0,s*.052)) for s in (-1,-.5,0,.5,1)]
    mark(stroke("Bevelled blade edge",edge,.01,1,8,2),"socket_main")
    return grip,d

def gripping_fingers(grip,d):
    ref=Vector((0,0,1)) if abs(d.z)<.9 else Vector((1,0,0))
    u=d.cross(ref).normalized(); v=d.cross(u).normalized()
    for k in (-1,0,1):
        c=grip+d*(.035+k*.032)
        pts=[c+(u*math.cos(t)+v*math.sin(t))*.036 for t in (-.4,.6,1.6,2.6)]
        mark(stroke("Wrapping finger",pts,[.021,.023,.021,.013],0,10,2,caps=2),"hand_R")

def barnaby():
    shapes.PALETTES["barnaby"]=SPEC["palette"]
    shapes.colors=shapes.palette("barnaby")
    mark(lathe("Pear coat",[(z,rx,ry,0,cy) for z,rx,ry,cy in PROFILE],0,24),"torso")
    chest=mark(oval("Pale chest",(0,-.235,.87),(.235,.12,.42),1,detail=14),"torso")
    for v in chest.data.vertices:
        v.co.y*=1-.25*max(0,v.co.z)**2
        v.co.x*=1-.18*max(0,v.co.z)
    tool_belt()
    hip_pouch()
    paddle_tail()
    for side,sign in (("L",1),("R",-1)):
        x=sign*.20
        mark(oval("Haunch",(x,-.02,.255),(.15,.17,.175),0,sign*.08),"leg_"+side)
        build_feet("barnaby", mark, side, sign, x=x, y=-.03, z0=0.0, s=1.0)
    # Arms: thick tapered tubes that sink into the shoulders.
    mark(stroke("Resting forelimb",[(.24,-.02,1.19),(.34,-.04,1.02),(.40,-.08,.82),(.42,-.17,.61)],
                [.115,.104,.090,.074],0,12,3),"arm_L")
    mark(oval("Working paw",(.425,-.205,.575),(.088,.082,.082),0,.1,16),"hand_L")
    for k in (-1,0,1):
        mark(oval("Knuckle",(.425+k*.042,-.272,.555),(.029,.026,.03),0,detail=10),"hand_L")
    mark(stroke("Adze forelimb",[(-.24,-.02,1.19),(-.36,-.07,1.06),(-.42,-.13,.94),(-.38,-.24,.99)],
                [.115,.104,.09,.076],0,12,3),"arm_R")
    grip,d=adze()
    mark(oval("Working paw",grip+Vector((.026,.03,-.004)),(.08,.075,.08),0,-.1,16),"hand_R")
    gripping_fingers(grip,d)
    # Head: high rounded forehead, round chestnut cheeks, wide two-lobed cream muzzle.
    head=mark(oval("Head",(0,-.05,1.655),(.355,.31,.345),0,detail=24),"head")
    for v in head.data.vertices:
        if v.co.z>.2:
            v.co.z+=.05*(v.co.z-.2)
    head.data.update()
    for sign in (-1,1):
        mark(oval("Round cheek",(sign*.175,-.215,1.535),(.145,.115,.12),0,sign*.1,20),"head")
    for side,sign in (("L",1),("R",-1)):
        mark(oval("Ear nub",(sign*.25,.0,1.895),(.072,.05,.07),0,sign*.3),"head")
        mark(oval("Ear lining",(sign*.252,-.04,1.9),(.043,.015,.043),1,sign*.3,14),"head")
        x=sign*.145
        before=set(bpy.context.scene.objects)
        eye(x,-.33,1.685,1.18)
        for obj in set(bpy.context.scene.objects)-before:
            mark(obj,"head",("Glint_" if obj.name.startswith("Eye glint") else "Eye_")+side)
        mark(stroke("Brow",[(sign*.095,-.326,1.805),(sign*.145,-.307,1.812),(sign*.197,-.282,1.79)],
                    [.010,.018,.007],4,8,3),"head","Brow_"+side)
    for sign in (-1,1):
        lobe=mark(oval("Cream muzzle",(sign*.082,-.36,1.53),(.108,.088,.086),1,detail=14),"head")
        lobe.rotation_euler.y=sign*.12
    mark(oval("Chin",(0,-.325,1.445),(.10,.07,.055),1,detail=12),"head")
    mark(oval("Velvet nose",(0,-.425,1.578),(.05,.032,.03),4,detail=12),"head")
    for sign in (-1,1):
        tooth=mark(block("Front tooth",(sign*.016,-.405,1.44),(.027,.014,.04),1,.0065),"head")
        tooth.rotation_euler.x=.12
    return SPEC
