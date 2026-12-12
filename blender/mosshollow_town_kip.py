"""Kip, the Mosshollow courier (kingfisher). Unrigged look in the authored approval pose.
Metres-ish authoring units, Z up, face toward -Y; the look stage scales him to 0.55 x Willow."""
import math
import bpy
from mathutils import Matrix, Vector
import mosshollow_chars as shapes
from mosshollow_chars import eye, lathe, oval, stroke, block
from mosshollow_town_feet import clay_mat, perching_bird
from mosshollow_town_feet_v3 import build_feet

# Palette slots: 0 kingfisher blue, 1 cream, 2 electric teal, 3 leather, 4 ink, 5 chest orange.
BLUE, CREAM, TEAL, LEATHER, INK, ORANGE = range(6)

GRIP = (-.485, -.175, .785)

SPEC = {
    "slug":"kip", "template":"authored", "tier":"SUPPORT",
    "title":"Kip", "subtitle":"Kingfisher · courier", "silLabel":"Kip · 60°",
    "palette":["4A82BE","F2E3CB","22A6B3","A0694A","302431","E0904E"],
    "heightRelativeToWillow":.55, "willowHeightMetres":1.865825,
    "spine":[.36,.62,.95,1.19,1.87], "eyeZ":1.415, "bodyObject":"Feather coat",
    "heightExcludedChains":["socket_main"], "footRadius":.135, "silhouetteAngle":60,
    "arm":[(.27,.02,1.06),(.33,.06,.85),(.29,.15,.58)],
    "arm_R":[(-.25,.01,1.05),(-.41,-.03,.90),(-.485,-.175,.785)],
    "leg":[(.145,.025,.36),(.15,.0,.20),(.15,-.06,.08)],
    "tailTip":(0,.53,.28), "mouth":(0,-.39,1.33,.045),
    "sockets":[{"name":"mail_pouch","bone":"hand_R","position":GRIP}],
}

# z, rx, ry, cy : compact round kingfisher body with a sturdy neck base.
PROFILE=[(.20,.13,.13,.04),(.30,.255,.235,.035),(.46,.33,.295,.02),(.64,.348,.31,.0),
         (.82,.335,.295,-.015),(1.00,.30,.265,-.03),(1.14,.25,.225,-.042),(1.24,.18,.17,-.05)]

HEAD_C=Vector((0,-.055,1.43)); HEAD_R=(.41,.345,.315)

CLOSE_UP={"Head","Face","Orange chest","Eye","Eye glint","Brow",
          # Silhouette forms keep their full smooth density (decimation facets them).
          "Feather coat","Folded wing","Folded primaries","Wing shoulder","Courier wing",
          "Wing hand","Short shank","Courier cap crown","Cap visor","Upper beak","Lower beak",
          "Mail pouch","Pouch flap","Peeking letter","Tail feather"}

def mark(obj, role, face=""):
    obj["weight_chain"]=role
    if face: obj["face_role"]=face
    if not role.startswith("foot_") and obj.name.split(".")[0] not in CLOSE_UP and len(obj.data.polygons)>32:
        reduction=obj.modifiers.new("Support mesh density","DECIMATE")
        reduction.ratio=.3
    return obj

def polish(obj):
    mod=obj.modifiers.new("Close-up subdivision","SUBSURF")
    mod.levels=mod.render_levels=1
    return obj

def head_front(x,z,gap=0.):
    """Front (-Y) surface of the head ellipsoid at (x, z), pushed out by gap."""
    u=1-(x/HEAD_R[0])**2-((z-HEAD_C.z)/HEAD_R[2])**2
    return HEAD_C.y-HEAD_R[1]*math.sqrt(max(0,u))-gap

# ------------------------------------------------------------------ courier cap
# Built in a clean local frame centered on the cap base, then tilted gently back
# so the forehead and brows have open breathing room.
CAP_PIVOT=Vector((0,-.042,1.656))
CAP_TILT=.19  # jaunty backward tilt (+X rotation lifts front above brows)
CAP_XFORM=Matrix.Translation(CAP_PIVOT) @ Matrix.Rotation(CAP_TILT,4,"X")

def apply_xform(obj, mat):
    obj.data.transform(mat)
    obj.data.update()
    return obj

