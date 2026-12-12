"""Mosshollow world kit: a village in a giant fallen log and stumps on a misty pond shore.

Run:  blender -b --factory-startup --python-exit-code 1 -P mosshollow_world.py -- [Piece ...]
Pieces: Terrain FallenLog TreeLine LanternTower Burrow NoodleStall PostBoat (default: all).

All pieces share one diorama coordinate frame (Blender Z up, front = -Y, pond surface z = -0.15),
so three.js loads every GLB at the origin. Objects named FrontWall_* are the removable front walls
for interior shots; empties named Anchor_<Prop>_* mark where the approved props (Lantern, Teapot,
Barrel, OilCan) are instanced, with the empty's scale as the prop scale.
Every surface is baked like the cast (albedo + AO/wear/ramp mask + normal), one atlas per GLB.
"""
import bpy
import bmesh
import math
import random
import sys
from math import sin, cos, pi
from pathlib import Path
from mathutils import Matrix, Vector, noise

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mosshollow_chars as art
from mosshollow_bake import bake, select
from mosshollow_export import embed_mask
from mosshollow_rig import prepare

PROJECT = art.PROJECT
OUT = PROJECT / "public/mosshollow/world"
WATER = -.15

def nz(p, f=1.0, seed=0.0):
    return noise.noise(Vector((p[0]*f+seed, p[1]*f+seed*1.7, p[2]*f-seed*.6)))

def smooth(a, b, x):
    t = max(0.0, min(1.0, (x-a)/(b-a)))
    return t*t*(3-2*t)

# ------------------------------------------------------------------ helpers
def paint_faces(obj, fm):
    slots = sorted(set(fm))
    obj.data.materials.clear()
    for c in slots:
        obj.data.materials.append(art.colors[c])
    for face, c in zip(obj.data.polygons, fm):
        face.material_index = slots.index(c)

