"""Quill, the Mosshollow Town postmaster (porcupine). Unrigged look in the authored approval pose.
Metres-ish authoring units, Z up, face toward -Y; the look stage scales him to 0.90 x Willow."""
import math
import bpy
from mathutils import Euler, Matrix, Vector
import mosshollow_chars as shapes
from mosshollow_chars import block, eye, lathe, oval, stroke
from mosshollow_town_feet import digging_claw
from mosshollow_town_feet_v3 import build_feet

SPEC = {
    "slug": "quill", "template": "authored", "tier": "SUPPORT",
    "title": "Quill", "subtitle": "Porcupine · postmaster", "silLabel": "Quill · 62°",
    "palette": ["8F7A66", "EEE2CF", "B8323C", "C9A66B", "302431"],
    "heightRelativeToWillow": 0.90, "willowHeightMetres": 1.865825,
    "spine": [.37, .64, .98, 1.28, 1.92], "eyeZ": 1.625, "bodyObject": "Upright coat",
    "heightExcludedChains": ["socket_main"], "footRadius": .132, "silhouetteAngle": 62,
    "arm": [(.23, -.01, 1.14), (.43, .02, .94), (.38, -.165, .76)],
    "arm_R": [(-.23, -.01, 1.14), (-.38, -.08, .94), (-.36, -.26, .99)],
    "leg": [(.165, .01, .37), (.165, -.03, .22), (.165, -.085, .095)],
    "tailTip": (0, .61, .28), "mouth": (0, -.385, 1.43, .046),
    "sockets": [
        {"name": "rubber_stamp", "bone": "hand_R", "position": (-.38, -.28, 1.00)},
        {"name": "ledger", "bone": "hand_L", "position": (.345, -.02, .855)},
    ],
}

# z, rx, ry, cy : stiff, prim, upright torso with crisp shoulders and trim hips.
PROFILE = [
    (.24, .135, .125, .030),
    (.36, .235, .205, .020),
    (.54, .282, .240, .010),
    (.76, .285, .242, .000),
    (.98, .276, .234, -.005),
    (1.16, .252, .212, -.010),
    (1.29, .202, .178, -.015),
    (1.38, .145, .140, -.020),
]

CLOSE_UP = {
    "Head", "Cream muzzle", "Chin", "Pale chest", "Velvet nose", "Eye", "Eye glint", "Brow",
    "Upright coat", "Haunch", "Ear", "Round cheek",
    "Left forelimb", "Right forelimb", "Left paw", "Right paw",
    "Slicked crown quills", "Slicked nape quills", "Quill tail fan", "Furred tail root",
    "Post-red waistcoat",
}


def mark(obj, role, face="", decimate_ratio=0.28):
    obj["weight_chain"] = role
    if face:
        obj["face_role"] = face
    if not role.startswith("foot_") and obj.name.split(".")[0] not in CLOSE_UP and len(obj.data.polygons) > 32:
        reduction = obj.modifiers.new("Support mesh density", "DECIMATE")
        reduction.ratio = decimate_ratio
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


