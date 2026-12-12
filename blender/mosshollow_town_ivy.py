"""Ivy, the duckling kid in oversized rain boots, carrying a paper boat in both wings.
Unrigged look in the authored approval pose. Authoring units, Z up, face toward -Y; the look
stage scales her to 0.45 x Willow."""
import math
import bmesh
import bpy
from mathutils import Vector, Matrix
import mosshollow_chars as shapes
from mosshollow_chars import eye, lathe, oval, stroke, block
from mosshollow_town_feet import rain_boot
from mosshollow_town_feet_v3 import build_feet

# Head ellipsoid (centre y, centre z, radii) shared by the face placement helpers.
HY, HZ = -.03, .905
HRX, HRY, HRZ = .272, .242, .222
EYE_Z = .928
BOAT_Y, KEEL_Z = -.352, .446   # cleanup: lowered 3 cm so the sail tip clears her lower bill
BOAT_TILT = .05    # cleanup: was -.12 (sail leaned back into her chin); now leans slightly forward

SPEC = {
    "slug":"ivy", "template":"authored", "tier":"SUPPORT",
    "title":"Ivy", "subtitle":"Duckling · little kid", "silLabel":"Ivy · 60°",
    "palette":["DDB653","F5E8C4","6FA8D8","E08A3C","302431"],
    "heightRelativeToWillow":.45, "willowHeightMetres":1.865825,
    "spine":[.245,.40,.57,.69,1.18], "eyeZ":EYE_Z, "bodyObject":"Fluffy body",
    "heightExcludedChains":["socket_main"], "footRadius":.125, "silhouetteAngle":60,
    "arm":[(.155,.005,.610),(.236,-.12,.555),(.196,-.302,.522)],
    "leg":[(.116,.0,.245),(.116,-.01,.16),(.116,-.07,.075)],
    "tailTip":(0,.35,.47), "mouth":(0,-.36,.82,.048),
    "sockets":[{"name":"paper_boat","bone":"hand_R","position":(-.186,BOAT_Y,KEEL_Z+.045)}],
}

# z, rx, ry, cy : a small round egg, widest low, with a soft forward belly.
PROFILE=[(.16,.08,.08,.02),(.22,.175,.165,.018),(.30,.224,.210,.012),(.42,.234,.218,.004),
         (.54,.214,.200,-.004),(.64,.174,.164,-.012),(.72,.125,.118,-.02),(.77,.055,.055,-.024)]

CLOSE_UP={"Head","Cream muzzle","Pale chest","Upper bill","Lower bill","Eye","Eye glint","Brow",
          # Silhouette forms keep their full smooth density (decimation facets them).
          "Fluffy body","Fluffy thigh","Rain boot","Boot toe","Boot sole","Rolled boot cuff",
          "Boot stripe","Stubby wing","Wing tip","Gripping primary","Crown tuft","Tail tuft",
          "Paper boat hull","Paper boat brim","Paper boat sail"}

def mark(obj, role, face=""):
    obj["weight_chain"]=role
    if face: obj["face_role"]=face
    if not role.startswith("foot_") and obj.name.split(".")[0] not in CLOSE_UP and len(obj.data.polygons)>32:
        reduction=obj.modifiers.new("Support mesh density","DECIMATE")
        reduction.ratio=.35
    return obj

def ring_at(z):
    for a,b in zip(PROFILE,PROFILE[1:]):
        if z<=b[0]:
            t=(z-a[0])/(b[0]-a[0])
            return tuple(a[i]*(1-t)+b[i]*t for i in (1,2,3))
    return PROFILE[-1][1:]

def on_head(phi, z, gap):
    """Point on the head ellipsoid at azimuth phi (0 = straight ahead, + toward +X)."""
    k=math.sqrt(max(0,1-((z-HZ)/HRZ)**2))
    r=k/math.sqrt((math.sin(phi)/HRX)**2+(math.cos(phi)/HRY)**2)
    return Vector(((r+gap)*math.sin(phi),HY-(r+gap)*math.cos(phi),z))

def rain_boots():
    for side,sign in (("L",1),("R",-1)):
        x=sign*.116
        build_feet("ivy", mark, side, sign, x=x, y=0.0, z0=0.0, s=1.0)
        # Pull loop at the back of each boot.
        mark(stroke("Boot pull loop",[(x-.024,.110,.262),(x-.016,.138,.294),(x+.016,.138,.294),(x+.024,.110,.262)],
                    .0095,2,6,2,caps=1),"foot_"+side)
        # Plump fluffy thigh sealing the boot opening completely (front, side, and back).
        mark(oval("Fluffy thigh",(x,.002,.322),(.102,.108,.098),0,0,20),"leg_"+side)