def fix_normals(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()

def bake_transform(obj):
    obj.data.transform(obj.matrix_world)
    obj.matrix_world.identity()
    obj.data.update()

def wobble(obj, amp, freq=2.0, seed=0.0):
    """Hand-made unevenness: push vertices along their normals by smooth noise."""
    bake_transform(obj)
    for v in obj.data.vertices:
        v.co += v.normal * amp * nz(v.co, freq, seed)
    obj.data.update()
    return obj

def glow(index, strength=2.2):
    sh = art.colors[index].node_tree.nodes.get("Principled BSDF")
    sh.inputs["Emission Color"].default_value = art.colors[index].diffuse_color
    sh.inputs["Emission Strength"].default_value = strength

def anchor(name, location, scale=1.0, rotation=(0, 0, 0)):
    e = bpy.data.objects.new(name, None)
    e.location = location
    e.rotation_euler = rotation
    e.scale = (scale,)*3
    e.empty_display_size = .3
    bpy.context.collection.objects.link(e)
    return e

def plank(name, center, size, color, seed, bevel=.025, tilt=.025):
    b = art.block(name, center, size, color, bevel)
    random.seed(seed)
    b.rotation_euler = (random.uniform(-tilt, tilt), random.uniform(-tilt, tilt), random.uniform(-tilt*1.5, tilt*1.5))
    return wobble(b, .012, 3.0, seed)

def facing(obj, direction):
    """Rotate so local -Y (the authored front) points along direction."""
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = (-Vector(direction)).to_track_quat("Y", "Z")
    return obj

def shell(names, P, nu, nv, wrap, group, mats=(0, 1, 1)):
    """Thick shell from a parametric surface P(u, v, depth 0 outer / 1 inner) split into cell groups.
    Each group becomes its own closed solid: outer + inner skins and flat-shaded side walls wherever
    a neighbouring cell belongs to another group or is a hole (group None)."""
    cells = {}
    for i in range(nu):
        for j in range(nv):
            g = group(i, j)
            if g is not None:
                cells[(i, j)] = g
    built = {}
    for g, label in names.items():
        index, verts, faces, fm, flat = {}, [], [], [], []
        def v(i, j, d):
            jj = j % nv if wrap else j
            k = (i, jj, d)
            if k not in index:
                index[k] = len(verts)
                verts.append(P(i/nu, jj/nv, d))
            return index[k]
        def other(i, j):
            if wrap: j %= nv
            if i < 0 or i >= nu or j < 0 or j >= nv: return True
            return cells.get((i, j)) != g
        for (i, j), cg in cells.items():
            if cg != g: continue
            faces.append((v(i, j, 0), v(i+1, j, 0), v(i+1, j+1, 0), v(i, j+1, 0))); fm.append(mats[0]); flat.append(False)
            faces.append((v(i, j+1, 1), v(i+1, j+1, 1), v(i+1, j, 1), v(i, j, 1))); fm.append(mats[1]); flat.append(False)
            sides = []
            if other(i-1, j): sides.append((v(i, j, 0), v(i, j+1, 0), v(i, j+1, 1), v(i, j, 1)))
            if other(i+1, j): sides.append((v(i+1, j+1, 0), v(i+1, j, 0), v(i+1, j, 1), v(i+1, j+1, 1)))
            if other(i, j-1): sides.append((v(i+1, j, 0), v(i, j, 0), v(i, j, 1), v(i+1, j, 1)))
            if other(i, j+1): sides.append((v(i, j+1, 0), v(i+1, j+1, 0), v(i+1, j+1, 1), v(i, j+1, 1)))
            for sface in sides:
                faces.append(sface); fm.append(mats[2]); flat.append(True)
        obj = art.mesh(label, verts, faces, mats[0])
        paint_faces(obj, fm)
        for face, f in zip(obj.data.polygons, flat):
            face.use_smooth = not f
        fix_normals(obj)
        built[g] = obj
    return built

def frame_strokes(name, points_list, radius, color):
    for pts in points_list:
        art.stroke(name, pts, radius, color, 8, 2)

def mushroom(x, y, z, s, seed, cap=6, stem=7, spots=True):
    random.seed(seed)
    art.lathe("Mushroom stem", [(z, .09*s, .09*s, x, y), (z+.25*s, .075*s, .075*s, x, y), (z+.5*s, .07*s, .07*s, x, y)], stem, 12, 1)
    art.lathe("Mushroom cap", [(z+.42*s, .05*s, .05*s, x, y), (z+.44*s, .26*s, .26*s, x, y), (z+.5*s, .3*s, .3*s, x, y),
              (z+.62*s, .24*s, .24*s, x, y), (z+.72*s, .08*s, .08*s, x, y)], cap, 16, 2)
    if spots:
        for k in range(3):
            a = random.uniform(0, 2*pi)
            art.oval("Mushroom cap spot", (x+.17*s*cos(a), y+.17*s*sin(a), z+.6*s), (.04*s, .04*s, .02*s), stem, detail=8)

def cattail(x, y, z, h, seed):
    random.seed(seed)
    lean = Vector((random.uniform(-.12, .12), random.uniform(-.12, .12), 0))
    top = Vector((x, y, z+h)) + lean
    art.stroke("Cattail stem", [(x, y, z), Vector((x, y, z+h*.5))+lean*.3, top], [.018, .014, .01], 8, 5, 2, caps=1)
    art.oval("Cattail head", top-Vector((0, 0, .18)), (.045, .045, .15), 9, detail=10)
    for k in range(2):
        a = random.uniform(0, 2*pi)
        tip = Vector((x+.35*cos(a), y+.35*sin(a), z+h*.75))
        art.stroke("Reed blade moss", [(x, y, z), ((x+tip.x)/2, (y+tip.y)/2, z+h*.55), tip], [.025, .02, .002], 8, 4, 2, (1, .3), caps=1)

# ------------------------------------------------------------------ shared layout
def shore(x): return -2.0 + .9*sin(x*.27+.4) + .5*sin(x*.61)

def height(x, y):
    d = y - shore(x)
    h = .07*nz((x, y, 0), .35, 2)
    h += 2.6*smooth(12, 26, y) + .6*nz((x, y, 1), .12, 5)*smooth(12, 22, y)
    return h*smooth(-.3, .6, d) + (-.85)*(1-smooth(-3.0, .2, d))

# The giant log is authored straight along X (centred on x = 0, axis at y = LOG_Y) and then turned
# LOG_ROT about that point, so its ring-cut end swings toward the pond (front left) and the
# upturned root plate stands at the back right.
LOG_Y, LOG_Z, LOG_R, LOG_L, LOG_T = 8.2, 2.75, 3.3, 15.0, .32
LOG_ROT = math.radians(20)
LOG_ZF = .75                      # room floor
TOWER, TOWER_S = (12.8, 3.0), 1.45

def log_xf(p):
    p = Vector(p); c, s = cos(LOG_ROT), sin(LOG_ROT)
    y = p.y-LOG_Y
    return Vector((p.x*c - y*s, LOG_Y + p.x*s + y*c, p.z))

def log_local(x, y):
    c, s = cos(LOG_ROT), sin(LOG_ROT); y -= LOG_Y
    return x*c + y*s, LOG_Y - x*s + y*c

def transform_scene(M):
    bpy.context.view_layer.update()   # objects placed via .location still carry a stale identity matrix_world
    for o in bpy.context.scene.objects:
        o.matrix_world = M @ o.matrix_world

def mark(name, p):
    e = anchor(name, p, 1.0); e.empty_display_size = .15
    return e

# ------------------------------------------------------------------ pieces
def fallen_log():
    """The giant fallen log (6.6 m across, 15 m long): a hollowed home with a removable front wall, a round
    door and round windows set into the curve, a ring-cut end toward the pond, an upturned root plate at the
    far end, and moss hanging off the top."""
    glow(5)
    def rad(x):
        u = (x+LOG_L/2)/LOG_L
        return LOG_R*(1-.05*(2*u-1)**2)
    def P(u, v, d):
        x = -LOG_L/2 + u*LOG_L
        a = (v-.5)*2*pi
        r = rad(x)
        if d == 0:
            r += .07*abs(sin(a*26+1.3*sin(x*.6))) + .05*nz((x, cos(a), sin(a)), .7, 3)
        else:
            r -= LOG_T
        return Vector((x, LOG_Y-r*cos(a), LOG_Z+r*sin(a)))
    door = (1.65, .62, -22.0, 17.5)        # centre x, half width (m), centre angle, half angle (deg)
    windows = [(-2.3, .55, 15.0, 9.5), (-.35, .55, 15.0, 9.5), (4.6, .42, 40.0, 7.5)]
    back_window = (-1.2, .5, 140.0, 9.0)
    def inside(x, deg, e): return ((x-e[0])/e[1])**2 + ((deg-e[2])/e[3])**2 < 1
    def group(i, j):
        x = -LOG_L/2 + (i+.5)*LOG_L/nu
        deg = math.degrees(((j+.5)/nv-.5)*2*pi)
        if inside(x, deg, door) or inside(x, deg, back_window) or any(inside(x, deg, w) for w in windows): return None
        if abs(x) < 3.55 and -46 < deg < 80: return "front"
        return "back"
    nu, nv = 46, 104
    shell({"front": "FrontWall_Log bark", "back": "Log shell bark"}, P, nu, nv, True, group, (0, 1, 1))

    def surf(x, deg, out=0.0, inner=False):
        a = math.radians(deg)
        r = (rad(x)-LOG_T if inner else rad(x)) + out
        return Vector((x, LOG_Y-r*cos(a), LOG_Z+r*sin(a)))
    def ring(e, out, inner=False, n=28):
        return [surf(e[0]+e[1]*1.08*cos(t*2*pi/n), e[2]+e[3]*1.08*sin(t*2*pi/n), out, inner) for t in range(n+1)]
    # Round door: an oval slab recessed in the opening, plank grooves, iron straps, knob, round frame.
    d = art.oval("FrontWall_Log round door plank", surf(door[0], door[2], -.16), (door[1]-.02, .06, 3.3*math.radians(door[3])-.02), 4, detail=28)
    d.rotation_euler.x = -math.radians(door[2])
    for k in (-1, 0, 1):
        art.stroke("FrontWall_Log door groove", [surf(door[0]+k*.2, door[2]+s*15.5*math.sqrt(1-(k*.2/door[1])**2), -.1) for s in (-1, 0, 1)], .015, 0, 4, 2)
    for dz in (-9, 6):
        art.stroke("FrontWall_Log door strap iron", [surf(door[0]-.5, door[2]+dz, -.09), surf(door[0]-.05, door[2]+dz, -.08), surf(door[0]+.2, door[2]+dz, -.09)], .025, 6, 4, 2)
    art.oval("FrontWall_Log door knob brass", surf(door[0]+.4, door[2]-1, -.05), (.06, .06, .06), 6, detail=12)
    art.stroke("FrontWall_Log door frame wood", ring(door, .07), .075, 3, 8, 2)
    for k, (top, depth) in enumerate([(.44, .38), (.22, .4)]):
        base = surf(door[0], door[2]-door[3], 0)
        plank("Door step plank", (door[0], base.y-.32-k*.38, top/2), (1.5-k*.2, depth, top), 3, 11+k)
    # Round windows with cross mullions; flower boxes under the two lower ones.
    for k, w in enumerate(windows):
        pane = art.oval("FrontWall_Log window glow", surf(w[0], w[2], -.14), (w[1], .03, 3.3*math.radians(w[3])), 5, detail=24)
        pane.rotation_euler.x = -math.radians(w[2])
        art.stroke("FrontWall_Log window frame wood", ring(w, .06), .055, 3, 8, 2)
        art.stroke("FrontWall_Log window mullion wood", [surf(w[0]-w[1], w[2], -.08), surf(w[0], w[2], -.08), surf(w[0]+w[1], w[2], -.08)], .03, 3, 6, 1)
        art.stroke("FrontWall_Log window mullion wood", [surf(w[0], w[2]-w[3], -.08), surf(w[0], w[2], -.08), surf(w[0], w[2]+w[3], -.08)], .03, 3, 6, 1)
        if k < 2:
            box = art.block("FrontWall_Log flower box plank", surf(w[0], w[2]-w[3]-3, .2), (w[1]*2+.3, .3, .22), 3, .03)
            box.rotation_euler.x = -math.radians(w[2]-w[3])
            random.seed(k+5)
            for f in range(7):
                art.oval("FrontWall_Log window flower", surf(w[0]-w[1]-.05+f*(w[1]*2+.1)/6, w[2]-w[3]-1, .3), (.08, .08, .08), [4, 7, 5, 6][f % 4], detail=10)
    # Lantern hook beside the door.
    hook = surf(door[0]+1.05, door[2]+12, .02)
    tip = hook+Vector((0, -.5, .1))
    art.stroke("FrontWall_Log lantern hook iron", [hook, hook+Vector((0, -.3, .12)), tip], .03, 6, 6, 2)
    anchor("Anchor_Lantern_FrontWallDoor", tip-Vector((0, 0, .5)), .45)

    # Moss blanket, hanging moss and tiny toadstools on the top.
    random.seed(4)
    for k in range(18):
        x = random.uniform(-7.0, 7.0); deg = random.uniform(62, 122)
        art.oval("Moss cushion", surf(x, deg, .03), (random.uniform(.7, 1.5), random.uniform(.5, 1.0), .22), 2 if k % 3 else 9, detail=16)
    for k in range(30):
        x = random.uniform(-7.2, 7.2)
        deg = random.choice((random.uniform(52, 66), random.uniform(118, 130)))
        p0 = surf(x, deg, .06)
        out = Vector((0, -cos(math.radians(deg)), 0)).normalized()*(1 if deg < 90 else 1)
        L = random.uniform(.8, 1.9)
        art.stroke("Hanging moss strand", [p0, p0+out*.22-Vector((0, 0, L*.45)), p0+out*.26-Vector((0, 0, L))], [.08, .06, .02], 2 if k % 2 else 9, 6, 2)
    for k in range(7):
        x = random.uniform(-6, 6); deg = random.uniform(80, 100)
        c = surf(x, deg, .05)
        mushroom(c.x, c.y, c.z, random.uniform(.5, .9), 40+k, 4, 7)
    for k, (x, deg) in enumerate([(-6.2, 2), (-5.8, 10), (-6.0, -6), (5.6, 10), (6.0, 2), (-4.5, 32), (3.6, -30)]):
        f = art.oval("Bracket fungus cap", surf(x, deg, .1), (.36-.05*(k % 2), .24, .08), 6 if k % 3 else 4, detail=16)
        f.rotation_euler.x = -math.radians(deg)*.5
    top = surf(2.6, 95)
    art.stroke("Stove pipe brass", [(2.6, LOG_Y+.9, 1.6), (2.6, LOG_Y+.9, top.z-.4), (2.6, LOG_Y+.9, top.z+.8)], .12, 6, 10, 2)
    art.lathe("Stove pipe cap brass", [(top.z+.8, .22, .22, 2.6, LOG_Y+.9), (top.z+.88, .27, .27, 2.6, LOG_Y+.9), (top.z+.97, .06, .06, 2.6, LOG_Y+.9)], 6, 20, 1)

    # Ring-cut end (toward the pond): pale end grain, wobbly growth rings, radial checks, bark rim.
    xe = -LOG_L/2
    re = rad(xe)
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=re-.03, depth=.16, location=(xe+.06, LOG_Y, LOG_Z), rotation=(0, pi/2, 0))
    cap = bpy.context.object; cap.name = "Log end grain wood"; cap.data.materials.append(art.colors[3])
    for k, rr in enumerate([.22+.27*i for i in range(11)]):
        pts = [(xe-.03, LOG_Y+rr*(1+.03*sin(3*t*2*pi/40+k))*cos(t*2*pi/40), LOG_Z+rr*(1+.03*sin(3*t*2*pi/40+k))*sin(t*2*pi/40)) for t in range(41)]
        art.stroke("Log end growth ring wood", pts, .022 if k % 3 else .03, 0 if k % 2 else 1, 5, 1)
    for k, a in enumerate((.4, 2.3, 4.1)):
        art.stroke("Log end check crack", [(xe-.04, LOG_Y+.3*cos(a), LOG_Z+.3*sin(a)), (xe-.04, LOG_Y+1.6*cos(a+.08), LOG_Z+1.6*sin(a+.08)), (xe-.04, LOG_Y+2.7*cos(a), LOG_Z+2.7*sin(a))], [.03, .025, .01], 8, 4, 2)
    art.stroke("Log end bark rim", [(xe+.02, LOG_Y+(re+.04)*cos(t*2*pi/48), LOG_Z+(re+.04)*sin(t*2*pi/48)) for t in range(49)], .12, 0, 8, 1)

    # Upturned root plate at the far end: an earth disc with roots splaying out and down into the ground.
    xr = LOG_L/2+.3
    plate = art.oval("Root plate earth stone", (xr+.25, LOG_Y, LOG_Z-.1), (.55, 4.3, 3.9), 8, detail=32)
    wobble(plate, .18, .9, 5)
    random.seed(13)
    for k in range(16):
        a = k*2*pi/16+random.uniform(-.12, .12)
        s0 = Vector((xr+.4, LOG_Y+3.4*cos(a), LOG_Z-.1+3.2*sin(a)))
        dirr = Vector((0, cos(a), sin(a)))
        mid = s0+dirr*1.0+Vector((.9, 0, 0))
        if sin(a) < .2:
            end = Vector((xr+random.uniform(1.4, 2.6), s0.y+dirr.y*1.6, -.3))
        else:
            end = mid+dirr*random.uniform(.8, 1.6)+Vector((random.uniform(.3, .9), 0, random.uniform(-.6, .2)))
        r = art.stroke("Giant root bark", [s0, mid, end], [.34, .2, .05], 0, 8, 3)
        wobble(r, .05, 1.5, k)
    for k in range(10):
        a = random.uniform(0, 2*pi); rr = random.uniform(.6, 3.0)
        art.oval("Root plate stone", (xr+.75, LOG_Y+rr*cos(a), LOG_Z-.1+rr*sin(a)), (.14, .3, .24), 5, detail=12)

    # Interior room (local frame) between plank partitions; built to read through the removed front wall.
    zf, ri = LOG_ZF, LOG_R-LOG_T
    for sgn in (-1, 1):
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=ri-.03, depth=.12, location=(sgn*3.6, LOG_Y, LOG_Z), rotation=(0, pi/2, 0))
        wall = bpy.context.object; wall.name = "Interior partition plank"; wall.data.materials.append(art.colors[3])
    half = math.sqrt(ri**2-(zf-LOG_Z)**2)-.1
    n = int(2*half/.26)
    for k in range(n):
        plank("Floor plank", (0, LOG_Y-half+.13+k*.26, zf), (7.1, .25, .08), 3, 30+k, .015, .004)
    def wall_plank(name, x0, x1, deg, r, w, th, color, seed):
        a = math.radians(deg)
        b = art.block(name, ((x0+x1)/2, LOG_Y-r*cos(a), LOG_Z+r*sin(a)), (x1-x0, th, w), color, .015)
        random.seed(seed)
        b.rotation_euler = (pi-a+random.uniform(-.01, .01), random.uniform(-.006, .006), random.uniform(-.006, .006))
        return wobble(b, .008, 3.0, seed)
    # Curved wainscot of boards following the log wall, arched ribs above, bark showing between.
    deg = 166.0
    k = 0
    while deg < 222:
        wall_plank("Log wall plank", -3.52, 3.52, deg+4.25, ri-.04, .42, .05, 3 if k % 3 else 1, 200+k)
        deg += 8.5; k += 1
    art.stroke("Wainscot rail wood", [(x, LOG_Y+(ri-.08)*-cos(math.radians(166)), LOG_Z+(ri-.08)*sin(math.radians(166))) for x in (-3.5, 0, 3.5)], .06, 3, 6, 1)
    for x in (-3.2, -2.25, -.1, 1.9, 3.2):
        art.stroke("Interior rib wood", [surf(x, dg, -.08, True) for dg in range(64, 223, 9)], .075, 3, 8, 1)
    # Small round window in the back wall (open to the sky), framed inside and out.
    art.stroke("Back window frame wood", ring(back_window, -.03, True), .06, 3, 8, 2)
    art.stroke("Back window frame wood", ring(back_window, .06), .06, 3, 8, 2)
    bw = back_window
    art.stroke("Back window mullion wood", [surf(bw[0]-bw[1], bw[2], -.12, True), surf(bw[0]+bw[1], bw[2], -.12, True)], .025, 3, 6, 1)
    art.stroke("Back window mullion wood", [surf(bw[0], bw[2]-bw[3], -.12, True), surf(bw[0], bw[2]+bw[3], -.12, True)], .025, 3, 6, 1)
    # Shelves with jars, books and a potted sprig.
    def back_y(z): return LOG_Y + math.sqrt(ri**2-(z-LOG_Z)**2)
    for (x0, x1, z) in [(-3.3, -.6, 2.05), (-3.3, -1.7, 2.85), (.6, 2.1, 2.75)]:
        y = back_y(z)-.22
        plank("Wall shelf plank", ((x0+x1)/2, y, z), (x1-x0, .36, .06), 3, int(z*100+x0*10))
        for x in (x0+.15, x1-.15):
            art.stroke("Shelf bracket wood", [(x, y+.16, z-.3), (x, y-.05, z-.03)], .025, 3, 5, 1)
    random.seed(8)
    x = -3.15
    for k in range(6):                                   # jars on the lower shelf
        h = random.uniform(.12, .18)
        art.oval("Pantry jar glaze", (x, back_y(2.05)-.24, 2.08+h), (.1, .1, h), [7, 4, 2, 6, 7, 5][k], detail=14)
        art.oval("Pantry jar lid cloth", (x, back_y(2.05)-.24, 2.1+2*h), (.08, .08, .025), [4, 6, 7][k % 3], detail=10)
        x += .27
        if k == 3: x += .35
    x = -3.15
    for k in range(9):                                   # books on the upper shelf
        h = random.uniform(.24, .34); w = random.uniform(.06, .1)
        b = art.block("Shelf book cloth", (x, back_y(2.85)-.26, 2.88+h/2), (w, .24, h), [4, 6, 2, 7, 9, 4, 6, 2, 7][k], .01)
        if k == 8: b.rotation_euler.y = -.35
        x += w+.015
    for k in range(4):
        art.oval("Pantry jar glaze", (.8+k*.33, back_y(2.75)-.24, 2.9), (.09, .09, .13), [5, 7, 2, 4][k], detail=14)
    art.lathe("Shelf pot glaze", [(2.8, .07, .07, 1.95, back_y(2.75)-.22), (2.95, .1, .1, 1.95, back_y(2.75)-.22), (2.97, .11, .11, 1.95, back_y(2.75)-.22)], 4, 16, 1)
    for k in range(5):
        a = k*1.3
        art.stroke("Trailing ivy leaf", [(1.95, back_y(2.75)-.22, 2.96), (1.95+.18*cos(a), back_y(2.75)-.22-.1*abs(sin(a)), 3.05), (1.95+.3*cos(a), back_y(2.75)-.3, 2.7-.15*k/4)], [.03, .025, .008], 2, 5, 2)
    # Rug with a border and tassels.
    rug = Vector((-.2, LOG_Y-.15, zf+.05))
    art.oval("Woven rug cloth", rug, (1.35, .95, .02), 4, detail=28)
    for rr, col in ((1.0, 7), (.82, 6)):
        art.stroke("Rug border cloth", [rug+Vector((1.35*rr*cos(t*2*pi/40), .95*rr*sin(t*2*pi/40), .025)) for t in range(41)], .03, col, 5, 1)
    for k in range(12):
        sx = -1 if k < 6 else 1; yy = (k % 6-2.5)*.14
        p0 = rug+Vector((sx*1.33*math.sqrt(max(0, 1-(yy/.95)**2)), yy, .02))
        art.stroke("Rug tassel cloth", [p0, p0+Vector((sx*.14, 0, -.01))], .014, 7, 4, 1)
    # Hanging plant from the ceiling.
    hp = Vector((-2.1, LOG_Y+.4, 0))
    ceil = LOG_Z+math.sqrt(ri**2-.16)
    for a in (0, 2.1, 4.2):
        art.stroke("Plant hanger rope", [hp+Vector((.13*cos(a), .13*sin(a), 3.95)), hp+Vector((0, 0, ceil))], .012, 9, 4, 1)
    art.lathe("Hanging pot glaze", [(3.6, .1, .1, hp.x, hp.y), (3.75, .17, .17, hp.x, hp.y), (3.95, .19, .19, hp.x, hp.y), (3.97, .17, .17, hp.x, hp.y)], 4, 18, 1)
    random.seed(19)
    for k in range(11):
        a = k*2*pi/11+random.uniform(-.2, .2); L = random.uniform(.5, 1.2)
        p0 = hp+Vector((.17*cos(a), .17*sin(a), 3.95))
        art.stroke("Trailing ivy leaf", [p0, p0+Vector((.28*cos(a), .28*sin(a), .05)), p0+Vector((.38*cos(a), .38*sin(a), -L))], [.035, .028, .01], 2, 5, 2)
    # Furniture.
    art.lathe("Round table plank", [(zf, .18, .18, -.2, LOG_Y), (zf+.62, .08, .08, -.2, LOG_Y), (zf+.66, .55, .55, -.2, LOG_Y), (zf+.72, .55, .55, -.2, LOG_Y), (zf+.74, .48, .48, -.2, LOG_Y)], 3, 32, 1)
    for sx in (-1.1, .7):
        art.lathe("Stool plank", [(zf, .12, .12, sx, LOG_Y-.25), (zf+.4, .1, .1, sx, LOG_Y-.25), (zf+.44, .2, .2, sx, LOG_Y-.25), (zf+.48, .18, .18, sx, LOG_Y-.25)], 3, 20, 1)
    art.lathe("Pot belly stove iron", [(zf, .22, .22, 2.6, LOG_Y+.9), (zf+.1, .34, .34, 2.6, LOG_Y+.9), (zf+.6, .36, .36, 2.6, LOG_Y+.9), (zf+.9, .26, .26, 2.6, LOG_Y+.9), (zf+1.05, .12, .12, 2.6, LOG_Y+.9)], 6, 24, 2)
    art.oval("Stove window glow", (2.6, LOG_Y+.55, zf+.4), (.13, .04, .11), 5, detail=12)
    art.stroke("Lantern chain iron", [(-.2, LOG_Y+.2, ceil), (-.2, LOG_Y+.2, 3.95)], .012, 6, 4, 1)
    anchor("Anchor_Teapot_Table", (-.2, LOG_Y, zf+.74), .55)
    anchor("Anchor_Lantern_Room", (-.2, LOG_Y+.2, 3.45), .55)
    anchor("Anchor_OilCan_Shelf", (-1.15, back_y(2.05)-.24, 2.08), 1.0)
    # Staging marks for compositions (empties; three.js reads their world positions).
    mark("Mark_LogRoom_Eye", (.35, LOG_Y-5.0, 2.15))
    mark("Mark_LogRoom_Target", (.2, LOG_Y+1.0, 1.85))
    mark("Mark_LogRoom_Bramble", (1.0, LOG_Y+.15, zf+.04))
    mark("Mark_LogRoom_Pip", (-.75, LOG_Y+.4, 2.95))
    mark("Mark_LogDoor", (door[0]+1.0, surf(door[0], door[2]-door[3]).y-.9, 0))

    transform_scene(Matrix.Translation((0, LOG_Y, 0)) @ Matrix.Rotation(LOG_ROT, 4, "Z") @ Matrix.Translation((0, -LOG_Y, 0)))

