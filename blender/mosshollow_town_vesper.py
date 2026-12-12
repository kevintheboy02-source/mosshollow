"""Vesper, the Mosshollow glassblower (fire salamander). Unrigged look in the authored approval pose.
Metres-ish authoring units, Z up, face toward -Y; the look stage scales her to 1.05 x Willow."""
import math
import bpy
from mathutils import Vector
import mosshollow_chars as shapes
from mosshollow_chars import eye, lathe, oval, stroke, block
from mosshollow_town_feet import amphibian_splay
from mosshollow_town_feet_v3 import build_feet

GRIP=Vector((-.372,-.288,1.0))
# From the grip toward the hot glass end: up and out to her right side, mouthpiece low in front.
PIPE_DIR=Vector((-.48,.10,.87)).normalized()

SPEC = {
    "slug":"vesper", "template":"authored", "tier":"SUPPORT",
    "title":"Vesper", "subtitle":"Fire salamander \u00b7 glassblower", "silLabel":"Vesper \u00b7 55\u00b0",
    # main mauve-plum, cream, ember cloth, leather, ink, +5 spot yellow
    "palette":["7A5566","F0DCC0","D9692E","9C6B48","302431","E9B949"],
    "heightRelativeToWillow":1.05, "willowHeightMetres":1.865825,
    "spine":[.38,.62,.98,1.29,1.86], "eyeZ":1.64, "bodyObject":"Salamander body",
    "heightExcludedChains":["socket_main"], "footRadius":.135, "silhouetteAngle":55,
    "arm":[(.22,-.02,1.17),(.33,-.05,1.0),(.37,-.13,.80)],
    "arm_R":[(-.22,-.02,1.17),(-.37,-.08,1.0),(-.37,-.25,.99)],
    "leg":[(.18,.0,.38),(.18,-.03,.22),(.18,-.09,.09)],
    "tailTip":(.80,.74,.16), "mouth":(0,-.352,1.44,.2),
    "sockets":[{"name":"blowpipe","bone":"hand_R","position":tuple(GRIP)}],
}

# z, rx, ry, cy : a long soft torso, widest at the hips, tapering into the neck.
PROFILE=[(.22,.14,.13,.04),(.33,.27,.24,.04),(.50,.31,.27,.03),(.70,.30,.26,.02),
         (.92,.275,.24,.0),(1.12,.24,.21,-.02),(1.28,.19,.18,-.035),(1.40,.13,.13,-.045)]

CLOSE_UP={"Head","Cream muzzle","Smile","Eye","Eye glint","Pale chest","Nostril","Brow",
          "Salamander body","Haunch","Resting forelimb","Pipe forelimb",
          "Salamander paw","Fingertip","Tapering tail","Yellow spot","Wrapping finger",
          "Leather apron","Ember belt","Ember neck loop"}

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

# ---------------------------------------------------------------- surface sampling
def hit(targets, origin, direction):
    """Nearest world-space hit (point, normal) on the evaluated targets, or None."""
    bpy.context.view_layer.update()
    deps=bpy.context.evaluated_depsgraph_get()
    direction=Vector(direction).normalized()
    best=None
    for o in targets:
        mw=o.matrix_world; inv=mw.inverted()
        ok,loc,nor,_=o.ray_cast(inv@Vector(origin),(inv.to_3x3()@direction).normalized(),depsgraph=deps)
        if ok:
            w=mw@loc
            d=(w-Vector(origin)).length
            if best is None or d<best[0]:
                best=(d,w,(inv.transposed().to_3x3()@nor).normalized())
    return None if best is None else (best[1],best[2])

def front_point(target, x, z):
    """Point on the target seen straight from the front (-Y)."""
    return hit([target],(x,-2,z),(0,1,0))[0]

