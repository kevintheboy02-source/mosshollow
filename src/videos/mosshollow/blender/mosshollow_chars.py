"""Mosshollow production rigs; pass -- --approval for static approval stills.
Run in background Blender with --factory-startup -P this_file.
Front is -Y, Z is up. The camera sheets use the same meshes as the GLBs.
"""
import bpy
import math
import shutil
import sys
from pathlib import Path
from mathutils import Vector
from math import sin, cos, pi

PROJECT = Path(__file__).resolve().parents[4]
CAST = PROJECT / "out/mosshollow/cast"
MODELS = PROJECT / "public/mosshollow/chars"
# Parallel transport, spline sampling and ring meshing adapted from Pebble.
def srgb(h):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]

# ------------------------------------------------------------------ geometry helpers (pure python -> bmesh)
def frames_along(pts):
    """parallel-transport frames (T, N, B) along a polyline"""
    T = []
    for i in range(len(pts)):
        a = pts[max(0, i - 1)]; b = pts[min(len(pts) - 1, i + 1)]
        T.append((b - a).normalized())
    up = Vector((0, 0, 1)) if abs(T[0].z) < 0.9 else Vector((0, 1, 0))
    N = [(up - T[0] * up.dot(T[0])).normalized()]
    for i in range(1, len(pts)):
        n = N[-1] - T[i] * N[-1].dot(T[i])
        if n.length < 1e-6: n = N[-1]
        N.append(n.normalized())
    B = [T[i].cross(N[i]) for i in range(len(pts))]
    return T, N, B

