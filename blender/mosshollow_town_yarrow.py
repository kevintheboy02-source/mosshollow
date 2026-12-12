"""Yarrow, Mosshollow Town herbalist and healer (deer). Unrigged look in the authored approval pose.
Metres-ish authoring units, Z up, face toward -Y; the look stage scales her to 1.60 x Willow."""
import math
import bpy
from mathutils import Vector
import mosshollow_chars as shapes
from mosshollow_chars import eye, lathe, oval, stroke
from mosshollow_town_feet import clay_mat, cloven_hoof
from mosshollow_town_feet_v3 import build_feet

SPEC = {
    "slug": "yarrow", "template": "authored", "tier": "SUPPORT",
    "title": "Yarrow", "subtitle": "Deer · herbalist and healer", "silLabel": "Yarrow · 32°",
    # 0 fawn, 1 cream, 2 spring-olive shawl & herbs, 3 wicker basket/antlers/pestle, 4 ink, 5 pink flowers
    "palette": ["B07F55", "F1E1C8", "A3B86C", "C29A5E", "302431", "E7A6B8"],
    "heightRelativeToWillow": 1.60, "willowHeightMetres": 1.865825,
    "spine": [.85, 1.20, 1.56, 1.98, 2.66], "eyeZ": 2.365,
    "headObject": "Head", "bodyObject": "Doe coat",
    # Shape exception (BATCH_BRIEFS): tall graceful deer with long legs, long neck, and antlers.
    "headFractionRange": (.20, .27),
    "hipRange": (.26, .33),
    "heightExcludedChains": ["socket_main"], "footRadius": .118, "silhouetteAngle": 32,
    "arm": [(.21, -.01, 1.54), (.36, -.04, 1.32), (.425, -.13, 1.14)],
    "arm_R": [(-.21, -.01, 1.54), (-.36, -.05, 1.32), (-.355, -.25, 1.29)],
    "leg": [(.138, .02, .85), (.138, .055, .49), (.138, -.02, .13)],
    "tailTip": (0, .61, 1.18), "mouth": (0, -.495, 2.135, .048),
    "sockets": [
        {"name": "herb_basket", "bone": "hand_L", "position": (.44, -.13, 1.14)},
        {"name": "mortar_pestle", "bone": "hand_R", "position": (-.365, -.31, 1.31)},
    ],
}

# z, rx, ry, cy : slender graceful doe torso rising continuously into a tapered curved neck.
PROFILE = [
    (.70, .16, .155, .035),
    (.83, .275, .252, .030),
    (1.00, .295, .265, .020),
    (1.20, .262, .232, .005),
    (1.38, .235, .208, -.008),
    (1.55, .225, .198, -.018),
    (1.68, .140, .138, -.036),
    (1.86, .105, .112, -.068),
    (2.04, .101, .109, -.092),
    (2.16, .099, .107, -.102),
]

HEAD_CENTER = Vector((0.0, -.105, 2.32))
HEAD_RADII = Vector((.345, .315, .340))

CLOSE_UP = {
    "Head", "Cream muzzle", "Chin", "Pale chest", "Cream throat", "Velvet nose",
    "Eye", "Eye glint", "Brow",
    "Doe coat", "Haunch", "Deer leg", "Fetlock cuff",
    "Basket arm", "Mortar arm", "Deer paw", "Deer ear",
    "Tail outer", "Tail flash", "Spring-olive shawl",
    "Antler beam", "Antler tine", "Herb basket", "Basket handle", "Basket weave",
    "Mortar bowl", "Wooden pestle", "Mortar band", "Crown flower", "Basket flower",
}


def mark(obj, role, face=""):
    obj["weight_chain"] = role
    if face:
        obj["face_role"] = face
    if not role.startswith("foot_") and obj.name.split(".")[0] not in CLOSE_UP and len(obj.data.polygons) > 32:
        reduction = obj.modifiers.new("Support mesh density", "DECIMATE")
        reduction.ratio = .25
    return obj


