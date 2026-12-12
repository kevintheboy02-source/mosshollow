"""Species-specific stylized matte-clay foot archetypes for Mosshollow Town.

Every builder creates left & right feet grounded flush at sole z = z0 (default 0.0),
tagged with mark(obj, "foot_" + side) (plus optional ankle cuffs on "leg_" + side),
using smooth matte clay (roughness 0.84) and mid-value hued colours (never pure black).
"""
import math
import bmesh
import bpy
from mathutils import Vector
import mosshollow_chars as shapes
from mosshollow_chars import lathe, oval, stroke


def clay_mat(slug, label, hex_color):
    """Cached matte-clay material with an explicit non-default name for baking & tex_check."""
    name = f"{slug}_{label}_{hex_color.lstrip('#').upper()}"
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat = bpy.data.materials.new(name)
    col = (*shapes.srgb(hex_color), 1.0)
    mat.diffuse_color = col
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = col
    bsdf.inputs["Roughness"].default_value = 0.84
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.25
    return mat


def _recolor(obj, mat):
    if isinstance(mat, str):
        # Accept either a named material or hex string.
        mat = clay_mat("foot", "clay", mat)
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)
    return obj


def _assign_mat(obj, mat_or_idx):
    if isinstance(mat_or_idx, int):
        return obj
    return _recolor(obj, mat_or_idx)


