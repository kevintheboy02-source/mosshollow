"""Xyla, the dragonfly racer. Unrigged look in the authored approval pose.
Metres-ish authoring units, Z up, face toward -Y; the look stage scales her to 0.50 x Willow."""
import math
import bmesh
import bpy
from mathutils import Vector
import mosshollow_chars as shapes
from mosshollow_chars import eye, lathe, oval, stroke
from mosshollow_town_feet import insect_tarsus
from mosshollow_town_feet_v3 import build_feet

SPEC = {
    "slug": "xyla", "template": "authored", "tier": "SUPPORT",
    "title": "Xyla", "subtitle": "Dragonfly · racer", "silLabel": "Xyla · 16°",
    # 0 violet body, 1 cream muzzle/bib/stripes, 2 neon-lime scarf & bib trim,
    # 3 wing lilac, 4 shared ink
    "palette": ["8160B0", "EFE4D2", "A6D13A", "CFC7E8", "302431"],
    "heightRelativeToWillow": 0.50, "willowHeightMetres": 1.865825,
    "spine": [.34, .62, .94, 1.15, 1.72], "eyeZ": 1.465,
    "bodyObject": "Dragonfly thorax",
    # Shape exception (flying dragonfly): slim athletic thorax relative to big-eyed head.
    "headBodyRange": (1.35, 1.65),
    "heightExcludedChains": ["socket_main"], "footRadius": .115, "silhouetteAngle": 16,
    "arm": [(.20, -.01, 1.03), (.29, -.05, .85), (.28, -.13, .68)],
    "arm_R": [(-.20, -.01, 1.03), (-.33, -.08, .92), (-.35, -.22, .96)],
    "leg": [(.145, .01, .34), (.15, -.02, .21), (.15, -.07, .09)],
    "tailTip": (.42, 1.12, .45), "mouth": (0, -.375, 1.300, .040),
    "sockets": [{"name": "baton", "bone": "hand_R", "position": (-.37, -.255, .97)}],
    "extraBones": [
        {"name": "wing_top_L", "parent": "chest", "head": (0.11, 0.145, 0.985), "tail": (0.58, 0.26, 1.08)},
        {"name": "wing_top_R", "parent": "chest", "head": (-0.11, 0.145, 0.985), "tail": (-0.58, 0.26, 1.08)},
        {"name": "wing_bot_L", "parent": "chest", "head": (0.10, 0.155, 0.860), "tail": (0.54, 0.32, 0.82)},
        {"name": "wing_bot_R", "parent": "chest", "head": (-0.10, 0.155, 0.860), "tail": (-0.54, 0.32, 0.82)},
    ],
}

# z, rx, ry, cy : sleek athletic dragonfly thorax & hips with gentle waist pinch.
PROFILE = [
    (.22, .12, .12, .04),
    (.33, .225, .205, .03),
    (.48, .25, .22, .015),
    (.66, .22, .195, .005),
    (.84, .235, .21, -.005),
    (1.00, .24, .215, -.015),
    (1.13, .175, .16, -.025),
    (1.22, .115, .115, -.03),
]

CLOSE_UP = {
    "Head", "Cream muzzle", "Chin", "Velvet nose",
    "Eye", "Eye glint", "Brow", "Dragonfly thorax", "Haunch", "Racer shank",
    "Left arm", "Right arm", "Racer paw", "Race bib",
    "Forewing_L", "Forewing_R", "Hindwing_L", "Hindwing_R",
}


def mark(obj, role, face=""):
    obj["weight_chain"] = role
    if face:
        obj["face_role"] = face
    if role.startswith("foot_"):
        return obj
    base = obj.name.split(".")[0]
    if base == "Tail segment" and len(obj.data.polygons) > 32:
        reduction = obj.modifiers.new("Support mesh density", "DECIMATE")
        reduction.ratio = .62
    elif base not in CLOSE_UP and len(obj.data.polygons) > 32:
        reduction = obj.modifiers.new("Support mesh density", "DECIMATE")
        reduction.ratio = .30
    return obj


def ring_at(z):
    """Interpolated thorax section (rx, ry, cy) at height z."""
    z = min(max(z, PROFILE[0][0]), PROFILE[-1][0])
    for a, b in zip(PROFILE, PROFILE[1:]):
        if z <= b[0]:
            t = (z - a[0]) / (b[0] - a[0])
            return tuple(a[i] * (1 - t) + b[i] * t for i in (1, 2, 3))
    return PROFILE[-1][1:]


