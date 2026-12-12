"""Lottie Lilypad, the tea-house singer (frog). Unrigged look in the authored approval pose.
Metres-ish authoring units, Z up, face toward -Y; the look stage scales her to 0.80 x Willow."""
import math
import bpy
from mathutils import Vector
import mosshollow_chars as shapes
from mosshollow_chars import eye, lathe, oval, stroke
from mosshollow_town_feet import frog_flipper
from mosshollow_town_feet_v3 import build_feet

SPEC = {
    "slug":"lottie", "template":"authored", "tier":"SUPPORT",
    "title":"Lottie Lilypad", "subtitle":"Frog \u00b7 tea-house singer", "silLabel":"Lottie \u00b7 55\u00b0",
    "palette":["7FA05A","EEE6C4","C2649E","E2B65C","302431"],
    "heightRelativeToWillow":.80, "willowHeightMetres":1.865825,
    "spine":[.30,.52,.80,1.00,1.48], "eyeZ":1.31, "bodyObject":"Round belly",
    "heightExcludedChains":["socket_main"], "footRadius":.13, "silhouetteAngle":55,
    "arm":[(.25,-.01,.84),(.46,-.09,.68),(.58,-.18,.75)],
    "arm_R":[(-.25,-.01,.84),(-.42,-.15,.67),(-.36,-.47,.97)],
    "leg":[(.21,.02,.30),(.22,-.04,.16),(.21,-.10,.06)],
    # Frogs have no tail; the stub bone stays inside the rump for rig compatibility.
    "tailTip":(0,.30,.22), "mouth":(0,-.45,1.125,.17),
    "sockets":[{"name":"teacup","bone":"hand_R","position":(-.31,-.55,.875)}],
}

# z, rx, ry, cy : a round, soft pear belly that tucks in under the wide head.
PROFILE=[(.14,.12,.11,.03),(.24,.29,.25,.02),(.40,.385,.33,.0),(.56,.40,.345,-.01),
         (.72,.375,.32,-.02),(.86,.345,.30,-.03),(.98,.32,.28,-.04),(1.10,.26,.23,-.05),(1.18,.19,.17,-.05)]

# Soft wide frog head: an ellipsoid (flatter underneath) plus two eye domes on the front of the crown.
HEAD_C=Vector((0,-.06,1.15)); HX,HY,HZT,HZB=.48,.36,.22,.19
DOME_R=(.145,.135,.155); DOME_Y,DOME_Z=-.21,1.30
EYE_X,EYE_Z,EYE_S=.205,1.30,1.75

CLOSE_UP={"Head","Cream muzzle","Pale chest","Nostril","Eye","Eye glint","Brow",
          "Round belly","Cream belly","Cup foot","Haunch","Singing arm","Flourish arm",
          "Palm","Finger","Finger pad","Sequin shawl","Gold sequins","Shawl trim","Teacup","Cup rim",
          "Cup band","Cup handle","Shawl brooch"}

def mark(obj, role, face=""):
    obj["weight_chain"]=role
    if face: obj["face_role"]=face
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

def surface(angle,z,gap):
    rx,ry,cy=ring_at(z)
    return Vector(((rx+gap)*math.sin(angle),cy-(ry+gap)*math.cos(angle),z))

def frame(n):
    ref=Vector((0,0,1)) if abs(n.z)<.9 else Vector((1,0,0))
    u=n.cross(ref).normalized(); v=n.cross(u).normalized()
    return u,v

# ------------------------------------------------------------------ head
def smile_e(phi):
    """Elevation (rad, seen from HEAD_C) of the smile line: low in front, corners rising at the
    sides, then sinking under the jaw at the back so the cream throat wraps underneath."""
    a=abs(phi)
    if a<=1.45:
        return -.21+.27*(a/1.45)**2
    return .06-(a-1.45)/(math.pi-1.45)*1.36

def ellipsoid_t(u):
    """Ellipsoid on top; underneath it turns into a fuller superellipse (soft jowls and a broad,
    rounded throat) so the head sits on the shoulders instead of overhanging like a plate."""
    rz=HZT if u.z>0 else HZB
    p=2+.7*min(1,max(0,-u.z/.45))
    return (abs(u.x/HX)**p+abs(u.y/HY)**p+abs(u.z/rz)**p)**(-1/p)