def add_tipped_quill(geo, knots, radii, tip_frac=0.36, ns=6, samples=2, squash=(0.60, 1.35), capn=1):
    """Append one smooth two-tone porcupine quill (main fur base -> cream tip) into Geo.
    Note: for a +Y path, frames_along() puts N roughly along +Z (vertical) and B along +X (width),
    so squash=(0.60, 1.35) flattens each crown quill smoothly down onto the skull."""
    path = shapes.catmull([Vector(k) for k in knots], samples)
    widths = []
    for a, b in zip(radii, radii[1:]):
        widths.extend(a + (b - a) * j / samples for j in range(samples))
    widths.append(radii[-1])

    T, N, B = shapes.frames_along(path)
    rings = []

    def make_ring(c, n, b, r):
        idx = []
        for j in range(ns):
            ang = 2 * math.pi * j / ns
            idx.append(geo.add_v(c + (n * math.cos(ang) * squash[0] + b * math.sin(ang) * squash[1]) * r))
        return idx

    r0 = widths[0]
    for k in range(capn, 0, -1):
        ang = (math.pi / 2) * k / capn
        rings.append(make_ring(path[0] - T[0] * r0 * math.sin(ang), N[0], B[0], max(1e-4, r0 * math.cos(ang))))
    body_start = len(rings)
    for p, n, b, r in zip(path, N, B, widths):
        rings.append(make_ring(p, n, b, r))
    body_end = len(rings) - 1
    r1 = widths[-1]
    for k in range(1, capn + 1):
        ang = (math.pi / 2) * k / capn
        rings.append(make_ring(path[-1] + T[-1] * r1 * math.sin(ang), N[-1], B[-1], max(1e-4, r1 * math.cos(ang))))

    n_body = body_end - body_start
    tip_ring = body_start + max(1, int(round(n_body * (1.0 - tip_frac))))

    for r_idx, (a, b) in enumerate(zip(rings[:-1], rings[1:])):
        mat = 1 if r_idx >= tip_ring else 0
        for j in range(ns):
            geo.f.append((a[j], a[(j + 1) % ns], b[(j + 1) % ns], b[j]))
            geo.fm.append(mat)

    c0 = geo.add_v(path[0] - T[0] * r0)
    r = rings[0]
    for j in range(ns):
        geo.f.append((r[(j + 1) % ns], r[j], c0))
        geo.fm.append(0)
    c1 = geo.add_v(path[-1] + T[-1] * r1)
    r = rings[-1]
    for j in range(ns):
        geo.f.append((r[j], r[(j + 1) % ns], c1))
        geo.fm.append(1)


def build_quill_bundle(name, strands, role, ns=6, samples=2):
    geo = shapes.Geo()
    for knots, radii, tip_frac, squash in strands:
        add_tipped_quill(geo, knots, radii, tip_frac=tip_frac, ns=ns, samples=samples, squash=squash)
    obj = shapes.mesh(name, geo.v, geo.f, 0)
    obj.data.materials.append(shapes.colors[1])
    for poly, mat_idx in zip(obj.data.polygons, geo.fm):
        poly.material_index = mat_idx
    return mark(obj, role)