def surface(angle, z, gap):
    rx, ry, cy = ring_at(z)
    return Vector(((rx + gap) * math.sin(angle), cy - (ry + gap) * math.cos(angle), z))


def dragonfly_wings():
    """Four sleek elongated dragonfly wings with clear V-separation, soft thickness and veins."""
    def build_wing(side, upper):
        chain = ("wing_top_" if upper else "wing_bot_") + ("L" if side > 0 else "R")
        if upper:
            # Long slender forewing, angled gently up-out and slightly swept back.
            outline = [
                (.05, -.020), (.20, .035), (.44, .115), (.68, .185), (.86, .210),
                (.93, .175), (.88, .105), (.69, .050), (.43, .005), (.19, -.030),
            ]
            cx, cz = .50, .085
            z0 = .985
            y0 = .145
            sweep = .25
            twist = .22
            thick = .016
        else:
            # Slightly shorter, fuller-bellied hindwing, nearly horizontal so it clears the tail cleanly.
            outline = [
                (.05, .015), (.20, .012), (.42, -.005), (.64, -.020), (.79, -.035),
                (.83, -.075), (.75, -.125), (.55, -.135), (.33, -.105), (.15, -.050),
            ]
            cx, cz = .45, -.052
            z0 = .860
            y0 = .155
            sweep = .30
            twist = .26
            thick = .015

        knots = [Vector((x, 0, z)) for x, z in outline]
        perimeter = shapes.catmull([knots[-1], *knots, knots[0], knots[1]], 2)[2:-3]
        n = len(perimeter)

        def pt(x, z, depth):
            dz = z - cz
            return (
                side * x,
                y0 + sweep * x + .06 * x * x - twist * dz + depth,
                z0 + z,
            )

        verts, faces = [], []
        scales = [.28, .68, .92, 1.0]
        for direction in (-1, 1):
            start = len(verts)
            for t in scales:
                for v in perimeter:
                    d = direction * (.004 + thick * (1 - t * t) ** .75)
                    verts.append(pt(cx + (v.x - cx) * t, cz + (v.z - cz) * t, d))
            faces.append(tuple(start + j for j in range(n)))
            for k in range(len(scales) - 1):
                for j in range(n):
                    a = start + k * n + j
                    b = start + k * n + (j + 1) % n
                    faces.append((a, b, b + n, a + n))
        rim = (len(scales) - 1) * n
        step = len(scales) * n
        for j in range(n):
            a = rim + j
            b = rim + (j + 1) % n
            faces.append((a, b, b + step, a + step))

        label = ("Forewing" if upper else "Hindwing") + ("_L" if side > 0 else "_R")
        obj = mark(shapes.mesh(label, verts, faces, 3), chain)
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(obj.data)
        bm.free()

        # Crisp violet leading-edge spar & subtle mid-vein so lilac wings read cleanly on white.
        if upper:
            spar = [pt(.08, .005, 0), pt(.36, .092, 0), pt(.67, .176, 0), pt(.87, .198, 0)]
            mid = [pt(.12, -.012, 0), pt(.44, .055, 0), pt(.76, .118, 0)]
            stigma_c = pt(.76, .184, 0)
            stigma_rot = (twist, -side * .22, side * .25)
            root_pos, root_rad = (side * .105, .145, .975), (.052, .048, .048)
        else:
            spar = [pt(.08, .012, 0), pt(.34, .002, 0), pt(.60, -.016, 0), pt(.78, -.040, 0)]
            mid = [pt(.12, -.015, 0), pt(.38, -.055, 0), pt(.66, -.085, 0)]
            stigma_c = pt(.68, -.032, 0)
            stigma_rot = (twist, side * .06, side * .30)
            root_pos, root_rad = (side * .100, .155, .860), (.048, .045, .045)

        mark(oval("Wing root", root_pos, root_rad, 0, detail=12), chain)
        mark(stroke("Wing spar", spar, [.016, .014, .011, .008], 0, 6, 2), chain)
        mark(stroke("Wing vein", mid, [.009, .007, .004], 0, 6, 2), chain)
        patch = mark(oval("Wing tip mark", stigma_c, (.044, .014, .016), 2, detail=10), chain)
        patch.rotation_euler = stigma_rot

    for side in (-1, 1):
        build_wing(side, True)
        build_wing(side, False)


