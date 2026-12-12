"""Nettle, the Mosshollow tinker and inventor (fox). Unrigged look in the authored approval pose.
Metres-ish authoring units, Z up, face toward -Y; the look stage scales her to 1.00 x Willow."""
import math
import bmesh
import bpy
from mathutils import Vector, Matrix
import mosshollow_chars as shapes
from mosshollow_chars import eye, lathe, oval, stroke, block
from mosshollow_town_feet import clay_mat, fox_canid_paw
from mosshollow_town_feet_v3 import build_feet

SPEC = {
    "slug": "nettle", "template": "authored", "tier": "SUPPORT",
    "title": "Nettle", "subtitle": "Fox · tinker and inventor", "silLabel": "Nettle · 55°",
    "palette": ["C46C3C", "F2E2CC", "4D6FA3", "B87333", "302431"],
    "heightRelativeToWillow": 1.0, "willowHeightMetres": 1.865825,
    "spine": [.38, .68, 1.00, 1.26, 1.78], "eyeZ": 1.505, "bodyObject": "Fox coat",
    "heightExcludedChains": ["socket_main"], "footRadius": .122, "silhouetteAngle": 55,
    "arm": [(.19, -.01, 1.11), (.31, -.08, .89), (.34, -.24, .87)],
    "arm_R": [(-.19, -.01, 1.11), (-.32, -.09, .91), (-.34, -.25, .99)],
    "leg": [(.155, .015, .38), (.155, -.025, .23), (.155, -.085, .095)],
    "tailTip": (.56, .66, .74), "mouth": (0, -.435, 1.305, .044),
    "sockets": [
        {"name": "wrench", "bone": "hand_R", "position": (-.355, -.255, .995)},
        {"name": "gadget", "bone": "hand_L", "position": (.385, -.285, .915)},
    ],
}

# Slim fox body profile: (z, rx, ry, cy). Trim waist, soft hips, tapered shoulders.
PROFILE = [
    (.24, .135, .135, .045),
    (.37, .240, .215, .045),
    (.55, .264, .228, .035),
    (.78, .234, .204, .018),
    (1.00, .220, .190, -.002),
    (1.17, .190, .166, -.020),
    (1.30, .148, .140, -.034),
    (1.39, .118, .118, -.042),
]

HEAD_C = Vector((0.0, -.055, 1.470))
HEAD_R = Vector((.332, .288, .312))