def paper_boat():
    """True folded origami paper boat: pointed diamond hull, hollow rim, central sail, subtle blue fold stripe."""
    W,T,h,K=.218,.072,.096,.128
    hc=.048; Wc=K+(W-K)*hc/h; Tc=.048
    S,Ts,H=.118,.042,.180
    rot=Matrix.Rotation(BOAT_TILT,3,"X")
    origin=Vector((0,BOAT_Y,KEEL_Z))
    def xform(pts):
        return [origin+rot@Vector(p) for p in pts]
    # Pointed origami hull with raised bow/stern tips and recessed cockpit deck.
    hv=[(-W,0,h+.018),(0,-T,h),(W,0,h+.018),(0,T,h),          # 0-3 outer rim (pointed ends)
        (-Wc,0,hc),(0,-Tc,hc),(Wc,0,hc),(0,Tc,hc),            # 4-7 mid fold crease
        (-K,0,0),(0,-.014,0),(K,0,0),(0,.014,0),              # 8-11 folded keel
        (-W*.78,0,h-.014),(0,-T*.66,h-.024),(W*.78,0,h-.014),(0,T*.66,h-.024)] # 12-15 inner cockpit floor
    hf=[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),              # upper outer hull
        (4,5,9,8),(5,6,10,9),(6,7,11,10),(7,4,8,11),          # lower outer hull
        (8,9,10,11),                                           # keel bottom
        (0,12,13,1),(1,13,14,2),(2,14,15,3),(3,15,12,0),      # inward folded gunwales
        (12,15,14,13)]                                         # recessed cockpit bottom
    hull=shapes.mesh("Paper boat hull",xform(hv),hf,1)
    # Subtle sky-blue folded brim strip along the lower crease (echoes her rain boots & separates from cream belly).
    bv=[(-W*.90,0,hc+.016),(0,-Tc-.004,hc+.014),(W*.90,0,hc+.016),(0,Tc+.004,hc+.014),
        (-Wc*.96,0,hc-.016),(0,-Tc*.88-.003,hc-.016),(Wc*.96,0,hc-.016),(0,Tc*.88+.003,hc-.016)]
    bf=[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    brim=shapes.mesh("Paper boat brim",xform(bv),bf,2)
    # Crisp triangular origami center sail rising from inside the recessed cockpit.
    sv=[(-S,0,h-.018),(0,-Ts,h-.018),(S,0,h-.018),(0,Ts,h-.018),(0,0,h+H)]
    sf=[(0,1,4),(1,2,4),(2,3,4),(3,0,4),(0,3,2,1)]
    sail=shapes.mesh("Paper boat sail",xform(sv),sf,1)
    for obj in (hull,brim,sail):
        bm=bmesh.new(); bm.from_mesh(obj.data)
        bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
        bm.to_mesh(obj.data); bm.free()
        for p in obj.data.polygons: p.use_smooth=False
        bev=obj.modifiers.new("Folded paper edge","BEVEL")
        bev.width=.0035; bev.segments=1
        mark(obj,"socket_main")
    return W,K,h,rot,origin

def wings(W,K,h,rot,origin):
    for side,sign in (("L",1),("R",-1)):
        # Soft stubby duckling wings tucked cleanly into the flanks, curving forward to cradle the boat.
        mark(stroke("Stubby wing",[(sign*.142,.005,.610),(sign*.222,-.055,.575),(sign*.238,-.185,.536),
                                   (sign*.196,-.302,.522)],[.068,.064,.055,.044],0,12,2,(1,.62)),"arm_"+side)
        # Soft rounded wing tip hugging the tapered end of the boat hull cleanly.
        mark(oval("Wing tip",(sign*.188,-.322,.522),(.042,.054,.048),0,sign*.16,14),"hand_"+side)
        # Two soft overlapping wing-tip feathers cradling the pointed ends of the hull cleanly.
        for zz,t_side in ((.034,.024),(.068,.030)):
            xe=K+(W-K)*zz/h
            local=[Vector((sign*(xe+.012),.030,zz+.002)),
                   Vector((sign*(xe+.010),-.004,zz)),
                   Vector((sign*(xe-.004),-t_side-.004,zz-.002)),
                   Vector((sign*(xe-.028),-t_side-.008,zz-.004))]
            pts=[origin+rot@p for p in local]
            mark(stroke("Gripping primary",pts,[.023,.021,.016,.010],0,6,2,caps=1),"hand_"+side)

def face():
    head=mark(oval("Head",(0,HY,HZ),(HRX,HRY,HRZ),0,detail=24),"head")
    for v in head.data.vertices:
        # Chubby toddler lower cheeks, gently rounded crown.
        v.co.x*=1+.07*max(0,-v.co.z)
        if v.co.y<0 and v.co.z<0:
            v.co.y*=1+.04*max(0,-v.co.z)
    head.data.update()
    phi0=.42
    for side,sign in (("L",1),("R",-1)):
        phi=sign*phi0
        # Recessed smoothly and pitched gently along the forehead curve so eyes read big in Front and flush in Side.
        centre=on_head(phi,EYE_Z,-.021)
        before=set(bpy.context.scene.objects)
        eye(0,0,0,1.04)
        rot=Matrix.Rotation(phi,3,"Z") @ Matrix.Rotation(-.15,3,"X")
        for obj in set(bpy.context.scene.objects)-before:
            obj.location=centre+rot@Vector(obj.location)
            obj.rotation_euler=rot.to_euler()
            mark(obj,"head",("Glint_" if obj.name.startswith("Eye glint") else "Eye_")+side)
        # Gentle, warm toddler brows following the skull curvature closely.
        pts=[on_head(sign*(phi0+d),z,.002) for d,z in ((-.15,1.010),(0,1.024),(.16,1.012))]
        mark(stroke("Brow",pts,[.008,.013,.005],4,8,3),"head","Brow_"+side)
    # Soft cream lower face hugging the skull flush behind the flat orange bill.
    front=on_head(0,.834,0)
    # cleanup: was .168 wide -> its edges poked out beside the bill corners as pale blotches; now tucked behind the bill
    muzzle=mark(oval("Cream muzzle",(0,front.y+.074,.832),(.112,.062,.064),1,detail=16),"head")
    for v in muzzle.data.vertices:
        v.co.z+=.20*v.co.x**2
    muzzle.data.update()
    # Flat friendly duckling bill with a gentle upturned smile.
    upper=mark(oval("Upper bill",(0,front.y-.048,.844),(.116,.112,.034),3,detail=24),"head")
    for v in upper.data.vertices:
        v.co.z+=.48*v.co.x**2-.16*max(0,-v.co.y)**2
    upper.data.update()
    lower=mark(oval("Lower bill",(0,front.y-.032,.812),(.086,.086,.024),3,detail=20),"head","Lower jaw")
    for v in lower.data.vertices:
        v.co.z+=.46*v.co.x**2
    lower.data.update()
    for sign in (-1,1):
        nostril=mark(oval("Nostril",(sign*.028,front.y-.090,.874),(.010,.007,.004),4,detail=8),"head")
        nostril.rotation_euler.z=sign*.28
    # Three-tuft fluff crown, the middle one curling playfully forward.
    mark(stroke("Crown tuft",[(0,.0,1.10),(0,-.028,1.188),(0,-.078,1.246),(0,-.128,1.242)],
                [.048,.038,.021,.006],0,8,3,caps=2),"head")
    for sign in (-1,1):
        mark(stroke("Crown tuft",[(sign*.054,.01,1.09),(sign*.086,.01,1.168),(sign*.132,.0,1.210)],
                    [.040,.028,.006],0,8,3,caps=2),"head")

def ivy():
    shapes.PALETTES["ivy"]=SPEC["palette"]
    shapes.colors=shapes.palette("ivy")
    mark(lathe("Fluffy body",[(z,rx,ry,0,cy) for z,rx,ry,cy in PROFILE],0,28,2),"torso")
    chest=mark(oval("Pale chest",(0,-.16,.365),(.152,.078,.155),1,detail=16),"torso")
    for v in chest.data.vertices:
        v.co.y*=1-.2*max(0,v.co.z)**2
    chest.data.update()
    # Plump upturned duckling tail fluff.
    for i in (-1,0,1):
        mark(stroke("Tail tuft",[(i*.036,.17,.335),(i*.056,.265,.39),(i*.082,.325,.465-abs(i)*.03)],
                    [.062,.044,.010],0,8,3,caps=2),"tail")
    rain_boots()
    W,K,h,rot,origin=paper_boat()
    wings(W,K,h,rot,origin)
    face()
    return SPEC