def dragonfly_tail():
    """Long clearly segmented dragonfly tail curving gently back and out to her left (+X)."""
    spine = [
        Vector((0.00, .14, .39)),
        Vector((0.04, .34, .34)),
        Vector((0.12, .55, .32)),
        Vector((0.22, .75, .34)),
        Vector((0.33, .95, .38)),
        Vector((0.42, 1.12, .45)),
    ]
    mark(stroke("Tail core", spine, [.095, .072, .060, .052, .048, .042], 0, 10, 3), "tail")

    seg_radii = [
        (.096, .112, .090),
        (.084, .112, .078),
        (.076, .112, .070),
        (.070, .110, .064),
        (.066, .106, .060),
        (.072, .105, .066),
    ]
    for i, (p, sz) in enumerate(zip(spine, seg_radii)):
        a = spine[max(0, i - 1)]
        b = spine[min(len(spine) - 1, i + 1)]
        d = (b - a).normalized()
        quat = d.to_track_quat("Y", "Z")
        seg = mark(oval("Tail segment", p, sz, 0, detail=16), "tail")
        seg.rotation_euler = quat.to_euler()
        if i > 0:
            mid = spine[i - 1].lerp(p, .58 if i == 1 else .50)
            band_r = (sz[0] * 1.03, .035, sz[2] * 1.03)
            band = mark(oval("Tail band", mid, band_r, 1 if i % 2 else 3, detail=12), "tail")
            band.rotation_euler = quat.to_euler()

    # Soft twin rounded dragonfly tail clasps aligned with the tip tangent.
    tip = spine[-1]
    t_dir = (spine[-1] - spine[-2]).normalized()
    side_v = t_dir.cross(Vector((0, 0, 1))).normalized()
    up_v = side_v.cross(t_dir).normalized()
    for sign in (-1, 1):
        mark(stroke("Tail clasp", [
            tip + t_dir * .055 + side_v * (sign * .020) + up_v * .006,
            tip + t_dir * .120 + side_v * (sign * .038) + up_v * .020,
            tip + t_dir * .165 + side_v * (sign * .028) + up_v * .032,
        ], [.018, .014, .006], 0, 6, 2), "tail")


def racing_scarf():
    """Chunky neon-lime racing scarf around the neck with breezy trailing tails above the wing."""
    for z, rx, ry, tilt in ((1.115, .206, .188, .07), (1.175, .196, .180, -.06)):
        mark(oval("Scarf wrap", (0, -.025, z), (rx, ry, .062), 2, tilt, detail=20), "torso")
    mark(oval("Scarf knot", (.16, .025, 1.145), (.065, .060, .062), 2, detail=12), "torso")

    # Swept clearly above the left forewing root so Back & Silhouette views stay crisp.
    tail_a = [
        (.17, .05, 1.15), (.28, .17, 1.22), (.39, .33, 1.28),
        (.47, .49, 1.30), (.52, .62, 1.27),
    ]
    tail_b = [
        (.16, .06, 1.12), (.25, .19, 1.14), (.32, .34, 1.16),
        (.36, .47, 1.15),
    ]
    mark(stroke("Racing scarf tail", tail_a, [.036, .054, .060, .056, .050], 2, 10, 3, (1, .28)), "torso")
    mark(stroke("Racing scarf tail", tail_b, [.030, .044, .048, .042], 2, 10, 3, (1, .28)), "torso")
    mark(stroke("Scarf stripe", [(.46, .49, 1.335), (.475, .49, 1.265)], .010, 1, 6, 1), "torso")
    mark(stroke("Scarf stripe", [(.32, .37, 1.185), (.33, .37, 1.135)], .009, 1, 6, 1), "torso")
    for j in range(4):
        dz = (j - 1.5) * .020
        mark(stroke("Scarf fringe", [
            (.52, .62, 1.27 + dz), (.54, .68, 1.26 + dz),
        ], [.007, .003], 2, 5, 1), "torso")