def terrain():
    """Pond shore ground, path, stumps, stones, cattails, mushrooms and lily pads (the woods are TreeLine)."""
    door = log_xf((1.65, LOG_Y-3.75, 0))
    paths = [[(-10.8, .6), (-8.0, 1.6), (-4.5, 2.6), (-1.0, 3.7), (door.x, door.y)],
             [(door.x, door.y), (4.3, 2.4), (4.5, -.6)],
             [(4.3, 2.4), (8.0, 1.2), (TOWER[0]-.3, TOWER[1]-2.6)]]
    def near_path(x, y):
        best = 9.0
        for path in paths:
            for (ax, ay), (bx, by) in zip(path, path[1:]):
                vx, vy = bx-ax, by-ay
                t = max(0, min(1, ((x-ax)*vx+(y-ay)*vy)/(vx*vx+vy*vy)))
                best = min(best, math.hypot(x-ax-t*vx, y-ay-t*vy))
        return best
    def on_log(x, y, pad=1.2):
        lx, ly = log_local(x, y)
        return abs(lx) < LOG_L/2+2.6+pad and abs(ly-LOG_Y) < LOG_R+pad
    def front_yard(x, y):
        lx, ly = log_local(x, y)
        return abs(lx) < 4.8 and ly < LOG_Y
    near_tower = lambda x, y, r=4.6: math.hypot(x-TOWER[0], y-TOWER[1]) < r
    xs = [x*1.0 for x in range(-34, 35)]
    ys = [y*1.0 for y in range(-60, 27)]
    verts = [(x, y, height(x, y)) for y in ys for x in xs]
    nx = len(xs)
    faces, fm = [], []
    for j in range(len(ys)-1):
        for i in range(nx-1):
            faces.append((j*nx+i, j*nx+i+1, (j+1)*nx+i+1, (j+1)*nx+i))
            cx, cy = xs[i]+.5, ys[j]+.5
            fm.append(2 if height(cx, cy) < -.3 else (1 if near_path(cx, cy) < .9 else 0))
    ground = art.mesh("Pond shore ground moss", verts, faces, 0)
    paint_faces(ground, fm)
    # Stepping stones along the paths.
    k = 0
    for path in paths:
        for (ax, ay), (bx, by) in zip(path, path[1:]):
            n = max(2, int(math.hypot(bx-ax, by-ay)/.85))
            for i in range(n):
                t = (i+.5)/n
                x, y = ax+(bx-ax)*t, ay+(by-ay)*t
                k += 1
                if math.hypot(x-door.x, y-door.y) < 1.0: continue
                s = art.oval("Path stone", (x+.22*sin(k*2.3), y+.18*cos(k*1.7), height(x, y)+.02), (.32, .26, .06), 5, detail=12)
                wobble(s, .02, 4, k)
    # Stumps: one is a little house.
    stumps = [(-4.6, 2.2, .95, 1.7, True), (17.6, 8.2, 1.25, 2.3, False), (-15.6, 7.2, 1.0, 1.25, False), (18.9, 2.4, .7, .9, False)]
    for k, (x, y, r, h, house) in enumerate(stumps):
        z0 = height(x, y)-.1
        st = art.lathe("Stump wall bark", [(z0-.1, r*1.45, r*1.45, x, y), (z0+.12, r*1.3, r*1.3, x, y), (z0+.4, r*1.07, r*1.07, x, y),
                       (z0+h*.55, r, r, x, y), (z0+h, r*.97, r*.97, x, y), (z0+h+.03, r*.9, r*.9, x, y)], 3, 48, 2)
        bake_transform(st)
        for v in st.data.vertices:
            rel = Vector((v.co.x-x, v.co.y-y, 0))
            if rel.length > .01 and v.co.z < z0+h:
                a = math.atan2(rel.y, rel.x)
                v.co += rel.normalized()*(.05*abs(sin(a*13))+.04*nz(v.co, 1.3, k))
        art.lathe("Cut stump top rings wood", [(z0+h+.02, r*.92, r*.92, x, y), (z0+h+.05, r*.9, r*.9, x, y)], 4, 40, 1)
        for rr in (.3, .6):
            ring = [(x+rr*r*cos(t*2*pi/24), y+rr*r*sin(t*2*pi/24), z0+h+.055) for t in range(25)]
            art.stroke("Stump growth ring wood", ring, .012, 3, 5, 1)
        art.oval("Moss cushion", (x-.3*r, y+.2*r, z0+h+.06), (r*.5, r*.4, .1), 0, detail=16)
        if house:
            art.block("Stump door plank", (x, y-r*1.02, z0+.62), (.62, .08, 1.1), 1, .03)
            art.stroke("Stump door frame wood", [(x-.34, y-r*1.05, z0+.08), (x-.34, y-r*1.05, z0+1.1), (x, y-r*1.07, z0+1.32), (x+.34, y-r*1.05, z0+1.1), (x+.34, y-r*1.05, z0+.08)], .045, 4, 8, 3)
            wd = Vector((.55, -.84, 0)).normalized(); wr = Vector((-wd.y, wd.x, 0))
            wc = Vector((x, y, z0+1.25))+wd*(r*1.0)
            win = art.oval("Stump window glow", wc, (.2, .04, .2), 10, detail=16)
            facing(win, wd)
            art.stroke("Stump window frame wood", [wc+wd*.03+wr*.25*cos(t*2*pi/20)+Vector((0, 0, .25*sin(t*2*pi/20))) for t in range(21)], .03, 4, 6, 1)
            anchor("Anchor_Lantern_Stump", (x-.55, y-r*1.12, z0+1.4), .35)
    # Stones, mushrooms, cattails, lily pads.
    random.seed(7)
    # Willow's landing: keep the strip between the burrow door and the water open for staging.
    landing = lambda x, y: abs(x+9.9) < 2.0 and y < 1.2
    for k in range(26):
        x = random.uniform(-20, 20); y = shore(x)+random.uniform(-.6, 1.2)
        if landing(x, y) or front_yard(x, y): continue
        s = art.oval("Shore stone", (x, y, height(x, y)), (random.uniform(.2, .55), random.uniform(.18, .4), random.uniform(.12, .28)), 5, detail=12)
        wobble(s, .04, 3, k)
    for k in range(22):
        x = random.uniform(-18, 18); y = random.uniform(.5, 12)
        if on_log(x, y) or front_yard(x, y) or near_tower(x, y) or near_path(x, y) < 1.0: continue
        if math.hypot(x+11, y-1.6) < 3.6: continue
        mushroom(x, y, height(x, y), random.uniform(.8, 1.8), k, 6 if k % 3 else 7)
    for k in range(52):
        x = random.uniform(-22, 22)
        if 2.6 < x < 6.3 or -6.2 < x < -2.8: continue
        y = shore(x)+random.uniform(-1.0, .3)
        if landing(x, y): continue
        cattail(x, y, height(x, y)-.05, random.uniform(1.0, 1.8), k)
    # Reed clumps standing in the shallows at both sides of the foreground (frame the wide).
    for k, (x, y) in enumerate([(-15.5, -9.0), (-13.0, -13.5), (-17.5, -16.0), (14.0, -10.0), (16.5, -14.5), (12.0, -17.5)]):
        for j in range(5):
            cattail(x+random.uniform(-.7, .7), y+random.uniform(-.6, .6), -.75, random.uniform(1.6, 2.4), 300+k*7+j)
    for k in range(64):
        x = random.uniform(-20, 20); y = shore(x)-random.uniform(1.2, 22)
        if math.hypot(x-4.5, y+6.6) < 2.8 or math.hypot(x+4.5, y+7.4) < 2.4: continue
        if abs(x-4.5) < 1.0 and y > -5.2: continue
        r = random.uniform(.25, .6); a0 = random.uniform(0, 2*pi)
        ring = [(x+r*cos(a0+t*2*pi*.9/20), y+r*sin(a0+t*2*pi*.9/20)) for t in range(21)]
        verts = [(x, y, WATER+.015)] + [(px, py, WATER+.015) for px, py in ring]
        faces = [(0, t+1, t+2) for t in range(20)]
        pad = art.mesh("Lily pad leaf", verts, faces, 11)
        sol = pad.modifiers.new("Leaf thickness", "SOLIDIFY"); sol.thickness = .02
        if k % 5 == 0:
            art.oval("Lily flower", (x+.1, y, WATER+.06), (.1, .1, .06), 7, detail=12)
    # Giant toadstools at the sides (the woods themselves are the TreeLine piece).
    for x, y, s in [(-21, 11, 5.0), (23, 12, 4.2), (-25, 15, 3.8)]:
        mushroom(x, y, height(x, y), s, int(x), 6, 7, True)

