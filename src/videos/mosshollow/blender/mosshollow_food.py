"""MossHollow cozy-sample food props: Butter, Bread, Milk. Original designs, no brands.
Run: blender -b --factory-startup -P mosshollow_food.py [-- Butter Bread Milk]
Exports public/mosshollow/food/<Name>.glb (same bake + mask pipeline as mosshollow_props.py).
"""
import math
import random
import re
import sys
from pathlib import Path
from math import sin, cos, pi
import bpy
import bmesh
from mathutils import Vector, Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mosshollow_chars as art
import mosshollow_bake as bk
from mosshollow_bake import bake, select
from mosshollow_export import embed_mask
from mosshollow_rig import prepare

# --------------------------------------------------------------------------- bake overrides
def lin(h):
    return (*art.srgb(h), 1)

def my_surface(name):
    n = name.lower()
    if n.startswith(("waxed", "paper", "carton", "gable", "ridge")):
        return "paper"
    if n.startswith(("loaf", "slice", "crumb", "score", "crust")):
        return "fur"
    return "smooth"

_orig_paint = bk.paint

def my_paint(material, kind, ramp_id):
    emit, target, ch = _orig_paint(material, kind, ramp_id)
    m = re.search(r"_([0-9A-F]{6})", material.name)
    hx = m.group(1) if m else ""
    tree = material.node_tree
    N, L = tree.nodes, tree.links.new
    def node(t, **kw):
        n = N.new(t)
        for k, v in kw.items():
            setattr(n, k, v)
        return n
    geo = node("ShaderNodeNewGeometry")
    sep = node("ShaderNodeSeparateXYZ")
    L(geo.outputs["Normal"], sep.inputs[0])
    if hx in ("B9753A", "8A5228"):
        # Crust: dark brown on flanks/underside, golden on top, flour dust on the crown.
        rng = node("ShaderNodeMapRange")
        L(sep.outputs["Z"], rng.inputs["Value"])
        rng.inputs["From Min"].default_value = -0.35
        rng.inputs["From Max"].default_value = 0.95
        grad = node("ShaderNodeMixRGB")
        L(rng.outputs[0], grad.inputs[0])
        grad.inputs[1].default_value = (.17, .062, .018, 1)
        grad.inputs[2].default_value = (.72, .36, .10, 1)
        keep = node("ShaderNodeMixRGB")
        keep.inputs[0].default_value = .72
        L(ch["albedo"], keep.inputs[1])
        L(grad.outputs[0], keep.inputs[2])
        noise = node("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 6.5
        noise.inputs["Detail"].default_value = 2
        L(geo.outputs["Position"], noise.inputs["Vector"])
        gt = node("ShaderNodeMapRange")
        gt.interpolation_type = "SMOOTHSTEP"
        L(noise.outputs["Fac"], gt.inputs["Value"])
        gt.inputs["From Min"].default_value = .47
        gt.inputs["From Max"].default_value = .66
        top = node("ShaderNodeMapRange")
        L(sep.outputs["Z"], top.inputs["Value"])
        top.inputs["From Min"].default_value = .55
        top.inputs["From Max"].default_value = .92
        mul = node("ShaderNodeMath", operation="MULTIPLY")
        L(gt.outputs[0], mul.inputs[0])
        L(top.outputs[0], mul.inputs[1])
        scale = node("ShaderNodeMath", operation="MULTIPLY")
        L(mul.outputs[0], scale.inputs[0])
        scale.inputs[1].default_value = .62
        flour = node("ShaderNodeMixRGB")
        L(scale.outputs[0], flour.inputs[0])
        L(keep.outputs[0], flour.inputs[1])
        flour.inputs[2].default_value = (.93, .87, .74, 1)
        ch["albedo"] = flour.outputs[0]
        # bumpy crust
        bump = node("ShaderNodeTexNoise")
        bump.inputs["Scale"].default_value = 46
        bump.inputs["Detail"].default_value = 3
        L(geo.outputs["Position"], bump.inputs["Vector"])
        for i, off in enumerate((.4, .1)):
            k = node("ShaderNodeMath", operation="MULTIPLY_ADD")
            L(bump.outputs["Fac"], k.inputs[0])
            k.inputs[1].default_value = .32
            k.inputs[2].default_value = .5 - .16 + (off - .25) * .2
            L(k.outputs[0], ch["normal"].node.inputs[i])
    elif hx in ("F7E6A8", "FFF4CB"):
        # Butter: constant warm "wear" channel -> warm subsurface-like lift in the lit band.
        cn = ch["mask"].node
        for l in list(cn.inputs[1].links):
            tree.links.remove(l)
        cn.inputs[1].default_value = .8 if hx == "F7E6A8" else .95
    elif hx == "F6EEDD":
        grain = node("ShaderNodeTexNoise")
        grain.inputs["Scale"].default_value = 240
        grain.inputs["Detail"].default_value = 2
        L(geo.outputs["Position"], grain.inputs["Vector"])
        for i in range(2):
            k = node("ShaderNodeMath", operation="MULTIPLY_ADD")
            L(grain.outputs["Fac"], k.inputs[0])
            k.inputs[1].default_value = .18
            k.inputs[2].default_value = .41
            L(k.outputs[0], ch["normal"].node.inputs[i])
    return emit, target, ch

bk.surface = my_surface
bk.paint = my_paint

# --------------------------------------------------------------------------- helpers
def fix(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    return obj

def blk(name, c, size, color, bevel, rot=(0, 0, 0)):
    o = art.block(name, c, size, color, bevel)
    o.rotation_euler = rot
    return o

def xform(objs, M):
    bpy.context.view_layer.update()
    for o in objs:
        o.matrix_world = M @ o.matrix_world

def tri_count():
    return sum(len(p.vertices) - 2 for o in bpy.context.scene.objects if o.type == "MESH" for p in o.data.polygons)

# --------------------------------------------------------------------------- BUTTER
from mathutils import noise as mnoise

def sgn(v):
    return 1.0 if v >= 0 else -1.0

def sheet(name, grid, color, thick=.003):
    """Thin closed sheet (top/bottom/edges) from a grid of Vectors; normals recalculated outward."""
    R, C = len(grid), len(grid[0])
    def nrm(i, j):
        a = grid[min(i + 1, R - 1)][j] - grid[max(i - 1, 0)][j]
        b = grid[i][min(j + 1, C - 1)] - grid[i][max(j - 1, 0)]
        n = a.cross(b)
        return n.normalized() if n.length > 1e-9 else Vector((0, 0, 1))
    verts = [grid[i][j] for i in range(R) for j in range(C)]
    verts += [grid[i][j] - nrm(i, j) * thick for i in range(R) for j in range(C)]
    ix = lambda k, i, j: k * R * C + i * C + j
    faces = []
    for i in range(R - 1):
        for j in range(C - 1):
            faces.append((ix(0, i, j), ix(0, i + 1, j), ix(0, i + 1, j + 1), ix(0, i, j + 1)))
            faces.append((ix(1, i, j + 1), ix(1, i + 1, j + 1), ix(1, i + 1, j), ix(1, i, j)))
    for j in range(C - 1):
        faces.append((ix(0, 0, j), ix(0, 0, j + 1), ix(1, 0, j + 1), ix(1, 0, j)))
        faces.append((ix(0, R - 1, j + 1), ix(0, R - 1, j), ix(1, R - 1, j), ix(1, R - 1, j + 1)))
    for i in range(R - 1):
        faces.append((ix(0, i + 1, 0), ix(0, i, 0), ix(1, i, 0), ix(1, i + 1, 0)))
        faces.append((ix(0, i, C - 1), ix(0, i + 1, C - 1), ix(1, i + 1, C - 1), ix(1, i, C - 1)))
    return fix(art.mesh(name, verts, faces, color))

def paper_tube(name, x0, x1, hw, hh, zc, color, steps=22, off=0.0, flare=True):
    """Crinkled thin wrapper shell around the butter (rounded-rectangle rings with noise folds)."""
    K = 28
    verts, faces = [], []
    for i in range(steps + 1):
        t = i / steps
        x = x0 + (x1 - x0) * t
        for k in range(K):
            th = 2 * pi * k / K
            c, s_ = cos(th), sin(th)
            y = hw * sgn(c) * abs(c) ** .5
            z = hh * sgn(s_) * abs(s_) ** .5
            m = 1.0
            xx = x
            if flare:
                f = max(0.0, (t - .62) / .38)
                m += .09 * f * f * (1 + .7 * sin(5 * th + 1))
                if i == steps:
                    xx += .012 * sin(3 * th + .5)
            d = .0042 * mnoise.noise(Vector((x * 34, th * 3.2, 1.7))) + .0028 * sin(k * 3.1 + i * .9) * (.4 + t)
            r = (1 + (d + off) / max(hw, hh))
            verts.append((xx, y * m * r, zc + z * m * r))
    for i in range(steps):
        for k in range(K):
            a, b = i * K + k, i * K + (k + 1) % K
            faces.append((a, b, b + K, a + K))
    back = len(verts)
    verts.append((x0 - .004, 0, zc))
    for k in range(K):
        faces.append((back, (k + 1) % K, k))
    # orient outward
    f0 = faces[0]
    n = (Vector(verts[f0[1]]) - Vector(verts[f0[0]])).cross(Vector(verts[f0[3]]) - Vector(verts[f0[0]]))
    cen = sum((Vector(verts[v]) for v in f0), Vector()) / 4 - Vector((verts[f0[0]][0], 0, zc))
    cen.x = 0
    if n.dot(cen) < 0:
        faces = [tuple(reversed(f)) for f in faces]
    return art.mesh(name, verts, faces, color)

def butter():
    # Colors: 0 pale butter, 1 pale highlight, 2 waxed paper, 3 crease, 4 teal print, 5 deep butter
    h = .17
    zc = h / 2
    blk("Butter block", (0, 0, zc), (.47, .17, h), 0, .045)
    # shaved scoop where the curl was cut, plus knife marks across the top
    art.oval("Butter shaved scoop", (.145, 0, h - .004), (.06, .06, .012), 1, 0, 24)
    for i, x in enumerate((.075, .105, .135)):
        blk("Butter knife mark", (x, 0, h + .0005), (.007, .13, .004), 5, .002, (0, 0, .05 * (i - 1)))
    # waxed paper: thin crinkled wrapper over the back half, print bands, peeled sheets
    paper_tube("Waxed paper sleeve", -.235, -.015, .094, .094, zc, 2, steps=24)
    paper_tube("Waxed paper print band", -.185, -.15, .094, .094, zc, 4, steps=3, off=.0035, flare=False)
    paper_tube("Waxed paper print band", -.215, -.205, .094, .094, zc, 4, steps=2, off=.0035, flare=False)
    # top sheet folded back and curling up
    L, W, R_, C_ = .17, .17, 12, 9
    grid = []
    for i in range(R_):
        u = L * i / (R_ - 1)
        row = []
        for j in range(C_):
            v = -W / 2 + W * j / (C_ - 1)
            wave = .006 * sin(u * 38 + v * 20) + .004 * sin(v * 60)
            row.append(Vector((-.02 - u * cos(.1), v, h * .5 + .099 + u * sin(.1) + .035 * (u / L) ** 2 + wave)))
        grid.append(row)
    sheet("Waxed paper top fold", grid, 2, .003)
    # side sheets drooping onto the plate
    for s in (-1, 1):
        R2, C2 = 9, 12
        grid = []
        for i in range(R2):
            u = .11 * i / (R2 - 1)
            row = []
            for j in range(C2):
                x = -.19 + .17 * j / (C2 - 1)
                wave = .005 * sin(x * 55 + u * 30)
                row.append(Vector((x, s * (.094 + u * .92), zc + .055 - u * .75 + wave)))
            grid.append(row)
        sheet("Waxed paper side fold", grid, 2, .003)
    # visible rolled curl on the plate
    cx, cy, cz = .335, 0, .066
    turns, steps, w, t = 2.3, 52, .125, .011
    verts, faces = [], []
    ring_n = 8
    def rr(a, b):
        pts = [(-1, -1), (0, -1.15), (1, -1), (1.1, 0), (1, 1), (0, 1.15), (-1, 1), (-1.1, 0)]
        return [(px * a, py * b) for px, py in pts]
    for i in range(steps + 1):
        th = i / steps * turns * 2 * pi
        r = .072 - .052 * (i / steps)
        ux, uz = cos(th), sin(th)
        for ra, wb in rr(t * .5, w * .5):
            rad = r + ra
            verts.append((cx + rad * ux, cy + wb, cz + rad * uz))
    for i in range(steps):
        for j in range(ring_n):
            a, b = i * ring_n + j, i * ring_n + (j + 1) % ring_n
            faces.append((a, b, b + ring_n, a + ring_n))
    faces.append(tuple(reversed(range(ring_n))))
    faces.append(tuple(range(steps * ring_n, (steps + 1) * ring_n)))
    fix(art.mesh("Butter curl", verts, faces, 1))

# --------------------------------------------------------------------------- BREAD
RINGS = [(0.00, .02, .02, 0, 0), (.03, .085, .115, 0, .004), (.09, .14, .19, 0, -.012), (.2, .178, .235, .004, .012),
         (.34, .19, .255, .0, -.014), (.48, .186, .25, .004, .012), (.58, .178, .238, 0, -.008), (.64, .165, .22, 0, 0)]

def bread():
    # Colors: 0 crust, 1 crumb, 2 score, 3 dark crust, 4 crust ear, 5 pore, 6 crumb bit
    X0, ZC = -.45, .215
    loaf = art.lathe("Loaf body", RINGS, 0, 48, 3)
    for v in loaf.data.vertices:
        p = v.co
        d = Vector((p.x, p.y, 0))
        if d.length > 1e-4:
            n = mnoise.noise(Vector((p.x * 4.5, p.y * 4.5, p.z * 3.2)))
            v.co += d.normalized() * (.017 * n)
    loaf.data.update()
    loaf.rotation_euler = (0, pi / 2, 0)
    loaf.location = (X0, 0, ZC)
    bpy.context.view_layer.update()
    wv = [loaf.matrix_world @ v.co for v in loaf.data.vertices]
    upper = [p for p in wv if p.z > ZC]
    def top_at(x, y):
        near = sorted(upper, key=lambda p: (p.x - x) ** 2 + (p.y - y) ** 2)[:6]
        return sum(p.z for p in near) / len(near)
    cut = X0 + .64
    art.oval("Loaf crumb face", (cut + .0015, 0, ZC), (.008, .2, .16), 1, 0, 28)
    rng = random.Random(7)
    for _ in range(11):
        a, r = rng.random() * 2 * pi, math.sqrt(rng.random()) * .8
        art.oval("Crumb pore", (cut + .006, r * .185 * cos(a), ZC + r * .145 * sin(a)),
                 (.002, rng.uniform(.008, .016), rng.uniform(.006, .011)), 5, 0, 10)
    # deep scored slashes: pale cut interior, dark inner line, raised crust ears on both lips.
    # Every piece is a tube whose knots follow the loaf surface, so nothing floats at the ends.
    def along(cx, cy, d, perp, side_off, lift, half=.105, n=8):
        pts = []
        for i in range(n):
            t = -half + 2 * half * i / (n - 1)
            px_, py_ = cx + d.x * t + perp.x * side_off, cy + d.y * t + perp.y * side_off
            pts.append((px_, py_, top_at(px_, py_) + lift))
        return pts
    taper = [.35, .8, 1.0, 1.0, 1.0, 1.0, .8, .35]
    for n_, x in enumerate((-.32, -.15, .02)):
        yaw = .9 + .08 * (n_ - 1)
        d = Vector((cos(yaw), sin(yaw), 0))
        perp = Vector((-sin(yaw), cos(yaw), 0))
        art.stroke("Score cut", along(x, 0, d, perp, 0, -.003), [.0095 * t for t in taper], 2, 8, 2, (1, .8), 2)
        art.stroke("Score cut shadow", along(x, 0, d, perp, -.004, .004, .092), [.0035 * t for t in taper], 3, 6, 2, (1, 1), 1)
        art.stroke("Crust ear", along(x, 0, d, perp, -.019, .002), [.0105 * t for t in taper], 4, 8, 2, (1, .9), 2)
        art.stroke("Crust ear", along(x, 0, d, perp, .023, .006), [.0155 * t for t in taper], 4, 8, 2, (1, .9), 2)
    def slice_(M, crumbs=True):
        objs = []
        t = .036
        cr = art.lathe("Slice crust", [(0, .155, .205, 0, 0), (.008, .172, .22, 0, 0),
                                       (.062, .172, .22, 0, 0), (.07, .155, .205, 0, 0)], 0, 36, 3)
        cr.rotation_euler = (0, pi / 2, 0)
        cr.location = (-t, 0, 0)
        objs.append(cr)
        for sx in (-1, 1):
            objs.append(art.oval("Slice crumb face", (sx * (t - .0005), 0, 0), (.0035, .202, .156), 1, 0, 24))
            if crumbs:
                for _ in range(5):
                    a, r = rng.random() * 2 * pi, math.sqrt(rng.random()) * .8
                    objs.append(art.oval("Crumb pore", (sx * (t + .0006), r * .185 * cos(a), r * .14 * sin(a)),
                                         (.0015, rng.uniform(.008, .014), rng.uniform(.006, .009)), 5, 0, 10))
        xform(objs, M)
    slice_(Matrix.Translation((cut + .075, 0, .19)) @ Matrix.Rotation(-.07, 4, "Y"))
    slice_(Matrix.Translation((cut + .235, .035, .168)) @ Matrix.Rotation(-.55, 4, "Y") @ Matrix.Rotation(.1, 4, "Z"), False)
    for _ in range(16):
        art.oval("Crumb bit", (cut + rng.uniform(.0, .32), rng.uniform(-.3, .3), .006),
                 (rng.uniform(.006, .013), rng.uniform(.005, .011), .005), 6, 0, 8)

# --------------------------------------------------------------------------- MILK
def milk():
    # Colors: 0 carton, 1 teal, 2 sky, 3 hill, 4 hill dark, 5 yellow, 6 pink, 7 patch, 8 cow white, 9 orange, 10 plum
    w = d = .16
    h = .27
    blk("Carton body", (0, 0, h / 2), (w, d, h), 0, .008)
    blk("Carton base band", (0, 0, .012), (w + .003, d + .003, .024), 1, .006)
    blk("Carton top band", (0, 0, h - .012), (w + .003, d + .003, .024), 1, .006)
    # gable roof prism
    rz = .075
    vs = [(-w / 2, -d / 2, h), (w / 2, -d / 2, h), (w / 2, d / 2, h), (-w / 2, d / 2, h),
          (-w / 2, -.014, h + rz), (w / 2, -.014, h + rz), (w / 2, .014, h + rz), (-w / 2, .014, h + rz)]
    fs = [(0, 1, 5, 4), (2, 3, 7, 6), (3, 0, 4, 7), (1, 2, 6, 5), (4, 5, 6, 7), (3, 2, 1, 0)]
    roof = fix(art.mesh("Gable roof", vs, fs, 0))
    mod = roof.modifiers.new("Bevel", "BEVEL")
    mod.width = .006
    mod.segments = 2
    blk("Gable fin", (0, 0, h + rz + .014), (w, .013, .034), 0, .004)
    blk("Gable fin seal", (0, 0, h + rz + .026), (w, .017, .008), 1, .003)
    fy = -d / 2 - .001
    # label panel: sky + meadow + cow
    blk("Label sky", (0, fy, .105), (.132, .004, .125), 2, .004)
    for i, (x, z, sx, sz, col) in enumerate([(-.034, .066, .062, .026, 3), (.03, .06, .062, .022, 4), (0, .052, .05, .014, 3)]):
        o = art.oval("Label hill", (x, fy - .001, z), (sx, .003, sz), col, 0, 20)
    art.oval("Label sun", (.04, fy - .002, .152), (.014, .003, .014), 5, 0, 16)
    for ang in range(8):
        a = ang * pi / 4
        art.oval("Label sun fleck", (.04 + .022 * cos(a), fy - .002, .152 + .022 * sin(a)), (.0035, .002, .0035), 5, 0, 8)
    for x in (-.04, -.01):
        art.oval("Label cloud", (x - .028, fy - .002, .158), (.015, .003, .007), 8, 0, 14)
    art.oval("Label cloud", (-.045, fy - .002, .164), (.011, .003, .008), 8, 0, 14)
    # cow
    cz = .098
    art.oval("Label cow body", (0, fy - .003, cz), (.036, .004, .021), 8, 0, 22)
    art.oval("Label cow head", (-.043, fy - .0035, cz + .014), (.016, .004, .014), 8, 0, 18)
    art.oval("Label cow muzzle", (-.053, fy - .004, cz + .006), (.009, .004, .006), 6, 0, 12)
    art.oval("Label cow spot", (.01, fy - .0045, cz + .008), (.012, .003, .008), 7, 0, 12)
    art.oval("Label cow spot", (-.015, fy - .0045, cz - .008), (.008, .003, .006), 7, 0, 12)
    art.oval("Label cow spot", (-.038, fy - .0045, cz + .022), (.008, .003, .005), 7, 0, 12)
    art.oval("Label cow eye", (-.046, fy - .005, cz + .019), (.0032, .002, .0035), 10, 0, 8)
    art.oval("Label cow ear", (-.027, fy - .004, cz + .027), (.007, .003, .004), 6, .5, 10)
    for s in (-1, 1):
        art.stroke("Label cow horn", [(-.043 + s * .01, fy - .004, cz + .026), (-.043 + s * .013, fy - .004, cz + .036)], [.0028, .0016], 9, 6, 2)
    for x in (-.026, -.012, .016, .03):
        art.stroke("Label cow leg", [(x, fy - .003, cz - .014), (x, fy - .003, cz - .034)], [.0045, .004], 8, 6, 2)
        art.oval("Label cow hoof", (x, fy - .003, cz - .036), (.0045, .003, .003), 10, 0, 8)
    art.stroke("Label cow tail", [(.036, fy - .003, cz + .008), (.048, fy - .003, cz + .002), (.049, fy - .003, cz - .014)], [.0025, .002, .002], 8, 6, 2)
    art.oval("Label cow udder", (.014, fy - .0035, cz - .019), (.008, .003, .005), 6, 0, 10)
    # flowers
    rng = random.Random(3)
    for i in range(9):
        x = -.05 + i * .0125 + rng.uniform(-.003, .003)
        z = rng.uniform(.044, .066)
        art.oval("Label flower dot", (x, fy - .003, z), (.003, .002, .003), 5 if i % 2 else 6, 0, 8)
    # MILK wordmark (the only text)
    bpy.ops.object.text_add(location=(0, 0, 0))
    t = bpy.context.object
    t.name = "Label MILK text"
    t.data.body = "MILK"
    t.data.size = .05
    t.data.extrude = .0016
    t.data.resolution_u = 3
    t.data.align_x = "CENTER"
    t.data.align_y = "CENTER"
    t.data.offset = .0
    bpy.ops.object.convert(target="MESH")
    t = bpy.context.object
    t.data.materials.append(art.colors[1])
    for p in t.data.polygons:
        p.use_smooth = False
    t.rotation_euler = (pi / 2, 0, 0)
    t.location = (0, fy - .0012, .2)
    bpy.context.view_layer.update()
    print("MILK text width", t.dimensions.x, "height", t.dimensions.z)

# --------------------------------------------------------------------------- build / export
def build(name, draw, hues):
    bpy.ops.wm.read_factory_settings(use_empty=False)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    art.PALETTES[name] = hues
    art.colors = art.palette(name)
    draw()
    bpy.context.view_layer.update()
    objects = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    prepare(objects)
    vs = [v.co for o in objects for v in o.data.vertices]
    offset = Vector(((min(v.x for v in vs) + max(v.x for v in vs)) * .5,
                     (min(v.y for v in vs) + max(v.y for v in vs)) * .5, min(v.z for v in vs)))
    for o in objects:
        for v in o.data.vertices:
            v.co -= offset
        o.data.update()
    size = (max(v.x for v in vs) - min(v.x for v in vs), max(v.y for v in vs) - min(v.y for v in vs),
            max(v.z for v in vs) - min(v.z for v in vs))
    tris = tri_count()
    print("FOOD", name, "tris", tris, "size", tuple(round(s, 3) for s in size), flush=True)
    if tris >= 15000:
        raise ValueError("over triangle budget: " + name)
    texdir = art.PROJECT / "public/mosshollow/textures" / name
    bake(name, objects, texdir)
    select(objects)
    out = art.PROJECT / "public/mosshollow/food"
    out.mkdir(exist_ok=True, parents=True)
    tmp = out / (name + ".building.glb")
    bpy.ops.export_scene.gltf(filepath=str(tmp), export_format="GLB", use_selection=True,
                              export_attributes=True, export_animations=False)
    embed_mask(tmp, texdir / (name + "_mask.png"))
    tmp.replace(out / (name + ".glb"))
    print("FOOD PUBLISHED", name, (out / (name + ".glb")).stat().st_size, flush=True)

if __name__ == "__main__":
    wanted = set(sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else set()
    for name, draw, hues in [
        ("Butter", butter, ["F7E6A8", "FFF4CB", "FAF3DF", "D9CBA6", "377D77", "E3BE68"]),
        ("Bread", bread, ["B9753A", "F1DDB0", "EAD3A2", "8A5228", "E3A857", "C9A86F", "D9B77E"]),
        ("Milk", milk, ["F6EEDD", "377D77", "9DC4D6", "7FA35B", "5E8A4F", "E3B04B", "E8A999",
                        "4A3A42", "FFF9EE", "C89148", "302431"]),
    ]:
        if not wanted or name in wanted:
            build(name, draw, hues)
