"""Professor Heron, the weather watcher (heron). Unrigged look in the authored approval pose.
Metres-ish authoring units, Z up, face toward -Y; the look stage scales him to 2.20 x Willow."""
import math
import bpy
from mathutils import Vector
import mosshollow_chars as shapes
from mosshollow_chars import eye, lathe, oval, stroke, block
from mosshollow_town_feet import clay_mat, wading_bird
from mosshollow_town_feet_v3 import build_feet

SPEC = {
    "slug": "heron", "template": "authored", "tier": "SUPPORT",
    "title": "Professor Heron", "subtitle": "Heron · weather watcher", "silLabel": "Heron · 62°",
    # 0 blue-grey plumage, 1 warm cream face/chest/dial, 2 slate weather coat + umbrella canopy,
    # 3 beak-ochre (beak, legs/feet, brass barometer, buttons, umbrella wood), 4 shared ink
    "palette": ["8496A8", "EEE7DA", "556E8F", "D2A24A", "302431"],
    "heightRelativeToWillow": 2.20, "willowHeightMetres": 1.865825,
    "spine": [.90, 1.25, 1.65, 2.26, 2.79], "eyeZ": 2.545,
    "headObject": "Head", "bodyObject": "Feather coat",
    # Shape exception (BATCH_BRIEFS): very tall wading heron with long thin legs and S-neck.
    "headFractionRange": (.17, .23),
    "hipRange": (.28, .36),
    "heightExcludedChains": ["socket_main"], "footRadius": .115, "silhouetteAngle": 62,
    "arm": [(.22, -.02, 1.56), (.35, -.07, 1.34), (.41, -.25, 1.37)],
    "arm_R": [(-.22, -.02, 1.56), (-.34, -.07, 1.31), (-.39, -.21, 1.25)],
    "leg": [(.162, .01, .90), (.162, .062, .56), (.162, -.035, .08)],
    "tailTip": (0, .44, .78), "mouth": (0, -.37, 2.41, .042),
    "sockets": [
        {"name": "umbrella", "bone": "hand_R", "position": (-.42, -.24, 1.25)},
        {"name": "barometer", "bone": "hand_L", "position": (.45, -.30, 1.42)},
    ],
}

# Slender upright bird torso: z, rx, ry, cy (tapers smoothly into the S-neck with no shoulder ledge)
PROFILE = [
    (.82, .13, .13, .04),
    (.94, .218, .205, .035),
    (1.12, .254, .232, .015),
    (1.34, .260, .240, -.01),
    (1.54, .235, .215, -.025),
    (1.69, .180, .168, -.030),
    (1.80, .122, .118, -.042),
    (1.88, .088, .086, -.052),
]

CLOSE_UP = {
    "Head", "Face", "Pale chest", "Eye", "Eye glint", "Brow",
    "Heron beak", "Crest plume", "S-neck", "Neck front stripe",
    "Feather coat", "Long slate coat", "Turned coat collar",
    "Folded wing", "Barometer wing", "Umbrella wing",
    "Upper thigh", "Wading leg",
    "Furled canopy", "Umbrella crook handle", "Umbrella tie strap",
    "Barometer case", "Barometer dial", "Barometer bezel", "Barometer ring",
}


def mark(obj, role, face=""):
    obj["weight_chain"] = role
    if face:
        obj["face_role"] = face
    if not role.startswith("foot_") and obj.name.split(".")[0] not in CLOSE_UP and len(obj.data.polygons) > 32:
        reduction = obj.modifiers.new("Support mesh density", "DECIMATE")
        reduction.ratio = .35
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


def coat_surface(angle, z, gap):
    rx, ry, cy = ring_at(z)
    # Sleek, tailored long-coat drape below the hips (gentle flare, not a bell skirt).
    if z < .98:
        drop = (.98 - z) / .26
        rx = .232 + .034 * drop
        ry = .216 + .032 * drop
        cy = .030 + .016 * drop
    return Vector(((rx + gap) * math.sin(angle), cy - (ry + gap) * math.cos(angle), z))


