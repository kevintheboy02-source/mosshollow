"""Umber, the Mosshollow night watch (bat). Unrigged look in the authored approval pose.
Authoring units, Z up, face toward -Y; the look stage scales Umber to 0.60 x Willow."""
import math
import bmesh
import bpy
from mathutils import Vector
import mosshollow_chars as shapes
from mosshollow_chars import eye, lathe, oval, stroke
from mosshollow_town_feet import bat_clutch
from mosshollow_town_feet_v3 import build_feet

SPEC = {
    "slug": "umber", "template": "authored", "tier": "SUPPORT",
    "title": "Umber", "subtitle": "Bat · night watch", "silLabel": "Umber · 26°",
    # 0 dusty mauve-plum fur, 1 warm cream chest/muzzle/inner ears, 2 dusk violet watch sash,
    # 3 brass bell & watch badge, 4 shared ink, 5 deeper mauve-plum folded wing membranes (L ~35%).
    "palette": ["7E6270", "EAD9CC", "6A55A0", "C8A050", "302431", "644C59"],
    "heightRelativeToWillow": 0.60, "willowHeightMetres": 1.865825,
    "spine": [0.36, 0.60, 0.92, 1.18, 1.80], "eyeZ": 1.532, "bodyObject": "Bat coat",
    "heightExcludedChains": ["socket_main"], "footRadius": 0.125, "silhouetteAngle": 26,
    "arm": [(0.18, -0.10, 1.02), (0.27, -0.16, 0.85), (0.31, -0.24, 0.62)],
    "arm_R": [(-0.18, -0.09, 1.03), (-0.34, -0.14, 0.95), (-0.445, -0.25, 1.02)],
    "leg": [(0.165, 0.015, 0.36), (0.165, -0.03, 0.22), (0.165, -0.08, 0.095)],
    "tailTip": (0.0, 0.34, 0.27), "mouth": (0.0, -0.372, 1.345, 0.044),
    "sockets": [{"name": "hand_bell", "bone": "hand_R", "position": (-0.47, -0.285, 1.02)}],
    "extraBones": [
        {"name": "wing_L", "parent": "chest", "head": (0.22, 0.06, 0.96), "tail": (0.46, 0.14, 0.62)},
        {"name": "wing_R", "parent": "chest", "head": (-0.22, 0.06, 0.96), "tail": (-0.46, 0.14, 0.62)},
    ],
}

# z, rx, ry, cy : compact, cosy bat torso — widest at the lower belly, soft taper to neck.
PROFILE = [
    (0.22, 0.135, 0.135, 0.04),
    (0.32, 0.240, 0.220, 0.035),
    (0.48, 0.285, 0.255, 0.025),
    (0.68, 0.282, 0.250, 0.012),
    (0.88, 0.262, 0.232, 0.0),
    (1.06, 0.228, 0.202, -0.010),
    (1.18, 0.185, 0.168, -0.018),
    (1.26, 0.135, 0.130, -0.025),
]

HEAD_CENTER = (0.0, -0.045, 1.495)
HEAD_RADII = (0.348, 0.298, 0.315)

CLOSE_UP = {
    "Head", "Cream muzzle", "Chin", "Pale chest", "Velvet nose", "Eye", "Eye glint", "Brow",
    "Bat coat", "Haunch", "Resting forelimb", "Bell forelimb", "Working paw",
    "Bat ear", "Wing cloak", "Watch sash", "Brass bell dome",
}


def mark(obj, role, face=""):
    obj["weight_chain"] = role
    if face:
        obj["face_role"] = face
    if not role.startswith("foot_") and obj.name.split(".")[0] not in CLOSE_UP and len(obj.data.polygons) > 32:
        reduction = obj.modifiers.new("Support mesh density", "DECIMATE")
        reduction.ratio = 0.25
    return obj


def ring_at(z):
    """Interpolated body section (rx, ry, cy) at height z."""
    z = min(max(z, PROFILE[0][0]), PROFILE[-1][0])
    for a, b in zip(PROFILE, PROFILE[1:]):
        if z <= b[0]:
            t = (z - a[0]) / (b[0] - a[0])
            return tuple(a[i] * (1 - t) + b[i] * t for i in (1, 2, 3))
    return PROFILE[-1][1:]


