"""Ottilie Hush, great grey owl librarian and star-keeper. Authored in metres, Z up and -Y forward.

Built with the original cast helpers (lathe body, oval head and forms, tapered strokes) on the
approved S1 palette: tawny feathers, cream facial disc, indigo wrap, ochre specs/trim, shared ink.
"""
import math
import bpy
from mathutils import Vector
import mosshollow_chars as shapes
from mosshollow_chars import oval, stroke, lathe, eye
from mosshollow_town_feet import owl_talon
from mosshollow_town_feet_v3 import build_feet

SPEC = {
    "slug":"ottilie_hush", "tier":"SUPPORT", "template":"authored",
    # 0 tawny feathers, 1 facial disc / chest / chart paper, 2 indigo wrap + ribbon,
    # 3 specs, beak and trim, 4 ink, 5 deeper tawny for folded wings and tail (same hue, L 42%)
    "palette":["A9825E","EBD9BC","495F9B","BF965F","302431","8E6A4B"],
    "heightRelativeToWillow":1.2, "willowHeightMetres":1.865825,
    "spine":[.40,.70,1.08,1.36,2.05], "eyeZ":1.73,
    "arm":[(.27,.0,1.30),(.40,-.02,1.02),(.47,-.15,.84)],
    "arm_R":[(-.27,.02,1.30),(-.38,.06,1.00),(-.33,.13,.62)],
    "leg":[(.18,.03,.40),(.18,-.02,.24),(.18,-.08,.10)],
    "tailTip":(0,.47,.24), "mouth":(0,-.452,1.515,.040),
    "sockets":[{"name":"star_chart","bone":"hand_L","position":(.50,-.18,.84)}],
    "heightExcludedChains":["socket_main"],
    # look-review hooks (mosshollow_town_look.preview)
    "title":"Ottilie Hush", "subtitle":"Great grey owl · librarian and star-keeper",
    "headObject":"Head", "bodyObject":"Feather coat", "footRadius":.13, "silhouetteAngle":20,
}

# Pear-shaped coat: low full belly, soft sloping shoulders, short trunk.
PROFILE=[(.22,.15,.15,.05),(.32,.30,.27,.04),(.52,.41,.35,.03),(.72,.42,.36,.02),
         (.92,.39,.34,.01),(1.10,.34,.30,0),(1.27,.28,.26,-.01),(1.43,.20,.19,-.02)]
# The head group is authored around z 1.75 and lowered onto the shorter trunk at the end.
HEAD_DROP=.07

CLOSE_UP = {
    "Head", "Face", "Eye", "Eye glint", "Brow", "Pale chest",
    "Feathered ankle", "Hooked beak", "Half-moon spectacle rim",
    "Spectacle temple", "Spectacle bridge", "Crown tuft",
    "Indigo shoulder wrap", "Rolled star chart", "Haunch",
}

def mark(obj, role, face=""):
    obj["weight_chain"]=role
    if face: obj["face_role"]=face
    if not role.startswith("foot_") and obj.name.split(".")[0] not in CLOSE_UP and len(obj.data.polygons)>32:
        reduction=obj.modifiers.new("Support mesh density","DECIMATE")
        reduction.ratio=.55
    return obj

# Facial disc ellipsoid (centre y, z and radii); specs and brows are laid onto its surface.
DISC=(0,-.235,1.72,.42,.20,.29)

def on_disc(x,z,gap=0.):
    cx,cy,cz,rx,ry,rz=DISC
    u=1-((x-cx)/rx)**2-((z-cz)/rz)**2
    return cy-ry*math.sqrt(max(0,u))-gap

def body_radius(z,angle,clear=0.):
    """Distance from the coat axis to the lathe surface at height z in direction angle (0 = front)."""
    rings=[(z0,rx,ry,cy) for z0,rx,ry,cy in PROFILE]
    z=min(max(z,rings[0][0]),rings[-1][0])
    i=next(i for i in range(len(rings)-1) if rings[i+1][0]>=z)
    t=(z-rings[i][0])/(rings[i+1][0]-rings[i][0])
    rx=rings[i][1]+(rings[i+1][1]-rings[i][1])*t
    ry=rings[i][2]+(rings[i+1][2]-rings[i][2])*t
    cy=rings[i][3]+(rings[i+1][3]-rings[i][3])*t
    r=1/math.sqrt((math.sin(angle)/rx)**2+(math.cos(angle)/ry)**2)
    return r+clear,cy

