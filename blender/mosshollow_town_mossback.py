"""Old Mossback, the pond-turtle elder. Unrigged look in the authored approval pose.
Metres-ish authoring units, Z up, face toward -Y; the look stage scales him to 0.85 x Willow.
A huge domed, pillowed shell carries a little moss garden; lichen-gold knitted scarf; crooked stick."""
import math
import bpy
from mathutils import Vector, Matrix
import mosshollow_chars as shapes
from mosshollow_chars import eye, lathe, oval, stroke
from mosshollow_town_feet import turtle_pillar
from mosshollow_town_feet_v3 import build_feet

SPEC = {
    "slug":"mossback", "template":"authored", "tier":"SUPPORT",
    "title":"Old Mossback", "subtitle":"Pond turtle · elder", "silLabel":"Mossback · 60°",
    # 0 skin / 1 cream / 2 lichen gold / 3 shell brown / 4 ink / 5 moss
    "palette":["A39663","E8DDB5","C9A63A","8A6440","302431","7C9A4E"],
    "heightRelativeToWillow":.85, "willowHeightMetres":1.865825,
    "spine":[.33,.60,.92,1.14,1.70], "eyeZ":1.46, "bodyObject":"Domed shell",
    # Shape exception (BATCH_BRIEFS: very wide shell): the shell, not a coat, is the body,
    # so the head is narrower than the body like Bramble/Barnaby.
    "headBodyRange":(.55,.75),
    "heightExcludedChains":["socket_main"], "footRadius":.14, "silhouetteAngle":60,
    "arm":[(.30,-.06,1.02),(.42,-.12,.80),(.445,-.21,.56)],
    "arm_R":[(-.30,-.06,1.02),(-.45,-.17,.87),(-.465,-.30,.89)],
    "leg":[(.20,.0,.33),(.20,-.03,.20),(.21,-.09,.095)],
    "tailTip":(0,.50,.22), "mouth":(0,-.455,1.305,.05),
    "sockets":[{"name":"walking_stick","bone":"hand_R","position":(-.495,-.35,.89)}],
}

HEAD_C=Vector((0,-.10,1.42)); HEAD_R=Vector((.33,.29,.28))
SHELL_C=Vector((0,.15,.76)); SHELL_R=Vector((.50,.44,.55)); CUT_Y=-.03
PLASTRON_C=Vector((0,-.19,.70)); PLASTRON_R=Vector((.28,.13,.37))

CLOSE_UP={"Head","Cream muzzle","Chin","Pale chest","Eye","Eye glint","Brow","Nostril",
          # Silhouette forms keep their full smooth density (decimation facets them).
          "Domed shell","Haunch","Resting forelimb","Stick forelimb","Paw","Neck",
          "Knitted scarf","Scarf tail","Scarf knot","Knot wrap","Wrapping finger","Turtle body","Moss carpet",
          "Little tail"}

def mark(obj, role, face=""):
    obj["weight_chain"]=role
    if face: obj["face_role"]=face
    if not role.startswith("foot_") and obj.name.split(".")[0] not in CLOSE_UP and len(obj.data.polygons)>32:
        reduction=obj.modifiers.new("Support mesh density","DECIMATE")
        reduction.ratio=.25
    return obj

def ellipsoid_front(c,r,x,z,gap=0.):
    u=1-((x-c.x)/r.x)**2-((z-c.z)/r.z)**2
    return Vector((x,c.y-r.y*math.sqrt(max(0,u))-gap,z))

# ------------------------------------------------------------------ shell
def shell_dir(alpha,u):
    """Unit direction on the shell, alpha measured from the back pole (+Y), u round the Y axis."""
    return Vector((math.sin(alpha)*math.cos(u),math.cos(alpha),math.sin(alpha)*math.sin(u)))

def shell_point(d,gap=0.):
    p=SHELL_C+Vector((SHELL_R.x*d.x,SHELL_R.y*d.y,SHELL_R.z*d.z))
    n=Vector((d.x/SHELL_R.x,d.y/SHELL_R.y,d.z/SHELL_R.z)).normalized()
    return p+n*gap,n