def on_head(x, z, gap=0.0):
    """Front Y coordinate on the Head ellipsoid at (x, z), pushed forward by gap."""
    cx, cy, cz = HEAD_CENTER
    rx, ry, rz = HEAD_RADII
    u = 1.0 - ((x - cx) / rx) ** 2 - ((z - cz) / rz) ** 2
    return cy - ry * math.sqrt(max(0.0, u)) - gap


def smoothstep(edge0, edge1, x):
    t = min(1.0, max(0.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def bat_ear(sign):
    """Big, broad, leaf-pointed bat ear with plush mauve outer rim and recessed cream inner hollow."""
    knots = [
        (sign * 0.215, -0.010, 1.595),
        (sign * 0.305, -0.008, 1.700),
        (sign * 0.405,  0.004, 1.825),
        (sign * 0.470,  0.015, 1.920),
        (sign * 0.502,  0.020, 1.985),
        (sign * 0.514,  0.022, 2.018),
        (sign * 0.517,  0.022, 2.030),
    ]
    widths = [0.122, 0.168, 0.162, 0.115, 0.062, 0.024, 0.006]
    path = shapes.catmull([Vector(p) for p in knots], 3)
    sides = 18
    verts = []
    faces = []
    n_path = len(path)
    for i, center in enumerate(path):
        seg = min(i // 3, len(knots) - 2)
        u = (i - seg * 3) / 3.0
        w = widths[seg] * (1 - u) + widths[seg + 1] * u
        t = i / max(1, n_path - 1)
        tangent = (path[min(i + 1, n_path - 1)] - path[max(0, i - 1)]).normalized()
        across = Vector((tangent.z, 0.0, -tangent.x)).normalized()
        if across.x * sign < 0:
            across = -across
        fwd = Vector((sign * 0.24, -0.97, 0.0)).normalized()
        fwd = (fwd - tangent * fwd.dot(tangent)).normalized()
        # Generous mauve fur rim framing a cleanly recessed cream inner hollow.
        inset = 0.05 + 0.55 * math.sin(math.pi * t) ** 0.90
        for j in range(sides):
            col = j if j <= sides // 2 else j - sides
            k = abs(col)
            if k <= 3:
                ang = k * inset / 3.0
            else:
                ang = inset + (math.pi - inset) * (k - 3) / (sides // 2 - 3)
            ang = math.copysign(ang, col)
            ca = math.cos(ang)
            sa = math.sin(ang)
            depth = (0.24 * ca if ca > 0 else 0.46 * ca) * w
            if ca > 0:
                depth -= 0.16 * w * (ca ** 1.6) * math.sin(math.pi * t)
            lateral = 1.0 + 0.10 * max(0.0, sa) * math.sin(math.pi * t) * (1.0 - t)
            verts.append(center + across * (w * sa * lateral) + fwd * depth)
    for i in range(n_path - 1):
        for j in range(sides):
            a = i * sides + j
            b = i * sides + (j + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    faces.append(tuple(reversed(range(sides))))
    faces.append(tuple(range(len(verts) - sides, len(verts))))
    obj = mark(shapes.mesh("Bat ear", verts, faces, 0), "head")
    obj.data.materials.append(shapes.colors[1])
    for poly in list(obj.data.polygons)[:-2]:
        col = poly.index % sides
        ring = poly.index // sides
        if (col < 3 or col >= sides - 3) and 1 <= ring <= n_path - 6:
            poly.material_index = 1
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    for f in obj.data.polygons:
        f.use_smooth = True


def fluffy_chest():
    """Plush cream chest with a soft, cloud-like fur ruff nestled under the chin."""
    chest = mark(oval("Pale chest", (0, -0.175, 0.87), (0.220, 0.128, 0.315), 1, detail=14), "torso")
    for v in chest.data.vertices:
        v.co.x *= 1.0 - 0.08 * max(0.0, v.co.z)
        v.co.y *= 1.0 - 0.12 * max(0.0, v.co.z) ** 2
        low = max(0.0, -v.co.z)
        v.co.z -= 0.08 * low * low * (1.0 + math.cos(4.0 * math.pi * v.co.x))
    chest.data.update()

    # Soft, organic plush chest-ruff puffs tucked neatly under the chin (smooth clay volume, clearing the sash!).
    puff_specs = [
        ( 0.00, 1.135, 0.095, 0.056, 0.070,  0.00),
        ( 0.34, 1.148, 0.080, 0.050, 0.062,  0.16),
        (-0.34, 1.148, 0.080, 0.052, 0.064, -0.16),
        ( 0.62, 1.170, 0.066, 0.044, 0.052,  0.28),
        (-0.62, 1.170, 0.066, 0.046, 0.054, -0.28),
        ( 0.16, 1.072, 0.084, 0.048, 0.058,  0.08),
        (-0.18, 1.072, 0.084, 0.050, 0.058, -0.08),
    ]
    for ang, z, sx, sy, sz, tilt in puff_specs:
        rx, ry, cy = ring_at(z)
        pos = Vector(((rx + 0.008) * math.sin(ang), cy - (ry + 0.024) * math.cos(ang), z))
        puff = mark(oval("Chest ruff puff", pos, (sx, sy, sz), 1, tilt, 10), "torso")
        puff.rotation_euler.x = 0.16


# Shared parametric wing-cloak surface so the ribs and watch sash match it identically.
A_FRONT_TOP = 1.04
A_FRONT_BOT = 0.86
A_BACK_TOP = math.pi - 0.03
A_BACK_BOT = math.pi - 0.14  # Graceful V-parting between left & right folded wings at lower back!


def cloak_z_bounds(u):
    # Smooth shoulder arch dipping softly at the front neck edge (u=0) so there's no upright collar bump.
    shoulder_arch = 0.072 * math.exp(-((u - 0.34) / 0.22) ** 2) - 0.032 * math.exp(-(u / 0.14) ** 2)
    z_top = 1.14 + shoulder_arch - 0.045 * u
    # Clean 2-arch, 3-point bat-wing scallop hem (points at u = 0.0, 0.50, 1.00).
    scallop = 0.120 * abs(math.sin(2.0 * math.pi * u))
    z_bot = 0.30 - 0.025 * u + scallop
    return z_top, z_bot


def cloak_point(sign, u, v, extra_gap=0.0):
    """Point on folded bat-wing cloak for u in [0,1] (front edge -> back) and v in [0,1] (shoulder -> hem)."""
    a_front = A_FRONT_TOP + (A_FRONT_BOT - A_FRONT_TOP) * v
    a_back = A_BACK_TOP + (A_BACK_BOT - A_BACK_TOP) * v
    ang = sign * (a_front + (a_back - a_front) * u)
    z_top, z_bot = cloak_z_bounds(u)
    z = z_top + (z_bot - z_top) * v
    rx, ry, cy = ring_at(z)
    side_flare = 0.030 + 0.140 * (v ** 1.18) + 0.062 * math.sin(math.pi * u) * (v ** 0.9)
    pleat = 0.015 * math.cos(4.0 * math.pi * u) * (v ** 1.3)
    gap = side_flare + pleat + extra_gap
    back_sweep = 0.080 * (v ** 1.45) * (0.25 + 0.75 * u)
    return Vector((
        (rx + gap) * math.sin(ang),
        cy - (ry + gap) * math.cos(ang) + back_sweep,
        z,
    ))


def wrap_angle(ang):
    return ((ang + math.pi) % (2.0 * math.pi)) - math.pi


def cloak_surface_at(ang, z, extra_gap=0.0):
    """Evaluate exact cloak surface point at polar angle ang and height z by inverting (u, v)."""
    ang = wrap_angle(ang)
    u_abs = abs(ang)
    u, v = 0.5, 0.5
    for _ in range(5):
        a_f = A_FRONT_TOP + (A_FRONT_BOT - A_FRONT_TOP) * v
        a_b = A_BACK_TOP + (A_BACK_BOT - A_BACK_TOP) * v
        u = min(1.0, max(0.0, (u_abs - a_f) / max(1e-4, a_b - a_f)))
        z_top, z_bot = cloak_z_bounds(u)
        v = min(1.0, max(0.0, (z_top - z) / max(1e-4, z_top - z_bot)))
    rx, ry, cy = ring_at(z)
    side_flare = 0.030 + 0.140 * (v ** 1.18) + 0.062 * math.sin(math.pi * u) * (v ** 0.9)
    pleat_env = 0.015 * (v ** 1.3)
    gap = side_flare + pleat_env + extra_gap
    back_sweep = 0.080 * (v ** 1.45) * (0.25 + 0.75 * u)
    return Vector((
        (rx + gap) * math.sin(ang),
        cy - (ry + gap) * math.cos(ang) + back_sweep,
        z,
    ))


def wing_cloak():
    """Bat wings folded around the shoulders and back like a flared scalloped cloak."""
    for sign in (-1, 1):
        wing_role = "wing_L" if sign > 0 else "wing_R"
        cols, rows = 14, 8
        verts = [cloak_point(sign, j / cols, k / rows) for k in range(rows + 1) for j in range(cols + 1)]
        faces = []
        for k in range(rows):
            for j in range(cols):
                i = k * (cols + 1) + j
                q = (i, i + 1, i + cols + 2, i + cols + 1)
                faces.append(q if sign > 0 else tuple(reversed(q)))
        wing = mark(shapes.mesh("Wing cloak", verts, faces, 5), wing_role)
        bm = bmesh.new()
        bm.from_mesh(wing.data)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(wing.data)
        bm.free()
        for f in wing.data.polygons:
            f.use_smooth = True
        mod = wing.modifiers.new("Cloak thickness", "SOLIDIFY")
        mod.thickness = 0.020
        mod.offset = 0.0

        # Smooth fur-coloured leading wing-arm edge arching cleanly over the shoulder.
        top_pts = [cloak_point(sign, j / 10.0, 0.015, extra_gap=0.008) for j in range(11)]
        mark(stroke("Wing leading rib", top_pts,
                    [0.019 + 0.012 * math.sin(math.pi * j / 10.0) for j in range(11)], 0, 8, 2), wing_role)

        # Three graceful curved wing-finger ribs sitting cleanly on the OUTER surface, aligned to the 3 scallop points!
        for u_rib in (0.04, 0.50, 0.96):
            rib_pts = [cloak_point(sign, u_rib, 0.02 + 0.92 * (k / 6.0), extra_gap=0.012) for k in range(7)]
            radii = [0.016 * (1.0 - 0.65 * (k / 6.0)) for k in range(7)]
            mark(stroke("Wing finger rib", rib_pts, radii, 0, 7, 2, caps=1), wing_role)


def watch_sash():
    """Dusk-violet night-watch diagonal sash hugging snugly over chest, left shoulder, and wing cloak."""
    n_len = 32
    half_w = 0.048

    def sash_point(ang, z, extra=0.0):
        ang = wrap_angle(ang)
        rx, ry, cy = ring_at(z)
        chest_bulge = 0.062 * math.exp(-((z - 0.87) / 0.29) ** 2) * max(0.0, math.cos(ang * 1.15))
        ruff_bulge = 0.046 * math.exp(-((z - 1.13) / 0.11) ** 2) * max(0.0, math.cos(ang * 1.1))
        front_gap = 0.024 + chest_bulge + ruff_bulge
        p_front = Vector(((rx + front_gap + extra) * math.sin(ang), cy - (ry + front_gap + extra) * math.cos(ang), z))

        # Exact cloak surface + solidify half-thickness (0.010) + rib clearance (0.016) + extra!
        p_cloak = cloak_surface_at(ang, z, extra_gap=0.027 + extra)

        # Smoothstep blend across the front wing-cloak edge for zero kinks.
        a_f = A_FRONT_TOP + (A_FRONT_BOT - A_FRONT_TOP) * min(1.0, max(0.0, (1.16 - z) / 0.84))
        blend = smoothstep(a_f - 0.30, a_f + 0.16, abs(ang))
        return p_front.lerp(p_cloak, blend)

    def sash_angle_z(s):
        ang = -1.52 + 2.0 * math.pi * s
        phase = ang - 1.05
        z = 0.86 + 0.31 * math.cos(phase)
        return ang, z

    centers = [sash_point(*sash_angle_z(i / n_len), extra=0.008) for i in range(n_len)]
    verts = []
    faces = []
    edge_hi = []
    edge_lo = []
    for i in range(n_len):
        c = centers[i]
        nxt = centers[(i + 1) % n_len]
        prv = centers[(i - 1) % n_len]
        tang = (nxt - prv).normalized()
        out = Vector((c.x, c.y, 0.0)).normalized()
        ang, z = sash_angle_z(i / n_len)
        shoulder_flat = math.exp(-(((ang - 1.05 + math.pi) % (2 * math.pi) - math.pi) / 0.55) ** 2)
        out_n = (out + Vector((0.0, 0.0, 0.72 * shoulder_flat))).normalized()
        side = tang.cross(out_n).normalized()
        if side.z < 0:
            side = -side
        p_lo = c - side * half_w
        p_mid = c + out_n * 0.004
        p_hi = c + side * half_w
        verts.extend([p_lo, p_mid, p_hi])
        edge_lo.append(p_lo + out_n * 0.005)
        edge_hi.append(p_hi + out_n * 0.005)
    for i in range(n_len):
        j = (i + 1) % n_len
        a0, a1, a2 = 3 * i, 3 * i + 1, 3 * i + 2
        b0, b1, b2 = 3 * j, 3 * j + 1, 3 * j + 2
        faces.append((a0, b0, b1, a1))
        faces.append((a1, b1, b2, a2))

    sash = mark(shapes.mesh("Watch sash", verts, faces, 2), "torso")
    bm = bmesh.new()
    bm.from_mesh(sash.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(sash.data)
    bm.free()
    for f in sash.data.polygons:
        f.use_smooth = True
    mod = sash.modifiers.new("Sash thickness", "SOLIDIFY")
    mod.thickness = 0.015

    # Fine brass piping along both edges of the dusk-violet sash.
    mark(stroke("Sash brass piping upper", edge_hi + [edge_hi[0]], 0.0055, 3, 6, 1), "torso")
    mark(stroke("Sash brass piping lower", edge_lo + [edge_lo[0]], 0.0055, 3, 6, 1), "torso")

    # Small brass night-watch medallion on the front chest portion of the sash.
    ang_b = 0.16
    z_b = 0.86 + 0.31 * math.cos(ang_b - 1.05)
    bp = sash_point(ang_b, z_b, extra=0.022)
    bn = Vector((math.sin(ang_b), -math.cos(ang_b), 0.0)).normalized()
    badge = mark(oval("Watch badge", bp, (0.056, 0.020, 0.056), 3, detail=16), "torso")
    badge.rotation_euler.z = ang_b
    enamel = mark(oval("Badge enamel", bp + bn * 0.011, (0.041, 0.014, 0.041), 2, detail=14), "torso")
    enamel.rotation_euler.z = ang_b
    cres_pts = []
    t_vec = Vector((math.cos(ang_b), math.sin(ang_b), 0.0))
    for k in range(7):
        th = -1.15 + k * (2.30 / 6.0)
        cres_pts.append(bp + bn * 0.023 + t_vec * (-0.017 * math.cos(th) + 0.005) + Vector((0, 0, 0.020 * math.sin(th))))
    mark(stroke("Badge crescent", cres_pts, [0.003, 0.006, 0.0085, 0.0095, 0.0085, 0.006, 0.003], 3, 6, 2, caps=1), "torso")

    # Snug hip knot & two short drooping sash tails tucked neatly against the right hip (-X).
    ang_k = -1.26
    z_k = 0.86 + 0.31 * math.cos(ang_k - 1.05)
    knot_p = sash_point(ang_k, z_k, extra=0.016)
    mark(oval("Sash knot", knot_p, (0.045, 0.042, 0.045), 2, detail=12), "torso")
    for dx, dy, dz in [(-0.022, -0.024, -0.150), (-0.042, 0.018, -0.125)]:
        t_pts = [
            knot_p,
            knot_p + Vector((dx * 0.55, dy * 0.55, dz * 0.45)),
            knot_p + Vector((dx, dy, dz)),
        ]
        mark(stroke("Sash tail", t_pts, [0.027, 0.031, 0.023], 2, 8, 2, (1.0, 0.42)), "torso")
        mark(oval("Sash tassel", t_pts[-1] + Vector((0, 0, -0.012)), (0.020, 0.015, 0.018), 3, detail=10), "torso")


def hand_bell():
    """Small turned brass night-watch hand bell held in Umber's right paw."""
    grip = Vector((-0.470, -0.285, 1.020))
    axis = Vector((-0.20, -0.14, -0.970)).normalized()

    handle_pts = [grip + axis * s for s in (-0.080, -0.042, 0.0, 0.045, 0.085)]
    mark(stroke("Bell handle", handle_pts, [0.025, 0.021, 0.020, 0.020, 0.024], 4, 10, 2), "socket_main")
    mark(oval("Bell pommel", grip - axis * 0.094, (0.029, 0.029, 0.029), 3, detail=12), "socket_main")
    mark(oval("Bell neck collar", grip + axis * 0.092, (0.034, 0.034, 0.024), 3, detail=12), "socket_main")

    bell_rings = [
        (0.000, 0.028),
        (0.018, 0.050),
        (0.046, 0.072),
        (0.060, 0.080),
        (0.068, 0.085),
        (0.076, 0.081),
        (0.118, 0.098),
        (0.155, 0.125),
        (0.175, 0.138),
        (0.186, 0.141),
        (0.195, 0.132),
        (0.196, 0.114),
        (0.174, 0.105),
    ]
    dome = mark(lathe("Brass bell dome", [(-z, r, r, 0, 0) for z, r in bell_rings], 3, 18, 1), "socket_main")
    dome.location = grip + axis * 0.098
    dome.rotation_euler = (-axis).to_track_quat("Z", "Y").to_euler()

    mark(stroke("Bell clapper stem", [grip + axis * 0.22, grip + axis * 0.305], [0.008, 0.008], 4, 6, 1), "socket_main")
    mark(oval("Bell clapper ball", grip + axis * 0.312, (0.030, 0.030, 0.030), 4, detail=12), "socket_main")

    return grip, -axis


def gripping_fingers(grip, d):
    ref = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
    u = d.cross(ref).normalized()
    v = d.cross(u).normalized()
    for k in (-1, 0, 1):
        c = grip + d * (0.004 + k * 0.026)
        pts = [c + (u * math.cos(t) + v * math.sin(t)) * 0.031 for t in (-0.3, 0.7, 1.7, 2.7)]
        mark(stroke("Wrapping finger", pts, [0.019, 0.020, 0.018, 0.012], 0, 8, 2, caps=2), "hand_R")
    thumb_c = grip + d * 0.040
    t_pts = [thumb_c + (u * math.cos(t) + v * math.sin(t)) * 0.030 for t in (3.5, 2.6, 1.8)]
    mark(stroke("Wrapping thumb", t_pts, [0.019, 0.017, 0.011], 0, 8, 2, caps=2), "hand_R")


def umber():
    shapes.PALETTES["umber"] = SPEC["palette"]
    shapes.colors = shapes.palette("umber")

    # Torso coat
    mark(lathe("Bat coat", [(z, rx, ry, 0, cy) for z, rx, ry, cy in PROFILE], 0, 24, 2), "torso")
    fluffy_chest()
    wing_cloak()
    watch_sash()

    # Tiny bat tail nub tucked cleanly at the lower back.
    mark(stroke("Bat tail nub", [(0.0, 0.22, 0.36), (0.0, 0.30, 0.31), (0.0, 0.35, 0.27)],
                [0.052, 0.036, 0.014], 0, 10, 2), "tail")

    # Sturdy short legs + petite nocturnal bat feet with 4 narrow curved clinging claws.
    for side, sign in (("L", 1), ("R", -1)):
        x = sign * 0.165
        mark(oval("Haunch", (x, 0.0, 0.255), (0.125, 0.145, 0.175), 0, sign * 0.08), "leg_" + side)
        build_feet("umber", mark, side, sign, x=x, y=-.015, z0=0.0, s=0.95)

    # Tapered tube forelimbs sinking smoothly into the shoulders in front of the open wing cloak.
    mark(stroke("Resting forelimb",
                [(0.18, -0.10, 1.02), (0.265, -0.155, 0.86), (0.305, -0.205, 0.72), (0.31, -0.24, 0.62)],
                [0.088, 0.079, 0.069, 0.059], 0, 11, 3), "arm_L")
    mark(oval("Working paw", (0.31, -0.255, 0.595), (0.068, 0.065, 0.068), 0, 0.10, 16), "hand_L")
    for k in (-1, 0, 1):
        mark(oval("Knuckle", (0.31 + k * 0.030, -0.308, 0.580), (0.022, 0.021, 0.023), 0, detail=8), "hand_L")

    mark(stroke("Bell forelimb",
                [(-0.18, -0.09, 1.03), (-0.32, -0.13, 0.95), (-0.41, -0.19, 0.955), (-0.450, -0.265, 1.015)],
                [0.088, 0.079, 0.070, 0.061], 0, 11, 3), "arm_R")
    grip, d = hand_bell()
    mark(oval("Working paw", grip + Vector((0.026, 0.024, -0.004)), (0.068, 0.066, 0.068), 0, -0.10, 16), "hand_R")
    gripping_fingers(grip, d)

    # Head: smooth, plush rounded bat skull with gentle organic cheek fullness.
    head = mark(oval("Head", HEAD_CENTER, HEAD_RADII, 0, detail=24), "head")
    for v in head.data.vertices:
        if v.co.z < 0:
            belly = math.sin(math.pi * min(1.0, -v.co.z))
            v.co.x *= 1.0 + 0.07 * belly
            if v.co.y < 0:
                v.co.y *= 1.0 + 0.04 * belly
    head.data.update()

    for sign in (-1, 1):
        bat_ear(sign)

    for side, sign in (("L", 1), ("R", -1)):
        x = sign * 0.148
        before = set(bpy.context.scene.objects)
        eye(x, on_head(x, 1.532, 0.002), 1.532, 1.18)
        for obj in set(bpy.context.scene.objects) - before:
            mark(obj, "head", ("Glint_" if obj.name.startswith("Eye glint") else "Eye_") + side)
        # Gentle, watchful-kind arched brows seated directly onto the skull surface (zero gap in profile!).
        lift = 0.006 if sign < 0 else 0.0
        b_pts = [
            (sign * 0.094, on_head(sign * 0.094, 1.640 + lift, 0.008), 1.640 + lift),
            (sign * 0.148, on_head(sign * 0.148, 1.656 + lift, 0.008), 1.656 + lift),
            (sign * 0.204, on_head(sign * 0.204, 1.633, 0.008), 1.633),
        ]
        mark(stroke("Brow", b_pts, [0.010, 0.017, 0.007], 4, 8, 3), "head", "Brow_" + side)

    # Soft cream muzzle + chin sitting snugly against the face.
    muzzle = mark(oval("Cream muzzle", (0.0, -0.312, 1.390), (0.148, 0.088, 0.082), 1, detail=16), "head")
    for v in muzzle.data.vertices:
        if v.co.y < 0:
            v.co.y *= 1.0 - 0.14 * math.exp(-(v.co.x / 0.32) ** 2)
    muzzle.data.update()
    mark(oval("Chin", (0.0, -0.285, 1.324), (0.088, 0.058, 0.046), 1, detail=12), "head")

    # Small cute upturned velvet nose nestled snugly onto the upper muzzle (zero profile gap).
    nose = mark(oval("Velvet nose", (0.0, -0.378, 1.428), (0.045, 0.030, 0.030), 4, detail=12), "head")
    for v in nose.data.vertices:
        if v.co.z > 0:
            v.co.x *= 1.0 - 0.22 * v.co.z
            v.co.y -= 0.10 * v.co.z
    nose.data.update()

    return SPEC
