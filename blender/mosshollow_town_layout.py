"""Mosshollow Town layout (PLAN Phase 3.1): terrain, water, paths and eight districts around the Lantern Tower.

Run:  blender -b --factory-startup --python-exit-code 1 -P blender/mosshollow_town_layout.py -- [--nobake] [Piece ...]
Pieces: TownKit TownTerrain LogRow StarLoft TownGreen ReedDocks LilyMarket RootTunnels GlassHollow OldPond (default: all)

Same diorama frame as the finished short (Blender Z up, front = -Y, pond surface z = -0.15), so the short's
FallenLog / Burrow / LanternTower / NoodleStall / PostBoat GLBs load unchanged at the origin as the Log Row core
(src/videos/mosshollow_town/world.ts). The Lantern Tower is shown x TOWER_GROW about its foot in the town.

Conventions read by world.ts:
  Inst_<Proto>_<n>     empty -> one GPU instance of TownKit proto Kit_<Proto> (Kit_<Proto>_lo is the far LOD)
  Anchor_<Prop>_<tag>  empty -> instance of the short's prop (Lantern, Barrel, Teapot, OilCan); scale = prop scale
  Mark_<name>          staging empty (doors, stalls, stages) for the schedule / shots
Everything is procedural (no downloaded assets); helpers are imported READ-ONLY from the finished short's kit.
Door heights follow residents: door ~ 1.25 x resident height, Willow = 1.0 = 1.866 m.
"""
import bpy
import math
import random
import sys
from math import sin, cos, pi, hypot, atan2
from pathlib import Path
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True       # never write caches into the finished short's folder
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src/videos/mosshollow/blender"))
import mosshollow_world as mw        # noqa: E402  (read-only import)
art = mw.art
from mosshollow_bake import bake, select, surface   # noqa: E402
from mosshollow_export import embed_mask            # noqa: E402

OUT = ROOT/"public/mosshollow_town/world"
TEX = ROOT/"out/mosshollow_town/world/textures"
WATER = mw.WATER
WILLOW = 1.866
def door_h(units): return round(1.25*units*WILLOW, 2)

# ------------------------------------------------------------------ palette (0-11 = the short's Terrain palette)
HEX = ["5B7A3A", "8A6B4A", "3C3A3F", "7A5638", "C9B48A", "6F7C78", "B54A3A", "EFE3C8", "4E6B4A", "6B4630",
       "FFC779", "3D6B5E", "D9B27A", "9A7B5E", "B8553F", "C9A25F", "3E3346", "E8D9B5", "4F8A82", "8C3B2E",
       "D98A9A", "2E4A6E", "7E9A4A", "6E8F4E", "E6A3B4", "A86A3A", "8E7AA8", "7A3E5E", "E8C04A", "B87333",
       "E07A3A", "FF9A50", "8FA6B8", "A8C850", "3E9C9A", "C8C2B0", "5E4632", "F2E6C2", "A0B87A", "7FA8C8",
       "B0413A", "FFE2A8", "4E6E3A", "3E5A34", "8FA07A", "2F4A3A", "1E1A22"]
(MOSS, EARTH, DEEP, BARK, SAND, STONE, RED, CREAM, REED, CATT, GLOW, TEALG, LWOOD, GWOOD, BRICK, BRASS, IRON,
 PLASTER, TEAL, ROOF, ROSE, MIDNIGHT, LMOSS, LILY, LPINK, TERRA, LAVENDER, PLUM, GOLD, COPPER, EMBER, KILN,
 SLATE, LIME, KTEAL, PSTONE, TRUNK, CANDLE, SAGE, GLASS, POSTRED, LAMP, OAKC, PINEC, WILLC, FOREST, BLACK) = range(47)
GLOWS = {GLOW: 2.2, KILN: 3.0, LAMP: 2.0}

# ------------------------------------------------------------------ layout constants
TOWER = Vector((12.8, 3.0))
TOWER_GROW = 1.5                     # world.ts scales the short's tower GLB by this about its foot
TS = 1.45*TOWER_GROW                 # authored tower unit -> metres in the town
MAIN = (0.0, -26.0, 48.0, 30.0)      # pond basin ellipse (cx, cy, rx, ry)
LOBE = (-34.0, -9.0, 13.0, 10.0)     # west lobe (Lily Market)
ISLAND = (-2.0, -32.0, 6.5)          # Old Mossback's island
RIDGE_C = Vector((-30.0, 20.0))      # Root Tunnels ridge: crest centre, steep face toward RIDGE_N
RIDGE_T = Vector((.29, .957))        # along the crest
RIDGE_N = Vector((-.957, .29))       # doors face this way (away from the tower, so the tower rises behind)
RIDGE_H = 4.2
GREEN = Vector((31.0, 8.0))
HOLLOW = Vector((35.0, 32.0))
CAMERA_EYES = [(-26, -30), (-50, -16), (33, -32), (-47.4, 24), (25, -9), (45, 48), (40, 40), (47, 9), (-14, -52), (31, 23)]

def smooth(a, b, x): return mw.smooth(a, b, x)
def nz(p, f=1.0, seed=0.0): return mw.nz(p, f, seed)

def shore_town(x): return mw.shore(x) + 3.0*math.exp(-((x+34)/8.0)**2)

def ell(x, y, e):
    cx, cy, rx, ry = e
    return (1-((x-cx)/rx)**2-((y-cy)/ry)**2)*min(rx, ry)*.5

def water_depth(x, y):
    """> 0 in water (about metres from the shore), < 0 on land."""
    w = min(shore_town(x)-y, max(ell(x, y, MAIN), ell(x, y, LOBE)))
    return min(w, hypot(x-ISLAND[0], y-ISLAND[1])-ISLAND[2])

def ridge_uv(x, y):
    p = Vector((x, y))-RIDGE_C
    return p.dot(RIDGE_N), p.dot(RIDGE_T)

def ridge_h(x, y):
    u, v = ridge_uv(x, y)
    return RIDGE_H*smooth(-11, -1.5, u)*(1-smooth(1.0, 2.8, u))*(1-smooth(7.5, 11.5, abs(v)))

def land(x, y):
    h = .07*nz((x, y, 0), .35, 2)
    h += 2.6*smooth(12, 26, y)+.6*nz((x, y, 1), .12, 5)*smooth(12, 22, y)
    h += ridge_h(x, y)
    h -= 1.0*(1-smooth(5, 11, hypot(x-HOLLOW.x, y-HOLLOW.y)))
    h += 1.3*(1-smooth(0, ISLAND[2], hypot(x-ISLAND[0], y-ISLAND[1])))
    h += 4.5*smooth(60, 88, hypot(x-2, (y+5)*1.15))
    return h

def th(x, y):
    d = -water_depth(x, y)
    h = land(x, y)
    h -= .05*(1-smooth(.6, 1.2, near_path(x, y)))
    return h*smooth(-.3, .6, d)+(-.85-.6*smooth(2, 14, -d))*(1-smooth(-3.0, .2, d))

def P(x, y, dz=0.0): return Vector((x, y, th(x, y)+dz))

# Paths (dirt): Log Row street, tower quay link, Town Green, docks, Glass Hollow, market, tunnels, back lane.
PATHS = [
    [(-10.5, -.6), (-6.5, 1.0), (-2.5, 3.0), (2.8, 4.4), (5.0, 1.6), (8.4, -1.5), (11.6, -1.9)],
    [(19.6, .8), (25.0, 4.0), (31.0, 8.0)],
    [(31.0, 8.0), (32.5, 1.5), (31.5, -2.6)],
    [(31.0, 8.0), (37.5, 12.0), (39.0, 20.0), (36.5, 28.0)],
    [(-10.5, -.6), (-16.0, .5), (-22.0, 1.2), (-27.0, 1.6)],
    [(-27.0, 1.6), (-31.0, 4.5), (-38.0, 10.0), (-41.0, 17.0), (-41.5, 23.0)],
    [(-24.0, 17.8), (-17.0, 13.5), (-12.0, 8.0), (-8.6, 4.3), (-6.5, 1.0)],
    [(36.5, 28.0), (22.0, 23.0), (6.0, 21.5), (-8.0, 20.5), (-17.0, 17.0), (-24.0, 17.8)],
]
_SEGS = [(a, b) for path in PATHS for a, b in zip(path, path[1:])]

def near_path(x, y):
    best = 99.0
    for (ax, ay), (bx, by) in _SEGS:
        vx, vy = bx-ax, by-ay
        t = max(0, min(1, ((x-ax)*vx+(y-ay)*vy)/(vx*vx+vy*vy)))
        best = min(best, hypot(x-ax-t*vx, y-ay-t*vy))
    return best

def seg_dist(p, a, b):
    p, a, b = Vector(p[:2]), Vector(a[:2]), Vector(b[:2])
    ab = b-a
    t = max(0, min(1, (p-a).dot(ab)/max(ab.length_squared, 1e-9)))
    return (p-a-ab*t).length

# ------------------------------------------------------------------ geometry helpers
def mat(o, color):
    o.data.materials.clear()
    o.data.materials.append(art.colors[color])
    return o

