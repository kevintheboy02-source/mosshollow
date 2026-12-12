"""Thistle, the grumpy pier fisherman (toad). Unrigged look in the authored approval pose.
Metres-ish authoring units, Z up, face toward -Y; the look stage scales him to 0.75 x Willow."""
import math
import bpy
from mathutils import Matrix, Vector
import mosshollow_chars as shapes
from mosshollow_chars import eye, lathe, oval, stroke, block
from mosshollow_town_feet import frog_flipper
from mosshollow_town_feet_v3 import build_feet

SPEC = {
    "slug":"thistle", "template":"authored", "tier":"SUPPORT",
    "title":"Thistle", "subtitle":"Toad · grumpy fisherman", "silLabel":"Thistle · 55°",
    "palette":["9C7A4E","EADCB8","B49830","6E7F8C","302431"],
    "heightRelativeToWillow":.75, "willowHeightMetres":1.865825,
    "spine":[.27,.45,.66,.84,1.38], "eyeZ":1.11, "bodyObject":"Toad body",
    "heightExcludedChains":["socket_main"], "footRadius":.15, "silhouetteAngle":55,
    "arm":[(.27,-.02,.74),(.45,-.04,.58),(.55,-.07,.47)],
    "arm_R":[(-.27,-.02,.74),(-.44,-.10,.55),(-.33,-.27,.585)],
    "leg":[(.24,.02,.27),(.24,-.04,.16),(.24,-.12,.075)],
    "tailTip":(0,.34,.24), "mouth":(0,-.42,.925,.07),
    "sockets":[{"name":"fishing_rod","bone":"hand_R","position":(-.33,-.29,.585)},
               {"name":"bucket","bone":"hand_L","position":(.56,-.07,.45)}],
}

# z, rx, ry, cy : a squat, bottom-heavy toad body, widest just above the haunches.
PROFILE=[(.10,.17,.15,.03),(.18,.32,.28,.03),(.31,.40,.335,.02),(.45,.405,.34,.01),
         (.59,.37,.305,0),(.71,.315,.265,-.01),(.81,.27,.235,-.03),(.90,.19,.17,-.04)]

HEAD_C=(0,-.06,1.0); HEAD_R=(.48,.36,.235)

CLOSE_UP={"Head","Cream muzzle","Chin","Pale chest","Eye","Eye glint","Brow","Heavy lid",
          "Toad body","Haunch","Rod forelimb","Bucket forelimb","Webbed paw",
          "Eye bulge","Oilskin hat crown","Oilskin hat brim","Oilskin cape",
          "Tin bucket"}

def mark(obj, role, face=""):
    obj["weight_chain"]=role
    if face: obj["face_role"]=face
    # SUPPORT budget: thin out everything except the close-up face, silhouette forms, and authored low-poly feet.
    if not role.startswith("foot_") and obj.name.split(".")[0] not in CLOSE_UP and len(obj.data.polygons)>32:
        reduction=obj.modifiers.new("Support mesh density","DECIMATE")
        reduction.ratio=.3
    return obj

def ring_at(z):
    for a,b in zip(PROFILE,PROFILE[1:]):
        if z<=b[0]:
            t=max(0,(z-a[0])/(b[0]-a[0]))
            return tuple(a[i]*(1-t)+b[i]*t for i in (1,2,3))
    return PROFILE[-1][1:]

def body_point(angle,z,gap):
    rx,ry,cy=ring_at(z)
    return Vector(((rx+gap)*math.sin(angle),cy-(ry+gap)*math.cos(angle),z))

def on_ellipsoid(c,r,x,z,gap=0.):
    """Front (-Y) surface of an axis-aligned ellipsoid at (x, z), pushed out by gap."""
    u=1-((x-c[0])/r[0])**2-((z-c[2])/r[2])**2
    return c[1]-(r[1]+gap)*math.sqrt(max(0.,u))

# ------------------------------------------------------------------ wardrobe
HAT_PIVOT=Vector((0,.03,1.18)); HAT_TILT=-.31

def hat_xform(p):
    """Sou'wester pushed back on the head: rotate about X so the front brim lifts."""
    q=Vector(p)-HAT_PIVOT
    c,s=math.cos(HAT_TILT),math.sin(HAT_TILT)
    return HAT_PIVOT+Vector((q.x,q.y*c-q.z*s,q.y*s+q.z*c))