def race_bib():
    """Compact cream race bib on the chest with neon-lime stitched hem, back tie, and bold '7'."""
    u_vals = [j / 8 for j in range(-8, 9)]
    z_vals = [.61, .675, .745, .815, .88, .945]
    half_a = .60

    def bib_pt(u, z, extra=0.0):
        return surface(u * half_a, z, .016 + extra)

    verts = [bib_pt(u, z) for z in z_vals for u in u_vals]
    w = len(u_vals)
    faces = [
        (r * w + j, r * w + j + 1, (r + 1) * w + j + 1, (r + 1) * w + j)
        for r in range(len(z_vals) - 1) for j in range(w - 1)
    ]
    bib = mark(shapes.mesh("Race bib", verts, faces, 1), "torso")
    bm = bmesh.new()
    bm.from_mesh(bib.data)
    for f in bm.faces:
        if f.normal.y > 0:
            f.normal_flip()
    bm.to_mesh(bib.data)
    bm.free()
    mod = bib.modifiers.new("Bib cloth", "SOLIDIFY")
    mod.thickness = .012
    mod.offset = -1.0

    # Neon-lime rolled border trim around the bib perimeter.
    top_e = [bib_pt(u, z_vals[-1], .004) for u in u_vals]
    bot_e = [bib_pt(u, z_vals[0], .004) for u in u_vals]
    left_e = [bib_pt(1.0, z, .004) for z in z_vals]
    right_e = [bib_pt(-1.0, z, .004) for z in z_vals]
    for pts in (top_e, bot_e, left_e, right_e):
        mark(stroke("Bib trim", pts, .009, 2, 6, 1), "torso")

    # Waist strap starts at the bib side edges and wraps AROUND THE BACK only (never crosses the '7').
    back_angles = [half_a + (2 * math.pi - 2 * half_a) * j / 24 for j in range(25)]
    cord_pts = [surface(a, .775, .014) for a in back_angles]
    mark(stroke("Bib waist strap", cord_pts, .0095, 2, 6, 1), "torso")
    # Small neat knot at the center back of the waist strap.
    knot_p = surface(math.pi, .775, .022)
    mark(oval("Bib tie knot", knot_p, (.024, .018, .020), 2, detail=8), "torso")
    for sign in (-1, 1):
        mark(stroke("Bib tie end", [
            knot_p,
            knot_p + Vector((sign * .040, .012, -.028)),
            knot_p + Vector((sign * .055, .016, -.072)),
        ], [.009, .008, .004], 2, 5, 2), "torso")

    # Bold painted racing numeral '7' sitting cleanly proud of the cream bib front (extra=.016).
    top_bar = [
        bib_pt(-.46, .882, .016),
        bib_pt(-.12, .886, .016),
        bib_pt(.22, .886, .016),
        bib_pt(.46, .882, .016),
    ]
    diag_leg = [
        bib_pt(.44, .878, .016),
        bib_pt(.28, .820, .016),
        bib_pt(.12, .765, .016),
        bib_pt(-.02, .712, .016),
        bib_pt(-.16, .664, .017),
    ]
    cross_bar = [
        bib_pt(-.04, .776, .016),
        bib_pt(.16, .776, .016),
        bib_pt(.35, .776, .016),
    ]
    for pts in (top_bar, diag_leg, cross_bar):
        mark(stroke("Bib number", pts, .017, 4, 8, 2, (1, .45)), "torso")


def relay_baton():
    """Bold neon-lime racing relay baton angled cleanly outward in the right paw."""
    bot = Vector((-.31, -.26, .82))
    top = Vector((-.46, -.25, 1.15))
    d = (top - bot).normalized()
    length = (top - bot).length
    grip = bot + d * (length * .44)

    mark(stroke("Baton barrel", [bot, top], [.029, .029], 2, 12, 1), "socket_main")
    for t in (.18, .80):
        p0 = bot + d * (length * (t - .065))
        p1 = bot + d * (length * (t + .065))
        mark(stroke("Baton stripe", [p0, p1], [.032, .032], 1, 10, 1), "socket_main")
    mark(stroke("Baton ring", [bot + d * (length * .67), bot + d * (length * .71)], [.031, .031], 4, 10, 1), "socket_main")
    for p in (bot, top):
        mark(oval("Baton cap", p, (.030, .030, .030), 4, detail=10), "socket_main")
    return grip, d


def gripping_fingers(grip, d):
    ref = Vector((0, 0, 1)) if abs(d.z) < .9 else Vector((1, 0, 0))
    u = d.cross(ref).normalized()
    v = d.cross(u).normalized()
    for k in (-1, 0, 1):
        c = grip + d * (k * .028)
        pts = [c + (u * math.cos(t) + v * math.sin(t)) * .038 for t in (-.4, .6, 1.6, 2.5)]
        mark(stroke("Wrapping finger", pts, [.018, .020, .018, .011], 0, 8, 2, caps=2), "hand_R")


