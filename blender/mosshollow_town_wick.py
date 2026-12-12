"""Wick, the candle-maker apprentice (newt). Unrigged look in the authored approval pose.
Metres-ish authoring units, Z up, face toward -Y; the look stage scales him to 0.65 x Willow."""
import math
import bmesh
import bpy
from mathutils import Vector
import mosshollow_chars as shapes
from mosshollow_chars import eye, lathe, oval, stroke, block
from mosshollow_town_feet import amphibian_splay
from mosshollow_town_feet_v3 import build_feet

SPEC = {
    "slug": "wick", "template": "authored", "tier": "SUPPORT",
    "title": "Wick", "subtitle": "Newt · candle-maker apprentice", "silLabel": "Wick · 68°",
    # 0 dusty coral, 1 warm cream, 2 butter smock, 3 warm wood, 4 shared ink
    "palette": ["C97B67", "F2E4C8", "E6CF8E", "9A6C46", "302431"],
    "heightRelativeToWillow": 0.65, "willowHeightMetres": 1.865825,
    "spine": [0.35, 0.62, 0.98, 1.24, 1.80], "eyeZ": 1.535,
    "headObject": "Head", "bodyObject": "Newt body",
    "heightExcludedChains": ["socket_main"], "footRadius": 0.125, "silhouetteAngle": 68,
    "arm": [(0.20, -0.02, 1.18), (0.31, -0.07, 0.96), (0.24, -0.23, 0.93)],
    "arm_R": [(-0.20, -0.02, 1.18), (-0.34, -0.10, 0.94), (-0.31, -0.27, 0.92)],
    "leg": [(0.155, 0.01, 0.35), (0.155, -0.03, 0.21), (0.155, -0.085, 0.088)],
    "tailTip": (0.38, 0.98, 0.40), "mouth": (0.0, -0.375, 1.375, 0.045),
    "sockets": [{"name": "candle_tray", "bone": "hand_R", "position": (-0.33, -0.29, 0.92)}],
}

# Head ellipsoid constants (used to seat eyes, brows, and dorsal crest with zero gaps).
HEAD_C = (0.0, -0.055, 1.502)
HEAD_R = (0.345, 0.295, 0.298)

# z, rx, ry, cy : slim, gentle newt torso with slightly forward-hunched nervous upper chest.
PROFILE = [
    (0.24, 0.12, 0.12, 0.05),
    (0.35, 0.220, 0.195, 0.048),
    (0.52, 0.270, 0.230, 0.035),
    (0.72, 0.265, 0.225, 0.018),
    (0.92, 0.245, 0.208, -0.008),
    (1.10, 0.232, 0.195, -0.030),
    (1.23, 0.192, 0.172, -0.045),
    (1.34, 0.145, 0.145, -0.050),
]

CLOSE_UP = {
    "Head", "Cream muzzle", "Chin", "Pale chest", "Velvet nose", "Eye", "Eye glint", "Brow",
    # Keep silhouette and main cloth trims smooth and unfaceted.
    "Newt body", "Butter smock", "Smock sleeve", "Sleeve trim",
    "Collar trim", "Smock waist tie", "Smock hem",
    "Haunch", "Left arm", "Right arm", "Paw",
    "Newt tail", "Dorsal crest", "Candle body", "Candle tray", "Tray rim",
}


def mark(obj, role, face=""):
    obj["weight_chain"] = role
    if face:
        obj["face_role"] = face
    if not role.startswith("foot_") and obj.name.split(".")[0] not in CLOSE_UP and len(obj.data.polygons) > 32:
        reduction = obj.modifiers.new("Support mesh density", "DECIMATE")
        reduction.ratio = 0.30
    return obj


