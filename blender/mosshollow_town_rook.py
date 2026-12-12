"""Rook, the Lantern Tower keeper. Unrigged look in the authored approval pose."""
from math import cos, sin, exp, pi
import bpy
import mosshollow_chars as shapes
from mosshollow_chars import eye, lathe, oval, stroke, block
from mosshollow_town_feet import clay_mat, perching_bird
from mosshollow_town_feet_v3 import build_feet

SPEC = {
    "slug":"rook", "template":"authored", "tier":"SUPPORT",
    "title":"Rook", "subtitle":"Crow · Lantern Tower keeper", "silLabel":"Rook · 48°",
    "palette":["4E5677","C9CFDF","B46149","B79A63","302431"],
    "heightRelativeToWillow":1., "willowHeightMetres":1.865825,
    "spine":[.37,.67,1.,1.24,1.77], "eyeZ":1.525, "bodyObject":"Feather coat",
    "heightExcludedChains":["socket_main"], "footRadius":.13, "silhouetteAngle":48,
    "arm":[(.285,-.035,1.10),(.36,-.08,.92),(.34,-.13,.74)],
    "arm_R":[(-.285,-.035,1.10),(-.37,-.105,.955),(-.455,-.223,.967)],
    "leg":[(.162,.036,.37),(.162,.025,.235),(.162,-.018,.11)],
    "tailTip":(0,.48,.34), "mouth":(0,-.42,1.39,.042),
    "sockets":[{"name":"wick_pole","bone":"hand_R","position":(-.472,-.25,.975)}],
}
PROFILE=[(.22,.10,.12,.08),(.34,.235,.22,.07),(.55,.335,.28,.045),
         (.76,.35,.30,.025),(.98,.325,.27,-.012),(1.18,.28,.23,-.04),
         (1.34,.18,.17,-.06),(1.42,.08,.10,-.07)]

def tag(obj, role):
    obj["weight_chain"]=role
    if not role.startswith("foot_") and obj.name.split(".")[0] not in {"Head", "Face", "Pale chest", "Sturdy shank"} and len(obj.data.polygons) > 32:
        reduction = obj.modifiers.new("Support mesh density", "DECIMATE")
        reduction.ratio = .52
    return obj

def surface(angle,z,gap):
    for a,b in zip(PROFILE,PROFILE[1:]):
        if z<=b[0]:
            t=(z-a[0])/(b[0]-a[0])
            rx,ry,cy=(a[i]*(1-t)+b[i]*t for i in (1,2,3))
            return ((rx+gap)*sin(angle),cy-(ry+gap)*cos(angle),z)
    raise ValueError(z)

def coat():
    def point(u,v,gap):
        angle=.49+(2*pi-.98)*u
        tip=.11*exp(-((min(u,1-u)-.025)/.036)**2)
        base=.50-tip
        top=1.11+.19*(1-cos(angle))*.5+.065*sin(angle)**2
        return surface(angle,base+(top-base)*v,gap)
    cols,rows=44,12
    coords=[point(j/cols,k/rows,.022) for k in range(rows+1) for j in range(cols+1)]
    faces=[]
    for k in range(rows):
        for j in range(cols):
            i=k*(cols+1)+j
            faces.append((i,i+1,i+cols+2,i+cols+1))
    vest=tag(shapes.mesh("Open mending waistcoat",coords,faces,2),"torso")
    mod=vest.modifiers.new("Turned cloth","SOLIDIFY")
    mod.thickness=.012
    tag(stroke("Rolled brick hem",[point(j/cols,0,.025) for j in range(cols+1)],.009,2,8,2),"torso")
    for j in range(24):
        tag(stroke("Running stitch",[point((j+t)/24,.038,.027) for t in (.16,.53)],.0038,3,6,1),"torso")
    for z in (.67,.82,.97):
        tag(oval("Brass button",surface(-.55,z,.034),(.025,.015,.025),3,detail=10),"torso")
    angle=.66
    patch=tag(block("Mended brick pocket",surface(angle,.61,.032),(.102,.022,.095),2,.010),"torso")
    patch.rotation_euler.z=angle
    for a in (.55,.76):
        for z in (.581,.641):
            for sign in (-1,1):
                tag(stroke("Cross stitch",[surface(a+sign*.027*t,z+.010*t,.054) for t in (-1,1)],.004,3,6,1),"torso")