def ring_at(z):
    """Interpolated body section (rx, ry, cy) at height z."""
    z = min(max(z, PROFILE[0][0]), PROFILE[-1][0])
    for a, b in zip(PROFILE, PROFILE[1:]):
        if z <= b[0]:
            t = (z - a[0]) / (b[0] - a[0])
            return tuple(a[i] * (1 - t) + b[i] * t for i in (1, 2, 3))
    return PROFILE[-1][1:]


def on_head(direction, gap=0.0):
    """Point on the Head ellipsoid surface along unit direction, plus radial gap."""
    d = direction.normalized()
    denom = math.sqrt((d.x / HEAD_RADII.x) ** 2 + (d.y / HEAD_RADII.y) ** 2 + (d.z / HEAD_RADII.z) ** 2)
    p = HEAD_CENTER + d * (1.0 / denom)
    rel_z = (p.z - HEAD_CENTER.z) / HEAD_RADII.z
    if rel_z > .2:
        p.z += .04 * (rel_z - .2) * HEAD_RADII.z
    return p + d * gap


def flower(name, center, normal, radius, chain):
    """Plump rounded 5-petal matte-clay blossom in pink [5] with a cream [1] center."""
    n = normal.normalized()
    ref = Vector((0, 0, 1)) if abs(n.z) < .85 else Vector((1, 0, 0))
    u = n.cross(ref).normalized()
    v = n.cross(u).normalized()
    segs = 15
    rings = [(.0, .38), (.45, .36), (.92, .14), (.0, -.16)]
    verts = []
    for t, h in rings:
        for j in range(segs):
            a = j * 2 * math.pi / segs
            # Wide rounded petals with crisp clefts between them (not pointy stars).
            lobe = .62 + .46 * (abs(math.sin(2.5 * a)) ** .55)
            r = radius * t * (1.0 if t < .3 else lobe)
            verts.append(center + (u * math.cos(a) + v * math.sin(a)) * r + n * (radius * h))
    faces = []
    for k in range(len(rings) - 1):
        for j in range(segs):
            a = k * segs + j
            b = k * segs + (j + 1) % segs
            faces.append((a, b, b + segs, a + segs))
    blossom = mark(shapes.mesh(name, verts, faces, 5), chain)
    blossom.data.materials.append(shapes.colors[1])
    for f in blossom.data.polygons:
        f.material_index = int(f.index < segs)
    return blossom


def spring_shawl():
    """Spring-olive woven shawl draped cleanly over shoulders and chest, with cream/wicker border & clasp."""
    sides = 16
    rows = [0, .18, .44, .74, .87, .94, 1.0]

    def cloth(angle, t):
        front = (1 + math.cos(angle)) * .5
        back = (1 - math.cos(angle)) * .5
        side = abs(math.sin(angle))
        drop = .37 + .11 * front + .09 * back - .04 * side
        z = 1.675 - drop * t + .008 * math.sin(3 * angle) * t
        rx, ry, cy = ring_at(z)
        shoulder_flair = .065 * side * math.sin(math.pi * min(1.0, t * 1.15))
        front_clear = .028 * front * (1.0 - .3 * (1.0 - t) ** 2)
        gap = .024 + .032 * t + shoulder_flair + front_clear
        return Vector(((rx + gap) * math.sin(angle), cy - (ry + gap) * math.cos(angle), z))

    verts = [cloth(j * 2 * math.pi / sides, t) for t in rows for j in range(sides)]
    faces = [
        (r * sides + j, (r + 1) * sides + j, (r + 1) * sides + (j + 1) % sides, r * sides + (j + 1) % sides)
        for r in range(len(rows) - 1) for j in range(sides)
    ]
    shawl = mark(shapes.mesh("Spring-olive shawl", verts, faces, 2), "torso")
    shawl.data.materials.append(shapes.colors[3])
    shawl.data.materials.append(shapes.colors[1])
    for f in shawl.data.polygons:
        row = f.index // sides
        f.material_index = 1 if row == 4 else (2 if row == 3 else 0)
    mod = shawl.modifiers.new("Shawl thickness", "SOLIDIFY")
    mod.thickness = .016
    collar_pts = [cloth(j * 2 * math.pi / 18, .02) for j in range(19)]
    mark(stroke("Shawl collar", collar_pts, .028, 2, 6, 1, caps=1), "torso")
    clasp = cloth(0, .30) + Vector((0, -.018, 0))
    mark(oval("Shawl clasp", clasp, (.040, .022, .040), 3, detail=10), "torso")
    mark(oval("Clasp pin", clasp + Vector((0, -.014, 0)), (.018, .012, .018), 1, detail=8), "torso")
    for sign in (-1, 1):
        mark(stroke("Shawl tie", [
            clasp + Vector((sign * .012, -.008, -.018)),
            clasp + Vector((sign * .030, -.020, -.085)),
            clasp + Vector((sign * .026, -.024, -.150)),
        ], [.015, .013, .007], 2, 5, 2, (1, .55), caps=1), "torso")
    for j in range(14):
        a = j * 2 * math.pi / 14
        p = cloth(a, 1.0)
        length = .050 - .014 * abs(math.sin(a))
        mark(stroke("Shawl fringe", [p, p + Vector((.006 * math.sin(a), -.006 * math.cos(a), -length))],
                    [.010, .007], 3, 4, 1, caps=1), "torso")