def combed_head_quills():
    """Sleek rounded-taper quills combed flat backward like slicked hair (NOT Bramble's radial spikes),
    with organic length stagger and crisp frosted cream tips (no horizontal row-of-teeth banding)."""
    crown_strands = []
    nape_strands = []

    # Tier 1: Top slicked-back crown layer (7 sleek rounded quills hugging skull & sweeping back-down)
    for i in range(-3, 4):
        u = i / 3.0  # -1..1
        abs_u = abs(u)
        # Organic length variation so tips form a groomed coiffure edge, never a straight horizontal bar
        wave = 0.045 * (1.0 - abs_u * abs_u) + 0.022 * math.cos(i * 1.9)
        x0 = u * 0.165
        x1 = u * 0.205
        x2 = u * 0.195
        x3 = u * 0.155
        # Tucked smoothly inside high forehead hairline (zero bumps in front view)
        y0 = -0.10 + 0.08 * abs_u * abs_u
        z0 = 1.845 - 0.055 * abs_u * abs_u
        # Hugs crown dome sleekly
        y1 = 0.09 + 0.04 * abs_u * abs_u
        z1 = 1.902 - 0.065 * abs_u * abs_u
        # Sweeps smoothly down behind the skull
        y2 = 0.30 - 0.03 * abs_u * abs_u
        z2 = 1.825 - 0.065 * abs_u * abs_u
        # Long sleek tapered ends streaming back-and-down with frosted cream tips
        y3 = 0.495 - 0.055 * abs_u * abs_u + wave
        z3 = 1.665 - 0.070 * abs_u * abs_u - 0.020 * math.sin(i * 1.7)
        r_base = 0.038 - 0.004 * abs_u
        crown_strands.append((
            [(x0, y0, z0), (x1, y1, z1), (x2, y2, z2), (x3, y3, z3)],
            [r_base * 0.35, r_base, r_base * 0.80, 0.0045],
            0.24, (0.74, 1.08),
        ))

    # Tier 2: Side-temple swept-back quills strictly BEHIND the ears (3 per side, zero ear clipping)
    for sign in (-1, 1):
        for k in range(3):
            t = k / 2.0
            x0 = sign * (0.245 + 0.015 * (1 - t))
            y0 = 0.060 + 0.035 * t
            z0 = 1.755 - 0.145 * t
            x1 = sign * (0.270 - 0.018 * t)
            y1 = 0.215 + 0.015 * t
            z1 = 1.705 - 0.155 * t
            x2 = sign * (0.235 - 0.025 * t)
            y2 = 0.345 - 0.012 * t
            z2 = 1.610 - 0.155 * t
            x3 = sign * (0.178 - 0.025 * t)
            y3 = 0.465 - 0.040 * t + 0.018 * (k % 2)
            z3 = 1.480 - 0.155 * t
            crown_strands.append((
                [(x0, y0, z0), (x1, y1, z1), (x2, y2, z2), (x3, y3, z3)],
                [0.018, 0.035, 0.029, 0.0045],
                0.24, (0.96, 0.82),
            ))

    # Tier 3: Mid-back layered quills staggered in V-taper (5 across, nestled organically under Tier 1)
    for i in range(-2, 3):
        u = i / 2.0
        abs_u = abs(u)
        v_taper = 0.050 * (1.0 - abs_u) + 0.016 * ((i + 2) % 2)
        x0 = u * 0.185
        x1 = u * 0.195
        x2 = u * 0.165
        x3 = u * 0.125
        y0 = 0.14 - 0.02 * abs_u
        z0 = 1.67 - 0.035 * abs_u * abs_u
        y1 = 0.285 - 0.03 * abs_u
        z1 = 1.595 - 0.040 * abs_u * abs_u
        y2 = 0.385 - 0.035 * abs_u
        z2 = 1.485 - 0.045 * abs_u * abs_u
        y3 = 0.445 - 0.045 * abs_u + v_taper * 0.7
        z3 = 1.355 - 0.055 * (1.0 - abs_u) - 0.02 * ((i + 2) % 2)
        nape_strands.append((
            [(x0, y0, z0), (x1, y1, z1), (x2, y2, z2), (x3, y3, z3)],
            [0.020, 0.036, 0.030, 0.0045],
            0.23, (0.82, 0.96),
        ))

    # Tier 4: Lower nape quills combed neatly down into a soft V-point over upper waistcoat back (5 across)
    for i in range(-2, 3):
        u = i / 2.0
        abs_u = abs(u)
        x0 = u * 0.155
        x1 = u * 0.165
        x2 = u * 0.140
        x3 = u * 0.100
        y0 = 0.15 - 0.02 * abs_u
        z0 = 1.48 - 0.025 * abs_u * abs_u
        y1 = 0.250 - 0.025 * abs_u
        z1 = 1.40 - 0.030 * abs_u * abs_u
        y2 = 0.320 - 0.030 * abs_u
        z2 = 1.29 - 0.035 * abs_u * abs_u
        y3 = 0.365 - 0.040 * abs_u + 0.025 * (1.0 - abs_u)
        z3 = 1.155 + 0.055 * abs_u * abs_u - 0.015 * ((i + 2) % 2)
        nape_strands.append((
            [(x0, y0, z0), (x1, y1, z1), (x2, y2, z2), (x3, y3, z3)],
            [0.018, 0.034, 0.028, 0.0045],
            0.22, (0.82, 0.96),
        ))

    build_quill_bundle("Slicked crown quills", crown_strands, "head", ns=6, samples=2)
    build_quill_bundle("Slicked nape quills", nape_strands, "head", ns=5, samples=2)


def quill_tail():
    """Compact furred tail root + sleek tapered porcupine tail fan of cream-tipped quills."""
    mark(stroke("Furred tail root", [(0, .17, .40), (0, .31, .35), (0, .43, .31)],
                [.098, .084, .052], 0, 8, 2, (.82, 1.15)), "tail")
    strands = []
    # Sleek rounded tail quills in a natural V-taper (longest in center, frosted cream tips)
    for row, count, z_off, y_len, r_s in [(0, 4, 0.026, 0.63, 0.032), (1, 3, -0.014, 0.58, 0.029)]:
        for j in range(count):
            u = (j - (count - 1) / 2.0) / max(1.0, (count - 1) / 2.0)
            abs_u = abs(u)
            x0 = u * 0.052
            x1 = u * 0.078
            x2 = u * 0.095
            y0 = 0.27 - 0.015 * abs_u
            z0 = 0.360 + z_off - 0.010 * abs_u
            y1 = 0.45 - 0.025 * abs_u
            z1 = 0.332 + z_off * 0.6 - 0.012 * abs_u
            y2 = y_len - 0.060 * abs_u
            z2 = 0.278 + z_off * 0.3 - 0.014 * abs_u
            strands.append((
                [(x0, y0, z0), (x1, y1, z1), (x2, y2, z2)],
                [r_s * 0.60, r_s, 0.0045],
                0.24, (0.85, 0.96),
            ))
    build_quill_bundle("Quill tail fan", strands, "tail", ns=5, samples=2)


