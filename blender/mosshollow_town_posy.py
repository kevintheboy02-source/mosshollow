"""Posy, the Mosshollow flower-stall kid (harvest mouse). Unrigged look in the authored approval pose.
Metres-ish authoring units, Z up, face toward -Y; the look stage scales her to 0.40 x Willow."""
import math
import bpy
from mathutils import Vector, Matrix
import mosshollow_chars as shapes
from mosshollow_chars import eye, lathe, oval, stroke
from mosshollow_town_feet import rodent_cling
from mosshollow_town_feet_v3 import build_feet

SPEC = {
    "slug":"posy", "template":"authored", "tier":"SUPPORT",
    "title":"Posy", "subtitle":"Harvest mouse · florist", "silLabel":"Posy · 55°",
    # main tan fur / cream / lavender petal cloth / wicker / ink / petal pink (ear lining, nose, flowers)
    "palette":["C08A5E","F3E3CF","9C86C8","B89060","302431","E7A6B8"],
    "heightRelativeToWillow":.40, "willowHeightMetres":1.865825,
    "spine":[.19,.36,.47,.56,.885], "eyeZ":.742, "bodyObject":"Mouse body",
    "heightExcludedChains":["socket_main"], "footRadius":.07, "silhouetteAngle":55,
    "arm":[(.095,-.005,.505),(.19,-.045,.425),(.218,-.125,.368)],
    "arm_R":[(-.095,-.005,.505),(-.21,-.065,.46),(-.27,-.132,.428)],
    "leg":[(.100,.005,.19),(.100,-.015,.115),(.100,-.042,.052)],
    "tailTip":(.175,.39,.295), "mouth":(0,-.235,.615,.03),
    "sockets":[{"name":"flower_basket","bone":"hand_R","position":(-.275,-.135,.412)}],
}

# z, rx, ry, cy : a small soft pear with sloped shoulders and full hips under the petal skirt.
PROFILE=[(.13,.08,.075,.025),(.18,.145,.132,.022),(.26,.172,.155,.018),(.36,.168,.150,.010),
         (.45,.150,.135,0.),(.52,.128,.115,-.008),(.58,.102,.092,-.014),(.63,.072,.068,-.018)]

HEAD_C=Vector((0,-.02,.71)); HEAD_R=Vector((.205,.175,.175))

CLOSE_UP={"Head","Cream muzzle","Chin","Pale chest","Velvet nose","Eye","Eye glint","Brow",
          "Mouse body","Haunch","Forelimb","Paw","Round ear","Ear lining","Curling tail",
          "Petal","Waistband","Basket","Basket rim","Basket handle"}

def mark(obj, role, face=""):
    obj["weight_chain"]=role
    if face: obj["face_role"]=face
    if not role.startswith("foot_") and obj.name.split(".")[0] not in CLOSE_UP and len(obj.data.polygons)>32:
        reduction=obj.modifiers.new("Support mesh density","DECIMATE")
        reduction.ratio=.5
    return obj

def ring_at(z):
    for a,b in zip(PROFILE,PROFILE[1:]):
        if z<=b[0]:
            t=(z-a[0])/(b[0]-a[0])
            return tuple(a[i]*(1-t)+b[i]*t for i in (1,2,3))
    return PROFILE[-1][1:]

def surface(angle,z,gap):
    rx,ry,cy=ring_at(z)
    return Vector(((rx+gap)*math.sin(angle),cy-(ry+gap)*math.cos(angle),z))

def head_y(x,z,inset=0.):
    """Front surface of the head ellipsoid at (x, z)."""
    q=1-(x/HEAD_R.x)**2-((z-HEAD_C.z)/HEAD_R.z)**2
    return HEAD_C.y-HEAD_R.y*math.sqrt(max(0,q))+inset

def oriented(name, center, X, Y, Z, radii, color, detail=12):
    obj=oval(name,center,radii,color,0,detail)
    obj.rotation_euler=Matrix((X,Y,Z)).transposed().to_euler()
    return obj

def basis(n):
    n=Vector(n).normalized()
    ref=Vector((0,0,1)) if abs(n.z)<.9 else Vector((1,0,0))
    u=n.cross(ref).normalized()
    return u,n.cross(u),n