def spot(targets, inner, outward, rx, rz, spin=0, seed=0, height=.009, role="torso"):
    """A real marking: an irregular yellow patch draped onto the skin, its rim tucked under."""
    outward=Vector(outward).normalized()
    h=hit(targets,Vector(inner)+outward*1.5,-outward)
    if h is None: return None
    c,n=h
    u=Vector((0,0,1)).cross(n)
    if u.length<1e-3: u=Vector((1,0,0)).cross(n)
    u.normalize(); v=n.cross(u)
    cs,sn=math.cos(spin),math.sin(spin)
    u,v=u*cs+v*sn,v*cs-u*sn
    S=12; rings=(.55,1.0)
    p1,p2=1.3+seed*2.1,.4+seed*1.7
    verts=[c+n*height]; faces=[]
    for r in rings:
        for j in range(S):
            th=2*math.pi*j/S
            w=1+.17*math.sin(2*th+p1)+.09*math.sin(3*th+p2)
            p=c+(u*math.cos(th)*rx+v*math.sin(th)*rz)*r*w
            g=hit(targets,p+n*.12,-n)
            s,ns=(g if g and (g[0]-p).length<.08 else (p,n))
            lift=-.003+(height+.003)*max(0,1-r*r)**.6
            verts.append(s+ns*lift)
    verts.append(c-n*.03)
    bottom=len(verts)-1
    for j in range(S):
        faces.append((0,1+j,1+(j+1)%S))
    for k in range(len(rings)-1):
        a=1+k*S; b=a+S
        for j in range(S):
            faces.append((a+j,b+j,b+(j+1)%S,a+(j+1)%S))
    last=1+(len(rings)-1)*S
    for j in range(S):
        faces.append((bottom,last+(j+1)%S,last+j))
    return mark(shapes.mesh("Yellow spot",[tuple(p) for p in verts],faces,5),role)

