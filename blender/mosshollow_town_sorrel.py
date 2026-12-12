"""Sorrel, the hyper red squirrel kid. Unrigged look in the authored approval pose.
Authored in metres-ish units, Z up, face toward -Y; the look stage scales to 0.60 x Willow."""
import math
import bpy
from mathutils import Vector
import mosshollow_chars as shapes
from mosshollow_chars import block, eye, lathe, oval, stroke
from mosshollow_town_feet import rodent_cling
from mosshollow_town_feet_v3 import build_feet

SPEC = {
    "slug": "sorrel",
    "template": "authored",
    "tier": "SUPPORT",
    "title": "Sorrel",
    "subtitle": "Red squirrel · hyper kid",
    "silLabel": "Sorrel · 62°",
    "palette": ["C9773F", "F2DEC0", "A8323A", "8B6A45", "302431"],
    "heightRelativeToWillow": 0.60,
    "willowHeightMetres": 1.865825,
    "spine": [0.355, 0.58, 0.88, 1.13, 1.68],
    "eyeZ": 1.418,
    "bodyObject": "Squirrel coat",
    "heightExcludedChains": ["socket_main"],
    "footRadius": 0.122,
    "silhouetteAngle": 62,
    "arm": [(0.18, -0.01, 0.99), (0.33, -0.06, 0.85), (0.365, -0.195, 0.915)],
    "arm_R": [(-0.18, -0.01, 0.99), (-0.33, -0.09, 0.84), (-0.385, -0.255, 0.865)],
    "leg": [(0.165, 0.015, 0.355), (0.165, -0.035, 0.21), (0.165, -0.095, 0.092)],
    "tailTip": (0.45, 1.00, 1.66),
    "mouth": (0.0, -0.382, 1.236, 0.065),
    "sockets": [{"name": "acorn_satchel", "bone": "hand_R", "position": (-0.395, -0.285, 0.862)}],
}

# z, rx, ry, cy : spry youthful squirrel torso, slim waist, slight forward eagerness.
PROFILE = [
    (0.20, 0.135, 0.135, 0.045),
    (0.32, 0.252, 0.224, 0.035),
    (0.48, 0.288, 0.248, 0.020),
    (0.66, 0.274, 0.235, 0.005),
    (0.84, 0.240, 0.206, -0.012),
    (1.00, 0.200, 0.175, -0.025),
    (1.12, 0.155, 0.142, -0.036),
    (1.20, 0.115, 0.115, -0.042),
]

# Head ellipsoid (cx, cy, cz, rx, ry, rz) used both to build Head and to project eyes/brows onto it.
HEAD = (0.0, -0.055, 1.375, 0.344, 0.304, 0.316)

CLOSE_UP = {
    "Head", "Cream muzzle", "Chin", "Pale chest", "Velvet nose", "Eye", "Eye glint", "Brow",
    "Squirrel coat", "Haunch", "Playful forelimb", "Satchel forelimb",
    "Squirrel paw", "Bushy squirrel tail", "Round cheek", "Pointed ear", "Leaf-red bandana",
    "Acorn satchel body", "Acorn cap flap", "Satchel handle", "Satchel red trim",
}


def mark(obj, role, face=""):
    obj["weight_chain"] = role
    if face:
        obj["face_role"] = face
    if not role.startswith("foot_") and obj.name.split(".")[0] not in CLOSE_UP and len(obj.data.polygons) > 32:
        reduction = obj.modifiers.new("Support mesh density", "DECIMATE")
        reduction.ratio = 0.28
    return obj


def ring_at(z):
    """Interpolated body section (rx, ry, cy) at height z."""
    if z <= PROFILE[0][0]:
        return PROFILE[0][1:]
    for a, b in zip(PROFILE, PROFILE[1:]):
        if z <= b[0]:
            t = (z - a[0]) / (b[0] - a[0])
            return tuple(a[i] * (1 - t) + b[i] * t for i in (1, 2, 3))
    return PROFILE[-1][1:]


def surface(angle, z, gap):
    rx, ry, cy = ring_at(z)
    return Vector(((rx + gap) * math.sin(angle), cy - (ry + gap) * math.cos(angle), z))