def antlers_and_crown():
    """Small branching deer antlers in warm wicker [3] wreathed with a snug flower crown."""
    for sign in (-1, 1):
        beam = [
            (sign * .10, -.06, 2.57),
            (sign * .16, -.03, 2.71),
            (sign * .23, .01, 2.85),
            (sign * .26, .04, 2.98),
        ]
        mark(stroke("Antler beam", beam, [.031, .026, .021, .013], 3, 6, 1, caps=1), "head")
        brow_tine = [
            (sign * .165, -.03, 2.72),
            (sign * .145, -.10, 2.80),
            (sign * .12, -.155, 2.87),
        ]
        mark(stroke("Antler tine", brow_tine, [.020, .016, .010], 3, 5, 1, caps=1), "head")
        outer_tine = [
            (sign * .22, .005, 2.83),
            (sign * .30, .015, 2.89),
            (sign * .35, .025, 2.95),
        ]
        mark(stroke("Antler tine", outer_tine, [.019, .015, .010], 3, 5, 1, caps=1), "head")

    def crown_point(deg, gap=0.0):
        a = math.radians(deg)
        elev = math.radians(46.0 - 4.0 * math.cos(a))
        d = Vector((math.sin(a) * math.cos(elev), -math.cos(a) * math.cos(elev), math.sin(elev)))
        return on_head(d, gap), d

    vine_pts = [crown_point(j * 360.0 / 20, .006)[0] for j in range(21)]
    mark(stroke("Crown vine", vine_pts, .016, 2, 5, 1, caps=1), "head")

    for deg in (-140, -90, -35, 35, 90, 140):
        p, d = crown_point(deg, .012)
        leaf = mark(oval("Crown leaf", p, (.034, .018, .011), 2, detail=6), "head")
        leaf.rotation_euler = d.to_track_quat("Z", "Y").to_euler()

    for deg, rad in ((-56, .050), (-20, .057), (14, .052), (50, .050), (112, .044), (-112, .044)):
        p, d = crown_point(deg, .015)
        flower("Crown flower", p, d, rad, "head")


