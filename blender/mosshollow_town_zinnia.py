"""Mayor Zinnia, the Mosshollow Town mayor (greylag goose). Unrigged look in the authored approval pose.
Authored in metres-ish units (Z up, face toward -Y); the look stage scales her to 1.50 x Willow."""
import math
import bmesh
import bpy
from mathutils import Vector
import mosshollow_chars as shapes
from mosshollow_chars import eye, lathe, oval, stroke
from mosshollow_town_feet import waterfowl_web
from mosshollow_town_feet_v3 import build_feet

SPEC = {
    "slug": "zinnia", "template": "authored", "tier": "SUPPORT",
    "title": "Mayor Zinnia", "subtitle": "Goose · mayor", "silLabel": "Zinnia · 60°",
    # 0 greylag warm taupe, 1 cream face/chest/scroll, 2 sash blue, 3 gold chain/trim/gavel,
    # 4 shared ink, 5 orange beak and webbed feet
    "palette": ["9A8C7E", "F0E8DA", "3F5FA0", "D4A93C", "302431", "E08A3C"],
    "heightRelativeToWillow": 1.50, "willowHeightMetres": 1.865825,
    "spine": [.50, .86, 1.32, 1.82, 2.78], "eyeZ": 2.495,
    "headObject": "Head", "bodyObject": "Goose coat",
    # Shape exceptions: long goose neck lowers head fraction; proud full chest is wider than head.
    "headFractionRange": (.21, .27),
    "headBodyRange": (.76, .92),
    "heightExcludedChains": ["socket_main"],
    "footRadius": .145, "silhouetteAngle": 60,
    "arm": [(.34, .02, 1.30), (.48, -.06, 1.12), (.46, -.26, 1.04)],
    "arm_R": [(-.34, .02, 1.30), (-.49, -.06, 1.16), (-.46, -.27, 1.24)],
    "leg": [(.20, .02, .50), (.20, .00, .24), (.20, -.10, .085)],
    "tailTip": (0, .72, .66), "mouth": (0, -.52, 2.33, .048),
    "sockets": [
        {"name": "gavel", "bone": "hand_R", "position": (-.499, -.324, 1.275)},
        {"name": "scroll", "bone": "hand_L", "position": (.505, -.300, 1.060)},
    ],
}

# One continuous profile from low belly through proud goose chest up the graceful S-curved neck into the head.
# z, rx, ry, cy
PROFILE = [
    (.34, .18, .18, .06),
    (.46, .34, .32, .06),
    (.66, .425, .395, .03),
    (.88, .445, .42, -.02),
    (1.10, .435, .41, -.06),
    (1.30, .375, .345, -.05),
    (1.48, .280, .260, -.01),
    (1.64, .198, .195, .045),
    (1.86, .165, .162, .065),
    (2.08, .158, .156, .035),
    (2.26, .172, .170, -.025),
    (2.40, .212, .205, -.065),
]

CHEST_CENTER = (0.0, -0.285, 1.07)
CHEST_SIZE = (0.285, 0.210, 0.46)

FACE_ELLIPSOID = (0.0, -0.245, 2.455, 0.305, 0.190, 0.246)

CLOSE_UP = {
    "Head", "Face", "Goose coat", "Pale chest", "Cream throat",
    "Upper beak", "Lower beak", "Eye", "Eye glint", "Brow",
    "Folded wing", "Wing arm", "Haunch", "Orange shank",
    "Mayoral sash", "Gavel head", "Rolled scroll", "Scroll ribbon",
}
MEDIUM_DETAIL = {"Tail feather", "Mayoral medallion", "Medallion enamel"}


def mark(obj, role, face=""):
    obj["weight_chain"] = role
    if face:
        obj["face_role"] = face
    base = obj.name.split(".")[0]
    if not role.startswith("foot_") and base not in CLOSE_UP and len(obj.data.polygons) > 32:
        reduction = obj.modifiers.new("Support mesh density", "DECIMATE")
        reduction.ratio = .55 if base in MEDIUM_DETAIL else .28
    return obj