def on_head(x, z, gap=0.0):
    """Y coordinate on the front of the Subsurf-smoothed Head ellipsoid at (x, z) minus outward gap."""
    cx, cy, cz, rx, ry, rz = HEAD
    zn = (z - cz) / rz
    sx = (1.0 - 0.10 * max(0.0, zn - 0.15)) * 0.985
    sy = (1.0 - 0.08 * max(0.0, zn - 0.15)) * 0.975
    u = 1.0 - ((x - cx) / (rx * sx)) ** 2 - zn ** 2
    return cy - ry * sy * math.sqrt(max(0.0, u)) - gap


def bandana():
    """Crisp triangular leaf-red neckerchief around the neck, with stitched V-hem and back knot."""
    sides = 24
    rows = [0.0, 0.28, 0.65, 1.0]

    def cloth(angle, t):
        a = (angle + math.pi) % (2 * math.pi) - math.pi
        tri = max(0.0, 1.0 - abs(a) / 1.12)
        bib = (tri ** 1.08) * (1.0 - 0.04 * (1.0 - tri))
        front = max(0.0, math.cos(a))
        z_top = 1.158 - 0.028 * front
        z_bot = 1.045 - 0.282 * bib
        z = z_top + (z_bot - z_top) * t
        gap = 0.020 + 0.018 * t + 0.014 * bib * t
        return surface(angle, z, gap)

    verts = [cloth(j * 2 * math.pi / sides, t) for t in rows for j in range(sides)]
    faces = [
        (r * sides + j, (r + 1) * sides + j, (r + 1) * sides + (j + 1) % sides, r * sides + (j + 1) % sides)
        for r in range(len(rows) - 1)
        for j in range(sides)
    ]
    mesh_obj = mark(shapes.mesh("Leaf-red bandana", verts, faces, 2), "torso")
    mod = mesh_obj.modifiers.new("Bandana thickness", "SOLIDIFY")
    mod.thickness = 0.012

    # Seamless soft rolled collar fold sitting right along the top neck edge (t=0.0).
    collar_pts = [cloth(j * 2 * math.pi / 20, 0.0) for j in range(21)]
    mark(stroke("Bandana collar roll", collar_pts, 0.024, 2, 7, 1, caps=1), "torso")

    # Neat cream running stitches inset cleanly along the two diagonal V-edges.
    for sign in (-1, 1):
        for j in range(4):
            a0 = sign * (0.11 + j * 0.21)
            a1 = sign * (0.22 + j * 0.21)
            p0 = cloth(a0, 0.86)
            p1 = cloth(a1, 0.86)
            n0 = Vector((math.sin(a0), -math.cos(a0), 0))
            n1 = Vector((math.sin(a1), -math.cos(a1), 0))
            mark(stroke("Bandana stitch", [p0 + n0 * 0.006, p1 + n1 * 0.006], 0.0038, 1, 4, 1, caps=1), "torso")

    # Back knot + two jaunty fluttering bandana tails.
    knot_pos = surface(math.pi, 1.09, 0.028) + Vector((-0.02, 0.01, 0.0))
    mark(oval("Bandana knot", knot_pos, (0.044, 0.038, 0.040), 2, detail=10), "torso")
    tail_a = [
        knot_pos,
        knot_pos + Vector((-0.095, 0.035, -0.022)),
        knot_pos + Vector((-0.175, 0.060, -0.080)),
        knot_pos + Vector((-0.225, 0.065, -0.145)),
    ]
    mark(stroke("Bandana tail", tail_a, [0.024, 0.036, 0.038, 0.012], 2, 7, 2, squash=(1.0, 0.35), caps=1), "torso")
    tail_b = [
        knot_pos,
        knot_pos + Vector((0.065, 0.050, -0.042)),
        knot_pos + Vector((0.125, 0.085, -0.105)),
        knot_pos + Vector((0.160, 0.095, -0.170)),
    ]
    mark(stroke("Bandana tail", tail_b, [0.022, 0.032, 0.034, 0.010], 2, 7, 2, squash=(1.0, 0.35), caps=1), "torso")


