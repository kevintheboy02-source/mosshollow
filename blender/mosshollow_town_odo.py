"""Odo, the market trader (raccoon). Unrigged look in the authored approval pose.
Metres-ish authoring units, Z up, face toward -Y; the look stage scales him to 0.95 x Willow."""
import math
import bpy
from mathutils import Vector, Euler, Matrix
import mosshollow_chars as shapes
from mosshollow_chars import eye, lathe, oval, stroke, block
from mosshollow_town_feet import clay_mat, raccoon_handfoot
from mosshollow_town_feet_v3 import build_feet

SPEC = {
    "slug": "odo", "template": "authored", "tier": "SUPPORT",
    "title": "Odo", "subtitle": "Raccoon · market trader", "silLabel": "Odo · 50°",
    # 0 lavender-grey fur, 1 cream, 2 plum long coat, 3 mask charcoal, 4 ink, 5 leather/wood
    "palette": ["8E8496", "EEE3D3", "7E3F6E", "45404F", "302431", "A0694A"],
    "heightRelativeToWillow": 0.95, "willowHeightMetres": 1.865825,
    "spine": [0.36, 0.62, 0.94, 1.20, 1.80], "eyeZ": 1.505,
    "headObject": "Head", "bodyObject": "Plum long coat",
    # Round-bodied raccoon in a flared long coat: head slightly narrower than the coat hem.
    "headBodyRange": (0.85, 1.05),
    "heightExcludedChains": ["socket_main"], "footRadius": 0.135, "silhouetteAngle": 50,
    "arm": [(0.26, -0.02, 1.07), (0.38, -0.06, 0.85), (0.405, -0.19, 0.62)],
    "arm_R": [(-0.26, -0.02, 1.07), (-0.40, -0.11, 0.85), (-0.37, -0.34, 0.90)],
    "leg": [(0.19, 0.01, 0.36), (0.19, -0.03, 0.21), (0.19, -0.085, 0.095)],
    "tailTip": (0.44, 0.78, 0.61), "mouth": (0.0, -0.40, 1.312, 0.048),
    "sockets": [{"name": "trinket_tray", "bone": "hand_R", "position": (-0.37, -0.34, 0.90)}],
}

# Round-bellied raccoon body profile (z, rx, ry, cy).
PROFILE = [
    (0.23, 0.18, 0.17, 0.04),
    (0.35, 0.31, 0.28, 0.03),
    (0.55, 0.355, 0.315, 0.015),
    (0.76, 0.345, 0.305, 0.00),
    (0.96, 0.30, 0.265, -0.015),
    (1.12, 0.245, 0.215, -0.025),
    (1.25, 0.165, 0.155, -0.035),
]

HEAD_CENTER = Vector((0.0, -0.04, 1.48))
HEAD_RADII = Vector((0.378, 0.302, 0.308))

CLOSE_UP = {
    "Head", "Raccoon mask", "Eye patch", "Cream muzzle", "Chin", "Velvet nose",
    "Eye", "Eye glint", "Brow", "Raccoon ear",
    "Plum long coat", "Coat collar", "Coat lapel", "Pale chest",
    "Haunch", "Ringed tail",
    "Coat sleeve", "Raccoon paw",
}


def mark(obj, role, face="", ratio=0.32):
    obj["weight_chain"] = role
    if face:
        obj["face_role"] = face
    if not role.startswith("foot_") and obj.name.split(".")[0] not in CLOSE_UP and len(obj.data.polygons) > 32:
        reduction = obj.modifiers.new("Support mesh density", "DECIMATE")
        reduction.ratio = ratio
    return obj


def ring_at(z):
    if z <= PROFILE[0][0]:
        return PROFILE[0][1:]
    for a, b in zip(PROFILE, PROFILE[1:]):
        if z <= b[0]:
            t = (z - a[0]) / (b[0] - a[0])
            return tuple(a[i] * (1.0 - t) + b[i] * t for i in (1, 2, 3))
    return PROFILE[-1][1:]


def body_surface(angle, z, gap=0.0):
    rx, ry, cy = ring_at(z)
    return Vector(((rx + gap) * math.sin(angle), cy - (ry + gap) * math.cos(angle), z))


def coat_gap(z):
    # Fits snugly at the shoulders and flares gently into a cosy long coat at the hem.
    t = max(0.0, min(1.0, (1.17 - z) / (1.17 - 0.34)))
    return 0.022 + 0.026 * (t ** 1.2)