def waistcoat_and_tie():
    """Tailored buttoned post-red waistcoat, crisp cream shirtfront + collar, tiny ink tie + brass details."""
    cols, rows = 20, 5

    def point(u, v, gap):
        # Closed buttoned front below v=0.58; crisp tailored V-neck above v=0.58.
        v_open = max(0.0, (v - 0.58) / 0.42) * 0.54
        angle = v_open + (2 * math.pi - 2 * v_open) * u
        # Double-pointed classic waistcoat hem at front (dips down at angle ~= +-0.27, small notch at 0)
        front_pts = (
            math.exp(-((angle - 0.27) / 0.19) ** 2)
            + math.exp(-((angle - (2 * math.pi - 0.27)) / 0.19) ** 2)
        )
        front_notch = math.exp(-(min(angle, 2 * math.pi - angle) / 0.10) ** 2)
        base = 0.525 - 0.068 * front_pts + 0.025 * front_notch
        # Neckline rises cleanly around the back collar and sits neatly over the shoulders
        back = 0.5 * (1.0 - math.cos(angle))
        side_scoop = math.sin(angle) ** 2
        top = 1.245 + 0.050 * back - 0.035 * side_scoop
        z = base + (top - base) * v
        return surface(angle, z, gap)

    coords = [point(j / cols, k / rows, 0.020) for k in range(rows + 1) for j in range(cols + 1)]
    faces = []
    for k in range(rows):
        for j in range(cols):
            i = k * (cols + 1) + j
            faces.append((i, i + 1, i + cols + 2, i + cols + 1))

    vest = mark(shapes.mesh("Post-red waistcoat", coords, faces, 2), "torso")
    mod = vest.modifiers.new("Turned cloth", "SOLIDIFY")
    mod.thickness = 0.014

    # Turned bottom hem piping in post-red
    mark(stroke("Waistcoat bottom hem", [point(j / cols, 0.0, 0.024) for j in range(cols + 1)],
                0.0085, 2, 6, 1), "torso")
    # Crisp V-neck lapel piping along left & right edges
    for side_u in (0.0, 1.0):
        v_pts = [point(side_u, 0.56 + 0.44 * k / 6.0, 0.026) for k in range(7)]
        mark(stroke("Waistcoat lapel edge", v_pts, 0.0085, 2, 6, 1), "torso")

    # Subtle paper-brass running stitches embedded cleanly in the lower waistcoat cloth
    for j in range(14):
        u0 = (j + 0.25) / 14.0
        u1 = (j + 0.52) / 14.0
        # Keep away from the sharp front V-notch and grazing side edges
        if u0 < 0.08 or u1 > 0.92 or (0.20 < u0 < 0.30) or (0.70 < u1 < 0.80):
            continue
        mark(stroke("Waistcoat hem stitch", [point(u0, 0.080, 0.0245), point(u1, 0.080, 0.0245)],
                    0.0024, 3, 4, 1, caps=0), "torso")

    # Central buttoned placket + 3 paper-brass buttons
    mark(stroke("Button placket", [surface(0.0, z, 0.026) for z in (0.55, 0.72, 0.96)],
                0.007, 2, 6, 1), "torso")
    for z in (0.64, 0.77, 0.90):
        mark(oval("Brass waistcoat button", surface(0.0, z, 0.036), (.022, .013, .022), 3, detail=10), "torso")

    # Two neat symmetrical welt pockets centered cleanly on the lower waistcoat front panels
    for sign in (-1, 1):
        ang = sign * 0.47
        p = surface(ang, 0.660, 0.028)
        welt = mark(block("Waistcoat pocket welt", p, (.088, .016, .021), 3, .006), "torso")
        welt.rotation_euler.z = ang
        p_body = surface(ang, 0.624, 0.025)
        pkt = mark(block("Waistcoat pocket", p_body, (.086, .014, .054), 2, .007), "torso")
        pkt.rotation_euler.z = ang

    # Neat back cinch strap with tiny brass buckle
    cinch_pts = [surface(math.pi + a, 0.74, 0.027) for a in (-0.52, -0.25, 0.0, 0.25, 0.52)]
    mark(stroke("Waistcoat back cinch", cinch_pts, [.014, .015, .015, .015, .014], 2, 6, 2, (.45, 1.0)), "torso")
    cb = mark(block("Back cinch buckle", surface(math.pi, 0.74, 0.032), (.042, .014, .034), 3, .006), "torso")
    cb.rotation_euler.z = math.pi

    # Crisp folded cream shirt collar points hugging the neck cleanly inside the V-neck
    for sign in (-1, 1):
        c_pos = surface(sign * 0.25, 1.240, 0.022)
        flap = mark(block("Shirt collar flap", c_pos, (.092, .020, .048), 1, .009), "torso")
        flap.rotation_euler = (.22, sign * .42, sign * .26)

    # Tiny prim ink necktie sitting crisp & flat on the cream shirtfront inside the V-neck
    # Note: vertical stroke along -Z has N along +Y (depth) and B along +X (width), so squash=(0.35, 1.55)!
    knot_pos = surface(0.0, 1.225, 0.028)
    mark(block("Tiny tie knot", knot_pos, (.042, .020, .036), 4, .009), "torso")
    tie_pts = [
        surface(0.0, 1.210, 0.026),
        surface(0.0, 1.135, 0.026),
        surface(0.0, 1.050, 0.026),
        surface(0.0, 1.005, 0.026),
    ]
    mark(stroke("Tiny tie blade", tie_pts, [.016, .024, .030, .005], 4, 8, 2, (.36, 1.48)), "torso")
    # Tiny brass tie pin right across the middle of the tie
    mark(oval("Brass tie pin", surface(0.0, 1.120, 0.038), (.012, .007, .012), 3, detail=8), "torso")


