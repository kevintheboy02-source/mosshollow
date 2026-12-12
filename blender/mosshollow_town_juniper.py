"""Juniper, the Mosshollow tunnel digger (mole). Unrigged look in the authored approval pose.
Metres-ish authoring units, Z up, face toward -Y; the look stage scales her to 0.70 x Willow."""
import math
import bmesh
import bpy
from mathutils import Vector
import mosshollow_chars as shapes
from mosshollow_chars import eye, lathe, oval, stroke, block
from mosshollow_town_feet import digging_claw
from mosshollow_town_feet_v3 import build_feet

SPEC = {
    "slug": "juniper", "template": "authored", "tier": "SUPPORT",
    "title": "Juniper", "subtitle": "Mole · tunnel digger", "silLabel": "Juniper · 35°",
    # 0 taupe-plum fur, 1 pink snout / cream, 2 clay overalls, 3 brass helmet & trim, 4 shared ink
    "palette": ["7D6A73", "E8C9B8", "B5653F", "C9A15A", "302431"],
    "heightRelativeToWillow": 0.70, "willowHeightMetres": 1.865825,
    "spine": [0.33, 0.56, 0.86, 1.14, 1.73], "eyeZ": 1.380, "bodyObject": "Mole coat",
    "heightExcludedChains": ["socket_main"], "footRadius": 0.155, "silhouetteAngle": 35,
    "arm": [(0.24, -0.02, 0.99), (0.39, -0.05, 0.80), (0.55, -0.09, 0.88)],
    "arm_R": [(-0.24, -0.02, 0.99), (-0.40, -0.08, 0.82), (-0.47, -0.22, 0.70)],
    "leg": [(0.19, 0.0, 0.33), (0.19, -0.04, 0.21), (0.19, -0.09, 0.095)],
    "tailTip": (0.0, 0.44, 0.31), "mouth": (0.0, -0.40, 1.21, 0.046),
    "sockets": [{"name": "shovel", "bone": "hand_L", "position": (0.615, -0.095, 0.88)}],
}

# z, rx, ry, cy : compact, low, sturdy mole body with soft pear belly and snug shoulders.
PROFILE = [
    (0.20, 0.18, 0.17, 0.03),
    (0.30, 0.305, 0.275, 0.025),
    (0.46, 0.340, 0.312, 0.015),
    (0.64, 0.335, 0.308, 0.005),
    (0.84, 0.310, 0.282, -0.01),
    (1.02, 0.276, 0.248, -0.02),
    (1.14, 0.225, 0.205, -0.03),
    (1.22, 0.165, 0.155, -0.035),
]