def ring_at(z):
    """Interpolated body/neck section (rx, ry, cy) at height z."""
    if z <= PROFILE[0][0]:
        return PROFILE[0][1:]
    for a, b in zip(PROFILE, PROFILE[1:]):
        if z <= b[0]:
            t = (z - a[0]) / (b[0] - a[0])
            return tuple(a[i] * (1 - t) + b[i] * t for i in (1, 2, 3))
    return PROFILE[-1][1:]


def ellipsoid_ray_radius(angle, z, cx_y, cz, rx, ry, rz):
    """Distance from the Z-axis along (sin(angle), -cos(angle)) to an ellipsoid at (0, cx_y, cz)."""
    dz = (z - cz) / rz
    if abs(dz) >= 1.0:
        return 0.0
    a = (math.sin(angle) / rx) ** 2 + (math.cos(angle) / ry) ** 2
    b = 2.0 * cx_y * math.cos(angle) / (ry ** 2)
    c = (cx_y / ry) ** 2 + dz * dz - 1.0
    disc = b * b - 4.0 * a * c
    if disc < 0.0:
        return 0.0
    return max(0.0, (-b + math.sqrt(disc)) / (2.0 * a))


def torso_surface(angle, z, gap=0.0):
    """Point on the outer envelope of Goose coat + Pale chest at (angle, z), offset outward by gap."""
    rx, ry, cy = ring_at(z)
    p_body = Vector(((rx + gap) * math.sin(angle), cy - (ry + gap) * math.cos(angle), z))
    r_body = math.hypot(p_body.x, p_body.y)
    r_chest = ellipsoid_ray_radius(angle, z, CHEST_CENTER[1], CHEST_CENTER[2],
                                   CHEST_SIZE[0], CHEST_SIZE[1], CHEST_SIZE[2])
    if r_chest > 0.0 and r_chest + gap > r_body:
        r = r_chest + gap
        return Vector((r * math.sin(angle), -r * math.cos(angle), z))
    return p_body


def on_face(x, z, gap=0.0):
    """Front Y coordinate on the cream Face ellipsoid at (x, z), shifted forward by gap."""
    cx, cy, cz, rx, ry, rz = FACE_ELLIPSOID
    u = 1.0 - ((x - cx) / rx) ** 2 - ((z - cz) / rz) ** 2
    return cy - ry * math.sqrt(max(0.0, u)) - gap