def scute_dir(a,e):
    a,e=math.radians(a),math.radians(e)
    return Vector((math.cos(e)*math.sin(a),math.cos(e)*math.cos(a),math.sin(e)))

# (azimuth from the back toward +X, elevation, size): vertebral row, costal rows, side rows.
SCUTES=[(0,24,.125),(0,-6,.13),(0,-36,.12),
        (48,30,.12),(48,0,.125),(48,-30,.115),(-48,30,.12),(-48,0,.125),(-48,-30,.115),
        (94,22,.115),(94,-8,.12),(94,-38,.105),(-94,22,.115),(-94,-8,.12),(-94,-38,.105)]

def scute_plates():
    """Soft rounded-hexagon plates pressed onto the smooth dome: the grooves between them
    are the shell pattern (clay-toy pillows, not a noisy displacement)."""
    for k,(a,e,s) in enumerate(SCUTES):
        p,n=shell_point(scute_dir(a,e),-.004)
        plate=low_oval("Shell scute",p,(s,s*.92,.032),3,0,12)
        for v in plate.data.vertices:
            c=v.co
            th=math.atan2(c.y,c.x)
            hexr=math.cos(math.pi/6)/math.cos((th%(math.pi/3))-math.pi/6)
            f=1+.9*(hexr-1)*min(1,(c.x*c.x+c.y*c.y)*1.4)
            c.x*=f;c.y*=f
        plate.data.update()
        on_normal(plate,n,math.pi/6)
        mark(plate,"torso")

def domed_shell():
    amax=math.acos((CUT_Y-SHELL_C.y)/SHELL_R.y)
    rows,cols=16,40
    verts=[];faces=[]
    pole,n0=shell_point(Vector((0,1,0)))
    verts.append(pole+n0*.008)
    for i in range(1,rows+1):
        alpha=amax*i/rows
        fade=min(1,(amax-alpha)/math.radians(9))
        for j in range(cols):
            u=2*math.pi*j/cols
            d=shell_dir(alpha,u)
            e=math.asin(max(-1,min(1,d.z)))
            flare=.026*math.exp(-((e+.80)/.17)**2)*fade
            p,n=shell_point(d)
            verts.append(p+n*flare)
    for j in range(cols):
        faces.append((0,1+(j+1)%cols,1+j))
    for i in range(rows-1):
        a=1+i*cols;b=a+cols
        for j in range(cols):
            faces.append((a+j,a+(j+1)%cols,b+(j+1)%cols,b+j))
    # Rolled rim bead round the front opening (the shell's thick edge).
    lip=[(.016,.016),(.034,.045),(.024,.074),(-.004,.082),(-.028,.062),(-.04,.03)]
    prev=1+(rows-1)*cols
    for on,ot in lip:
        start=len(verts)
        for j in range(cols):
            u=2*math.pi*j/cols
            d=shell_dir(amax,u)
            p,n=shell_point(d)
            t=Vector((SHELL_R.x*math.cos(amax)*math.cos(u),-SHELL_R.y*math.sin(amax),
                      SHELL_R.z*math.cos(amax)*math.sin(u))).normalized()
            verts.append(p+n*on+t*ot)
        a,b=prev,start
        prev=start
        for j in range(cols):
            faces.append((a+j,a+(j+1)%cols,b+(j+1)%cols,b+j))
    return mark(shapes.mesh("Domed shell",verts,faces,3),"torso")

def low_oval(name,center,size,color,tilt=0,detail=12):
    """oval() at an authored low density (oval() forces 20 segments on anything >= .08)."""
    obj=oval(name,center,tuple(.4*s for s in size),color,tilt,detail)
    obj.scale=size
    return obj

def lumpy(obj,amount=.09,seed=0.):
    for v in obj.data.vertices:
        c=v.co
        f=1+amount*math.sin(5.1*c.x+seed)*math.sin(4.3*c.y+1.7*seed)+.6*amount*math.sin(7.7*c.z+c.x*3+seed)
        v.co=c*f
    obj.data.update()
    return obj