def long_slate_coat():
    """Tailored long weather-watcher coat: snug turned collar, neat V lapels over cream chest,
    single-breasted buttoned front, patch pocket, back half-belt, subtle hem stitching."""
    cols, rows = 26, 10

    def point(u, v, gap):
        # Closed cleanly below the chest (v <= 0.43), opening smoothly into a tailored V above.
        v_open = max(0.0, (v - .43) / .57)
        open_half = .032 + .46 * (v_open ** 1.25)
        angle = open_half + (2 * math.pi - 2 * open_half) * u
        back = (1 - math.cos(angle)) * .5
        # Hem sits gracefully below the hips (~0.74 front, ~0.70 back).
        base = .74 - .04 * back + .006 * math.cos(2 * angle)
        top = 1.66 + .055 * back
        z = base + (top - base) * v
        extra = gap + .014 * (1 - v)
        return coat_surface(angle, z, extra)

    coords = [point(j / cols, k / rows, .022) for k in range(rows + 1) for j in range(cols + 1)]
    faces = []
    for k in range(rows):
        for j in range(cols):
            i = k * (cols + 1) + j
            faces.append((i, i + 1, i + cols + 2, i + cols + 1))
    coat = mark(shapes.mesh("Long slate coat", coords, faces, 2), "torso")
    thick = coat.modifiers.new("Coat cloth", "SOLIDIFY")
    thick.thickness = .016
    thick.offset = 1.0

    # Rolled bottom hem & even ochre running stitches tucked cleanly along the hem band.
    mark(stroke("Coat hem trim", [point(j / cols, 0, .027) for j in range(cols + 1)], .010, 2, 6, 1, caps=1), "torso")
    for j in range(12):
        u0 = .03 + .94 * (j + .18) / 12
        u1 = .03 + .94 * (j + .54) / 12
        mark(stroke("Coat hem stitch", [point(u0, .062, .035), point(u1, .062, .035)], .004, 3, 4, 1, caps=1), "torso")

    # Central front placket where the coat buttons closed.
    placket = [point(0.0, v, .035) + Vector((-.007, -.004, 0)) for v in (.02, .18, .33, .45)]
    mark(stroke("Front placket", placket, [.018, .018, .018, .015], 2, 6, 2, (.65, 1.3), caps=1), "torso")

    # Tailored folded lapels along the upper V opening.
    for side_u, sign in ((0.0, 1), (1.0, -1)):
        lapel_out = [
            point(side_u, .44, .034),
            point(side_u + sign * .034, .66, .040),
            point(side_u + sign * .048, .86, .041),
            point(side_u + sign * .014, .98, .030),
        ]
        mark(stroke("Coat lapel", lapel_out, [.014, .021, .023, .016], 2, 6, 2, (.72, 1.25), caps=1), "torso")

    # Snug turned collar hugging the neckline and S-neck base with zero shoulder gap.
    collar_pts = []
    for j in range(17):
        t = j / 16
        u = .01 + .98 * t
        front_end = 4 * t * (1 - t)
        p = point(u, .965, .020) + Vector((0, 0, .010 + .024 * front_end))
        collar_pts.append(p)
    collar_r = [.017 + .016 * (4 * (j / 16) * (1 - j / 16)) for j in range(17)]
    mark(stroke("Turned coat collar", collar_pts, collar_r, 2, 7, 1, (1.0, .82), caps=1), "torso")

    # Three crisp single-breasted brass buttons down the front placket.
    for v in (.16, .31, .45):
        p = point(0.0, v, .048) + Vector((-.007, -.006, 0))
        mark(oval("Brass coat button", p, (.022, .014, .022), 3, detail=10), "torso")

    # Tailored back half-belt with two visible brass buttons between the folded wings.
    belt_pts = [point(.34 + .32 * j / 8, .44, .040) for j in range(9)]
    mark(stroke("Back coat belt", belt_pts, .017, 2, 6, 2, (.7, 1.2), caps=1), "torso")
    for u in (.43, .57):
        mark(oval("Back belt button", point(u, .44, .051), (.017, .012, .017), 3, detail=8), "torso")

    # Proud patch pocket with flap & brass button on the lower front-left panel.
    pa = .64
    p = coat_surface(pa, .94, .048)
    n = Vector((math.sin(pa), -math.cos(pa), 0))
    pkt = mark(block("Coat pocket", p, (.112, .032, .100), 2, .014), "torso")
    pkt.rotation_euler.z = pa
    flap = mark(block("Pocket flap", p + n * .010 + Vector((0, 0, .044)),
                      (.120, .034, .034), 2, .011), "torso")
    flap.rotation_euler.z = pa
    mark(oval("Pocket button", p + n * .028 + Vector((0, 0, .038)),
              (.014, .010, .014), 3, detail=8), "torso")