def coat_surface(angle, z, extra=0.0):
    return body_surface(angle, z, coat_gap(z) + extra)


def head_cheek_scale(sp):
    """Smooth raccoon cheek fullness built directly into the head mesh (no separate cheek balls)."""
    low = max(0.0, -sp)
    return 1.0 + 0.135 * math.sin(math.pi * min(1.0, low / 0.85)) ** 1.2


def head_surface(theta, phi, gap=0.0):
    """Point on the cheek-sculpted raccoon head ellipsoid.
    theta=0 is front (-Y), +theta is +X (left), phi=0 is equator, +phi is up (+Z).
    """
    ct = math.cos(theta)
    st = math.sin(theta)
    cp = math.cos(phi)
    sp = math.sin(phi)
    rx = HEAD_RADII.x * head_cheek_scale(sp) + gap
    ry = HEAD_RADII.y + gap
    rz = HEAD_RADII.z + gap
    return Vector((
        HEAD_CENTER.x + rx * cp * st,
        HEAD_CENTER.y - ry * cp * ct,
        HEAD_CENTER.z + rz * sp,
    ))


def build_head():
    # One continuous, soft clay raccoon head with integrated plump cheeks (no pasted-on cheek lumps).
    head = mark(oval("Head", tuple(HEAD_CENTER), tuple(HEAD_RADII), 0, detail=24), "head")
    for v in head.data.vertices:
        v.co.x *= head_cheek_scale(v.co.z)
        # Gentle dome softening on the top crown so the raccoon head feels wide and friendly.
        if v.co.z > 0.2:
            v.co.x *= 1.0 - 0.05 * (v.co.z - 0.2)
    head.data.update()

    # Upright rounded-triangular raccoon ears with warm cream lining (slightly softer tips than a cat).
    for side, sign in (("L", 1), ("R", -1)):
        ear = mark(oval("Raccoon ear", (sign * 0.255, -0.01, 1.768), (0.102, 0.058, 0.132), 0, sign * 0.34, 18), "head")
        for v in ear.data.vertices:
            up = max(0.0, v.co.z)
            v.co.x *= 1.0 - 0.40 * (up ** 1.45)
            v.co.y *= 1.0 - 0.30 * up
        ear.data.update()
        lining = mark(oval("Ear lining", (sign * 0.252, -0.055, 1.763), (0.060, 0.020, 0.084), 1, sign * 0.34, 14), "head")
        for v in lining.data.vertices:
            up = max(0.0, v.co.z)
            v.co.x *= 1.0 - 0.42 * (up ** 1.45)
        lining.data.update()

    # Bold horizontal charcoal raccoon bandit mask sweeping across the cheeks, outer temples,
    # and dipping gently at the center forehead between the eyes.
    nu, nv = 28, 10
    verts = []
    faces = []
    for iv in range(nv + 1):
        vv = -1.0 + 2.0 * iv / nv
        for iu in range(nu + 1):
            uu = -1.0 + 2.0 * iu / nu
            theta = uu * 1.24
            au = abs(uu)
            center_phi = 0.045 - 0.055 * math.exp(-(au / 0.24) ** 2) - 0.16 * (au ** 2.0)
            end_round = max(0.02, (max(0.0, 1.0 - uu * uu)) ** 0.50)
            half_h = (0.31 + 0.10 * math.sin(math.pi * min(1.0, au / 0.94)) ** 0.70) * end_round
            half_h = max(half_h, 0.24 * max(0.0, 1.0 - (au / 0.30) ** 2))
            phi = center_phi + vv * half_h
            edge = math.sqrt(min(1.0, (uu ** 6) + (vv ** 6)))
            gap = 0.010 * (1.0 - edge ** 2.0) - 0.014 * (edge ** 2.4)
            verts.append(head_surface(theta, phi, gap))
    w = nu + 1
    for iv in range(nv):
        for iu in range(nu):
            a = iv * w + iu
            faces.append((a, a + 1, a + w + 1, a + w))
    mark(shapes.mesh("Raccoon mask", verts, faces, 3), "head")

    # Unified soft cream eye-and-face fur (clover/heart shape connecting smoothly into the cream
    # muzzle below, with a gentle charcoal V-dip at the center forehead): sits cleanly proud of the
    # charcoal mask across both eyes so the eyes rest calmly on cream fur like Nana & Bramble,
    # framed cleanly by the wide horizontal charcoal raccoon mask wings on both cheeks!
    fu, fv = 28, 10
    fverts = []
    ffaces = []
    for iv in range(fv + 1):
        vv = -1.0 + 2.0 * iv / fv
        for iu in range(fu + 1):
            uu = -1.0 + 2.0 * iu / fu
            theta = uu * 0.68  # covers both eyes cleanly while leaving bold charcoal mask wings on the cheeks!
            au = abs(uu)
            # Soft heart/M-dip at top center forehead; merges smoothly downward into the cream muzzle.
            top_phi = 0.35 - 0.16 * math.exp(-(au / 0.26) ** 2) - 0.08 * (au ** 2.2)
            bot_phi = -0.32 + 0.17 * (au ** 1.4)
            end_round = max(0.02, (max(0.0, 1.0 - uu * uu)) ** 0.42)
            mid_phi = 0.5 * (top_phi + bot_phi)
            half_f = 0.5 * (top_phi - bot_phi) * end_round
            phi = mid_phi + vv * half_f
            # Flat-proud interior (power 6) so the cream fur never dips behind the charcoal mask near the eyes!
            edge = math.sqrt(min(1.0, (uu ** 6) + (vv ** 6)))
            gap = 0.0165 * (1.0 - edge ** 1.8) - 0.010 * (edge ** 2.4)
            fverts.append(head_surface(theta, phi, gap))
    fw = fu + 1
    for iv in range(fv):
        for iu in range(fu):
            a = iv * fw + iu
            ffaces.append((a, a + 1, a + fw + 1, a + fw))
    mark(shapes.mesh("Eye patch", fverts, ffaces, 1), "head")

    # Eyes (big dark tall-oval with single glint) and warm friendly tapered ink brows above the mask.
    for side, sign in (("L", 1), ("R", -1)):
        ex = sign * 0.148
        before = set(bpy.context.scene.objects)
        eye(ex, -0.324, 1.505, 1.08)
        for obj in set(bpy.context.scene.objects) - before:
            mark(obj, "head", ("Glint_" if obj.name.startswith("Eye glint") else "Eye_") + side)
        lift = 0.007 if sign > 0 else 0.0
        mark(stroke("Brow", [
            (sign * 0.098, -0.300, 1.622 + lift),
            (sign * 0.148, -0.282, 1.636 + lift),
            (sign * 0.200, -0.256, 1.620 - lift * 0.3),
        ], [0.009, 0.016, 0.006], 4, 8, 3), "head", "Brow_" + side)

    # Cream muzzle: friendly tapered raccoon snout + chin + cute velvet nose.
    muzzle = mark(oval("Cream muzzle", (0.0, -0.328, 1.380), (0.168, 0.150, 0.095), 1, detail=14), "head")
    for v in muzzle.data.vertices:
        tip = max(0.0, -v.co.y)
        v.co.x *= 1.0 - 0.34 * tip
        v.co.z -= 0.14 * tip
        if v.co.y < 0.0 and v.co.z < 0.25:
            g = math.exp(-(v.co.x / 0.28) ** 2) * max(0.0, 0.25 - v.co.z)
            v.co.y *= 1.0 - 0.16 * g
    muzzle.data.update()
    mark(oval("Chin", (0.0, -0.328, 1.304), (0.094, 0.070, 0.052), 1, detail=10), "head")
    mark(oval("Velvet nose", (0.0, -0.460, 1.412), (0.054, 0.036, 0.032), 4, detail=10), "head")