def bushy_tail():
    """Huge bushy S-curl squirrel tail sweeping smoothly behind and slightly to +X so both
    tufted ears read clearly in front view while the lush tail forms a giant S-curl in profile."""
    knots = [
        (0.00, 0.15, 0.38),
        (0.08, 0.38, 0.35),
        (0.20, 0.62, 0.56),
        (0.28, 0.72, 0.92),
        (0.26, 0.60, 1.30),
        (0.31, 0.66, 1.56),
        (0.38, 0.84, 1.69),
        (0.45, 1.00, 1.66),
    ]
    radii = [0.095, 0.168, 0.242, 0.270, 0.250, 0.202, 0.148, 0.072]
    mark(stroke("Bushy squirrel tail", knots, radii, 0, sides=18, samples=5, squash=(0.94, 1.06), caps=3), "tail")


def acorn_satchel():
    """Chunky acorn-shaped leather satchel carried by its smooth arched handle in hand_R."""
    cx, cy = -0.395, -0.285
    body_rings = [
        (0.455, 0.018, 0.015, cx, cy),
        (0.485, 0.068, 0.052, cx, cy),
        (0.545, 0.118, 0.084, cx, cy),
        (0.625, 0.138, 0.096, cx, cy),
        (0.700, 0.132, 0.092, cx, cy),
        (0.735, 0.110, 0.078, cx, cy),
    ]
    mark(lathe("Acorn satchel body", body_rings, 3, sides=18, samples=2), "socket_main")
    mark(oval("Acorn base nib", (cx, cy, 0.450), (0.022, 0.020, 0.025), 3, detail=8), "socket_main")

    cap_rings = [
        (0.678, 0.148, 0.106, cx, cy),
        (0.695, 0.156, 0.112, cx, cy),
        (0.730, 0.146, 0.105, cx, cy),
        (0.762, 0.112, 0.082, cx, cy),
        (0.782, 0.060, 0.046, cx, cy),
        (0.790, 0.015, 0.012, cx, cy),
    ]
    cap = mark(lathe("Acorn cap flap", cap_rings, 3, sides=18, samples=2), "socket_main")
    for v in cap.data.vertices:
        dx = v.co.x - cx
        dy = v.co.y - cy
        ang = math.atan2(dy, dx)
        dz = v.co.z - 0.678
        if 0.012 < dz < 0.092:
            bump = 1.0 + 0.028 * math.sin(ang * 10.0 + dz * 45.0) * math.sin(ang * 10.0 - dz * 45.0)
            v.co.x = cx + dx * bump
            v.co.y = cy + dy * bump
    cap.data.update()

    lip_pts = [
        (cx + 0.157 * math.sin(2 * math.pi * j / 20), cy - 0.113 * math.cos(2 * math.pi * j / 20), 0.690)
        for j in range(21)
    ]
    mark(stroke("Satchel red trim", lip_pts, 0.011, 2, 6, 1, caps=1), "socket_main")

    strap = mark(block("Satchel strap", (cx, cy - 0.108, 0.690), (0.036, 0.018, 0.078), 2, 0.007), "socket_main")
    strap.rotation_euler.x = -0.14
    buckle = mark(block("Satchel clasp", (cx, cy - 0.112, 0.654), (0.052, 0.022, 0.044), 1, 0.009), "socket_main")
    buckle.rotation_euler.x = -0.10
    mark(block("Clasp slot", (cx, cy - 0.120, 0.654), (0.020, 0.012, 0.018), 3, 0.004), "socket_main")

    mark(stroke("Acorn cap stem", [
        (cx, cy - 0.008, 0.782),
        (cx + 0.006, cy - 0.028, 0.810),
        (cx + 0.016, cy - 0.048, 0.822),
    ], [0.015, 0.012, 0.009], 3, 6, 2, caps=1), "socket_main")

    handle_pts = [
        (cx - 0.112, cy, 0.735),
        (cx - 0.095, cy, 0.812),
        (cx - 0.045, cy + 0.003, 0.858),
        (cx, cy + 0.005, 0.868),
        (cx + 0.045, cy + 0.003, 0.858),
        (cx + 0.095, cy, 0.812),
        (cx + 0.112, cy, 0.735),
    ]
    mark(stroke("Satchel handle", handle_pts, [0.016, 0.018, 0.019, 0.019, 0.019, 0.018, 0.016], 3, 8, 2, caps=1), "socket_main")
    for sign in (-1, 1):
        mark(oval("Handle rivet", (cx + sign * 0.116, cy, 0.735), (0.018, 0.018, 0.018), 1, detail=8), "socket_main")

    grip = Vector((cx, cy + 0.005, 0.868))
    handle_dir = Vector((1.0, 0.0, 0.0))
    return grip, handle_dir