def mayoral_sash():
    """Royal-blue ceremonial sash with gold border trim and a pleated rosette at the right hip."""
    sides = 28
    vs = [-1.0, -0.76, 0.0, 0.76, 1.0]
    half_w = 0.086

    def sash_pt(angle, v, gap=0.011):
        # Sweeps cleanly from left shoulder (tucked right under the gold chain) down to right hip.
        z_mid = 0.97 + 0.36 * math.sin(angle + 0.34)
        z = min(1.44, max(0.47, z_mid + v * half_w))
        return torso_surface(angle, z, gap)

    verts = [sash_pt(j * 2 * math.pi / sides, v) for v in vs for j in range(sides)]
    faces = [
        (r * sides + j, (r + 1) * sides + j, (r + 1) * sides + (j + 1) % sides, r * sides + (j + 1) % sides)
        for r in range(len(vs) - 1) for j in range(sides)
    ]
    sash = mark(shapes.mesh("Mayoral sash", verts, faces, 2), "torso")
    sash.data.materials.append(shapes.colors[3])
    for f in sash.data.polygons:
        row = f.index // sides
        f.material_index = 1 if row in (0, len(vs) - 2) else 0
    thick = sash.modifiers.new("Sash thickness", "SOLIDIFY")
    thick.thickness = .014
    thick.offset = 1.0

    # Pleated ceremonial rosette nestled cleanly on the front-right hip curve.
    a_ros = -0.96
    z_ros = 0.67
    c_ros = torso_surface(a_ros, z_ros, .024)
    n_ros = Vector((math.sin(a_ros), -math.cos(a_ros), 0)).normalized()
    t_ros = Vector((math.cos(a_ros), math.sin(a_ros), 0)).normalized()
    u_ros = Vector((0, 0, 1))
    rosette = mark(oval("Sash rosette", c_ros, (.082, .030, .082), 2, detail=16), "torso")
    rosette.rotation_euler.z = a_ros
    for v in rosette.data.vertices:
        ang = math.atan2(v.co.z, v.co.x)
        rim = min(1.0, math.hypot(v.co.x, v.co.z))
        k = 1.0 + 0.14 * rim * math.cos(10 * ang)
        v.co.x *= k
        v.co.z *= k
    rosette.data.update()
    btn = mark(oval("Rosette gold button", c_ros + n_ros * .025, (.040, .020, .040), 3, detail=10), "torso")
    btn.rotation_euler.z = a_ros
    # Two short curved ribbon tails hugging the hip below the rosette, tipped with gold trim.
    for sgn, length in ((-1, .19), (1, .16)):
        p0 = c_ros - u_ros * .042 + t_ros * (sgn * .020) + n_ros * .010
        p1 = p0 + t_ros * (sgn * .030) - u_ros * (length * .55) + n_ros * .006
        p2 = p1 + t_ros * (sgn * .020) - u_ros * (length * .45) - n_ros * .008
        mark(stroke("Sash ribbon tail", [p0, p1, p2], [.024, .030, .033], 2, 6, 2, (1.0, .35)), "torso")
        tip_dir = (p2 - p1).normalized()
        mark(stroke("Ribbon gold trim", [p2 - tip_dir * .022, p2 + tip_dir * .005],
                    [.034, .035], 3, 6, 1, (1.0, .38)), "torso")


def chain_of_office():
    """Regal gold mayoral chain of office lying flush on the shoulders and proud chest, with medallion."""
    def chain_pt(angle, gap=0.011):
        # Smooth collar curve resting flush on the lower neck / upper chest slope (zero air gap).
        front = (1.0 + math.cos(angle)) * 0.5
        z = 1.46 - 0.20 * (front ** 1.4)
        # Clear the sash thickness cleanly where the chain crosses over the sash on front-left.
        extra = .012 if (-0.25 < angle < 1.50) else 0.0
        return torso_surface(angle, z, gap + extra)

    # Flat gold ribbon/cord backing so all links sit solidly on the collar with zero gaps.
    cord_pts = [chain_pt(j * 2 * math.pi / 28, .006) for j in range(29)]
    mark(stroke("Chain backing cord", cord_pts, .016, 3, 6, 1), "torso")

    # Plump, closely-spaced ceremonial gold collar plaques resting flush end-to-end.
    n_links = 18
    for j in range(n_links):
        angle = -math.pi + (j + 0.5) * 2 * math.pi / n_links
        if abs(angle) < 0.19:
            continue
        p = chain_pt(angle, .011)
        rx0, ry0, _ = ring_at(p.z - .04)
        rx1, ry1, _ = ring_at(p.z + .04)
        slope = ((rx0 + ry0) - (rx1 + ry1)) * 0.5 / .08
        normal = Vector((math.sin(angle), -math.cos(angle), slope)).normalized()
        tang = (chain_pt(angle + .08, .011) - chain_pt(angle - .08, .011)).normalized()
        link = mark(oval("Gold chain link", p, (.050, .014, .030), 3, detail=10), "torso")
        y_axis = -normal
        x_axis = (tang - y_axis * tang.dot(y_axis)).normalized()
        z_axis = x_axis.cross(y_axis).normalized()
        from mathutils import Matrix
        rot = Matrix((x_axis, y_axis, z_axis)).transposed().to_euler()
        link.rotation_euler = rot

    # Central Mayoral Medallion hanging flush on the upper front chest over the sash.
    c_med = torso_surface(0.0, 1.168, .034)
    med = mark(oval("Mayoral medallion", c_med, (.092, .022, .098), 3, detail=16), "torso")
    med.rotation_euler.x = .14
    enamel = mark(oval("Medallion enamel", c_med + Vector((0, -.016, .002)), (.064, .012, .068), 2, detail=14), "torso")
    enamel.rotation_euler.x = .14
    # Clean gold diamond/badge emblem (no pupil-like dot!).
    crest = mark(oval("Medallion crest", c_med + Vector((0, -.025, .003)), (.024, .008, .038), 3, detail=8), "torso")
    crest.rotation_euler.x = .14
    crest2 = mark(oval("Medallion bar", c_med + Vector((0, -.025, .003)), (.038, .008, .020), 3, detail=8), "torso")
    crest2.rotation_euler.x = .14
    # Gold bail linking chain to medallion.
    mark(oval("Medallion bail", torso_surface(0.0, 1.258, .030), (.028, .016, .028), 3, detail=8), "torso")