def build_long_coat():
    # Tailored plum long coat wrapping the plump torso, with a clean V-neck chest opening,
    # closed overlapping lower front (zero vertical crack), and a smooth back vent for the ringed tail.
    cols, rows = 28, 8

    def point(u, v, extra=0.0):
        # V-neck opens smoothly above v=0.45 (z ~ 0.71); below that, edges meet cleanly at front center.
        v_open = 0.44 * max(0.0, (v - 0.45) / 0.55) ** 1.15
        a_start = v_open
        # Overlap slightly at closed front so there is zero dark gap between left & right panels.
        if a_start < 0.01:
            a_start = -0.025
        angle = a_start + (2.0 * math.pi - 2.0 * a_start) * u
        back_vent = 0.075 * math.exp(-((angle - math.pi) / 0.36) ** 2)
        z_bot = 0.34 + back_vent
        z_top = 1.16 + 0.05 * (1.0 - math.cos(angle)) * 0.5
        z = z_bot + (z_top - z_bot) * v
        # Subtle step on overlapping left front flap (u close to 0) when closed.
        flap_lift = 0.006 * max(0.0, 1.0 - u / 0.08) * max(0.0, 1.0 - max(0.0, (v - 0.45) / 0.15))
        return coat_surface(angle, z, extra + flap_lift)

    coords = [point(j / cols, k / rows) for k in range(rows + 1) for j in range(cols + 1)]
    faces = []
    for k in range(rows):
        for j in range(cols):
            i = k * (cols + 1) + j
            faces.append((i, i + 1, i + cols + 2, i + cols + 1))
    coat = mark(shapes.mesh("Plum long coat", coords, faces, 2), "torso")
    mod = coat.modifiers.new("Coat thickness", "SOLIDIFY")
    mod.thickness = 0.015
    mod.offset = 0.2

    # Soft rolled hem edging along the bottom of the coat.
    mark(stroke("Coat hem", [point(j / cols, 0.0, 0.007) for j in range(cols + 1)], 0.009, 2, 6, 1), "torso")

    # Continuous tailored turned-down coat collar wrapping smoothly all around the back of the neck
    # from the left lapel notch to the right lapel notch.
    ccols, crows = 22, 3
    cverts = []
    cfaces = []
    for r in range(crows + 1):
        tr = r / crows
        for j in range(ccols + 1):
            u_c = j / ccols
            ang = 0.44 + (2.0 * math.pi - 0.88) * u_c
            back_boost = 0.5 * (1.0 - math.cos(ang))
            # Front ends dip smoothly to kiss the top of the folded lapels with no abrupt step.
            front_blend = math.sin(math.pi * u_c) ** 0.45
            z = 1.215 - (0.078 + 0.018 * (1.0 - front_blend)) * (tr ** 1.05) + 0.022 * back_boost * (1.0 - tr)
            gap = 0.005 + (0.044 * front_blend + 0.026 * (1.0 - front_blend)) * (tr ** 0.85) + 0.010 * back_boost * tr
            cverts.append(body_surface(ang, z, gap))
    cw = ccols + 1
    for r in range(crows):
        for j in range(ccols):
            i = r * cw + j
            cfaces.append((i, i + 1, i + cw + 1, i + cw))
    collar = mark(shapes.mesh("Coat collar", cverts, cfaces, 2), "torso")
    cmod = collar.modifiers.new("Collar thickness", "SOLIDIFY")
    cmod.thickness = 0.016

    # Tailored flat folded-back triangular coat lapels framing the cream chest V-opening.
    for sign in (-1, 1):
        lrows, lcols = 5, 2
        lverts = []
        lfaces = []
        for r in range(lrows + 1):
            t = r / lrows  # 0 = neckline, 1 = top button at z=0.72
            z = 1.155 - 0.435 * t
            a_in = sign * (0.45 * ((1.0 - t) ** 1.15) + 0.01)
            # Peak lapel width in the upper-middle chest, tapering cleanly at top & bottom.
            lapel_w = 0.08 + 0.24 * math.sin(math.pi * (t ** 0.72))
            for c in range(lcols + 1):
                s = c / lcols  # 0 = inner V-edge, 1 = outer lapel peak
                a = a_in + sign * lapel_w * s
                # Lift gently off the coat surface so the folded lapel reads crisply.
                lverts.append(coat_surface(a, z, 0.014 + 0.010 * s))
        lw = lcols + 1
        for r in range(lrows):
            for c in range(lcols):
                i = r * lw + c
                q = (i, i + 1, i + lw + 1, i + lw)
                lfaces.append(q if sign > 0 else tuple(reversed(q)))
        lap = mark(shapes.mesh("Coat lapel", lverts, lfaces, 2), "torso")
        lmod = lap.modifiers.new("Lapel thickness", "SOLIDIFY")
        lmod.thickness = 0.011

    # Front coat placket buttons (warm leather) sitting cleanly on the closed lower front.
    for z in (0.71, 0.58, 0.45):
        btn = mark(oval("Coat button", coat_surface(0.03, z, 0.022), (0.024, 0.013, 0.024), 5, detail=10), "torso")
        btn.rotation_euler.z = 0.03

    # Tailored leather half-belt tab at the small of the back with two cream buttons.
    back_belt = [coat_surface(math.pi + (-0.52 + 1.04 * j / 10), 0.67, 0.017) for j in range(11)]
    mark(stroke("Back coat belt", back_belt, 0.022, 5, 8, 1, (1.0, 0.45)), "torso")
    for a_off in (-0.42, 0.42):
        mark(oval("Belt button", coat_surface(math.pi + a_off, 0.67, 0.026), (0.018, 0.011, 0.018), 1, detail=8), "torso")

    # MANY POCKETS: 5 distinct, tidy, surface-hugging merchant pockets with flaps & cream stitches!
    def add_pocket(name, angle, z, w_size, h_size, depth=0.032, flap_color=5, has_note=False, has_button=True):
        c = coat_surface(angle, z, depth * 0.38)
        n = Vector((math.sin(angle), -math.cos(angle), 0.0))
        t_vec = Vector((math.cos(angle), math.sin(angle), 0.0))
        p = mark(block(name, c, (w_size, depth, h_size), 2, min(0.016, depth * 0.45)), "torso")
        p.rotation_euler = (0.0, 0.0, angle)
        flap_h = h_size * 0.34
        fc = c + n * (depth * 0.42) + Vector((0.0, 0.0, h_size * 0.36))
        flap = mark(block(name + " flap", fc, (w_size * 1.04, 0.018, flap_h), flap_color, 0.008), "torso")
        flap.rotation_euler = (-0.16, 0.0, angle)
        if has_button:
            bc = fc + n * 0.013 + Vector((0.0, 0.0, -flap_h * 0.12))
            btn = mark(oval("Pocket button", bc, (0.013, 0.008, 0.013), 1, detail=8), "torso")
            btn.rotation_euler.z = angle
        for j in (-1, 0, 1):
            sc = c + n * (depth * 0.56) + t_vec * (j * w_size * 0.26) + Vector((0.0, 0.0, -h_size * 0.32))
            mark(stroke("Pocket stitch", [sc - t_vec * 0.010, sc + t_vec * 0.010], 0.0032, 1, 4, 1, caps=0), "torso")
        if has_note:
            nc = c + n * (depth * 0.16) + t_vec * (w_size * 0.16) + Vector((0.0, 0.0, h_size * 0.54))
            note = mark(block("Pocket note", nc, (0.056, 0.010, 0.058), 1, 0.004), "torso")
            note.rotation_euler = (0.08, -0.18, angle)

    add_pocket("Lower left pocket", 0.58, 0.51, 0.150, 0.145, 0.036, flap_color=5, has_note=True)
    add_pocket("Lower right pocket", -0.58, 0.51, 0.150, 0.145, 0.036, flap_color=5)
    add_pocket("Chest pocket", 0.58, 0.89, 0.098, 0.096, 0.026, flap_color=5, has_button=True)
    add_pocket("Side right pocket", -1.24, 0.65, 0.125, 0.115, 0.030, flap_color=5)
    add_pocket("Side left pocket", 1.24, 0.65, 0.125, 0.115, 0.030, flap_color=5)