def courier_cap():
    # Tailored peaked courier cap: hugs upper crown, sleek flat-domed top.
    rings=[
        (-.040,.308,.260,0,0),
        (.000,.328,.280,0,-.004),
        (.042,.325,.278,0,-.008),
        (.105,.332,.286,0,-.012),
        (.162,.318,.276,0,-.012),
        (.196,.260,.228,0,-.010),
        (.216,.150,.134,0,-.008),
        (.224,.020,.020,0,-.006),
    ]
    crown=mark(lathe("Courier cap crown",rings,TEAL,32,2),"head")
    apply_xform(crown,CAP_XFORM)

    # Snug leather hat band at the lower rim.
    band=[
        (-.010,.334,.285,0,-.004),
        (.002,.344,.295,0,-.005),
        (.044,.341,.292,0,-.007),
        (.054,.332,.284,0,-.008),
    ]
    band_obj=mark(lathe("Leather cap band",band,LEATHER,32,1),"head")
    apply_xform(band_obj,CAP_XFORM)

    # Curved peaked visor: crisp clay brim sweeping forward above the brows.
    visor=mark(oval("Cap visor",(0,-.270,.008),(.265,.185,.028),LEATHER,detail=22),"head")
    for v in visor.data.vertices:
        front=max(0.,-v.co.y)
        # Gentle saddle arch on outer edges, staying high enough to reveal the brows.
        v.co.z-=.28*v.co.x*v.co.x*front + .04*front*front
        if v.co.y>0:
            v.co.x*=.82
    visor.data.update()
    bpy.context.view_layer.update()
    m_local=visor.matrix_world.copy()
    visor.location=(0,0,0); visor.rotation_euler=(0,0,0); visor.scale=(1,1,1)
    apply_xform(visor,CAP_XFORM @ m_local)

    # Crisp courier envelope badge on the front of the teal crown above the band.
    badge_y=-.295
    badge_z=.108
    badge=mark(block("Envelope badge",(0,badge_y,badge_z),(.116,.024,.074),CREAM,.009),"head")
    badge.rotation_euler.x=.06
    bpy.context.view_layer.update()
    bm=badge.matrix_world.copy()
    badge.location=(0,0,0); badge.rotation_euler=(0,0,0); badge.scale=(1,1,1)
    apply_xform(badge,CAP_XFORM @ bm)

    fold_local=[Vector((-.049,badge_y-.013,badge_z+.027)),
                Vector((0,badge_y-.015,badge_z-.004)),
                Vector((.049,badge_y-.013,badge_z+.027))]
    mark(stroke("Badge fold",[CAP_XFORM @ p for p in fold_local],.0055,INK,6,2),"head")
    mark(oval("Badge seal",CAP_XFORM @ Vector((0,badge_y-.016,badge_z-.004)),(.014,.008,.014),ORANGE,detail=10),"head")

    # Small teal top button.
    mark(oval("Cap button",CAP_XFORM @ Vector((0,-.006,.227)),(.034,.034,.018),TEAL,detail=12),"head")