def barometer(center):
    """Round brass dial aneroid barometer held in the left wing, angled slightly outward."""
    yaw = .26
    n = Vector((math.sin(yaw), -math.cos(yaw), 0))
    u = Vector((math.cos(yaw), math.sin(yaw), 0))
    w = Vector((0, 0, 1))

    # Chunky rounded brass drum case.
    case = mark(oval("Barometer case", center, (.136, .052, .136), 3, detail=16), "hand_L")
    case.rotation_euler.z = yaw
    # Flat-faced cream dial disc sitting cleanly proud of the brass drum (no case poke-through).
    dial_rings = [(0.0, .098), (.012, .110), (.022, .110), (.026, .105)]
    dial = mark(lathe("Barometer dial", [(z, r, r, 0, 0) for z, r in dial_rings], 1, 24, 1), "hand_L")
    dial.location = center + n * .030
    dial.rotation_euler = n.to_track_quat("Z", "Y").to_euler()
    # Smooth circular brass bezel ring framing the flat dial face.
    rim = [center + n * .054 + u * (.115 * math.cos(a)) + w * (.115 * math.sin(a))
           for a in [2 * math.pi * j / 20 for j in range(21)]]
    mark(stroke("Barometer bezel", rim, .0135, 3, 6, 1, caps=1), "hand_L")
    # Classic top suspension ring.
    ring_c = center + w * .152
    ring = [ring_c + u * (.030 * math.cos(a)) + w * (.032 * math.sin(a))
            for a in [2 * math.pi * j / 12 for j in range(13)]]
    mark(stroke("Barometer ring", ring, .009, 3, 5, 1, caps=1), "hand_L")
    # Crisp dial ink markings sitting flush on the flat cream face (n * .058).
    face_c = center + n * .058
    mark(oval("Barometer hub", face_c, (.015, .007, .015), 4, detail=8), "hand_L")
    for deg in (-70, -35, 0, 35, 70):
        a = math.radians(90 - deg)
        p0 = face_c + u * (.072 * math.cos(a)) + w * (.072 * math.sin(a))
        p1 = face_c + u * (.091 * math.cos(a)) + w * (.091 * math.sin(a))
        mark(stroke("Dial tick", [p0, p1], .0055, 4, 4, 1, caps=1), "hand_L")
    # Needle points cleanly at 38° (midway between the +35° and +70° ticks -> 'Fair').
    na = math.radians(38)
    tail_p = face_c - u * (.024 * math.cos(na)) - w * (.024 * math.sin(na))
    tip_p = face_c + u * (.072 * math.cos(na)) + w * (.072 * math.sin(na))
    mark(stroke("Barometer needle", [tail_p, face_c, tip_p], [.0055, .009, .0035], 4, 5, 1, caps=1), "hand_L")
    return u, n, w


def furled_umbrella():
    """Tall furled slate umbrella resting near the floor on the right side, held by its crook shaft."""
    base = Vector((-.48, -.20, .025))
    top_shaft = Vector((-.415, -.245, 1.33))
    axis = (top_shaft - base).normalized()
    length = (top_shaft - base).length

    def at(s):
        return base + axis * s

    # Bottom ochre wood ferrule/tip.
    mark(stroke("Umbrella ferrule", [at(0.0), at(.24)], [.012, .020], 3, 8, 1, caps=1), "socket_main")

    # Furled slate fabric canopy with soft longitudinal pleats.
    canopy_rings = [
        (0.00, .020), (0.08, .036), (0.24, .054), (0.46, .064),
        (0.66, .061), (0.80, .047), (0.88, .030), (0.91, .021),
    ]
    canopy = mark(lathe("Furled canopy", [(z, r, r, 0, 0) for z, r in canopy_rings], 2, 21, 1), "socket_main")
    for v in canopy.data.vertices:
        a = math.atan2(v.co.y, v.co.x)
        r = math.hypot(v.co.x, v.co.y)
        if r > .024:
            belly = math.sin(math.pi * min(1.0, max(0.0, v.co.z / .91)))
            pleat = 1.0 + .08 * belly * math.cos(7 * a)
            v.co.x *= pleat
            v.co.y *= pleat
    canopy.data.update()
    canopy.location = at(.22)
    canopy.rotation_euler = axis.to_track_quat("Z", "Y").to_euler()

    # Snug ochre tie-strap cinching the furled canopy mid-way.
    tie_c = at(.72)
    ref = Vector((1, 0, 0))
    u = axis.cross(ref).normalized()
    v = axis.cross(u).normalized()
    tie_pts = [tie_c + (u * math.cos(a) + v * math.sin(a)) * .063
               for a in [2 * math.pi * j / 14 for j in range(15)]]
    mark(stroke("Umbrella tie strap", tie_pts, .010, 3, 5, 1, caps=1), "socket_main")
    mark(oval("Umbrella tie button", tie_c - v * .070, (.014, .011, .014), 3, detail=8), "socket_main")

    # Ochre wooden upper shaft + smooth curved J-crook handle.
    mark(stroke("Umbrella shaft", [at(1.10), at(length)], [.021, .020], 3, 8, 1, caps=1), "socket_main")
    h0 = at(length - .01)
    crook = [
        h0,
        h0 + axis * .075,
        h0 + axis * .128 + Vector((-.045, -.01, 0)),
        h0 + axis * .122 + Vector((-.102, -.015, 0)),
        h0 + axis * .066 + Vector((-.120, -.015, 0)),
        h0 + axis * .026 + Vector((-.110, -.012, 0)),
    ]
    mark(stroke("Umbrella crook handle", crook, [.020, .020, .021, .021, .020, .017], 3, 8, 2, caps=1), "socket_main")
    return at(length - .085), axis