def catmull(pts, n):
    """dense smooth polyline through pts"""
    P = [pts[0]] + pts + [pts[-1]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(n):
            t = k / n
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(pts[-1])
    return out

class Geo:
    """accumulates verts/faces/material slots + per-vertex chain parameter for weighting"""
    def __init__(self):
        self.v = []; self.f = []; self.fm = []; self.uv = {}
    def add_v(self, p): self.v.append(Vector(p)); return len(self.v) - 1

def tube(g, pts, radii, ns=20, cap0=True, cap1=True, mat=0, squash=(1.0, 1.0), capn=6):
    """tube along pts with radius per point; hemispherical caps; squash scales the N/B axes"""
    T, N, B = frames_along(pts)
    rings = []
    def ring(c, t, n, b, r):
        idx = []
        for j in range(ns):
            a = 2 * math.pi * j / ns
            idx.append(g.add_v(c + (n * math.cos(a) * squash[0] + b * math.sin(a) * squash[1]) * r))
        return idx
    if cap0:
        r0 = radii[0]
        for k in range(capn, 0, -1):
            ang = (math.pi / 2) * k / capn
            rings.append(ring(pts[0] - T[0] * r0 * math.sin(ang), T[0], N[0], B[0], max(1e-4, r0 * math.cos(ang))))
    for i, p in enumerate(pts): rings.append(ring(p, T[i], N[i], B[i], radii[i]))
    if cap1:
        r1 = radii[-1]
        for k in range(1, capn + 1):
            ang = (math.pi / 2) * k / capn
            rings.append(ring(pts[-1] + T[-1] * r1 * math.sin(ang), T[-1], N[-1], B[-1], max(1e-4, r1 * math.cos(ang))))
    for a, b in zip(rings[:-1], rings[1:]):
        for j in range(ns):
            g.f.append((a[j], a[(j + 1) % ns], b[(j + 1) % ns], b[j])); g.fm.append(mat)
    if cap0:
        c = g.add_v(pts[0] - T[0] * radii[0])
        r = rings[0]
        for j in range(ns): g.f.append((r[(j + 1) % ns], r[j], c)); g.fm.append(mat)
    if cap1:
        c = g.add_v(pts[-1] + T[-1] * radii[-1])
        r = rings[-1]
        for j in range(ns): g.f.append((r[j], r[(j + 1) % ns], c)); g.fm.append(mat)


PALETTES = {
    "Tansy": ["687C91", "EFDDC5", "D6A047", "A06150", "302431"],
    "Willow": ["995C41", "E9CDA3", "377D77", "C89148", "302431"],
    "Elder_Bramble": ["725447", "E4C6A1", "64796B", "C49966", "302431"],
    "Pip": ["CEAA67", "F5DEAA", "956845", "FFF0BA", "302431"],
}

def palette(name):
    result = []
    for hx in PALETTES[name]:
        material = bpy.data.materials.new(name + "_" + hx)
        color = (*srgb(hx), 1)
        material.diffuse_color = color
        material.use_nodes = True
        shader = material.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = color
        shader.inputs["Roughness"].default_value = .84
        if name == "Pip" and hx == "FFF0BA":
            shader.inputs["Emission Color"].default_value = color
            shader.inputs["Emission Strength"].default_value = .35
        result.append(material)
    return result

def mesh(name, vertices, faces, color):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    data.materials.append(colors[color])
    for face in data.polygons:
        face.use_smooth = True
    return obj

def oval(name, center, size, color, tilt=0, detail=16):
    closeup=name in {"Otter head","Rabbit head","Face","Head","Whisker pad","Tapered muzzle","Cream muzzle",
                     "Velvet nose","Soft nose","Nose","Chin","Lower lip","Pale chest","Fluffy thorax","Hood folded on back",
                     "Cottontail body"}
    # Close-up forms: 24x12 cage + one Catmull-Clark level (48 segments). Other visible forms
    # get at least 20 segments; tiny details keep their authored count (triangle budget).
    smooth=closeup
    if closeup:
        detail=min(detail,24)
    elif max(size)>=.08:
        detail=max(detail,20)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=detail, ring_count=max(6, detail//2), location=center)
    obj = bpy.context.object
    obj.name = name
    obj.scale = size
    obj.rotation_euler.y = tilt
    obj.data.materials.append(colors[color])
    for face in obj.data.polygons:
        face.use_smooth = True
    if smooth:
        polish=obj.modifiers.new("Close-up subdivision","SUBSURF")
        polish.levels=polish.render_levels=1
    return obj

def stroke(name, knots, radii, color, sides=8, samples=3, squash=(1,1), caps=2):
    path = catmull([Vector(k) for k in knots], samples)
    if isinstance(radii, (float,int)):
        radii = [radii]*len(knots)
    widths = []
    for a,b in zip(radii,radii[1:]):
        widths.extend(a+(b-a)*j/samples for j in range(samples))
    geo = Geo()
    tube(geo, path, widths+[radii[-1]], sides, squash=squash, capn=caps)
    return mesh(name, geo.v, geo.f, color)

def lathe(name, rings, color, sides=40, samples=3):
    # Each authored section specifies z, horizontal and depth radii, and its centre.
    # Catmull-Rom between authored sections keeps the exact profile but removes the
    # flat horizontal bands of a 7-ring body.
    if samples>1 and len(rings)>2:
        a=catmull([Vector(r[:3]) for r in rings],samples)
        b=catmull([Vector((r[3],r[4],0)) for r in rings],samples)
        rings=[(p.x,max(1e-4,p.y),max(1e-4,p.z),q.x,q.y) for p,q in zip(a,b)]
    vertices = [(x+rx*sin(a*2*pi/sides), y-ry*cos(a*2*pi/sides), z)
                for z,rx,ry,x,y in rings for a in range(sides)]
    faces = [(j*sides+i,j*sides+(i+1)%sides,(j+1)*sides+(i+1)%sides,(j+1)*sides+i)
             for j in range(len(rings)-1) for i in range(sides)]
    faces += [tuple(reversed(range(sides))),tuple(range(len(vertices)-sides,len(vertices)))]
    return mesh(name,vertices,faces,color)

def block(name, center, size, color, bevel):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    mod = obj.modifiers.new("Rounded leather edges","BEVEL")
    mod.width = bevel
    mod.segments = 3
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.data.materials.append(colors[color])
    return obj

def eye(x,y,z,scale=1):
    oval("Eye", (x,y,z), (.047*scale,.027*scale,.063*scale),4)
    oval("Eye glint",(x-.011*scale,y-.025*scale,z+.023*scale),(.011*scale,.005*scale,.014*scale),1,detail=12)

def oil_can(cx,cy,z0):
    """Classic oiler: low round reservoir, conical shoulder, long thin straight spout."""
    lathe("Brass oil can",[(z0+dz,r,r,cx,cy) for dz,r in [(0,.052),(.006,.068),(.018,.078),
          (.064,.078),(.076,.073),(.088,.058),(.112,.032),(.128,.017),(.14,.015)]],3,32,2)
    stroke("Curved pouring spout",[(cx+.006,cy,z0+.125),(cx+.10,cy,z0+.178),(cx+.20,cy,z0+.23)],
           [.011,.0075,.005],3,10,4)
    stroke("Carry handle",[(cx-.056,cy,z0+.092),(cx-.087,cy,z0+.165),(cx-.069,cy,z0+.235),
           (cx-.026,cy,z0+.242),(cx+.004,cy,z0+.14)],.012,3)

def willow():
    lathe("Long otter coat",[(.28,.13,.14,0,.06),(.36,.22,.21,0,.06),(.53,.255,.225,0,.05),
          (.78,.24,.205,0,.025),(1.04,.204,.18,0,0),(1.26,.155,.145,-.012,-.035),
          (1.40,.13,.13,-.018,-.05)],0)
    oval("Pale chest",(0,-.14,.91),(.15,.084,.39),1,detail=24)
    stroke("Tapered swimming tail",[(0,.15,.48),(-.06,.37,.35),(-.22,.55,.19),
           (-.40,.64,.13),(-.59,.61,.18),(-.72,.56,.28)],[.16,.145,.106,.078,.043,.009],0,16,6)
    for side in [-1,1]:
        x=side*.155
        oval("Haunch",(x,.025,.33),(.115,.15,.22),0)
        oval("Webbed foot",(x,-.095,.101),(.113,.194,.09),0)
        for toe in [-1,0,1]:
            oval("Toe",(x+toe*.057,-.226,.078),(.042,.068,.043),0,detail=12)
    oval("Otter head",(-.016,-.055,1.58),(.337,.274,.299),0,-.06,32)
    for side in [-1,1]:
        x=side*.29-.016
        oval("Rounded ear",(x,.002,1.735),(.093,.059,.092),0,side*.24)
        oval("Ear hollow",(x,-.048,1.74),(.059,.019,.057),3)
        eye(side*.139-.016,-.29,1.625)
        stroke("Brow",[(side*.095-.016,-.288,1.71),(side*.15-.016,-.27,1.726),
               (side*.194-.016,-.25,1.714)],[.009,.016,.006],4)
    oval("Chin",(-.016,-.274,1.447),(.124,.068,.075),1)
    pad=oval("Whisker pad",(-.016,-.31,1.505),(.19,.09,.084),1,detail=24)
    # A soft central groove keeps the two-lobed read without an intersection crease.
    for v in pad.data.vertices:
        if v.co.y<0:
            v.co.y*=1-.3*math.exp(-(v.co.x/.25)**2)
            v.co.z-=.06*math.exp(-(v.co.x/.22)**2)*max(0,-v.co.z)
    for side in [-1,1]:
        for j in range(3):
            x=side*(.097+.023*(j%2))-.016
            oval("Follicle",(x,-.388,1.505+j*.014),(.008,.005,.008),0,detail=10)
            stroke("Whisker",[(side*.14-.016,-.371,1.50+j*.012),
                   (side*.228-.016,-.37,1.496+j*.02),(side*(.30+.015*j)-.016,-.35,1.485+j*.032)],
                   [.0036,.003,.0008],4,5)
    oval("Velvet nose",(-.016,-.37,1.575),(.074,.05,.047),4)
    # Strap follows the torso on both sides before it meets the bag.
    stroke("Crossbody strap",[(.18,-.08,1.22),(.10,-.197,1.11),(-.04,-.226,.91),
           (-.20,-.155,.72),(-.25,.012,.66),(-.18,.185,.78),(.02,.203,.98),
           (.15,.13,1.18),(.18,-.08,1.22)],.028,3,8)
    block("Satchel",(-.26,-.06,.62),(.26,.21,.24),0,.045)
    block("Folded flap",(-.26,-.165,.665),(.268,.045,.14),3,.021)
    block("Mended patch",(-.275,-.19,.66),(.095,.016,.069),2,.007)
    for j in [-1,0,1]:
        stroke("Patch stitch",[(-.275+j*.028-.006,-.20,.681),(-.275+j*.028+.006,-.20,.69)],.003,1,5)
    stroke("Resting forepaw",[(-.175,0,1.165),(-.258,-.05,1.035),(-.29,-.11,.854)],[.082,.073,.06],0,12)
    stroke("Can-carrying forepaw",[(.18,-.012,1.15),(.268,-.09,.987),(.302,-.225,1.006)],[.08,.071,.058],0,12)
    for x,y,z in [(-.29,-.11,.84),(.302,-.235,1.0)]:
        oval("Paw",(x,y,z),(.07,.067,.073),0)
    oil_can(.346,-.257,.735)
    for z in [1.295,1.347]:
        oval("Scarf wrap",(0,-.037,z),(.221,.194,.079),2,.11,24)
    scarf_path=[(-.17,.03,1.335),(-.26,.11,1.29),(-.30,.17,1.18),
                (-.31,.20,1.06),(-.30,.21,.95)]
    stroke("Woven scarf end",scarf_path,[.038,.06,.068,.066,.06],2,16,4,(1,.33))
    for j in range(5):
        x=-.30+(j-2)*.022
        stroke("Scarf fringe",[(x,.21,.955),(x,.212,.93),(x+.004,.214,.905)],
               [.006,.005,.003],2,6)
    oval("Scarf knot",(-.18,-.035,1.31),(.073,.069,.075),2)

def bramble():
    oval("Round coat",(0,.075,.65),(.495,.39,.565),0,detail=32)
    oval("Prickle mantle",(0,.118,.93),(.49,.402,.50),0,detail=32)
    for layer in range(8):
        elevation=(-49+layer*18)*pi/180
        count=max(7,round(24*cos(elevation)))
        for j in range(count):
            angle=(j+(layer%2)*.5+.18*sin(j*3.25+layer))*2*pi/count
            n=Vector((sin(angle)*cos(elevation),-cos(angle)*cos(elevation),sin(elevation)))
            if (n.y < -.24 and n.z < .74) or n.z < -.17: continue
            base=Vector((n.x*.475,.118+n.y*.39,.93+n.z*.485))
            length=[.097,.139,.115,.159][(j+layer)%4]
            drift=Vector((.02*sin(j*2),.043,-.022))
            end=base+n*length+drift
            stroke("Swept quill",[base,base.lerp(end,.48)+Vector((0,-.008,.013)),end],
                   [.047,.038,.002],3 if (layer+j)%5==0 else 0,5,1,caps=1)
    oval("Face",(0,-.176,1.064),(.335,.264,.263),1,detail=32)
    oval("Tapered muzzle",(0,-.399,.995),(.18,.17,.111),1,detail=24)
    oval("Nose",(0,-.551,1.014),(.073,.046,.047),4)
    for side in [-1,1]:
        oval("Ear",(side*.294,-.16,1.231),(.092,.052,.096),0)
        oval("Inner ear",(side*.295,-.201,1.235),(.058,.022,.062),3)
        eye(side*.137,-.399,1.12,.78)
        stroke("Silvered brow",[(side*.083,-.389,1.209),(side*.142,-.376,1.23),(side*.215,-.35,1.203)],
               [.018,.028,.009],3)
        def on_face(x,z,gap=.045):
            # Front of the Face ellipsoid plus a gap, never further forward than the bridge.
            u=1-(x/.335)**2-((z-1.064)/.263)**2
            return max(-.176-.264*math.sqrt(max(0,u))-gap,-.47)
        ring=[]
        for j in range(25):
            x=side*.15+.103*cos(j*2*pi/24)
            z=1.119+.099*sin(j*2*pi/24)
            ring.append((x,on_face(x,z),z))
        stroke("Round spectacle rim",ring,.010,4,8,1)
        stroke("Spectacle temple",[(side*.249,on_face(.249,1.13),1.13),(side*.30,-.285,1.145),
               (side*.316,-.175,1.177)],.009,4)
        oval("Slipper foot",(side*.22,-.078,.102),(.154,.186,.095),0)
    stroke("Spectacle bridge",[(-.048,-.471,1.13),(0,-.481,1.154),(.048,-.471,1.13)],.009,4)
    # Woven shawl hangs lower over one shoulder. Insets follow its actual draped surface.
    def cloth(angle,t):
        back=(1-cos(angle))*.5
        z=.918+.066*back-.30*t+.026*sin(2*angle+.2)-.077*t*cos(angle-.55)
        # Fit the hem over both the belly and the mantle, including at the back.
        def surface(cx_y,cz,rx,ry,rz):
            a=(sin(angle)/rx)**2+(cos(angle)/ry)**2
            b=2*cx_y*cos(angle)/ry**2
            c=(cx_y/ry)**2+((z-cz)/rz)**2-1
            return (-b+math.sqrt(max(0,b*b-4*a*c)))/(2*a)
        radius=max(surface(.075,.65,.495,.39,.565),surface(.118,.93,.49,.402,.50),
                   .34+.06*t)+.014+.009*t
        return Vector((radius*sin(angle),-radius*cos(angle),z))
    rows=[0,.06,.23,.46,.70,.81,.85,.91,.96,1]
    sides=48
    verts=[cloth(j*2*pi/sides,t) for t in rows for j in range(sides)]
    faces=[(r*sides+j,(r+1)*sides+j,(r+1)*sides+(j+1)%sides,r*sides+(j+1)%sides)
           for r in range(len(rows)-1) for j in range(sides)]
    shawl=mesh("Woven shoulder shawl",verts,faces,2)
    shawl.data.materials.append(colors[3])
    for face in shawl.data.polygons:
        face.material_index=int(face.index//sides in (5,7))
    thick=shawl.modifiers.new("Selvedge thickness","SOLIDIFY")
    thick.thickness=.015
    for j in range(30):
        angle=2*pi*j/30
        fringe=cloth(angle,1)
        stroke("Shawl fringe",[fringe,fringe+Vector((.014*sin(angle),-.014*cos(angle),-.06))],[.011,.005],3,5,2,caps=1)
        stitch=[cloth(angle+offset,t)+Vector((.003*sin(angle),-.003*cos(angle),0))
                for offset,t in [(-.04,.52),(0,.64),(.04,.52)]]
        stroke("Herringbone stitch",stitch,.006,3,4,2,caps=1)
    clasp=cloth(.25,.38)
    oval("Shawl clasp",clasp+Vector((0,-.012,0)),(.043,.029,.047),3)
    stroke("Left arm",[(-.371,-.125,.718),(-.427,-.216,.608),(-.348,-.312,.577)],[.087,.074,.071],0,12)
    stroke("Stick arm",[(.37,-.12,.748),(.446,-.201,.670),(.524,-.28,.767)],[.089,.073,.07],0,12)
    stroke("Root walking stick",[(.556,-.285,.027),(.533,-.28,.234),(.561,-.286,.473),(.539,-.288,.715),
             (.548,-.28,.835),(.599,-.283,.889),(.643,-.285,.865)],[.027,.031,.025,.035,.043,.031,.014],3,11,4)
    stroke("Root spur",[(.549,-.285,.797),(.51,-.29,.841),(.501,-.289,.87)],[.026,.015,.007],3)
    oval("Stick paw",(.528,-.29,.765),(.075,.062,.067),0)
    oval("Resting paw",(-.348,-.312,.578),(.076,.063,.06),0)


def pip():
    # Scalloped hindwings and long, round-tipped forewings have separate convex shells.
    def wing(side, upper):
        if upper:
            outline=[(.079,.07),(.16,.22),(.39,.405),(.55,.465),(.582,.423),
                     (.541,.317),(.493,.225),(.402,.16),(.298,.111),(.175,.048)]
            cx,cz=.326,.24
        else:
            outline=[(.07,.035),(.23,.117),(.414,.103),(.421,.016),(.398,-.055),
                     (.35,-.109),(.331,-.178),(.25,-.156),(.195,-.178),(.119,-.11)]
            cx,cz=.249,-.022
        knots=[Vector((x,0,z)) for x,z in outline]
        perimeter=catmull([knots[-1],*knots,knots[0],knots[1]],4)[4:-5]
        n=len(perimeter)
        def point(x,z,depth):
            return (side*x,.013+.235*x+.10*z+depth+(.034 if not upper else 0),.28+z)
        verts=[]
        faces=[]
        bands=[]
        scales=[.07,.30,.54,.71,.78,.84,.94,1]
        for direction in [-1,1]:
            start=len(verts)
            for t in scales:
                for v in perimeter:
                    verts.append(point(cx+(v.x-cx)*t,cz+(v.z-cz)*t,direction*(.006+.027*(1-t*t))))
            faces.append(tuple(start+j for j in range(n)))
            bands.append(0)
            for k in range(len(scales)-1):
                for j in range(n):
                    a=start+k*n+j
                    b=start+k*n+(j+1)%n
                    faces.append((a,b,b+n,a+n))
                    bands.append([0,0,0,1,0,0,2][k])
        rim=(len(scales)-1)*n
        step=len(scales)*n
        for j in range(n):
            a=rim+j
            b=rim+(j+1)%n
            faces.append((a,b,b+step,a+step))
            bands.append(2)
        obj=mesh(("Forewing" if upper else "Hindwing")+("_L" if side>0 else "_R"),verts,faces,0)
        obj.data.materials.append(colors[1])
        obj.data.materials.append(colors[2])
        for face,ix in zip(obj.data.polygons,bands):
            face.material_index=ix
        import bmesh
        bm=bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
        bm.to_mesh(obj.data)
        bm.free()
        if upper:
            for d in [-1,1]:
                for x,z,rx,rz in [(.355,.255,.036,.059),(.413,.302,.012,.019),(.302,.22,.012,.017)]:
                    oval("Lantern seed marking",point(x,z,d*.033),(rx,.009,rz),1,side*.63,14)
    for side in [-1,1]:
        wing(side,False)
        wing(side,True)
    oval("Velvet abdomen",(0,.002,.191),(.073,.075,.144),2,detail=24)
    for j in range(3):
        oval("Abdominal band",(0,-.017,.134+j*.041),(.061+j*.005,.062,.031),0)
    oval("Lantern spark",(0,-.047,.111),(.047,.042,.052),3)
    oval("Fluffy thorax",(0,-.022,.313),(.131,.106,.136),1,detail=32)
    for j in range(12):
        angle=2*pi*j/12
        base=Vector((.112*sin(angle),-.022+.084*cos(angle),.299))
        tip=base+Vector((.041*sin(angle),.028*cos(angle),-.049-.016*cos(3*angle)))
        stroke("Silk ruff tuft",[base,base.lerp(tip,.5),tip],[.034,.029,.009],1,12,3)
    oval("Head",(0,-.051,.437),(.122,.102,.109),0,detail=32)
    for side in [-1,1]:
        oval("Moth eye",(side*.067,-.127,.446),(.049,.028,.057),4,side*.19,24)
        oval("Glint",(side*.069-.013,-.15,.466),(.012,.007,.015),3)
        stem=[(side*.052,-.038,.518),(side*.08,-.040,.591),(side*.145,-.034,.672),(side*.205,-.021,.701)]
        stroke("Feathery feeler",stem,[.013,.012,.009,.003],2)
        for j in range(7):
            t=j/7
            x=.091+.101*t
            z=.61+.09*t-.016*t*t
            for sign in [-1,1]:
                stroke("Feeler barb",[(side*x,-.034,z),(side*(x+sign*.018),-.033,z+.019),
                         (side*(x+sign*.032),-.03,z+.033-.015*t)],[.007,.006,.001],0,6,2)
        for j in range(3):
            stroke("Moth foot",[(side*.063,-.016,.255+j*.022),(side*(.103+.014*j),-.07,.21+j*.02),
                   (side*(.121+.018*j),-.091,.219+j*.025)],[.009,.006,.003],2,7)


def tansy_ear(label, knots, widths):
    """Cupped ear with a tapered inset, swept along its own listening pose."""
    path = catmull([Vector(point) for point in knots], 5)
    sides = 24
    vertices = []
    faces = []
    for i, center in enumerate(path):
        segment = min(i // 5, len(knots) - 2)
        u = (i - segment * 5) / 5
        width = widths[segment] * (1-u) + widths[segment+1] * u
        tangent = path[min(i+1,len(path)-1)] - path[max(0,i-1)]
        across = Vector((tangent.z, 0, -tangent.x)).normalized()
        inset = .06 + .84*sin(pi*i/(len(path)-1))**.72
        for j in range(sides):
            # Follow the curved lining edge with the same vertex columns on every ring.
            column = j if j <= sides//2 else j-sides
            k = abs(column)
            angle = k*inset/5 if k <= 5 else inset+(pi-inset)*(k-5)/(sides//2-5)
            angle = math.copysign(angle, column)
            vertices.append(center + across*width*sin(angle) + Vector((0,-.40*width*cos(angle),0)))
    for i in range(len(path)-1):
        for j in range(sides):
            a=i*sides+j
            b=i*sides+(j+1)%sides
            faces.append((a,b,b+sides,a+sides))
    faces += [tuple(reversed(range(sides))),tuple(range(len(vertices)-sides,len(vertices)))]
    obj=mesh(label, vertices, faces, 0)
    obj.data.materials.append(colors[3])
    for face in list(obj.data.polygons)[:-2]:
        side=face.index%sides
        if side < 5 or side >= sides-5:
            face.material_index=1

def tansy():
    oval("Cottontail body",(0,.045,.49),(.247,.225,.33),0,detail=24)
    for side in [-1,1]:
        x=.16*side
        oval("Hopping haunch",(x,.07,.32),(.137,.163,.21),0,side*.12,24)
        foot=oval("Long rabbit foot",(x,-.092,.105),(.114,.22,.088),0,detail=24)
        foot.rotation_euler.z=side*.14
    oval("Powder puff tail",(0,.268,.34),(.137,.128,.13),1,detail=24)
    # Flared rain cape with an asymmetric hem, cut to clear the tail.
    sections=[(.421,.285,.239),(.442,.295,.25),(.482,.288,.245),
              (.64,.259,.207),(.764,.251,.174),(.845,.213,.145),(.88,.155,.121)]
    cape=lathe("Waxed ferry cape",[(z,rx,ry,0,.012) for z,rx,ry in sections],2,40)
    for v in cape.data.vertices:
        v.co.z+=.041*(v.co.y/.25)*max(0,(.70-v.co.z)/.28)
        if v.co.y > .012:
            v.co.y += .32*(v.co.y-.012)
    collar=oval("Folded storm collar",(0,.044,.842),(.244,.178,.094),2,detail=24)
    oval("Hood folded on back",(0,.151,.735),(.203,.113,.138),2,detail=16)
    stroke("Cape front binding",[(.035,-.141,.836),(.038,-.183,.714),(.043,-.217,.52),(.049,-.227,.395)],.009,3)
    for z,y in [(.785,-.16),(.69,-.197)]:
        stroke("Wood toggle",[(.014,y-.008,z),(.068,y-.008,z+.009)],.012,3)
    # The envelope and its seal remain visible when the courier is holding the paddle.
    block("Folded letter",(-.129,-.198,.611),(.146,.029,.104),1,.01)
    stroke("Envelope fold",[(-.197,-.215,.652),(-.129,-.217,.613),(-.061,-.215,.652)],.0035,3,6)
    oval("Wax seal",(-.129,-.22,.614),(.015,.008,.015),3,detail=12)
    block("Letter pocket",(-.129,-.203,.552),(.161,.044,.072),2,.012)
    stroke("Pocket welt",[(-.204,-.225,.582),(-.13,-.229,.578),(-.054,-.225,.582)],.008,3)
    for side,end in [(-1,(-.264,-.105,.522)),(1,(.324,-.159,.637))]:
        elbow=(side*.265,-.007,.595)
        stroke("Foreleg",[(side*.198,.004,.74),elbow,end],[.073,.064,.05],0,12)
        oval("Mitten paw",end,(.063,.065,.066),0,detail=20)
    # A leaf-shaped paddle with a carved central rib and a palm grip.
    blade=lathe("Leaf paddle blade",[(.085,.016,.008,.496,-.164),(.115,.053,.018,.483,-.164),
                 (.209,.086,.023,.455,-.164),(.288,.066,.021,.435,-.164),
                 (.365,.029,.016,.412,-.164),(.390,.017,.015,.402,-.164)],3,24)
    stroke("Paddle shaft",[(.404,-.164,.379),(.33,-.164,.626),(.264,-.164,.87)],.018,3,12)
    stroke("Paddle grip",[(.234,-.164,.881),(.264,-.164,.872),(.291,-.164,.859)],.019,3,10)
    stroke("Blade rib",[(.485,-.18,.119),(.455,-.188,.212),(.402,-.18,.383)],[.003,.008,.008],2,7)
    oval("Rabbit head",(0,-.016,1.033),(.282,.232,.246),0,-.035,32)
    tansy_ear("Upright listening ear",[(-.12,-.006,1.208),(-.143,.005,1.321),(-.178,.022,1.478),
              (-.213,.039,1.613),(-.225,.037,1.673),(-.229,.035,1.687)],
              [.038,.077,.093,.063,.031,.004])
    tansy_ear("Folded listening ear",[(.119,.012,1.207),(.159,.019,1.333),(.228,.032,1.412),
              (.32,.028,1.400),(.383,.006,1.314),(.411,-.018,1.232),(.413,-.021,1.205)],
              [.038,.066,.077,.081,.073,.044,.005])
    for side in [-1,1]:
        eye(side*.108,-.219,1.065,.9)
        stroke("Brow",[(side*.084,-.214,1.135),(side*.121,-.199,1.151+(.01 if side<0 else 0)),
               (side*.152,-.178,1.139)],[.006,.011,.004],4)
        oval("Cream muzzle",(side*.048,-.235,.981),(.075,.052,.055),1,side*.16,20)
        for j in range(3):
            oval("Muzzle freckle",(side*(.074+.013*(j%2)),-.282,.978+.011*j),(.004,.004,.004),3,detail=10)
    oval("Lower lip",(0,-.222,.94),(.051,.029,.033),1)
    oval("Soft nose",(0,-.277,1.018),(.034,.024,.022),3,detail=14)


def render_cast(name, scale):
    from mathutils import Vector
    scene=bpy.context.scene
    objects=list(scene.objects)
    # Apply approval-pose accessory thickness and preserve all individual parts for rigging.
    for obj in objects:
        bpy.context.view_layer.objects.active=obj
        for mod in list(obj.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)
        obj.location*=scale
        obj.scale*=scale
    bpy.context.view_layer.update()
    corners=[obj.matrix_world @ Vector(p) for obj in objects for p in obj.bound_box]
    low=min(v.z for v in corners)
    for obj in objects:
        obj.location.z-=low
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="SELECT")
    scene.render.engine="CYCLES"
    scene.cycles.samples=8
    scene.cycles.use_denoising=True
    scene.render.film_transparent=True
    scene.render.resolution_x=600
    scene.render.resolution_y=600
    scene.render.resolution_percentage=100
    scene.render.image_settings.color_mode="RGBA"
    scene.view_settings.view_transform="Standard"
    scene.world.color=(.42,.42,.42)
    bbmin=Vector([min(v[i] for v in corners) for i in range(3)])
    bbmax=Vector([max(v[i] for v in corners) for i in range(3)])
    center=(bbmin+bbmax)*.5
    center.z-=low
    height=bbmax.z-low
    def light(label,offset,power,size):
        bpy.ops.object.light_add(type="AREA",location=center+Vector(offset)*height)
        o=bpy.context.object
        o.name=label
        o.rotation_euler=(center-o.location).to_track_quat("-Z","Y").to_euler()
        o.data.energy=power*height**2
        o.data.shape="DISK"
        o.data.size=size*height
    light("Softbox",(-1.4,-2,2),140,2)
    light("Fill",(1.6,-1.1,.75),60,1.7)
    light("Rim",(.4,1.8,1.6),160,1.4)
    bpy.ops.object.camera_add()
    cam=bpy.context.object
    scene.camera=cam
    cam.data.type="ORTHO"
    angles=[("front",0),("three_quarter",35),("side",90),("back",180)]
    # Frame the true projected geometry rather than loose object bounding boxes.
    points=[obj.matrix_world @ v.co for obj in objects for v in obj.data.vertices]
    extent=height
    frames=[]
    for label,degrees in angles:
        theta=math.radians(degrees)
        direction=Vector((sin(theta),-cos(theta),.12)).normalized()
        rotation=(-direction).to_track_quat("-Z","Y")
        right=rotation @ Vector((1,0,0))
        up=rotation @ Vector((0,1,0))
        xs=[v.dot(right) for v in points]
        ys=[v.dot(up) for v in points]
        focus=right*((min(xs)+max(xs))/2)+up*((min(ys)+max(ys))/2)+direction*direction.dot(center)
        extent=max(extent,max(xs)-min(xs),max(ys)-min(ys))
        frames.append((label,focus+direction*(height*4+1),rotation))
    cam.data.ortho_scale=extent*1.14
    for label,position,rotation in frames:
        for folder in (CAST,Path(__import__("tempfile").gettempdir())):
            if shutil.disk_usage(folder).free < 512*1024**2:
                raise OSError("Insufficient space for turnaround: "+str(folder))
        cam.location=position
        cam.rotation_euler=rotation.to_euler()
        scene.render.filepath=str(CAST/(name+"_"+label+".png"))
        bpy.ops.render.render(write_still=True)
    print("CAST MODEL",name,"height",round(height,3),"metres",flush=True)

if __name__=="__main__":
    CAST.mkdir(parents=True,exist_ok=True)
    MODELS.mkdir(parents=True,exist_ok=True)
    cast = [("Willow",willow,1),("Elder_Bramble",bramble,1),("Pip",pip,.42),("Tansy",tansy,1)]
    requested = set(sys.argv[sys.argv.index("--")+1:]) if "--" in sys.argv else set()
    approval = "--approval" in requested
    requested.discard("--approval")
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from mosshollow_export import publish
    from mosshollow_rig import make_mouth
    unknown = requested.difference(name for name, _, _ in cast)
    if unknown:
        raise ValueError("Unknown cast member: " + ", ".join(sorted(unknown)))
    for name,build,scale in cast:
        if requested and name not in requested:
            continue
        bpy.ops.wm.read_factory_settings(use_empty=False)
        bpy.ops.object.select_all(action="SELECT")
        bpy.ops.object.delete()
        colors=palette(name)
        build()
        if approval:
            render_cast(name,scale)
        else:
            make_mouth(name,oval)
            publish(name,scale,PROJECT)