def rook():
    shapes.PALETTES["rook"]=SPEC["palette"]
    shapes.colors=shapes.palette("rook")
    tag(lathe("Feather coat",[(z,x,y,0,c) for z,x,y,c in PROFILE],0,32,2),"torso")
    chest=tag(oval("Pale chest",(0,-.205,.951),(.247,.132,.417),1,detail=16),"torso")
    for v in chest.data.vertices:
        v.co.z-=.07*max(0,-v.co.z)**2*(1+cos(4*pi*v.co.x))
    coat()
    for i in (-1,0,1):
        feather=tag(oval("Tail feather",(i*.081,.342,.433),(.091,.071,.292),0),"tail")
        feather.rotation_euler=(.99,-i*.22,-i*.15)
    for sign,side in ((-1,"R"),(1,"L")):
        x=sign*.162
        tag(stroke("Sturdy shank",[(x,.036,.40),(x,.025,.235),(x,-.018,.105)],[.117,.093,.050],0,14,3),"leg_"+side)
        build_feet("rook", tag, side, sign, x=sign*.162, y=-.015, z0=0.0, s=1.0)
        wing=tag(oval("Folded wing",(sign*.295,.039,.925),(.14,.222,.352),0),"arm_"+side)
        wing.rotation_euler.x=.44
        for v in wing.data.vertices:
            v.co.x*=1+.24*v.co.z
            v.co.y*=1+.24*v.co.z
    tag(stroke("Keeper wrist",[(-.285,-.035,1.10),(-.37,-.105,.955),(-.416,-.185,.93),(-.455,-.223,.967)],
               [.132,.115,.093,.071],0,16,4),"arm_R")
    px,py=-.472,-.25
    for i in (-1,0,1):
        z=.975+i*.042
        tag(stroke("Gripping primary",[(px+.045,py+.034,z),(px+.037,py-.022,z),(px,py-.043,z-.008),(px-.029,py-.021,z-.012)],
                   [.038,.030,.023,.014],0,10,3),"hand_R")
    tag(stroke("Tan wick shaft",[(px,py,.035),(px,py,2.28)],.021,3,14,1),"socket_main")
    tag(stroke("Bent brass crook",[(px,py,2.25),(px-.02,py,2.345),(px-.093,py-.027,2.391),
               (px-.15,py-.060,2.36),(px-.161,py-.084,2.302)],[.028,.023,.021,.018,.014],3,12,4),"socket_main")
    tag(oval("Wick cap",(px-.161,py-.084,2.296),(.027,.026,.035),3,detail=12),"socket_main")
    tag(oval("Head",(0,-.088,1.49),(.405,.327,.309),0,detail=18),"head")
    tag(oval("Face",(0,-.295,1.47),(.322,.147,.229),1,detail=18),"head")
    for x in (-.15,.15):
        previous=set(bpy.context.scene.objects)
        eye(x,-.416,1.525,1.29)
        for obj in set(bpy.context.scene.objects)-previous:
            tag(obj,"head")
            obj["face_role"]=("Glint_" if "glint" in obj.name else "Eye_")+("L" if x>0 else "R")
        s=1 if x>0 else -1
        brow=tag(stroke("Attentive brow",[(x-s*.057,-.403,1.627),(x,-.391,1.645),(x+s*.061,-.367,1.617)],
                        [.012,.019,.009],4,9,4),"head")
        brow["face_role"]="Brow_"+("L" if x>0 else "R")
    tag(stroke("Soft brass beak",[(0,-.389,1.447),(0,-.462,1.444),(0,-.535,1.429),(0,-.637,1.389)],
               [.078,.080,.055,.016],3,20,5,squash=(.68,1.45)),"head")
    for i in (-1,0,1):
        tuft=tag(oval("Swept crown feather",(i*.041,.005+abs(i)*.012,1.784-abs(i)*.017),(.036,.046,.096),0,detail=14),"head")
        tuft.rotation_euler=(-.69,i*.28,0)