def oilskin_hat():
    crown_c=Vector((0,.03,1.235))
    crown=mark(oval("Oilskin hat crown",hat_xform(crown_c),(.335,.315,.175),2,detail=24),"head")
    crown.rotation_euler.x=HAT_TILT
    for v in crown.data.vertices:
        # Slightly flatter top, fuller base: a soft rain-hat dome.
        if v.co.z>0: v.co.z*=1-.12*v.co.z
    crown.data.update()
    # Brim: a wide ring, short and turned up at the front, long and drooping at the back.
    sides=28; rows=[0,.35,.70,.92,1]
    verts=[]
    for u in rows:
        for j in range(sides):
            a=2*math.pi*j/sides
            back=(1-math.cos(a))*.5          # 0 at the front, 1 at the back
            rin_x,rin_y=.30,.285
            # ~15 % smaller than v1 so the eyes read clearly under the front brim.
            rout_x=.49; rout_y=.305+.14*back
            rx=rin_x+(rout_x-rin_x)*u; ry=rin_y+(rout_y-rin_y)*u
            droop=(-.05*back-.04*abs(math.sin(a))+.06*(1-back)**3)*u**1.6
            p=Vector((rx*math.sin(a),.03-ry*math.cos(a),1.155+droop))
            verts.append(hat_xform(p))
    faces=[(r*sides+j,(r+1)*sides+j,(r+1)*sides+(j+1)%sides,r*sides+(j+1)%sides)
           for r in range(len(rows)-1) for j in range(sides)]
    brim=mark(shapes.mesh("Oilskin hat brim",verts,faces,2),"head")
    mod=brim.modifiers.new("Brim thickness","SOLIDIFY")
    mod.thickness=.024; mod.offset=0
    # Rolled edge so the brim reads as oilskin, not paper.
    edge=[verts[(len(rows)-1)*sides+j%sides] for j in range(sides+1)]
    mark(stroke("Brim rolled edge",edge,.016,2,6,1),"head")

def cape_point(angle,t):
    front=(1+math.cos(angle))*.5
    side=abs(math.sin(angle))
    z=.86-.31*t-.035*t*(1-front)+.012*math.sin(4*angle)*t
    gap=.025+.03*t+.10*side*t
    rx,ry,cy=ring_at(z)
    neck=max(0.,.25-t)/.25
    rx=(rx+gap)*(1-.10*neck); ry=(ry+gap)*(1-.10*neck)
    return Vector((rx*math.sin(angle),cy-ry*math.cos(angle),z))

def oilskin_cape():
    sides=24; rows=[0,.20,.45,.72,.92,1]
    verts=[cape_point(2*math.pi*j/sides,t) for t in rows for j in range(sides)]
    faces=[(r*sides+j,(r+1)*sides+j,(r+1)*sides+(j+1)%sides,r*sides+(j+1)%sides)
           for r in range(len(rows)-1) for j in range(sides)]
    cape=mark(shapes.mesh("Oilskin cape",verts,faces,2),"torso")
    mod=cape.modifiers.new("Cape thickness","SOLIDIFY")
    mod.thickness=.018
    # Turned hem and a soft rolled collar.
    hem=[cape_point(2*math.pi*j/sides,1)+Vector((0,0,.004)) for j in range(sides+1)]
    mark(stroke("Cape hem",hem,.014,2,6,1),"torso")
    collar=[cape_point(2*math.pi*j/sides,.04)+Vector((0,0,.0)) for j in range(sides+1)]
    mark(stroke("Cape collar",collar,.03,2,10,1),"torso")
    # Front closure: an overlap seam with two painted-tin toggles.
    seam=[cape_point(-.10,t)+Vector((0,-.012,0)) for t in (.08,.4,.75,1)]
    mark(stroke("Cape front seam",seam,.009,2,6,2),"torso")
    for t in (.32,.66):
        p=cape_point(-.10,t)+Vector((0,-.02,0))
        tog=mark(stroke("Tin toggle",[p+Vector((-.03,0,.004)),p+Vector((.03,0,-.004))],.014,3,8,1),"torso")

# ------------------------------------------------------------------ props
ROD_GRIP=Vector((-.335,-.29,.585))
ROD_DIR=Vector((-.16,.30,.28)).normalized()