def herb_basket(hand_pos):
    """Wicker herb basket hanging cleanly from Yarrow's left hand, overflowing with herbs and blooms."""
    cx, cy = hand_pos.x + .055, hand_pos.y - .01
    z_top = hand_pos.z - .162
    z_bot = z_top - .240
    rings = [
        (z_bot, .095, .085, cx, cy),
        (z_bot + .025, .140, .120, cx, cy),
        (z_bot + .10, .170, .145, cx, cy),
        (z_bot + .19, .190, .160, cx, cy),
        (z_top, .200, .168, cx, cy),
        (z_top - .01, .172, .142, cx, cy),
        (z_bot + .04, .118, .098, cx, cy),
    ]
    mark(lathe("Herb basket", rings, 3, 16, 1), "socket_main")
    for z_band, rx, ry, r_tube in [
        (z_top, .203, .171, .016),
        (z_bot + .145, .182, .155, .0095),
        (z_bot + .072, .160, .136, .0095),
    ]:
        pts = [(cx + rx * math.sin(j * 2 * math.pi / 14), cy - ry * math.cos(j * 2 * math.pi / 14), z_band)
               for j in range(15)]
        mark(stroke("Basket weave", pts, r_tube, 3, 4, 1, caps=0), "socket_main")
    handle = [
        (cx, cy + .155, z_top - .01),
        (cx - .01, cy + .125, z_top + .125),
        (hand_pos.x, hand_pos.y, hand_pos.z + .004),
        (cx - .01, cy - .125, z_top + .125),
        (cx, cy - .155, z_top - .01),
    ]
    mark(stroke("Basket handle", handle, [.016, .017, .018, .017, .016], 3, 5, 1, caps=1), "socket_main")

    mark(oval("Herb mound", (cx, cy, z_top - .012), (.160, .130, .064), 2, detail=10), "socket_main")
    sprigs = [
        ((-.06, -.05, .02), (-.12, -.11, .125)),
        ((.05, -.06, .02), (.13, -.12, .135)),
        ((.00, -.07, .03), (.01, -.13, .105)),
        ((-.08, .03, .02), (-.15, .07, .115)),
        ((.08, .04, .02), (.15, .09, .125)),
        ((.02, .06, .03), (.04, .12, .135)),
    ]
    for (dx0, dy0, dz0), (dx1, dy1, dz1) in sprigs:
        p0 = Vector((cx + dx0, cy + dy0, z_top + dz0))
        p1 = Vector((cx + dx1, cy + dy1, z_top + dz1))
        mid = p0.lerp(p1, .52) + Vector((0, 0, .025))
        mark(stroke("Herb sprig", [p0, mid, p1], [.014, .024, .010], 2, 5, 1, (1.5, .55), caps=1), "socket_main")
    flower("Basket flower", Vector((cx - .055, cy - .085, z_top + .062)), Vector((-.4, -.8, .6)), .046, "socket_main")
    flower("Basket flower", Vector((cx + .075, cy - .055, z_top + .072)), Vector((.5, -.6, .7)), .044, "socket_main")


def mortar_and_pestle(hand_pos):
    """Small cream ceramic mortar with wooden wicker pestle held securely in Yarrow's right paw."""
    cx, cy, cz = hand_pos.x - .018, hand_pos.y - .060, hand_pos.z + .022
    rings = [
        (cz - .072, .058, .058, cx, cy),
        (cz - .060, .076, .076, cx, cy),
        (cz - .015, .102, .102, cx, cy),
        (cz + .046, .108, .108, cx, cy),
        (cz + .062, .114, .114, cx, cy),
        (cz + .062, .086, .086, cx, cy),
        (cz - .015, .070, .070, cx, cy),
        (cz - .042, .040, .040, cx, cy),
    ]
    mark(lathe("Mortar bowl", rings, 1, 14, 1), "hand_R")
    ring_pts = [(cx + .108 * math.sin(j * 2 * math.pi / 12), cy - .108 * math.cos(j * 2 * math.pi / 12), cz + .020)
                for j in range(13)]
    mark(stroke("Mortar band", ring_pts, .010, 3, 4, 1, caps=0), "hand_R")
    mark(oval("Crushed herbs", (cx, cy, cz + .018), (.072, .072, .032), 2, detail=8), "hand_R")
    p_bot = Vector((cx + .014, cy + .005, cz - .010))
    p_mid = Vector((cx - .046, cy - .018, cz + .095))
    p_top = Vector((cx - .112, cy - .034, cz + .208))
    mark(stroke("Wooden pestle", [p_bot, p_mid, p_top], [.032, .021, .029], 3, 5, 1, caps=1), "hand_R")
    return Vector((cx, cy, cz))