# ------------------------------------------------------------------ petal skirt
def petal(center, angle, tilt, w, h, cup, shingle=0.):
    """One soft, cupped, round-tipped flower petal tucked cleanly inside the waistband."""
    nu,nv=5,7
    verts=[];faces=[]
    for j in range(nv):
        t=j/(nv-1)                      # 0 at the waist, 1 at the rounded hem
        if t<.52: width=w*(.52+.48*math.sin(.5*math.pi*t/.52))
        else:
            s=(t-.52)/.48
            width=w*math.sqrt(max(0.,1.-s**2.2))
        width=max(width,w*.12)
        for i in range(nu):
            u=-1+2*i/(nu-1)
            # Tuck top corners inward toward the body so they sit inside the waistband;
            # slight shingle tilt prevents adjacent petals from clipping each other.
            tuck=.016*u*u*(1-t)**2
            y=-cup*(1-.55*u*u)*math.sin(math.pi*min(1.,t*.9))-.32*cup*t*t+tuck+shingle*u
            verts.append((u*width,y,(1-2*t)*h))
    for j in range(nv-1):
        for i in range(nu-1):
            a=j*nu+i
            faces.append((a,a+1,a+nu+1,a+nu))
    obj=shapes.mesh("Petal",verts,faces,2)
    obj.location=center
    obj.rotation_euler=(tilt,0,angle)
    mod=obj.modifiers.new("Petal thickness","SOLIDIFY")
    mod.thickness=.006
    mod.offset=0
    return mark(obj,"torso")

def petal_skirt():
    # Two generously overlapping rings of rounded lavender petals (like an upturned bloom),
    # shingled cleanly so adjacent petals layer without clipping, gathered under a soft waistband.
    n=7
    for k in range(n):
        a=2*math.pi*k/n
        petal(surface(a,.278,.009),a,-.27,.102,.100,.016,.0045)
    for k in range(n):
        a=2*math.pi*(k+.5)/n
        petal(surface(a,.334,.025),a,-.24,.094,.074,.014,.0040)
    rings=[]
    for z in (.382,.394,.412,.424):
        rx,ry,cy=ring_at(z)
        g=.038 if z in (.394,.412) else .016
        rings.append((z,rx+g,ry+g,0,cy))
    mark(lathe("Waistband",rings,2,22,1),"torso")
    # Small soft curved ribbon bow tucked flush at the back of the waistband.
    back=surface(math.pi,.402,.034)
    for sign in (-1,1):
        mark(stroke("Waist bow loop",[back,back+Vector((sign*.024,.012,.020)),back+Vector((sign*.046,.006,.010)),
                    back+Vector((sign*.042,.004,-.012)),back],[.007,.011,.012,.009,.007],5,6,2,(1,.6),caps=1),"torso")
        mark(stroke("Waist bow tail",[back,back+Vector((sign*.018,.010,-.024)),back+Vector((sign*.032,.012,-.048))],
                    [.007,.008,.005],5,5,2,(1,.6),caps=1),"torso")

# ------------------------------------------------------------------ basket + flowers
def flower(center, n, color, size):
    u,v,n=basis(n)
    for k in range(5):
        a=2*math.pi*k/5+.3
        radial=(u*math.cos(a)+v*math.sin(a))
        tang=n.cross(radial)
        mark(oriented("Flower petal",center+radial*size*.58-n*size*.04,tang,radial,n,
                      (.44*size,.58*size,.18*size),color,8),"socket_main")
    mark(oval("Flower heart",center+n*size*.09,(.33*size,.33*size,.33*size),3,detail=8),"socket_main")

def basket():
    cx,cy=-.275,-.135
    rings=[(.195,.058,.042,cx,cy),(.203,.07,.05,cx,cy),(.240,.08,.057,cx,cy),(.278,.087,.062,cx,cy),(.304,.09,.064,cx,cy)]
    mark(lathe("Basket",rings,3,20,1),"socket_main")
    # Soft wicker mound inside the rim so the flowers nestle solidly with no daylight under them.
    mark(oval("Basket filler",(cx,cy,.304),(.078,.055,.034),3,detail=10),"socket_main")
    def loop(z,gx,gy):
        return [Vector((cx+gx*math.sin(2*math.pi*j/20),cy-gy*math.cos(2*math.pi*j/20),z)) for j in range(21)]
    mark(stroke("Basket rim",loop(.306,.094,.068),.011,3,6,1),"socket_main")
    for z,gx,gy in ((.230,.081,.059),(.266,.087,.063)):
        mark(stroke("Wicker weave band",loop(z,gx,gy),.0055,3,5,1),"socket_main")
    # Arched handle in the XZ plane; the paw grips its crown snugly.
    handle=[(cx-.088,cy,.304),(cx-.08,cy,.358),(cx-.045,cy,.400),(cx,cy,.414),(cx+.045,cy,.400),(cx+.08,cy,.358),(cx+.088,cy,.304)]
    mark(stroke("Basket handle",handle,.0095,3,6,2),"socket_main")
    # Three bright flowers nestled snugly on the rim, angled toward the viewer.
    flower(Vector((cx-.040,cy-.016,.334)),(-.40,-.62,1),5,.055)
    flower(Vector((cx+.038,cy-.010,.342)),(.40,-.65,1),1,.053)
    flower(Vector((cx,cy+.016,.358)),(0,-.38,1),2,.052)
    return Vector((cx,cy,.414)),Vector((1,0,0))