def on_normal(obj,n,spin=0.):
    q=n.to_track_quat("Z","Y")
    obj.rotation_euler=(q@Matrix.Rotation(spin,4,"Z").to_quaternion()).to_euler()

def flower(base,top,petal_color,centre_color,lean):
    mark(stroke("Flower stem",[base,base.lerp(top,.5)+Vector((lean*.012,0,0)),top],[.009,.008,.007],5,6,2),"torso")
    axis=Vector((lean*.25,-.45,1)).normalized()
    u=axis.cross(Vector((0,1,0))).normalized(); v=axis.cross(u).normalized()
    for k in range(5):
        th=2*math.pi*k/5+.3
        radial=u*math.cos(th)+v*math.sin(th)
        p=mark(oval("Petal",top+radial*.032+axis*.004,(.034,.02,.01),petal_color,detail=8),"torso")
        rot=Matrix((radial,axis.cross(radial),axis)).transposed()
        p.rotation_euler=rot.to_euler()
    c=mark(oval("Flower heart",top+axis*.012,(.021,.021,.014),centre_color,detail=10),"torso")
    on_normal(c,axis)

def moss_carpet():
    """One soft moss cushion hugging the top of the shell, stretched toward both shoulders,
    with a gently scalloped edge tucked into the shell."""
    D=shell_dir(math.radians(64),math.radians(90))
    e1=Vector((1,0,0)); e2=D.cross(e1).normalized()
    segs=40
    ts=[.18,.36,.52,.66,.78,.87,.94,1.0]
    verts=[];faces=[]
    p,n=shell_point(D,.068)
    verts.append(p)
    for t in ts:
        for j in range(segs):
            phi=2*math.pi*j/segs
            edge=.56*(1+.62*math.cos(phi)**2)*(1+.07*math.sin(5*phi+.4)+.04*math.sin(9*phi+1.1))
            rho=edge*t
            d=(D*math.cos(rho)+(e1*math.cos(phi)+e2*math.sin(phi))*math.sin(rho)).normalized()
            h=.016+.052*max(0,1-t**3)**.6+.008*math.sin(7*phi+3*t)*(1-t)-.022*t**8
            verts.append(shell_point(d,h)[0])
    for j in range(segs):
        faces.append((0,1+j,1+(j+1)%segs))
    for i in range(len(ts)-1):
        a=1+i*segs;b=a+segs
        for j in range(segs):
            faces.append((a+j,b+j,b+(j+1)%segs,a+(j+1)%segs))
    return mark(shapes.mesh("Moss carpet",verts,faces,5),"torso")

def moss_garden():
    moss_carpet()
    mounds=[(62,90,(.14,.115,.06)),(80,58,(.095,.085,.05)),(80,122,(.10,.09,.05)),
            (98,38,(.085,.075,.048)),(98,142,(.08,.07,.045))]
    tops={}
    for k,(a,u,size) in enumerate(mounds):
        p,n=shell_point(shell_dir(math.radians(a),math.radians(u)),.055)
        m=mark(lumpy(low_oval("Moss mound",p,size,5,detail=12),.06,k*1.3),"torso")
        on_normal(m,n,k*.7)
        tops[(a,u)]=(p+n*size[2]*.8,n)
    # Two tiny flowers (one peeks beside his head from the front) and a pale pebble.
    p,n=tops[(98,38)]
    flower(p-n*.01,p+Vector((.045,-.02,.15)),1,2,1)
    p,n=tops[(62,90)]
    flower(p-n*.01,p+Vector((-.03,.02,.18)),2,1,-1)
    p,n=shell_point(shell_dir(math.radians(52),math.radians(110)),.075)
    peb=mark(oval("Pebble",p,(.055,.045,.034),1,detail=14),"torso")
    on_normal(peb,n,.6)