def ball(name, c, size, color, seg=10):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=max(4, seg//2), location=c)
    o = bpy.context.object
    o.name = name
    o.scale = size if isinstance(size, (tuple, list, Vector)) else (size,)*3
    mat(o, color)
    for f in o.data.polygons: f.use_smooth = True
    return o

def facing(o, d): return mw.facing(o, d)

class Boxes:
    """Many unbevelled boxes in one mesh (planks, books, crates): cheap and ink-friendly."""
    def __init__(self): self.v, self.f, self.m = [], [], []
    def add(self, c, size, color, yaw=0.0, tilt=(0.0, 0.0)):
        hx, hy, hz = size[0]/2, size[1]/2, size[2]/2
        R = Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(tilt[0], 3, "X") @ Matrix.Rotation(tilt[1], 3, "Y")
        base = len(self.v)
        for sx, sy, sz in [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]:
            self.v.append(Vector(c)+R @ Vector((sx*hx, sy*hy, sz*hz)))
        for q in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
            self.f.append(tuple(base+i for i in q))
            self.m.append(color)
    def build(self, name):
        if not self.f: return None
        o = art.mesh(name, self.v, self.f, self.m[0])
        mw.paint_faces(o, self.m)
        for p in o.data.polygons: p.use_smooth = False
        return o

def post(name, a, b, r, color, sides=6):
    return art.stroke(name, [Vector(a), (Vector(a)+Vector(b))/2, Vector(b)], r, color, sides, 1)

def ring_pts(c, right, up, rx, ry, n=24, a0=0.0, a1=2*pi):
    return [c+right*rx*cos(a0+(a1-a0)*t/n)+up*ry*sin(a0+(a1-a0)*t/n) for t in range(n+1)]

def frame_axes(d, tilt=0.0):
    d = Vector((d[0], d[1], 0)).normalized()
    r = Vector((-d.y, d.x, 0))
    up = Vector((0, 0, 1))
    if tilt:
        up = (up*cos(tilt)-d*sin(tilt)).normalized()
        d = r.cross(up).normalized()
    return d, r, up

def round_door(c, d, w, h, door=BARK, frame=LWOOD, tilt=0.0, tag=None):
    """Oval door slab with a timber ring frame and brass knob; c = door centre, d = outward direction."""
    d, r, up = frame_axes(d, tilt)
    slab = art.oval("Round door plank", c, (w/2, .07, h/2), door, detail=20)
    facing(slab, d)
    art.stroke("Door frame timber", ring_pts(c+d*.05, r, up, w/2+.07, h/2+.07, 24), .07, frame, 6, 1)
    ball("Door knob brass", c+d*.1+r*w*.28, .055, BRASS, 8)
    art.stroke("Door plank groove", [c+d*.075-up*h*.42, c+d*.075, c+d*.075+up*h*.42], .014, IRON, 4, 1)
    if tag:
        mw.mark("Mark_Door_"+tag, c+d*1.0-up*h/2)
    return slab

def arch_door(base, d, w, h, door=BARK, frame=LWOOD, tag=None):
    """Rectangular door with a round top; base = bottom centre on the ground."""
    d, r, up = frame_axes(d)
    rect_h = h-w/2
    b = art.block("Arch door plank", base+up*rect_h/2+d*.02, (w, .1, rect_h), door, .02)
    facing(b, d)
    top = art.oval("Arch door plank", base+up*rect_h+d*.02, (w/2, .05, w/2), door, detail=20)
    facing(top, d)
    pts = [base-r*(w/2+.06)+d*.06, base-r*(w/2+.06)+up*rect_h+d*.06]
    pts += [base+up*rect_h+d*.06+r*(w/2+.06)*cos(pi-t*pi/8)+up*(w/2+.06)*sin(pi-t*pi/8) for t in range(1, 8)]
    pts += [base+r*(w/2+.06)+up*rect_h+d*.06, base+r*(w/2+.06)+d*.06]
    art.stroke("Door frame timber", pts, .07, frame, 6, 1)
    ball("Door knob brass", base+d*.14+r*w*.3+up*min(1.0, h*.45), .05, BRASS, 8)
    if tag:
        mw.mark("Mark_Door_"+tag, base+d*1.0)
    return b

def window(c, d, rad, frame=LWOOD, glow=GLOW, cross=True, tilt=0.0):
    d, r, up = frame_axes(d, tilt)
    pane = art.oval("Window glow pane", c, (rad, .03, rad), glow, detail=16)
    facing(pane, d)
    art.stroke("Window frame timber", ring_pts(c+d*.03, r, up, rad+.05, rad+.05, 20), .05, frame, 6, 1)
    if cross:
        art.stroke("Window mullion timber", [c+d*.05-r*rad, c+d*.05+r*rad], .025, frame, 4, 1)
        art.stroke("Window mullion timber", [c+d*.05-up*rad, c+d*.05+up*rad], .025, frame, 4, 1)

def cone_roof(c, r, z0, h, color, sides=24, scallop=True, finial=BRASS, name="Roof shingle plank"):
    rings = [(z0-.05, r*1.02, r*1.02, c.x, c.y), (z0+.05, r, r, c.x, c.y), (z0+h*.45, r*.62, r*.62, c.x, c.y),
             (z0+h*.85, r*.18, r*.18, c.x, c.y), (z0+h, .05, .05, c.x, c.y)]
    roof = art.lathe(name, rings, color, sides, 2)
    if scallop:
        for k in range(sides//2):
            a = k*2*pi/(sides//2)
            ball("Roof scallop shingle plank", (c.x+r*1.0*cos(a), c.y+r*1.0*sin(a), z0+.02), (.28*r/2, .12, .14), color, 6)
    if finial is not None:
        ball("Roof finial brass", (c.x, c.y, z0+h+.12), .14, finial, 8)
    return roof

def stump(name, c, r, h, seed, top=True):
    x, y, z0 = c.x, c.y, c.z-.1
    st = art.lathe(name+" bark", [(z0-.1, r*1.4, r*1.4, x, y), (z0+.12, r*1.25, r*1.25, x, y), (z0+.45, r*1.06, r*1.06, x, y),
                   (z0+h*.55, r, r, x, y), (z0+h, r*.97, r*.97, x, y), (z0+h+.03, r*.9, r*.9, x, y)], BARK, 32, 2)
    mw.bake_transform(st)
    for v in st.data.vertices:
        rel = Vector((v.co.x-x, v.co.y-y, 0))
        if rel.length > .01 and v.co.z < z0+h:
            a = atan2(rel.y, rel.x)
            v.co += rel.normalized()*(.05*abs(sin(a*13))+.05*nz(v.co, 1.3, seed))
    if top:
        art.lathe(name+" top rings timber", [(z0+h+.02, r*.92, r*.92, x, y), (z0+h+.05, r*.9, r*.9, x, y)], LWOOD, 32, 1)
    return st

def gable_roof(c, yaw, w, d, z_eave, rise, color, overhang=.35):
    """Two roof planes along local X (ridge) with a ridge beam; c = footprint centre."""
    R = Matrix.Rotation(yaw, 3, "Z")
    half = d/2+overhang
    slope = math.atan2(rise, d/2)
    L = math.hypot(half, rise*half/(d/2))
    bx = Boxes()
    for s in (-1, 1):
        mid = Vector((c.x, c.y, 0))+R @ Vector((0, s*half/2, 0))
        bx.add((mid.x, mid.y, z_eave+rise*(1-half/d)), (w+2*overhang, L, .14), color, yaw, (-s*slope, 0))
    o = bx.build("Gable roof shingle plank")
    ridge0 = Vector((c.x, c.y, z_eave+rise+.05))+R @ Vector((-(w/2+overhang), 0, 0))
    ridge1 = Vector((c.x, c.y, z_eave+rise+.05))+R @ Vector(((w/2+overhang), 0, 0))
    post("Roof ridge timber", ridge0, ridge1, .09, GWOOD, 6)
    return o

def awning(c, yaw, w, d, z, ca, cb, nx=12, ny=6, droop=.25):
    R = Matrix.Rotation(yaw, 3, "Z")
    verts, faces, fm = [], [], []
    for j in range(ny+1):
        for i in range(nx+1):
            x = -w/2+w*i/nx
            y = -d/2+d*j/ny
            zz = z+.28*(1-(2*y/d)**2)
            if j == 0:
                zz -= droop*.8+.08*abs(sin(i*pi/2))
            verts.append(Vector((c.x, c.y, 0))+R @ Vector((x, y, 0))+Vector((0, 0, zz)))
    for j in range(ny):
        for i in range(nx):
            faces.append((j*(nx+1)+i, j*(nx+1)+i+1, (j+1)*(nx+1)+i+1, (j+1)*(nx+1)+i))
            fm.append(ca if (i//2) % 2 == 0 else cb)
    aw = art.mesh("Awning cloth", verts, faces, ca)
    mw.paint_faces(aw, fm)
    aw.modifiers.new("Cloth thickness", "SOLIDIFY").thickness = .04
    return aw

def stall(c, yaw, w, d, ca, cb, goods, seed, tag=None):
    """Market stall: four posts, counter, striped awning and goods on the counter."""
    random.seed(seed)
    R = Matrix.Rotation(yaw, 3, "Z")
    z0 = c.z
    for sx in (-1, 1):
        for sy in (-1, 1):
            p = Vector((c.x, c.y, 0))+R @ Vector((sx*w/2, sy*d/2, 0))
            post("Stall post timber", (p.x, p.y, z0), (p.x, p.y, z0+2.35), .055, GWOOD)
    awning(c, yaw, w+.3, d+.4, z0+2.3, ca, cb)
    bx = Boxes()
    front = Vector((c.x, c.y, 0))+R @ Vector((0, -d/2+.35, 0))
    bx.add((front.x, front.y, z0+.5), (w-.2, .55, 1.0), LWOOD, yaw)
    for k in range(3):
        cp = Vector((c.x, c.y, 0))+R @ Vector((-w/3+k*w/3, d/4, 0))
        bx.add((cp.x, cp.y, z0+.22), (.5, .4, .44), GWOOD, yaw+random.uniform(-.2, .2))
    bx.build("Stall counter plank")
    for k in range(int(w*3)):
        g = Vector((c.x, c.y, 0))+R @ Vector((-w/2+.3+k*(w-.6)/max(1, int(w*3)-1), -d/2+.35+random.uniform(-.12, .12), 0))
        ball("Stall goods glaze", (g.x, g.y, z0+1.08), random.uniform(.09, .14), random.choice(goods), 8)
    sign = Vector((c.x, c.y, 0))+R @ Vector((0, -d/2-.25, 0))
    sb = art.block("Stall sign board plank", (sign.x, sign.y, z0+2.75), (w*.5, .06, .36), ca, .02)
    sb.rotation_euler.z = yaw
    if tag:
        mk = Vector((c.x, c.y, 0))+R @ Vector((0, -d/2-1.0, 0))
        mw.mark("Mark_Stall_"+tag, (mk.x, mk.y, z0))

def plank_walk(points, width, z, seed, color=LWOOD, posts=True, rails=True, step=.32, post_every=2.4):
    """Boardwalk on posts along a polyline at deck height z (or per-point z if points are 3D)."""
    random.seed(seed)
    pts = [Vector((p[0], p[1], p[2] if len(p) > 2 else z)) for p in points]
    dense = art.catmull(pts, 6) if len(pts) > 2 else pts
    bx = Boxes()
    total, acc, last_post = 0.0, 0.0, -99.0
    rails_l, rails_r = [], []
    for a, b in zip(dense, dense[1:]):
        seg = (b-a)
        L = seg.length
        if L < 1e-6: continue
        t = seg.normalized()
        yaw = atan2(t.y, t.x)
        side = Vector((-t.y, t.x, 0)).normalized()
        while acc < L:
            p = a+t*acc
            bx.add((p.x, p.y, p.z), (step*.86, width, .07), color, yaw+random.uniform(-.03, .03),
                   (random.uniform(-.02, .02), random.uniform(-.02, .02)))
            if total+acc-last_post >= post_every:
                last_post = total+acc
                for s in (-1, 1):
                    q = p+side*s*(width/2-.05)
                    if posts:
                        post("Walk post timber", (q.x, q.y, min(q.z-.05, th(q.x, q.y)-.3)), (q.x, q.y, q.z+(.9 if rails else .1)), .065, GWOOD)
                    if rails:
                        (rails_l if s < 0 else rails_r).append(q+Vector((0, 0, .85)))
            acc += step
        acc -= L
        total += L
    bx.build("Boardwalk deck plank")
    if rails:
        for rl in (rails_l, rails_r):
            if len(rl) > 1:
                art.stroke("Walk rail rope", rl, .025, EARTH, 5, 2)

def arch_bridge(a, b, width, rise, seed, color=LWOOD):
    a, b = Vector(a), Vector(b)
    pts = [a.lerp(b, t/6)+Vector((0, 0, rise*sin(pi*t/6))) for t in range(7)]
    plank_walk(pts, width, 0, seed, color, posts=False, rails=True, post_every=1.2)

def lantern_post(p, d, tag, h=2.2, color=GWOOD):
    d = Vector((d[0], d[1], 0)).normalized()
    base = Vector((p[0], p[1], th(p[0], p[1]) if len(p) < 3 else p[2]))
    art.stroke("Lantern post timber", [base-Vector((0, 0, .1)), base+Vector((0, 0, h)), base+Vector((0, 0, h+.05))+d*.45], .055, color, 6, 2)
    mw.anchor("Anchor_Lantern_"+tag, base+Vector((0, 0, h-.5))+d*.45, .45)

def string_lights(a, b, sag, n, seed, color=GLOW):
    a, b = Vector(a), Vector(b)
    rope = [a.lerp(b, t/12)-Vector((0, 0, sag*sin(pi*t/12))) for t in range(13)]
    art.stroke("Light string rope", rope, .015, IRON, 4, 2)
    for k in range(1, n+1):
        t = k/(n+1)
        p = a.lerp(b, t)-Vector((0, 0, sag*sin(pi*t)+.18))
        ball("Paper lantern glow", p, (.12, .12, .15), color, 8)

_INST = {}
def inst(proto, x, y, s=1.0, rot=None, z=None, seed=None):
    k = _INST.get(proto, 0)
    _INST[proto] = k+1
    e = bpy.data.objects.new("Inst_%s_%d" % (proto, k), None)
    e.location = (x, y, th(x, y) if z is None else z)
    rnd = random.Random(seed if seed is not None else k*7919+len(proto))
    e.rotation_euler = (0, 0, rnd.uniform(0, 2*pi) if rot is None else rot)
    e.scale = (s, s, s)
    e.empty_display_size = .3
    bpy.context.collection.objects.link(e)
    return e

def log_home(c, yaw, L, r, doors, windows, seed, door_side=-1, chimney=True):
    """A fallen-log home: bark cylinder with end-grain caps, doors (u along log, height, width, tag) on one side."""
    R = Matrix.Rotation(yaw, 3, "Z")
    zc = c.z+r*.62
    bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=r, depth=L, location=(c.x, c.y, zc), rotation=(0, pi/2, yaw))
    log = bpy.context.object
    log.name = "Log home shell bark"
    mat(log, BARK)
    mw.wobble(log, .06, 1.2, seed)
    for s in (-1, 1):
        e = Vector((c.x, c.y, 0))+R @ Vector((s*(L/2+.02), 0, 0))
        bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=r*.95, depth=.1, location=(e.x, e.y, zc), rotation=(0, pi/2, yaw))
        cap = bpy.context.object
        cap.name = "Log end grain timber"
        mat(cap, LWOOD)
        ax = R @ Vector((1, 0, 0))
        for rr in (.35, .65):
            art.stroke("Log end ring timber", ring_pts(e+ax*s*.06+Vector((0, 0, zc)), R @ Vector((0, 1, 0)), Vector((0, 0, 1)), r*rr, r*rr, 20), .02, BARK, 4, 1)
    side = R @ Vector((0, door_side, 0))
    for u, h, w, tag in doors:
        a0 = Vector((c.x, c.y, 0))+R @ Vector((u, 0, 0))
        zmid = c.z+h/2+.02
        # Built-in porch: a flat plank front set into the curve, so the door never floats off the bark.
        pc = a0+side*(r-.33)+Vector((0, 0, c.z+(h+.3)/2-.05))
        pb = art.block("Door porch plank", pc, (w+.55, .75, h+.3), GWOOD, .03)
        facing(pb, side)
        pr = art.block("Porch roof shingle plank", a0+side*(r-.1)+Vector((0, 0, c.z+h+.32)), (w+.85, 1.0, .1), ROOF, .02)
        pr.rotation_euler = (.32, 0, atan2(side.x, -side.y))
        round_door(a0+side*(r+.06)+Vector((0, 0, zmid)), side, w, h, tag=tag)
        for k in range(2):
            mw.plank("Door step plank", a0+side*(r+.35+k*.3)+Vector((0, 0, c.z+.08)), (w+.3-k*.2, .32, .16), LWOOD, seed+k, .02, .01)
    for u, zrel in windows:
        a0 = Vector((c.x, c.y, 0))+R @ Vector((u, 0, 0))
        z = zc+zrel*r
        off = math.sqrt(max(r*r-(z-zc)**2, .01))
        window(a0+side*(off+.01)+Vector((0, 0, z)), side, .32, tilt=-math.asin(max(-.9, min(.9, (z-zc)/r)))*.8)
    random.seed(seed)
    for k in range(int(L*1.2)):
        u = random.uniform(-L/2+.4, L/2-.4)
        a = random.uniform(-.6, .6)
        p = Vector((c.x, c.y, 0))+R @ Vector((u, sin(a)*r*.9, 0))+Vector((0, 0, zc+cos(a)*r*.95))
        ball("Moss cushion", p, (random.uniform(.4, .8), random.uniform(.3, .6), .16), MOSS if k % 3 else LMOSS, 10)
    if chimney:
        p = Vector((c.x, c.y, 0))+R @ Vector((L*.28, -side.y*0+.2, 0))
        art.stroke("Stove pipe brass", [p+Vector((0, 0, zc+r*.7)), p+Vector((0, 0, zc+r+.9))], .1, BRASS, 8, 1)
        art.lathe("Stove pipe cap brass", [(zc+r+.9, .18, .18, p.x, p.y), (zc+r+1.0, .22, .22, p.x, p.y), (zc+r+1.08, .05, .05, p.x, p.y)], BRASS, 12, 1)
    return log

def flower_patch(c, rad, n, seed, colors=(RED, LPINK, GOLD, LAVENDER, CREAM)):
    random.seed(seed)
    for k in range(n):
        a = random.uniform(0, 2*pi); rr = rad*math.sqrt(random.random())
        x, y = c[0]+rr*cos(a), c[1]+rr*sin(a)
        z = th(x, y)
        art.stroke("Flower stem reed", [(x, y, z), (x, y, z+.35)], .012, REED, 4, 1)
        ball("Flower bloom glaze", (x, y, z+.38), .07, random.choice(colors), 6)

# ------------------------------------------------------------------ TownKit: instanced prototypes (origin, z = 0)
def kit_oak(name):
    art.stroke(name+"__bark", [(0, 0, -.2), (-.2, 0, 3.2), (.15, 0, 5.2)], [.5, .38, .28], TRUNK, 8, 2)
    for c in range(5):
        a = c*1.3
        art.oval(name+"__moss", (1.2*cos(a)*(c > 0), .8*sin(a)*(c > 0), 6.4+(.6 if c == 0 else (-.3, .2, -.4, .1)[c-1])),
                 (1.8 if c == 0 else 1.35, 1.5 if c == 0 else 1.1, 1.3 if c == 0 else 1.0), (OAKC, LMOSS, OAKC, PINEC, OAKC)[c], detail=14)

def kit_willow(name):
    art.stroke(name+"__bark", [(0, 0, -.2), (.3, 0, 2.6), (-.2, 0, 5.0)], [.42, .3, .22], TRUNK, 8, 2)
    for c in range(3):
        art.oval(name+"__moss", ((-.4, .5, 0)[c], (.2, -.3, 0)[c], 5.7+c*.5), (2.3-c*.5, 1.9-c*.4, 1.1-c*.2), (WILLC, LMOSS, WILLC)[c], detail=14)
    for j in range(14):
        a = j*2*pi/14
        s0 = Vector((2.0*cos(a), 1.7*sin(a), 5.4))
        out = Vector((cos(a), sin(a), 0))
        L = 2.0+.9*abs(sin(j*1.7))
        art.stroke(name+"__moss", [s0, s0+out*.3-Vector((0, 0, L*.45)), s0+out*.4-Vector((0, 0, L))], [.15, .11, .04], WILLC, 5, 2)

def kit_pine(name):
    art.stroke(name+"__bark", [(0, 0, -.2), (0, 0, 8.0)], [.3, .12], TRUNK, 8, 1)
    for t in range(4):
        zb = 1.2+t*1.65; r = 2.0-.38*t; h = 2.4
        tier = art.lathe(name+"__moss", [(zb, r, r, 0, 0), (zb+h*.3, r*.72, r*.72, 0, 0), (zb+h, .08, .08, 0, 0)], PINEC if t % 2 else FOREST, 14, 1)
        mw.wobble(tier, .1, 1.4, t)

def kit_toadtree(name):
    art.lathe(name+"__moss", [(0, .5, .5, 0, 0), (2.0, .38, .38, 0, 0), (4.0, .34, .34, 0, 0)], CREAM, 14, 2)
    art.lathe(name+"__moss", [(3.6, .3, .3, 0, 0), (3.7, 1.9, 1.9, 0, 0), (4.0, 2.2, 2.2, 0, 0), (4.6, 1.8, 1.8, 0, 0), (5.1, .5, .5, 0, 0)], ROOF, 20, 2)
    for k in range(5):
        a = k*1.25
        ball(name+"__seal", (1.4*cos(a), 1.4*sin(a), 4.55), (.28, .28, .1), CREAM, 8)

def kit_bush(name):
    for k in range(4):
        a = k*1.6
        art.oval(name+"__moss", (.45*cos(a)*(k > 0), .4*sin(a)*(k > 0), .55+.15*(k == 0)), (.75, .65, .55), (OAKC, LMOSS, MOSS, OAKC)[k], detail=12)

def kit_fern(name):
    for k in range(7):
        a = k*2*pi/7
        tip = Vector((.75*cos(a), .75*sin(a), .35))
        art.stroke(name+"__moss", [(0, 0, 0), tip*.5+Vector((0, 0, .45)), tip], [.06, .05, .01], LMOSS if k % 2 else REED, 4, 2, (1, .3))

def kit_reeds(name):
    for k in range(5):
        a = k*1.3
        x, y = .35*cos(a), .3*sin(a)
        h = 1.2+.3*sin(k*2.1)
        top = Vector((x+.1*cos(a), y+.1*sin(a), h))
        art.stroke(name+"__moss", [(x, y, -.1), (x, y, h*.5), top], [.018, .014, .01], REED, 5, 1)
        art.oval(name+"__seal", top-Vector((0, 0, .16)), (.045, .045, .14), CATT, detail=8)
        art.stroke(name+"__moss", [(x, y, -.1), (x+.3*cos(a+1), y+.3*sin(a+1), h*.5), (x+.38*cos(a+1), y+.38*sin(a+1), h*.75)], [.025, .02, .003], REED, 4, 1, (1, .3))

def kit_shroom(name):
    art.lathe(name+"__moss", [(0, .09, .09, 0, 0), (.25, .075, .075, 0, 0), (.5, .07, .07, 0, 0)], CREAM, 8, 1)
    art.lathe(name+"__moss", [(.42, .05, .05, 0, 0), (.44, .26, .26, 0, 0), (.5, .3, .3, 0, 0), (.62, .24, .24, 0, 0), (.72, .08, .08, 0, 0)], RED, 12, 2)
    for k in range(3):
        a = k*2.1
        ball(name+"__seal", (.17*cos(a), .17*sin(a), .6), (.045, .045, .02), CREAM, 6)

def kit_rock(name):
    o = ball(name+"__stone", (0, 0, .1), (.5, .38, .3), STONE, 10)
    mw.wobble(o, .06, 3.0, 2)

def kit_step(name):
    o = ball(name+"__stone", (0, 0, .02), (.27, .22, .05), STONE, 10)
    mw.wobble(o, .02, 4.0, 3)

def kit_lantern_lo(name):
    """Far LOD for the short's Lantern prop (world.ts fits it to the real prop's bounds)."""
    art.lathe(name+"__brass", [(0, .3, .3, 0, 0), (.1, .3, .3, 0, 0), (.12, .24, .24, 0, 0)], BRASS, 8, 1)
    art.lathe(name+"__seal", [(.1, .24, .24, 0, 0), (.45, .28, .28, 0, 0), (.8, .24, .24, 0, 0)], LAMP, 8, 1)
    art.lathe(name+"__brass", [(.78, .3, .3, 0, 0), (.9, .26, .26, 0, 0), (1.0, .08, .08, 0, 0)], BRASS, 8, 1)
    art.stroke(name+"__brass", [(-.12, 0, .98), (0, 0, 1.15), (.12, 0, .98)], .025, BRASS, 4, 1)

def kit_barrel_lo(name):
    art.lathe(name+"__timber", [(0, .32, .32, 0, 0), (.4, .38, .38, 0, 0), (.8, .32, .32, 0, 0)], LWOOD, 10, 1)

def kit_teapot_lo(name):
    art.lathe(name+"__seal", [(0, .22, .22, 0, 0), (.25, .34, .34, 0, 0), (.5, .22, .22, 0, 0), (.6, .06, .06, 0, 0)], TEAL, 10, 1)
    art.stroke(name+"__seal", [(.3, 0, .2), (.5, 0, .4)], .05, TEAL, 5, 1)

def kit_oilcan_lo(name):
    art.lathe(name+"__brass", [(0, .2, .2, 0, 0), (.3, .2, .2, 0, 0), (.4, .05, .05, 0, 0)], BRASS, 8, 1)

def kit_herb(name):
    for k in range(6):
        a = k*1.05
        art.stroke(name+"__moss", [(0, 0, 0), (.12*cos(a), .12*sin(a), .25), (.2*cos(a), .2*sin(a), .4)], [.03, .025, .008], (SAGE, LMOSS, SAGE)[k % 3], 4, 1)
    ball(name+"__seal", (0, 0, .42), .07, LAVENDER, 6)

def kit_pot(name):
    art.lathe(name+"__seal", [(0, .14, .14, 0, 0), (.25, .2, .2, 0, 0), (.3, .22, .22, 0, 0), (.32, .2, .2, 0, 0)], TERRA, 12, 1)
    for k in range(4):
        a = k*1.57
        ball(name+"__seal", (.08*cos(a), .08*sin(a), .4), .09, (LPINK, GOLD, RED, LAVENDER)[k], 6)
    ball(name+"__moss", (0, 0, .33), (.2, .2, .07), LMOSS, 8)

def kit_pad(name):
    verts = [(0, 0, 0)]+[(cos(a)*1.0, sin(a)*1.0, 0) for a in [(.3+t*(2*pi-.6)/18) for t in range(19)]]
    faces = [(0, t+1, t+2) for t in range(18)]
    o = art.mesh(name+"__moss", verts, faces, LILY)
    o.modifiers.new("Leaf thickness", "SOLIDIFY").thickness = .03

def kit_fence(name):
    bx = Boxes()
    for x in (-1.0, 0.0, 1.0):
        bx.add((x, 0, .45), (.09, .09, .9), GWOOD)
    for z in (.35, .7):
        bx.add((0, 0, z), (2.1, .05, .1), GWOOD)
    bx.build(name+"__timber")

def kit_lamppost(name):
    art.stroke(name+"__timber", [(0, 0, -.1), (0, 0, 2.2), (.05, 0, 2.3), (.45, 0, 2.3)], .055, GWOOD, 6, 2)
    art.oval(name+"__seal", (.45, 0, 1.95), (.14, .14, .2), LAMP, detail=10)
    art.lathe(name+"__brass", [(2.13, .16, .16, .45, 0), (2.2, .07, .07, .45, 0)], BRASS, 10, 1)

def kit_crate(name):
    bx = Boxes()
    bx.add((0, 0, .25), (.5, .5, .5), LWOOD)
    for z in (.05, .45):
        bx.add((0, 0, z), (.54, .54, .06), GWOOD)
    bx.build(name+"__timber")

KIT = {"TreeOak": kit_oak, "TreeWillow": kit_willow, "TreePine": kit_pine, "TreeToad": kit_toadtree, "Bush": kit_bush,
       "Fern": kit_fern, "Reeds": kit_reeds, "Shroom": kit_shroom, "Rock": kit_rock, "PathStep": kit_step, "Herb": kit_herb,
       "FlowerPot": kit_pot, "PadSmall": kit_pad, "Fence": kit_fence, "LampPost": kit_lamppost, "Crate": kit_crate,
       "PropLantern_lo": kit_lantern_lo, "PropBarrel_lo": kit_barrel_lo, "PropTeapot_lo": kit_teapot_lo, "PropOilCan_lo": kit_oilcan_lo}
KIT_LOD = {"TreeOak": .22, "TreeWillow": .22, "TreePine": .3, "TreeToad": .3, "Bush": .3, "Reeds": .3}

def town_kit():
    for proto, fn in KIT.items():
        fn("Kit_"+proto)
    # Far LODs: decimated copies (world.ts swaps them per shot by camera distance).
    bpy.context.view_layer.update()
    for proto, ratio in KIT_LOD.items():
        for o in [o for o in bpy.context.scene.objects if o.type == "MESH" and o.name.split("__")[0] == "Kit_"+proto]:
            c = o.copy(); c.data = o.data.copy()
            bpy.context.collection.objects.link(c)
            c.name = o.name.replace("Kit_"+proto+"__", "Kit_"+proto+"_lo__")
            c.modifiers.new("Far LOD", "DECIMATE").ratio = ratio

# ------------------------------------------------------------------ TownTerrain
def town_terrain():
    """Ground, shore, pond bed, the Root Tunnels bank wall, path stones, woods ring and dressing (instanced)."""
    X0, X1, Y0, Y1, STEP = -84, 88, -78, 64, 1.0
    xs = [X0+i*STEP for i in range(int((X1-X0)/STEP)+1)]
    ys = [Y0+j*STEP for j in range(int((Y1-Y0)/STEP)+1)]
    H = [[th(x, y) for x in xs] for y in ys]
    verts = [(x, y, H[j][i]) for j, y in enumerate(ys) for i, x in enumerate(xs)]
    nx = len(xs)
    faces, fm = [], []
    for j in range(len(ys)-1):
        for i in range(nx-1):
            faces.append((j*nx+i, j*nx+i+1, (j+1)*nx+i+1, (j+1)*nx+i))
            cx, cy = xs[i]+STEP/2, ys[j]+STEP/2
            h = (H[j][i]+H[j][i+1]+H[j+1][i]+H[j+1][i+1])/4
            if h < -.3: c = DEEP
            elif h < .04 and water_depth(cx, cy) > -1.6: c = SAND
            elif near_path(cx, cy) < .95: c = EARTH
            elif hypot(cx-GREEN.x, cy-GREEN.y) < 9.5: c = LMOSS
            else: c = MOSS
            fm.append(c)
    g = art.mesh("Town ground moss", verts, faces, MOSS)
    mw.paint_faces(g, fm)
    # Root Tunnels bank: a leaning earth wall along the ridge's steep face (doors are in RootTunnels).
    rows, cols = 8, 44
    bv, bf = [], []
    for j in range(rows+1):
        t = j/rows
        for i in range(cols+1):
            v = -10.5+21.0*i/cols
            along = 1-smooth(7.0, 11.0, abs(v))
            foot = RIDGE_C+RIDGE_T*v+RIDGE_N*2.7
            base = th(foot.x+RIDGE_N.x*.6, foot.y+RIDGE_N.y*.6)-.25
            top = base+.25+RIDGE_H*along*.98
            p = foot-RIDGE_N*(1.3*t)
            q = Vector((p.x, p.y, base+(top-base)*t))
            q += Vector((RIDGE_N.x, RIDGE_N.y, 0))*(.22*nz(q, .8, 4))
            bv.append(q)
    for j in range(rows):
        for i in range(cols):
            bf.append((j*(cols+1)+i, (j+1)*(cols+1)+i, (j+1)*(cols+1)+i+1, j*(cols+1)+i+1))
    bank = art.mesh("Earth bank stone", bv, bf, EARTH)
    bank.modifiers.new("Bank thickness", "SOLIDIFY").thickness = .5
    random.seed(31)
    for k in range(26):                                            # overhanging roots and a moss lip
        v = random.uniform(-9.5, 9.5)
        along = 1-smooth(7.0, 11.0, abs(v))
        if along < .3: continue
        lip = RIDGE_C+RIDGE_T*v+RIDGE_N*1.2
        z = th(lip.x, lip.y)+.05
        p0 = Vector((lip.x, lip.y, z))
        n3 = Vector((RIDGE_N.x, RIDGE_N.y, 0))
        if k % 2:
            art.stroke("Hanging root bark", [p0, p0+n3*.5-Vector((0, 0, .6)), p0+n3*.6-Vector((0, 0, random.uniform(1.2, 2.4)))], [.12, .08, .03], BARK, 6, 2)
        else:
            ball("Moss lip cushion", p0+n3*.2, (random.uniform(.6, 1.1), random.uniform(.5, .8), .25), MOSS, 10)
    # Stepping stones on the main routes.
    k = 0
    for path in PATHS[:5]:
        for (ax, ay), (bx_, by) in zip(path, path[1:]):
            n = max(2, int(hypot(bx_-ax, by-ay)/.9))
            for i in range(n):
                t = (i+.5)/n
                x, y = ax+(bx_-ax)*t, ay+(by-ay)*t
                k += 1
                if water_depth(x, y) > -.4: continue
                inst("PathStep", x+.25*sin(k*2.3), y+.2*cos(k*1.7), 1.0, seed=k)
    # Woods: ring of trees, plus groves between districts; keep district pads, paths, water and the
    # sightline corridors from every district to the Lantern Tower clear.
    pads = [(-4, 6, 13), (TOWER.x, TOWER.y, 9), (-20, 6.5, 5.5), (-11.5, 9, 4), (-4, 16.5, 4.5), (GREEN.x, GREEN.y, 14),
            (HOLLOW.x, HOLLOW.y, 10), (-38, 22, 9), (-30, 20, 12), (34, -6, 10), (-34, -9, 14), (45, 16, 5), (-27, 1.6, 4)]
    views = [(-4, 6), (GREEN.x, GREEN.y), (HOLLOW.x, HOLLOW.y), (-42, 23), (34, -6), (-34, -9), (ISLAND[0], ISLAND[1]), (14, -24)]
    def clear(x, y, r=0.0):
        if water_depth(x, y) > -1.5-r: return False
        if near_path(x, y) < 1.6+r: return False
        if any(hypot(x-a, y-b) < rr+r for a, b, rr in pads): return False
        if any(hypot(x-a, y-b) < 7 for a, b in CAMERA_EYES): return False
        if any(seg_dist((x, y), v, TOWER) < 6.0+r and hypot(x-TOWER.x, y-TOWER.y) > 10 for v in views): return False
        return True
    random.seed(77)
    kinds = ["TreeOak", "TreePine", "TreeWillow", "TreeOak", "TreePine", "TreeToad", "TreeOak", "TreePine"]
    placed = []
    tries = 0
    while len(placed) < 260 and tries < 6000:
        tries += 1
        a = random.uniform(0, 2*pi)
        rr = random.uniform(60, 86)
        x, y = 2+rr*cos(a), -5+rr*sin(a)/1.15
        if not (X0+4 < x < X1-4 and Y0+4 < y < Y1-4): continue
        if not clear(x, y, 1.0) or any(hypot(x-p, y-q) < 4.2 for p, q in placed): continue
        placed.append((x, y))
        inst(kinds[len(placed) % len(kinds)], x, y, random.uniform(1.0, 1.5))
    groves = [(-12, 30, 8, 9), (16, 30, 7, 7), (52, 0, 7, 8), (-55, 0, 7, 8), (-20, 40, 10, 10), (50, 40, 8, 7),
              (24, 14, 3, 2), (-46, 34, 6, 6), (52, -26, 6, 6), (-52, -32, 6, 6)]
    for gx, gy, gr, n in groves:
        for i in range(n*3):
            if n <= 0: break
            x, y = gx+random.uniform(-gr, gr), gy+random.uniform(-gr, gr)
            if not clear(x, y, .5) or any(hypot(x-p, y-q) < 3.6 for p, q in placed): continue
            placed.append((x, y)); n -= 1
            inst(random.choice(kinds), x, y, random.uniform(.8, 1.25))
    # Dressing: bushes, ferns, rocks, mushrooms and reeds along the shore.
    for i in range(170):
        x, y = random.uniform(-62, 66), random.uniform(-58, 48)
        if not clear(x, y, -.8): continue
        inst(random.choice(["Bush", "Fern", "Fern", "Rock", "Shroom", "Bush"]), x, y, random.uniform(.7, 1.4))
    for i in range(900):
        x, y = random.uniform(-58, 62), random.uniform(-58, 26)
        w = water_depth(x, y)
        if -.2 < w < 1.4 and near_path(x, y) > 2.0 and not any(hypot(x-a, y-b) < 6 for a, b in CAMERA_EYES):
            if any(hypot(x-a, y-b) < 3.5 for a, b in [(4.5, -2.5), (-10, -1), (-27, 1.6), (29, -2), (34, -5), (39, -8.5), (25, -1.2), (11.5, -2)]):
                continue
            inst("Reeds", x, y, random.uniform(.8, 1.3), z=max(th(x, y), WATER-.3))
    for i in range(140):
        x, y = random.uniform(-50, 50), random.uniform(-54, -4)
        if water_depth(x, y) > 2.0 and hypot(x-ISLAND[0], y-ISLAND[1]) > 8:
            if hypot(x+34, y+9) < 13 or hypot(x-10, y+47) < 16: continue
            inst("PadSmall", x, y, random.uniform(.35, .75), z=WATER+.01)

# ------------------------------------------------------------------ Log Row (additions around the short's core)
def log_row():
    """Nana Clover's bakery stump, two more log homes, lanterns, fences, laundry line, flowers."""
    # Nana Clover (0.95): wide low round door.
    c = P(-11.5, 9.0)
    stump("Bakery stump", c, 2.1, 3.0, 5, top=False)
    cone_roof(c, 2.6, c.z+2.9, 2.2, TERRA, 24, True, ROSE)
    d = Vector((.55, -.83, 0)).normalized()
    r = Vector((-d.y, d.x, 0))
    dh = door_h(.95)
    round_door(c+d*2.12+Vector((0, 0, dh/2+.02)), d, 1.55, dh, ROSE, LWOOD, tag="NanaClover")
    for k in range(2):
        mw.plank("Door step plank", c+d*(2.5+k*.32)+Vector((0, 0, .06)), (1.8-k*.2, .34, .14), LWOOD, 51+k, .02, .01)
    w2 = (d*cos(.9)+r*sin(.9)).normalized()
    window(c+w2*2.12+Vector((0, 0, 1.55)), w2, .45, glow=KILN)
    awning(c+w2*2.6+Vector((0, 0, 0)), atan2(w2.y, w2.x)-pi/2, 1.6, 1.0, c.z+2.0, ROSE, CREAM, 8, 4, .15)
    ch = c+Vector((-.9, .8, 0))
    art.lathe("Bakery chimney stone", [(c.z+2.4, .38, .38, ch.x, ch.y), (c.z+5.6, .32, .32, ch.x, ch.y), (c.z+5.8, .4, .4, ch.x, ch.y), (c.z+6.0, .3, .3, ch.x, ch.y)], PSTONE, 12, 1)
    sp = c+d*2.3-r*1.4
    art.stroke("Bakery sign bracket timber", [sp+Vector((0, 0, 0)), sp+Vector((0, 0, 2.6)), sp+Vector((0, 0, 2.6))-r*.7], .05, GWOOD, 6, 2)
    ball("Bakery sign loaf glaze", sp-r*.7+Vector((0, 0, 2.15)), (.42, .2, .22), TERRA, 12)
    bx = Boxes()
    rack = c+d*2.6+r*1.5
    for z in (.4, .8):
        bx.add((rack.x, rack.y, rack.z+z), (1.0, .4, .05), LWOOD, atan2(d.y, d.x)+pi/2)
    bx.build("Bread rack plank")
    for k in range(5):
        ball("Bread loaf glaze", rack+Vector((0, 0, .47 if k < 3 else .87))+r*(-.3+.3*(k % 3)), (.14, .09, .07), TERRA if k % 2 else BRASS, 8)
    for k in range(3):
        ball("Flour sack cloth", c+d*2.4-r*(.8+.35*k)+Vector((0, 0, .25)), (.2, .18, .26), CREAM, 8)
    mw.anchor("Anchor_Barrel_Bakery", c+d*2.7-r*2.2, 1.0)
    lantern_post((c+d*3.0+r*1.0).to_2d(), -r, "Bakery")
    # Log homes (Willow-scale residents: door 2.3 m; one family of small mice at 1.4 m).
    log_home(P(-20, 6.5), math.radians(12), 8.0, 2.2, [(-1.6, door_h(1.0), 1.25, "LogHomeA"), (2.2, door_h(.6), .9, "LogHomeA2")],
             [(.4, .15), (3.3, .2), (-3.2, .25)], 61, -1)
    log_home(P(-4, 16.8), math.radians(-8), 7.0, 1.95, [(.8, door_h(.95), 1.2, "LogHomeB")], [(-1.4, .25), (2.4, .2)], 71, 1)
    # Laundry line between home A and a post; fence along the back lane; flowers; lamps on the street.
    a = P(-16.0, 4.6, 2.2); b = P(-12.6, 4.2, 2.2)
    post("Laundry post timber", (b.x, b.y, b.z-2.3), b+Vector((0, 0, .1)), .05, GWOOD)
    rope = [a.lerp(b, t/8)-Vector((0, 0, .25*sin(pi*t/8))) for t in range(9)]
    art.stroke("Laundry line rope", rope, .012, CREAM, 4, 2)
    for k, col in enumerate([ROSE, CREAM, KTEAL, GOLD]):
        p = rope[2+k]
        cl = art.block("Laundry cloth", p-Vector((0, 0, .28)), (.42, .03, .5), col, .02)
        cl.rotation_euler.z = math.radians(-7)
    for k, (x, y) in enumerate([(-7.0, 13.0), (-5.0, 13.4), (-3.0, 13.6), (-1.0, 13.7)]):
        inst("Fence", x, y, 1.0, rot=math.radians(6))
    flower_patch((-14.2, 2.4), 1.4, 16, 3)
    flower_patch((-1.5, 2.0), 1.0, 10, 4)
    for k, (x, y) in enumerate([(-6.0, .4), (0.0, 2.6), (6.2, .2), (-15.5, .1), (-21.5, .4)]):
        lantern_post((x, y), (0, 1, 0), "Street%d" % k)
    for x, y in [(-17.5, 3.0), (-9.0, 11.6), (-7.5, 7.5), (-1.0, 18.8)]:
        inst("FlowerPot", x, y, 1.0)
    mw.mark("Mark_LogRow_Street", P(-2.5, 3.0))

# ------------------------------------------------------------------ Star Loft (library + observatory on the tower)
def tower_pt(deg, rad, z):
    a = math.radians(deg)
    return Vector((TOWER.x+rad*sin(a), TOWER.y-rad*cos(a), z))

def pod_shell(c, r, z0, wall, door_deg, door_w, door_hh, color, name):
    """Round wooden room: thick cylinder wall (mw.shell) with a door gap and round window gaps."""
    nu, nv = 8, 40          # mw.shell wraps its second index: u = height rows, v = around
    win_degs = [door_deg+70, door_deg+140, door_deg+210, door_deg+290]
    def Pf(u, v, dd):
        a = v*2*pi
        rr = r-(.18 if dd else 0)
        return Vector((c.x+rr*sin(a), c.y-rr*cos(a), z0+u*wall))
    def group(j, i):
        deg = (i+.5)/nv*360
        zz = (j+.5)/nu*wall
        dd = (deg-door_deg+180) % 360-180
        if abs(dd) < math.degrees(door_w/2/r) and zz < door_hh: return None
        for wd in win_degs:
            ww = (deg-wd+180) % 360-180
            if abs(ww) < 9 and wall*.42 < zz < wall*.72: return None
        return "w"
    mw.shell({"w": name}, Pf, nu, nv, True, group, (color, color, color))
    for wd in win_degs:
        a = math.radians(wd)
        dd = Vector((sin(a), -cos(a), 0))
        window(Vector((c.x, c.y, z0+wall*.57))+dd*(r-.09), dd, .36, glow=GLOW, cross=True)
    return win_degs

def star_loft():
    S = TS
    # Library (Ottilie 1.2 -> 2.8 m door): a round room on stilts behind the tower, bridge into tier one.
    lc = tower_pt(200, 6.0, 0)
    z0 = 3.3
    deck = art.lathe("Library floor plank", [(z0-.25, 2.75, 2.75, lc.x, lc.y), (z0, 2.75, 2.75, lc.x, lc.y)], LWOOD, 28, 1)
    for k in range(6):
        a = k*pi/3+.3
        p = lc+Vector((2.2*cos(a), 2.2*sin(a), 0))
        post("Library stilt timber", (p.x, p.y, th(p.x, p.y)-.2), (p.x, p.y, z0-.2), .12, GWOOD, 8)
    to_tower = (TOWER.to_3d()-lc).normalized()
    door_deg = math.degrees(atan2(to_tower.x, -to_tower.y))
    pod_shell(lc, 2.4, z0, 3.3, door_deg, 1.5, door_h(1.2), MIDNIGHT, "Library wall plank")
    cone_roof(Vector((lc.x, lc.y, 0)), 2.85, z0+3.3, 2.6, MIDNIGHT, 24, True, None)
    star = ball("Star finial brass", (lc.x, lc.y, z0+6.15), (.28, .08, .28), GOLD, 8)
    star.rotation_euler.z = .5
    # Book balcony: a curved shelf of coloured spines along the outside rail.
    bx = Boxes()
    for k in range(46):
        a = math.radians(door_deg+40+k*6)
        rr = 2.62
        h = .32+.12*sin(k*2.7)
        bx.add((lc.x+rr*sin(a), lc.y-rr*cos(a), z0+.05+h/2), (.09, .26, h), [ROSE, GOLD, KTEAL, CREAM, RED, SAGE, LAVENDER][k % 7], -a)
    bx.build("Book spine cloth")
    rail = [Vector((lc.x+2.72*sin(math.radians(door_deg+30+k*10)), lc.y-2.72*cos(math.radians(door_deg+30+k*10)), z0+.95)) for k in range(31)]
    art.stroke("Balcony rail timber", rail, .035, LWOOD, 5, 2)
    br0 = lc+to_tower*2.35+Vector((0, 0, z0+.02)); br1 = TOWER.to_3d()+(lc-TOWER.to_3d()).normalized()*2.9+Vector((0, 0, z0+.02))
    plank_walk([br0, br1], 1.3, 0, 81, LWOOD, posts=False, rails=True, post_every=.6)
    mw.mark("Mark_Door_OttilieHush", lc+to_tower*1.0+Vector((0, 0, z0)))
    # Observatory (Ottilie / Umber): a round pod with a slit dome and brass telescope, off tier two.
    oc = tower_pt(128, 6.4, 0)
    z1 = 7.0
    art.lathe("Observatory floor plank", [(z1-.3, 2.5, 2.5, oc.x, oc.y), (z1, 2.5, 2.5, oc.x, oc.y)], LWOOD, 28, 1)
    to_t = (TOWER.to_3d()-oc).normalized()
    od = math.degrees(atan2(to_t.x, -to_t.y))
    pod_shell(oc, 2.2, z1, 2.9, od, 1.4, door_h(1.2), CREAM, "Observatory wall plank")
    dome = art.lathe("Observatory dome brass", [(z1+2.85, 2.35, 2.35, oc.x, oc.y), (z1+3.6, 2.15, 2.15, oc.x, oc.y), (z1+4.4, 1.5, 1.5, oc.x, oc.y),
                     (z1+4.85, .6, .6, oc.x, oc.y), (z1+4.95, .05, .05, oc.x, oc.y)], TEAL, 28, 2)
    out_d = Vector((-to_t.x, -to_t.y, 0)).normalized()
    slit_pts = [Vector((oc.x, oc.y, z1+2.95))+out_d*2.22*cos(a)+Vector((0, 0, 2.00*sin(a))) for a in [0.18+t*1.32/8 for t in range(9)]]
    art.stroke("Dome slit iron", slit_pts, .16, BLACK, 6, 2)
    tel_a = Vector((oc.x, oc.y, z1+2.6))
    tel_d = (Vector((-to_t.x, -to_t.y, 0))*.55+Vector((0, 0, .85))).normalized()
    art.stroke("Telescope tube brass", [tel_a, tel_a+tel_d*1.8, tel_a+tel_d*3.4], [.32, .26, .22], BRASS, 12, 1)
    for k in range(3):
        a = k*2*pi/3+.4
        p = oc+Vector((1.9*cos(a), 1.9*sin(a), 0))
        art.stroke("Observatory strut timber", [(p.x+.6*cos(a), p.y+.6*sin(a), th(p.x, p.y)-.2), (p.x, p.y, z1*.5), (p.x*.9+oc.x*.1, p.y*.9+oc.y*.1, z1-.3)], [.16, .14, .12], GWOOD, 8, 2)
    ob0 = oc+to_t*2.2+Vector((0, 0, z1)); ob1 = TOWER.to_3d()+(oc-TOWER.to_3d()).normalized()*2.45+Vector((0, 0, z1))
    plank_walk([ob0, ob1], 1.2, 0, 82, LWOOD, posts=False, rails=True, post_every=.6)
    mw.mark("Mark_Door_Observatory", oc+to_t*1.0+Vector((0, 0, z1)))
    # Umber's night-watch bell on the top deck rim, a weather star and paper-star strings.
    deck_z = 5.86*S
    bp = tower_pt(250, 2.0, deck_z)
    art.stroke("Bell bracket iron", [bp, bp+Vector((0, 0, 1.0)), bp+Vector((0, 0, 1.05))+(bp-TOWER.to_3d().to_3d()).normalized()*0], .05, IRON, 6, 2)
    art.lathe("Night bell brass", [(deck_z+.35, .05, .05, bp.x, bp.y), (deck_z+.45, .22, .22, bp.x, bp.y), (deck_z+.8, .18, .18, bp.x, bp.y), (deck_z+.95, .06, .06, bp.x, bp.y)], BRASS, 14, 2)
    string_lights(Vector((lc.x, lc.y, z0+5.4)), tower_pt(180, 2.0, 4.66*S+1.0), 1.0, 5, 83, LAMP)
    string_lights(Vector((oc.x, oc.y, z1+4.8)), tower_pt(120, 1.9, 4.66*S+1.6), .8, 4, 84, LAMP)
    # Tower quay: a boardwalk along the shore in front of the tower (paths pass outside the strut feet).
    plank_walk([(11.0, -2.3, .28), (14.5, -3.0, .28), (17.8, -1.3, .28), (19.6, .6, .3)], 1.6, .28, 85)
    lantern_post((14.2, -3.6, .28), (0, 1, 0), "Quay1", 2.0)
    lantern_post((18.6, -1.7, .28), (-.6, .8, 0), "Quay2", 2.0)
    mw.mark("Mark_Door_Tower", tower_pt(-8, 4.6, 0))

# ------------------------------------------------------------------ Town Green
def town_green():
    """Mossy square: bandstand, notice board, Mayor Zinnia's toadstool hall, Yarrow's tree house and herb garden."""
    g = GREEN
    # Bandstand: octagonal deck, posts, scalloped roof.
    bc = P(g.x-3.5, g.y-1.0)
    art.lathe("Bandstand deck plank", [(bc.z-.1, 3.3, 3.3, bc.x, bc.y), (bc.z+.7, 3.25, 3.25, bc.x, bc.y)], LWOOD, 8, 1)
    art.lathe("Bandstand plinth stone", [(bc.z-.2, 3.45, 3.45, bc.x, bc.y), (bc.z+.25, 3.4, 3.4, bc.x, bc.y)], PSTONE, 8, 1)
    rail = []
    for k in range(8):
        a = k*pi/4+pi/8
        p = Vector((bc.x+3.0*cos(a), bc.y+3.0*sin(a), bc.z+.7))
        post("Bandstand post timber", p, p+Vector((0, 0, 2.7)), .09, CREAM, 8)
        rail.append(p+Vector((0, 0, .85)))
    rail.append(rail[0])
    art.stroke("Bandstand rail timber", rail, .05, CREAM, 5, 1)
    cone_roof(bc, 3.6, bc.z+3.35, 2.4, ROOF, 16, True, GOLD)
    for k in range(3):
        mw.plank("Bandstand step plank", (bc.x+.0, bc.y-3.5-k*.32, bc.z+.55-k*.22), (1.6, .34, .14), LWOOD, 90+k, .02, .01)
    mw.mark("Mark_Bandstand_Stage", Vector((bc.x, bc.y, bc.z+.7)))
    # Notice board.
    nb = P(g.x+4.5, g.y-5.0)
    for s in (-1, 1):
        post("Notice post timber", (nb.x+s*.8, nb.y, nb.z-.1), (nb.x+s*.8, nb.y, nb.z+2.4), .07, GWOOD)
    art.block("Notice board plank", (nb.x, nb.y, nb.z+1.55), (1.8, .08, 1.1), LWOOD, .02)
    gr = art.block("Notice roof shingle plank", (nb.x, nb.y, nb.z+2.35), (2.1, .6, .08), ROOF, .02)
    gr.rotation_euler.x = .25
    random.seed(9)
    for k in range(7):
        n = art.block("Notice paper", (nb.x-.65+k*.22, nb.y-.06, nb.z+1.3+.35*(k % 2)), (.18, .01, .24), CREAM if k % 3 else GOLD, .005)
        n.rotation_euler.y = random.uniform(-.15, .15)
    mw.mark("Mark_NoticeBoard", Vector((nb.x, nb.y-1.0, nb.z)))
    # Mayor's hall (Zinnia 1.5 -> 3.5 m door): plaster drum, timber bands, giant toadstool roof, clock.
    hc = P(g.x, g.y+11.0)
    hr, hw = 5.0, 4.6
    dh = door_h(1.5)
    nu, nv = 10, 48
    def Ph(u, v, dd):
        a = v*2*pi
        rr = hr-(.3 if dd else 0)
        return Vector((hc.x+rr*sin(a), hc.y-rr*cos(a), hc.z-.2+u*(hw+.2)))
    def gh(j, i):
        deg = (i+.5)/nv*360
        zz = (j+.5)/nu*hw
        dd = (deg+180) % 360-180
        if abs(dd) < 13 and zz < dh: return None
        for wd in (-48, 48, 100, -100):
            if abs(dd-wd) < 7 and 1.4 < zz < 3.2: return None
        return "w"
    mw.shell({"w": "Hall wall plaster"}, Ph, nu, nv, True, gh, (PLASTER, PLASTER, PLASTER))
    for wd in (-48, 48, 100, -100):
        a = math.radians(wd)
        dd = Vector((sin(a), -cos(a), 0))
        window(Vector((hc.x, hc.y, hc.z+2.3))+dd*(hr-.12), dd, .5, glow=GLOW)
    for z in (.15, hw-.2):
        art.lathe("Hall band timber", [(hc.z+z-.12, hr+.06, hr+.06, hc.x, hc.y), (hc.z+z+.12, hr+.06, hr+.06, hc.x, hc.y)], GWOOD, 48, 1)
    arch_door(Vector((hc.x, hc.y-hr+.15, hc.z)), (0, -1, 0), 2.2, dh, BARK, GOLD, tag="MayorZinnia")
    roof_rings = [(hc.z+hw-.3, 1.6, 1.6), (hc.z+hw, 6.6, 6.6), (hc.z+hw+.4, 7.0, 7.0), (hc.z+hw+1.6, 6.2, 6.2), (hc.z+hw+3.0, 4.0, 4.0), (hc.z+hw+3.8, 1.2, 1.2)]
    art.lathe("Hall toadstool cap glaze", [(z, a, b, hc.x, hc.y) for z, a, b in roof_rings], ROOF, 40, 2)
    random.seed(12)
    for k in range(11):
        a = k*2*pi/11+random.uniform(-.1, .1)
        rr = random.uniform(3.0, 5.6)
        zz = hc.z+hw+3.8-(rr/7.0)**2*3.3
        s = ball("Hall cap spot seal", (hc.x+rr*cos(a), hc.y+rr*sin(a), zz+.12), (.55, .55, .14), CREAM, 10)
    clock = Vector((hc.x, hc.y-hr-.05, hc.z+dh+.75))
    cd = art.oval("Hall clock face seal", clock, (.6, .06, .6), CREAM, detail=20)
    art.stroke("Hall clock rim brass", ring_pts(clock+Vector((0, -.05, 0)), Vector((1, 0, 0)), Vector((0, 0, 1)), .64, .64, 24), .05, GOLD, 6, 1)
    art.stroke("Clock hand iron", [clock+Vector((0, -.09, 0)), clock+Vector((.0, -.09, .45))], .03, IRON, 4, 1)
    art.stroke("Clock hand iron", [clock+Vector((0, -.09, 0)), clock+Vector((.3, -.09, -.12))], .03, IRON, 4, 1)
    for k in range(4):
        mw.plank("Hall step plank", (hc.x, hc.y-hr-.45-k*.38, hc.z-.06-k*.17), (3.4+k*.4, .4, .2), PSTONE, 95+k, .02, .005)
    for s in (-1, 1):
        fp = Vector((hc.x+s*3.4, hc.y-hr-1.6, 0)); fp.z = th(fp.x, fp.y)
        post("Flag pole timber", fp-Vector((0, 0, .1)), fp+Vector((0, 0, 5.6)), .06, CREAM, 6)
        pen = art.mesh("Pennant cloth", [fp+Vector((0, 0, 5.5)), fp+Vector((0, 0, 4.8)), fp+Vector((s*1.3, 0, 5.15))], [(0, 1, 2)], GOLD if s < 0 else OAKC)
        pen.modifiers.new("Pennant thickness", "SOLIDIFY").thickness = .02
    string_lights(Vector((hc.x-3.4, hc.y-hr-1.6, hc.z+4.6)), Vector((bc.x+1.0, bc.y+2.6, bc.z+3.6)), .8, 6, 13)
    string_lights(Vector((hc.x+3.4, hc.y-hr-1.6, hc.z+4.6)), Vector((bc.x+2.6, bc.y+1.0, bc.z+3.6)), .8, 6, 14)
    # Yarrow (1.6 -> 3.7 m door): a living tree house beside the herb garden.
    yc = P(g.x+14.0, g.y+8.0)
    art.lathe("Yarrow tree trunk bark", [(yc.z-.2, 2.4, 2.4, yc.x, yc.y), (yc.z+.6, 1.9, 1.9, yc.x, yc.y), (yc.z+4.0, 1.7, 1.7, yc.x, yc.y), (yc.z+7.5, 1.3, 1.3, yc.x, yc.y), (yc.z+9.5, .9, .9, yc.x, yc.y)], TRUNK, 24, 2)
    for k in range(6):
        a = k*1.05
        art.oval("Yarrow crown moss", (yc.x+2.2*cos(a)*(k > 0), yc.y+2.0*sin(a)*(k > 0), yc.z+10.5+(.8 if k == 0 else 0)), (3.0 if k == 0 else 2.3, 2.8 if k == 0 else 2.0, 2.0 if k == 0 else 1.6), (OAKC, SAGE, OAKC, LMOSS, OAKC, SAGE)[k], detail=14)
    yd = (Vector((g.x+8, g.y+2, 0))-Vector((yc.x, yc.y, 0))).normalized()
    arch_door(Vector((yc.x, yc.y, yc.z))+yd*1.75, yd, 1.5, door_h(1.6), SAGE, LWOOD, tag="Yarrow")
    yr = Vector((-yd.y, yd.x, 0))
    window(Vector((yc.x, yc.y, yc.z+5.6))+(yd*cos(.5)+yr*sin(.5)).normalized()*1.62, (yd*cos(.5)+yr*sin(.5)), .45)
    window(Vector((yc.x, yc.y, yc.z+7.4))+(yd*cos(-.6)+yr*sin(-.6)).normalized()*1.4, (yd*cos(-.6)+yr*sin(-.6)), .38)
    # Herb garden: raised beds, herbs, a little well.
    hb = Boxes()
    for k in range(6):
        cx_, cy_ = g.x+9.0+(k % 2)*2.6, g.y-1.0+(k//2)*2.4
        hb.add((cx_, cy_, th(cx_, cy_)+.2), (2.0, 1.4, .4), GWOOD)
        for i in range(4):
            inst("Herb", cx_-.7+i*.47, cy_+.25*((i % 2)*2-1), 1.0, z=th(cx_, cy_)+.4)
    hb.build("Herb bed plank")
    wl = P(g.x+15.0, g.y+1.0)
    art.lathe("Well stone", [(wl.z-.1, .8, .8, wl.x, wl.y), (wl.z+.8, .75, .75, wl.x, wl.y), (wl.z+.85, .85, .85, wl.x, wl.y)], PSTONE, 16, 1)
    for s in (-1, 1):
        post("Well post timber", (wl.x+s*.7, wl.y, wl.z+.8), (wl.x+s*.7, wl.y, wl.z+2.2), .05, GWOOD)
    gr = art.block("Well roof shingle plank", (wl.x, wl.y, wl.z+2.3), (1.9, 1.3, .08), ROOF, .02)
    mw.mark("Mark_HerbGarden", P(g.x+10.0, g.y-2.6))
    # Benches, lamps, pots around the square.
    bb = Boxes()
    for k, a in enumerate((.6, 2.2, 3.7, 5.2)):
        p = Vector((g.x+7.2*cos(a), g.y+7.2*sin(a), 0)); p.z = th(p.x, p.y)
        bb.add((p.x, p.y, p.z+.45), (1.6, .45, .08), LWOOD, a+pi/2)
        for s in (-1, 1):
            q = p+Vector((cos(a+pi/2), sin(a+pi/2), 0))*s*.65
            bb.add((q.x, q.y, p.z+.22), (.08, .4, .44), GWOOD, a+pi/2)
    bb.build("Square bench plank")
    for k, a in enumerate((0.0, 1.57, 3.14, 4.71)):
        inst("LampPost", g.x+8.6*cos(a+.3), g.y+8.6*sin(a+.3), 1.0, rot=a+pi)
    for a in (1.0, 2.6, 4.0, 5.6):
        inst("FlowerPot", g.x+5.6*cos(a), g.y+5.6*sin(a), 1.2)
    mw.mark("Mark_Green_Centre", P(g.x, g.y))

# ------------------------------------------------------------------ Reed Docks
def coast_y(x):
    return min(shore_town(x), MAIN[1]+MAIN[3]*math.sqrt(max(0.0, 1-((x-MAIN[0])/MAIN[2])**2)))

def inward(x):
    y = coast_y(x)
    g = Vector(((x-MAIN[0])/MAIN[2]**2, (y-MAIN[1])/MAIN[3]**2))
    return -g.normalized()

def reed_docks():
    """Jetties, Barnaby's boat shed with a hull on the slip, Thistle's fishing hut, the post-boat landing, Kip's perch."""
    jet = []
    for k, x in enumerate((29.0, 34.0, 39.0)):
        y = coast_y(x)
        n = inward(x)
        a = Vector((x, y))-n*1.5
        b = Vector((x, y))+n*(10.0 if k != 1 else 12.0)
        plank_walk([(a.x, a.y, .32), (b.x, b.y, .32)], 1.7, .32, 100+k)
        jet.append((a, b, n))
        for i in range(2):
            mp = b-n*(2+i*3)+Vector((-n.y, n.x))*1.0
            post("Mooring post timber", (mp.x, mp.y, -1.0), (mp.x, mp.y, .8), .1, GWOOD, 8)
    # Barnaby (1.1 -> 2.6 m door): boat shed over the water between jetty 1 and 2, open end to the pond.
    a, b, n = jet[0]
    sc = Vector((31.6, coast_y(31.6)))+n*3.2
    yaw = atan2(n.y, n.x)
    R = Matrix.Rotation(yaw, 3, "Z")
    bx = Boxes()
    for i in range(9):
        for s in (-1, 1):
            p = Vector((sc.x, sc.y, 0))+R @ Vector((-3.5+i*.875, s*2.4, 0))
            post("Shed pile timber", (p.x, p.y, -1.0), (p.x, p.y, .4), .1, GWOOD, 6)
    for i in range(16):
        p = Vector((sc.x, sc.y, 0))+R @ Vector((-3.6+i*.48, 0, 0))
        bx.add((p.x, p.y, .4), (.44, 5.0, .08), LWOOD, yaw+pi/2+pi/2)
    for s in (-1, 1):
        p = Vector((sc.x, sc.y, 0))+R @ Vector((0, s*2.45, 0))
        bx.add((p.x, p.y, 2.0), (7.2, .14, 3.2), GWOOD, yaw)
    pb = Vector((sc.x, sc.y, 0))+R @ Vector((-3.6, 0, 0))
    bx.add((pb.x, pb.y, 2.0), (.14, 5.0, 3.2), GWOOD, yaw)
    bx.build("Boat shed wall plank")
    gable_roof(Vector((sc.x, sc.y, 0)), yaw, 7.4, 5.0, 3.55, 1.8, ROOF)
    dp = Vector((sc.x, sc.y, 0))+R @ Vector((-3.65, 1.0, 0))
    arch_door(Vector((dp.x, dp.y, .44)), -Vector((n.x, n.y, 0)), 1.2, door_h(1.1), BARK, LWOOD, tag="Barnaby")
    keel = [Vector((sc.x, sc.y, 0))+R @ Vector((x, 0, 0))+Vector((0, 0, .7+.12*(x/2.6)**2)) for x in (-2.6, -1.3, 0, 1.3, 2.6)]
    art.stroke("Hull keel timber", keel, .1, LWOOD, 6, 2)
    for i in range(7):
        x = -2.4+i*.8
        w = 1.1*max(0, 1-(x/2.8)**2)**.5+.1
        rib = [Vector((sc.x, sc.y, 0))+R @ Vector((x, w*sin(t*pi/8-pi/2), 0))+Vector((0, 0, .75+w*(1-cos(t*pi/8-pi/2))*.9)) for t in range(9)]
        art.stroke("Hull rib timber", rib, .045, LWOOD, 5, 1)
    mw.mark("Mark_BoatShed", Vector((sc.x, sc.y, .44)))
    # Thistle (0.75 -> 1.75 m door): round fishing hut with a rain-hat roof at the end of jetty 3.
    a, b, n = jet[2]
    hc = Vector((b.x, b.y, .32))+Vector((n.x, n.y, 0))*1.4
    art.lathe("Fish hut deck plank", [(.12, 2.0, 2.0, hc.x, hc.y), (.36, 2.0, 2.0, hc.x, hc.y)], LWOOD, 16, 1)
    for k in range(6):
        a2 = k*pi/3
        post("Hut pile timber", (hc.x+1.7*cos(a2), hc.y+1.7*sin(a2), -1.0), (hc.x+1.7*cos(a2), hc.y+1.7*sin(a2), .2), .1, GWOOD)
    art.lathe("Fish hut wall plank", [(.36, 1.4, 1.4, hc.x, hc.y), (2.2, 1.35, 1.35, hc.x, hc.y)], GWOOD, 16, 1)
    cone_roof(hc, 1.9, 2.15, 1.5, GOLD, 16, True, None)
    td = -Vector((n.x, n.y, 0))
    arch_door(hc+td*1.38, td, .9, door_h(.75), BARK, LWOOD, tag="Thistle")
    rp = hc+Vector((n.x, n.y, 0))*1.6+Vector((0, 0, .4))
    art.stroke("Fishing rod timber", [rp, rp+Vector((n.x, n.y, 0))*1.4+Vector((0, 0, 1.5)), rp+Vector((n.x, n.y, 0))*2.4+Vector((0, 0, 1.9))], [.03, .02, .012], LWOOD, 5, 2)
    tip = rp+Vector((n.x, n.y, 0))*2.4+Vector((0, 0, 1.9))
    art.stroke("Fishing line rope", [tip, tip+Vector((n.x, n.y, 0))*.6-Vector((0, 0, 1.0)), tip+Vector((n.x, n.y, 0))*.8+Vector((0, 0, WATER-tip.z))], .006, CREAM, 4, 2)
    art.lathe("Bait bucket brass", [(.36, .16, .16, hc.x+.9, hc.y-1.2), (.68, .2, .2, hc.x+.9, hc.y-1.2)], SLATE, 12, 1)
    # Post-boat landing on jetty 2: red post box, sign, mooring (Tansy's boat is placed here by world.ts).
    a, b, n = jet[1]
    lp = Vector((b.x, b.y, .32))-Vector((n.x, n.y, 0))*1.0+Vector((-n.y, n.x, 0))*.6
    post("Post box pole timber", lp, lp+Vector((0, 0, 1.1)), .05, GWOOD)
    pbx = art.block("Post box plank", lp+Vector((0, 0, 1.35)), (.5, .4, .55), POSTRED, .04)
    pbx.rotation_euler.z = atan2(n.y, n.x)
    art.block("Post box slot iron", lp+Vector((0, 0, 1.45))-Vector((n.x, n.y, 0))*.21, (.3, .03, .05), BLACK, .005)
    sp = Vector((a.x, a.y, 0))+Vector((n.x, n.y, 0))*1.8-Vector((-n.y, n.x, 0))*1.2
    sp.z = max(th(sp.x, sp.y), .3)
    post("Landing sign post timber", sp, sp+Vector((0, 0, 2.2)), .06, GWOOD)
    sg = art.block("Landing sign board plank", sp+Vector((0, 0, 1.9)), (1.2, .07, .5), CREAM, .02)
    sg.rotation_euler.z = atan2(n.y, n.x)+pi/2
    env = art.block("Landing sign envelope paper", sp+Vector((0, 0, 1.9))-Vector((-n.y, n.x, 0))*0+Vector((n.x, n.y, 0))*0, (.5, .09, .3), POSTRED, .01)
    env.rotation_euler.z = atan2(n.y, n.x)+pi/2
    mw.mark("Mark_PostLanding", Vector((b.x, b.y, .32))-Vector((n.x, n.y, 0))*2.0)
    boat = Vector((b.x, b.y, 0))+Vector((-n.y, n.x, 0))*1.9-Vector((n.x, n.y, 0))*1.5
    mw.mark("Mark_PostBoat", Vector((boat.x, boat.y, atan2(n.y, n.x))))
    # Kip's post perch (0.55, flies): tall pole with a pigeon-hole sorting box, perch bar and a 1.3 m hatch.
    kp = Vector((27.2, coast_y(27.2)+2.2, 0)); kp.z = th(kp.x, kp.y)
    post("Perch pole timber", kp-Vector((0, 0, .2)), kp+Vector((0, 0, 5.2)), .12, GWOOD, 8)
    bx2 = Boxes()
    bx2.add((kp.x, kp.y, kp.z+5.9), (1.6, 1.0, 1.5), LWOOD)
    for i in range(3):
        for j in range(2):
            bx2.add((kp.x-.5+i*.5, kp.y-.5, kp.z+5.55+j*.55), (.38, .05, .4), BLACK)
    bx2.build("Perch box plank")
    gable_roof(Vector((kp.x, kp.y, 0)), 0.0, 1.6, 1.0, kp.z+6.65, .55, KTEAL, .2)
    art.stroke("Perch bar timber", [kp+Vector((-1.2, -.7, 5.15)), kp+Vector((1.2, -.7, 5.15))], .04, LWOOD, 5, 1)
    for s in (-1, 1):
        art.stroke("Perch bracket timber", [kp+Vector((s*.9, -.5, 5.15)), kp+Vector((s*.5, 0, 4.7))], .03, LWOOD, 5, 1)
    hatch = art.block("Perch hatch plank", kp+Vector((.0, .52, 5.9)), (.7, .05, door_h(.55)*.6), KTEAL, .02)
    for k in range(3):
        ball("Mail pouch cloth", kp+Vector((-.5+k*.5, -.62, 5.0)), (.16, .1, .2), [KTEAL, CREAM, POSTRED][k], 8)
    art.stroke("Perch ladder timber", [kp+Vector((.25, -.15, 0)), kp+Vector((.25, -.15, 5.0))], .03, LWOOD, 4, 1)
    mw.mark("Mark_KipPerch", kp+Vector((0, -.7, 5.15)))
    # Crates, barrels, rope coils, lantern posts, reeds.
    for k, (x, y) in enumerate([(30.0, -.8), (30.6, -.4), (35.6, -3.2), (37.2, -5.6), (26.5, .2)]):
        inst("Crate", x, y, 1.0)
    for k, (x, y) in enumerate([(33.0, -2.0), (36.4, -4.4), (28.4, -.3)]):
        mw.anchor("Anchor_Barrel_Dock%d" % k, P(x, y), 1.0)
    for k, x in enumerate((29.0, 34.0, 39.0)):
        n = inward(x)
        p = Vector((x, coast_y(x)))-n*2.2+Vector((-n.y, n.x))*1.4
        lantern_post((p.x, p.y), (n.x, n.y, 0), "Dock%d" % k)
    # Heron's boardwalk starts here (built in OldPond).

# ------------------------------------------------------------------ Lily Market
PADS = [(-30.0, -5.0, 3.2, "Odo"), (-38.5, -3.8, 3.0, "Posy"), (-42.5, -9.5, 3.1, "Spice"), (-36.0, -11.5, 4.6, "TeaHouse"),
        (-32.5, -16.8, 3.0, "Fish"), (-27.8, -11.5, 3.0, "Produce")]

def lily_pad(cx, cy, r, notch, seed):
    random.seed(seed)
    z = WATER+.06
    seg = 36
    gap = .32
    verts = [(cx, cy, z+.02)]
    for k in range(seg+1):
        a = notch+gap/2+(2*pi-gap)*k/seg
        rr = r*(1+.025*sin(a*5+seed))
        verts.append((cx+rr*.94*cos(a), cy+rr*.94*sin(a), z))
    for k in range(seg+1):
        a = notch+gap/2+(2*pi-gap)*k/seg
        rr = r*(1+.025*sin(a*5+seed))
        verts.append((cx+rr*cos(a), cy+rr*sin(a), z+.16))
    faces = [(0, k+1, k+2) for k in range(seg)]
    faces += [(k+1, k+seg+2, k+seg+3, k+2) for k in range(seg)]
    pad = art.mesh("Giant lily pad moss", verts, faces, LILY)
    pad.modifiers.new("Pad thickness", "SOLIDIFY").thickness = .12
    for k in range(7):
        a = notch+.3+k*(2*pi-.6)/6
        art.stroke("Lily pad vein reed", [(cx, cy, z+.05), (cx+r*.85*cos(a), cy+r*.85*sin(a), z+.06)], .03, REED, 4, 1)
    return z+.08

def tea_house(cx, cy, z):
    """Lottie (0.8 -> 1.9 m door): a giant teapot pavilion with a stage under string lights."""
    c = Vector((cx, cy, z))
    body = [(z, 2.2, 2.2), (z+.6, 3.0, 3.0), (z+1.8, 3.25, 3.25), (z+3.0, 2.8, 2.8), (z+3.6, 2.0, 2.0), (z+3.75, 1.8, 1.8)]
    art.lathe("Teahouse body glaze", [(zz, a, b, cx, cy) for zz, a, b in body], CREAM, 36, 2)
    art.lathe("Teahouse band glaze", [(z+1.35, 3.27, 3.27, cx, cy), (z+1.75, 3.29, 3.29, cx, cy)], LILY, 36, 1)
    art.lathe("Teahouse band glaze", [(z+1.85, 3.29, 3.29, cx, cy), (z+2.05, 3.27, 3.27, cx, cy)], LPINK, 36, 1)
    art.lathe("Teahouse lid glaze", [(z+3.7, 2.0, 2.0, cx, cy), (z+3.85, 2.1, 2.1, cx, cy), (z+4.5, 1.5, 1.5, cx, cy), (z+4.9, .5, .5, cx, cy), (z+5.0, .1, .1, cx, cy)], LPINK, 32, 2)
    ball("Teahouse lid knob glaze", (cx, cy, z+5.2), (.35, .35, .3), LILY, 12)
    d = Vector((.55, .83, 0)).normalized()                           # door toward the market bridges (NE)
    r = Vector((-d.y, d.x, 0))
    sp = c+(-d*cos(.4)+r*sin(.4))*0
    spout_dir = (r*-1)
    art.stroke("Teahouse nozzle glaze", [c+spout_dir*2.6+Vector((0, 0, 1.2)), c+spout_dir*3.8+Vector((0, 0, 2.0)), c+spout_dir*4.5+Vector((0, 0, 3.4))], [.6, .38, .26], CREAM, 14, 2)
    art.stroke("Teahouse loop glaze", [c+r*2.7+Vector((0, 0, 3.1)), c+r*3.9+Vector((0, 0, 2.9)), c+r*4.1+Vector((0, 0, 1.8)), c+r*3.5+Vector((0, 0, .9)), c+r*2.9+Vector((0, 0, .8))], .28, CREAM, 12, 3)
    dh = door_h(.8)
    round_door(c+d*3.02+Vector((0, 0, dh/2+.02)), d, 1.3, dh, LILY, LPINK, tilt=0.0, tag="Lottie")
    for k, a in enumerate((.8, -.8, 2.1, -2.1)):
        wd = (d*cos(a)+r*sin(a)).normalized()
        window(c+wd*3.18+Vector((0, 0, 1.9)), wd, .38, LPINK)
    stg = c+d*3.4+r*2.4
    art.lathe("Tea stage deck plank", [(z, 1.4, 1.4, stg.x, stg.y), (z+.35, 1.4, 1.4, stg.x, stg.y)], LWOOD, 16, 1)
    mw.mark("Mark_TeaStage", stg+Vector((0, 0, .35)))
    for s in (-1, 1):
        p = stg+r*s*1.1
        post("Stage post timber", p, p+Vector((0, 0, 2.6)), .05, LPINK)
    string_lights(stg+r*-1.1+Vector((0, 0, 2.6)), stg+r*1.1+Vector((0, 0, 2.6)), .3, 4, 41)
    tb = Boxes()
    for k, a in enumerate((0.0, 1.9, 3.6)):
        tp = c+(d*cos(a+.6)+r*sin(a+.6)).normalized()*3.9
        art.lathe("Tea table plank", [(z, .1, .1, tp.x, tp.y), (z+.7, .08, .08, tp.x, tp.y), (z+.72, .45, .45, tp.x, tp.y), (z+.78, .45, .45, tp.x, tp.y)], LWOOD, 12, 1)
        mw.anchor("Anchor_Teapot_Tea%d" % k, tp+Vector((0, 0, .78)), .5)

def lily_market():
    zs = {}
    for k, (x, y, r, tag) in enumerate(PADS):
        zs[tag] = lily_pad(x, y, r, k*1.7+.5, 200+k)
    for k in range(10):
        a = k*.63
        x, y = -34+10.5*cos(a), -9.5+8.5*sin(a)*.9
        if any(hypot(x-px, y-py) < pr+1.6 for px, py, pr, _ in PADS): continue
        lily_pad(x, y, random.uniform(1.0, 1.6), a*3, 300+k)
        if k % 3 == 0:
            ball("Lily flower glaze", (x+.3, y, WATER+.3), (.35, .35, .25), LPINK, 10)
    T = {t: (x, y, r) for x, y, r, t in PADS}
    stall(Vector((T["Odo"][0], T["Odo"][1], zs["Odo"])), math.radians(200), 2.4, 1.6, PLUM, CREAM, [BRASS, KTEAL, LPINK, GOLD], 1, "Odo")
    stall(Vector((T["Posy"][0], T["Posy"][1], zs["Posy"])), math.radians(170), 2.2, 1.5, LAVENDER, CREAM, [LPINK, LAVENDER, GOLD, CREAM], 2, "Posy")
    for k in range(6):
        a = k*1.05
        inst("FlowerPot", T["Posy"][0]+2.1*cos(a), T["Posy"][1]+2.1*sin(a), 1.1, z=zs["Posy"])
    stall(Vector((T["Spice"][0], T["Spice"][1], zs["Spice"])), math.radians(110), 2.2, 1.5, GOLD, BRICK, [BRASS, EMBER, RED, TERRA], 3, "Spice")
    stall(Vector((T["Fish"][0], T["Fish"][1], zs["Fish"])), math.radians(20), 2.2, 1.5, SLATE, CREAM, [SLATE, GLASS, CREAM], 4, "Fish")
    stall(Vector((T["Produce"][0], T["Produce"][1], zs["Produce"])), math.radians(300), 2.4, 1.6, RED, CREAM, [RED, LIME, GOLD, TERRA, LMOSS], 5, "Produce")
    tea_house(T["TeaHouse"][0], T["TeaHouse"][1], zs["TeaHouse"])
    # Plank bridges between the pads and to the shore landing.
    def edge(a, b):
        A, B = Vector(T[a][:2]), Vector(T[b][:2])
        d = (B-A).normalized()
        return A+d*(T[a][2]-.4), B-d*(T[b][2]-.4)
    links = [("Odo", "Posy"), ("Posy", "Spice"), ("Spice", "TeaHouse"), ("TeaHouse", "Fish"), ("Fish", "Produce"), ("Produce", "Odo"), ("TeaHouse", "Odo")]
    for k, (a, b) in enumerate(links):
        p, q = edge(a, b)
        arch_bridge((p.x, p.y, WATER+.22), (q.x, q.y, WATER+.22), 1.3, .55, 400+k)
    land = Vector((-27.0, 1.6))
    A = Vector(T["Odo"][:2]); d = (land-A).normalized()
    p = A+d*(T["Odo"][2]-.4)
    plank_walk([(p.x, p.y, WATER+.25), (land.x+d.x*.5, land.y+d.y*.5, .25)], 1.5, 0, 420)
    p = Vector(T["Posy"][:2])+(Vector((-37.0, 1.6))-Vector(T["Posy"][:2])).normalized()*2.6
    plank_walk([(p.x, p.y, WATER+.25), (-37.2, 2.4, .3)], 1.3, 0, 421)
    # Paper lantern strings between stall pads.
    for k, (a, b) in enumerate([("Odo", "Posy"), ("Spice", "TeaHouse"), ("Produce", "Fish"), ("Odo", "Produce")]):
        A = Vector((T[a][0], T[a][1], zs[a]+3.0)); B = Vector((T[b][0], T[b][1], zs[b]+3.0))
        for s in (A, B):
            post("Lantern string pole timber", s-Vector((0, 0, 3.0)), s+Vector((0, 0, .1)), .05, GWOOD)
        string_lights(A, B, .7, 6, 430+k)
    lantern_post((-26.0, 3.0), (-.8, -.6, 0), "MarketLanding")
    mw.mark("Mark_Market_Landing", P(-27.0, 1.6))

# ------------------------------------------------------------------ Root Tunnels
def ridge_wall_point(v, z_rel):
    """Point on the bank face at along-crest v and height fraction z_rel (matches the TownTerrain wall)."""
    foot = RIDGE_C+RIDGE_T*v+RIDGE_N*2.7
    base = th(foot.x+RIDGE_N.x*.6, foot.y+RIDGE_N.y*.6)-.25
    along = 1-smooth(7.0, 11.0, abs(v))
    top = base+.25+RIDGE_H*along*.98
    p = foot-RIDGE_N*(1.3*z_rel)
    return Vector((p.x, p.y, base+(top-base)*z_rel)), base, top

def root_tunnels():
    """Round doors in the bank (Juniper 0.7, Wick 0.65, small-folk homes), the lantern-lit tunnel mouth, rails, cart."""
    n3 = Vector((RIDGE_N.x, RIDGE_N.y, 0))
    lean = math.atan2(1.3, RIDGE_H)
    homes = [(-7.6, .6, "BankHome1", BRICK), (-5.2, .7, "Juniper", TERRA), (-2.4, .65, "Wick", CANDLE), (3.4, .45, "BankHome2", KTEAL),
             (6.0, .6, "BankHome3", ROSE)]
    for v, units, tag, col in homes:
        h = door_h(units)
        w = h*.8
        p, base, top = ridge_wall_point(v, 0)
        zrel = (h/2+.1)/(top-base)
        c, _, _ = ridge_wall_point(v, zrel)
        c = c+n3*.18
        round_door(c, n3, w, h, col, LWOOD, tilt=lean, tag=tag)
        art.stroke("Door stone ring stone", ring_pts(c+n3*.02, Vector((-n3.y, n3.x, 0)), (Vector((0, 0, 1))*cos(lean)-n3*sin(lean)), w/2+.28, h/2+.28, 20), .14, PSTONE, 6, 1)
        st = Vector((p.x, p.y, 0))+n3*.7; st.z = th(st.x, st.y)
        mw.plank("Door step stone", st+Vector((0, 0, .05)), (w+.2, .5, .12), PSTONE, int(v*10)+500, .02, .01)
        wv, _, _ = ridge_wall_point(v+1.1, (h*.7)/(top-base))
        window(wv+n3*.12, n3, .26, tilt=lean)
        lantern_post((st+Vector((-n3.y, n3.x, 0))*-1.0+n3*.4).to_2d(), -n3, "Bank_"+tag, 1.8)
    # Wick's candle shop: bay window of candles, hanging candle sign, wax-cream trim.
    v = -2.4
    bay, base, top = ridge_wall_point(v+1.6, .32)
    bay = bay+n3*.35
    bxx = art.block("Candle bay plank", bay, (1.2, .7, 1.0), LWOOD, .04)
    bxx.rotation_euler.z = atan2(n3.y, n3.x)+pi/2
    pane = art.block("Candle bay window glow pane", bay+n3*.36, (1.0, .02, .7), GLOW, .01)
    pane.rotation_euler.z = atan2(n3.y, n3.x)+pi/2
    for k in range(5):
        cp = bay+n3*.42+Vector((-n3.y, n3.x, 0))*(-.4+k*.2)+Vector((0, 0, -.25+.08*(k % 2)))
        art.lathe("Candle stick wax", [(cp.z, .05, .05, cp.x, cp.y), (cp.z+.25+.05*(k % 3), .05, .05, cp.x, cp.y)], CANDLE, 8, 1)
        ball("Candle flame glow", cp+Vector((0, 0, .32+.05*(k % 3))), (.035, .035, .06), LAMP, 6)
    sp, _, _ = ridge_wall_point(v-1.0, .62)
    art.stroke("Candle sign bracket iron", [sp, sp+n3*.9], .03, IRON, 4, 1)
    art.lathe("Candle sign wax", [(sp.z-.75, .14, .14, sp.x+n3.x*.8, sp.y+n3.y*.8), (sp.z-.15, .14, .14, sp.x+n3.x*.8, sp.y+n3.y*.8)], CANDLE, 12, 1)
    ball("Candle sign flame glow", sp+n3*.8+Vector((0, 0, -.02)), (.08, .08, .13), LAMP, 8)
    # Tunnel mouth (through the ridge to Log Row): dark arch, timber frame, stones, rails, mine cart.
    v = .6
    p, base, top = ridge_wall_point(v, 0)
    mh, mw_ = 3.0, 3.2
    c, _, _ = ridge_wall_point(v, (mh*.5)/(top-base))
    c = c+n3*.12
    dark = art.oval("Tunnel mouth dark", c, (mw_/2, .05, mh/2), BLACK, detail=20)
    facing(dark, (n3*cos(lean)+Vector((0, 0, sin(lean)))))
    r3 = Vector((-n3.y, n3.x, 0))
    up = Vector((0, 0, 1))*cos(lean)-n3*sin(lean)
    arch = [c+n3*.15+r3*(mw_/2+.1)*cos(pi*t/10)+up*(mh/2+.1)*sin(pi*t/10) for t in range(11)]
    arch = [c+n3*.15+r3*(mw_/2+.1)-up*(mh/2)]+arch+[c+n3*.15-r3*(mw_/2+.1)-up*(mh/2)]
    art.stroke("Tunnel frame timber", arch, .16, GWOOD, 8, 2)
    for t in range(9):
        a = pi*t/8
        ball("Tunnel arch stone", c+n3*.2+r3*(mw_/2+.45)*cos(a)+up*(mh/2+.45)*sin(a), (.32, .25, .28), PSTONE, 8)
    for s in (-1, 1):
        lp = c+n3*.4+r3*s*(mw_/2+.5)
        mw.anchor("Anchor_Lantern_Tunnel%d" % (s+1), lp+Vector((0, 0, .3)), .5)
        art.stroke("Tunnel lantern hook iron", [lp+Vector((0, 0, 1.2))-n3*.3, lp+Vector((0, 0, 1.25)), lp+Vector((0, 0, 1.1))], .03, IRON, 4, 1)
    for s in (-1, 1):
        rail = []
        for t in range(9):
            q = Vector((p.x, p.y, 0))+n3*(-.2+t*1.2)+r3*s*.5
            rail.append(Vector((q.x, q.y, th(q.x, q.y)+.06)))
        art.stroke("Mine rail iron", rail, .035, IRON, 4, 1)
    bx = Boxes()
    for t in range(12):
        q = Vector((p.x, p.y, 0))+n3*(t*.85)
        bx.add((q.x, q.y, th(q.x, q.y)+.02), (.25, 1.4, .07), GWOOD, atan2(n3.y, n3.x))
    cp = Vector((p.x, p.y, 0))+n3*5.5; cp.z = th(cp.x, cp.y)
    bx.add((cp.x, cp.y, cp.z+.55), (1.3, .9, .6), IRON, atan2(n3.y, n3.x))
    bx.build("Rail sleeper plank")
    for s in (-1, 1):
        for f in (-1, 1):
            w = Vector((cp.x, cp.y, cp.z))+n3*f*.45+r3*s*.5+Vector((0, 0, .22))
            ww = art.lathe("Cart wheel iron", [(-.04, .2, .2, 0, 0), (.04, .2, .2, 0, 0)], IRON, 10, 1)
            ww.location = w; ww.rotation_euler = (pi/2, 0, atan2(n3.y, n3.x))
    for k in range(5):
        ball("Cart ore stone", cp+Vector((0, 0, .9))+r3*(-.4+.2*k), .18, STONE if k % 2 else BRASS, 8)
    mw.mark("Mark_Tunnel_West", Vector((p.x, p.y, base))+n3*1.5)
    # East mouth on the gentle slope toward Log Row.
    e = RIDGE_C-RIDGE_N*8.5+RIDGE_T*1.5
    ez = th(e.x, e.y)
    ed = -n3
    dark2 = art.oval("Tunnel mouth dark", Vector((e.x, e.y, ez+1.3)), (1.6, .05, 1.5), BLACK, detail=20)
    facing(dark2, ed)
    art.stroke("Tunnel frame timber", [Vector((e.x, e.y, ez))+ed*.15+Vector((-ed.y, ed.x, 0))*1.7*cos(pi*t/10)+Vector((0, 0, 1.3+1.6*sin(pi*t/10)))*(1 if t not in (0, 10) else 0)+Vector((0, 0, 0 if t not in (0, 10) else -.1)) for t in range(11)], .16, GWOOD, 8, 2)
    mw.anchor("Anchor_Lantern_TunnelEast", Vector((e.x, e.y, ez+2.6))+ed*.5, .5)
    mw.mark("Mark_Tunnel_East", Vector((e.x, e.y, ez))+ed*1.5)
    # Dell dressing: mushrooms, a root arch over the path, small herb pots.
    random.seed(52)
    for k in range(10):
        x, y = -44+random.uniform(-4, 4), 22+random.uniform(-6, 6)
        if near_path(x, y) < 1.2: continue
        mw.mushroom(x, y, th(x, y), random.uniform(.8, 1.6), 600+k, RED if k % 2 else TERRA, CREAM)
    for k in range(4):
        x, y = -40.5+random.uniform(-2, 2), 20+k*1.6
        inst("FlowerPot", x+1.6, y, 1.0)
    for k in range(18):                                   # ferns and rocks softening the bank foot
        v = -9.0+k*1.05
        if any(abs(v-hv) < .9 for hv, _, _, _ in homes) or abs(v-.6) < 2.0: continue
        p, _, _ = ridge_wall_point(v, 0)
        q = p+n3*random.uniform(.5, 1.2)
        inst("Fern" if k % 3 else "Rock", q.x, q.y, random.uniform(.9, 1.4))

# ------------------------------------------------------------------ Glass Hollow
def glass_hollow():
    """Vesper's kiln in a hollow stump (opening faces the dell), Nettle's tinker shed with the lantern rack."""
    kc = P(HOLLOW.x-5.2, HOLLOW.y+1.0)
    to_dell = (Vector((HOLLOW.x+5, HOLLOW.y+6, 0))-Vector((kc.x, kc.y, 0))).normalized()
    open_deg = math.degrees(atan2(to_dell.x, -to_dell.y))
    R0, H0 = 3.6, 5.6
    def Pk(u, v, dd):
        a = v*2*pi
        rr = R0*(1.15-.15*u)-(.45 if dd else 0)
        out = Vector((sin(a), -cos(a), 0))
        p = Vector((kc.x, kc.y, kc.z-.2))+out*rr+Vector((0, 0, u*H0))
        if not dd:
            p += out*(.06*abs(sin(a*13))+.06*nz(p, 1.3, 3))
        return p
    def gk(j, i):
        deg = (i+.5)/40*360
        zz = (j+.5)/10*H0
        dd = (deg-open_deg+180) % 360-180
        if abs(dd) < 24 and zz < 3.4-((dd/24)**2)*1.0: return None
        if abs(dd-75) < 9 and 2.4 < zz < 3.4: return None
        if zz > H0-.6 and (i % 7 == 3) and abs(dd) > 30: return None
        return "w"
    mw.shell({"w": "Hollow stump wall bark"}, Pk, 10, 40, True, gk, (BARK, LWOOD, BARK))
    for k in range(14):
        a = k*2*pi/14
        ball("Stump rim moss", (kc.x+R0*1.0*cos(a), kc.y+R0*1.0*sin(a), kc.z+H0-.25), (.7, .6, .3), MOSS if k % 2 else LMOSS, 10)
    mw.mark("Mark_Door_Vesper", Vector((kc.x, kc.y, kc.z))+to_dell*(R0+1.0))
    # Kiln: brick dome with a glowing mouth, chimney through the open top with a glowing cap.
    kk = Vector((kc.x, kc.y, kc.z))-to_dell*.6
    art.lathe("Kiln dome brick", [(kk.z, 1.5, 1.5, kk.x, kk.y), (kk.z+1.0, 1.45, 1.45, kk.x, kk.y), (kk.z+1.8, 1.1, 1.1, kk.x, kk.y), (kk.z+2.3, .45, .45, kk.x, kk.y)], TERRA, 20, 2)
    mouth = art.oval("Kiln mouth glow", kk+to_dell*1.50+Vector((0, 0, .7)), (.55, .05, .45), KILN, detail=16)
    facing(mouth, to_dell)
    art.lathe("Kiln chimney brick", [(kk.z+2.1, .38, .38, kk.x, kk.y), (kk.z+7.6, .3, .3, kk.x, kk.y), (kk.z+7.8, .4, .4, kk.x, kk.y)], BRICK, 12, 1)
    ball("Chimney ember glow", (kk.x, kk.y, kk.z+7.85), (.26, .26, .08), KILN, 8)
    bx = Boxes()
    r = Vector((-to_dell.y, to_dell.x, 0))
    for z in (1.0, 1.7, 2.4):
        sp = Vector((kc.x, kc.y, kc.z))+r*2.3+to_dell*.3
        bx.add((sp.x, sp.y, kc.z+z), (1.5, .4, .05), LWOOD, atan2(r.y, r.x)+pi/2)
    wb = Vector((kc.x, kc.y, kc.z))+to_dell*(R0+.9)-r*1.6
    bx.add((wb.x, wb.y, wb.z+.85), (1.8, .8, .1), LWOOD, atan2(r.y, r.x))
    for s in (-1, 1):
        q = wb+r*s*.75
        bx.add((q.x, q.y, wb.z+.42), (.1, .7, .84), GWOOD, atan2(r.y, r.x))
    bx.build("Glass shelf plank")
    random.seed(61)
    for z in (1.0, 1.7, 2.4):
        for k in range(4):
            gp = Vector((kc.x, kc.y, kc.z))+r*(2.3+(-.5+k*.33)*0)+to_dell*.3+(r.cross(Vector((0, 0, 1))))*(-.55+k*.36)
            ball("Glass bottle seal", gp+Vector((0, 0, z+.18)), (.1, .1, .17), random.choice([GLASS, KTEAL, GOLD, LIME, LPINK]), 8)
    for k in range(3):
        ball("Glass float seal", wb+Vector((0, 0, 1.05))+r*(-.5+k*.5), .14, [GLASS, GOLD, KTEAL][k], 10)
    for k in range(6):                                                 # glass floats hung on a line outside
        p = Vector((kc.x, kc.y, kc.z+3.8))+to_dell*(R0+.4)+r*(-2.0+k*.8)
        art.stroke("Float string rope", [p+Vector((0, 0, .5)), p], .008, CREAM, 4, 1)
        ball("Glass float seal", p-Vector((0, 0, .12)), .16, [GLASS, GOLD, KTEAL, LIME, LPINK, GLASS][k], 10)
    a = Vector((kc.x, kc.y, kc.z+4.3))+to_dell*(R0+.4)-r*2.4
    b = Vector((kc.x, kc.y, kc.z+4.3))+to_dell*(R0+.4)+r*2.4
    art.stroke("Float line rope", [a, (a+b)/2-Vector((0, 0, .3)), b], .012, CREAM, 4, 2)
    # Nettle (1.0 -> 2.3 m door): plank tinker shed with copper pipes, gear sign and the lantern rack.
    sc = P(HOLLOW.x+4.5, HOLLOW.y-1.8)
    face = (Vector((HOLLOW.x, HOLLOW.y+4, 0))-Vector((sc.x, sc.y, 0))).normalized()
    yaw = atan2(face.y, face.x)-pi/2
    R = Matrix.Rotation(yaw, 3, "Z")
    bx = Boxes()
    W, D, Hs = 4.6, 3.4, 3.0
    for s in (-1, 1):
        p = Vector((sc.x, sc.y, 0))+R @ Vector((s*W/2, 0, 0))
        bx.add((p.x, p.y, sc.z+Hs/2), (.14, D, Hs), GWOOD, yaw)
    p = Vector((sc.x, sc.y, 0))+R @ Vector((0, D/2, 0))
    bx.add((p.x, p.y, sc.z+Hs/2+.3), (W, .14, Hs+.6), GWOOD, yaw)
    for i in range(7):
        x = -W/2+.33+i*.66
        if abs(x) < .7: continue
        p = Vector((sc.x, sc.y, 0))+R @ Vector((x, -D/2, 0))
        bx.add((p.x, p.y, sc.z+Hs/2), (.62, .1, Hs), LWOOD if i % 2 else GWOOD, yaw, (0, random.uniform(-.02, .02)))
    roof = Vector((sc.x, sc.y, 0))+R @ Vector((0, 0, 0))
    bx.add((roof.x, roof.y, sc.z+Hs+.35), (W+.8, D+1.0, .12), ROOF, yaw, (-.18, 0))
    bx.build("Tinker shed plank")
    fr = Vector((sc.x, sc.y, sc.z))+R @ Vector((0, -D/2-.05, 0))
    arch_door(fr, face, 1.2, door_h(1.0), COPPER, LWOOD, tag="Nettle")
    for k in range(3):
        pp = Vector((sc.x, sc.y, sc.z))+R @ Vector((W/2+.1, -1.0+k*.9, 0))
        art.stroke("Copper pipe brass", [pp+Vector((0, 0, .3)), pp+Vector((0, 0, 2.2+.3*k)), pp+Vector((0, 0, 2.6+.3*k))+R @ Vector((0, 0, 0))+Vector((0, 0, .0)), pp+R @ Vector((-.6, 0, 0))+Vector((0, 0, Hs+.9+.3*k))], .07, COPPER, 8, 2)
    gc = Vector((sc.x, sc.y, sc.z))+R @ Vector((-1.4, -D/2-.12, 0))+Vector((0, 0, 2.5))
    gear = art.lathe("Gear sign brass", [(-.05, .45, .45, 0, 0), (.05, .45, .45, 0, 0)], COPPER, 16, 1)
    gear.location = gc; gear.rotation_euler = (pi/2, 0, yaw)
    for k in range(8):
        a = k*pi/4
        t = art.block("Gear tooth brass", gc+(R @ Vector((cos(a)*.52, 0, 0)))+Vector((0, 0, sin(a)*.52)), (.16, .1, .16), COPPER, .01)
        t.rotation_euler = (0, -a, yaw)
    for k in range(6):                                                 # lantern workshop: lanterns under the eave
        hp = Vector((sc.x, sc.y, sc.z))+R @ Vector((-W/2+.6+k*.7, -D/2-.55, 0))
        mw.anchor("Anchor_Lantern_Rack%d" % k, hp+Vector((0, 0, Hs-.75)), .38)
    art.stroke("Lantern rack bar iron", [Vector((sc.x, sc.y, sc.z))+R @ Vector((-W/2, -D/2-.55, 0))+Vector((0, 0, Hs-.05)),
               Vector((sc.x, sc.y, sc.z))+R @ Vector((W/2, -D/2-.55, 0))+Vector((0, 0, Hs-.05))], .03, IRON, 4, 1)
    wb2 = Vector((sc.x, sc.y, sc.z))+R @ Vector((1.5, -D/2-1.0, 0))
    bb = Boxes()
    bb.add((wb2.x, wb2.y, wb2.z+.85), (1.6, .7, .1), LWOOD, yaw)
    for s in (-1, 1):
        q = wb2+R @ Vector((s*.7, 0, 0))
        bb.add((q.x, q.y, wb2.z+.42), (.1, .6, .84), GWOOD, yaw)
    bb.build("Workbench plank")
    cog = art.lathe("Big cog brass", [(-.1, 1.0, 1.0, 0, 0), (.1, 1.0, 1.0, 0, 0)], COPPER, 18, 1)
    cog.location = Vector((sc.x, sc.y, sc.z))+R @ Vector((-W/2-.4, -.5, 0))+Vector((0, 0, .95))
    cog.rotation_euler = (pi/2, 0, yaw+pi/2+.2)
    mw.anchor("Anchor_OilCan_Bench", wb2+Vector((0, 0, .9)), 1.0)
    lantern_post((HOLLOW.x+1.0, HOLLOW.y+1.0), (0, -1, 0), "Hollow1")
    lantern_post((HOLLOW.x-1.5, HOLLOW.y+5.5), (1, -.3, 0), "Hollow2")
    mw.mark("Mark_Hollow_Centre", P(HOLLOW.x, HOLLOW.y+1.0))

# ------------------------------------------------------------------ Old Pond
def old_pond():
    """Old Mossback's island home, Professor Heron's stilt weather post + boardwalk, Xyla's dragonfly race course."""
    ic = Vector((ISLAND[0], ISLAND[1]))
    hc = P(ic.x+.5, ic.y+.6)
    # Mossback (1.4 wide): low wide stone-and-moss dome with a wide low arch.
    art.lathe("Mossback dome stone", [(hc.z-.2, 3.2, 3.0, hc.x, hc.y), (hc.z+.8, 3.1, 2.9, hc.x, hc.y), (hc.z+1.9, 2.5, 2.3, hc.x, hc.y), (hc.z+2.8, 1.3, 1.2, hc.x, hc.y), (hc.z+3.1, .2, .2, hc.x, hc.y)], PSTONE, 28, 2)
    random.seed(71)
    for k in range(16):
        a = random.uniform(0, 2*pi); rr = random.uniform(0, 2.4)
        zz = hc.z+3.0-(rr/2.8)**2*2.0
        ball("Dome moss cushion", (hc.x+rr*cos(a), hc.y+rr*sin(a)*.95, zz), (random.uniform(.5, .9), random.uniform(.4, .7), .25), MOSS if k % 3 else GOLD, 10)
    d = (Vector((-14.0, -52.0))-ic).normalized()
    d3 = Vector((d.x, d.y, 0))
    w = 2.4
    dh = 1.95
    arch_door(Vector((hc.x, hc.y, hc.z))+d3*3.05, d3, w, dh, GWOOD, GOLD, tag="Mossback")
    window(Vector((hc.x, hc.y, hc.z+1.7))+(d3*cos(.9)+Vector((-d.y, d.x, 0))*sin(.9)).normalized()*2.55, (d3*cos(.9)+Vector((-d.y, d.x, 0))*sin(.9)), .32)
    jp = Vector((ic.x, ic.y))+d*6.0
    plank_walk([(jp.x-d.x*1.5, jp.y-d.y*1.5, .3), (jp.x+d.x*4.0, jp.y+d.y*4.0, .3)], 1.4, .3, 700)
    lantern_post((jp.x-d.x*1.2+d.y*1.0, jp.y-d.y*1.2-d.x*1.0), d3, "Island", 2.0, GWOOD)
    inst("TreePine", ic.x-3.0, ic.y+2.4, .9, z=th(ic.x-3.0, ic.y+2.4))
    inst("Bush", ic.x+3.2, ic.y+1.8, 1.2)
    inst("Bush", ic.x-1.5, ic.y-3.6, 1.0)
    inst("Shroom", ic.x+2.2, ic.y-2.6, 1.4)
    # Professor Heron (2.2 -> 4.1 m door): stilt weather post with vane, cups, windsock, barometer.
    wp = Vector((14.0, -24.0))
    z0 = 3.4
    for sx in (-1, 1):
        for sy in (-1, 1):
            a = Vector((wp.x+sx*1.9, wp.y+sy*1.9, -1.0)); b = Vector((wp.x+sx*1.5, wp.y+sy*1.5, z0))
            art.stroke("Heron stilt timber", [a, (a+b)/2+Vector((sx*.15, 0, 0)), b], [.14, .12, .11], GWOOD, 8, 2)
    art.lathe("Heron deck plank", [(z0-.2, 3.0, 3.0, wp.x, wp.y), (z0, 3.0, 3.0, wp.x, wp.y)], LWOOD, 8, 1)
    bx = Boxes()
    Wc, Hc = 3.2, 5.8
    for s in (-1, 1):
        bx.add((wp.x+s*Wc/2, wp.y, z0+Hc/2), (.14, Wc, Hc), SLATE)
    bx.add((wp.x, wp.y+Wc/2, z0+Hc/2), (Wc, .14, Hc), SLATE)
    for x in (-1.15, 1.15):
        bx.add((wp.x+x, wp.y-Wc/2, z0+Hc/2), (.9, .14, Hc), SLATE)
    bx.add((wp.x, wp.y-Wc/2, z0+Hc-.25), (1.6, .14, .5), SLATE)
    bx.build("Weather post wall plank")
    gable_roof(Vector((wp.x, wp.y, 0)), pi/2, 3.2, 3.2, z0+Hc, 1.4, MIDNIGHT, .3)
    arch_door(Vector((wp.x, wp.y-Wc/2-.02, z0)), (0, -1, 0), 1.4, round(1.12*2.2*WILLOW, 2), CREAM, GWOOD, tag="ProfessorHeron")
    baro = Vector((wp.x+Wc/2+.1, wp.y-.6, z0+2.6))
    bd = art.oval("Barometer face seal", baro, (.4, .05, .4), CREAM, detail=16)
    facing(bd, (1, 0, 0))
    art.stroke("Barometer rim brass", ring_pts(baro+Vector((.05, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)), .43, .43, 20), .04, BRASS, 5, 1)
    top = Vector((wp.x, wp.y, z0+Hc+1.4))
    post("Vane mast iron", top, top+Vector((0, 0, 1.8)), .04, IRON)
    art.stroke("Vane arrow iron", [top+Vector((-.8, 0, 1.6)), top+Vector((.8, 0, 1.6))], .03, IRON, 4, 1)
    tail = art.block("Vane tail iron", top+Vector((-.75, 0, 1.6)), (.35, .03, .3), IRON, .01)
    for k in range(3):
        a = k*2*pi/3
        art.stroke("Anemometer arm iron", [top+Vector((0, 0, 1.2)), top+Vector((.5*cos(a), .5*sin(a), 1.2))], .02, IRON, 4, 1)
        ball("Anemometer cup brass", top+Vector((.5*cos(a), .5*sin(a), 1.2)), (.1, .1, .08), BRASS, 8)
    sock = art.lathe("Windsock cloth", [(0, .25, .25, 0, 0), (1.4, .1, .1, 0, 0)], RED, 10, 1)
    sock.location = Vector((wp.x+Wc/2+.3, wp.y+1.2, z0+Hc+.3)); sock.rotation_euler = (0, pi/2+.25, .3)
    post("Windsock pole iron", Vector((wp.x+Wc/2+.3, wp.y+1.2, z0)), Vector((wp.x+Wc/2+.3, wp.y+1.2, z0+Hc+.4)), .03, IRON)
    rg = Vector((wp.x-2.0, wp.y-2.0, z0))
    art.lathe("Rain gauge glass seal", [(z0, .1, .1, rg.x, rg.y), (z0+.6, .1, .1, rg.x, rg.y)], GLASS, 10, 1)
    plank_walk([(25.0, -1.4, .35), (22.5, -8.5, .35), (18.0, -16.5, .35), (15.2, -21.0, .35)], 1.4, .35, 701)
    mw.anchor("Anchor_Lantern_Heron", Vector((wp.x-1.0, wp.y-Wc/2-.4, z0+2.2)), .45)
    art.stroke("Heron lantern hook iron", [Vector((wp.x-1.0, wp.y-Wc/2, z0+2.9)), Vector((wp.x-1.0, wp.y-Wc/2-.45, z0+2.75))], .03, IRON, 4, 1)
    # Xyla's race course: numbered hoops on poles around an oval, start gate with a banner.
    for k in range(8):
        a = k*2*pi/8
        x, y = 10+14*cos(a), -47+5*sin(a)
        tang = Vector((-sin(a)*14, cos(a)*5, 0)).normalized()
        c = Vector((x, y, 2.6))
        art.stroke("Race pole timber", [Vector((x, y, -1.0)), Vector((x, y, 1.45))], .07, GWOOD, 6, 1)
        rr = Vector((-tang.y, tang.x, 0))
        art.stroke("Race hoop brass", ring_pts(c, rr, Vector((0, 0, 1)), 1.15, 1.15, 20), .07, LIME if k % 2 else GOLD, 6, 1)
        pen = art.mesh("Race pennant cloth", [c+Vector((0, 0, 1.15)), c+Vector((0, 0, 1.75)), c+Vector((0, 0, 1.45))+tang*.6], [(0, 1, 2)], LIME if k % 2 else RED)
        pen.modifiers.new("Pennant thickness", "SOLIDIFY").thickness = .02
        post("Hoop pennant pole iron", c+Vector((0, 0, 1.15)), c+Vector((0, 0, 1.8)), .02, IRON)
    gx, gy = 10+14*cos(-pi/2-.5), -47+5*sin(-pi/2-.5)
    gl, gr_ = Vector((gx-2.2, gy, 0)), Vector((gx+2.2, gy, 0))
    for p in (gl, gr_):
        art.stroke("Start gate post timber", [Vector((p.x, p.y, -1.0)), Vector((p.x, p.y, 4.2))], .1, GWOOD, 8, 1)
    bn = art.block("Start banner cloth", Vector((gx, gy, 3.7)), (4.2, .05, .7), LIME, .02)
    for k in range(5):
        art.block("Banner check cloth", Vector((gx-1.6+k*.8, gy-.04, 3.7)), (.35, .02, .35), CREAM if k % 2 else IRON, .005)
    mw.mark("Mark_RaceStart", Vector((gx, gy, WATER)))

PIECES = {
    "TownKit": (town_kit, 1024),
    "TownTerrain": (town_terrain, 2048),
    "LogRow": (log_row, 1024),
    "StarLoft": (star_loft, 1024),
    "TownGreen": (town_green, 1024),
    "ReedDocks": (reed_docks, 1024),
    "LilyMarket": (lily_market, 1024),
    "RootTunnels": (root_tunnels, 1024),
    "GlassHollow": (glass_hollow, 1024),
    "OldPond": (old_pond, 1024),
}
KIND_WORD = {"bark": "bark", "stained": "deck", "stone": "stone", "knit": "cloth", "metal": "brass", "wood": "timber",
             "paper": "paper", "moss": "moss", "smooth": "seal", "fur": "glaze"}

def apply_all(objs):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    for o in objs:
        if o.modifiers:
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
            o.modifiers.clear()
            old = o.data
            o.data = me
            if old.users == 0: bpy.data.meshes.remove(old)
    for o in objs:
        o.data.transform(o.matrix_world)
        o.matrix_world = Matrix.Identity(4)
        o.data.update()

def join(objs, name):
    if len(objs) > 1:
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs: o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.join()
    o = objs[0]
    o.name = name
    o.data.name = name
    return o

def smooth_normals(o):
    me = o.data
    n = len(me.vertices)
    arr = [0.0]*(3*n)
    me.vertices.foreach_get("normal", arr)
    conv = [0.0]*(3*n)
    conv[0::3], conv[1::3], conv[2::3] = arr[0::3], arr[2::3], [-v for v in arr[1::3]]
    attr = me.attributes.new("_SMOOTHNORMAL", "FLOAT_VECTOR", "POINT")
    attr.data.foreach_set("vector", conv)

def publish(name, draw, size, do_bake):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    art.PALETTES[name] = HEX
    art.colors = art.palette(name)
    for idx, strength in GLOWS.items():
        mw.glow(idx, strength)
    _INST.clear()
    random.seed(hash(name) % 1000)
    draw()
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    empties = [o for o in bpy.context.scene.objects if o.type == "EMPTY"]
    apply_all(meshes)
    groups = {}
    for o in meshes:
        if o.name.startswith("Town ground"):
            key = "Town ground moss"
        elif name == "TownKit":
            key = o.name.split("__")[0]+"__"+KIND_WORD[surface(o.name)]
        else:
            key = "%s_%s %s" % (name[:1], "J", KIND_WORD[surface(o.name)])
        groups.setdefault(key, []).append(o)
    joined = []
    for key, objs in groups.items():
        o = join(objs, key)
        smooth_normals(o)
        joined.append(o)
    tris = sum(len(p.vertices)-2 for o in joined for p in o.data.polygons)
    OUT.mkdir(parents=True, exist_ok=True)
    label = "town_"+name
    if do_bake and joined:
        bake(label, joined, TEX/label, size)
    select(joined+empties if joined else empties)
    tmp = OUT/(name+".building.glb")
    bpy.ops.export_scene.gltf(filepath=str(tmp), export_format="GLB", use_selection=True, export_attributes=True,
                              export_animations=False, export_extras=True, export_yup=True)
    if do_bake and joined:
        embed_mask(tmp, TEX/label/(label+"_mask.png"))
    if tmp.stat().st_size >= 15_000_000:
        raise ValueError("GLB exceeds budget: "+name)
    tmp.replace(OUT/(name+".glb"))
    insts = sum(1 for e in empties if e.name.startswith("Inst_"))
    print("TOWN PUBLISHED", name, (OUT/(name+".glb")).stat().st_size, "bytes", tris, "tris", len(joined), "meshes",
          insts, "instances", len(empties)-insts, "anchors/marks", "baked" if do_bake else "flat", flush=True)

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    do_bake = "--nobake" not in args
    wanted = {a for a in args if not a.startswith("--")}
    unknown = wanted.difference(PIECES)
    if unknown:
        raise ValueError("Unknown town piece: "+", ".join(sorted(unknown)))
    for name, (draw, size) in PIECES.items():
        if not wanted or name in wanted:
            publish(name, draw, size, do_bake)