def facial_disc():
    disc=mark(oval("Face",DISC[:3],DISC[3:],1,detail=20),"head")
    # Soft feathered edge: a gentle scallop on the rim only, no rings or plates.
    for v in disc.data.vertices:
        rim=max(0.,1-abs(v.co.y))**3
        a=math.atan2(v.co.z,v.co.x)
        k=1+.03*rim*math.cos(12*a)
        v.co.x*=k
        v.co.z*=k
        # Two soft lobes over the eyes: the crown feathers dip between them toward the beak.
        if v.co.z>0:
            v.co.z-=.18*v.co.z*math.exp(-(v.co.x/.24)**2)
    disc.data.update()
    return disc

def star_badge(name,centre,normal,outer,inner,depth,color):
    """Five-point star plate facing along normal, with a little thickness."""
    n=normal.normalized()
    u=n.cross(Vector((0,0,1)))
    if u.length<1e-4: u=Vector((1,0,0))
    u.normalize(); w=u.cross(n)
    ring=[]
    for j in range(10):
        a=math.pi/2+j*math.pi/5
        r=outer if j%2==0 else inner
        ring.append(u*(r*math.cos(a))+w*(r*math.sin(a)))
    front=[centre+p-n*depth*.5 for p in ring]; back=[centre+p+n*depth*.5 for p in ring]
    verts=front+back+[centre-n*depth*.8,centre+n*depth*.5]
    faces=[(j,(j+1)%10,20) for j in range(10)]+[(10+(j+1)%10,10+j,21) for j in range(10)]
    faces+=[(j,10+j,10+(j+1)%10,(j+1)%10) for j in range(10)]
    badge=mark(shapes.mesh(name,verts,faces,color),"torso")
    for f in badge.data.polygons: f.use_smooth=False
    return badge