def fishing_rod():
    butt=ROD_GRIP-ROD_DIR*.17
    tip=ROD_GRIP+ROD_DIR*1.30
    mark(stroke("Rod handle",[butt,ROD_GRIP+ROD_DIR*.10],[.027,.025],1,12,1),"socket_main")
    mark(oval("Rod butt cap",butt-ROD_DIR*.005,(.03,.03,.03),3,detail=12),"socket_main")
    mark(stroke("Cream cane rod",[ROD_GRIP+ROD_DIR*.10,ROD_GRIP+ROD_DIR*.7,tip],[.017,.012,.006],1,10,2),"socket_main")
    for s,w in ((.10,.020),(.42,.016),(.78,.013),(1.08,.010)):
        a=ROD_GRIP+ROD_DIR*s
        mark(stroke("Yellow whipping",[a-ROD_DIR*.016,a+ROD_DIR*.016],w,2,10,1),"socket_main")
    # Painted-tin reel under the grip.
    ref=Vector((0,0,1))
    u=ROD_DIR.cross(ref).normalized(); v=ROD_DIR.cross(u).normalized()
    reel_c=ROD_GRIP-ROD_DIR*.09+v*.045
    reel=mark(stroke("Tin reel",[reel_c-u*.022,reel_c+u*.022],.042,3,16,1),"socket_main")
    mark(stroke("Reel crank",[reel_c+u*.024,reel_c+u*.045-v*.03],.006,4,6,1),"socket_main")
    mark(oval("Crank knob",reel_c+u*.048-v*.035,(.011,.011,.011),2,detail=10),"socket_main")
    # Line dropping from the tip to a little cream-and-yellow float.
    # One straight plumb line from the tip ring to a tidy float, a short drop and a tin sinker.
    mark(oval("Tip ring",tip,(.009,.009,.009),3,detail=10),"socket_main")
    float_c=tip+Vector((0,0,-.30))
    mark(stroke("Fishing line",[tip,float_c+Vector((0,0,.03))],.0032,4,4,1),"socket_main")
    mark(oval("Float top",float_c+Vector((0,0,.011)),(.024,.024,.022),2,detail=12),"socket_main")
    mark(oval("Float base",float_c-Vector((0,0,.011)),(.024,.024,.022),1,detail=12),"socket_main")
    mark(stroke("Fishing line",[float_c-Vector((0,0,.03)),float_c-Vector((0,0,.10))],.0028,4,4,1),"socket_main")
    mark(oval("Sinker",float_c-Vector((0,0,.108)),(.011,.011,.014),3,detail=10),"socket_main")
    return u,v

def grip_frame(d):
    """f: toward the camera (-Y) square to the rod; s: across the rod."""
    f=Vector((0,-1,0)); f=(f-d*f.dot(d)).normalized()
    s=d.cross(f).normalized()
    return f,s

def gripping_fingers(grip,d,role):
    # Three fingers start on the palm behind the handle, wrap round its front face and
    # tuck their round toad pads back in on the far side; a thumb closes from the other side.
    f,s=grip_frame(d)
    r=.036
    for k in (-1,0,1):
        c=grip+d*(k*.034)
        pts=[c+(f*math.cos(t)+s*math.sin(t))*r for t in (-2.5,-1.3,0,1.2,2.1)]
        mark(stroke("Wrapping finger",pts,[.018,.021,.021,.019,.014],0,10,2,caps=2),role)
        mark(oval("Finger pad",pts[-1],(.017,.017,.017),0,detail=10),role)
    tc=grip+d*.062
    thumb=[tc+(f*math.cos(t)+s*math.sin(t))*r for t in (2.6,1.6,.6)]
    mark(stroke("Wrapping thumb",thumb,[.019,.019,.014],0,10,2,caps=2),role)
    mark(oval("Finger pad",thumb[-1],(.016,.016,.016),0,detail=10),role)

BUCKET_C=Vector((.565,-.075,.10))