# ------------------------------------------------------------------ scarf
def knit_tube(name,path,widths,color,sides=12,squash=(1,1),rows=0,row=.06,closed=False,role="torso"):
    """Tube whose radius swells in soft garter-stitch rows along its length."""
    n=len(path)
    if closed:
        T=[(path[(i+1)%n]-path[i-1]).normalized() for i in range(n)]
        up=Vector((0,0,1))
        N=[(up-t*up.dot(t)).normalized() for t in T]
        B=[t.cross(nn) for t,nn in zip(T,N)]
    else:
        T,N,B=shapes.frames_along(path)
    verts=[];faces=[]
    for i,p in enumerate(path):
        s=i/(n if closed else n-1)
        m=1+row*math.cos(2*math.pi*rows*s) if rows else 1
        for j in range(sides):
            a=2*math.pi*j/sides
            verts.append(p+(N[i]*math.cos(a)*squash[0]+B[i]*math.sin(a)*squash[1])*widths[i]*m)
    last=n if closed else n-1
    for i in range(last):
        a=i*sides;b=((i+1)%n)*sides
        for j in range(sides):
            faces.append((a+j,a+(j+1)%sides,b+(j+1)%sides,b+j))
    if not closed:
        for idx,tip in ((0,path[0]-T[0]*widths[0]*.5),(n-1,path[-1]+T[-1]*widths[-1]*.5)):
            c=len(verts);verts.append(tip)
            a=idx*sides
            for j in range(sides):
                faces.append((a+(j+1)%sides,a+j,c) if idx==0 else (a+j,a+(j+1)%sides,c))
    return mark(shapes.mesh(name,verts,faces,color),role)

def scarf():
    loop=[]
    count=60
    for i in range(count):
        t=2*math.pi*i/count
        loop.append(Vector((.205*math.sin(t),-.05-.185*math.cos(t),1.155-.035*math.cos(t)+.01*math.cos(2*t))))
    knit_tube("Knitted scarf",loop,[.066]*count,2,10,(1,1),15,.07,True)
    knot=mark(oval("Scarf knot",(.10,-.255,1.10),(.075,.055,.065),2,detail=16),"torso")
    knot.rotation_euler=(0,.3,.2)
    # A knitted band wrapped across the front of the knot pinches it into a tied knot.
    c=Vector((.10,-.255,1.10))
    band=[c+Vector((math.sin(a)*.068,-math.cos(a)*.05,-.012*math.sin(a))) for a in
          [math.radians(t) for t in (-80,-50,-25,0,25,50,80)]]
    band=shapes.catmull(band,3)
    knit_tube("Knot wrap",band,[.024]*len(band),2,10,(.62,1),4,.06)
    tails=[[(.10,-.27,1.08),(.14,-.315,.98),(.155,-.335,.86),(.145,-.335,.76)],
           [(.11,-.26,1.07),(.20,-.29,.99),(.25,-.30,.90),(.27,-.29,.83)]]
    for knots,length in zip(tails,(11,8)):
        path=shapes.catmull([Vector(k) for k in knots],6)
        w=[.058-.006*i/len(path) for i in range(len(path))]
        knit_tube("Scarf tail",path,w,2,10,(.42,1),length,.08)
        end=path[-1];tdir=(path[-1]-path[-2]).normalized()
        side=tdir.cross(Vector((0,1,0))).normalized()
        for f in range(-2,3):
            q=end+side*f*.022
            mark(stroke("Scarf fringe",[q,q+tdir*.05+side*f*.004],[.009,.006],2,5,1),"torso")

# ------------------------------------------------------------------ stick
STICK=[(-.53,-.36,.028),(-.50,-.36,.18),(-.548,-.37,.38),(-.505,-.355,.58),(-.50,-.35,.80),
       (-.49,-.35,.98),(-.455,-.35,1.065),(-.395,-.36,1.08)]