def head():
    """One mesh: lat/long head whose ring K1 follows the smile line exactly (cream below it, a soft
    groove on it), plus two eye domes sunk into the crown. Two materials: green and cream."""
    cols,K1,K2=44,9,20
    verts=[(HEAD_C.x,HEAD_C.y,HEAD_C.z-HZB)]
    for i in range(1,K1+K2):
        for j in range(cols):
            phi=-math.pi+2*math.pi*j/cols
            es=smile_e(phi)
            if i<=K1: e=-math.pi/2+(es+math.pi/2)*(i/K1)
            else: e=es+(math.pi/2-es)*((i-K1)/K2)
            u=Vector((math.cos(e)*math.sin(phi),-math.cos(e)*math.cos(phi),math.sin(e)))
            t=ellipsoid_t(u)
            front=min(1,max(0,(1.75-abs(phi))/.5))
            groove={K1:.006,K1-1:.002,K1+1:.003}.get(i,0)*front
            verts.append(tuple(HEAD_C+u*(t-groove)))
    verts.append((HEAD_C.x,HEAD_C.y,HEAD_C.z+HZT))
    faces=[];mats=[]
    row=lambda i,j:1+(i-1)*cols+(j%cols)
    top=len(verts)-1
    for j in range(cols):
        faces.append((0,row(1,j+1),row(1,j))); mats.append(1)
        faces.append((top,row(K1+K2-1,j),row(K1+K2-1,j+1))); mats.append(0)
    for i in range(1,K1+K2-1):
        for j in range(cols):
            faces.append((row(i,j),row(i,j+1),row(i+1,j+1),row(i+1,j))); mats.append(int(i<K1))
    # Eye domes: open-bottomed (the bottom sits inside the head).
    seg,rings=22,11
    for sign in (1,-1):
        base=len(verts)
        a,b,c=DOME_R
        for r in range(rings):
            e=-.75+(math.pi/2+.75)*r/rings
            for k in range(seg):
                ph=2*math.pi*k/seg
                verts.append((sign*EYE_X+a*math.cos(e)*math.sin(ph),DOME_Y-b*math.cos(e)*math.cos(ph),DOME_Z+c*math.sin(e)))
        verts.append((sign*EYE_X,DOME_Y,DOME_Z+c))
        for r in range(rings-1):
            for k in range(seg):
                faces.append((base+r*seg+k,base+r*seg+(k+1)%seg,base+(r+1)*seg+(k+1)%seg,base+(r+1)*seg+k)); mats.append(0)
        tip=base+rings*seg
        for k in range(seg):
            faces.append((base+(rings-1)*seg+k,base+(rings-1)*seg+(k+1)%seg,tip)); mats.append(0)
    obj=shapes.mesh("Head",verts,faces,0)
    obj.data.materials.append(shapes.colors[1])
    for f,m in zip(obj.data.polygons,mats): f.material_index=m
    # Faces point outward: recalc normals once.
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    obj.select_set(False)
    return mark(obj,"head")

def on_head(hd,x,z,gap=0):
    """Front surface y of the head at (x, z); never floats: walks down until the ray hits."""
    for k in range(60):
        ok,loc,n,i=hd.ray_cast(Vector((x,-3,z-k*.004)),Vector((0,1,0)))
        if ok:
            return loc.y-gap
    raise ValueError("head ray missed at %.3f %.3f"%(x,z))

def conform(obj,hd,center,size,front_of=None):
    """Wrap a flattened oval onto the head surface: rim flush, front bulging like a lens.
    front_of=(centre,size) of the eye under a glint, so the glint rides on the eye's front."""
    c=Vector(center)
    for v in obj.data.vertices:
        w=Vector((c.x+v.co.x*size[0],0,c.z+v.co.z*size[2]))
        if front_of:
            ec,es=front_of
            q=1-((w.x-ec[0])/es[0])**2-((w.z-ec[2])/es[2])**2
            surf=on_head(hd,w.x,w.z)-.5*es[1]*math.sqrt(max(0,q))-.004
        else:
            surf=on_head(hd,w.x,w.z)
        y=surf+v.co.y*size[1]*.5-.004
        v.co.y=(y-c.y)/size[1]
    obj.data.update()