def shoulder_wrap():
    # Narrow capelet: hugs the neck, flares over the shoulders and the tops of the wings,
    # dips a little at the front clasp. Indigo cloth with an ochre turned hem.
    sides=32
    rows=[0,.12,.30,.50,.70,.84,.90,1]
    def cloth(angle,t):
        front=(1+math.cos(angle))*.5
        z=1.385-.24*t-.035*t*front+.012*math.sin(3*angle)*t
        side=abs(math.sin(angle))
        r,cy=body_radius(z,angle,.022+.03*t+.045*side*t)
        neck=max(0.,.30-t)/.30
        r=r*(1-.22*neck)
        return Vector((r*math.sin(angle),cy-r*math.cos(angle),z))
    verts=[cloth(j*2*math.pi/sides,t) for t in rows for j in range(sides)]
    faces=[(r*sides+j,(r+1)*sides+j,(r+1)*sides+(j+1)%sides,r*sides+(j+1)%sides)
           for r in range(len(rows)-1) for j in range(sides)]
    wrap=mark(shapes.mesh("Indigo shoulder wrap",verts,faces,2),"torso")
    wrap.data.materials.append(shapes.colors[3])
    for f in wrap.data.polygons:
        f.material_index=int(f.index//sides==5)
    mod=wrap.modifiers.new("Wrap thickness","SOLIDIFY")
    mod.thickness=.014
    clasp=cloth(0,.42)
    star_badge("Star clasp",clasp+Vector((0,-.012,0)),Vector((0,-1,0)),.052,.022,.016,3)
    # A small embroidered star on the left front panel: she keeps the stars.
    a=.62
    p=cloth(a,.62)
    n=Vector((math.sin(a),-math.cos(a),0))
    star_badge("Embroidered star",p+n*.016,n,.030,.012,.003,1)
    for sign in (-1,1):
        mark(stroke("Clasp knot tail",[clasp+Vector((sign*.012,-.02,-.02)),clasp+Vector((sign*.035,-.03,-.075)),
              clasp+Vector((sign*.03,-.028,-.13))],[.018,.016,.008],2,6,3,(1,.5)),"torso")

def wings():
    for side,sign in (("L",1),("R",-1)):
        # Folded wing: one long form tucked into the body silhouette, tapering to the hip.
        w=mark(oval("Folded wing",(sign*.315,.07,.82),(.12,.26,.44),5,sign*.08,20),"arm_"+side)
        for v in w.data.vertices:
            # Narrow the lower tip and sweep it back like closed primaries.
            low=max(0.,-v.co.z)
            v.co.x*=1-.35*low
            v.co.y+=.35*low*low
        w.data.update()
        # Primary tips sweep back and down, meeting above the tail without crossing.
        mark(stroke("Primary tips",[(sign*.29,.20,.58),(sign*.19,.33,.44),(sign*.07,.40,.36)],
                    [.065,.045,.012],5,10,3,(1,.6)),"arm_"+side)
    # Left wing tip curls forward to carry the chart against the outer wing.
    mark(stroke("Carrying wing tip",[(.40,-.02,1.00),(.46,-.10,.90),(.475,-.155,.845)],
                [.085,.072,.058],5,10,4),"hand_L")
    for i in range(3):
        z=.815+i*.03
        mark(stroke("Wrapping primary",[(.452,-.13,z),(.475,-.21,z-.004),(.515,-.225,z-.004),
                    (.535,-.205,z+.002)],[.019,.020,.016,.008],5,6,2,caps=1),"hand_L")

def star_chart():
    cx,cy=.505,-.18
    # Rolled chart, slight forward lean, ochre end bands, indigo ribbon.
    rings=[(.50,.050),(.508,.056),(.522,.056),(.53,.052),(1.06,.052),(1.068,.056),(1.082,.056),(1.09,.050)]
    chart=mark(lathe("Rolled star chart",[(z,r,r,cx,cy) for z,r in rings],1,24,1),"socket_main")
    chart.data.materials.append(shapes.colors[3])
    for poly in chart.data.polygons:
        ring=poly.index//24
        poly.material_index=int(ring in (0,1,2,5,6))
    ribbon=[]
    for j in range(17):
        a=j*2*math.pi/16
        ribbon.append((cx+.058*math.sin(a),cy-.058*math.cos(a),.70+.008*math.sin(2*a)))
    mark(stroke("Chart ribbon",ribbon,.009,2,6,1),"socket_main")
    for sign in (-1,1):
        mark(stroke("Ribbon tail",[(cx+sign*.01,cy-.06,.70),(cx+sign*.03,cy-.075,.64),(cx+sign*.022,cy-.07,.585)],
                    [.010,.009,.004],2,6,3,(1,.45)),"socket_main")
    # Loose rolled end: the outer sheet peels away at the top and curls outward.
    us=[j/8 for j in range(9)]
    hs=[.93,.99,1.04,1.085]
    def sheet(u,z):
        a=-.9-2.1*u
        r=.052+.12*u*u*(z-.90)/.185
        return Vector((cx+r*math.cos(a),cy+r*math.sin(a),z))
    verts=[sheet(u,z) for z in hs for u in us]
    w=len(us)
    faces=[(r*w+j,r*w+j+1,(r+1)*w+j+1,(r+1)*w+j) for r in range(len(hs)-1) for j in range(w-1)]
    # Printed side faces in: the peeled sheet shows the indigo night chart with cream stars.
    flap=mark(shapes.mesh("Loose chart end",verts,faces,2),"socket_main")
    mod=flap.modifiers.new("Paper","SOLIDIFY")
    mod.thickness=.004
    # A small constellation inked on the exposed sheet (it is a star chart, not decoration).
    stars=[sheet(.55,1.015),sheet(.72,1.05),sheet(.88,.995),sheet(.70,.96)]
    out=lambda p:Vector((p.x-cx,p.y-cy,0)).normalized()*.004
    for p in stars:
        mark(oval("Chart star",p+out(p),(.011,.011,.011),1,detail=6),"socket_main")
    mark(stroke("Constellation line",[p+out(p) for p in stars[:3]],.0026,1,4,2,caps=1),"socket_main")

def ottilie_hush():
    shapes.PALETTES["ottilie_hush"]=SPEC["palette"]
    shapes.colors=shapes.palette("ottilie_hush")
    mark(lathe("Feather coat",[(z,rx,ry,0,cy) for z,rx,ry,cy in PROFILE],0,28),"torso")
    chest=mark(oval("Pale chest",(0,-.215,.86),(.28,.15,.38),1,detail=16),"torso")
    # Soft scalloped lower edge, like the tips of breast feathers.
    for v in chest.data.vertices:
        v.co.z-=.10*max(0.,-v.co.z)**2*(1+math.cos(4*math.pi*v.co.x))
    chest.data.update()
    # Short layered tail fan at the back, angled down.
    # Short tail fan below the wing tips: three soft feather points, angled back so it shows in profile.
    t=mark(oval("Tail fan",(0,.42,.33),(.13,.035,.15),5,detail=16),"tail")
    for v in t.data.vertices:
        low=max(0.,-v.co.z)
        v.co.x*=1+.35*low
        v.co.z-=.16*low*low*(1+math.cos(3*math.pi*v.co.x))
    t.rotation_euler=(1.05,0,0)
    for side,sign in (("L",1),("R",-1)):
        x=sign*.18
        mark(oval("Haunch",(x,.01,.24),(.145,.155,.175),0,sign*.08),"leg_"+side)
        build_feet("ottilie_hush", mark, side, sign, x=x, y=-.015, z0=0.0, s=1.0)
    head=mark(oval("Head",(0,-.02,1.75),(.50,.41,.36),0,detail=24),"head")
    # Round, slightly broad dome; two short soft feather tufts swept out from the crown corners.
    for v in head.data.vertices:
        if v.co.z>0:
            v.co.z-=.10*v.co.z**4*math.exp(-(v.co.x/.45)**2)
    head.data.update()
    for side,sign in (("L",1),("R",-1)):
        # Feathery, swept out and back (not upright points), with a soft rounded tip.
        mark(stroke("Crown tuft",[(sign*.22,-.02,2.03),(sign*.34,.03,2.085),(sign*.45,.09,2.10),(sign*.50,.13,2.085)],
                    [.080,.058,.034,.016],0,10,3,(1,.6)),"head")
    facial_disc()
    for side,sign in (("L",1),("R",-1)):
        x=sign*.205
        before=set(bpy.context.scene.objects)
        eye(x,on_disc(x,1.80,-.034),1.80,1.35)
        for obj in set(bpy.context.scene.objects)-before:
            mark(obj,"head",("Glint_" if obj.name.startswith("Eye glint") else "Eye_")+side)
        # Soft, kind brows: inner end lifted a touch, gentle arc, outer end falls away.
        brow=[(sign*.135,on_disc(.135,1.945,.012),1.945),(sign*.205,on_disc(.205,1.95,.008),1.95),
              (sign*.28,on_disc(.28,1.905,.008),1.905)]
        mark(stroke("Brow",brow,[.009,.016,.006],4,6,3),"head","Brow_"+side)
    # Short hooked beak, low on the disc.
    mark(stroke("Hooked beak",[(0,-.40,1.672),(0,-.465,1.640),(0,-.482,1.600),(0,-.462,1.566)],
                [.043,.034,.019,.004],3,10,3,(1,.82)),"head")
    # Half-moon reading specs: flat top just under the eyes, lower half-rim, on the disc.
    for sign in (-1,1):
        cx,top,r=sign*.205,1.772,.092
        rim=[]
        for j in range(19):
            a=math.pi*j/18
            x=cx+r*math.cos(a)
            z=top-r*.82*math.sin(a)
            rim.append((x,on_disc(x,z,.022),z))
        for j in range(1,6):
            x=cx-r+2*r*j/6
            rim.append((x,on_disc(x,top,.022),top))
        rim.append(rim[0])
        mark(stroke("Half-moon spectacle rim",rim,.0085,3,6,1),"head")
        mark(stroke("Spectacle temple",[(sign*.297,on_disc(.297,top,.02),top),(sign*.40,-.15,1.78),
                    (sign*.46,-.04,1.79)],.0085,3,6,3),"head")
    mark(stroke("Spectacle bridge",[(-.113,on_disc(.113,1.772,.022),1.772),(0,on_disc(0,1.752,.030),1.752),
                (.113,on_disc(.113,1.772,.022),1.772)],.0085,3,6,3),"head")
    for obj in bpy.context.scene.objects:
        if obj.get("weight_chain")=="head":
            obj.location.z-=HEAD_DROP
    shoulder_wrap()
    wings()
    star_chart()
    return SPEC