def tree_line():
    """Layered woods behind the village: droopy willows, mossy oaks with hanging beards, pines and
    mushroom trees of different heights. Kept low right behind the Lantern Tower so it stays the landmark."""
    random.seed(17)
    spots = [(-37+k*2.85+random.uniform(-.9, .9), random.uniform(16, 25)) for k in range(27)]
    spots += [(-22.5, 9.5), (-27, 12.5), (24.5, 8.5), (28.5, 13), (-31, 6.5), (32, 6)]
    kinds = ["willow", "oak", "pine", "willow", "mush", "oak", "pine", "willow", "oak"]
    for k, (x, y) in enumerate(spots):
        z0 = height(x, y)
        kind = kinds[k % len(kinds)]
        h = random.uniform(5.0, 9.5)
        if 6 < x < 19: h = min(h, 5.2)                   # behind the tower: low
        if -4 < x < 6: h = min(h, 7.5)
        if kind == "willow":
            art.stroke("Willow trunk bark", [(x, y, z0-.2), (x+.3, y, z0+h*.45), (x-.2, y, z0+h*.85)], [.45, .32, .22], 0, 8, 2)
            for c in range(3):
                art.oval("Willow crown moss", (x+random.uniform(-.7, .7), y+random.uniform(-.4, .4), z0+h+c*.55), (2.4-c*.5, 2.0-c*.4, 1.15-c*.2), 1 if c else 3, detail=14)
            for j in range(16):
                a = j*2*pi/16+random.uniform(-.15, .15)
                out = Vector((cos(a), sin(a), 0))
                s0 = Vector((x, y, z0+h-.25))+Vector((2.1*cos(a), 1.75*sin(a), 0))
                L = random.uniform(2.0, 3.4)
                art.stroke("Willow hanging frond moss", [s0, s0+out*.35-Vector((0, 0, L*.4)), s0+out*.45-Vector((0, 0, L))], [.16, .12, .04], 2, 5, 2)
        elif kind == "oak":
            art.stroke("Oak trunk bark", [(x, y, z0-.2), (x-.2, y, z0+h*.5), (x+.15, y, z0+h*.8)], [.55, .4, .3], 0, 8, 2)
            for c in range(5):
                a = c*1.3
                art.oval("Oak crown moss", (x+1.3*cos(a)*(c > 0), y+.8*sin(a)*(c > 0), z0+h+(.7 if c == 0 else random.uniform(-.4, .3))),
                         (1.7 if c == 0 else 1.3, 1.4 if c == 0 else 1.1, 1.3 if c == 0 else 1.0), [3, 1, 3, 1, 3][c], detail=14)
            for j in range(9):
                a = random.uniform(0, 2*pi)
                s0 = Vector((x+1.9*cos(a), y+1.2*sin(a), z0+h-.6))
                art.stroke("Hanging moss beard", [s0, s0+Vector((0, 0, -.7)), s0+Vector((.05, 0, -random.uniform(1.2, 2.0)))], [.1, .07, .02], 4, 5, 2)
        elif kind == "pine":
            h += 1.5
            art.stroke("Pine trunk bark", [(x, y, z0-.2), (x, y, z0+h)], [.3, .12], 0, 8, 1)
            for t in range(4):
                zb = z0+1.2+t*(h-1.6)/4.2; r = 2.0-.38*t; th = (h-1.2)/3.0
                tier = art.lathe("Pine needle tier moss", [(zb, r, r, x, y), (zb+th*.3, r*.72, r*.72, x, y), (zb+th, .08, .08, x, y)], 5, 14, 1)
                wobble(tier, .12, 1.4, k*4+t)
        else:
            mushroom(x, y, z0, random.uniform(5.0, 7.0), 500+k, 6, 7)