def build_ringed_tail():
    # Plush bushy ringed raccoon tail with RAZOR-CLEAN ring band assignments (by exact tube ring index!).
    knots = [
        Vector((0.00, 0.19, 0.45)),
        Vector((0.05, 0.38, 0.42)),
        Vector((0.17, 0.57, 0.45)),
        Vector((0.33, 0.71, 0.52)),
        Vector((0.44, 0.78, 0.61)),
    ]
    radii = [0.108, 0.138, 0.156, 0.142, 0.092]
    samples = 5
    path = shapes.catmull(knots, samples)
    widths = []
    for a, b in zip(radii, radii[1:]):
        widths.extend(a + (b - a) * j / samples for j in range(samples))
    widths.append(radii[-1])

    ns = 16
    capn = 3
    geo = shapes.Geo()
    shapes.tube(geo, path, widths, ns=ns, cap0=True, cap1=True, mat=0, squash=(1.05, 0.96), capn=capn)
    tail = mark(shapes.mesh("Ringed tail", geo.v, geo.f, 0), "tail")
    tail.data.materials.append(shapes.colors[3])  # slot 1 = charcoal rings

    # Tube face layout: (capn + len(path) + capn - 1) ring strips of ns quads each, then cap0 fan, then cap1 fan.
    n_path = len(path)
    n_ring_strips = capn + n_path + capn - 1
    body_quad_end = n_ring_strips * ns
    for idx, poly in enumerate(tail.data.polygons):
        if idx < body_quad_end:
            ring_strip = idx // ns
            # Convert ring_strip to normalized position t along the path rings [capn .. capn + n_path - 1].
            t = (ring_strip - capn + 0.5) / max(1, n_path - 1)
            # 3 crisp charcoal rings along the body + charcoal rounded tail tip!
            dark = (0.16 <= t < 0.30) or (0.44 <= t < 0.58) or (0.72 <= t < 0.86) or (t >= 0.92)
            poly.material_index = 1 if dark else 0
        elif idx < body_quad_end + ns:
            # cap0 (root inside body): lavender-grey
            poly.material_index = 0
        else:
            # cap1 (outer tail tip): dark charcoal
            poly.material_index = 1