def gripping_fingers(grip,d):
    u,v,_=basis(d)
    for k in (-1,0,1):
        c=grip+d*(k*.018)
        pts=[c+(u*math.cos(t)+v*math.sin(t))*.017 for t in (.5,1.7,2.9,4.1)]
        mark(stroke("Wrapping finger",pts,[.013,.013,.012,.008],0,6,2,caps=1),"hand_R")

# ------------------------------------------------------------------ builder
def posy():
    shapes.PALETTES["posy"]=SPEC["palette"]
    shapes.colors=shapes.palette("posy")
    mark(lathe("Mouse body",[(z,rx,ry,0,cy) for z,rx,ry,cy in PROFILE],0,22,2),"torso")
    chest=mark(oval("Pale chest",(0,-.116,.475),(.098,.052,.115),1,detail=10),"torso")
    for v in chest.data.vertices:
        v.co.x*=1-.2*max(0,v.co.z)
    petal_skirt()
    # Long, thin harvest-mouse tail that sweeps cleanly under the skirt and curls into a round spiral.
    mark(stroke("Curling tail",[(0,.11,.20),(0,.21,.155),(.05,.32,.125),(.14,.41,.14),(.23,.46,.20),
                (.28,.44,.29),(.26,.38,.36),(.20,.35,.37),(.16,.36,.33),(.175,.39,.295)],
                [.032,.028,.024,.021,.018,.015,.012,.010,.008,.005],0,8,3),"tail")
    for side,sign in (("L",1),("R",-1)):
        x=sign*.100
        # Haunch overlaps the climbing foot cleanly at tiny scale.
        mark(oval("Haunch",(x,-.01,.140),(.076,.084,.092),0,sign*.08,16),"leg_"+side)
        build_feet("posy", mark, side, sign, x=x, y=0.0, z0=0.0, s=0.72)
    # Arms: smooth tapered tubes sunk deep into the sloped shoulders.
    mark(stroke("Forelimb",[(.085,-.005,.505),(.165,-.02,.465),(.205,-.055,.415),(.215,-.115,.375)],
                [.052,.047,.041,.035],0,10,2),"arm_L")
    mark(oval("Paw",(.218,-.128,.368),(.041,.039,.042),0,.1,14),"hand_L")
    mark(stroke("Forelimb",[(-.085,-.005,.505),(-.165,-.03,.482),(-.225,-.08,.455),(-.265,-.128,.430)],
                [.052,.047,.041,.035],0,10,2),"arm_R")
    grip,d=basket()
    mark(oval("Paw",grip+Vector((.004,.008,.013)),(.040,.038,.034),0,-.1,14),"hand_R")
    gripping_fingers(grip,d)
    # Head: round baby-mouse head, huge round ears, soft grooved cream muzzle, dark velvet nose.
    mark(oval("Head",tuple(HEAD_C),tuple(HEAD_R),0,detail=20),"head")
    for side,sign in (("L",1),("R",-1)):
        c=Vector((sign*.175,.03,.865))
        ear=mark(oval("Round ear",c,(.132,.032,.13),0,sign*.32,24),"head")
        ear.rotation_euler.z=sign*.35
        lin=mark(oval("Ear lining",c+Vector((sign*.006,-.023,.003)),(.092,.012,.09),5,sign*.32,18),"head")
        lin.rotation_euler.z=sign*.35
        x=sign*.085
        before=set(bpy.context.scene.objects)
        eye(x,head_y(x,.742,.013),.742,.78)
        for obj in set(bpy.context.scene.objects)-before:
            mark(obj,"head",("Glint_" if obj.name.startswith("Eye glint") else "Eye_")+side)
        # Gentle, sweet arched brows embedded flush on the forehead curve.
        bx=[sign*.056,sign*.086,sign*.118]; bz=[.808,.818,.803]
        mark(stroke("Brow",[(bx[i],head_y(bx[i],bz[i],.006),bz[i]) for i in range(3)],
                    [.0055,.010,.004],4,6,2),"head","Brow_"+side)
    muzzle=mark(oval("Cream muzzle",(0,-.174,.645),(.108,.080,.062),1,detail=12),"head")
    for v in muzzle.data.vertices:
        tip=max(0,-v.co.y)
        v.co.x*=1-.30*tip
        v.co.z*=1-.18*tip
        if v.co.y<0 and v.co.z<.05:
            v.co.y*=1-.20*math.exp(-(v.co.x/.28)**2)*max(0.,min(1.,(.05-v.co.z)/.35))
    mark(oval("Chin",(0,-.152,.604),(.056,.044,.030),1,detail=10),"head")
    mark(oval("Velvet nose",(0,-.242,.660),(.028,.021,.020),4,detail=10),"head")
    for sign in (-1,1):
        for j in range(2):
            mark(stroke("Whisker",[(sign*.065,-.222,.638+j*.015),(sign*.132,-.212,.633+j*.025),
                        (sign*(.190+.01*j),-.188,.623+j*.035)],[.003,.0025,.0008],4,5,2),"head")
    return SPEC