# ------------------------------------------------------------------ mail pouch
def mail_pouch():
    # Chunky leather courier satchel carried by its top handle, angled slightly
    # outward so front flap, peeking letter, and depth all read clearly.
    yaw=.26
    c=Vector((GRIP[0],GRIP[1],.535))
    M=Matrix.Translation(c) @ Matrix.Rotation(yaw,4,"Z")

    def place_block(name, local_pos, size, color, bevel, rot=(0,0,0), role="socket_main"):
        obj=mark(block(name,(0,0,0),size,color,bevel),role)
        obj.rotation_euler=rot
        bpy.context.view_layer.update()
        lm=Matrix.Translation(local_pos) @ obj.matrix_world.copy()
        obj.rotation_euler=(0,0,0)
        return apply_xform(obj, M @ lm)

    # Full rounded leather pouch body.
    pouch=mark(block("Mail pouch",(0,0,0),(.28,.125,.225),LEATHER,.042),"socket_main")
    for v in pouch.data.vertices:
        f=1-min(1,abs(v.co.z)/.112)
        v.co.y-=.020*max(0,-v.co.y/.062)*f
        v.co.x*=1+.07*max(0,-v.co.z/.112)
    apply_xform(pouch,M)

    # Tapered front flap with clean clay thickness.
    flap=mark(block("Pouch flap",(0,0,0),(.292,.028,.125),LEATHER,.014),"socket_main")
    for v in flap.data.vertices:
        if v.co.z<0:
            v.co.x*=1-.34*min(1,-v.co.z/.062)
    flap.rotation_euler.x=-.12
    bpy.context.view_layer.update()
    fm=Matrix.Translation((0,-.068,.055)) @ flap.matrix_world.copy()
    flap.rotation_euler=(0,0,0)
    apply_xform(flap, M @ fm)

    # Five chunky cream running stitches along the upper flap edge.
    for j in range(5):
        x=-.088+j*.044
        p0=M @ Vector((x,-.086,.094))
        p1=M @ Vector((x,-.086,.076))
        mark(stroke("Flap stitch",[p0,p1],.005,CREAM,5,1),"socket_main")

    # Electric-teal oval clasp button on the flap tip.
    clasp=mark(oval("Teal clasp",(0,0,0),(.032,.015,.032),TEAL,detail=12),"socket_main")
    clasp.scale=(.032,.015,.032)
    bpy.context.view_layer.update()
    cm=Matrix.Translation((0,-.084,-.002)) @ clasp.matrix_world.copy()
    clasp.scale=(1,1,1)
    apply_xform(clasp, M @ cm)

    # Big readable cream letter peeking cleanly IN FRONT of the handle (no clipping!).
    letter=mark(block("Peeking letter",(0,0,0),(.185,.016,.132),CREAM,.007),"socket_main")
    letter.rotation_euler=(-.04,-.24,0)
    bpy.context.view_layer.update()
    lm=Matrix.Translation((-.028,-.024,.132)) @ letter.matrix_world.copy()
    letter.rotation_euler=(0,0,0)
    apply_xform(letter, M @ lm)

    Lmat=M @ lm
    fold=[Lmat @ Vector((-.082,-.010,.054)),
          Lmat @ Vector((0,-.011,.004)),
          Lmat @ Vector((.082,-.010,.054))]
    mark(stroke("Letter fold",fold,.0065,INK,6,2),"socket_main")
    mark(oval("Wax seal",Lmat @ Vector((0,-.013,.005)),(.021,.010,.021),ORANGE,detail=12),"socket_main")

    # Sturdy leather carry handle anchored behind the letter mouth, arcing cleanly into GRIP.
    gx,gy,gz=GRIP
    local_grip=M.inverted() @ Vector(GRIP)
    h_pts=[
        M @ Vector((-.108,.024,.092)),
        M @ Vector((-.102,.024,.175)),
        M @ Vector((-.048,local_grip.y+.006,local_grip.z-.005)),
        Vector((gx,gy,gz)),
        M @ Vector((.048,local_grip.y+.006,local_grip.z-.005)),
        M @ Vector((.102,.024,.175)),
        M @ Vector((.108,.024,.092)),
    ]
    mark(stroke("Leather handle",h_pts,.017,LEATHER,10,3),"socket_main")
    for sign in (-1,1):
        mark(oval("Handle rivet",M @ Vector((sign*.108,.024,.096)),(.016,.016,.016),TEAL,detail=10),"socket_main")
    return M

def gripping_primaries(pouch_mat):
    # Three rounded wing primaries wrapping cleanly over and around the handle bar at GRIP.
    g=Vector(GRIP)
    d=(pouch_mat.to_3x3() @ Vector((1,0,0))).normalized()
    u=(pouch_mat.to_3x3() @ Vector((0,-1,0))).normalized()
    v=Vector((0,0,-1))
    for k in (-1,0,1):
        c=g+d*(k*.032)+u*.004
        pts=[c+(u*math.cos(t)+v*math.sin(t))*.036 for t in (-1.50,-.45,.55,1.55,2.50)]
        mark(stroke("Gripping primary",pts,[.028,.026,.024,.019,.013],BLUE,10,2,caps=2),"hand_R")