def build_trinket_tray():
    # Substantial merchant's wooden-leather trinket tray/box held proudly in Odo's right paw (hand_R),
    # angled forward so the chunky storybook trinkets inside stand proud and read clearly in every view!
    pivot = Vector((-0.475, -0.375, 0.935))
    rot = Euler((0.36, 0.14, -0.20), "XYZ")
    xform = Matrix.Translation(pivot) @ rot.to_matrix().to_4x4()

    def place(obj, local_pos, local_rot=(0.0, 0.0, 0.0)):
        s = Matrix.Diagonal((obj.scale.x, obj.scale.y, obj.scale.z, 1.0))
        m = xform @ Matrix.Translation(Vector(local_pos)) @ Euler(local_rot, "XYZ").to_matrix().to_4x4() @ s
        obj.matrix_world = m
        return obj

    W, D, H = 0.295, 0.215, 0.076
    wall = 0.020

    # Tray base (leather/wood) + warm cream tray lining inside
    base = mark(block("Trinket tray", (0, 0, 0), (W, D, 0.020), 5, 0.007), "socket_main")
    place(base, (0, 0, -H * 0.5 + 0.010))
    lining = mark(block("Tray lining", (0, 0, 0), (W - wall * 1.6, D - wall * 1.6, 0.008), 1, 0.003), "socket_main")
    place(lining, (0, 0, -H * 0.5 + 0.022))

    # Four bevelled wooden tray walls + central divider (compartmentalized trader box!)
    for name, pos, sz in [
        ("Tray wall front", (0, -D * 0.5 + wall * 0.5, 0), (W, wall, H)),
        ("Tray wall back", (0, D * 0.5 - wall * 0.5, 0), (W, wall, H)),
        ("Tray wall left", (W * 0.5 - wall * 0.5, 0, 0), (wall, D, H)),
        ("Tray wall right", (-W * 0.5 + wall * 0.5, 0, 0), (wall, D, H)),
        ("Tray divider", (0.01, 0, -0.008), (0.013, D - wall * 1.5, H * 0.70)),
    ]:
        w_obj = mark(block(name, (0, 0, 0), sz, 5, 0.007), "socket_main")
        place(w_obj, pos)

    # Chunky side grip bar on the +X (body-facing) edge so Odo's right paw wraps securely around it!
    grip_a = xform @ Vector((W * 0.5 + 0.020, -0.060, -0.008))
    grip_b = xform @ Vector((W * 0.5 + 0.020, 0.060, -0.008))
    mark(stroke("Tray grip bar", [grip_a, grip_b], 0.017, 5, 10, 1), "socket_main")
    for sy in (-0.056, 0.056):
        p0 = xform @ Vector((W * 0.5 - 0.004, sy, -0.008))
        p1 = xform @ Vector((W * 0.5 + 0.020, sy, -0.008))
        mark(stroke("Grip strut", [p0, p1], 0.014, 5, 8, 1), "socket_main")

    # 4 bold, chunky storybook trinkets rising cleanly above the rim so they read at phone size & silhouette!
    # 1. Plump plum potion/perfume bottle with a cream cork (right compartment, back — stands proud!)
    vial_rings = [
        (0.000, 0.030), (0.012, 0.045), (0.050, 0.047), (0.078, 0.034),
        (0.096, 0.018), (0.122, 0.018), (0.129, 0.025), (0.138, 0.020),
    ]
    vial = mark(lathe("Plum vial", [(z, r, r, 0, 0) for z, r in vial_rings], 2, 14, 1), "socket_main")
    place(vial, (-0.068, 0.028, -H * 0.5 + 0.024), (0.08, 0.14, 0.0))
    cork = mark(oval("Vial cork", (0, 0, 0), (0.020, 0.020, 0.024), 1, detail=10), "socket_main")
    place(cork, (-0.047, 0.017, -H * 0.5 + 0.172), (0.08, 0.14, 0.0))

    # 2. Pocket compass / trader medallion propped up at a readable angle (left compartment, front)
    comp = mark(oval("Pocket compass", (0, 0, 0), (0.048, 0.048, 0.016), 2, detail=14), "socket_main")
    place(comp, (0.075, -0.022, -H * 0.5 + 0.066), (0.72, -0.08, 0.0))
    dial = mark(oval("Compass face", (0, 0, 0), (0.037, 0.037, 0.010), 1, detail=12), "socket_main")
    place(dial, (0.075, -0.028, -H * 0.5 + 0.073), (0.72, -0.08, 0.0))
    needle = mark(oval("Compass pin", (0, 0, 0), (0.007, 0.023, 0.006), 4, detail=8), "socket_main")
    place(needle, (0.075, -0.033, -H * 0.5 + 0.078), (0.72, -0.08, 0.40))

    # 3. Rolled cream parchment scroll with a plum ribbon band, standing tall in back left compartment
    scroll = mark(lathe("Mini scroll", [(z, 0.025, 0.025, 0, 0) for z in (-0.074, 0.074)], 1, 12, 1), "socket_main")
    place(scroll, (0.074, 0.038, -H * 0.5 + 0.084), (0.22, 0.46, 0.18))
    sband = mark(lathe("Scroll band", [(z, 0.028, 0.028, 0, 0) for z in (-0.012, 0.012)], 2, 12, 1), "socket_main")
    place(sband, (0.074, 0.038, -H * 0.5 + 0.084), (0.22, 0.46, 0.18))

    # 4. Chunky wooden thread bobbin wound with cream twine (right compartment, front)
    spool_rings = [
        (0.000, 0.032), (0.010, 0.032), (0.012, 0.024),
        (0.056, 0.024), (0.058, 0.032), (0.068, 0.032),
    ]
    spool = mark(lathe("Thread spool", [(z, r, r, 0, 0) for z, r in spool_rings], 5, 14, 1), "socket_main")
    spool.data.materials.append(shapes.colors[1])
    for poly in spool.data.polygons:
        ring = poly.index // 14
        poly.material_index = 1 if ring == 2 else 0
    place(spool, (-0.068, -0.042, -H * 0.5 + 0.026), (-0.15, -0.08, 0.0))

    grip_mid = (grip_a + grip_b) * 0.5
    grip_axis = (grip_b - grip_a).normalized()
    tray_up = (xform.to_3x3() @ Vector((0, 0, 1))).normalized()
    tray_in = (xform.to_3x3() @ Vector((1, 0, 0))).normalized()
    return grip_mid, grip_axis, tray_up, tray_in