def lantern_tower():
    """Stacked teacups on a stump base with driftwood struts and the big lantern on top. Authored at
    landmark scale 1 and then scaled TOWER_S about its foot, so it stands ~12 m tall: the village's hero."""
    glow(4)
    cx, cy = TOWER
    st = art.lathe("Tower base stump bark", [(-.15, 2.0, 2.0, cx, cy), (.1, 1.8, 1.8, cx, cy), (.45, 1.55, 1.55, cx, cy), (1.3, 1.5, 1.5, cx, cy), (1.33, 1.42, 1.42, cx, cy)], 2, 48, 2)
    wobble(st, .05, 1.6, 9)
    art.lathe("Tower base cut top wood", [(1.31, 1.44, 1.44, cx, cy), (1.36, 1.4, 1.4, cx, cy)], 2, 40, 1)
    door = art.block("Tower door plank", (cx-.2, cy-1.53, .62), (.7, .1, 1.05), 6, .03)
    art.stroke("Tower door frame wood", [(cx-.58, cy-1.56, .05), (cx-.58, cy-1.6, 1.05), (cx-.2, cy-1.66, 1.3), (cx+.18, cy-1.6, 1.05), (cx+.18, cy-1.56, .05)], .05, 2, 8, 3)
    def saucer(z, r, color):
        art.lathe("Tower saucer glaze", [(z, r*.55, r*.55, cx, cy), (z+.035, r*.72, r*.72, cx, cy), (z+.1, r, r, cx, cy), (z+.14, r*.98, r*.98, cx, cy), (z+.08, r*.82, r*.82, cx, cy), (z+.05, r*.5, r*.5, cx, cy)], color, 48, 1)
    def cup(z0, h, rf, rr, color, handle_deg, label):
        t = .09
        prof = [(z0, rf*.85), (z0+.05, rf), (z0+.14, rf*1.02), (z0+h*.35, rr*.86), (z0+h*.7, rr*.97), (z0+h, rr), (z0+h+.04, rr-.03),
                (z0+h, rr-t), (z0+h*.7, rr*.97-t), (z0+h*.35, rr*.86-t), (z0+.22, rf*.9-t)]
        art.lathe(label, [(z, r, r, cx, cy) for z, r in prof], color, 48, 1)
        a = math.radians(handle_deg)
        d = Vector((sin(a), -cos(a), 0))
        base = Vector((cx, cy, 0))
        knots = [base+d*rr*.93+Vector((0, 0, z0+h*.78)), base+d*(rr+.42)+Vector((0, 0, z0+h*.74)), base+d*(rr+.48)+Vector((0, 0, z0+h*.45)),
                 base+d*(rr*.8+.25)+Vector((0, 0, z0+h*.22)), base+d*rr*.78+Vector((0, 0, z0+h*.2))]
        art.stroke(label+" handle", knots, .09, color, 12, 4)
        # Round lit windows with rope-wrapped frames on the front.
        for deg in (-28, 14):
            w = math.radians(deg)
            dirw = Vector((sin(w), -cos(w), 0))
            zc = z0+h*.55
            rad = rr*.86+(rr*.97-rr*.86)*.6
            c = base+dirw*(rad+.01)+Vector((0, 0, zc))
            pane = art.oval(label+" window glow", c, (.24, .03, .24), 4, detail=20)
            facing(pane, dirw)
            right = Vector((cos(w), sin(w), 0))
            art.stroke(label+" window frame rope", [c+dirw*.02+right*.28*cos(k*2*pi/24)+Vector((0, 0, .28*sin(k*2*pi/24))) for k in range(25)], .035, 3, 6, 1)
    saucer(1.33, 1.85, 1)
    cup(1.45, 1.6, .8, 1.45, 0, 70, "Teacup tier one glaze")
    saucer(3.05, 1.6, 1)
    cup(3.18, 1.35, .66, 1.15, 1, -110, "Teacup tier two glaze")
    saucer(4.53, 1.32, 0)
    cup(4.66, 1.1, .5, .9, 0, 160, "Teacup tier three glaze")
    art.lathe("Driftwood top deck plank", [(5.74, .98, .98, cx, cy), (5.82, 1.02, 1.02, cx, cy), (5.86, .96, .96, cx, cy)], 2, 32, 1)
    anchor("Anchor_Lantern_Big", (cx, cy, 5.86), 3.2)
    # Driftwood struts (bent, uneven) lashed with rope.
    random.seed(3)
    for k in range(5):
        a = math.radians(k*72+20)
        d = Vector((sin(a), -cos(a), 0))
        base = Vector((cx, cy, 0))
        knots = [base+d*2.25+Vector((0, 0, -.1)), base+d*2.05+Vector((.15*cos(a*3), 0, 1.4)), base+d*1.75+Vector((0, 0, 2.9)),
                 base+d*1.35+Vector((0, .1*sin(a), 4.1)), base+d*1.05+Vector((0, 0, 5.2))]
        s = art.stroke("Driftwood strut wood", knots, [.13, .11, .1, .09, .07], 2, 10, 4)
        wobble(s, .025, 2.5, k)
        for z in (1.4, 2.9, 4.1):
            p = knots[[1.4, 2.9, 4.1].index(z)+1]
            art.oval("Rope lashing", p, (.15, .15, .07), 3, detail=12)
    # Ladder to the first saucer, then charms strung to a pole.
    a = math.radians(-35); d = Vector((sin(a), -cos(a), 0)); right = Vector((cos(a), sin(a), 0))
    base = Vector((cx, cy, 0))
    for s in (-1, 1):
        art.stroke("Ladder rail wood", [base+d*2.4+right*s*.28, base+d*1.95+right*s*.28+Vector((0, 0, 3.2))], .05, 2, 8, 1)
    for k in range(9):
        t = (k+.6)/10
        p = base+d*(2.4-.45*t)+Vector((0, 0, 3.2*t))
        art.stroke("Ladder rung wood", [p-right*.3, p+right*.3], .035, 2, 6, 1)
    pole = Vector((cx+3.4, cy-2.4, 0))
    art.stroke("Charm pole driftwood", [pole+Vector((0, 0, -.2)), pole+Vector((.05, 0, 1.6)), pole+Vector((-.04, 0, 3.0))], [.09, .07, .06], 2, 8, 2)
    start = Vector((cx+.95, cy-.2, 5.7)); end = pole+Vector((-.04, 0, 2.95))
    rope = [start.lerp(end, t/12)-Vector((0, 0, .7*sin(pi*t/12))) for t in range(13)]
    art.stroke("Charm string rope", rope, .018, 3, 5, 2)
    for k in range(1, 12):
        p = rope[k]
        if k % 4 == 2:
            anchor("Anchor_Lantern_Charm_%d" % k, p-Vector((0, 0, .32)), .32)
            continue
        c = art.block("Paper charm", p-Vector((0, 0, .2)), (.12, .02, .22), 1 if k % 2 else 6, .01)
        c.rotation_euler.z = .3*sin(k)
        art.stroke("Charm thread", [p, p-Vector((0, 0, .1))], .006, 5, 4, 1)
    transform_scene(Matrix.Translation((cx, cy, 0)) @ Matrix.Scale(TOWER_S, 4) @ Matrix.Translation((-cx, -cy, 0)))