# ------------------------------------------------------------------ build
def kip():
    shapes.PALETTES["kip"]=SPEC["palette"]
    shapes.colors=shapes.palette("kip")

    # Compact round kingfisher torso.
    mark(lathe("Feather coat",[(z,rx,ry,0,cy) for z,rx,ry,cy in PROFILE],BLUE,28,2),"torso")

    # Warm orange kingfisher breast, smooth and crisp along the belly.
    chest=mark(polish(oval("Orange chest",(0,-.205,.72),(.28,.150,.405),ORANGE,detail=14)),"torso")
    for v in chest.data.vertices:
        v.co.y*=1-.14*max(0,v.co.z)**2
        v.co.x*=1-.14*max(0,v.co.z)
    chest.data.update()

    # Clean overlapping 3-feather kingfisher tail fan tucked smoothly into the rump.
    for i in (-1,0,1):
        sz=(.084,.032,.215) if i==0 else (.068,.030,.185)
        f=mark(oval("Tail feather",(i*.042,.285,.415-abs(i)*.014),sz,BLUE,detail=16),"tail")
        f.rotation_euler=(1.18,-i*.32,-i*.26)

    # Short sturdy orange shanks and perching kingfisher feet.
    for side,sign in (("L",1),("R",-1)):
        x=sign*.15
        mark(stroke("Short shank",[(sign*.145,.025,.35),(sign*.148,.0,.21),(x,-.035,.072)],
                    [.088,.066,.040],ORANGE,14,3),"leg_"+side)
        build_feet("kip", mark, side, sign, x=sign*.15, y=-.015, z0=0.0, s=0.95)

    # Left wing: smoothly sunk into the shoulder (no cleft) and sweeping back like a folded wing.
    wing=mark(oval("Folded wing",(.284,.042,.882),(.118,.215,.315),BLUE,detail=20),"arm_L")
    wing.rotation_euler=(.36,-.20,0)
    for v in wing.data.vertices:
        low=max(0.,-v.co.z)
        v.co.x*=1-.30*low
        v.co.y+=.22*low*low
    wing.data.update()
    mark(stroke("Folded primaries",[(.295,.12,.68),(.28,.20,.56),(.24,.27,.48)],
                [.072,.050,.018],BLUE,12,3,(1,.58)),"hand_L")

    # Right wing: smooth tapered feathered wing flowing straight from inside the shoulder
    # down and forward to grip the mail pouch handle.
    mark(stroke("Courier wing",[(-.235,.015,1.035),(-.375,-.020,.915),(-.458,-.095,.825),(-.485,-.170,.792)],
                [.136,.115,.088,.068],BLUE,16,3,(1.05,.92)),"arm_R")
    mark(oval("Wing hand",(GRIP[0]+.005,GRIP[1]+.015,GRIP[2]+.022),(.068,.062,.060),BLUE,detail=16),"hand_R")
    pouch_mat=mail_pouch()
    gripping_primaries(pouch_mat)

    # Head: big round kingfisher blue head + smooth flush cream muzzle/throat + friendly dagger beak.
    mark(oval("Head",tuple(HEAD_C),HEAD_R,BLUE,detail=20),"head")

    # Smooth cream lower-face / muzzle-throat cushion: hugs the head curve cleanly (no chin bulge!).
    face=mark(oval("Face",(0,-.182,1.300),(.278,.212,.146),CREAM,detail=16),"head")
    for v in face.data.vertices:
        if v.co.z<0 and v.co.y<0:
            v.co.y*=1-.20*(-v.co.z)
    face.data.update()

    # Big dark tall-oval eyes with cream glint and friendly arched ink brows (clear below cap visor!).
    for side,sign in (("L",1),("R",-1)):
        x=sign*.160
        before=set(bpy.context.scene.objects)
        eye(x,head_front(.160,1.415)+.005,1.415,1.30)
        for obj in set(bpy.context.scene.objects)-before:
            mark(obj,"head",("Glint_" if obj.name.startswith("Eye glint") else "Eye_")+side)
        pts=[(sign*bx,head_front(bx,bz,.005),bz) for bx,bz in ((.102,1.516),(.160,1.533),(.218,1.512))]
        mark(stroke("Brow",pts,[.010,.019,.007],INK,8,3),"head","Brow_"+side)

    # Friendly kingfisher dagger beak: straight, crisp silhouette, clay-soft rounded tip.
    y0=head_front(0,1.358)+.05
    mark(stroke("Upper beak",[(0,y0,1.378),(0,-.485,1.372),(0,-.625,1.362),(0,-.745,1.351)],
                [.078,.062,.042,.021],INK,14,3,(.76,1.05),caps=4),"head")
    mark(stroke("Lower beak",[(0,y0,1.331),(0,-.485,1.333),(0,-.610,1.333),(0,-.715,1.334)],
                [.062,.048,.031,.016],ORANGE,12,3,(.68,.92),caps=3),"head")

    courier_cap()
    return SPEC