def tin_bucket():
    x,y,z=BUCKET_C
    prof=[(0,.088),(.01,.098),(.17,.112),(.19,.114)]
    mark(lathe("Tin bucket",[(z+dz,r,r,x,y) for dz,r in prof],3,28,1),"socket_main")
    rim=[Vector((x+.118*math.sin(a),y-.118*math.cos(a),z+.19))
         for a in [2*math.pi*j/28 for j in range(29)]]
    mark(stroke("Bucket rim",rim,.012,3,6,1),"socket_main")
    mark(oval("Pond water",(x,y,z+.183),(.106,.106,.008),4,detail=20),"socket_main")
    for dz in (.06,.12):
        band=[Vector((x+(.103+dz*.08)*math.sin(a),y-(.103+dz*.08)*math.cos(a),z+dz))
              for a in [2*math.pi*j/28 for j in range(29)]]
        mark(stroke("Bucket seam",band,.005,4,4,1),"socket_main")
    # Wire bail from the side lugs up into the paw.
    top=Vector((x-.005,y,.445))
    for sign in (-1,1):
        mark(oval("Bail lug",(x+sign*.12,y,z+.17),(.014,.014,.018),3,detail=10),"socket_main")
    bail=[Vector((x+.122,y,z+.17)),Vector((x+.10,y,.36)),top,Vector((x-.10,y,.36)),Vector((x-.122,y,z+.17))]
    mark(stroke("Wire bail",bail,.007,4,6,3),"socket_main")
    # The one sad little catch: a cream fish tail flipping out of the bucket.
    base=Vector((x+.035,y-.02,z+.16))
    mark(stroke("Little catch",[base,base+Vector((.004,-.004,.05)),base+Vector((.01,-.006,.095))],[.034,.026,.010],1,12,2,(1,.55)),"socket_main")
    tip=base+Vector((.01,-.006,.093))
    for sign in (-1,1):
        mark(stroke("Catch tail fin",[tip,tip+Vector((sign*.03,0,.035)),tip+Vector((sign*.052,0,.05))],[.010,.016,.006],1,8,2,(1,.4)),"socket_main")
    return top

# ------------------------------------------------------------------ body and face
def warts():
    # Soft, sparse bumps: lower back, thighs, the back of the head and the forehead.
    spots=[(2.65,.30,.032),(3.35,.27,.028),(3.0,.42,.036),(2.45,.46,.026),(3.6,.40,.03),
           (3.25,.50,.024)]
    for a,z,r in spots:
        p=body_point(a,z,-.006)
        mark(oval("Wart",p,(r,r,r*.85),0,detail=12),"torso")
    for sign in (-1,1):
        for dy,dz,r in ((.06,.33,.026),(.14,.24,.022)):
            mark(oval("Wart",(sign*.40,dy,dz),(r,r,r*.85),0,detail=12),"leg_"+("L" if sign>0 else "R"))
    for x,y,z,r in ((.14,.26,.93,.03),(-.17,.25,.95,.026),
                    (.06,-.36,1.17,.022),(-.07,-.355,1.18,.02),(.33,-.22,.96,.022),(-.34,-.21,.97,.02)):
        mark(oval("Wart",(x,y,z),(r,r,r*.8),0,detail=12),"head")

def face():
    head=mark(oval("Head",(HEAD_C[0],HEAD_C[1],HEAD_C[2]),HEAD_R,0,detail=22),"head")
    for v in head.data.vertices:
        # Broad flat toad skull: a fuller jaw line, slightly flatter top.
        if v.co.z<0: v.co.x*=1+.05*(-v.co.z)
        if v.co.z>.4: v.co.z-=.06*(v.co.z-.4)
    head.data.update()
    # Wide cream lower jaw: its upper edge is the long, down-turned mouth.
    # A cream skin over the lower front of the skull and under the chin. Vertices above the
    # frowning mouth curve sink inside the head, so the colour seam is the mouth itself.
    jaw=mark(oval("Cream muzzle",HEAD_C,(HEAD_R[0]+.008,HEAD_R[1]+.010,HEAD_R[2]+.007),1,detail=20),"head")
    for v in jaw.data.vertices:
        x,y,z=v.co
        xw=x*HEAD_R[0]
        mouth=(.935-.30*xw*xw-.012*abs(xw)/.33-HEAD_C[2])/HEAD_R[2]
        # Continuous falloff (no stair-stepped seam): the edge dips under the chin at the back.
        edge=mouth if y<0 else mouth-1.5*y
        k=min(1.,max(0.,(z-edge)/.10))
        if z<0: v.co.x*=1+.05*(-z)
        v.co*=1-.10*k*k*(3-2*k)
    jaw.data.update()
    # Mouth line along the jaw seam, corners turned down.
    pts=[]
    for k in range(-6,7):
        x=k*.055
        z=.935-.30*x*x-.012*abs(x)/.33
        y=on_ellipsoid(HEAD_C,HEAD_R,x,z,.008)
        pts.append((x,y,z))
    mark(stroke("Mouth line",pts,[.006,.008,.009,.010,.010,.010,.010,.010,.010,.010,.009,.008,.006],4,6,2),"head")
    # Nostrils on the blunt snout.
    for sign in (-1,1):
        x,z=sign*.05,1.005
        mark(oval("Nostril",(x,on_ellipsoid(HEAD_C,HEAD_R,x,z,-.004),z),(.017,.010,.012),4,detail=10),"head")
    for side,sign in (("L",1),("R",-1)):
        bc=(sign*.19,-.26,1.13); br=(.135,.11,.135)
        mark(oval("Eye bulge",bc,br,0,detail=16),"head")
        mark(oval("Parotoid gland",(sign*.36,-.02,1.03),(.10,.15,.075),0,sign*.35,12),"head")
        ex,ez=sign*.19,1.11
        ey=on_ellipsoid(bc,br,ex,ez,-.012)
        before=set(bpy.context.scene.objects)
        eye(ex,ey,ez,1.26)
        for obj in set(bpy.context.scene.objects)-before:
            if obj.name.startswith("Eye glint"):
                obj.location.z-=.018   # keep the glint clear of the heavy lid
                mark(obj,"head","Glint_"+side)
            else:
                mark(obj,"head","Eye_"+side)
        # Heavy, sleepy-grumpy lid: inner corner lower.
        lid=mark(oval("Heavy lid",(ex,ey+.006,ez+.062),(.078,.05,.046),0,-sign*.32,12),"head")
        # Tapered ink brow, thick and low at the inside: a fixed scowl.
        bp=[]
        for x,z in ((.10,1.19),(.18,1.222),(.27,1.215)):
            bp.append((sign*x,on_ellipsoid(bc,br,sign*x,z,.008) if abs(x-.19)<.125 else on_ellipsoid(HEAD_C,HEAD_R,sign*x,z,.006),z))
        mark(stroke("Brow",bp,[.020,.016,.007],4,8,3),"head","Brow_"+side)