def burrow():
    """Willow's burrow: a mossy mound under a root that arches like a bridge."""
    glow(5)
    cx, cy = -11.0, 1.7
    rx, ry, rz, T = 3.0, 2.6, 2.75, .3
    def P(u, v, d):
        th = u*2*pi
        ph = v*math.radians(82)
        k = (0 if d == 0 else T)
        out = Vector((sin(th)*cos(ph), -cos(th)*cos(ph), sin(ph)))
        p = Vector((cx+(rx-k)*sin(th)*cos(ph), cy-(ry-k)*cos(th)*cos(ph), (rz-k)*sin(ph)-.08))
        if d == 0:
            p += out*(.08*nz(p, .9, 11))
        return p
    nu, nv = 72, 18
    def group(i, j):
        th = math.degrees(((i+.5)/nu)*2*pi)
        th = th-360 if th > 180 else th
        ph = (j+.5)/nv*82
        if abs(th) < 11 and ph < 43: return None
        if 24 < th < 38 and 20 < ph < 37: return None
        if abs(th) < 58 and ph < 64: return "front"
        return "back"
    shell({"front": "FrontWall_Burrow moss mound", "back": "Burrow moss mound"}, lambda u, v, d: P(u, v, d), nu, nv, True,
          lambda i, j: group(i, j), (0, 2, 2))
    art.oval("Moss cushion", (cx, cy, rz-.25), (1.0, .9, .35), 0, detail=20)
    door_c = Vector((cx, cy-ry*.93+.05, .93))
    d = art.block("FrontWall_Burrow round door plank", door_c, (1.12, .09, 1.9), 4, .04)
    d.rotation_euler.x = math.radians(-10)
    art.oval("FrontWall_Burrow door knob brass", door_c+Vector((.4, -.08, 0)), (.05, .05, .05), 6, detail=12)
    arch = [P(((th/360) % 1), ph/82, 0)+Vector((0, -.04, 0)) for th, ph in
            [(-12, 0), (-12, 15), (-12, 30), (-11.5, 40), (-6, 45), (0, 46), (6, 45), (11.5, 40), (12, 30), (12, 15), (12, 0)]]
    art.stroke("FrontWall_Burrow door frame wood", arch, .07, 3, 6, 3)
    wc = P(31/360, 28.5/82, 0)+Vector((0, .05, 0))
    pane = art.oval("FrontWall_Burrow window glow", wc, (.36, .03, .36), 5, detail=20)
    facing(pane, (sin(math.radians(31)), -cos(math.radians(31)), .2))
    wdir = Vector((sin(math.radians(31)), -cos(math.radians(31)), 0)); wr = Vector((cos(math.radians(31)), sin(math.radians(31)), 0))
    art.stroke("FrontWall_Burrow window frame wood", [wc-wdir*.04+wr*.42*cos(k*2*pi/24)+Vector((0, 0, .42*sin(k*2*pi/24))) for k in range(25)], .045, 3, 6, 1)
    # Interior.
    art.lathe("Burrow floor plank", [(0.0, 2.55, 2.2, cx, cy), (.06, 2.55, 2.2, cx, cy)], 3, 40, 1)
    plank("Burrow bed plank", (cx+1.25, cy+.5, .25), (1.0, 1.9, .4), 3, 61)
    art.oval("Burrow quilt cloth", (cx+1.25, cy+.45, .5), (.52, .9, .14), 4, detail=20)
    art.oval("Burrow pillow cloth", (cx+1.25, cy+1.2, .55), (.35, .2, .12), 7, detail=16)
    art.lathe("Burrow table plank", [(0.06, .1, .1, cx-1.0, cy+.7), (.7, .07, .07, cx-1.0, cy+.7), (.73, .45, .45, cx-1.0, cy+.7), (.78, .43, .43, cx-1.0, cy+.7)], 3, 24, 1)
    anchor("Anchor_OilCan_Table", (cx-1.0, cy+.7, .78), 1.0)
    anchor("Anchor_Lantern_Burrow", (cx-.1, cy+.9, 1.75), .5)
    # Lantern post by the door and a mailbox.
    post = Vector((cx+1.0, cy-2.75, 0))
    art.stroke("Lantern post wood", [post, post+Vector((0, 0, 2.1)), post+Vector((-.35, 0, 2.15))], .06, 3, 8, 2)
    anchor("Anchor_Lantern_Door", post+Vector((-.35, 0, 1.65)), .45)
    mb = Vector((cx-1.6, cy-2.9, 0))
    art.stroke("Mailbox post wood", [mb, mb+Vector((0, 0, 1.0))], .05, 3, 6, 1)
    art.block("Mailbox plank", mb+Vector((0, 0, 1.15)), (.42, .32, .3), 4, .04)
    art.block("Mailbox flag", mb+Vector((.24, 0, 1.25)), (.03, .12, .18), 7, .01)
    # The bridge root: a bark arch from the log end over the mound into the pond, with plank treads.
    knots = [Vector(p) for p in [(-8.2, 5.3, .5), (-9.5, 4.0, 2.7), (-11.2, 1.9, 4.15), (-12.9, -.3, 3.4), (-14.0, -2.3, 1.3), (-14.6, -3.6, -.5)]]
    art.stroke("Bridge arch bark", knots, [.8, .64, .56, .53, .62, .78], 1, 16, 6)
    random.seed(21)
    for k, (a, b) in enumerate([(1, (-8.7, 3.1, 0)), (2, (-12.6, 3.3, 0)), (3, (-13.9, .4, 0)), (4, (-15.6, -1.8, 0))]):
        start = knots[a]
        art.stroke("Bridge rootlet bark", [start, start.lerp(Vector(b), .55)+Vector((0, 0, .4)), Vector(b)], [.3, .2, .12], 1, 10, 3)
    path = art.catmull(knots, 8)
    for k in range(7, len(path)-8, 2):
        p = path[k]; tng = (path[k+1]-path[k-1]).normalized()
        side = tng.cross(Vector((0, 0, 1))).normalized()
        up = side.cross(tng).normalized()
        r = .56 if k < len(path)*.7 else .6
        b = art.block("Bridge tread plank", p+up*(r+.02), (.24, .95, .07), 3, .02)
        b.rotation_mode = "QUATERNION"
        b.rotation_quaternion = tng.to_track_quat("X", "Z")
        if k % 6 == 1:
            top = p+up*(r+.05)+side*.45
            art.stroke("Bridge rail post wood", [top, top+Vector((0, 0, .7))], .035, 3, 6, 1)
    rail = [path[k]+(path[k+1]-path[k-1]).normalized().cross(Vector((0, 0, 1))).normalized()*.45+Vector((0, 0, 1.25)) for k in range(7, len(path)-8, 6)]
    if len(rail) > 2:
        art.stroke("Bridge rail rope", rail, .02, 6, 6, 4)