def yarrow():
    shapes.PALETTES["yarrow"] = SPEC["palette"]
    shapes.colors = shapes.palette("yarrow")

    # Continuous graceful doe body + slender curved neck.
    mark(lathe("Doe coat", [(z, rx, ry, 0, cy) for z, rx, ry, cy in PROFILE], 0, 18, 2), "torso")

    # Smooth cream lower belly + continuous cream throat up her graceful neck.
    chest = mark(oval("Pale chest", (0, -.162, 1.11), (.172, .092, .295), 1, detail=10), "torso")
    for v in chest.data.vertices:
        v.co.x *= 1 - .22 * max(0.0, v.co.z)
    chest.data.update()
    throat = mark(oval("Cream throat", (0, -.126, 1.87), (.068, .062, .235), 1, detail=16), "torso")
    throat.rotation_euler.x = -.19

    # Perky upturned deer tail: fawn upper cap over a bright cream underside ("white tail flash").
    t_outer = mark(oval("Tail outer", (0, .385, 1.095), (.084, .054, .172), 0, detail=14), "tail")
    t_outer.rotation_euler.x = -.88
    for v in t_outer.data.vertices:
        top = max(0.0, v.co.z)
        v.co.x *= 1 - .42 * top
    t_outer.data.update()

    t_flash = mark(oval("Tail flash", (0, .412, 1.045), (.092, .050, .162), 1, detail=14), "tail")
    t_flash.rotation_euler.x = -.88
    for v in t_flash.data.vertices:
        top = max(0.0, v.co.z)
        v.co.x *= 1 - .38 * top
    t_flash.data.update()

    # Long graceful deer legs smoothly integrated from soft haunches into cloven hooves.
    hoof_mat = clay_mat("yarrow", "hoof", "6B4A38")
    for side, sign in (("L", 1), ("R", -1)):
        x = sign * .138
        mark(oval("Haunch", (x * .94, .026, .825), (.138, .162, .210), 0, sign * .04, 14), "leg_" + side)
        mark(stroke("Deer leg", [
            (x * .97, .026, .86),
            (x * 1.02, .050, .63),
            (x * 1.02, .046, .43),
            (x, .005, .24),
            (x, -.025, .110),
        ], [.118, .095, .081, .072, .067], 0, 8, 2, caps=1), "leg_" + side)
        build_feet("yarrow", mark, side, sign, x=x, y=-.015, z0=0.0, s=1.0)

    # Spring-olive shawl over shoulders & chest.
    spring_shawl()

    # Arms: graceful tapered tubes sinking into the shoulders under the shawl.
    hand_l = Vector((.425, -.13, 1.14))
    mark(stroke("Basket arm", [
        (.20, -.01, 1.54), (.32, -.03, 1.40), (.39, -.07, 1.25), hand_l,
    ], [.084, .074, .064, .056], 0, 8, 2, caps=1), "arm_L")
    mark(oval("Deer paw", hand_l + Vector((-.018, .012, .006)), (.064, .062, .066), 0, .08, 12), "hand_L")
    for k in (-1, 0, 1):
        dy = k * .026
        mark(stroke("Basket finger", [
            (hand_l.x - .025, hand_l.y + dy, hand_l.z + .020),
            (hand_l.x + .024, hand_l.y + dy, hand_l.z + .026),
            (hand_l.x + .034, hand_l.y + dy, hand_l.z - .008),
            (hand_l.x + .004, hand_l.y + dy, hand_l.z - .024),
        ], [.016, .018, .016, .011], 0, 6, 1, caps=1), "hand_L")
    herb_basket(hand_l)

    hand_r = Vector((-.355, -.25, 1.29))
    mark(stroke("Mortar arm", [
        (-.20, -.01, 1.54), (-.33, -.04, 1.39), (-.38, -.13, 1.29), hand_r,
    ], [.084, .074, .064, .056], 0, 8, 2, caps=1), "arm_R")
    mortar_c = mortar_and_pestle(hand_r)
    mark(oval("Deer paw", hand_r + Vector((.014, .028, -.024)), (.066, .064, .064), 0, -.1, 12), "hand_R")
    for k in (-1, 0, 1):
        dz = k * .026 - .015
        mark(stroke("Mortar finger", [
            (hand_r.x + .005, hand_r.y + .012, mortar_c.z + dz),
            (mortar_c.x - .100, mortar_c.y - .012, mortar_c.z + dz - .008),
            (mortar_c.x - .082, mortar_c.y - .085, mortar_c.z + dz - .004),
            (mortar_c.x - .022, mortar_c.y - .108, mortar_c.z + dz + .004),
        ], [.017, .018, .016, .010], 0, 6, 1, caps=1), "hand_R")

    # Head: soft, gentle doe skull atop the long graceful neck.
    head = mark(oval("Head", tuple(HEAD_CENTER), tuple(HEAD_RADII), 0, detail=18), "head")
    for v in head.data.vertices:
        if v.co.z < 0:
            v.co.x *= 1 + .08 * v.co.z
        if v.co.z > .2:
            v.co.z += .04 * (v.co.z - .2)
    head.data.update()

    # Large, expressive leaf-shaped deer ears sweeping clearly out below the antlers.
    for side, sign in (("L", 1), ("R", -1)):
        ear = mark(oval("Deer ear", (sign * .395, -.025, 2.505), (.235, .062, .106), 0, detail=14), "head")
        for v in ear.data.vertices:
            tip = max(0.0, sign * v.co.x)
            v.co.z *= 1 - .56 * tip * tip
            v.co.y *= 1 - .32 * tip
        ear.data.update()
        ear.rotation_euler = (.12, -sign * .46, -sign * .16)

        inner = mark(oval("Inner ear", (sign * .390, -.072, 2.505), (.168, .022, .065), 1, detail=10), "head")
        for v in inner.data.vertices:
            tip = max(0.0, sign * v.co.x)
            v.co.z *= 1 - .56 * tip * tip
        inner.data.update()
        inner.rotation_euler = (.12, -sign * .46, -sign * .16)

        # Big dark tall-oval eyes with one cream glint, plus gentle arched brows.
        x = sign * .144
        before = set(bpy.context.scene.objects)
        eye(x, -.385, 2.365, 1.14)
        for obj in set(bpy.context.scene.objects) - before:
            mark(obj, "head", ("Glint_" if obj.name.startswith("Eye glint") else "Eye_") + side)
        brow = stroke("Brow", [
            (sign * .092, -.374, 2.482),
            (sign * .146, -.357, 2.495),
            (sign * .202, -.328, 2.464),
        ], [.008, .015, .006], 4, 6, 2, caps=1)
        mark(brow, "head", "Brow_" + side)

    # Soft elongated cream deer muzzle + smooth chin + petite ink velvet nose.
    muzzle = mark(oval("Cream muzzle", (0, -.395, 2.215), (.152, .172, .106), 1, detail=14), "head")
    for v in muzzle.data.vertices:
        tip = max(0.0, -v.co.y)
        v.co.x *= 1 - .42 * tip
        v.co.z -= .22 * tip
    muzzle.data.update()
    mark(oval("Chin", (0, -.378, 2.132), (.096, .092, .054), 1, detail=10), "head")
    mark(oval("Velvet nose", (0, -.548, 2.248), (.046, .032, .030), 4, detail=10), "head")

    # Small antlers with snug pink-blossom flower crown.
    antlers_and_crown()

    return SPEC