def _web_fan(name, root_l, root_r, tips, z_base, thick, mat_or_idx, chain, mark):
    """Build a taut curved triangular web membrane connecting a row of splayed toes."""
    idx = mat_or_idx if isinstance(mat_or_idx, int) else 0
    verts, faces = [], []
    # Smooth scalloped curve from root_l through midpoints to root_r and along recessed toe webs.
    row_back = [
        root_l,
        root_l.lerp(tips[0], 0.35),
        root_l.lerp(root_r, 0.5).lerp(tips[len(tips) // 2], 0.30),
        root_r.lerp(tips[-1], 0.35),
        root_r,
    ]
    n = len(tips)
    row_front = []
    for k in range(n):
        back_pt = row_back[min(len(row_back) - 1, k * 2)]
        # Keep the web recessed slightly behind the round toe tips so the toes poke cleanly forward.
        row_front.append(tips[k].lerp(back_pt, 0.18))
        if k < n - 1:
            mid = tips[k].lerp(tips[k + 1], 0.5)
            back_dir = row_back[min(len(row_back) - 1, k + 1)] - mid
            row_front.append(mid + back_dir * 0.34)
    while len(row_front) < 5:
        row_front.append(row_front[-1])
    row_front = row_front[:5]
    row_mid = [a.lerp(b, 0.50) + Vector((0, 0, thick * 0.35)) for a, b in zip(row_back, row_front)]
    for pt in row_back + row_mid + row_front:
        verts.append((pt.x, pt.y, max(z_base + thick * 0.6, pt.z)))
    for r in range(2):
        for j in range(4):
            a = r * 5 + j
            faces.append((a, a + 1, a + 6, a + 5))
    web = shapes.mesh(name, verts, faces, idx)
    if not isinstance(mat_or_idx, int):
        _recolor(web, mat_or_idx)
    bm = bmesh.new()
    bm.from_mesh(web.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(web.data)
    bm.free()
    for f in web.data.polygons:
        f.use_smooth = True
    mod = web.modifiers.new("Web thickness", "SOLIDIFY")
    mod.thickness = thick
    mod.offset = 0.0
    return mark(web, chain)


def cloven_hoof(mark, side, sign, x, y=0.0, z0=0.0, s=1.0, mat_leg=0, mat_hoof="6B4A38", mat_pad=1):
    """Deer cloven hoof: tapered fur fetlock cuff + twin curved hoof halves with crisp front V-cleft + dewclaw."""
    chain = "foot_" + side
    # Fetlock cuff overlapping the shin/leg cleanly.
    cuff = mark(oval("Fetlock cuff", (x, y - .028 * s, z0 + .120 * s), (.074 * s, .084 * s, .052 * s),
                     mat_leg if isinstance(mat_leg, int) else 0, sign * .03, 12), "leg_" + side)
    _assign_mat(cuff, mat_leg)
    # Upper hoof wall base that unifies the two toes at the heel.
    hb = mark(oval("Hoof heel", (x, y - .015 * s, z0 + .064 * s), (.072 * s, .088 * s, .064 * s),
                   mat_hoof if isinstance(mat_hoof, int) else 0, 0, 12), chain)
    _assign_mat(hb, mat_hoof)
    # Two distinct cloven hoof halves angled out slightly with a crisp front V-gap.
    for half in (-1, 1):
        toe = mark(oval("Cloven hoof", (x + half * .040 * s, y - .095 * s, z0 + .052 * s),
                        (.036 * s, .090 * s, .052 * s),
                        mat_hoof if isinstance(mat_hoof, int) else 0, 0, 12), chain)
        _assign_mat(toe, mat_hoof)
        for v in toe.data.vertices:
            if v.co.y < 0:
                t = -v.co.y
                # Taper to a flat-bottomed hoof point curving slightly inward at the tip.
                v.co.x = v.co.x * (1.0 - 0.35 * t) - half * 0.14 * t * t
                v.co.z = max(-1.0, v.co.z - 0.12 * t)
        toe.data.update()
        toe.rotation_euler.z = half * .10 + sign * .03
    # Small rear dewclaw bump on the back of the fetlock.
    dew = mark(oval("Dewclaw", (x, y + .068 * s, z0 + .082 * s), (.024 * s, .034 * s, .026 * s),
                    mat_hoof if isinstance(mat_hoof, int) else 0, 0, 8), chain)
    _assign_mat(dew, mat_hoof)


def owl_talon(mark, side, sign, x, y=0.0, z0=0.0, s=1.0, mat_feather=0, mat_toe=3, mat_claw=1):
    """Owl grasping talon foot: fluffy feathered ankle cuff + 3 splayed sturdy toes + rear hallux + curved blunt claws."""
    chain = "foot_" + side
    # Feathered ankle muff overlapping the leg & toes.
    muff = mark(oval("Feathered ankle", (x, y - .035 * s, z0 + .125 * s), (.125 * s, .135 * s, .085 * s),
                     mat_feather if isinstance(mat_feather, int) else 0, sign * .03, 14), "leg_" + side)
    _assign_mat(muff, mat_feather)
    heel = mark(oval("Talon pad", (x, y - .030 * s, z0 + .056 * s), (.085 * s, .090 * s, .056 * s),
                     mat_toe if isinstance(mat_toe, int) else 0, 0, 12), chain)
    _assign_mat(heel, mat_toe)
    # 3 forward toes splayed nicely + curved blunt clay talon tips.
    for k in (-1, 0, 1):
        ang = k * .38 + sign * .06
        dx, dy = -math.sin(ang), -math.cos(ang)
        p0 = Vector((x + k * .034 * s, y - .06 * s, z0 + .056 * s))
        p1 = p0 + Vector((dx * .075 * s, dy * .075 * s, -.004 * s))
        p2 = p1 + Vector((dx * .068 * s, dy * .068 * s, -.016 * s))
        t_obj = mark(stroke("Talon toe", [p0, p1, p2], [.042 * s, .036 * s, .028 * s],
                            mat_toe if isinstance(mat_toe, int) else 0, 6, 1, caps=1), chain)
        _assign_mat(t_obj, mat_toe)
        c1 = p2 + Vector((dx * .038 * s, dy * .038 * s, -.004 * s))
        c2 = c1 + Vector((dx * .022 * s, dy * .022 * s, -.024 * s))
        c_obj = mark(stroke("Blunt talon", [p2, c1, c2], [.026 * s, .020 * s, .009 * s],
                            mat_claw if isinstance(mat_claw, int) else 0, 5, 1, caps=1), chain)
        _assign_mat(c_obj, mat_claw)
    # Rear hallux toe + claw.
    r0 = Vector((x - sign * .01 * s, y + .035 * s, z0 + .055 * s))
    r1 = r0 + Vector((0, .095 * s, -.016 * s))
    r_obj = mark(stroke("Hallux toe", [r0, r1], [.038 * s, .027 * s],
                        mat_toe if isinstance(mat_toe, int) else 0, 6, 1, caps=1), chain)
    _assign_mat(r_obj, mat_toe)
    rc = mark(stroke("Hallux talon", [r1, r1 + Vector((0, .035 * s, -.024 * s))], [.024 * s, .009 * s],
                     mat_claw if isinstance(mat_claw, int) else 0, 5, 1, caps=1), chain)
    _assign_mat(rc, mat_claw)


def perching_bird(mark, side, sign, x, y=0.0, z0=0.0, s=1.0, mat_toe=0, mat_claw=3):
    """Perching bird foot (crow / kingfisher): trim ankle knuckle, 3 splayed slender toes + rear hallux + blunt claws."""
    chain = "foot_" + side
    knuckle = mark(oval("Bird ankle", (x, y - .015 * s, z0 + .062 * s), (.054 * s, .062 * s, .054 * s),
                        mat_toe if isinstance(mat_toe, int) else 0, 0, 10), chain)
    _assign_mat(knuckle, mat_toe)
    for k in (-1, 0, 1):
        ang = k * .46 + sign * .05
        dx, dy = -math.sin(ang), -math.cos(ang)
        len_k = (.150 if k == 0 else .130) * s
        p0 = Vector((x + k * .022 * s, y - .025 * s, z0 + .046 * s))
        p1 = p0 + Vector((dx * len_k * .55, dy * len_k * .55, -.004 * s))
        p2 = p0 + Vector((dx * len_k, dy * len_k, -.018 * s))
        t_obj = mark(stroke("Bird toe", [p0, p1, p2], [.034 * s, .029 * s, .023 * s],
                            mat_toe if isinstance(mat_toe, int) else 0, 6, 1, caps=1), chain)
        _assign_mat(t_obj, mat_toe)
        c_end = p2 + Vector((dx * .036 * s, dy * .036 * s, -.016 * s))
        c_obj = mark(stroke("Bird claw", [p2, c_end], [.021 * s, .008 * s],
                            mat_claw if isinstance(mat_claw, int) else 0, 5, 1, caps=1), chain)
        _assign_mat(c_obj, mat_claw)
    r0 = Vector((x, y + .02 * s, z0 + .046 * s))
    r1 = Vector((x, y + .108 * s, z0 + .030 * s))
    r_obj = mark(stroke("Hallux toe", [r0, r1], [.032 * s, .022 * s],
                        mat_toe if isinstance(mat_toe, int) else 0, 6, 1, caps=1), chain)
    _assign_mat(r_obj, mat_toe)
    rc = mark(stroke("Hallux claw", [r1, r1 + Vector((0, .030 * s, -.016 * s))], [.020 * s, .008 * s],
                     mat_claw if isinstance(mat_claw, int) else 0, 5, 1, caps=1), chain)
    _assign_mat(rc, mat_claw)


def wading_bird(mark, side, sign, x, y=0.0, z0=0.0, s=1.0, mat_toe=3, mat_claw="7A5A32"):
    """Wading heron foot: extra-long wide-splayed slender marsh toes + long stabilizing rear toe."""
    chain = "foot_" + side
    knuckle = mark(oval("Wading knuckle", (x, y - .015 * s, z0 + .056 * s), (.052 * s, .060 * s, .052 * s),
                        mat_toe if isinstance(mat_toe, int) else 0, 0, 10), chain)
    _assign_mat(knuckle, mat_toe)
    for k in (-1, 0, 1):
        ang = k * .54 + sign * .05
        dx, dy = -math.sin(ang), -math.cos(ang)
        len_k = (.225 if k == 0 else .190) * s
        p0 = Vector((x + k * .022 * s, y - .025 * s, z0 + .040 * s))
        p1 = p0 + Vector((dx * len_k * .52, dy * len_k * .52, -.004 * s))
        p2 = p0 + Vector((dx * len_k, dy * len_k, -.014 * s))
        t_obj = mark(stroke("Wading toe", [p0, p1, p2], [.030 * s, .026 * s, .022 * s],
                            mat_toe if isinstance(mat_toe, int) else 0, 6, 1, caps=1), chain)
        _assign_mat(t_obj, mat_toe)
        c_obj = mark(stroke("Wading claw", [p2, p2 + Vector((dx * .034 * s, dy * .034 * s, -.012 * s))],
                            [.020 * s, .008 * s], mat_claw if isinstance(mat_claw, int) else 0, 5, 1, caps=1), chain)
        _assign_mat(c_obj, mat_claw)
    r0 = Vector((x, y + .018 * s, z0 + .040 * s))
    r1 = Vector((x, y + .135 * s, z0 + .026 * s))
    r_obj = mark(stroke("Rear wading toe", [r0, r1], [.028 * s, .021 * s],
                        mat_toe if isinstance(mat_toe, int) else 0, 6, 1, caps=1), chain)
    _assign_mat(r_obj, mat_toe)


def waterfowl_web(mark, side, sign, x, y=0.0, z0=0.0, s=1.0, mat_toe=5, mat_web=3, wide=False):
    """Webbed flipper foot (goose orange web, or stout chestnut/leather beaver paddle web when wide=True)."""
    chain = "foot_" + side
    heel_r = (.096 * s, .112 * s, .080 * s) if wide else (.078 * s, .090 * s, .064 * s)
    heel = mark(oval("Webbed heel", (x, y - .025 * s, z0 + heel_r[2]), heel_r,
                     mat_toe if isinstance(mat_toe, int) else 0, 0, 10), chain)
    _assign_mat(heel, mat_toe)
    tips = []
    toe_len = (.195 if wide else .225) * s
    splay = .42 if wide else .38
    r0, r1, r2 = (.044 * s, .036 * s, .030 * s) if wide else (.036 * s, .031 * s, .025 * s)
    for k in (-1, 0, 1):
        ang = k * splay + sign * .08
        dx, dy = -math.sin(ang), -math.cos(ang)
        len_k = toe_len * (1.06 if k == 0 else .92)
        p0 = Vector((x + k * .034 * s, y - .040 * s, z0 + .042 * s))
        p1 = p0 + Vector((dx * len_k * .55, dy * len_k * .55, -.004 * s))
        p2 = p0 + Vector((dx * len_k, dy * len_k, -.016 * s))
        t_obj = mark(stroke("Webbed toe", [p0, p1, p2], [r0, r1, r2],
                            mat_toe if isinstance(mat_toe, int) else 0, 6, 1, caps=1), chain)
        _assign_mat(t_obj, mat_toe)
        tips.append(Vector((p2.x, p2.y, z0 + .026 * s)))
    root_l = Vector((x - .062 * s, y - .055 * s, z0 + .034 * s))
    root_r = Vector((x + .062 * s, y - .055 * s, z0 + .034 * s))
    _web_fan("Paddle web", root_l, root_r, tips, z0, .020 * s, mat_web, chain, mark)
    pad = mark(oval("Heel pad", (x, y + .055 * s, z0 + .046 * s), (.052 * s, .058 * s, .046 * s),
                    mat_toe if isinstance(mat_toe, int) else 0, 0, 8), chain)
    _assign_mat(pad, mat_toe)


def rain_boot(mark, side, sign, x, y=0.0, z0=0.0, s=1.0, mat_boot=2, mat_trim=1):
    """Chunky oversized toddler rain boot with rolled cuff, stripe, rounded toe box, and rubber sole."""
    chain = "foot_" + side
    rings = [
        (z0 + .040 * s, .102 * s, .112 * s, x, y),
        (z0 + .085 * s, .108 * s, .118 * s, x, y),
        (z0 + .160 * s, .102 * s, .110 * s, x, y + .002 * s),
        (z0 + .230 * s, .100 * s, .106 * s, x, y + .002 * s),
        (z0 + .268 * s, .101 * s, .107 * s, x, y + .002 * s),
        (z0 + .284 * s, .096 * s, .102 * s, x, y + .002 * s),
    ]
    boot = mark(lathe("Rain boot", rings, mat_boot if isinstance(mat_boot, int) else 0, 16, 2), chain)
    _assign_mat(boot, mat_boot)
    toe = mark(oval("Boot toe", (x, y - .108 * s, z0 + .084 * s), (.114 * s, .160 * s, .084 * s),
                    mat_boot if isinstance(mat_boot, int) else 0, 0, 16), chain)
    _assign_mat(toe, mat_boot)
    sole = mark(oval("Boot sole", (x, y - .078 * s, z0 + .034 * s), (.118 * s, .192 * s, .036 * s),
                     mat_trim if isinstance(mat_trim, int) else 0, 0, 16), chain)
    _assign_mat(sole, mat_trim)
    cuff = [Vector((x + .102 * s * math.sin(2 * math.pi * j / 12), y + .002 * s - .108 * s * math.cos(2 * math.pi * j / 12), z0 + .282 * s))
            for j in range(13)]
    c_obj = mark(stroke("Rolled boot cuff", cuff, .016 * s, mat_boot if isinstance(mat_boot, int) else 0, 6, 1), chain)
    _assign_mat(c_obj, mat_boot)
    stripe = [Vector((x + .103 * s * math.sin(2 * math.pi * j / 12), y + .002 * s - .109 * s * math.cos(2 * math.pi * j / 12), z0 + .254 * s))
              for j in range(13)]
    s_obj = mark(stroke("Boot stripe", stripe, .009 * s, mat_trim if isinstance(mat_trim, int) else 0, 5, 1), chain)
    _assign_mat(s_obj, mat_trim)


def frog_flipper(mark, side, sign, x, y=0.0, z0=0.0, s=1.0, mat_skin=0, mat_web=0, chunky=False):
    """Frog webbed flipper (long toes + suction pads) or squat toad semi-webbed foot (chunky=True)."""
    chain = "foot_" + side
    if chunky:
        # Toad: wide squat fleshy pad + 3 stubbier splayed toes + shallow fleshy webs.
        base = mark(oval("Toad foot", (x, y - .075 * s, z0 + .064 * s), (.135 * s, .165 * s, .064 * s),
                         mat_skin if isinstance(mat_skin, int) else 0, sign * .04, 14), chain)
        _assign_mat(base, mat_skin)
        tips = []
        for k in (-1, 0, 1):
            ang = k * .36 + sign * .08
            dx, dy = -math.sin(ang), -math.cos(ang)
            p0 = Vector((x + k * .046 * s, y - .12 * s, z0 + .048 * s))
            p1 = p0 + Vector((dx * .120 * s, dy * .120 * s, -.016 * s))
            t_obj = mark(stroke("Toad toe", [p0, p1], [.044 * s, .034 * s],
                                mat_skin if isinstance(mat_skin, int) else 0, 6, 1, caps=1), chain)
            _assign_mat(t_obj, mat_skin)
            pad = mark(oval("Toe pad", p1 + Vector((0, -.010 * s, .0)), (.038 * s, .040 * s, .028 * s),
                            mat_skin if isinstance(mat_skin, int) else 0, 0, 8), chain)
            _assign_mat(pad, mat_skin)
            tips.append(Vector((p1.x, p1.y + .035 * s, z0 + .020 * s)))
        _web_fan("Toad web", Vector((x - .075 * s, y - .13 * s, z0 + .024 * s)),
                 Vector((x + .075 * s, y - .13 * s, z0 + .024 * s)), tips, z0, .016 * s, mat_web, chain, mark)
        return
    # Frog: slender long webbed flipper with prominent round sticky toe pads.
    foot = mark(oval("Frog foot", (x + sign * .01 * s, y - .095 * s, z0 + .052 * s), (.108 * s, .185 * s, .052 * s),
                     mat_skin if isinstance(mat_skin, int) else 0, 0, 12), chain)
    foot.rotation_euler.z = sign * .12
    _assign_mat(foot, mat_skin)
    tips = []
    for k in (-1, 0, 1):
        tip = Vector((x + sign * .045 * s + k * .095 * s, y - (.41 - .035 * abs(k)) * s, z0 + .028 * s))
        root = Vector((x + sign * .02 * s + k * .035 * s, y - .19 * s, z0 + .044 * s))
        mid = root.lerp(tip, .55) + Vector((0, 0, .006 * s))
        t_obj = mark(stroke("Frog toe", [root, mid, tip], [.033 * s, .026 * s, .022 * s],
                            mat_skin if isinstance(mat_skin, int) else 0, 6, 1, caps=1), chain)
        _assign_mat(t_obj, mat_skin)
        pad = mark(oval("Suction pad", tip + Vector((0, -.012 * s, 0)), (.038 * s, .036 * s, .028 * s),
                        mat_skin if isinstance(mat_skin, int) else 0, 0, 8), chain)
        _assign_mat(pad, mat_skin)
        tips.append(Vector((tip.x, tip.y, z0 + .024 * s)))
    _web_fan("Frog web", Vector((x - .072 * s + sign * .02 * s, y - .21 * s, z0 + .024 * s)),
             Vector((x + .072 * s + sign * .02 * s, y - .21 * s, z0 + .024 * s)),
             tips, z0, .014 * s, mat_web, chain, mark)


def amphibian_splay(mark, side, sign, x, y=0.0, z0=0.0, s=1.0, mat_skin=0, mat_tip=1):
    """Salamander / newt flat splayed 4-toed foot with coloured toe-tips."""
    chain = "foot_" + side
    palm = mark(oval("Amphibian foot", (x, y - .060 * s, z0 + .060 * s), (.105 * s, .130 * s, .060 * s),
                     mat_skin if isinstance(mat_skin, int) else 0, sign * .04, 14), chain)
    _assign_mat(palm, mat_skin)
    # 3 splayed forward toes + 1 outer fourth toe.
    angles = (-0.52, -0.10, 0.34, 0.88)
    lengths = (.155, .175, .155, .125)
    for ang_base, ln in zip(angles, lengths):
        ang = sign * ang_base
        dx, dy = -math.sin(ang), -math.cos(ang)
        p0 = Vector((x + dx * .055 * s, y - .065 * s + dy * .045 * s, z0 + .044 * s))
        p1 = p0 + Vector((dx * ln * s, dy * ln * s, -.016 * s))
        t_obj = mark(stroke("Splayed toe", [p0, p1], [.036 * s, .026 * s],
                            mat_skin if isinstance(mat_skin, int) else 0, 6, 1, caps=1), chain)
        _assign_mat(t_obj, mat_skin)
        tip = mark(oval("Toe tip", p1, (.029 * s, .031 * s, .026 * s),
                        mat_tip if isinstance(mat_tip, int) else 0, 0, 8), chain)
        _assign_mat(tip, mat_tip)


def digging_claw(mark, side, sign, x, y=0.0, z0=0.0, s=1.0, mat_fur=0, mat_claw=1, wide=False):
    """Burrowing / digging foot (mole, badger, porcupine) with 3 curved tapered digging claws."""
    chain = "foot_" + side
    rx = .142 * s if wide else .120 * s
    ry = .162 * s if wide else .148 * s
    rz = .090 * s
    foot = mark(oval("Digging foot", (x, y - .068 * s, z0 + rz), (rx, ry, rz),
                     mat_fur if isinstance(mat_fur, int) else 0, sign * .03, 14), chain)
    _assign_mat(foot, mat_fur)
    claw_len = .115 * s if wide else .082 * s
    for k in (-1, 0, 1):
        cx = x + k * (.056 if wide else .048) * s
        cy = y - (.185 if wide else .175) * s + .016 * s * abs(k)
        toe = mark(oval("Toe", (cx, cy, z0 + .052 * s), (.042 * s, .052 * s, .042 * s),
                        mat_fur if isinstance(mat_fur, int) else 0, 0, 10), chain)
        toe.rotation_euler.z = k * .15
        _assign_mat(toe, mat_fur)
        c0 = Vector((cx, cy - .025 * s, z0 + .052 * s))
        c1 = c0 + Vector((k * .014 * s, -claw_len * .55, -.004 * s))
        c2 = c0 + Vector((k * .022 * s, -claw_len, -.026 * s))
        c_obj = mark(stroke("Digging claw", [c0, c1, c2], [.032 * s, .022 * s, .007 * s],
                            mat_claw if isinstance(mat_claw, int) else 0, 6, 1, caps=1), chain)
        _assign_mat(c_obj, mat_claw)


def rodent_cling(mark, side, sign, x, y=0.0, z0=0.0, s=1.0, mat_fur=0, mat_pad=1):
    """Squirrel / harvest-mouse agile climbing hind foot: narrow elongated arch + 3 nimble toes + inner dew-toe."""
    chain = "foot_" + side
    foot = mark(oval("Climbing foot", (x, y - .072 * s, z0 + .074 * s), (.098 * s, .158 * s, .074 * s),
                     mat_fur if isinstance(mat_fur, int) else 0, sign * .03, 14), chain)
    foot.rotation_euler.z = sign * .08
    _assign_mat(foot, mat_fur)
    for k in (-1, 0, 1):
        ang = k * .22 + sign * .08
        dx, dy = math.sin(ang), -math.cos(ang)
        p0 = Vector((x + k * .038 * s, y - .155 * s, z0 + .046 * s))
        p1 = p0 + Vector((dx * .092 * s, dy * .092 * s, -.016 * s))
        t_obj = mark(stroke("Climbing toe", [p0, p1], [.031 * s, .022 * s],
                            mat_fur if isinstance(mat_fur, int) else 0, 6, 1, caps=1), chain)
        _assign_mat(t_obj, mat_fur)
        tip = mark(oval("Toe tip", p1, (.024 * s, .026 * s, .022 * s),
                        mat_pad if isinstance(mat_pad, int) else 0, 0, 8), chain)
        _assign_mat(tip, mat_pad)
    # Small inner clinging dew-toe.
    dew0 = Vector((x - sign * .065 * s, y - .095 * s, z0 + .042 * s))
    dew1 = dew0 + Vector((-sign * .050 * s, -.035 * s, -.012 * s))
    d_obj = mark(stroke("Dew toe", [dew0, dew1], [.024 * s, .016 * s],
                        mat_fur if isinstance(mat_fur, int) else 0, 6, 1), chain)
    _assign_mat(d_obj, mat_fur)


def fox_canid_paw(mark, side, sign, x, y=0.0, z0=0.0, s=1.0, mat_sock="8C492B", mat_pad=1):
    """Fox neat digitigrade-look paw with darker russet ankle sock and 3 tight compact paw toes."""
    chain = "foot_" + side
    sock = mark(oval("Fox ankle sock", (x, y - .015 * s, z0 + .125 * s), (.095 * s, .105 * s, .085 * s),
                     mat_sock if isinstance(mat_sock, int) else 0, sign * .04, 14), "leg_" + side)
    _assign_mat(sock, mat_sock)
    paw = mark(oval("Fox paw", (x, y - .072 * s, z0 + .078 * s), (.105 * s, .135 * s, .078 * s),
                    mat_sock if isinstance(mat_sock, int) else 0, sign * .03, 14), chain)
    _assign_mat(paw, mat_sock)
    for k in (-1, 0, 1):
        t = mark(oval("Fox toe", (x + k * .042 * s, y - .185 * s + .016 * s * abs(k), z0 + .048 * s),
                      (.036 * s, .054 * s, .042 * s), mat_sock if isinstance(mat_sock, int) else 0, 0, 10), chain)
        t.rotation_euler.z = k * .10
        _assign_mat(t, mat_sock)


def raccoon_handfoot(mark, side, sign, x, y=0.0, z0=0.0, s=1.0, mat_fur=0, mat_digit="6E6478"):
    """Raccoon dexterous plantigrade hind foot with 4 slender articulated-look spread toes."""
    chain = "foot_" + side
    foot = mark(oval("Raccoon foot", (x, y - .055 * s, z0 + .078 * s), (.112 * s, .142 * s, .078 * s),
                     mat_fur if isinstance(mat_fur, int) else 0, sign * .04, 14), chain)
    _assign_mat(foot, mat_fur)
    for k, ang_off in enumerate((-0.44, -0.14, 0.16, 0.46)):
        ang = ang_off + sign * .05
        dx, dy = -math.sin(ang), -math.cos(ang)
        p0 = Vector((x + (k - 1.5) * .034 * s, y - .135 * s, z0 + .046 * s))
        p1 = p0 + Vector((dx * .095 * s, dy * .095 * s, -.016 * s))
        d_obj = mark(stroke("Dexterous toe", [p0, p1], [.030 * s, .022 * s],
                            mat_digit if isinstance(mat_digit, int) else 0, 6, 1, caps=1), chain)
        _assign_mat(d_obj, mat_digit)


def turtle_pillar(mark, side, sign, x, y=0.0, z0=0.0, s=1.0, mat_skin=0, mat_nail=1):
    """Tortoise elephantine pillar foot: flat-bottomed round stump column + 3 blunt broad cream toenails."""
    chain = "foot_" + side
    rings = [
        (z0 + .005 * s, .118 * s, .125 * s, x, y - .03 * s),
        (z0 + .025 * s, .148 * s, .156 * s, x, y - .03 * s),
        (z0 + .095 * s, .145 * s, .152 * s, x, y - .02 * s),
        (z0 + .175 * s, .135 * s, .142 * s, x, y - .01 * s),
        (z0 + .235 * s, .125 * s, .132 * s, x, y),
    ]
    pillar = mark(lathe("Turtle pillar foot", rings, mat_skin if isinstance(mat_skin, int) else 0, 16, 1), chain)
    _assign_mat(pillar, mat_skin)
    for k in (-1, 0, 1):
        ang = k * .42 + sign * .04
        nx = x - math.sin(ang) * .142 * s
        ny = y - .03 * s - math.cos(ang) * .152 * s
        nail = mark(oval("Tortoise nail", (nx, ny, z0 + .034 * s), (.038 * s, .044 * s, .034 * s),
                         mat_nail if isinstance(mat_nail, int) else 0, 0, 10), chain)
        nail.rotation_euler.z = ang
        _assign_mat(nail, mat_nail)


def bat_clutch(mark, side, sign, x, y=0.0, z0=0.0, s=1.0, mat_fur=0, mat_claw=1):
    """Bat petite nocturnal foot with 4 narrow curved clinging claws tucked gently forward."""
    chain = "foot_" + side
    foot = mark(oval("Bat foot", (x, y - .035 * s, z0 + .068 * s), (.090 * s, .105 * s, .068 * s),
                     mat_fur if isinstance(mat_fur, int) else 0, sign * .03, 12), chain)
    _assign_mat(foot, mat_fur)
    for k in range(4):
        off = (k - 1.5) * .036 * s
        p0 = Vector((x + off, y - .100 * s, z0 + .052 * s))
        p1 = p0 + Vector((off * .25, -.068 * s, .008 * s))
        p2 = p1 + Vector((off * .30, -.042 * s, -.036 * s))
        c_obj = mark(stroke("Clinging claw", [p0, p1, p2], [.024 * s, .019 * s, .009 * s],
                            mat_claw if isinstance(mat_claw, int) else 0, 6, 1, caps=1), chain)
        _assign_mat(c_obj, mat_claw)


def insect_tarsus(mark, side, sign, x, y=0.0, z0=0.0, s=1.0, mat_leg=0, mat_band=2, mat_claw=3):
    """Dragonfly slender tarsus foot: tapered insect ankle + bright racing ankle band + twin curved tarsal claws."""
    chain = "foot_" + side
    ankle = mark(oval("Tarsus pad", (x, y - .030 * s, z0 + .058 * s), (.062 * s, .075 * s, .056 * s),
                      mat_leg if isinstance(mat_leg, int) else 0, 0, 10), chain)
    _assign_mat(ankle, mat_leg)
    band = mark(lathe("Ankle cuff", [
        (z0 + .082 * s, .072 * s, .076 * s, x, y - .025 * s),
        (z0 + .115 * s, .074 * s, .078 * s, x, y - .025 * s),
        (z0 + .148 * s, .066 * s, .070 * s, x, y - .025 * s),
    ], mat_band if isinstance(mat_band, int) else 0, 12, 1), chain)
    _assign_mat(band, mat_band)
    for half in (-1, 1):
        p0 = Vector((x + half * .026 * s, y - .065 * s, z0 + .050 * s))
        p1 = p0 + Vector((half * .044 * s, -.075 * s, .005 * s))
        p2 = p1 + Vector((half * .018 * s, -.045 * s, -.034 * s))
        c_obj = mark(stroke("Tarsal claw", [p0, p1, p2], [.030 * s, .024 * s, .012 * s],
                            mat_claw if isinstance(mat_claw, int) else 0, 6, 1, caps=1), chain)
        _assign_mat(c_obj, mat_claw)