def rubber_stamp():
    """Classic turned wood/brass postmaster rubber stamp held upright in right paw."""
    origin = Vector((-.395, -.285, .915))
    rot = Euler((.14, -.16, .14), 'XYZ')
    xf = Matrix.Translation(origin) @ rot.to_matrix().to_4x4()

    # Turned wooden/paper-brass handle (slightly larger toy scale for strong silhouette read)
    handle_prof = [
        (.040, .042), (.052, .046), (.068, .036), (.090, .025),
        (.130, .023), (.172, .027), (.202, .043), (.228, .054),
        (.254, .054), (.274, .042), (.286, .018),
    ]
    handle = mark(lathe("Stamp handle", [(z, r, r, 0, 0) for z, r in handle_prof], 3, 18, 2), "socket_main")
    handle.data.materials.append(shapes.colors[2])
    for poly in handle.data.polygons:
        ring = poly.index // 18
        if ring in (1, 2, 13, 14):
            poly.material_index = 1
    handle.matrix_world = xf

    # Bevelled paper-brass mount plate
    mount = mark(block("Stamp mount", Vector((0, 0, 0)), (.168, .118, .034), 3, .010), "socket_main")
    mount.matrix_world = xf @ Matrix.Translation((0, 0, .024))

    # Post-red rubber cushion
    cushion = mark(block("Stamp cushion", Vector((0, 0, 0)), (.156, .106, .018), 2, .005), "socket_main")
    cushion.matrix_world = xf @ Matrix.Translation((0, 0, .002))

    # Dark ink-stained rubber die pad on bottom
    die = mark(block("Stamp ink pad", Vector((0, 0, 0)), (.148, .098, .015), 4, .004), "socket_main")
    die.matrix_world = xf @ Matrix.Translation((0, 0, -.012))

    grip = xf @ Vector((0, 0, .120))
    axis = (xf.to_3x3() @ Vector((0, 0, 1))).normalized()
    return grip, axis