def noodle_stall():
    """A raft on barrel floats with a striped awning, paper lanterns and a jetty to the shore."""
    glow(4)
    cx, cy, deck = 4.5, -6.6, .08
    for k in range(9):
        plank("Raft deck plank", (cx, cy-1.25+k*.31, deck), (3.5, .29, .1), 0, 70+k, .02, .01)
    for s in (-1, 1):
        plank("Raft beam plank", (cx+s*1.3, cy, deck-.1), (.2, 2.9, .14), 3, 80+s, .02, .01)
    for k, (sx, sy) in enumerate([(-1.25, -1.0), (1.25, -1.0), (-1.25, 1.0), (1.25, 1.0)]):
        x, y = cx+sx, cy+sy
        f = art.lathe("Float barrel wood", [(-.75, .26, .26, 0, 0), (-.55, .34, .34, 0, 0), (0, .38, .38, 0, 0), (.55, .34, .34, 0, 0), (.75, .26, .26, 0, 0)], 3, 24, 2)
        f.rotation_euler = (0, pi/2, 0); f.location = (x, y, deck-.42)
        for hx in (-.4, .4):
            h = art.lathe("Float hoop rope", [(-.04, .37, .37, 0, 0), (.04, .37, .37, 0, 0)], 5, 24, 1)
            h.rotation_euler = (0, pi/2, 0); h.location = (x+hx, y, deck-.42)
    posts = [(cx-1.6, cy-1.3), (cx+1.6, cy-1.3), (cx-1.6, cy+1.3), (cx+1.6, cy+1.3)]
    for k, (x, y) in enumerate(posts):
        art.stroke("Stall post wood", [(x, y, deck), (x+.02*sin(k), y, 1.4), (x, y, 2.6)], [.07, .06, .06], 3, 8, 2)
    # Curved awning with a scalloped front hem; two-tone stripes.
    nx, ny = 24, 12
    verts, faces, fm = [], [], []
    for j in range(ny+1):
        for i in range(nx+1):
            x = -1.85+3.7*i/nx; y = -1.55+3.1*j/ny
            z = 2.55+.32*(1-(y/1.55)**2)
            if j == 0:
                z -= .22+.08*abs(sin(i*pi/2))
            verts.append((cx+x, cy+y, z))
    for j in range(ny):
        for i in range(nx):
            faces.append((j*(nx+1)+i, j*(nx+1)+i+1, (j+1)*(nx+1)+i+1, (j+1)*(nx+1)+i))
            fm.append(1 if (i//3) % 2 == 0 else 2)
    aw = art.mesh("Awning cloth", verts, faces, 1)
    paint_faces(aw, fm)
    sol = aw.modifiers.new("Cloth thickness", "SOLIDIFY"); sol.thickness = .035
    sign = art.block("Paper sign board", (cx, cy-1.62, 2.95), (1.3, .06, .42), 2, .02)
    art.oval("Sign noodle bowl", (cx, cy-1.66, 2.9), (.2, .02, .1), 1, detail=16)
    for k in range(3):
        art.stroke("Sign steam stroke", [(cx-.1+k*.1, cy-1.66, 3.0), (cx-.07+k*.1, cy-1.66, 3.08), (cx-.1+k*.1, cy-1.66, 3.16)], .012, 6, 5, 2)
    for k in range(5):
        x = cx-1.5+k*.75
        z = 2.18-.05*abs(sin(k*pi/2))
        art.stroke("Lantern cord", [(x, cy-1.55, 2.33), (x, cy-1.55, z+.18)], .008, 6, 4, 1)
        art.oval("Paper lantern glow", (x, cy-1.55, z), (.13, .13, .16), 4, detail=14)
        for dz in (.15, -.15):
            art.oval("Paper lantern cap", (x, cy-1.55, z+dz), (.06, .06, .025), 6, detail=10)
    anchor("Anchor_Barrel_Counter", (cx+.55, cy-.35, deck+.05), 1.0)
    plank("Stall crate plank", (cx-.75, cy+.2, deck+.25), (.6, .5, .4), 3, 91)
    anchor("Anchor_Teapot_Stall", (cx-.75, cy+.2, deck+.45), .6)
    for sx in (-.2, 1.25):
        art.lathe("Stall stool plank", [(deck+.05, .12, .12, cx+sx, cy-1.0), (deck+.4, .1, .1, cx+sx, cy-1.0), (deck+.44, .2, .2, cx+sx, cy-1.0), (deck+.48, .18, .18, cx+sx, cy-1.0)], 3, 20, 1)
    # Jetty from the shore.
    for k in range(16):
        y = -.5-k*.3
        plank("Jetty plank", (cx, y, .12), (1.25, .26, .08), 0, 100+k, .02, .015)
    for k in range(5):
        y = -.6-k*1.1
        for s in (-1, 1):
            art.stroke("Jetty post wood", [(cx+s*.68, y, -1.0), (cx+s*.68, y, .55)], .07, 3, 8, 1)
    for s in (-1, 1):
        art.stroke("Jetty rail rope", [(cx+s*.68, -.6-k*1.1, .5-.08*(k % 2)) for k in range(5)], .02, 5, 6, 3)
    art.stroke("Mooring rope", [(cx+.68, -5.0, .4), (cx+.9, -5.1, .15), (cx+1.4, cy+1.2, deck+.1)], .022, 5, 6, 3)

def post_boat():
    """Tansy's tiny post-boat: a round-bellied rowboat with a mast flag, mail sack and bow lamp."""
    glow(5)
    cx, cy, zb = -4.5, -7.4, -.27
    stations, around = 26, 18
    verts, faces = [], []
    for i in range(stations+1):
        x = -1.55+3.1*i/stations
        e = (x/1.55)**2
        w = .78*max(0.0, 1-e)**.6+.03
        depth = .52*max(0.0, 1-e)**.45+.06
        sheer = zb+.55+.22*e
        for k in range(around+1):
            psi = -pi/2+pi*k/around
            verts.append((cx+x, cy+w*sin(psi), sheer-depth*cos(psi)))
    for i in range(stations):
        for k in range(around):
            a = i*(around+1)+k
            faces.append((a, a+1, a+around+2, a+around+1))
    hull = art.mesh("Boat hull", verts, faces, 0)
    fix_normals(hull)
    sol = hull.modifiers.new("Hull planking", "SOLIDIFY"); sol.thickness = .05
    for s in (-1, 1):
        rim = []
        for i in range(stations+1):
            x = -1.55+3.1*i/stations
            e = (x/1.55)**2
            rim.append((cx+x, cy+s*(.78*max(0.0, 1-e)**.6+.03), zb+.55+.22*e+.02))
        art.stroke("Gunwale wood", rim, .035, 1, 6, 1)
    plank("Boat floor plank", (cx, cy, zb+.16), (2.2, .9, .05), 1, 120, .015, .005)
    for x in (-.65, .55):
        plank("Boat bench plank", (cx+x, cy, zb+.45), (.26, 1.3, .06), 1, 121+int(x*10), .015, .005)
    art.stroke("Mast wood", [(cx+.3, cy+.05, zb+.2), (cx+.3, cy+.05, zb+2.6)], [.05, .035], 1, 8, 1)
    flag = art.mesh("Mast pennant cloth", [(cx+.31, cy+.05, zb+2.55), (cx+.31, cy+.05, zb+2.25), (cx+.95, cy+.1, zb+2.42), (cx+.7, cy+.08, zb+2.4)],
                    [(0, 1, 3), (0, 3, 2), (1, 2, 3)], 3)
    s = flag.modifiers.new("Pennant thickness", "SOLIDIFY"); s.thickness = .015
    art.oval("Mail sack cloth", (cx-1.0, cy+.15, zb+.45), (.3, .26, .28), 4, detail=16)
    art.stroke("Mail sack tie rope", [(cx-1.0, cy+.15, zb+.7), (cx-1.0, cy+.15, zb+.8)], .05, 4, 6, 1)
    art.block("Letter crate plank", (cx-.95, cy-.3, zb+.38), (.42, .3, .26), 1, .025)
    for k in range(3):
        e = art.block("Letter envelope paper", (cx-1.05+k*.1, cy-.3, zb+.55), (.18, .03, .12), 2, .005)
        e.rotation_euler.y = .2*(k-1)
    art.stroke("Bow lamp post wood", [(cx+1.45, cy, zb+.7), (cx+1.5, cy, zb+1.25), (cx+1.75, cy, zb+1.3)], .03, 1, 6, 2)
    anchor("Anchor_Lantern_Boat", (cx+1.75, cy, zb+.88), .38)
    art.stroke("Boat oar wood", [(cx-.2, cy-.75, zb+.6), (cx-1.3, cy-1.2, zb+.15)], .025, 1, 6, 1)
    blade = art.oval("Boat oar blade plank", (cx-1.45, cy-1.26, zb+.1), (.2, .05, .09), 1, detail=12)
    facing(blade, (0, -1, .3))

PIECES = {
    "Terrain": (terrain, ["5B7A3A", "8A6B4A", "3C3A3F", "7A5638", "C9B48A", "6F7C78", "B54A3A", "EFE3C8", "4E6B4A", "6B4630", "FFC779", "3D6B5E"], 2048),
    "FallenLog": (fallen_log, ["7A5638", "B98A5A", "5E7F3A", "D9B27A", "8C3B2E", "FFC779", "C8A048", "EFE3C8", "4A3A30", "3F6A3A"], 2048),
    "TreeLine": (tree_line, ["5E4632", "4E6E3A", "7E9A4A", "3E5A34", "8FA07A", "2F4A3A", "B54A3A", "EFE3C8"], 1024),
    "LanternTower": (lantern_tower, ["4F8A82", "E8D9B5", "9A7B5E", "C9A25F", "FFC779", "3E3346", "B8553F"], 1024),
    "Burrow": (burrow, ["5E7F3A", "7A5638", "8C5A3A", "D9B27A", "3A6E8C", "FFC779", "C8A048", "EFE3C8"], 1024),
    "NoodleStall": (noodle_stall, ["D9B27A", "B8553F", "EFE3C8", "9A7B5E", "FFC779", "C9A25F", "3E3346"], 1024),
    "PostBoat": (post_boat, ["6F8FA8", "D9B27A", "EFE3C8", "B8553F", "C9A25F", "FFC779", "3E3346"], 1024),
}

def publish(name, draw, hues, size):
    bpy.ops.wm.read_factory_settings(use_empty=False)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    art.PALETTES[name] = hues
    art.colors = art.palette(name)
    if name == "Terrain":
        glow(10)
    draw()
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    anchors = [o for o in bpy.context.scene.objects if o.type == "EMPTY"]
    prepare(meshes)
    label = "world_"+name
    texdir = PROJECT/"public/mosshollow/textures"/label
    bake(label, meshes, texdir, size)
    OUT.mkdir(parents=True, exist_ok=True)
    select(meshes+anchors)
    tmp = OUT/(name+".building.glb")
    bpy.ops.export_scene.gltf(filepath=str(tmp), export_format="GLB", use_selection=True, export_attributes=True,
                              export_animations=False, export_extras=True, export_yup=True)
    embed_mask(tmp, texdir/(label+"_mask.png"))
    if tmp.stat().st_size >= 15_000_000:
        raise ValueError("GLB exceeds budget: "+name)
    tmp.replace(OUT/(name+".glb"))
    tris = sum(len(p.vertices)-2 for o in meshes for p in o.data.polygons)
    print("WORLD PUBLISHED", name, (OUT/(name+".glb")).stat().st_size, "bytes", tris, "tris", len(anchors), "anchors", flush=True)

if __name__ == "__main__":
    wanted = set(sys.argv[sys.argv.index("--")+1:]) if "--" in sys.argv else set()
    unknown = wanted.difference(PIECES)
    if unknown:
        raise ValueError("Unknown world piece: "+", ".join(sorted(unknown)))
    for name, (draw, hues, size) in PIECES.items():
        if not wanted or name in wanted:
            publish(name, draw, hues, size)