CLOSE_UP = {
    "Head", "Cream muzzle", "Chin", "Pale chest", "Velvet nose", "Eye", "Eye glint", "Brow",
    "Mole coat", "Haunch", "Trouser cuff",
    "Shovel forelimb", "Digging forelimb", "Digging paw", "Shovel paw",
    "Helmet dome", "Clay overalls", "Overalls bib", "Spade blade",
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


def overalls():
    # Clay overalls: full-seated lower trousers (no bare crotch gap), waist seam,
    # curved front bib with pocket & stitches, back panel, chunky shoulder straps,
    # brass bib buttons, and rolled trouser cuffs around each haunch.
    rings = []
    for z in (0.215, 0.255, 0.32, 0.46, 0.60, 0.715, 0.74):
        rx, ry, cy = ring_at(z)
        g = 0.022 if z < 0.715 else (0.024 if z == 0.715 else 0.015)
        rings.append((z, rx + g, ry + g, 0.0, cy))
    mark(lathe("Clay overalls", rings, 2, 26, 1), "torso")

    # Waistband piping tucked flush against the overalls waist seam.
    waist_pts = [surface(2 * math.pi * j / 24, 0.720, 0.023) for j in range(25)]
    mark(stroke("Waistband trim", waist_pts, 0.010, 2, 6, 1), "torso")

    # Front bib draped smoothly onto the chest surface; bottom tucks seamlessly behind waistband.
    us = [j / 5 for j in range(-5, 6)]
    zs = [0.70, 0.80, 0.91, 1.005]
    verts = []
    for z in zs:
        t = (z - zs[0]) / (zs[-1] - zs[0])
        half_ang = 0.68 - 0.14 * t
        for u in us:
            a = u * half_ang
            verts.append(surface(a, z, 0.022 + 0.006 * t))
    w = len(us)
    faces = [(r * w + j, (r + 1) * w + j, (r + 1) * w + j + 1, r * w + j + 1)
             for r in range(len(zs) - 1) for j in range(w - 1)]
    bib = mark(shapes.mesh("Overalls bib", verts, faces, 2), "torso")
    mod = bib.modifiers.new("Bib thickness", "SOLIDIFY")
    mod.thickness = 0.014
    mod.offset = -1.0

    # Soft rolled hem along top of front bib.
    top_pts = [surface(u * 0.54, 1.005, 0.028) for u in us]
    mark(stroke("Bib top hem", top_pts, 0.010, 2, 7, 1), "torso")

    # Back bib panel rising cleanly to meet the chunky shoulder straps.
    b_zs = [0.70, 0.80, 0.91]
    b_verts = []
    for z in b_zs:
        t = (z - b_zs[0]) / (b_zs[-1] - b_zs[0])
        half_ang = 0.68 - 0.14 * t
        for u in us:
            a = math.pi + u * half_ang
            b_verts.append(surface(a, z, 0.022 + 0.005 * t))
    b_faces = [(r * w + j, (r + 1) * w + j, (r + 1) * w + j + 1, r * w + j + 1)
               for r in range(len(b_zs) - 1) for j in range(w - 1)]
    back_bib = mark(shapes.mesh("Back bib", b_verts, b_faces, 2), "torso")
    bmod = back_bib.modifiers.new("Back bib thickness", "SOLIDIFY")
    bmod.thickness = 0.014
    bmod.offset = -1.0

    # Wide, sturdy clay shoulder straps curving snugly over the shoulders.
    for sign in (-1, 1):
        p0 = surface(sign * 0.45, 0.985, 0.036)
        p1 = surface(sign * 0.54, 1.065, 0.032)
        p2 = Vector((sign * 0.168, -0.015, 1.135))
        p3 = surface(math.pi - sign * 0.52, 1.055, 0.032)
        p4 = surface(math.pi - sign * 0.44, 0.895, 0.032)
        mark(stroke("Shoulder strap", [p0, p1, p2, p3, p4],
                    [0.034, 0.035, 0.036, 0.035, 0.033], 2, 10, 3, squash=(1.0, 0.46)), "torso")
        # Chunky round brass overall button at each front strap attachment.
        btn = surface(sign * 0.45, 0.968, 0.048)
        b_obj = mark(oval("Brass button", btn, (0.032, 0.015, 0.032), 3, detail=12), "torso")
        b_obj.rotation_euler.z = sign * 0.45

    # Front bib pocket with tidy cream blanket stitches.
    p_center = surface(0.0, 0.855, 0.038)
    mark(block("Bib pocket", p_center, (0.180, 0.032, 0.125), 2, 0.014), "torso")
    for j in range(5):
        x = -0.064 + j * 0.032
        y = p_center.y - 0.020
        mark(stroke("Pocket stitch", [(x, y, 0.905), (x, y - 0.002, 0.888)],
                    0.0040, 1, 5, 1, caps=1), "torso")
    # Tidy cream running stitches across front waist.
    for j in range(7):
        a = -0.54 + j * 0.18
        mark(stroke("Waist stitch", [surface(a - 0.026, 0.720, 0.036),
                                     surface(a + 0.026, 0.720, 0.036)],
                    0.0040, 1, 5, 1, caps=1), "torso")

    # Rolled clay trouser cuffs hugging the upper haunches cleanly with no gap.
    for side, sign in (("L", 1), ("R", -1)):
        x = sign * 0.19
        cuff_rings = [
            (0.210, 0.155, 0.174, x, 0.0),
            (0.228, 0.168, 0.186, x, 0.0),
            (0.262, 0.166, 0.184, x, 0.0),
            (0.320, 0.164, 0.182, x, 0.008),
            (0.375, 0.155, 0.172, x, 0.012),
        ]
        mark(lathe("Trouser cuff", cuff_rings, 2, 20, 1), "leg_" + side)


def miner_helmet():
    # Compact, rounded-dome vintage brass miner helmet with a sturdy front visor peak
    # and clearly UNLIT recessed headlamp. Tilted slightly back so brows and eyes stay open.
    tilt = -0.13
    origin = Vector((0.0, -0.030, 1.445))

    def to_world(p):
        y = p.y * math.cos(tilt) - p.z * math.sin(tilt)
        z = p.y * math.sin(tilt) + p.z * math.cos(tilt)
        return origin + Vector((p.x, y, z))

    # Snug, rounder-domed vintage miner helmet (less flat plateau, clear forward miner peak).
    dome_rings = [
        (0.055, 0.396, 0.346, 0.0, 0.0),
        (0.068, 0.424, 0.398, 0.0, -0.040),  # forward miner visor peak
        (0.088, 0.420, 0.392, 0.0, -0.036),  # soft rolled brim top
        (0.106, 0.388, 0.342, 0.0, -0.004),  # snug dome base
        (0.172, 0.362, 0.322, 0.0, -0.002),
        (0.236, 0.295, 0.264, 0.0, 0.0),
        (0.282, 0.192, 0.174, 0.0, 0.0),
        (0.304, 0.082, 0.074, 0.0, 0.0),
        (0.310, 0.015, 0.015, 0.0, 0.0),
    ]
    dome = mark(lathe("Helmet dome", dome_rings, 3, 28, 1), "head")
    dome.location = origin
    dome.rotation_euler.x = tilt

    # Rich clay leather hatband hugging right above the brim.
    band_pts = []
    for j in range(29):
        a = 2 * math.pi * j / 28
        p = Vector((0.392 * math.sin(a), -0.346 * math.cos(a), 0.114))
        band_pts.append(to_world(p))
    mark(stroke("Helmet band", band_pts, 0.022, 2, 8, 1), "head")

    # Classic vintage miner's center crown rib (brass).
    ridge_pts = [
        to_world(Vector((0.0, -0.314, 0.178))),
        to_world(Vector((0.0, -0.205, 0.278))),
        to_world(Vector((0.0, 0.0, 0.316))),
        to_world(Vector((0.0, 0.205, 0.278))),
        to_world(Vector((0.0, 0.314, 0.178))),
    ]
    mark(stroke("Helmet ridge", ridge_pts, [0.018, 0.026, 0.030, 0.026, 0.018],
                3, 8, 2, squash=(0.75, 1.0)), "head")

    # Unlit miner headlamp mounted squarely on the front brow.
    lamp_pos = to_world(Vector((0.0, -0.352, 0.176)))
    plate = mark(block("Lamp bracket", to_world(Vector((0.0, -0.334, 0.174))),
                       (0.118, 0.044, 0.098), 2, 0.014), "head")
    plate.rotation_euler.x = tilt - 0.12

    # Brass lamp body pointing forward (-Y). Bezel ends at -0.068 so the recessed dark housing,
    # unlit dusky glass lens, brass outer rim ring, and cross-guard sit proudly on the front!
    lamp_rings = [
        (-0.020, 0.056, 0.056, 0.0, 0.0),
        (0.016, 0.066, 0.066, 0.0, 0.0),
        (0.052, 0.075, 0.075, 0.0, 0.0),
        (0.068, 0.078, 0.078, 0.0, 0.0),
    ]
    bezel = mark(lathe("Lamp bezel", lamp_rings, 3, 22, 1), "head")
    bezel.location = lamp_pos
    bezel.rotation_euler.x = math.pi / 2 + tilt - 0.08

    # Forward direction vector of the lamp axis (matching bezel tilt).
    la = tilt - 0.08
    fwd = Vector((0.0, -math.cos(la), -math.sin(la)))
    up_l = Vector((0.0, -math.sin(la), math.cos(la)))
    rt_l = Vector((1.0, 0.0, 0.0))

    # Rolled brass front rim ring framing the recessed unlit glass cleanly.
    rim_c = lamp_pos + fwd * 0.076
    rim_pts = [rim_c + (rt_l * math.cos(2 * math.pi * j / 20) + up_l * math.sin(2 * math.pi * j / 20)) * 0.070
               for j in range(21)]
    mark(stroke("Lamp bezel rim", rim_pts, 0.013, 3, 8, 1), "head")

    # Dark ink shadow recess + matte taupe-plum UNLIT glass lens (clearly not glowing!).
    recess = mark(oval("Lamp recess", lamp_pos + fwd * 0.070, (0.066, 0.010, 0.066), 4, detail=14), "head")
    recess.rotation_euler.x = la
    lens = mark(oval("Lamp lens", lamp_pos + fwd * 0.075, (0.055, 0.012, 0.055), 0, detail=14), "head")
    lens.rotation_euler.x = la

    # Protective brass wire cross-guard across the unlit glass lens.
    gc = lamp_pos + fwd * 0.086
    mark(stroke("Lamp guard", [gc - rt_l * 0.062, gc + rt_l * 0.062], 0.0055, 3, 6, 1), "head")
    mark(stroke("Lamp guard", [gc - up_l * 0.062, gc + up_l * 0.062], 0.0055, 3, 6, 1), "head")


def star_snout():
    # Tapered soft pink mole snout projecting gently forward (unmistakable mole profile!),
    # crowned with a cozy 6-petal clay star rosette (top, bottom, and two pairs of lateral rays
    # so it reads cleanly as a mole star nose, never like buck teeth) around a velvet nose button.
    muzzle = mark(oval("Cream muzzle", (0.0, -0.340, 1.300), (0.132, 0.195, 0.090), 1, detail=20), "head")
    for v in muzzle.data.vertices:
        tip = max(0.0, -v.co.y)
        v.co.x *= 1.0 - 0.60 * tip
        v.co.z *= 1.0 - 0.44 * tip
        v.co.z -= 0.06 * tip
    muzzle.data.update()

    # Soft chin tucked below the snout for mouth visemes.
    mark(oval("Chin", (0.0, -0.320, 1.224), (0.098, 0.086, 0.052), 1, detail=12), "head")

    # Cozy 6-petal star-nose rosette rotated 30° (rays at 30°, 90°, 150°, 210°, 270°, 330°):
    # one central top ray, one central bottom ray, two balanced lateral pairs — soft clay flower look!
    nose_c = Vector((0.0, -0.512, 1.298))
    for k in range(6):
        ang = k * (2 * math.pi / 6) + math.pi / 6
        dx = math.cos(ang)
        dz = math.sin(ang)
        # Slightly longer lateral rays, gentler bottom ray so it hugs the snout smoothly.
        ray_len = 0.064 + 0.014 * abs(dx) - (0.012 if dz < -0.8 else 0.0)
        p0 = nose_c + Vector((dx * 0.010, 0.026, dz * 0.010))
        p1 = nose_c + Vector((dx * ray_len * 0.58, 0.008, dz * ray_len * 0.58))
        p2 = nose_c + Vector((dx * ray_len, 0.020, dz * ray_len))
        mark(stroke("Star ray", [p0, p1, p2], [0.025, 0.024, 0.014], 1, 8, 1, caps=1), "head")

    # Small dark velvet nose button right in the center of the pink star (per R4).
    mark(oval("Velvet nose", (0.0, -0.530, 1.300), (0.036, 0.024, 0.028), 4, detail=14), "head")


def digging_paws_and_shovel():
    # RIGHT ARM (-X): natural gentle bend showcasing Juniper's HUGE broad mole digging paw!
    mark(stroke("Digging forelimb",
                [(-0.22, -0.02, 0.99), (-0.36, -0.06, 0.85), (-0.43, -0.15, 0.74)],
                [0.118, 0.106, 0.092], 0, 12, 2), "arm_R")

    # Broad paddle-shaped digging paw turned forward/outward so palm & blunt claws read boldly.
    paw_c = Vector((-0.480, -0.225, 0.680))
    paw = mark(oval("Digging paw", paw_c, (0.148, 0.070, 0.135), 0, detail=20), "hand_R")
    paw.rotation_euler = (0.12, 0.16, -0.26)
    bpy.context.view_layer.update()
    paw_m = paw.matrix_world.to_3x3().normalized()

    # Centered soft pink palm pad sitting cleanly proud of the paw's front face (zero uneven clipping!).
    pad_c = paw_c + paw_m @ Vector((0.0, -0.052, -0.005))
    pad = mark(oval("Palm pad", pad_c, (0.088, 0.026, 0.078), 1, detail=14), "hand_R")
    pad.rotation_euler = paw.rotation_euler

    # 4 thick, stout, blunt clay digging claws fanning neatly along the lower/outer rim of the giant paw.
    claw_specs = [
        (-0.82, -0.45, 0.090),
        (-0.44, -0.82, 0.102),
        (0.02, -0.94, 0.100),
        (0.46, -0.80, 0.088),
    ]
    for lx, lz, clen in claw_specs:
        base_local = Vector((lx * 0.112, -0.005, lz * 0.102))
        dir_local = Vector((lx * 0.58, -0.24, lz * 0.82)).normalized()
        p0 = paw_c + paw_m @ base_local
        p1 = paw_c + paw_m @ (base_local + dir_local * (clen * 0.52) + Vector((0.0, -0.010, 0.0)))
        p2 = paw_c + paw_m @ (base_local + dir_local * clen + Vector((0.0, -0.018, 0.0)))
        mark(stroke("Digging claw", [p0, p1, p2], [0.036, 0.031, 0.017], 1, 8, 2, caps=1), "hand_R")

    # LEFT ARM (+X): relaxed, cozy natural elbow bend into the upright shovel grip!
    mark(stroke("Shovel forelimb",
                [(0.22, -0.02, 0.99), (0.38, -0.05, 0.81), (0.54, -0.08, 0.88)],
                [0.118, 0.106, 0.092], 0, 12, 2), "arm_L")

    # Shovel geometry: standing cleanly on +X outside the body/foot so both the D-grip
    # handle and broad curved spade blade separate cleanly in the 35° silhouette.
    s_bot = Vector((0.635, -0.085, 0.38))   # top of spade collar (tip rests at z ~ 0.04)
    s_top = Vector((0.610, -0.095, 1.07))   # base of D-grip
    s_dir = (s_top - s_bot).normalized()
    grip = s_bot + (s_top - s_bot) * 0.72   # z ~ 0.88

    # Sturdy wooden shovel shaft in brass-tan [3].
    mark(stroke("Shovel shaft", [s_bot - s_dir * 0.04, s_top], [0.026, 0.024], 3, 12, 1), "socket_main")

    # Right-handed local frame around the shaft:
    # u_right ≈ +X (outward), v_front ≈ -Y (truly toward viewer!).
    u_right = Vector((0.0, 1.0, 0.0)).cross(s_dir).normalized()
    v_front = u_right.cross(s_dir).normalized()

    # Open D-grip handle at top of shaft: brass fork [3], warm clay wood grip bar [2].
    d_base = s_top
    d_L1 = d_base + u_right * 0.078 + s_dir * 0.048
    d_L2 = d_base + u_right * 0.088 + s_dir * 0.140
    d_R2 = d_base - u_right * 0.088 + s_dir * 0.140
    d_R1 = d_base - u_right * 0.078 + s_dir * 0.048
    mark(stroke("D-grip fork", [d_L2, d_L1, d_base, d_R1, d_R2],
                [0.018, 0.020, 0.024, 0.020, 0.018], 3, 10, 2), "socket_main")
    mark(stroke("D-grip bar", [d_L2, d_R2], [0.023, 0.023], 2, 10, 1), "socket_main")

    # Brass socket collar connecting shaft to blade.
    collar = mark(lathe("Blade collar", [
        (-0.07, 0.040, 0.030, 0.0, 0.0),
        (0.0, 0.038, 0.036, 0.0, 0.0),
        (0.07, 0.032, 0.032, 0.0, 0.0),
    ], 3, 14, 1), "socket_main")
    collar.location = s_bot
    collar.rotation_euler = (0.04, -0.06, 0.0)

    # Wide, curved, rounded-pointed iron spade blade in matte taupe-steel [0] with a bright
    # brass [3] top foot-step & central rib and a warm cream [1] worn digging edge!
    blade_W, blade_H = 0.140, 0.34
    nu, nv = 10, 8
    verts = []
    faces = []

    def build_face(front):
        base = len(verts)
        for j in range(nv + 1):
            t = j / nv  # 0 = bottom tip (z ~ 0.025), 1 = top shoulders (z ~ 0.365)
            w_scale = math.sin(min(1.0, t * 1.15) * math.pi / 2) ** 0.55
            if t > 0.85:
                w_scale *= 1.0 - 0.10 * ((t - 0.85) / 0.15) ** 2
            for i in range(nu + 1):
                s = -1.0 + 2.0 * i / nu
                x_loc = s * blade_W * w_scale
                z_loc = (t - 1.0) * blade_H
                scoop = 0.026 * (1.0 - s * s) + 0.012 * (1.0 - t)
                thick = (0.012 if front else -0.012) * (0.45 + 0.55 * math.sqrt(max(0.0, 1.0 - s * s * 0.85)))
                y_loc = scoop + thick
                p_world = s_bot + u_right * x_loc + v_front * y_loc + s_dir * z_loc
                verts.append(p_world)
        for j in range(nv):
            for i in range(nu):
                a = base + j * (nu + 1) + i
                q = (a, a + 1, a + nu + 2, a + nu + 1)
                faces.append(q if front else tuple(reversed(q)))

    build_face(True)
    build_face(False)
    stride = (nv + 1) * (nu + 1)
    for j in range(nv):
        a0, a1 = j * (nu + 1), (j + 1) * (nu + 1)
        faces.append((a0, a1, stride + a1, stride + a0))
        b0, b1 = j * (nu + 1) + nu, (j + 1) * (nu + 1) + nu
        faces.append((b1, b0, stride + b0, stride + b1))
    for i in range(nu):
        t0, t1 = nv * (nu + 1) + i, nv * (nu + 1) + i + 1
        faces.append((t0, t1, stride + t1, stride + t0))
        c0, c1 = i, i + 1
        faces.append((c1, c0, stride + c0, stride + c1))

    spade = mark(shapes.mesh("Spade blade", verts, faces, 0), "socket_main")
    spade.data.materials.append(shapes.colors[1])  # cream worn digging tip
    bm = bmesh.new()
    bm.from_mesh(spade.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(spade.data)
    bm.free()
    for f in spade.data.polygons:
        f.use_smooth = True
        # Give the bottom worn digging edge a subtle bright cream steel sheen band.
        if f.center.z < s_bot.z - blade_H * 0.72:
            f.material_index = 1

    mark(stroke("Blade rib", [s_bot + v_front * 0.032, s_bot + v_front * 0.028 - s_dir * 0.15],
                [0.023, 0.008], 3, 8, 2), "socket_main")
    mark(stroke("Blade step", [s_bot - u_right * 0.122 + v_front * 0.008, s_bot + u_right * 0.122 + v_front * 0.008],
                0.015, 3, 8, 1), "socket_main")

    # Big left digging paw behind/inside the shaft, with 3 sturdy fingers + cream digging claws
    # wrapping unmistakably across the FRONT (+v_front = -Y) of the shovel handle!
    mark(oval("Shovel paw", grip - u_right * 0.046 - v_front * 0.028,
              (0.110, 0.084, 0.102), 0, 0.12, 18), "hand_L")
    for k in (-1, 0, 1):
        c = grip + s_dir * (k * 0.039)
        # Angle t=pi is -u_right (palm side), t=pi/2 is +v_front (FRONT of shaft), t=0 is +u_right.
        pts = [c + (u_right * math.cos(t) + v_front * math.sin(t)) * 0.045 for t in (3.0, 2.25, 1.45, 0.70)]
        mark(stroke("Wrapping finger", pts, [0.028, 0.029, 0.026, 0.021], 0, 8, 2, caps=1), "hand_L")
        c_pts = [c + (u_right * math.cos(t) + v_front * math.sin(t)) * 0.044 for t in (0.75, 0.25, -0.25)]
        mark(stroke("Digging claw", c_pts, [0.022, 0.019, 0.012], 1, 7, 1, caps=1), "hand_L")


def juniper():
    shapes.PALETTES["juniper"] = SPEC["palette"]
    shapes.colors = shapes.palette("juniper")

    # Compact low mole body.
    mark(lathe("Mole coat", [(z, rx, ry, 0.0, cy) for z, rx, ry, cy in PROFILE], 0, 26, 2), "torso")

    # Soft pale pink-cream chest ruff peeking gracefully above the overalls bib.
    chest = mark(oval("Pale chest", (0.0, -0.220, 1.025), (0.165, 0.095, 0.165), 1, detail=12), "torso")
    for v in chest.data.vertices:
        v.co.y *= 1.0 - 0.18 * max(0.0, v.co.z) ** 2
    chest.data.update()

    # Clay overalls (lower seat, waistband, bib, pocket, straps, brass buttons, leg cuffs).
    overalls()

    # Short stubby mole tail peeking below the back of the overalls.
    mark(stroke("Stubby tail",
                [(0.0, 0.27, 0.34), (0.0, 0.37, 0.32), (0.0, 0.44, 0.31)],
                [0.068, 0.056, 0.022], 0, 10, 2), "tail")

    # Short sturdy legs and broad burrowing mole feet with digging claws.
    for side, sign in (("L", 1), ("R", -1)):
        x = sign * 0.19
        mark(oval("Haunch", (x, -0.01, 0.235), (0.142, 0.160, 0.165), 0, sign * 0.06), "leg_" + side)
        build_feet("juniper", mark, side, sign, x=x, y=-.015, z0=0.0, s=1.0)

    # Huge digging paws + upright shovel.
    digging_paws_and_shovel()

    # Head: smooth, plush, softly broad mole head (cheeks sculpted directly into the head mesh
    # for a silky clay look with zero lumpy cheek creases!).
    head = mark(oval("Head", (0.0, -0.035, 1.345), (0.402, 0.338, 0.296), 0, detail=24), "head")
    for v in head.data.vertices:
        # Soft plush lower cheek fullness without any sharp pinch.
        if v.co.z < 0.0:
            v.co.x *= 1.0 + 0.07 * (-v.co.z)
            if v.co.y < 0.0:
                v.co.y -= 0.04 * (-v.co.z) * (1.0 - v.co.x * v.co.x)
    head.data.update()

    # Big dark tall-oval eyes with cream glints and warm, friendly ink brows (per R4).
    for side, sign in (("L", 1), ("R", -1)):
        x = sign * 0.162
        before = set(bpy.context.scene.objects)
        eye(x, -0.342, 1.380, 1.15)
        for obj in set(bpy.context.scene.objects) - before:
            mark(obj, "head", ("Glint_" if obj.name.startswith("Eye glint") else "Eye_") + side)
        mark(stroke("Brow",
                    [(sign * 0.102, -0.345, 1.478),
                     (sign * 0.162, -0.322, 1.494),
                     (sign * 0.220, -0.292, 1.470)],
                    [0.010, 0.017, 0.007], 4, 8, 3), "head", "Brow_" + side)

    # Tapered pink star-ish mole snout + velvet nose.
    star_snout()

    # Vintage rounded brass miner helmet with clearly unlit headlamp.
    miner_helmet()

    return SPEC