def _untwist_paddle_web(web, x, y, z0, s, sign):
    """Align Paddle web front tips -X..+X and tuck roots inside the heel to avoid folded side creases."""
    thick = .020 * s
    tips = []
    for k in (-1, 0, 1):
        ang = k * .38 + sign * .08
        dx, dy = -math.sin(ang), -math.cos(ang)
        len_k = .225 * s * (1.06 if k == 0 else .92)
        p0 = Vector((x + k * .034 * s, y - .040 * s, z0 + .042 * s))
        p2 = p0 + Vector((dx * len_k, dy * len_k, -.016 * s))
        tips.append(Vector((p2.x, p2.y, z0 + .026 * s)))
    tips.sort(key=lambda p: p.x)
    hub = Vector((x, y - .085 * s, z0 + .034 * s))
    root_l = hub.lerp(tips[0], .28)
    root_r = hub.lerp(tips[2], .28)
    row_back = [
        root_l,
        root_l.lerp(tips[0], .35),
        root_l.lerp(root_r, .5).lerp(tips[1], .30),
        root_r.lerp(tips[2], .35),
        root_r,
    ]
    row_front = []
    for k in range(3):
        bp = row_back[k * 2]
        row_front.append(tips[k].lerp(bp, .18))
        if k < 2:
            mid = tips[k].lerp(tips[k + 1], .5)
            row_front.append(mid + (row_back[k + 1] - mid) * .34)
    row_mid = [a.lerp(b, .50) + Vector((0, 0, thick * .35)) for a, b in zip(row_back, row_front)]
    for v, pt in zip(web.data.vertices, row_back + row_mid + row_front):
        v.co = Vector((pt.x, pt.y, max(z0 + thick * .6, pt.z)))
    bm = bmesh.new()
    bm.from_mesh(web.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.faces.ensure_lookup_table()
    if bm.faces and bm.faces[0].normal.z < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(web.data)
    bm.free()
    web.data.update()


def goose_feet():
    """Sturdy orange shanks and plump clay-toy webbed goose feet planted cleanly on z = 0."""
    for side, sign in (("L", 1), ("R", -1)):
        x = sign * .20
        mark(oval("Haunch", (x, .02, .42), (.155, .175, .185), 0, sign * .08), "leg_" + side)
        mark(stroke("Orange shank", [(x, .02, .38), (x, .00, .24), (x, -.045, .082)],
                    [.092, .072, .078], 5, 12, 2), "leg_" + side)
        before = set(bpy.context.scene.objects)
        build_feet("zinnia", mark, side, sign, x=x, y=-.03, z0=0.0, s=1.0)
        for obj in set(bpy.context.scene.objects) - before:
            if obj.name.startswith("Paddle web"):
                _untwist_paddle_web(obj, x, -.03, 0.0, 1.05, sign)


def goose_tail():
    """Pert, slightly upturned layered goose tail with soft cream undertail puff."""
    mark(oval("Tail base", (0, .34, .56), (.20, .19, .17), 0, detail=14), "tail")
    mark(oval("Cream undertail", (0, .40, .49), (.14, .135, .11), 1, detail=12), "tail")
    for i in (-1, 0, 1):
        z_off = .035 if i == 0 else 0.0
        y_off = .025 if i == 0 else 0.0
        f = mark(oval("Tail feather", (i * .078, .50 + y_off, .61 + z_off),
                      (.092, .066, .235), 0, detail=14), "tail")
        f.rotation_euler = (-1.16, -i * .20, -i * .16)


def gavel():
    """Turned ceremonial mayoral gavel held upright-angled in the right wing (clear T-silhouette)."""
    bottom = Vector((-.47, -.34, 1.15))
    top = Vector((-.58, -.28, 1.63))
    d = (top - bottom).normalized()
    grip = bottom + (top - bottom) * .26
    # Dark walnut wooden shaft + gold pommel & ferrule.
    mark(stroke("Gavel handle", [bottom, top], [.024, .021], 4, 10, 1), "socket_main")
    mark(oval("Gavel pommel", bottom - d * .010, (.032, .032, .032), 3, detail=10), "socket_main")
    mark(stroke("Gavel gold ferrule", [top - d * .085, top - d * .018], [.027, .031], 3, 10, 1), "socket_main")
    # Turned barrel mallet head perpendicular to handle, angled so the T-shape reads clearly
    # in front (74%), three-quarter (99%), side (69%), AND 60-degree silhouette (96%)!
    head_c = top + d * .012
    axis = Vector((.72, .67, .18)).normalized()
    prof = [
        (-.162, .046), (-.154, .066), (-.136, .070), (-.112, .064),
        (-.082, .068), (-.045, .078), (.0, .082), (.045, .078),
        (.082, .068), (.112, .064), (.136, .070), (.154, .066), (.162, .046),
    ]
    ghead = mark(lathe("Gavel head", [(z, r, r, 0, 0) for z, r in prof], 3, 16, 1), "socket_main")
    ghead.data.materials.append(shapes.colors[4])
    ghead.data.materials.append(shapes.colors[1])
    for poly in ghead.data.polygons:
        ring = poly.index // 16
        if ring in (0, 11):
            poly.material_index = 2  # cream bevelled strike caps
        elif ring in (3, 8):
            poly.material_index = 1  # dark walnut accent bands
        else:
            poly.material_index = 0  # warm ceremonial gold barrel
    ghead.location = head_c
    ghead.rotation_euler = Vector((0, 0, 1)).rotation_difference(axis).to_euler()
    return grip, d


def decree_scroll():
    """Rolled cream proclamation scroll tied with sash-blue ribbon and gold wax seal, held in left wing."""
    bottom = Vector((.45, -.28, .82))
    top = Vector((.56, -.32, 1.30))
    d = (top - bottom).normalized()
    center = (bottom + top) * 0.5
    length = (top - bottom).length
    rings = [
        (-length * .50, .036), (-length * .49, .055), (-length * .44, .053),
        (.0, .051),
        (length * .44, .053), (length * .49, .055), (length * .50, .036),
    ]
    roll = mark(lathe("Rolled scroll", [(z, r, r, 0, 0) for z, r in rings], 1, 16, 1), "hand_L")
    roll.data.materials.append(shapes.colors[3])
    for poly in roll.data.polygons:
        ring = poly.index // 16
        poly.material_index = 1 if ring in (0, 5) else 0
    rot = Vector((0, 0, 1)).rotation_difference(d).to_euler()
    roll.location = center
    roll.rotation_euler = rot
    # Subtle hollow core recessed caps at both scroll ends so it reads as rolled parchment.
    for end_pt in (bottom, top):
        core = mark(oval("Scroll core", end_pt, (.022, .022, .006), 0, detail=10), "hand_L")
        core.rotation_euler = rot

    # Sash-blue ribbon wrapped around the middle of the scroll + gold wax seal facing front-left.
    rib = mark(lathe("Scroll ribbon", [(-.024, .053, .053, 0, 0), (-.018, .059, .059, 0, 0),
                                       (.018, .059, .059, 0, 0), (.024, .053, .053, 0, 0)], 2, 14, 1), "hand_L")
    rib.location = center
    rib.rotation_euler = rot
    out = Vector((.42, -.90, 0)).normalized()
    seal = mark(oval("Scroll wax seal", center + out * .058, (.031, .016, .031), 3, detail=10), "hand_L")
    seal.rotation_euler.z = .42
    for sgn in (-1, 1):
        p0 = center + out * .056 + Vector((sgn * .012, 0, -.020))
        p1 = p0 + Vector((sgn * .030, -.018, -.055))
        p2 = p1 + Vector((sgn * .022, -.010, -.045))
        mark(stroke("Scroll ribbon tail", [p0, p1, p2], [.012, .010, .005], 2, 6, 2, (1.0, .45)), "hand_L")
    return center, d


def wrapping_primaries(grip, d, role, flip_x=1.0):
    """Three plump tapered primary feathers curling firmly around a prop handle/barrel."""
    ref = Vector((0, 0, 1)) if abs(d.z) < .85 else Vector((1, 0, 0))
    u = d.cross(ref).normalized()
    v = d.cross(u).normalized()
    if u.x * flip_x > 0:
        u = -u
    if v.y > 0:
        v = -v
    for k in (-1, 0, 1):
        c = grip + d * (k * .042)
        r = .055 if role == "hand_L" else .036
        pts = [c + (u * math.cos(t) + v * math.sin(t)) * r for t in (-.45, .55, 1.65, 2.65)]
        mark(stroke("Wrapping primary", pts, [.030, .028, .022, .012], 0, 8, 2, caps=2), role)


def wings():
    """Plump folded goose wings hugging the sides, with forward wrists gripping gavel and scroll."""
    for side, sign in (("L", 1), ("R", -1)):
        w = mark(oval("Folded wing", (sign * .395, .07, 1.00), (.145, .285, .44), 0, sign * .06, 18), "arm_" + side)
        w.rotation_euler.x = .32
        for v in w.data.vertices:
            low = max(0.0, -v.co.z)
            v.co.x *= 1.0 - .30 * low
            v.co.y += .28 * low * low
        w.data.update()
        mark(stroke("Wing tip", [(sign * .36, .22, .74), (sign * .25, .36, .62), (sign * .12, .44, .56)],
                    [.072, .048, .014], 0, 8, 2, (1.0, .62)), "arm_" + side)

    # Right wing arm reaches forward-up to hold the mayoral gavel proudly.
    mark(stroke("Wing arm", [(-.34, .02, 1.30), (-.47, -.06, 1.16), (-.49, -.18, 1.18), (-.46, -.27, 1.24)],
                [.130, .112, .092, .072], 0, 12, 2), "arm_R")
    grip_r, dir_r = gavel()
    mark(oval("Wing hand", grip_r + Vector((.036, .028, -.005)), (.072, .068, .072), 0, -.1, 12), "hand_R")
    wrapping_primaries(grip_r, dir_r, "hand_R", flip_x=-1.0)

    # Left wing arm reaches forward to cradle and grip the rolled decree scroll.
    mark(stroke("Wing arm", [(.34, .02, 1.30), (.47, -.05, 1.13), (.49, -.16, 1.06), (.46, -.26, 1.04)],
                [.130, .112, .092, .072], 0, 12, 2), "arm_L")
    grip_l, dir_l = decree_scroll()
    mark(oval("Wing hand", grip_l + Vector((-.052, .032, .0)), (.072, .068, .074), 0, .1, 12), "hand_L")
    wrapping_primaries(grip_l, dir_l, "hand_L", flip_x=1.0)


def goose_head():
    """Smooth noble greylag head, warm cream face, nestled big eyes with glint, ink brows, broad orange goose bill."""
    head = mark(oval("Head", (0, -.075, 2.46), (.374, .340, .326), 0, detail=20), "head")
    for v in head.data.vertices:
        if v.co.z < 0:
            v.co.x *= 1.0 + .06 * (-v.co.z)
    head.data.update()

    # Soft warm cream face mask wrapping around eyes and cheeks (no spiky crow tuft: sleek dignified goose!).
    face = mark(oval("Face", FACE_ELLIPSOID[:3], FACE_ELLIPSOID[3:], 1, detail=18), "head")
    for v in face.data.vertices:
        if v.co.z > 0:
            v.co.z -= .14 * v.co.z * math.exp(-(v.co.x / .22) ** 2)
    face.data.update()

    # Big dark tall-oval eyes nestled cleanly into the cream face surface (no side-view protrusion).
    for side, sign in (("L", 1), ("R", -1)):
        x = sign * .150
        ey = on_face(x, 2.495, -.016)
        before = set(bpy.context.scene.objects)
        eye(x, ey, 2.495, 1.22)
        for obj in set(bpy.context.scene.objects) - before:
            mark(obj, "head", ("Glint_" if obj.name.startswith("Eye glint") else "Eye_") + side)
        lift = .012 if sign > 0 else 0.0
        b_pts = [
            (sign * .095, on_face(.095, 2.590 + lift, .003), 2.590 + lift),
            (sign * .152, on_face(.152, 2.608 + lift, .004), 2.608 + lift),
            (sign * .212, on_face(.212, 2.586 - lift * .3, .003), 2.586 - lift * .3),
        ]
        mark(stroke("Brow", b_pts, [.010, .017, .007], 4, 8, 3), "head", "Brow_" + side)

    # Stout, broad-rounded orange goose bill (distinct from pointed crow beak and flat duck bill).
    mark(stroke("Upper beak", [
        (0, -.355, 2.388), (0, -.485, 2.384), (0, -.590, 2.368), (0, -.665, 2.346)
    ], [.114, .104, .088, .064], 5, 14, 3, squash=(.74, 1.24), caps=2), "head")
    mark(stroke("Lower beak", [
        (0, -.375, 2.326), (0, -.485, 2.322), (0, -.575, 2.319), (0, -.630, 2.323)
    ], [.088, .076, .060, .042], 5, 12, 2, squash=(.54, 1.12), caps=2), "head")


def zinnia():
    shapes.PALETTES["zinnia"] = SPEC["palette"]
    shapes.colors = shapes.palette("zinnia")

    # Continuous goose body + graceful S-curved long neck in one silky lathe.
    mark(lathe("Goose coat", [(z, rx, ry, 0, cy) for z, rx, ry, cy in PROFILE], 0, 24, 2), "torso")

    # Proud cream chest merging seamlessly up the front throat into the cream face.
    chest = mark(oval("Pale chest", CHEST_CENTER, CHEST_SIZE, 1, detail=14), "torso")
    for v in chest.data.vertices:
        v.co.z -= .08 * max(0.0, -v.co.z) ** 2 * (1.0 + math.cos(4 * math.pi * v.co.x))
    chest.data.update()
    mark(stroke("Cream throat", [
        (0, -.255, 1.24), (0, -.215, 1.44), (0, -.140, 1.66), (0, -.098, 1.94),
        (0, -.150, 2.20), (0, -.210, 2.37)
    ], [.215, .178, .122, .092, .098, .120], 1, 12, 2, squash=(.74, 1.18)), "torso")

    goose_tail()
    goose_feet()
    mayoral_sash()
    chain_of_office()
    wings()
    goose_head()
    return SPEC