def heron():
    shapes.PALETTES["heron"] = SPEC["palette"]
    shapes.colors = shapes.palette("heron")

    # 1. Slender upright bird torso & cream chest plumage (tucked cleanly inside the V-opening).
    mark(lathe("Feather coat", [(z, rx, ry, 0, cy) for z, rx, ry, cy in PROFILE], 0, 24, 2), "torso")
    chest = mark(oval("Pale chest", (0, -.162, 1.44), (.124, .105, .300), 1, detail=16), "torso")
    for v in chest.data.vertices:
        # Taper softly down into the V-neck point so cream feathers never poke through the coat lapels.
        v.co.x *= 1.0 - .32 * max(0.0, -v.co.z)
    chest.data.update()

    # 2. Short layered heron tail peeking from the back hem.
    for i in (-1, 0, 1):
        tf = mark(oval("Tail feather", (i * .056, .29, .85), (.066, .050, .21), 0, detail=12), "tail")
        tf.rotation_euler = (.90, -i * .18, -i * .14)

    # 3. Long tailored slate weather-watcher coat.
    long_slate_coat()

    # 4. Long, graceful wading legs + wide-splayed slender marsh bird feet.
    for side, sign in (("L", 1), ("R", -1)):
        x = sign * .162
        # Smooth feathered drumstick tapering cleanly around the ochre leg (wider bottom prevents Z-fighting).
        mark(stroke("Upper thigh",
                    [(x, .01, .96), (x, .035, .74), (x, .062, .57)],
                    [.092, .065, .052], 0, 10, 2, caps=2), "leg_" + side)
        # Slender ochre heron lower leg (tarsus) tucking cleanly inside the feathered thigh into wading knuckle.
        mark(stroke("Wading leg",
                    [(x, .062, .59), (x, .022, .34), (x, -.025, .072)],
                    [.043, .040, .047], 3, 10, 2), "leg_" + side)
        build_feet("heron", mark, side, sign, x=x, y=-.02, z0=0.0, s=1.0)

    # 5. Folded heron wings tucked cleanly along the sides of the coat + carrying forearms.
    for side, sign in (("L", 1), ("R", -1)):
        wing = mark(oval("Folded wing", (sign * .242, .045, 1.32), (.104, .192, .360), 0, sign * .06, 18),
                    "arm_" + side)
        wing.rotation_euler.x = .28
        for v in wing.data.vertices:
            low = max(0.0, -v.co.z)
            v.co.x *= 1.0 - .28 * low
            v.co.y += .28 * low * low
        wing.data.update()
        mark(stroke("Wing tips",
                    [(sign * .228, .155, 1.08), (sign * .150, .265, .96), (sign * .062, .325, .89)],
                    [.050, .035, .012], 0, 8, 2, (1.0, .65), caps=1), "arm_" + side)

    # Left wing reaches forward/out to hold up the round brass barometer cleanly.
    baro_center = Vector((.45, -.30, 1.42))
    mark(stroke("Barometer wing",
                [(.22, -.02, 1.54), (.34, -.07, 1.34), (.39, -.20, 1.33), (.41, -.26, 1.36)],
                [.096, .082, .068, .056], 0, 10, 2), "arm_L")
    bu, bn, bw = barometer(baro_center)
    mark(oval("Barometer wing palm", baro_center - bu * .062 - bw * .060 - bn * .036,
              (.062, .054, .058), 0, .1, 12), "hand_L")
    for k in (-1, 0, 1):
        ang = math.radians(-135 + k * 24)
        edge = baro_center + bu * (.126 * math.cos(ang)) + bw * (.126 * math.sin(ang))
        pts = [
            edge - bn * .042 - bu * .022,
            edge - bn * .002,
            edge + bn * .044,
            edge + bn * .054 - bu * (.028 * math.cos(ang)) - bw * (.028 * math.sin(ang)),
        ]
        mark(stroke("Wrapping primary", pts, [.024, .022, .018, .011], 0, 6, 2, caps=1), "hand_L")

    # Right wing reaches forward smoothly to grip the furled umbrella shaft.
    mark(stroke("Umbrella wing",
                [(-.22, -.02, 1.54), (-.34, -.07, 1.34), (-.39, -.18, 1.25), (-.405, -.235, 1.245)],
                [.096, .082, .068, .058], 0, 10, 2), "arm_R")
    grip, uaxis = furled_umbrella()
    mark(oval("Umbrella wing palm", grip + Vector((.030, .022, 0)), (.058, .054, .058), 0, -.1, 12), "hand_R")
    ref = Vector((0, 1, 0))
    uu = uaxis.cross(ref).normalized()
    uv = uaxis.cross(uu).normalized()
    for k in (-1, 0, 1):
        c = grip + uaxis * (k * .028)
        pts = [c + (uu * math.cos(t) + uv * math.sin(t)) * .033 for t in (-.6, .4, 1.5, 2.5)]
        mark(stroke("Umbrella primary", pts, [.024, .022, .018, .011], 0, 6, 2, caps=1), "hand_R")

    # 6. Graceful heron S-neck (sinking deep into shoulders and skull, zero gaps).
    neck_pts = [
        (0, -.02, 1.66),
        (0, -.055, 1.85),
        (0, .062, 2.08),
        (0, -.025, 2.28),
        (0, -.095, 2.44),
    ]
    mark(stroke("S-neck", neck_pts, [.152, .118, .104, .112, .135], 0, 14, 3, (1.02, .96)), "torso")
    # Cream front neck plumage flowing smoothly into the cream chest and face.
    stripe_pts = [
        (0, -.125, 1.68),
        (0, -.136, 1.86),
        (0, -.016, 2.08),
        (0, -.105, 2.28),
        (0, -.180, 2.43),
    ]
    mark(stroke("Neck front stripe", stripe_pts, [.086, .072, .062, .068, .082], 1, 10, 2, (.92, .62)), "torso")

    # 7. Soft clay head, warm cream face, big eyes with glints, kind scholarly brows,
    #    long friendly ochre beak, and swept-back heron crest plumes.
    head = mark(oval("Head", (0, -.105, 2.52), (.308, .282, .264), 0, detail=20), "head")
    for v in head.data.vertices:
        if v.co.z < 0:
            v.co.x *= 1.0 - .05 * (-v.co.z)
    head.data.update()
    mark(oval("Face", (0, -.255, 2.50), (.246, .142, .206), 1, detail=16), "head")

    for side, sign in (("L", 1), ("R", -1)):
        x = sign * .126
        before = set(bpy.context.scene.objects)
        eye(x, -.366, 2.545, 1.18)
        for obj in set(bpy.context.scene.objects) - before:
            mark(obj, "head", ("Glint_" if obj.name.startswith("Eye glint") else "Eye_") + side)
        brow = [
            (sign * .074, -.340, 2.642),
            (sign * .126, -.328, 2.654),
            (sign * .182, -.304, 2.630),
        ]
        mark(stroke("Brow", brow, [.009, .016, .0065], 4, 6, 2, caps=1), "head", "Brow_" + side)

    # Long graceful heron beak (friendly, straight dignified profile with rounded clay tip).
    mark(stroke("Heron beak",
                [(0, -.335, 2.478), (0, -.480, 2.476), (0, -.645, 2.468), (0, -.795, 2.456)],
                [.072, .060, .040, .015], 3, 14, 3, (.68, 1.20)), "head")
    mark(stroke("Lower mandible",
                [(0, -.340, 2.446), (0, -.470, 2.448), (0, -.615, 2.448), (0, -.745, 2.448)],
                [.048, .039, .025, .010], 3, 8, 2, (.72, .88), caps=1), "head")

    # Swept-back heron crest plumes (slate center plume + two softer blue-grey side plumes).
    mark(stroke("Crest plume",
                [(0, -.01, 2.748), (0, .12, 2.790), (0, .27, 2.775), (0, .42, 2.708), (0, .52, 2.642)],
                [.054, .048, .038, .025, .010], 2, 10, 3, (.72, 1.12)), "head")
    for sign in (-1, 1):
        mark(stroke("Side crest plume",
                    [(sign * .034, .01, 2.735), (sign * .064, .12, 2.762),
                     (sign * .088, .24, 2.735), (sign * .102, .34, 2.678)],
                    [.038, .034, .023, .010], 0, 8, 2, (.75, 1.02), caps=1), "head")

    return SPEC