def xyla():
    shapes.PALETTES["xyla"] = SPEC["palette"]
    shapes.colors = shapes.palette("xyla")

    # Sleek athletic violet thorax/body
    mark(lathe("Dragonfly thorax", [(z, rx, ry, 0, cy) for z, rx, ry, cy in PROFILE], 0, 24, 2), "torso")

    # Legs & slender dragonfly tarsus feet
    for side, sign in (("L", 1), ("R", -1)):
        x = sign * .148
        mark(oval("Haunch", (x, .01, .28), (.115, .130, .140), 0, sign * .08), "leg_" + side)
        mark(stroke("Racer shank", [(x, .01, .33), (x, -.02, .21), (x, -.045, .135)],
                    [.088, .072, .055], 0, 10, 2), "leg_" + side)
        build_feet("xyla", mark, side, sign, x=sign * .148, y=-.015, z0=0.0, s=1.0)

    # Wings, long segmented tail, racing scarf, race bib
    dragonfly_wings()
    dragonfly_tail()
    racing_scarf()
    race_bib()

    # Tapered tube arms sinking cleanly into shoulders
    mark(stroke("Left arm", [(.19, -.01, 1.03), (.27, -.04, .89), (.29, -.09, .76), (.28, -.13, .68)],
                [.080, .070, .059, .051], 0, 12, 3), "arm_L")
    mark(oval("Racer paw", (.28, -.145, .655), (.062, .058, .060), 0, .08, detail=14), "hand_L")
    for k in (-1, 0, 1):
        mark(oval("Knuckle", (.28 + k * .028, -.195, .640), (.020, .019, .021), 0, detail=8), "hand_L")

    mark(stroke("Right arm", [(-.19, -.01, 1.03), (-.30, -.06, .95), (-.35, -.13, .91), (-.35, -.22, .96)],
                [.080, .070, .060, .053], 0, 12, 3), "arm_R")
    grip, d = relay_baton()
    mark(oval("Racer paw", grip + Vector((.026, .028, -.004)), (.062, .058, .060), 0, -.08, detail=14), "hand_R")
    gripping_fingers(grip, d)

    # Head: smooth round violet dragonfly head with huge round dark eyes & soft cream muzzle.
    head = mark(oval("Head", (0, -.035, 1.430), (.378, .315, .298), 0, detail=20), "head")
    for v in head.data.vertices:
        if v.co.z < 0:
            v.co.x *= 1 + .12 * v.co.z
    head.data.update()

    # Soft, single-piece rounded cream muzzle + chin.
    muzzle = mark(oval("Cream muzzle", (0, -.280, 1.330), (.168, .112, .088), 1, detail=16), "head")
    for v in muzzle.data.vertices:
        if v.co.y < 0:
            v.co.y *= 1 - .14 * math.exp(-(v.co.x / .35) ** 2)
    muzzle.data.update()
    mark(oval("Chin", (0, -.275, 1.262), (.092, .064, .048), 1, detail=12), "head")
    mark(oval("Velvet nose", (0, -.376, 1.366), (.030, .020, .018), 4, detail=12), "head")

    # Subtle short curved dragonfly antennae on the upper forehead.
    for sign in (-1, 1):
        mark(stroke("Feeler", [
            (sign * .100, -.150, 1.668),
            (sign * .152, -.200, 1.716),
            (sign * .195, -.225, 1.720),
        ], [.016, .011, .006], 0, 8, 2), "head")
        mark(oval("Feeler tip", (sign * .198, -.227, 1.720), (.013, .013, .013), 2, detail=8), "head")

    # Huge round dragonfly eyes seated snugly on the curved violet head + matching glints + bright eager brows.
    for side, sign in (("L", 1), ("R", -1)):
        ex, ey, ez = sign * .182, -.288, 1.468
        rot_z = sign * .32
        before = set(bpy.context.scene.objects)
        eye(ex, ey, ez, 1.62)
        for obj in set(bpy.context.scene.objects) - before:
            is_glint = obj.name.startswith("Eye glint")
            mark(obj, "head", ("Glint_" if is_glint else "Eye_") + side)
            if not is_glint:
                obj.scale.x *= 1.24
                obj.scale.y *= 1.05
                obj.scale.z *= 1.06
                obj.rotation_euler.z = rot_z
            else:
                # Place glint cleanly on the upper-left (-X in camera view) front surface of each rotated eye.
                # Eye semi-axes after scale: rx ~ .094, ry ~ .046, rz ~ .108
                lx, ly, lz = -.028, -.044, .042
                ca, sa = math.cos(rot_z), math.sin(rot_z)
                obj.location = (
                    ex + lx * ca - ly * sa,
                    ey + lx * sa + ly * ca,
                    ez + lz,
                )
                obj.scale *= 1.22
                obj.rotation_euler.z = rot_z
        # Friendly, upbeat, eager racer brows (inner tip lifted softly, never stern).
        mark(stroke("Brow", [
            (sign * .102, -.328, 1.602),
            (sign * .176, -.300, 1.622),
            (sign * .256, -.245, 1.592),
        ], [.010, .018, .007], 4, 8, 3), "head", "Brow_" + side)

    return SPEC