def build_arms_and_hands(grip_mid, grip_axis, tray_up, tray_in):
    # Left arm (arm_L, +X): relaxed merchant pose near his left coat pocket.
    l_pts = [
        Vector((0.24, -0.02, 1.08)),
        Vector((0.35, -0.04, 0.92)),
        Vector((0.39, -0.09, 0.77)),
        Vector((0.40, -0.155, 0.675)),
    ]
    mark(stroke("Coat sleeve", [tuple(p) for p in l_pts], [0.118, 0.106, 0.092, 0.082], 2, 12, 2), "arm_L")
    l_dir = (l_pts[-1] - l_pts[-2]).normalized()
    cuff_l = mark(oval("Sleeve cuff", tuple(l_pts[-1]), (0.088, 0.088, 0.034), 2, detail=14), "arm_L")
    cuff_l.rotation_euler = l_dir.to_track_quat("Z", "Y").to_euler()
    mark(oval("Raccoon paw", (0.408, -0.195, 0.618), (0.075, 0.072, 0.075), 0, 0.10, 14), "hand_L")
    for k in (-1, 0, 1):
        mark(oval("Knuckle", (0.408 + k * 0.034, -0.256, 0.600), (0.024, 0.022, 0.026), 0, detail=8), "hand_L")

    # Right arm (arm_R, -X): smooth forward trader presentation curve, cuff aligned to wrist tangent!
    paw_pos = grip_mid + tray_in * 0.020 - tray_up * 0.012
    elbow = Vector((-0.40, -0.12, 0.85))
    wrist_dir = (paw_pos - elbow).normalized()
    cuff_pos = paw_pos - wrist_dir * 0.066
    r_pts = [
        Vector((-0.24, -0.02, 1.08)),
        Vector((-0.36, -0.07, 0.94)),
        elbow,
        cuff_pos,
    ]
    mark(stroke("Coat sleeve", [tuple(p) for p in r_pts], [0.118, 0.106, 0.094, 0.084], 2, 12, 2), "arm_R")
    cuff_r = mark(oval("Sleeve cuff", tuple(cuff_pos), (0.088, 0.088, 0.034), 2, detail=14), "arm_R")
    cuff_r.rotation_euler = wrist_dir.to_track_quat("Z", "Y").to_euler()
    mark(oval("Raccoon paw", tuple(paw_pos), (0.075, 0.075, 0.072), 0, -0.10, 14), "hand_R")

    # Three wrapping fingers curling cleanly underneath and around the tray grip bar + outer edge,
    # plus a clear thumb resting securely over the top-front rim of the tray!
    for k in (-1, 0, 1):
        c = grip_mid + grip_axis * (k * 0.032)
        pts = [
            c + tray_in * 0.034 - tray_up * 0.014,
            c + tray_in * 0.004 - tray_up * 0.036,
            c - tray_in * 0.032 - tray_up * 0.020,
            c - tray_in * 0.028 + tray_up * 0.020,
        ]
        mark(stroke("Wrapping finger", pts, [0.021, 0.022, 0.019, 0.013], 0, 9, 2, caps=2), "hand_R")
    tc = grip_mid - grip_axis * 0.044
    mark(stroke("Wrapping thumb", [
        tc + tray_in * 0.030 + tray_up * 0.016,
        tc - tray_in * 0.002 + tray_up * 0.038,
        tc - tray_in * 0.036 + tray_up * 0.034,
    ], [0.022, 0.020, 0.015], 0, 9, 2, caps=2), "hand_R")