def gripping_stamp_fingers(grip, axis):
    """Wrap 3 tapered fingers + thumb around the rubber stamp handle neck."""
    ref = Vector((0, 1, 0)) if abs(axis.y) < 0.9 else Vector((1, 0, 0))
    u = axis.cross(ref).normalized()
    v = axis.cross(u).normalized()
    if u.x > 0:
        u = -u
    if v.y > 0:
        v = -v
    for k in (-1, 0, 1):
        c = grip + axis * (k * 0.026)
        pts = [
            c - u * 0.034 + v * 0.012,
            c + v * 0.034 - u * 0.008,
            c + u * 0.030 + v * 0.020,
            c + u * 0.032 - v * 0.014,
        ]
        mark(stroke("Stamp wrapping finger", pts, [.018, .019, .017, .011], 0, 7, 2, caps=1), "hand_R")
    t_c = grip + axis * 0.036
    t_pts = [
        t_c - u * 0.038 - v * 0.005,
        t_c - u * 0.018 - v * 0.034,
        t_c + u * 0.014 - v * 0.028,
    ]
    mark(stroke("Stamp thumb", t_pts, [.018, .017, .012], 0, 7, 2, caps=1), "hand_R")


def tucked_ledger():
    """Thick hardcover postmaster ledger tucked snugly under the left arm against the waistcoat.
    Angled gently outward so the leather cover, crisp cream pages, and bound spine read clearly from Front & 3/4."""
    center = Vector((.340, -.025, .860))
    rot = Euler((-.14, .18, .22), 'XYZ')
    xf = Matrix.Translation(center) @ rot.to_matrix().to_4x4()

    # Thick cream page block nestled cleanly inside the leather covers
    pages = mark(block("Ledger pages", (0, 0, 0), (.068, .258, .322), 1, .006), "hand_L")
    pages.matrix_world = xf

    # Front & back leather covers in paper-brass (clean flat hardcover boards slightly overhanging pages)
    for sign, label in ((-1, "Ledger inner cover"), (1, "Ledger outer cover")):
        cov = mark(block(label, (0, 0, 0), (.014, .276, .340), 3, .005), "hand_L")
        cov.matrix_world = xf @ Matrix.Translation((sign * 0.038, 0.0, 0.0))

    # Crisp flat-bevelled leather spine flush with the two covers along the front edge (-Y)
    spine = mark(block("Ledger spine", (0, 0, 0), (.088, .024, .340), 3, .009), "hand_L")
    spine.matrix_world = xf @ Matrix.Translation((0.0, -.136, 0.0))

    # 3 subtle post-red raised spine bands across the front spine
    for z in (-.105, 0.0, .105):
        band = mark(block("Ledger spine band", (0, 0, 0), (.092, .028, .014), 2, .004), "hand_L")
        band.matrix_world = xf @ Matrix.Translation((0.0, -.137, z))

    # Post-red bookmark ribbon peeking neatly out the bottom page edge
    rib_pts = [
        xf @ Vector((0.0, .035, -.155)),
        xf @ Vector((0.008, .045, -.208)),
        xf @ Vector((0.014, .030, -.248)),
    ]
    mark(stroke("Ledger ribbon", rib_pts, [.012, .012, .008], 2, 6, 2, (.38, 1.0)), "hand_L")

    # Small post-red corner label/emblem on the outer cover so the book reads unmistakably as a ledger
    lbl = mark(block("Ledger cover label", (0, 0, 0), (.008, .105, .072), 2, .003), "hand_L")
    lbl.matrix_world = xf @ Matrix.Translation((.046, -.015, .065))

    return xf