def face(hd):
    bpy.context.view_layer.update()
    mz=HEAD_C.z+math.sin(smile_e(0))*ellipsoid_t(Vector((0,-math.cos(smile_e(0)),math.sin(smile_e(0)))))
    SPEC["mouth"]=(0,round(on_head(hd,0,mz,.004),3),round(mz,3),.17)
    SPEC["eyeZ"]=EYE_Z
    s=EYE_S
    for side,sign in (("L",1),("R",-1)):
        x=sign*EYE_X
        z=EYE_Z
        y=on_head(hd,x,z)
        es=(.047*s,.027*s,.063*s)
        e=oval("Eye",(x,y,z),es,4,detail=20)
        conform(e,hd,(x,y,z),es)
        mark(e,"head","Eye_"+side)
        gc=(x-.013*s,y,z+.026*s); gs=(.012*s,.006*s,.015*s)
        g=oval("Eye glint",gc,gs,1,detail=12)
        conform(g,hd,gc,gs,((x,y,z),es))
        mark(g,"head","Glint_"+side)
        pts=[]
        for dx,dz in ((-.072,.122),(0,.138),(.074,.106)):
            bx=x+sign*dx
            pts.append((bx,on_head(hd,bx,z+dz,-.004),z+dz))
        mark(stroke("Brow",pts,[.011,.019,.008],4,6,3),"head","Brow_"+side)
        nx=sign*.052
        nz=1.215
        mark(oval("Nostril",(nx,on_head(hd,nx,nz,-.004),nz),(.016,.009,.010),4,detail=8),"head")

# ------------------------------------------------------------------ body, legs, feet
def legs():
    for side,sign in (("L",1),("R",-1)):
        x=sign*.215
        mark(oval("Haunch",(x,.01,.23),(.165,.21,.17),0,sign*.1,18),"leg_"+side)
        build_feet("lottie", mark, side, sign, x=x, y=0.0, z0=0.0, s=1.0)

def belly():
    mark(lathe("Round belly",[(z,rx,ry,0,cy) for z,rx,ry,cy in PROFILE],0,26,2),"torso")
    chest=mark(oval("Cream belly",(0,-.245,.55),(.275,.13,.345),1,detail=24),"torso")
    for v in chest.data.vertices:
        v.co.y*=1-.2*max(0,v.co.z)**2
        v.co.x*=1-.12*max(0,v.co.z)

# ------------------------------------------------------------------ sequin shawl
EDGE0,EDGE1=.10,.42
def shawl_point(s,t,lift=0.):
    """s in 0..1 runs from the left front edge around the back to the right front edge."""
    edge=EDGE0+(EDGE1-EDGE0)*t
    a=edge+s*(2*math.pi-2*edge)
    c=math.cos(a)
    front=max(0,c)**2
    z=1.04-t*(.29+.13*front+.16*max(0,-c)**1.5)+.014*math.sin(3*a)*t
    gap=.022+.035*t+.010*math.sin(7*a)*t
    for sgn in (-1,1):
        gap+=.065*math.exp(-((a-(math.pi/2 if sgn>0 else 1.5*math.pi)+sgn*.15)/.55)**2)*min(1,max(0,(z-.66)/.12))
    p=surface(a,z,gap+lift)
    return p,a