# ---------------------------------------------------------------- wardrobe
def apron():
    radii=shapes.catmull([Vector((z,rx,ry)) for z,rx,ry,_ in PROFILE],3)
    centres=shapes.catmull([Vector((0,cy,0)) for _,_,_,cy in PROFILE],3)
    top,drop=1.12,.73
    def cloth(u,t):
        half=.80+.50*t+.30*math.sin(math.pi*t)
        a=u*half
        z=top-drop*t-.026*u*u+.018*math.sin(a*2+.25)*t*t
        i=next(i for i in range(len(radii)-1) if radii[i+1].x>=z)
        mix=(z-radii[i].x)/(radii[i+1].x-radii[i].x)
        r=radii[i].lerp(radii[i+1],mix)
        cy=centres[i].lerp(centres[i+1],mix).y
        fold=.016+.010*t+.008*t*t*math.cos(5*a)
        return Vector(((r.y+fold)*math.sin(a),cy-(r.z+fold)*math.cos(a),z))
    us=[j/8 for j in range(-8,9)]
    ts=[0,.06,.18,.34,.50,.64,.77,.86,.90,.94,1]
    verts=[cloth(u,t) for t in ts for u in us]
    w=len(us)
    faces=[(r*w+j,(r+1)*w+j,(r+1)*w+j+1,r*w+j+1) for r in range(len(ts)-1) for j in range(w-1)]
    leather=mark(shapes.mesh("Leather apron",verts,faces,3),"torso")
    leather.data.materials.append(shapes.colors[2])
    # One ember hem band near the bottom edge.
    for f in leather.data.polygons: f.material_index=int(f.index//(w-1)==8)
    mod=leather.modifiers.new("Thick leather","SOLIDIFY")
    mod.thickness=.013
    # Ember neck loop from both bib corners round the back of the neck.
    cl,cr=cloth(1,.01),cloth(-1,.01)
    loop=[cl]+[surface(a,z,.022) for a,z in ((.98,1.21),(1.55,1.29),(2.3,1.325),(math.pi,1.335))]
    loop+=[surface(-a,z,.022) for a,z in ((2.3,1.325),(1.55,1.29),(.98,1.21))]+[cr]
    mark(stroke("Ember neck loop",loop,.017,2,8,3,(1,.6)),"torso")
    # Bib pocket on her left, following the apron front.
    a=.34; z=.60
    p=surface(a,z,.05)
    pocket=mark(block("Apron pocket",p,(.165,.03,.13),3,.018),"torso")
    pocket.rotation_euler.z=a
    n=Vector((math.sin(a),-math.cos(a),0)); t=Vector((math.cos(a),math.sin(a),0))
    mark(stroke("Pocket ember hem",[p+n*.017-t*.075+Vector((0,0,.052)),p+n*.017+t*.075+Vector((0,0,.052))],
                .0075,2,6,1),"torso")
    for j in range(6):
        q=p+n*.017+t*(-.064+j*.0256)-Vector((0,0,.058))
        mark(stroke("Pocket stitch",[q,q+t*.012],.0032,1,4,1),"torso")
    # A cream rag tucked in the pocket.
    rag=mark(oval("Polishing rag",p+n*.004-t*.035+Vector((0,0,.075)),(.035,.016,.04),1,.3,10),"torso")

def belt():
    """Ember work belt over the apron, closing on a yellow buckle at the front."""
    def gap(a):
        a=abs((a+math.pi)%(2*math.pi)-math.pi)
        return .02+.034*max(0,min(1,(1.45-a)/.3))
    z=.80
    pts=[surface(a,z,gap(a)) for a in (2*math.pi*j/20 for j in range(21))]
    mark(stroke("Ember belt",pts,.028,2,8,2,(1.2,.42),caps=0),"torso")
    p=surface(0,z,.074)
    mark(block("Yellow buckle",p,(.10,.022,.088),5,.014),"torso")
    mark(block("Buckle slot",p+Vector((0,-.011,0)),(.05,.006,.04),3,.006),"torso")

def tongs():
    """Iron tongs tucked through the belt on her left hip, behind the arm, handles up, jaws down."""
    a=1.85
    for k in (-1,1):
        da=k*.055
        pts=[surface(a+da*1.15,z,.03) for z in (.95,.86,.76)]+[surface(a+da*.25,.62,.03),
             surface(a+k*.02,.55,.032),surface(a+k*.07,.48,.036)]
        mark(stroke("Iron tong arm",pts,[.014,.014,.014,.014,.013,.011],4,8,3),"torso")
        mark(stroke("Tong handle wrap",[surface(a+da*1.15,.955,.033),surface(a+da*1.12,.88,.033)],
                    .02,3,8,1),"torso")
    mark(oval("Tong pivot",surface(a,.60,.045),(.02,.02,.02),4,detail=10),"torso")

def blowpipe():
    d=PIPE_DIR
    upper=GRIP-d*.40          # mouthpiece end, low in front of the apron
    lower=GRIP+d*.80          # hot end, up beside her head
    mark(stroke("Iron blowpipe",[upper,lower],[.016,.015],4,10,1),"socket_main")
    mark(stroke("Mouthpiece",[upper-d*.005,upper+d*.035],[.023,.023],5,10,1),"socket_main")
    mark(stroke("Leather pipe sleeve",[GRIP-d*.13,GRIP+d*.13],[.024,.024],3,12,1),"socket_main")
    # Hot glass: an ember gather glowing at the far end.
    glow=shapes.colors[2].copy()
    glow.name="Vesper hot glass"
    bsdf=glow.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value=(*shapes.srgb("E0682A"),1)
    bsdf.inputs["Emission Color"].default_value=(*shapes.srgb("E8642A"),1)
    bsdf.inputs["Emission Strength"].default_value=.9
    neck=mark(stroke("Hot glass neck",[lower-d*.01,lower+d*.045],[.02,.034],2,12,1),"socket_main")
    bulb=mark(oval("Glowing glass bulb",lower+d*.11,(.076,.076,.08),2,0,20),"socket_main")
    for o in (neck,bulb): o.data.materials[0]=glow
    core=shapes.colors[5].copy(); core.name="Vesper glass core"
    b=core.node_tree.nodes.get("Principled BSDF")
    b.inputs["Emission Color"].default_value=(*shapes.srgb("FFE08A"),1)
    b.inputs["Emission Strength"].default_value=1.2
    hl=mark(oval("Glass highlight",lower+d*.11+Vector((.024,-.06,.03)),(.017,.009,.021),5,0,10),"socket_main")
    hl.data.materials[0]=core

def gripping_fingers(grip,d):
    ref=Vector((0,0,1)) if abs(d.z)<.9 else Vector((1,0,0))
    u=d.cross(ref).normalized(); v=d.cross(u).normalized()
    for k in (-1,0,1):
        c=grip+d*(k*.034)
        pts=[c+(u*math.cos(t)+v*math.sin(t))*.034 for t in (-.6,.5,1.5,2.5)]
        mark(stroke("Wrapping finger",pts,[.02,.022,.02,.015],0,10,2,caps=2),"hand_R")

# ---------------------------------------------------------------- body
def tail():
    knots=[(0,.12,.50),(.02,.36,.33),(.10,.58,.15),(.27,.78,.085),(.48,.87,.085),(.66,.84,.12),(.80,.74,.16)]
    t=mark(stroke("Tapering tail",knots,[.15,.13,.10,.078,.057,.035,.008],0,12,4,(1.15,.85)),"tail")
    return t,knots

def vesper():
    shapes.PALETTES["vesper"]=SPEC["palette"]
    shapes.colors=shapes.palette("vesper")
    body=mark(lathe("Salamander body",[(z,rx,ry,0,cy) for z,rx,ry,cy in PROFILE],0,24),"torso")
    # (The cream throat sits under the head shadow and was invisible: dropped for budget.)
    tail_obj,knots=tail()
    haunches=[];arms=[]
    for side,sign in (("L",1),("R",-1)):
        x=sign*.18
        haunches.append(mark(oval("Haunch",(x,-.01,.245),(.14,.165,.185),0,sign*.08),"leg_"+side))
        build_feet("vesper", mark, side, sign, x=x, y=-.015, z0=0.0, s=1.0)
    apron()
    belt()
    tongs()
    # Arms: tapered tubes sunk into the shoulders.
    arms.append(mark(stroke("Resting forelimb",[(.21,-.02,1.19),(.31,-.04,1.04),(.355,-.08,.90),(.37,-.13,.80)],
                [.10,.09,.078,.066],0,12,3),"arm_L"))
    mark(oval("Salamander paw",(.375,-.15,.775),(.074,.07,.078),0,.1,16),"hand_L")
    for k in (-1,0,1):
        f=mark(oval("Fingertip",(.375+k*.036,-.205,.735-.008*abs(k)),(.026,.026,.03),0,detail=10),"hand_L")
        f.rotation_euler.z=k*.3
    arms.append(mark(stroke("Pipe forelimb",[(-.21,-.02,1.19),(-.33,-.06,1.07),(-.38,-.12,.98),(-.36,-.235,.985)],
                [.10,.09,.078,.068],0,12,3),"arm_R"))
    blowpipe()
    mark(oval("Salamander paw",GRIP+Vector((.03,.032,-.006)),(.072,.068,.074),0,-.1,16),"hand_R")
    gripping_fingers(GRIP,PIPE_DIR)
    # Head: round and broad, a little flat on top, with a wide cream jaw.
    # Head: broad and round, clearly flattened on top like a salamander's, widest at the jaw.
    head=mark(oval("Head",(0,-.05,1.575),(.385,.33,.345),0,detail=24),"head")
    for v in head.data.vertices:
        if v.co.z>.15: v.co.z=.15+(v.co.z-.15)*.66
        v.co.x*=1+.04*math.exp(-((v.co.z+.15)/.45)**2)
        v.co.y*=1-.04*max(0,v.co.z)
    head.data.update()
    # Wide soft cream lower face: one broad shallow pad sunk into the head, its flat top edge
    # below the eyes and its sides melting back into the head; the chin rounds under.
    muzzle=mark(oval("Cream muzzle",(0,-.13,1.42),(.33,.235,.15),1,detail=16),"head")
    for v in muzzle.data.vertices:
        if v.co.z>0: v.co.z*=.80+.45*v.co.x*v.co.x   # top edge nearly level, corners up
        else: v.co.y*=1-.22*(-v.co.z)**1.5             # chin rounds back under, no jutting lip
    muzzle.data.update()
    # Broad flat salamander smile laid along the cream's top edge (hides the seam), corners lifting.
    def edge(sx):
        z=1.56
        while z>1.30:
            m=hit([muzzle],(sx,-2,z),(0,1,0)); h=hit([head],(sx,-2,z),(0,1,0))
            if m and (h is None or m[0].y<h[0].y-.002): return z
            z-=.004
        return 1.40
    smile=[]
    xs=(-.20,-.15,-.10,-.05,0,.05,.10,.15,.20)
    for sx in xs:
        sz=edge(sx)-.004+.022*(abs(sx)/.20)**3
        p,n=hit([muzzle,head],(sx,-2,sz),(0,1,0))
        smile.append(p+n*.004)
    mark(stroke("Smile",smile,[.005,.008,.0105,.0115,.012,.0115,.0105,.008,.005],4,8,3,(1,.8)),"head")
    up=Vector((0,0,1))
    for side,sign in (("L",1),("R",-1)):
        # Big tall-oval eyes set wide, each turned to follow the round head surface.
        x,z,s=sign*.188,1.632,1.72
        p,n=hit([head],(x,-2,z),(0,1,0))
        n=(n+Vector((0,-.6,0))).normalized()
        q=Vector((0,-1,0)).rotation_difference(n)
        size=Vector((.047*s,.022*s,.063*s))
        c=p-n*(size.y*.35)
        e=oval("Eye",c,tuple(size),4,detail=16)
        g=oval("Eye glint",c+q@Vector((-.30*size.x,-size.y*.86,.38*size.z)),(.013*s,.005*s,.016*s),1,detail=12)
        for o in (e,g):
            o.rotation_mode="QUATERNION"; o.rotation_quaternion=q
        mark(e,"head","Eye_"+side); mark(g,"head","Glint_"+side)
        brow=[front_point(head,sign*bx,bz)+Vector((0,-.004,0)) for bx,bz in ((.095,1.758),(.17,1.775),(.235,1.755))]
        mark(stroke("Brow",brow,[.010,.017,.007],4,8,3),"head","Brow_"+side)
        nn=front_point(head,sign*.05,1.535)
        mark(oval("Nostril",nn+Vector((0,.004,0)),(.016,.009,.011),4,detail=10),"head")
    # Real markings: paired gland patches behind the eyes, then irregular back, limb and tail spots.
    H=(0,-.05,1.575)
    for sign in (-1,1):
        spot([head],H,(sign*.62,.30,.72),.10,.055,sign*.5,1+sign,.011,"head")
    spot([head],H,(0,.75,.66),.055,.045,.2,5,.009,"head")
    for a,z,rx,rz,s in ((2.55,1.10,.07,.055,0),(-2.45,.98,.08,.06,1),(3.0,.66,.075,.06,2),
                        (2.05,.58,.06,.05,3),(-2.0,.52,.065,.05,4),(-1.75,1.12,.05,.04,5)):
        rxz=ring_at(z)
        spot([body],(0,rxz[2],z),(math.sin(a),-math.cos(a),0),rx,rz,s*.7,s,.009,"torso")
    for side,(arm,hn) in zip(("L","R"),zip(arms,haunches)):
        sign=1 if side=="L" else -1
        spot([arm],(sign*.27,-.03,1.10),(sign*.8,.35,.45),.045,.035,.4,7+sign,.008,"arm_"+side)
        spot([hn],(sign*.18,-.01,.245),(sign*.85,.35,.2),.055,.045,.9,9+sign,.008,"leg_"+side)
    path=shapes.catmull([Vector(k) for k in knots],8)
    for i,(f,rx,rz,side) in enumerate(((.18,.07,.05,1),(.34,.06,.045,-1),(.50,.05,.04,1),(.64,.045,.035,-1),(.78,.032,.026,1))):
        c=path[int(f*(len(path)-1))]
        nxt=path[min(len(path)-1,int(f*(len(path)-1))+2)]
        tang=(nxt-c).normalized()
        side_v=tang.cross(Vector((0,0,1))).normalized()*side
        spot([tail_obj],c,(side_v*.6+Vector((0,0,.8))),rx,rz,.3*side,12+i,.008,"tail")
    return SPEC