def walking_stick():
    mark(stroke("Crooked walking stick",STICK,[.027,.028,.026,.028,.026,.026,.028,.024],3,10,4),"socket_main")
    mark(oval("Stick knob",(-.39,-.36,1.08),(.034,.032,.032),3,detail=12),"socket_main")
    for p,s in (((-.548,-.37,.38),.037),((-.505,-.355,.58),.033)):
        mark(oval("Stick knot",p,(s,s*.9,s*1.1),3,detail=10),"socket_main")
    mark(stroke("Twig stub",[(-.52,-.36,.48),(-.585,-.37,.53),(-.61,-.37,.585)],[.015,.011,.007],3,6,2),"socket_main")
    leaf=mark(oval("Twig leaf",(-.63,-.37,.62),(.022,.008,.04),5,detail=10),"socket_main")
    leaf.rotation_euler.y=-.5
    grip=Vector((-.495,-.35,.89))
    d=(Vector(STICK[5])-Vector(STICK[4])).normalized()
    return grip,d

def gripping_fingers(grip,d):
    ref=Vector((0,0,1)) if abs(d.z)<.9 else Vector((1,0,0))
    u=d.cross(ref).normalized(); v=d.cross(u).normalized()
    # u points back (+Y), v points outward (-X): each finger leaves the paw behind the stick,
    # curls round the outer side and across the front, and tucks its tip on the inner side.
    for k in (-1,0,1):
        c=grip+d*(k*.034)
        pts=[c+(u*math.cos(t)+v*math.sin(t))*.039 for t in (.7,1.7,2.65,3.55,4.25)]
        mark(stroke("Wrapping finger",pts,[.023,.024,.023,.02,.015],0,8,2,caps=2),"hand_R")

def consistent_skin(obj):
    """The approval Rim softbox sits high behind the figure and washes the pale khaki head
    to cream in the back and side views. A head-only copy of the skin material darkens the
    skin in proportion to how squarely a surface faces that rim, so the back of the head
    renders the same khaki as the face."""
    base=obj.data.materials[0]
    m=base.copy(); m.name=base.name+"_head"
    nt=m.node_tree; bsdf=nt.nodes.get("Principled BSDF")
    skin=tuple(bsdf.inputs["Base Color"].default_value)
    coords=nt.nodes.new("ShaderNodeTexCoord")
    facing=nt.nodes.new("ShaderNodeVectorMath"); facing.operation="DOT_PRODUCT"
    facing.inputs[1].default_value=Vector((.2,.8,.62)).normalized()
    ramp=nt.nodes.new("ShaderNodeMapRange"); ramp.clamp=True
    ramp.inputs["From Min"].default_value=.05; ramp.inputs["From Max"].default_value=.95
    mix=nt.nodes.new("ShaderNodeMix"); mix.data_type="RGBA"
    mix.inputs[6].default_value=skin
    mix.inputs[7].default_value=(*shapes.srgb("7A6E43"),1)
    nt.links.new(coords.outputs["Normal"],facing.inputs[0])
    nt.links.new(facing.outputs["Value"],ramp.inputs["Value"])
    nt.links.new(ramp.outputs["Result"],mix.inputs[0])
    nt.links.new(mix.outputs[2],bsdf.inputs["Base Color"])
    obj.data.materials[0]=m
    return obj