def gripping_fingers(grip, d):
    """Wrap three soft russet fingers around the satchel handle."""
    ref = Vector((0, 0, 1))
    u = d.cross(ref).normalized()
    v = d.cross(u).normalized()
    for k in (-1, 0, 1):
        c = grip + d * (k * 0.027)
        pts = [c + (u * math.cos(t) + v * math.sin(t)) * 0.031 for t in (-0.35, 0.65, 1.65, 2.65)]
        mark(stroke("Wrapping finger", pts, [0.017, 0.019, 0.017, 0.011], 0, 6, 2, caps=1), "hand_R")


def pointed_ear(side, sign):
    """Upright red-squirrel ear with cream lining and cohesive feathery clay ear tufts."""
    ear = mark(oval("Pointed ear", (sign * 0.212, -0.018, 1.662), (0.074, 0.048, 0.132), 0, sign * 0.18, detail=16), "head")
    for v in ear.data.vertices:
        if v.co.z > 0:
            t = v.co.z
            v.co.x *= 1.0 - 0.62 * (t ** 1.25)
            v.co.y *= 1.0 - 0.35 * t
            v.co.z *= 1.08
    ear.data.update()

    inner = mark(oval("Ear lining", (sign * 0.212, -0.052, 1.655), (0.043, 0.016, 0.088), 1, sign * 0.18, detail=10), "head")
    for v in inner.data.vertices:
        if v.co.z > 0:
            v.co.x *= 1.0 - 0.62 * (v.co.z ** 1.25)
    inner.data.update()

    tip_base = Vector((sign * 0.232, -0.015, 1.755))
    tuft_specs = [
        (Vector((sign * 0.008, 0.004, 0.068)), Vector((sign * 0.022, 0.018, 0.130)), [0.032, 0.022, 0.005]),
        (Vector((sign * 0.022, 0.008, 0.052)), Vector((sign * 0.048, 0.022, 0.104)), [0.026, 0.017, 0.004]),
        (Vector((sign * -0.006, 0.002, 0.050)), Vector((sign * -0.008, 0.012, 0.098)), [0.022, 0.014, 0.004]),
    ]
    for mid_off, end_off, rads in tuft_specs:
        mark(stroke("Ear tuft", [tip_base, tip_base + mid_off, tip_base + end_off], rads, 0, 6, 1, caps=1), "head")