def shawl():
    rows=[0,.08,.22,.40,.58,.74,.87,.95,1]
    cols=34
    verts=[]
    for t in rows:
        for j in range(cols+1):
            verts.append(shawl_point(j/cols,t)[0])
    faces=[(r*(cols+1)+j,r*(cols+1)+j+1,(r+1)*(cols+1)+j+1,(r+1)*(cols+1)+j)
           for r in range(len(rows)-1) for j in range(cols)]
    cloth=mark(shapes.mesh("Sequin shawl",verts,faces,2),"torso")
    # The orchid albedo C2649E clips to candy pink (248,136,208) under the bright look rig, so the
    # cloth uses the same hue toned down (A7628D) with a low, matte specular: dusty orchid.
    velvet=shapes.colors[2].copy()
    velvet.name="lottie_C2649E_dusty"
    tone=(*shapes.srgb("A7628D"),1)
    velvet.diffuse_color=tone
    bsdf=velvet.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value=tone
    if "Specular IOR Level" in bsdf.inputs: bsdf.inputs["Specular IOR Level"].default_value=.2
    cloth.data.materials[0]=velvet
    thick=cloth.modifiers.new("Shawl thickness","SOLIDIFY")
    thick.thickness=.014
    thick.offset=0
    # Gold piping along the hem and both front edges.
    hem=[shawl_point(j/30,1,.004)[0] for j in range(31)]
    mark(stroke("Shawl trim",hem,.009,3,5,1),"torso")
    for s in (0,1):
        edge=[shawl_point(s,t,.004)[0] for t in (0,.25,.5,.75,1)]
        mark(stroke("Shawl trim",edge,.009,3,5,2),"torso")
    # Brooch pinning the two edges at the neckline.
    top=(shawl_point(0,.02)[0]+shawl_point(1,.02)[0])*.5
    mark(oval("Shawl brooch",top+Vector((0,-.02,-.01)),(.034,.016,.034),3,detail=12),"torso")
    # Sequins: small domed gold discs lying on the cloth, staggered rows.
    sv=[];sf=[]
    for r,t in enumerate((.36,.62,.88)):
        count=14
        for j in range(count):
            s=(j+.5*(r%2)+.25)/count
            if s>=.995: continue
            p,a=shawl_point(s,t)
            q,_=shawl_point(s,t+.03)
            n=Vector((math.sin(a),-math.cos(a),0))
            slope=(q-p).normalized()
            n=(n-slope*n.dot(slope)).normalized()
            c=p+n*.0075
            u,v=frame(n)
            base=len(sv)
            sv.append(c+n*.0045); sv.append(c-n*.002)
            for k in range(6):
                ang=2*math.pi*k/6
                sv.append(c+(u*math.cos(ang)+v*math.sin(ang))*.0165)
            for k in range(6):
                i0=base+2+k; i1=base+2+(k+1)%6
                sf.append((base,i0,i1)); sf.append((base+1,i1,i0))
    mark(shapes.mesh("Gold sequins",sv,sf,3),"torso")


# ------------------------------------------------------------------ teacup microphone
CUP_S=1.45
# Held up just under the mouth like a microphone, tilted back toward her face.
CUP_BASE=Vector((-.20,-.60,.90))
CUP_AXIS=Vector((.22,.30,1)).normalized()
CUP_Q=CUP_AXIS.to_track_quat("Z","Y")
CUP=[(0,.026),(.004,.032),(.008,.034),(.013,.040),(.025,.053),(.045,.063),(.065,.068),(.080,.070),
     (.0855,.0685),(.086,.064),(.080,.061),(.060,.057),(.035,.046),(.018,.032),(.016,.020)]
_out=Vector((-1,-.35,0))
CUP_H=(_out-CUP_AXIS*CUP_AXIS.dot(_out)).normalized()   # handle side: out to her right, a bit forward
CUP_F=CUP_AXIS.cross(CUP_H).normalized()
if CUP_F.y>0: CUP_F=-CUP_F                              # toward the viewer
HANDLE=[(.062,.068),(.092,.072),(.106,.048),(.092,.024),(.058,.022)]   # (radial, height), cup units
BAR=CUP_BASE+CUP_AXIS*(.048*CUP_S)+CUP_H*(.106*CUP_S)   # outer bar of the handle loop
GRIP_PALM=BAR+CUP_H*.052
ELBOW_R=Vector((-.47,-.34,.66))
CUP_WRIST=GRIP_PALM+(ELBOW_R-GRIP_PALM).normalized()*.045
SPEC["arm_R"]=[(-.25,-.01,.84),tuple(round(c,3) for c in ELBOW_R),tuple(round(c,3) for c in CUP_WRIST)]
SPEC["sockets"]=[{"name":"teacup","bone":"hand_R","position":tuple(round(c,3) for c in CUP_BASE)}]