# ------------------------------------------------------------------ build
def mossback():
    shapes.PALETTES["mossback"]=SPEC["palette"]
    shapes.colors=shapes.palette("mossback")
    # Soft skin body inside the shell (shows at the opening, the neck root and the sides).
    mark(lathe("Turtle body",[(.24,.17,.16,0,.01),(.34,.30,.25,0,.0),(.52,.365,.28,0,-.005),
                              (.76,.375,.285,0,-.01),(.98,.335,.25,0,-.02),(1.10,.25,.20,0,-.03),
                              (1.20,.15,.15,0,-.04)],0,24,2),"torso")
    plastron=mark(oval("Pale chest",PLASTRON_C,PLASTRON_R,1,detail=12),"torso")
    for v in plastron.data.vertices:
        v.co.y*=1-.2*max(0,v.co.z)**2
    # Plastron seams: one centre line and two cross seams, in shell brown.
    def on_plastron(x,z,gap=.004):
        return ellipsoid_front(PLASTRON_C,PLASTRON_R,x,z,gap)
    mark(stroke("Plastron seam",[on_plastron(0,z) for z in (.94,.80,.64,.48)],.0065,3,6,2),"torso")
    for zc in (.80,.58):
        w=PLASTRON_R.x*math.sqrt(1-((zc-PLASTRON_C.z)/PLASTRON_R.z)**2)*.86
        mark(stroke("Plastron seam",[on_plastron(x,zc-.02*(1-(x/w)**2)) for x in (-w,-w*.5,0,w*.5,w)],.0065,3,6,2),"torso")
    domed_shell()
    moss_garden()
    # Short rounded tail stub peeking from under the back of the shell.
    tail=mark(oval("Little tail",(0,.385,.255),(.068,.12,.062),0,detail=16),"tail")
    tail.rotation_euler.x=-.38
    for side,sign in (("L",1),("R",-1)):
        x=sign*.20
        mark(oval("Haunch",(x,-.02,.245),(.15,.16,.165),0,sign*.08),"leg_"+side)
        build_feet("mossback", mark, side, sign, x=x, y=-.04, z0=0.0, s=1.0)
    # Arms: thick tapered tubes that sink into the body under the shell rim.
    mark(stroke("Resting forelimb",[(.28,-.06,1.03),(.39,-.10,.87),(.44,-.15,.70),(.445,-.20,.585)],
                [.10,.092,.08,.068],0,12,3),"arm_L")
    mark(oval("Paw",(.448,-.215,.545),(.078,.072,.076),0,.1,16),"hand_L")
    for k in (-1,0,1):
        mark(oval("Knuckle",(.448+k*.038,-.277,.525),(.027,.024,.028),0,detail=10),"hand_L")
    mark(stroke("Stick forelimb",[(-.28,-.06,1.03),(-.41,-.11,.93),(-.47,-.20,.865),(-.465,-.29,.885)],
                [.10,.092,.08,.07],0,12,3),"arm_R")
    grip,d=walking_stick()
    mark(oval("Paw",grip+Vector((.026,.044,-.004)),(.074,.07,.076),0,-.1,16),"hand_R")
    gripping_fingers(grip,d)
    mark(stroke("Neck",[(0,.0,1.04),(0,-.04,1.18),(0,-.07,1.30)],[.17,.155,.14],0,14,3),"head")
    scarf()
    # Head: broad rounded turtle head, cream lower face, soft hooked upper beak with a smile.
    consistent_skin(mark(oval("Head",HEAD_C,HEAD_R,0,detail=20),"head"))
    face=mark(oval("Cream muzzle",(0,-.315,1.325),(.225,.12,.115),1,detail=12),"head")
    beak=mark(oval("Cream muzzle",(0,-.405,1.35),(.13,.085,.07),1,detail=12),"head")
    for v in beak.data.vertices:
        c=v.co
        if c.z<.3:
            c.z+=.45*(c.x**2)*(.3-c.z)             # corners lift: a beaked smile
        if c.y<0 and abs(c.x)<.5 and c.z<.1:
            c.z-=.16*(1-abs(c.x)/.5)**2*(-c.y)      # soft hook at the tip
    beak.data.update()
    mark(oval("Chin",(0,-.375,1.255),(.125,.085,.06),1,detail=10),"head")
    for sign in (-1,1):
        mark(oval("Nostril",(sign*.03,-.478,1.392),(.016,.011,.012),4,detail=8),"head")
    for side,sign in (("L",1),("R",-1)):
        x=sign*.135
        before=set(bpy.context.scene.objects)
        eye(x,-.35,1.465,1.16)
        for obj in set(bpy.context.scene.objects)-before:
            mark(obj,"head",("Glint_" if obj.name.startswith("Eye glint") else "Eye_")+side)
        pts=[ellipsoid_front(HEAD_C,HEAD_R,sign*xx,z,-.004) for xx,z in ((.075,1.585),(.135,1.602),(.20,1.572))]
        mark(stroke("Brow",pts,[.011,.019,.008],4,6,3),"head","Brow_"+side)
    return SPEC