def sorrel():
    shapes.PALETTES["sorrel"] = SPEC["palette"]
    shapes.colors = shapes.palette("sorrel")

    # Body & cream belly.
    mark(lathe("Squirrel coat", [(z, rx, ry, 0, cy) for z, rx, ry, cy in PROFILE], 0, 22, 2), "torso")
    chest = mark(oval("Pale chest", (0, -0.175, 0.69), (0.178, 0.102, 0.300), 1, detail=10), "torso")
    for v in chest.data.vertices:
        v.co.y *= 1.0 - 0.22 * max(0.0, v.co.z) ** 2
        v.co.x *= 1.0 - 0.15 * max(0.0, v.co.z)
    chest.data.update()

    bandana()
    bushy_tail()

    # Short nimble legs & agile climbing hind feet with 3 nimble toes and inner dew-toe.
    for side, sign in (("L", 1), ("R", -1)):
        x = sign * 0.165
        mark(oval("Haunch", (x, -0.01, 0.265), (0.120, 0.146, 0.176), 0, sign * 0.07), "leg_" + side)
        build_feet("sorrel", mark, side, sign, x=x, y=-.015, z0=0.0, s=1.0)

    # Left arm: playful energetic raised paw!
    mark(stroke("Playful forelimb", [(0.18, -0.01, 0.99), (0.28, -0.04, 0.89), (0.34, -0.10, 0.86), (0.365, -0.195, 0.915)],
                [0.086, 0.076, 0.068, 0.058], 0, 10, 2, caps=2), "arm_L")
    mark(oval("Squirrel paw", (0.372, -0.215, 0.922), (0.066, 0.064, 0.066), 0, 0.12, 12), "hand_L")
    for k in (-1, 0, 1):
        mark(oval("Knuckle", (0.376 + k * 0.026, -0.254, 0.938 - abs(k) * 0.010), (0.021, 0.021, 0.023), 0, detail=8), "hand_L")

    # Right arm: enthusiastically holding the acorn satchel!
    mark(stroke("Satchel forelimb", [(-0.18, -0.01, 0.99), (-0.28, -0.06, 0.89), (-0.35, -0.15, 0.84), (-0.385, -0.255, 0.865)],
                [0.086, 0.076, 0.068, 0.058], 0, 10, 2, caps=2), "arm_R")
    grip, handle_dir = acorn_satchel()
    mark(oval("Squirrel paw", grip + Vector((0.008, 0.026, 0.006)), (0.065, 0.062, 0.065), 0, -0.10, 12), "hand_R")
    gripping_fingers(grip, handle_dir)

    # Head: expressive kid squirrel head with sculpted seamless cheeks, tall tufted ears, big eyes, huge grin!
    head = mark(oval("Head", HEAD[:3], HEAD[3:], 0, detail=18), "head")
    for v in head.data.vertices:
        if v.co.z > 0.15:
            t = v.co.z - 0.15
            v.co.x *= 1.0 - 0.10 * t
            v.co.y *= 1.0 - 0.08 * t
        elif v.co.z < -0.05:
            low = -v.co.z - 0.05
            v.co.x *= 1.0 + 0.07 * low * (1.0 - low)
        # Smooth sculpted smiling cheek fullness directly on the Subsurf skull (zero object seam).
        if v.co.y < 0.0:
            cheek = math.exp(-((abs(v.co.x) - 0.58) / 0.32) ** 2 - ((v.co.z + 0.24) / 0.28) ** 2)
            v.co.x *= 1.0 + 0.075 * cheek
            v.co.y -= 0.065 * cheek * (-v.co.y)
    head.data.update()

    for side, sign in (("L", 1), ("R", -1)):
        pointed_ear(side, sign)
        x = sign * 0.136
        ey = on_head(x, 1.418, gap=-0.014)
        before = set(bpy.context.scene.objects)
        eye(x, ey, 1.418, 1.22)
        for obj in set(bpy.context.scene.objects) - before:
            mark(obj, "head", ("Glint_" if obj.name.startswith("Eye glint") else "Eye_") + side)
        # Smooth, lively happy arched brows nestled flush onto the forehead (zero profile gap!).
        lift = 0.008 if sign < 0 else 0.0
        bpts = [
            (sign * 0.084, 1.518 + lift),
            (sign * 0.114, 1.535 + lift),
            (sign * 0.150, 1.537 + lift * 0.8),
            (sign * 0.192, 1.512),
        ]
        brow_3d = [(bx, on_head(bx, bz, gap=-0.006), bz) for bx, bz in bpts]
        mark(stroke("Brow", brow_3d, [0.008, 0.014, 0.013, 0.006], 4, 6, 3, caps=1), "head", "Brow_" + side)

    # Perky wide smiling squirrel muzzle with outer corners swept UP into a huge cheerful grin!
    for sign in (-1, 1):
        lobe = mark(oval("Cream muzzle", (sign * 0.082, -0.335, 1.298), (0.108, 0.082, 0.066), 1, detail=10), "head")
        lobe.rotation_euler.y = -sign * 0.28
        lobe.rotation_euler.z = sign * 0.17
    chin = mark(oval("Chin", (0, -0.308, 1.214), (0.118, 0.064, 0.048), 1, detail=10), "head")
    for v in chin.data.vertices:
        v.co.z += 0.25 * (v.co.x ** 2)
    chin.data.update()
    mark(oval("Velvet nose", (0, -0.408, 1.344), (0.040, 0.027, 0.025), 4, detail=10), "head")
    for sign in (-1, 1):
        tooth = mark(block("Front tooth", (sign * 0.015, -0.370, 1.242), (0.022, 0.012, 0.032), 1, 0.0055), "head")
        tooth.rotation_euler.x = 0.15

    return SPEC