def odo():
    shapes.PALETTES["odo"] = SPEC["palette"]
    shapes.colors = shapes.palette("odo")

    # Round raccoon torso + soft cream chest peek (fills the entire V-neck cleanly down behind the top button!).
    mark(lathe("Round raccoon body", [(z, rx, ry, 0.0, cy) for z, rx, ry, cy in PROFILE], 0, 18, 1), "torso")
    chest = mark(oval("Pale chest", (0.0, -0.212, 0.89), (0.148, 0.095, 0.275), 1, detail=10), "torso")
    for v in chest.data.vertices:
        v.co.y *= 1.0 - 0.14 * max(0.0, v.co.z) ** 2
    chest.data.update()

    # Signature plum long coat with tailored collar, lapels, and many pockets.
    build_long_coat()

    # Bushy ringed raccoon tail with crisp circular stripes.
    build_ringed_tail()

    # Short sturdy legs and dexterous raccoon hind feet with 4 spread digits.
    digit_mat = clay_mat("odo", "digit", "6E6478")
    for side, sign in (("L", 1), ("R", -1)):
        x = sign * 0.19
        mark(oval("Haunch", (x, 0.0, 0.255), (0.142, 0.160, 0.172), 0, sign * 0.08, 18), "leg_" + side)
        build_feet("odo", mark, side, sign, x=x, y=-.015, z0=0.0, s=1.0)

    # Trinket tray/box + sleeved arms gripping the tray properly.
    grip_mid, grip_axis, tray_up, tray_in = build_trinket_tray()
    build_arms_and_hands(grip_mid, grip_axis, tray_up, tray_in)

    # Raccoon head, ears, soft bandit mask, generous cream eye patches, big eyes, tapered muzzle.
    build_head()

    return SPEC