CLOSE_UP = {
    "Head", "Tapered muzzle", "Chin", "Pale chest", "Velvet nose", "Eye", "Eye glint", "Brow",
    "Fox coat", "Haunch", "Fox ankle sock", "Fox ear", "Brush tail",
    "Forelimb", "Working paw", "Denim work apron", "Goggle rim", "Goggle lens",
    "Wrench open jaw", "Clockwork casing", "Clockwork dial",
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
    for a, b in zip(PROFILE, PROFILE[1:]):
        if z <= b[0]:
            t = (z - a[0]) / (b[0] - a[0])
            return tuple(a[i] * (1 - t) + b[i] * t for i in (1, 2, 3))
    return PROFILE[-1][1:]


def body_surface(angle, z, gap=0.0):
    rx, ry, cy = ring_at(z)
    return Vector(((rx + gap) * math.sin(angle), cy - (ry + gap) * math.cos(angle), z))


def head_surface(direction, gap=0.0):
    """Point and outward normal on the Head ellipsoid along direction vector."""
    d = Vector(direction).normalized()
    denom = math.sqrt((d.x / HEAD_R.x) ** 2 + (d.y / HEAD_R.y) ** 2 + (d.z / HEAD_R.z) ** 2)
    p = d / denom
    n = Vector((p.x / (HEAD_R.x ** 2), p.y / (HEAD_R.y ** 2), p.z / (HEAD_R.z ** 2))).normalized()
    return HEAD_C + p + n * gap, n


def fox_head():
    """Fox head with seamless cream lower-cheek fur mask and gentle fox cheek fullness."""
    head = mark(oval("Head", HEAD_C, HEAD_R, 0, detail=24), "head")
    head.data.materials.append(shapes.colors[1])  # cream lower-cheek mask
    # Warp latitude rings cleanly so one continuous edge loop separates russet upper skull
    # from the soft cream lower-cheek/jaw fox markings (zero stair-stepping!).
    # On UV sphere (24x12), ring index runs pole-to-pole; z in local unit sphere is sin(lat).
    split_z = -.18  # base height of fox cheek line in unit-sphere z
    for v in head.data.vertices:
        x, y, z = v.co
        # Only paint the front/side lower cheeks (angle from -Y front < ~115 deg).
        ang = abs(math.atan2(x, -y))
        front_factor = max(0.0, math.cos(min(math.pi * .5, ang * .72)))
        # Fox cheek line dips slightly at the nose bridge, rises gently over the outer cheeks,
        # and drops down behind the jawline.
        target_split = -.22 + .18 * math.sin(min(math.pi, ang * 1.15)) * front_factor - .45 * (1 - front_factor)
        # Smoothly shift vertices near z = -0.25 onto the curved fox cheek boundary.
        band = math.exp(-((z - split_z) / .38) ** 2)
        z_new = z + (target_split - split_z) * band
        # Re-project onto unit sphere to preserve round silhouette, plus gentle fox cheek taper.
        r_xy = math.hypot(x, y)
        new_r_xy = math.sqrt(max(1e-6, 1.0 - max(-.999, min(.999, z_new)) ** 2))
        scale_xy = new_r_xy / r_xy if r_xy > 1e-5 else 1.0
        nx, ny, nz = x * scale_xy, y * scale_xy, z_new
        # Slight fox cheek fullness on the lower sides & subtle crown taper.
        cheek_bulge = 1.0 + .085 * math.exp(-((nz + .30) / .28) ** 2) * (abs(nx) ** 1.3)
        crown_taper = 1.0 - .05 * max(0.0, nz - .30)
        v.co.x = nx * cheek_bulge * crown_taper
        v.co.y = ny
        v.co.z = nz
    head.data.update()
    # Assign cream material to polygons below the warped cheek ring on the front/sides.
    for poly in head.data.polygons:
        c = poly.center
        ang = abs(math.atan2(c.x, -c.y))
        front_factor = max(0.0, math.cos(min(math.pi * .5, ang * .72)))
        target_split = -.22 + .18 * math.sin(min(math.pi, ang * 1.15)) * front_factor - .45 * (1 - front_factor)
        poly.material_index = 1 if (c.z < target_split - .015 and ang < 1.95) else 0
    return head


def fox_ear(side, sign):
    """Plush, big cupped triangular fox ear with framed cream inner hollow and crisp dark tip."""
    knots = [
        (sign * .168, .005, 1.655),
        (sign * .220, .012, 1.745),
        (sign * .270, .022, 1.835),
        (sign * .308, .032, 1.910),
        (sign * .324, .038, 1.948),
    ]
    # Generous clay thickness so side view reads plush and solid, never paper-thin!
    widths = [.120, .126, .096, .050, .014]
    depths = [.078, .076, .062, .036, .014]
    path = shapes.catmull([Vector(p) for p in knots], 3)
    sides = 18
    verts = []
    faces = []
    ring_ts = []
    total = len(path) - 1
    for i, c in enumerate(path):
        seg = min(i // 3, len(knots) - 2)
        u = (i - seg * 3) / 3
        w = widths[seg] * (1 - u) + widths[seg + 1] * u
        d = depths[seg] * (1 - u) + depths[seg + 1] * u
        t_along = i / total
        ring_ts.append(t_along)
        tan = (path[min(i + 1, total)] - path[max(0, i - 1)]).normalized()
        across = Vector((tan.z, 0, -tan.x)).normalized()
        if sign < 0:
            across = -across
        fwd = Vector((0, -1, 0))
        ca, sa = math.cos(sign * .24), math.sin(sign * .24)
        across_r = Vector((across.x * ca - across.y * sa, across.x * sa + across.y * ca, across.z))
        fwd_r = Vector((fwd.x * ca - fwd.y * sa, fwd.x * sa + fwd.y * ca, fwd.z))
        for j in range(sides):
            ang = 2 * math.pi * j / sides
            s = math.sin(ang)
            co = math.cos(ang)
            depth_scale = .48 if co > 0 else 1.0
            cup = .20 * max(0, co) * (1 - t_along ** 1.5) * math.sin(math.pi * min(1, t_along * 1.15))
            pos = c + across_r * (w * s) + fwd_r * (d * (co * depth_scale - cup))
            verts.append(pos)
    for i in range(total):
        for j in range(sides):
            a = i * sides + j
            b = i * sides + (j + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    base_c = len(verts)
    verts.append(path[0] - Vector((0, 0, .025)))
    tip_c = len(verts)
    verts.append(path[-1] + (path[-1] - path[-2]).normalized() * .012)
    # Cap base first, then tip cap separately so material indices never interleave!
    for j in range(sides):
        faces.append(((j + 1) % sides, j, base_c))
    r = total * sides
    for j in range(sides):
        faces.append((r + j, r + (j + 1) % sides, tip_c))
    obj = mark(shapes.mesh("Fox ear", verts, faces, 0), "head")
    obj.data.materials.append(shapes.colors[1])  # cream inner
    obj.data.materials.append(shapes.colors[4])  # ink tip
    quad_count = total * sides
    for idx, poly in enumerate(obj.data.polygons):
        if idx < quad_count:
            ring_i = idx // sides
            col_j = idx % sides
            # Crisp ring-aligned boundaries: cream inner hollow framed cleanly by russet rim!
            col_dist = min(col_j, sides - col_j)
            is_front = col_dist < 2 and 1 <= ring_i <= total - 4
            if ring_i >= total - 2:
                poly.material_index = 2  # clean dark fox ear tip
            elif is_front:
                poly.material_index = 1  # framed cream inner ear
            else:
                poly.material_index = 0  # warm russet fur border & back
        elif idx >= quad_count + sides:
            poly.material_index = 2
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    for f in obj.data.polygons:
        f.use_smooth = True
    return obj


def brush_tail():
    """Big fluffy fox brush tail sweeping back-and-left (+X, +Y) so it reads boldly in every view and silhouette!
    Uses ring-warped vertices so the scalloped cream tip boundary is silky smooth with zero stair-stepping."""
    knots = [
        Vector((.00, .17, .44)),
        Vector((.12, .35, .39)),
        Vector((.28, .50, .42)),
        Vector((.44, .60, .52)),
        Vector((.54, .65, .65)),
        Vector((.58, .66, .75)),
    ]
    radii_k = [.078, .148, .182, .168, .105, .016]
    samples = 4
    path = shapes.catmull(knots, samples)
    widths = []
    for a, b in zip(radii_k, radii_k[1:]):
        widths.extend(a + (b - a) * j / samples for j in range(samples))
    widths.append(radii_k[-1])
    T, N, B = shapes.frames_along(path)
    sides = 20
    verts = []
    faces = []
    total = len(path) - 1
    split_ring = int(round(total * .62))
    # Build sample lookup along arc parameter t in [0, 1] so we can warp ring indices smoothly.
    def eval_ring(t_clamped, ang):
        pos_f = max(0.0, min(1.0, t_clamped)) * total
        i0 = min(total - 1, int(pos_f))
        frac = pos_f - i0
        c = path[i0].lerp(path[i0 + 1], frac)
        n = N[i0].lerp(N[i0 + 1], frac).normalized()
        b = B[i0].lerp(B[i0 + 1], frac).normalized()
        r = widths[i0] * (1 - frac) + widths[i0 + 1] * frac
        return c + (n * math.cos(ang) * 1.06 + b * math.sin(ang) * .96) * r

    for i in range(total + 1):
        t_base = i / total
        # Smooth bell-curve warp centered on split_ring to create a crisp 5-point scalloped fur tip!
        warp_amp = .052 * math.exp(-((i - split_ring) / 2.6) ** 2)
        for j in range(sides):
            ang = 2 * math.pi * j / sides
            t_warped = t_base + warp_amp * math.cos(5 * ang)
            verts.append(eval_ring(t_warped, ang))
    for i in range(total):
        for j in range(sides):
            a = i * sides + j
            b = i * sides + (j + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    base_c = len(verts)
    verts.append(path[0] - T[0] * .04)
    tip_c = len(verts)
    verts.append(path[-1] + T[-1] * .022)
    # Cap base first, then tip cap separately so material indices never interleave!
    for j in range(sides):
        faces.append(((j + 1) % sides, j, base_c))
    r = total * sides
    for j in range(sides):
        faces.append((r + j, r + (j + 1) % sides, tip_c))
    tail = mark(shapes.mesh("Brush tail", verts, faces, 0), "tail")
    tail.data.materials.append(shapes.colors[1])
    quad_count = total * sides
    for idx, poly in enumerate(tail.data.polygons):
        if idx < quad_count:
            ring_i = idx // sides
            poly.material_index = 1 if ring_i >= split_ring else 0
        elif idx >= quad_count + sides:
            poly.material_index = 1
    bm = bmesh.new()
    bm.from_mesh(tail.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(tail.data)
    bm.free()
    for f in tail.data.polygons:
        f.use_smooth = True
    return tail


def goggles():
    """Copper inventor goggles pushed comfortably up onto the forehead (well clear of the brows)."""
    rim_outer = .072
    rim_inner = .050
    cup_depth = .042
    centers = []
    normals = []
    for side, sign in (("L", 1), ("R", -1)):
        # Higher on the forehead so brows + russet fur band read cleanly underneath!
        p, n = head_surface(Vector((sign * .34, -.76, .82)), gap=.002)
        centers.append(p)
        normals.append(n)
        ref = Vector((0, 0, 1)) if abs(n.z) < .9 else Vector((1, 0, 0))
        u = ref.cross(n).normalized()
        v = n.cross(u).normalized()
        profile = [
            (-.012, rim_outer * .96),
            (.000, rim_outer),
            (.024, rim_outer * 1.02),
            (.036, rim_outer * .98),
            (cup_depth, rim_outer * .88),
            (cup_depth, rim_inner),
            (.020, rim_inner * .98),
        ]
        segs = 16
        verts = []
        faces = []
        for h, rad in profile:
            for j in range(segs):
                a = 2 * math.pi * j / segs
                verts.append(p + n * h + (u * math.cos(a) + v * math.sin(a)) * rad)
        for k in range(len(profile) - 1):
            for j in range(segs):
                a = k * segs + j
                b = k * segs + (j + 1) % segs
                faces.append((a, b, b + segs, a + segs))
        rim = mark(shapes.mesh("Goggle rim", verts, faces, 3), "head")
        bm = bmesh.new()
        bm.from_mesh(rim.data)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(rim.data)
        bm.free()
        for f in rim.data.polygons:
            f.use_smooth = True
        lens_c = p + n * (cup_depth - .014)
        lens = mark(oval("Goggle lens", lens_c, (rim_inner * 1.04, rim_inner * 1.04, .015), 1, detail=12), "head")
        rot_m = Matrix((u, v, n)).transposed().to_4x4()
        lens.rotation_euler = rot_m.to_euler()
        rivet_p = p + n * .014 + u * (-sign * rim_outer * 1.02)
        mark(oval("Goggle rivet", rivet_p, (.014, .014, .014), 3, detail=8), "head")
    mid = (centers[0] + centers[1]) * .5
    mid_n = (normals[0] + normals[1]).normalized()
    b0 = centers[0] + normals[0] * .018 + Vector((-.058, 0, 0))
    b1 = mid + mid_n * .024
    b2 = centers[1] + normals[1] * .018 + Vector((.058, 0, 0))
    mark(stroke("Goggle bridge", [b0, b1, b2], [.013, .015, .013], 3, 8, 2), "head")
    # Snug goggle strap starting dead-center at the goggle rivets and hugging the Head ellipsoid tightly.
    strap_pts = []
    n_pts = 23
    for i in range(n_pts):
        t = i / (n_pts - 1)
        ang = .46 + t * (2 * math.pi - .92)
        elev = .57 - .42 * math.sin(math.pi * t) ** .65
        d = Vector((math.sin(ang) * math.cos(elev), -math.cos(ang) * math.cos(elev), math.sin(elev)))
        pt, _ = head_surface(d, gap=.001)
        strap_pts.append(pt)
    mark(stroke("Goggle strap", strap_pts, .013, 4, 8, 1, squash=(1.0, .42)), "head")


def denim_apron():
    """Clean denim work apron draped snugly over the slim body with crossed back straps, pocket & bow."""
    radii = shapes.catmull([Vector((z, rx, ry)) for z, rx, ry, _ in PROFILE], 3)
    centres = shapes.catmull([Vector((0, cy, 0)) for _, _, _, cy in PROFILE], 3)

    def cloth(u, t):
        # Clean chest bib widening smoothly to waist and lower skirt.
        half = .58 + .74 * t + .18 * math.sin(math.pi * t)
        a = u * half
        z = 1.07 - .63 * t - .018 * u * u + .010 * math.sin(a * 2 + .2) * t * t
        i = next((k for k in range(len(radii) - 1) if radii[k + 1].x >= z), len(radii) - 2)
        mix = (z - radii[i].x) / (radii[i + 1].x - radii[i].x)
        r = radii[i].lerp(radii[i + 1], mix)
        cy = centres[i].lerp(centres[i + 1], mix).y
        fold = .025 + .007 * t + .005 * t * t * math.cos(4 * a)
        return Vector(((r.y + fold) * math.sin(a), cy - (r.z + fold) * math.cos(a), z))

    us = [j / 7 for j in range(-7, 8)]
    ts = [0, .08, .24, .44, .64, .82, .88, .93, 1.0]
    verts = [cloth(u, t) for t in ts for u in us]
    w = len(us)
    faces = [(r * w + j, (r + 1) * w + j, (r + 1) * w + j + 1, r * w + j + 1)
             for r in range(len(ts) - 1) for j in range(w - 1)]
    apron = mark(shapes.mesh("Denim work apron", verts, faces, 2), "torso")
    apron.data.materials.append(shapes.colors[1])  # crisp cream hem stripe
    for f in apron.data.polygons:
        f.material_index = int(f.index // (w - 1) == 6)
    mod = apron.modifiers.new("Apron thickness", "SOLIDIFY")
    mod.thickness = .013

    # Shoulder straps sampled densely along the body surface (samples=1 -> zero outward overshoot in Side view!).
    for sign in (-1, 1):
        bib_corner = cloth(sign * .82, .03)
        mark(oval("Bib rivet", bib_corner + Vector((0, -.011, 0)), (.013, .010, .013), 3, detail=8), "torso")
        strap_spec = [
            (sign * .52, 1.11, .008),
            (sign * .70, 1.15, .003),
            (sign * 1.10, 1.19, .001),
            (sign * 1.55, 1.18, .001),
            (sign * 2.00, 1.14, .001),
            (sign * 2.42, 1.07, .001),
            (sign * 2.80, .99, .001),
            (math.pi, .93, .003),
            (-sign * 2.86, .87, .001),
            (-sign * 2.55, .82, .001),
            (-sign * 2.30, .78, .001),
        ]
        strap_pts = [bib_corner] + [body_surface(a, z, g) for a, z, g in strap_spec]
        mark(stroke("Apron strap", strap_pts, .014, 2, 7, 1, (1.0, .40)), "torso")

    # Waist tie tucked snugly against the waist (samples=1 -> zero side nubs) and knotted neatly at the back.
    tie_angles = [1.05, 1.38, 1.75, 2.15, 2.55, 2.90, math.pi, -2.90, -2.55, -2.15, -1.75, -1.38, -1.05]
    tie_pts = [body_surface(a, .78, .003) for a in tie_angles]
    mark(stroke("Apron waist tie", tie_pts, .013, 2, 7, 1, (1.0, .48)), "torso")
    knot = body_surface(math.pi, .78, .014)
    for sign in (-1, 1):
        mark(stroke("Apron bow", [
            knot,
            knot + Vector((sign * .068, .016, .038)),
            knot + Vector((sign * .086, .008, .006)),
            knot,
            knot + Vector((sign * .054, .012, -.078)),
        ], [.011, .019, .016, .012, .013], 2, 7, 2, (1.0, .45)), "torso")

    # Sturdy front utility pocket with copper corner rivets, cream stitches, and a copper brass rule peeking out.
    p_ang = -.08
    p_c = body_surface(p_ang, .71, .034)
    pocket = mark(block("Work pocket", p_c, (.178, .032, .125), 2, .012), "torso")
    pocket.rotation_euler.z = p_ang
    n_p = Vector((math.sin(p_ang), -math.cos(p_ang), 0))
    t_p = Vector((math.cos(p_ang), math.sin(p_ang), 0))
    for sign in (-1, 1):
        rv = p_c + n_p * .018 + t_p * (sign * .072) + Vector((0, 0, .048))
        mark(oval("Pocket rivet", rv, (.012, .008, .012), 3, detail=8), "torso")
    for j in range(5):
        q = p_c + n_p * .018 + t_p * (-.054 + j * .026) + Vector((0, 0, .044))
        mark(stroke("Pocket stitch", [q, q + t_p * .013], .0034, 1, 4, 1), "torso")
    # Small copper tinker's caliper/rule peeking neatly from the pocket.
    tab_c = p_c + t_p * .038 + n_p * .003 + Vector((0, 0, .088))
    tab = mark(block("Pocket caliper", tab_c, (.036, .013, .085), 3, .006), "torso")
    tab.rotation_euler = (0, -.14, p_ang)


def wrench():
    """Chunky copper open-end spanner held cleanly in Nettle's right paw."""
    bot = Vector((-.315, -.275, .845))
    top = Vector((-.440, -.215, 1.265))
    d = (top - bot).normalized()
    u = Vector((d.z, 0, -d.x)).normalized()
    v = d.cross(u).normalized()
    # Main flat-rounded copper shaft (no z-fighting sleeve under fingers!).
    mark(stroke("Wrench shaft", [bot, top], [.022, .025], 3, 10, 2, squash=(1.25, .62)), "socket_main")
    grip = bot + (top - bot) * .35
    # Small decorative copper collar just above the paw for crisp silhouette break.
    mark(oval("Wrench collar", grip + d * .078, (.030, .024, .016), 3, detail=10), "socket_main")
    # Closed ring end at the bottom.
    ring_c = bot - d * .024
    ring_pts = [ring_c + (u * math.cos(a) + d * math.sin(a)) * .034 for a in [2 * math.pi * j / 12 for j in range(13)]]
    mark(stroke("Wrench ring end", ring_pts, .013, 3, 8, 1), "socket_main")
    # Iconic chunky open-end spanner jaw at the top (beefy flat-sided C cheeks + solid neck).
    jaw_c = top + d * .066 - u * .010
    jaw_pts = []
    for j in range(13):
        t = j / 12
        ang = math.radians(146) + t * math.radians(252)
        jaw_pts.append(jaw_c + (u * math.cos(ang) + d * math.sin(ang)) * .068)
    mark(stroke("Wrench open jaw", jaw_pts,
                [.026, .034, .038, .040, .040, .040, .040, .040, .040, .040, .038, .034, .026],
                3, 10, 1, squash=(1.0, .62)), "socket_main")
    mark(oval("Wrench neck", top + d * .006, (.042, .026, .044), 3, detail=10), "socket_main")
    return grip, d, u, v


def gripping_fingers_R(grip, d, u, v):
    """Three fur-coloured fingers + thumb wrapping cleanly around the wrench shaft.
    Note: u points inward (+X toward palm), and front = u x d points forward (-Y toward viewer)."""
    front = u.cross(d).normalized()
    # Three fingers emerge from the outer-back of the palm and wrap cleanly across the FRONT of the shaft.
    for k in (-1, 0, 1):
        c = grip + d * (k * .025)
        pts = [
            c + u * .020 - front * .030,
            c - u * .030 - front * .014,
            c - u * .032 + front * .024,
            c + u * .006 + front * .032,
        ]
        mark(stroke("Wrapping finger", pts, [.018, .019, .017, .012], 0, 8, 2, caps=2), "hand_R")
    # Thumb emerges from upper-inner palm (+u) and presses snugly onto the front of the shaft.
    th_c = grip + d * .036
    pts = [
        th_c + u * .036 - front * .010 - d * .014,
        th_c + u * .026 + front * .024,
        th_c - u * .006 + front * .032 + d * .004,
    ]
    mark(stroke("Wrapping thumb", pts, [.019, .018, .013], 0, 8, 2, caps=2), "hand_R")


def clockwork_gadget():
    """Little brass/copper clockwork gizmo cradled securely in Nettle's left paw."""
    c = Vector((.385, -.285, .915))
    fwd = Vector((.32, -.91, .25)).normalized()
    up = Vector((0, 0, 1))
    right = up.cross(fwd).normalized()
    up = fwd.cross(right).normalized()
    rot_m = Matrix((right, up, fwd)).transposed().to_4x4()

    drum = mark(oval("Clockwork casing", c, (.084, .084, .044), 3, detail=16), "hand_L")
    drum.rotation_euler = rot_m.to_euler()
    dial = mark(oval("Clockwork dial", c + fwd * .027, (.062, .062, .020), 1, detail=14), "hand_L")
    dial.rotation_euler = rot_m.to_euler()
    pin_p = c + fwd * .046
    mark(oval("Dial pin", pin_p, (.012, .012, .012), 3, detail=8), "hand_L")
    mark(stroke("Dial hand", [pin_p, pin_p + up * .044 + right * .012], .0055, 4, 6, 1), "hand_L")
    mark(stroke("Dial hand", [pin_p, pin_p + right * .035 - up * .014], .0055, 4, 6, 1), "hand_L")

    # Protruding copper cogwheel on upper-outer rim.
    cog_c = c + right * .058 + up * .048 - fwd * .006
    cog_hub = mark(oval("Clockwork cog", cog_c, (.044, .044, .015), 3, detail=14), "hand_L")
    cog_hub.rotation_euler = rot_m.to_euler()
    mark(oval("Cog hub", cog_c + fwd * .010, (.016, .016, .014), 1, detail=10), "hand_L")
    for j in range(8):
        a = j * math.pi / 4
        tp = cog_c + (right * math.cos(a) + up * math.sin(a)) * .048
        mark(oval("Cog tooth", tp, (.015, .015, .015), 3, detail=8), "hand_L")

    # Iconic copper T-shaped wind-up key (copper reads sharply against cream paper background!).
    key_base = c + up * .072 - right * .014
    key_top = key_base + up * .054 - right * .010
    mark(stroke("Windup stem", [key_base, key_top], .011, 3, 8, 1), "hand_L")
    for s in (-1, 1):
        loop_c = key_top + right * (s * .025) + up * .008
        lpts = [loop_c + (right * math.cos(a) * .023 + up * math.sin(a) * .017)
                for a in [2 * math.pi * k / 10 for k in range(11)]]
        mark(stroke("Windup bow", lpts, .0095, 3, 6, 1), "hand_L")

    # Cradling fingers curving snugly under and up the front-lower rim of the gadget.
    for k in (-1, 0, 1):
        fc = c - up * .068 + right * (k * .028) - fwd * .004
        pts = [
            fc - fwd * .040 - up * .010,
            fc - fwd * .006 - up * .018,
            fc + fwd * .030 - up * .004,
            fc + fwd * .044 + up * .020,
        ]
        mark(stroke("Cradling finger", pts, [.018, .020, .018, .011], 0, 8, 2, caps=2), "hand_L")
    return c


def nettle():
    shapes.PALETTES["nettle"] = SPEC["palette"]
    shapes.colors = shapes.palette("nettle")

    # Slim fox body + clean fluffy cream upper chest peeking smoothly above the denim apron neckline!
    mark(lathe("Fox coat", [(z, rx, ry, 0, cy) for z, rx, ry, cy in PROFILE], 0, 24, 2), "torso")
    chest = mark(oval("Pale chest", (0, -.144, 1.155), (.124, .062, .122), 1, detail=12), "torso")
    for v in chest.data.vertices:
        v.co.x *= 1 - .14 * max(0, v.co.z)
    chest.data.update()

    denim_apron()
    brush_tail()

    # Short sturdy legs and neat fox paws with darker russet ankle socks.
    mat_sock = clay_mat("nettle", "sock", "8C492B")
    for side, sign in (("L", 1), ("R", -1)):
        x = sign * .155
        mark(oval("Haunch", (x, .0, .285), (.115, .148, .208), 0, sign * .08, 20), "leg_" + side)
        build_feet("nettle", mark, side, sign, x=x, y=-.015, z0=0.0, s=1.0)

    # Left arm + cradling paw + clockwork gadget.
    mark(stroke("Forelimb", [(.19, -.01, 1.11), (.29, -.05, .98), (.33, -.13, .88), (.34, -.24, .87)],
                [.088, .078, .066, .056], 0, 10, 2), "arm_L")
    mark(oval("Working paw", (.360, -.275, .860), (.068, .066, .062), 0, .12, 12), "hand_L")
    clockwork_gadget()

    # Right arm + gripping paw + copper wrench.
    mark(stroke("Forelimb", [(-.19, -.01, 1.11), (-.30, -.06, 1.00), (-.34, -.14, .93), (-.34, -.24, .99)],
                [.088, .078, .066, .056], 0, 10, 2), "arm_R")
    grip, d, u, v = wrench()
    mark(oval("Working paw", grip + Vector((.020, .022, -.004)), (.066, .064, .066), 0, -.12, 12), "hand_R")
    gripping_fingers_R(grip, d, u, v)

    # Fox head with seamless cream lower-cheek markings + big plush triangular ears.
    fox_head()
    for side, sign in (("L", 1), ("R", -1)):
        fox_ear(side, sign)

    # Big dark tall-oval eyes + expressive inventor brows (R4).
    for side, sign in (("L", 1), ("R", -1)):
        x = sign * .136
        before = set(bpy.context.scene.objects)
        eye(x, -.320, 1.505, 1.08)
        for obj in set(bpy.context.scene.objects) - before:
            mark(obj, "head", ("Glint_" if obj.name.startswith("Eye glint") else "Eye_") + side)
        lift = .012 if sign > 0 else 0.0
        mark(stroke("Brow", [
            (sign * .088, -.315, 1.588 + lift),
            (sign * .138, -.297, 1.608 + lift),
            (sign * .192, -.270, 1.592 - lift * .35),
        ], [.009, .016, .006], 4, 8, 3), "head", "Brow_" + side)

    # Sleek pointed cream fox muzzle + softly tucked chin + small dark velvet nose.
    muzzle = mark(oval("Tapered muzzle", (0, -.292, 1.385), (.168, .228, .104), 1, detail=16), "head")
    for v in muzzle.data.vertices:
        tip = max(0, -v.co.y)
        v.co.x *= 1 - .64 * tip
        v.co.z *= 1 - .38 * tip
        v.co.z -= .16 * tip
    muzzle.data.update()
    mark(oval("Chin", (0, -.325, 1.318), (.082, .095, .042), 1, detail=10), "head")
    mark(oval("Velvet nose", (0, -.514, 1.375), (.042, .029, .027), 4, detail=10), "head")

    # Copper inventor goggles pushed comfortably up onto the upper forehead.
    goggles()

    return SPEC