def teacup():
    def place(obj):
        obj.location=CUP_BASE
        obj.rotation_mode="QUATERNION"
        obj.rotation_quaternion=CUP_Q
        obj.scale=Vector(obj.scale)*CUP_S
        return mark(obj,"socket_main")
    place(lathe("Teacup",[(z,r,r,0,0) for z,r in CUP],1,22,1))
    ring=lambda r,z,n:[(r*math.cos(2*math.pi*k/n),r*math.sin(2*math.pi*k/n),z) for k in range(n+1)]
    place(stroke("Cup rim",ring(.0703,.0835,20),.0052,3,5,1))
    place(stroke("Cup band",ring(.0612,.046,20),.0062,2,5,1))
    place(oval("Cup foot",(0,0,.004),(.034,.034,.008),3,detail=10))
    hl=CUP_Q.inverted()@CUP_H
    ang=math.atan2(hl.y,hl.x)
    d=Vector((math.cos(ang),math.sin(ang),0))
    place(stroke("Cup handle",[d*r+Vector((0,0,h)) for r,h in HANDLE],.0085,3,8,3))

def singing_hand():
    """Palm outside the handle; two fingers hook through the loop round its outer bar,
    the thumb presses on top of the handle (classic pinky-out teacup grip)."""
    a,hh,f=CUP_AXIS,CUP_H,CUP_F
    mark(oval("Palm",GRIP_PALM,(.05,.05,.06),0,detail=12),"hand_R")
    rb=.0123+.022
    for h,rad in ((.017,.022),(-.017,.021)):
        c=BAR+a*h
        pts=[GRIP_PALM+a*h*1.3+f*.02-hh*.012]
        pts+=[c+(hh*math.cos(t)+f*math.sin(t))*rb for t in (1.0,1.9,2.7)]
        mark(stroke("Finger",pts,[rad,rad,rad*.95,rad*.85],0,6,2),"hand_R")
        mark(oval("Finger pad",pts[-1],(rad*.95,rad*.95,rad*.95),0,detail=8),"hand_R")
    # Little finger flicked out below: the singer's flourish.
    lf=[GRIP_PALM-a*.04+f*.01,GRIP_PALM-a*.07+hh*.02+f*.02,GRIP_PALM-a*.085+hh*.055+f*.02]
    mark(stroke("Finger",lf,[.019,.017,.015],0,6,2),"hand_R")
    mark(oval("Finger pad",lf[-1],(.017,.017,.017),0,detail=8),"hand_R")
    topp=CUP_BASE+a*(.072*CUP_S)+hh*(.092*CUP_S)
    th=[GRIP_PALM+a*.035+f*.008,topp+a*.034+hh*.03,topp+a*.03-hh*.012]
    mark(stroke("Finger",th,[.024,.022,.019],0,6,2),"hand_R")
    mark(oval("Finger pad",th[-1],(.021,.021,.021),0,detail=8),"hand_R")

def arms():
    mark(stroke("Singing arm",[(-.25,-.01,.84),(-.38,-.12,.74),tuple(ELBOW_R),
                               tuple(ELBOW_R.lerp(CUP_WRIST,.5)+Vector((-.025,0,-.02))),CUP_WRIST],
                [.096,.088,.078,.068,.058],0,14,3),"arm_R")
    mark(stroke("Flourish arm",[(.25,-.01,.84),(.37,-.04,.75),(.46,-.09,.68),(.58,-.18,.75)],
                [.096,.087,.076,.062],0,14,3),"arm_L")
    hp=Vector((.615,-.205,.775))
    p=mark(oval("Palm",hp,(.058,.052,.036),0,detail=12),"hand_L")
    p.rotation_euler=(.25,-.35,-.6)
    d=Vector((.69,-.53,.40)).normalized()
    for spread in (-.6,0,.6):
        cs,sn=math.cos(spread),math.sin(spread)
        r=Vector((d.x*cs-d.y*sn,d.x*sn+d.y*cs,d.z))
        mid=hp+r*.05+Vector((0,0,.008))
        tip=hp+r*.088+Vector((0,0,.03))
        mark(stroke("Finger",[hp+r*.02,mid,tip],[.02,.018,.015],0,6,2),"hand_L")
        mark(oval("Finger pad",tip+r*.006,(.021,.021,.019),0,detail=8),"hand_L")

def lottie():
    shapes.PALETTES["lottie"]=SPEC["palette"]
    shapes.colors=shapes.palette("lottie")
    belly()
    legs()
    shawl()
    teacup()
    singing_hand()
    arms()
    hd=head()
    face(hd)
    return SPEC