def thistle():
    shapes.PALETTES["thistle"]=SPEC["palette"]
    shapes.colors=shapes.palette("thistle")
    # The stage key lifts upward-facing yellow a lot (E8CC3A rendered as neon lemon): the
    # oilskin base is set deeper and its sheen is damped so lit faces render near #D9B83A.
    oil=shapes.colors[2].node_tree.nodes.get("Principled BSDF")
    for key in ("Specular IOR Level","Specular"):
        if key in oil.inputs:
            oil.inputs[key].default_value=.2
            break
    mark(lathe("Toad body",[(z,rx,ry,0,cy) for z,rx,ry,cy in PROFILE],0,24,2),"torso")
    chest=mark(oval("Pale chest",(0,-.215,.47),(.29,.15,.30),1,detail=12),"torso")
    for v in chest.data.vertices:
        v.co.x*=1-.15*max(0,v.co.z)
    chest.data.update()
    for side,sign in (("L",1),("R",-1)):
        x=sign*.255
        mark(oval("Haunch",(x,.0,.23),(.17,.21,.165),0,sign*.10),"leg_"+side)
        build_feet("thistle", mark, side, sign, x=sign*.245, y=-.02, z0=0.0, s=1.0)
    warts()
    oilskin_cape()
    # Bucket arm (+X): hangs straight, paw closed over the wire bail.
    mark(stroke("Bucket forelimb",[(.25,-.02,.76),(.40,-.03,.64),(.50,-.05,.54),(.55,-.07,.475)],
                [.10,.092,.08,.07],0,12,3),"arm_L")
    top=tin_bucket()
    mark(oval("Webbed paw",top+Vector((0,0,.012)),(.068,.066,.062),0,detail=16),"hand_L")
    for k in (-1,0,1):
        mark(oval("Finger pad",top+Vector((k*.034,-.058,-.012)),(.019,.018,.019),0,detail=10),"hand_L")
    # Rod arm (-X): elbow out, paw in front of the chest, rod over the shoulder.
    mark(stroke("Rod forelimb",[(-.25,-.02,.76),(-.40,-.06,.64),(-.44,-.12,.55),(-.36,-.25,.575)],
                [.10,.092,.08,.07],0,12,3),"arm_R")
    fishing_rod()
    f,s=grip_frame(ROD_DIR)
    mark(oval("Webbed paw",ROD_GRIP-f*.045+Vector((0,0,-.006)),(.062,.058,.064),0,-.1,16),"hand_R")
    gripping_fingers(ROD_GRIP,ROD_DIR,"hand_R")
    face()
    oilskin_hat()
    return SPEC