def recalc_normals(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    for f in obj.data.polygons:
        f.use_smooth = True


def on_head(x, z, gap=0.0):
    """Exact front (-Y) surface y coordinate on the Head ellipsoid at (x, z)."""
    cx, cy, cz = HEAD_C
    rx, ry, rz = HEAD_R
    u = 1.0 - ((x - cx) / rx) ** 2 - ((z - cz) / rz) ** 2
    return cy - ry * math.sqrt(max(0.0, u)) - gap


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


def open_sleeve(side, sign):
    """Open-cuffed short butter smock sleeve draped over the raised hunched shoulder.
    Open bottom cuff lets the coral arm emerge cleanly with zero cap-bulge or clipping."""
    path = [
        Vector((sign * 0.165, -0.020, 1.195)),
        Vector((sign * 0.235, -0.028, 1.182)),
        Vector((sign * 0.280, -0.042, 1.135)),
        Vector((sign * 0.305, -0.058, 1.055)),
    ]
    radii = [0.092, 0.106, 0.104, 0.096]
    T, N, B = shapes.frames_along(path)
    sides = 14
    verts = []
    faces = []
    for i, c in enumerate(path):
        r = radii[i]
        for j in range(sides):
            a = 2.0 * math.pi * j / sides
            verts.append(c + (N[i] * math.cos(a) + B[i] * math.sin(a)) * r)
    for i in range(len(path) - 1):
        for j in range(sides):
            a0 = i * sides + j
            a1 = i * sides + (j + 1) % sides
            b0 = (i + 1) * sides + j
            b1 = (i + 1) * sides + (j + 1) % sides
            faces.append((a0, a1, b1, b0))
    sleeve = mark(shapes.mesh("Smock sleeve", verts, faces, 2), "torso")
    recalc_normals(sleeve)
    thick = sleeve.modifiers.new("Sleeve cloth", "SOLIDIFY")
    thick.thickness = 0.011
    thick.offset = 0.5

    # Crisp wood-brown cuff piping right along the actual bottom sleeve opening!
    cuff_pts = [
        path[-1] + (N[-1] * math.cos(2.0 * math.pi * j / sides) + B[-1] * math.sin(2.0 * math.pi * j / sides)) * (radii[-1] + 0.005)
        for j in range(sides + 1)
    ]
    mark(stroke("Sleeve trim", cuff_pts, 0.008, 3, 6, 1, caps=1), "torso")


def butter_smock():
    """Slim apprentice butter smock: straight craftsman tunic, open hunched cap-sleeves,
    wood-brown collar & waist tie, stitched pocket, and natural asymmetric cream wax stains."""
    cols, rows = 22, 7
    z_bot, z_top = 0.48, 1.21

    def pt(angle, v, extra_gap=0.0):
        front = (1.0 + math.cos(angle)) * 0.5
        neck_dip = 0.088 * (front ** 2.0)
        top_z = z_top - neck_dip
        hem_wave = 0.005 * math.cos(4 * angle + 0.3) * (1.0 - v) ** 1.5
        z = z_bot + hem_wave + (top_z - z_bot) * v
        waist_pinch = -0.010 * math.exp(-((v - 0.40) / 0.13) ** 2)
        flare = 0.022 * (1.0 - v) ** 1.6
        fold = 0.004 * (1.0 - v) ** 1.3 * math.cos(5 * angle + 0.3)
        gap = 0.020 + flare + waist_pinch + fold + extra_gap
        return surface(angle, z, gap)

    verts = [pt(2 * math.pi * j / cols, k / rows) for k in range(rows + 1) for j in range(cols)]
    faces = [
        (k * cols + j, k * cols + (j + 1) % cols, (k + 1) * cols + (j + 1) % cols, (k + 1) * cols + j)
        for k in range(rows) for j in range(cols)
    ]
    smock = mark(shapes.mesh("Butter smock", verts, faces, 2), "torso")
    thick = smock.modifiers.new("Smock cloth", "SOLIDIFY")
    thick.thickness = 0.013
    thick.offset = 0.85

    neck_pts = [pt(2 * math.pi * j / 18, 1.0, 0.009) for j in range(19)]
    mark(stroke("Collar trim", neck_pts, 0.0105, 3, 5, 1, caps=1), "torso")

    hem_pts = [pt(2 * math.pi * j / 18, 0.0, 0.006) for j in range(19)]
    mark(stroke("Smock hem", hem_pts, 0.0085, 2, 5, 1, caps=1), "torso")

    for j in range(10):
        a0 = 2 * math.pi * (j + 0.35) / 10
        a1 = a0 + 0.16
        mark(stroke("Hem stitch", [pt(a0, 0.06, 0.0118), pt(a1, 0.06, 0.0118)], 0.0029, 3, 4, 1, caps=0), "torso")

    v_waist = 0.40
    cord_pts = [pt(2 * math.pi * j / 18, v_waist, 0.013) for j in range(19)]
    mark(stroke("Smock waist tie", cord_pts, 0.0145, 3, 5, 1, caps=1), "torso")

    knot_p = pt(math.pi, v_waist, 0.020)
    mark(oval("Tie knot", knot_p, (0.025, 0.021, 0.023), 3, detail=8), "torso")
    for sign in (-1, 1):
        mark(stroke("Tie bow", [
            knot_p,
            knot_p + Vector((sign * 0.062, 0.022, 0.038)),
            knot_p + Vector((sign * 0.080, 0.016, 0.004)),
            knot_p,
            knot_p + Vector((sign * 0.048, 0.030, -0.098)),
        ], [0.010, 0.016, 0.014, 0.010, 0.012], 3, 5, 2, (1.0, 0.55), caps=1), "torso")

    for side, sign in (("L", 1), ("R", -1)):
        open_sleeve(side, sign)

    # Neat apprentice pocket on lower-left (+X) front of the smock with wood welt & stitches.
    pa = 0.46
    pc = pt(pa, 0.22, 0.018)
    pocket = mark(block("Smock pocket", pc, (0.128, 0.024, 0.108), 2, 0.012), "torso")
    pocket.rotation_euler.z = pa
    n = Vector((math.sin(pa), -math.cos(pa), 0))
    t = Vector((math.cos(pa), math.sin(pa), 0))
    welt_pts = [pc + t * (-0.058) + n * 0.014 + Vector((0, 0, 0.049)),
                pc + n * 0.016 + Vector((0, 0, 0.047)),
                pc + t * (0.058) + n * 0.014 + Vector((0, 0, 0.049))]
    mark(stroke("Pocket welt", welt_pts, 0.008, 3, 5, 2, caps=1), "torso")
    for j in range(4):
        q = pc + t * (-0.042 + j * 0.028) + n * 0.016 + Vector((0, 0, 0.032))
        mark(stroke("Pocket stitch", [q, q + Vector((0, 0, -0.015))], 0.0028, 3, 4, 1, caps=0), "torso")

    # Organic, asymmetric melted cream wax stains & drips on the butter smock.
    # For vertical strokes, N is depth (Y) and B is width (X), so squash=(0.38, 1.0)
    # flattens the wax tightly onto the cloth while keeping broad, soft teardrop runs.
    def wax_stain(angle, v, rx, rz, tilt=0.0):
        c = pt(angle, v, 0.0105)
        obj = mark(oval("Wax stain", c, (rx, 0.008, rz), 1, detail=10), "torso")
        obj.rotation_euler = (0.0, tilt, angle)

    def wax_run(angle, v_top, v_bot, w_top, w_mid, w_tip, drift=0.0):
        p0 = pt(angle, v_top, 0.0115)
        p1 = pt(angle + drift * 0.4, v_top * 0.55 + v_bot * 0.45, 0.012)
        p2 = pt(angle + drift, v_bot, 0.0125)
        mark(stroke("Wax drip", [p0, p1, p2], [w_top, w_mid, w_tip], 1, 7, 2, (0.38, 1.0), caps=2), "torso")

    # 1) Upper chest (candle side): melted wax splash + one broad soft drip down-left.
    wax_stain(-0.30, 0.73, 0.048, 0.028, 0.18)
    wax_run(-0.34, 0.72, 0.54, 0.022, 0.014, 0.020, -0.012)
    wax_stain(-0.44, 0.68, 0.016, 0.018, 0.10)

    # 2) Lower front skirt (opposite orientation, clear of pocket): wide low puddle + short run down-right.
    wax_stain(-0.14, 0.22, 0.052, 0.024, -0.14)
    wax_run(-0.07, 0.21, 0.10, 0.019, 0.013, 0.018, 0.015)
    wax_stain(-0.27, 0.27, 0.019, 0.017, -0.20)


def newt_tail():
    """Unified, smooth, laterally compressed newt tail with an integrated scalloped dorsal fin."""
    knots = [
        Vector((0.00, 0.12, 0.44)),
        Vector((0.03, 0.34, 0.30)),
        Vector((0.11, 0.55, 0.21)),
        Vector((0.22, 0.75, 0.19)),
        Vector((0.32, 0.89, 0.27)),
        Vector((0.39, 0.98, 0.40)),
    ]
    r_knots = [0.125, 0.105, 0.082, 0.058, 0.036, 0.010]
    samples = 3
    path = shapes.catmull(knots, samples)
    radii = []
    for a, b in zip(r_knots, r_knots[1:]):
        radii.extend(a + (b - a) * j / samples for j in range(samples))
    radii.append(r_knots[-1])

    T, N, B = shapes.frames_along(path)
    sides = 14
    verts = []
    faces = []
    m = len(path)
    for i, c in enumerate(path):
        u = i / (m - 1)
        r = radii[i]
        fin_env = math.sin(math.pi * min(1.0, max(0.0, (u - 0.04) / 0.93))) ** 0.72 if u > 0.04 else 0.0
        fin_h = 0.062 * fin_env * (0.80 + 0.20 * math.sin(u * 5.0 * math.pi))
        for j in range(sides):
            ang = 2.0 * math.pi * j / sides
            ca, sa = math.cos(ang), math.sin(ang)
            top = max(0.0, ca) ** 3.2
            rn = r * 1.15 * ca + fin_h * top
            rb = r * 0.78 * sa * (1.0 - 0.52 * top)
            verts.append(c + N[i] * rn + B[i] * rb)

    for i in range(m - 1):
        for j in range(sides):
            a0 = i * sides + j
            a1 = i * sides + (j + 1) % sides
            b0 = (i + 1) * sides + j
            b1 = (i + 1) * sides + (j + 1) % sides
            faces.append((a0, a1, b1, b0))

    root_c = len(verts)
    verts.append(path[0] - T[0] * 0.04)
    for j in range(sides):
        faces.append(((j + 1) % sides, j, root_c))
    tip_c = len(verts)
    verts.append(path[-1] + T[-1] * 0.014)
    base = (m - 1) * sides
    for j in range(sides):
        faces.append((base + j, base + (j + 1) % sides, tip_c))

    tail = mark(shapes.mesh("Newt tail", verts, faces, 0), "tail")
    recalc_normals(tail)


def dorsal_crest():
    """Continuous, softly scalloped amphibian dorsal crest firmly embedded in head & nape
    with zero daylight gap and soft rounded clay waves that read cleanly at 120px."""
    n_len = 28
    n_prof = 7
    verts = []
    faces = []
    _, hcy, hcz = HEAD_C
    _, hry, hrz = HEAD_R

    # Precompute spine base points sunk 0.035m deep into the skull and neck surface.
    spine_pts = []
    spine_out = []
    for i in range(n_len):
        t = i / (n_len - 1)
        if t <= 0.74:
            u = t / 0.74
            # From upper crown (-0.06 rad) smoothly around the back of the head (1.92 rad).
            ang = -0.06 + u * 1.98
            by = hcy + (hry - 0.035) * math.sin(ang)
            bz = hcz + (hrz - 0.035) * math.cos(ang)
            out = Vector((0.0, math.sin(ang), math.cos(ang))).normalized()
        else:
            # Follow the actual neck/back profile surface sunk 0.035m inside -> ZERO gap!
            u = (t - 0.74) / 0.26
            z_start = hcz + (hrz - 0.035) * math.cos(1.92)
            bz = z_start * (1.0 - u) + 1.18 * u
            _, ry, cy = ring_at(bz)
            # Smoothly blend from skull back into neck back so there is never an outward bow.
            y_skull = hcy + (hry - 0.035) * math.sin(1.92)
            y_neck = cy + ry - 0.035
            by = y_skull * (1.0 - u) + y_neck * u
            out = Vector((0.0, 0.96, -0.25 * (1.0 - u))).normalized()
        spine_pts.append(Vector((0.0, by, bz)))
        spine_out.append(out)

    for i in range(n_len):
        t = i / (n_len - 1)
        env = math.sin(math.pi * t) ** 0.45
        # 4 distinct, playful, softly rounded clay wave-scallops along the crown & back of head!
        # Gentle crown height (+0.038 proud at t~0.10), fuller scallops along back (+0.072 proud).
        crown_scale = 0.62 + 0.38 * min(1.0, t / 0.28)
        scallop = 0.46 + 0.54 * (math.sin(t * 4.0 * math.pi) ** 2)
        h = 0.035 + 0.072 * crown_scale * env * scallop
        # Soft rounded clay thickness (reads softly in front/back views, never razor-thin).
        half_w = 0.038 * (0.50 + 0.50 * env)

        base = spine_pts[i]
        out = spine_out[i]
        for j in range(n_prof):
            s = -1.0 + 2.0 * j / (n_prof - 1)
            px = s * half_w * (1.0 - 0.25 * (1.0 - s * s))
            ph = h * ((1.0 - s * s) ** 0.48)
            verts.append(base + Vector((px, 0.0, 0.0)) + out * ph)

    for i in range(n_len - 1):
        for j in range(n_prof - 1):
            a = i * n_prof + j
            b = a + 1
            c = (i + 1) * n_prof + j + 1
            d = (i + 1) * n_prof + j
            faces.append((a, b, c, d))

    crest = mark(shapes.mesh("Dorsal crest", verts, faces, 0), "head")
    recalc_normals(crest)


def candle_tray():
    """Wooden candle tray with raised rim, inner handle, and three clearly separated candles."""
    tc = Vector((-0.395, -0.31, 0.935))
    yaw = 0.16
    ca, sa = math.cos(yaw), math.sin(yaw)

    def to_tray(lx, ly, lz):
        return tc + Vector((lx * ca - ly * sa, lx * sa + ly * ca, lz))

    tray = mark(block("Candle tray", tc, (0.265, 0.20, 0.026), 3, 0.011), "socket_main")
    tray.rotation_euler.z = yaw

    rim_pts = []
    for j in range(19):
        a = 2 * math.pi * j / 18
        cx_u, cy_u = math.cos(a), math.sin(a)
        lx = 0.126 * math.copysign(abs(cx_u) ** 0.72, cx_u)
        ly = 0.092 * math.copysign(abs(cy_u) ** 0.72, cy_u)
        rim_pts.append(to_tray(lx, ly, 0.015))
    mark(stroke("Tray rim", rim_pts, 0.013, 3, 5, 1, caps=0), "socket_main")

    h0 = to_tray(0.115, 0.0, 0.002)
    h1 = to_tray(0.162, 0.0, 0.002)
    mark(stroke("Tray handle", [h0, h1], [0.022, 0.020], 3, 8, 1), "socket_main")

    # Three clearly separated, staggered hand-dipped cream candles.
    candles = [
        (-0.072, -0.024, 0.030, 0.165, -0.010, -0.008),  # outer medium candle
        (-0.004, 0.026, 0.034, 0.232, 0.012, -0.006),    # center-back tall candle
        (0.064, -0.022, 0.028, 0.118, 0.009, 0.008),     # inner short candle
    ]
    z0 = tc.z + 0.012
    for idx, (lx, ly, rad, h, wx, wy) in enumerate(candles):
        base = to_tray(lx, ly, 0.012)
        mark(oval("Candle saucer", (base.x, base.y, z0 + 0.005), (rad * 1.24, rad * 1.24, 0.010), 3, detail=10), "socket_main")
        rings = [
            (z0 + 0.004, rad * 1.03, rad * 1.03, base.x, base.y),
            (z0 + 0.020, rad * 1.02, rad * 1.02, base.x, base.y),
            (z0 + h * 0.55, rad * 0.98, rad * 0.98, base.x, base.y),
            (z0 + h * 0.90, rad * 0.96, rad * 0.96, base.x, base.y),
            (z0 + h, rad * 0.88, rad * 0.88, base.x, base.y),
            (z0 + h - 0.008, rad * 0.45, rad * 0.45, base.x, base.y),
            (z0 + h - 0.010, 0.004, 0.004, base.x, base.y),
        ]
        mark(lathe("Candle body", rings, 1, 10, 1), "socket_main")

        da = -0.30 + idx * 0.38
        dx, dy = math.sin(da) * (rad * 0.96), -math.cos(da) * (rad * 0.96)
        drip_len = min(h * 0.50, 0.064 + idx * 0.010)
        mark(stroke("Candle drip", [
            (base.x + dx, base.y + dy, z0 + h - 0.005),
            (base.x + dx * 1.04, base.y + dy * 1.04, z0 + h - drip_len * 0.55),
            (base.x + dx * 1.06, base.y + dy * 1.06, z0 + h - drip_len),
        ], [0.0085, 0.0065, 0.010], 1, 6, 2, caps=2), "socket_main")

        mark(stroke("Candle wick", [
            (base.x, base.y, z0 + h - 0.010),
            (base.x + wx * 0.4, base.y + wy * 0.4, z0 + h + 0.019),
            (base.x + wx, base.y + wy, z0 + h + 0.038),
        ], [0.0050, 0.0044, 0.0032], 4, 6, 2, caps=2), "socket_main")

    grip = to_tray(0.128, 0.0, 0.002)
    axis = (h1 - h0).normalized()
    return grip, axis


def gripping_fingers(grip, axis):
    """Wrap three clearly visible coral fingers under/over the tray edge & handle, plus thumb on top."""
    for k in (-1, 0, 1):
        c = grip + Vector((0.0, k * 0.025, -0.004))
        pts = [
            c + Vector((0.024, 0.010, -0.018)),
            c + Vector((-0.008, -0.020, -0.020)),
            c + Vector((-0.030, -0.022, 0.004)),
            c + Vector((-0.020, -0.014, 0.028)),
        ]
        mark(stroke("Wrapping finger", pts, [0.015, 0.016, 0.014, 0.010], 0, 7, 2, caps=2), "hand_R")
    t0 = grip + Vector((0.030, 0.016, 0.012))
    mark(stroke("Thumb", [
        t0,
        grip + Vector((0.004, 0.002, 0.028)),
        grip + Vector((-0.026, -0.005, 0.027)),
    ], [0.015, 0.015, 0.011], 0, 7, 2, caps=2), "hand_R")


def wick():
    shapes.PALETTES["wick"] = SPEC["palette"]
    shapes.colors = shapes.palette("wick")

    # Slim newt torso + cream throat/upper chest peeking above the smock neckline.
    mark(lathe("Newt body", [(z, rx, ry, 0, cy) for z, rx, ry, cy in PROFILE], 0, 24, 2), "torso")
    chest = mark(oval("Pale chest", (0, -0.172, 1.07), (0.140, 0.082, 0.24), 1, detail=12), "torso")
    for v in chest.data.vertices:
        v.co.y *= 1 - 0.18 * max(0, v.co.z) ** 2

    butter_smock()
    newt_tail()
    dorsal_crest()

    # Short sturdy legs + splayed 4-toed amphibian feet with cream toe-tips, standing solidly on z=0.
    for side, sign in (("L", 1), ("R", -1)):
        x = sign * 0.155
        mark(oval("Haunch", (x, -0.01, 0.245), (0.118, 0.145, 0.165), 0, sign * 0.08), "leg_" + side)
        before = set(bpy.context.scene.objects)
        build_feet("wick", mark, side, sign, x=x, y=-.015, z0=0.0, s=1.0)
        # amphibian_splay uses dx=-sin(ang) with ang=sign*0.88, putting the short 4th toe inward so left/right inner tips collide at x=0.
        # Mirror toes and tips across each foot's x axis so the 4th toe splays outward as intended with clear stance separation.
        for obj in set(bpy.context.scene.objects) - before:
            if obj.name.startswith("Toe tip"):
                obj.location.x = 2.0 * x - obj.location.x
            elif obj.name.startswith("Splayed toe"):
                for v in obj.data.vertices:
                    v.co.x = 2.0 * x - v.co.x
                obj.data.update()
                recalc_normals(obj)

    # Nervous shoulders-up arms emerging cleanly from the open-cuffed hunched smock sleeves.
    # Left arm (+X): shoulder hunched up, elbow tucked, clean soft mitten paw held nervously near chest.
    mark(stroke("Left arm", [
        (0.20, -0.02, 1.17),
        (0.275, -0.04, 1.11),
        (0.315, -0.075, 0.96),
        (0.240, -0.22, 0.935),
    ], [0.070, 0.066, 0.058, 0.050], 0, 12, 3), "arm_L")
    paw_l = mark(oval("Paw", (0.222, -0.246, 0.938), (0.060, 0.064, 0.056), 0, 0.16, 14), "hand_L")
    paw_l.rotation_euler.z = 0.28

    # Right arm (-X): hunched shoulder reaching forward to carry and steady the candle tray.
    grip, axis = candle_tray()
    wrist = grip + Vector((0.046, 0.028, -0.008))
    mark(stroke("Right arm", [
        (-0.20, -0.02, 1.17),
        (-0.285, -0.04, 1.11),
        (-0.340, -0.10, 0.94),
        (wrist.x, wrist.y, wrist.z),
    ], [0.070, 0.066, 0.058, 0.050], 0, 12, 3), "arm_R")
    mark(oval("Paw", grip + Vector((0.022, 0.016, -0.010)), (0.058, 0.056, 0.054), 0, -0.10, 14), "hand_R")
    gripping_fingers(grip, axis)

    # Head: smooth earless amphibian dome, gently full lower cheeks, soft cream muzzle & chin.
    head = mark(oval("Head", HEAD_C, HEAD_R, 0, detail=24), "head")
    for v in head.data.vertices:
        if v.co.z < 0.0:
            cheek = math.exp(-((v.co.z + 0.35) / 0.45) ** 2)
            v.co.x *= 1.0 + 0.04 * cheek
    head.data.update()

    # Soft broad cream muzzle & chin wrapping the lower front face.
    muzzle = mark(oval("Cream muzzle", (0, -0.280, 1.402), (0.228, 0.130, 0.104), 1, detail=14), "head")
    for v in muzzle.data.vertices:
        if v.co.y < 0:
            v.co.z -= 0.05 * max(0, -v.co.z) * math.exp(-(v.co.x / 0.35) ** 2)
    muzzle.data.update()
    mark(oval("Chin", (0, -0.256, 1.325), (0.145, 0.095, 0.064), 1, detail=12), "head")
    mark(oval("Velvet nose", (0, -0.398, 1.452), (0.036, 0.024, 0.022), 4, detail=12), "head")

    # Big dark tall-oval eyes with glint + nervous/earnest upward-tilted inner brows,
    # seated directly onto the exact Head ellipsoid surface (zero float in side view!).
    for side, sign in (("L", 1), ("R", -1)):
        x = sign * 0.142
        before = set(bpy.context.scene.objects)
        eye(x, on_head(x, 1.535, -0.010), 1.535, 1.12)
        for obj in set(bpy.context.scene.objects) - before:
            mark(obj, "head", ("Glint_" if obj.name.startswith("Eye glint") else "Eye_") + side)
        b_pts = [
            (sign * 0.088, on_head(0.088, 1.648, -0.004), 1.648),
            (sign * 0.142, on_head(0.142, 1.636, -0.002), 1.636),
            (sign * 0.198, on_head(0.198, 1.608, -0.004), 1.608),
        ]
        mark(stroke("Brow", b_pts, [0.009, 0.015, 0.006], 4, 8, 3), "head", "Brow_" + side)

    return SPEC