def quill():
    shapes.PALETTES["quill"] = SPEC["palette"]
    shapes.colors = shapes.palette("quill")

    # Body: prim upright torso
    mark(lathe("Upright coat", [(z, rx, ry, 0, cy) for z, rx, ry, cy in PROFILE], 0, 24, 2), "torso")

    # Crisp cream shirtfront tucked cleanly BEHIND the waistcoat panels so it only shows inside the V-neck
    chest = mark(oval("Pale chest", (0, -.145, 1.11), (.138, .102, .185), 1, detail=10), "torso")
    for v in chest.data.vertices:
        v.co.y *= 1 - 0.12 * max(0, v.co.z) ** 2
    chest.data.update()

    waistcoat_and_tie()
    quill_tail()

    # Legs & burrowing porcupine feet with curved digging claws standing solidly on z = 0
    for side, sign in (("L", 1), ("R", -1)):
        x = sign * 0.165
        mark(oval("Haunch", (x, .0, .26), (.135, .155, .175), 0, sign * .06), "leg_" + side)
        build_feet("quill", mark, side, sign, x=x, y=-.015, z0=0.0, s=1.0)

    # Left arm: cradles the ledger snugly against the left side of the waistcoat
    lxf = tucked_ledger()
    paw_l_pos = lxf @ Vector((.062, -.112, -.085))
    mark(stroke("Left forelimb",
                [(.22, -.01, 1.14), (.38, .04, 1.02), (.455, .01, .89), tuple(paw_l_pos + Vector((.012, .022, .012)))],
                [.098, .086, .074, .062], 0, 10, 2), "arm_L")
    mark(oval("Left paw", paw_l_pos, (.066, .066, .068), 0, .08, 12), "hand_L")
    # Three curved fingers wrapping cleanly around the ledger's front spine edge
    for k in (-1, 0, 1):
        z_off = k * 0.025
        f_pts = [
            lxf @ Vector((.052, -.112, -.085 + z_off)),
            lxf @ Vector((.046, -.154, -.085 + z_off)),
            lxf @ Vector((.004, -.162, -.085 + z_off)),
            lxf @ Vector((-.032, -.150, -.085 + z_off)),
        ]
        mark(stroke("Ledger wrapping finger", f_pts, [.017, .018, .016, .010], 0, 6, 2, caps=1), "hand_L")

    # Right arm: holds the rubber stamp upright and ready
    stamp_grip, stamp_axis = rubber_stamp()
    paw_r_pos = stamp_grip + Vector((.032, .026, -.004))
    mark(stroke("Right forelimb",
                [(-.22, -.01, 1.14), (-.34, -.06, 1.01), (-.39, -.13, .92), tuple(paw_r_pos + Vector((.006, .014, -.004)))],
                [.098, .086, .074, .062], 0, 10, 2), "arm_R")
    mark(oval("Right paw", paw_r_pos, (.068, .065, .068), 0, -.1, 12), "hand_R")
    gripping_stamp_fingers(stamp_grip, stamp_axis)

    # Head: smooth clay toy head, plush cream muzzle, plump velvet nose, big dark eyes
    head = mark(oval("Head", (0, -.04, 1.595), (.342, .305, .312), 0, detail=20), "head")
    for v in head.data.vertices:
        if v.co.z > 0.15:
            v.co.z += 0.03 * (v.co.z - 0.15)
    head.data.update()

    # Small rounded porcupine ears sitting cleanly unobstructed at the sides
    for side, sign in (("L", 1), ("R", -1)):
        mark(oval("Ear", (sign * .292, -.025, 1.725), (.068, .048, .072), 0, sign * .32), "head")
        mark(oval("Ear lining", (sign * .295, -.062, 1.728), (.040, .015, .043), 1, sign * .32, 12), "head")

    # Combed-back slicked quills with cream tips (signature porcupine cue!)
    combed_head_quills()

    # Soft cheeks gently blended beside the cream muzzle
    for sign in (-1, 1):
        mark(oval("Round cheek", (sign * .152, -.190, 1.505), (.130, .100, .106), 0, sign * .08, 16), "head")

    # Big dark tall-oval eyes with crisp white glint + prim attentive ink brows
    for side, sign in (("L", 1), ("R", -1)):
        x = sign * 0.140
        before = set(bpy.context.scene.objects)
        eye(x, -.328, 1.625, 1.10)
        for obj in set(bpy.context.scene.objects) - before:
            mark(obj, "head", ("Glint_" if obj.name.startswith("Eye glint") else "Eye_") + side)
        lift = 0.008 if sign < 0 else 0.0
        mark(stroke("Brow",
                    [(sign * .092, -.322, 1.728 + lift),
                     (sign * .142, -.304, 1.744 + lift),
                     (sign * .194, -.278, 1.724 - lift * .3)],
                    [.009, .016, .006], 4, 8, 3), "head", "Brow_" + side)

    # Soft, slightly blunted plush two-lobe cream porcupine muzzle + chin + plump velvet nose
    for sign in (-1, 1):
        lobe = mark(oval("Cream muzzle", (sign * .076, -.352, 1.500), (.102, .086, .084), 1, detail=12), "head")
        lobe.rotation_euler.y = sign * 0.10
    mark(oval("Chin", (0, -.320, 1.425), (.092, .066, .052), 1, detail=10), "head")
    mark(oval("Velvet nose", (0, -.420, 1.548), (.056, .035, .034), 4, detail=10), "head")

    return SPEC
