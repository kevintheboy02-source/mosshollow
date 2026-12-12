"""Production geometry, skeleton, facial, and weight enhancement pass for Mosshollow Town.

Operates directly on the approved authored v2 sculpts (from mosshollow_town_<slug>.py)
without altering canonical turnaround proportions, silhouettes, or palettes:
  1. Smooths overly coarse Support DECIMATE ratios (<0.65) and writes welded `_SMOOTHNORMAL`.
  2. Upgrades skeleton with `spine2`, ball-pivoted `toe_L/R`, multi-segment `sec_tail_*`,
     loose-garment `sec_cloth_*`, and long-ear/tuft `sec_ear_L/R_0` secondary chains.
  3. Applies topology-smoothed multi-bone skinning (<=4 groups/vert, hip/shoulder/foot feathering).
  4. Adds hero-grade 30+ shape-key facial rig: curved integrated eyelids (hidden at rest,
     spherical closure without eyeball pancaking), spherical eye-aim (`GazeX`/`GazeY`/`EyeSize`),
     independent L/R brows (`BrowRaise`/`BrowTilt`), all 10 visemes, `JawOpen`, and recessed
     species-appropriate `Front teeth` & `Tongue`.
"""
from __future__ import annotations

import math
import re

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

from mosshollow_bake import select
from mosshollow_rig import VISEMES, morph
import mosshollow_chars as shapes
from mosshollow_town_parts import face as _legacy_face

NO_TEETH_SLUGS = {
    "ottilie_hush", "rook", "barnaby", "lottie", "mossback", "thistle",
    "vesper", "ivy", "kip", "heron", "wick", "xyla", "zinnia",
}

GARMENT_SEC_PAT = re.compile(
    r"(apron|cape|wrap|shawl|scarf|bandana|sash|skirt|smock|bow|ribbon|tassel|tailcoat|flap|trim)",
    re.I,
)
LONG_EAR_SLUGS = {"ottilie_hush", "sorrel", "posy", "nettle", "odo", "umber", "yarrow"}

HEAD_RAY_PAT = re.compile(r"(head|face|facial|mask|eye.?patch|muzzle|snout|cheek)", re.I)

# Face-system contract (out/mosshollow_town/FACE_SYSTEM_BRIEF.md): species gates for the extra morphs/bones.
SPECIES = {
    **{s: "mammal" for s in ("nana_clover", "barnaby", "sorrel", "posy", "nettle", "odo", "quill", "juniper", "umber", "yarrow")},
    **{s: "bird" for s in ("ottilie_hush", "rook", "ivy", "kip", "heron", "zinnia")},
    **{s: "amphibian" for s in ("lottie", "mossback", "thistle", "vesper", "wick")},
    "xyla": "insect",
}
# Mouth read targets (fraction of eye height at full JawOpen); default 0.5. Sol QA 2026-12-10: these read too small.
MOUTH_TARGET = {"mossback": 0.75, "wick": 0.75, "ottilie_hush": 0.62}
# Extra forward push (m) for apertures hidden behind a chin/throat patch
MOUTH_FWD = {"wick": 0.010, "mossback": 0.006}
# Round 6: eyes that poked through closing lids (Kip mid-blink, Ottilie/Mossback lid edges, Odo bulge) tuck deeper
# and shrink slightly while the lids close; hidden behind the lid so the read is unchanged.
# Cleanup round: a linear lid morph moves each lid vertex along a straight CHORD (68 deg of travel sinks the chord
# ~17% inside the eye radius at mid-blink). The eye therefore shrinks toward its centre with the lid keys, enough that
# the shrunken eye stays inside the chord at every blink amount; value = (x/z shrink at full close).
DEEP_TUCK = {"kip": 0.90, "ottilie_hush": 0.80, "mossback": 0.90, "odo": 0.78,
             "xyla": 0.80, "vesper": 0.80, "wick": 0.80, "sorrel": 0.80, "posy": 0.80, "thistle": 0.80,
             "heron": 0.80, "nettle": 0.80}
LID_FLAT = {"odo": 0.28, "vesper": 0.78}
# Slugs with arc lids + in-between keys Blink_Half(_L/_R), HappyClose_Half_L/R. Runtime drives a blink b in two
# segments: b<=.5 -> Half=2b, Blink=0;  b>.5 -> Half=2-2b, Blink=2b-1  (same for HappyClose_side / HappyClose_Half_side).
ARC_LIDS = {"xyla", "vesper", "wick", "sorrel", "posy", "thistle", "heron", "nettle", "odo", "ottilie_hush"}
# Mouth opens DOWN from its top edge (upper lip stays put): Barnaby's hole sat above his buck teeth, Vesper's speech
# mouth bulged up like a black nose, Thistle's frown only showed a dot.
ANCHOR_TOP = {"barnaby", "vesper", "thistle"}
MOUTH_WIDEN = {"thistle": 2.4}            # open mouth follows his wide frown line (aperture was 1/5 of its width)
MOUTH_CURVE = {"thistle": (0.336, -0.050)}  # (half-width, corner drop): open slot bends down like the frown
MOUTH_BACK = {"barnaby": 0.009}
MOUTH_TOP_Z = {"barnaby": 1.430}          # Q7: open cavity starts at the buck-teeth tips, never above/around them
HIDE_TONGUE = {"barnaby": (0.0, -0.36, 1.40), "thistle": (0.0, -0.30, 0.90)}
LINE_PARTS = {"thistle": 0.085}           # Q7: the frown line itself parts (lower half drops) instead of a separate oval
HIDE_APERTURE = {"thistle": (0.0, -0.30, 0.90)}
GAPE_TAPER = {"zinnia": 0.30}
LOWER_SIDE_HOLD = {"zinnia": 0.90}   # Q8: lower bill sides stay sealed (sides of a barely-open bill showed the ink hull)
GAPE_EDGE = {"zinnia": 0.55}    # Q8: outer 45% of the strip is bill-coloured (corners of a barely-open bill stay orange)   # Q8: strip tapers to nothing toward the bill corners (no notches when barely open)
GAPE_FILL = {"rook": 0.009}     # Q8: strip layers sink into the shells so no pale gap shows inside the open bill
GAPE_HW = {"zinnia": 0.62, "heron": 0.60, "rook": 0.95}   # strip half-width vs bill; ends are also pushed inside the bill
HALF_ALMOND = {"vesper": 16.0, "ottilie_hush": 16.0}   # half-blink lid corners meet near the eye corners (no shards)
HALF_UP = {"thistle": 14.0}               # thistle: arc lid half edge tucks under his heavy lid
HALF_LOW = {"thistle": -22.0}
HEAVY_LID = {"thistle": {"Blink": (-0.006, -0.030), "Half": (-0.004, -0.019)}}
LID_MAT_OBJ = {"odo": "Raccoon mask"}     # Q7: odo's closed lids read as raised white blocks -> mask colour           # open mouth sits just BEHIND the buck teeth so they stay in front
MOUTH_TARGET.update({"thistle": 0.65})
# Beaks: the dark interior lives BETWEEN the bills ("Beak gape" strip) instead of a floating aperture under the beak.
# hinge=True: one-piece beak -> its lower half rotates open about the beak base. Otherwise the separate lower bill
# opens with the shared lower-jaw shear and the strip's bottom layer follows it.
GAPE = {
    "ottilie_hush": dict(upper="Hooked beak", knots=[(0, -.40, 1.672), (0, -.465, 1.640), (0, -.482, 1.600), (0, -.462, 1.566)], hinge=True),
    "rook": dict(upper="Soft brass beak", knots=[(0, -.389, 1.447), (0, -.462, 1.444), (0, -.535, 1.429), (0, -.637, 1.389)], hinge=True),
    "heron": dict(upper="Heron beak", knots=[(0, -.335, 2.478), (0, -.480, 2.476), (0, -.645, 2.468), (0, -.795, 2.456)],
                  lower="Lower mandible", lower_knots=[(0, -.340, 2.446), (0, -.470, 2.448), (0, -.615, 2.448), (0, -.745, 2.448)]),
    "zinnia": dict(upper="Upper beak", knots=[(0, -.355, 2.388), (0, -.485, 2.384), (0, -.590, 2.368), (0, -.665, 2.346)],
                   lower="Lower beak", lower_knots=[(0, -.375, 2.326), (0, -.485, 2.322), (0, -.575, 2.319), (0, -.630, 2.323)]),
}
BEAK_HINGE = {"JawOpen": .30, "AA": .27, "OH": .20, "OU": .12, "EE": .08, "IH": .11, "L": .15, "TH": .10, "CH": .10,
              "FV": .04, "MBP": -.006, "Surprise": .34, "Smile": .02, "Frown": .015}
HINGE_SCALE = {"ottilie_hush": 1.7}
JAW_SHEAR_SCALE = {"heron": 0.30, "zinnia": 0.75}
LOWER_JAW_SHEAR = {"JawOpen": 0.38, "AA": 0.32, "EE": 0.08, "OH": 0.23, "MBP": -0.018, "FV": 0.045, "Surprise": 0.40, "Smile": 0.05, "Frown": 0.025}


def _poly_nearest(pts, v):
    """Nearest point on polyline -> (centre, unit tangent, arc fraction)."""
    best, total = None, sum((pts[i + 1] - pts[i]).length for i in range(len(pts) - 1))
    acc = 0.0
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        ab = b - a
        L = ab.length
        t = max(0.0, min(1.0, (v - a).dot(ab) / max(1e-9, L * L)))
        c = a + ab * t
        d = (v - c).length
        if best is None or d < best[0]:
            best = (d, c, ab.normalized(), (acc + L * t) / max(1e-9, total))
        acc += L
    return best[1], best[2], best[3]


def _poly_at(pts, f):
    total = sum((pts[i + 1] - pts[i]).length for i in range(len(pts) - 1))
    target, acc = f * total, 0.0
    for i in range(len(pts) - 1):
        L = (pts[i + 1] - pts[i]).length
        if acc + L >= target or i == len(pts) - 2:
            t = max(0.0, min(1.0, (target - acc) / max(1e-9, L)))
            return pts[i].lerp(pts[i + 1], t), (pts[i + 1] - pts[i]).normalized()
        acc += L


def _beak_lower_weight(v, knots):
    c, t, _f = _poly_nearest(knots, v)
    n_down = -t.cross(Vector((1.0, 0.0, 0.0)))
    d = v - c
    if d.length < 1e-6:
        return 0.5
    x = max(-1.0, min(1.0, d.normalized().dot(n_down) / 0.5))
    return 0.5 + 0.5 * x * (1.5 - 0.5 * x * x) / 1.0 if abs(x) < 1 else (1.0 if x > 0 else 0.0)


def _seam_plane(knots):
    """Plane containing the X axis and the beak's base->tip chord; normal points to the lower bill."""
    a, b = Vector(knots[0]), Vector(knots[-1])
    t = (b - a).normalized()
    n = -t.cross(Vector((1.0, 0.0, 0.0)))
    n.x = 0.0
    return a, n.normalized()


def _split_beak(obj, knots):
    """Cut a one-piece beak along its seam plane into two zero-gap shells (upper / lower) so JawOpen can part
    them cleanly; returns per-vertex 1.0 for the lower shell."""
    co, no = _seam_plane(knots)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    res = bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-6, plane_co=co, plane_no=no)
    cut_edges = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
    bmesh.ops.split_edges(bm, edges=cut_edges)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    low = []
    for v in obj.data.vertices:
        low.append(0.0)
    for p in obj.data.polygons:
        side = (p.center - co).dot(no)
        if side > 0:
            for vi in p.vertices:
                low[vi] = 1.0
    return low


def _hinge_rot(v, hinge, ang):
    dy, dz = v.y - hinge.y, v.z - hinge.z
    ca, sa = math.cos(ang), math.sin(ang)
    return Vector((v.x, hinge.y + dy * ca - dz * sa, hinge.z + dy * sa + dz * ca))


def _build_beak_gape(cfg, objects, mat):
    """Dark zero-thickness strip along the bill seam; bottom layer opens with the lower bill (keys set later)."""
    upper = next((o for o in objects if o.name.split(".")[0] == cfg["upper"]), None)
    if upper is None:
        return None
    uk = [Vector(k) for k in cfg["knots"]]
    lk = [Vector(k) for k in cfg.get("lower_knots", cfg["knots"])]
    if cfg.get("hinge"):
        pco, pno = _seam_plane(cfg["knots"])
        uk = [k - pno * (k - pco).dot(pno) for k in uk]
        lk = list(uk)
    n_st = 9
    tops, bots, hws = [], [], []
    for i in range(n_st):
        f = 0.01 + 0.87 * i / (n_st - 1)
        ct, _t = _poly_at(uk, f)
        cb, _t2 = _poly_at(lk, f)
        near = [abs(v.co.x - ct.x) for v in upper.data.vertices if abs(_poly_nearest(uk, v.co)[2] - f) < 0.07]
        hw = cfg.get("_hw", 0.72) * (max(near) if near else 0.02)
        tp = cfg.get("_taper", 0.0)
        if tp > 0.0:
            t_c = min(1.0, f / tp)
            hw *= t_c * t_c * (3.0 - 2.0 * t_c)
        tops.append(ct); bots.append(cb); hws.append(hw)
    bm = bmesh.new()
    inner = cfg.get("_edge", 0.0)  # >0: outer columns (|x| > inner*hw) take the bill colour -> dark fades out at corners
    cols = [-1.0, -inner, inner, 1.0] if inner > 0.0 else [-1.0, 1.0]
    nc = len(cols)
    T = [tuple(bm.verts.new(c + Vector((k * hw, 0, 0))) for k in cols) for c, hw in zip(tops, hws)]
    B = [tuple(bm.verts.new(c + Vector((k * hw, 0, 0))) for k in cols) for c, hw in zip(bots, hws)]
    edge_faces = []
    for i in range(n_st - 1):
        for j in range(nc - 1):
            outer = inner > 0.0 and j in (0, nc - 2)
            f1 = bm.faces.new((T[i][j], T[i][j + 1], T[i + 1][j + 1], T[i + 1][j]))
            f2 = bm.faces.new((B[i][j], B[i + 1][j], B[i + 1][j + 1], B[i][j + 1]))
            if outer:
                edge_faces += [f1, f2]
        edge_faces.append(bm.faces.new((T[i][0], T[i + 1][0], B[i + 1][0], B[i][0])))
        edge_faces.append(bm.faces.new((T[i][-1], B[i][-1], B[i + 1][-1], T[i + 1][-1])))
    for j in range(nc - 1):
        bm.faces.new((T[-1][j], T[-1][j + 1], B[-1][j + 1], B[-1][j]))
        bm.faces.new((T[0][j], B[0][j], B[0][j + 1], T[0][j + 1]))
    if inner > 0.0:
        for f_e in edge_faces:
            f_e.material_index = 1
    else:
        edge_faces = []
    # ends of the strip must stay INSIDE the bill silhouette (Q7 zinnia wedges / heron stripes / rook slivers)
    from mathutils.bvhtree import BVHTree
    low_o = next((o for o in objects if o.name.split(".")[0] == cfg.get("lower", "")), None) or upper
    for layer, src in ((T, upper), (B, upper if cfg.get("hinge") else low_o)):
        tree = BVHTree.FromPolygons([v.co.copy() for v in src.data.vertices], [tuple(p.vertices) for p in src.data.polygons])
        for pair in layer:
            for bv in pair:
                loc, nor, _i, _d = tree.find_nearest(bv.co)
                if loc is not None and (bv.co - loc).dot(nor) > -0.004:
                    bv.co = loc - nor * 0.004
    fill = cfg.get("_fill", 0.0)
    if fill > 0.0:
        for pair in T:
            for bv in pair:
                bv.co.z += fill * 0.5
        for pair in B:
            for bv in pair:
                bv.co.z -= fill
    me = bpy.data.meshes.new("Beak gape")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = False
    if mat:
        me.materials.append(mat)
        if cfg.get("_edge", 0.0) > 0.0 and upper.data.materials:
            me.materials.append(upper.data.materials[0])
    obj = bpy.data.objects.new("Beak gape", me)
    bpy.context.collection.objects.link(obj)
    obj["weight_chain"] = "head"
    obj["face_role"] = "Beak gape"
    obj["gape_bottom"] = list(range(nc * n_st, 2 * nc * n_st))
    return obj


def _collapse_into(obj, point):
    """Hide a mesh (all keys) as a speck at `point` inside the beak."""
    sk = obj.data.shape_keys
    c = sum((v.co for v in obj.data.vertices), Vector()) / max(1, len(obj.data.vertices))
    for v in obj.data.vertices:
        v.co = point + (v.co - c) * 0.02
    if sk:
        for ki, kb in enumerate(sk.key_blocks):
            # keys keep a 0.03 mm nudge back into the beak so every contract key stays a real (non-empty) morph
            for v, p in zip(obj.data.vertices, kb.data):
                p.co = v.co + Vector((0.0, 3e-5 if ki else 0.0, 0.0))

GLASSES_PAT = re.compile(r"(spectacle|glasses|monocle|goggle)", re.I)
WHISKER_PAT = re.compile(r"whisker(?! pad)", re.I)
CREST_PAT = re.compile(r"(crest(?!.*medallion)|crown feather|crown tuft|plume|crown quills)", re.I)
ANTENNA_PAT = re.compile(r"(feeler|antenna)", re.I)


def contract_morphs(slug):
    """Contract morph names each slug must carry (verify + FACE_SYSTEM_BRIEF per-slug table)."""
    sp = SPECIES.get(slug, "mammal")
    names = {f"{k}_{s}" for k in ("LowerLidUp", "UpperLidAngle", "UpperLidSad", "LidWide", "BrowSquash") for s in "LR"}
    names |= {"BrowPinch", "ChinTuck", "HappyClose_L", "HappyClose_R"}
    if sp in ("mammal", "bird"):
        names |= {"CheekLift_L", "CheekLift_R"}
    if sp == "mammal":
        names.add("NoseScrunch")
    if sp == "bird":
        names |= {"BeakCorner_L", "BeakCorner_R"}
    if sp == "amphibian":
        names.add("ThroatPuff")
    return names


def prepare_enhanced(objects):
    """Smooth facetedSupport decimation, apply modifiers cleanly, fix negative volumes, write welded _SMOOTHNORMAL."""
    for o in objects:
        select([o])
        for m in list(o.modifiers):
            if m.type == "DECIMATE" and m.ratio < 0.65:
                m.ratio = 0.65
            bpy.ops.object.modifier_apply(modifier=m.name)
        o.data.transform(o.matrix_world)
        o.matrix_world = Matrix.Identity(4)
        o.data.update()

        # Verify positive signed volume on closed manifold parts WITHOUT shape keys (bm.to_mesh drops keys)
        if not o.data.shape_keys:
            bm = bmesh.new()
            bm.from_mesh(o.data)
            if len(bm.edges) > 0 and all(e.is_manifold for e in bm.edges):
                if bm.calc_volume() < 0.0:
                    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
                    bm.to_mesh(o.data)
                    o.data.update()
            bm.free()

        # Position-welded smooth normals so outline hulls never crack across UV or material splits
        if "_SMOOTHNORMAL" in o.data.attributes:
            o.data.attributes.remove(o.data.attributes["_SMOOTHNORMAL"])
        by_pos = {}
        for v in o.data.vertices:
            key = (round(v.co.x, 4), round(v.co.y, 4), round(v.co.z, 4))
            by_pos[key] = by_pos.get(key, Vector()) + v.normal
        attr = o.data.attributes.new("_SMOOTHNORMAL", "FLOAT_VECTOR", "POINT")
        for i, v in enumerate(o.data.vertices):
            key = (round(v.co.x, 4), round(v.co.y, 4), round(v.co.z, 4))
            n = by_pos[key]
            nn = n.normalized() if n.length > 1e-6 else v.normal
            attr.data[i].vector = (nn.x, nn.z, -nn.y)


def _mesh_bounds(objs):
    pts = [v.co for o in objs for v in o.data.vertices]
    if not pts:
        return None
    xs = [p.x for p in pts]
    ys = [p.y for p in pts]
    zs = [p.z for p in pts]
    return min(xs), max(xs), min(ys), max(ys), min(zs), max(zs), sum(pts, Vector()) / len(pts)


def _find_tail_chain_points(card, objects):
    """Build 3 or 4 polyline points along the authored tail geometry (from hips anchor to tail tip)."""
    hip = card["spine"][0]
    root_pt = Vector((0.0, 0.10, hip))
    tip_pt = Vector(card["tailTip"])
    tail_objs = [o for o in objects if o.get("weight_chain") == "tail"]
    if not tail_objs or (tip_pt - root_pt).length < 0.14:
        mid = root_pt.lerp(tip_pt, 0.5)
        return [root_pt, mid, tip_pt]

    pts = [v.co for o in tail_objs for v in o.data.vertices]
    axis = tip_pt - root_pt
    alen2 = max(1e-6, axis.length_squared)
    # Sample centroids in 3 slices along root_pt -> tip_pt so curved tails track accurately
    slices = [[] for _ in range(3)]
    for p in pts:
        u = max(0.0, min(1.0, (p - root_pt).dot(axis) / alen2))
        idx = min(2, int(u * 3.0))
        slices[idx].append(p)

    c0 = sum(slices[0], Vector()) / len(slices[0]) if slices[0] else root_pt.lerp(tip_pt, 0.15)
    c1 = sum(slices[1], Vector()) / len(slices[1]) if slices[1] else root_pt.lerp(tip_pt, 0.50)
    c2 = sum(slices[2], Vector()) / len(slices[2]) if slices[2] else root_pt.lerp(tip_pt, 0.85)
    # Ensure monotonic separation and clean tail length >= 0.05m per bone
    if (c1 - root_pt).length < 0.05:
        return [root_pt, root_pt.lerp(tip_pt, 0.5), tip_pt]
    return [root_pt, c1, c2, tip_pt]


def build_enhanced_skeleton(card, objects):
    """Build upgraded bind skeleton with spine2, ball-pivoted toe_L/R, sec_tail_*, sec_cloth_*, and sec_ear_*."""
    data = bpy.data.armatures.new(card["slug"] + " skeleton")
    arm = bpy.data.objects.new(card["slug"] + "_rig", data)
    bpy.context.collection.objects.link(arm)
    select([arm])
    bpy.ops.object.mode_set(mode="EDIT")
    segments = {}

    def chain(names, points, parent=None):
        prev = parent
        for name, a, b in zip(names, points, points[1:]):
            bone = data.edit_bones.new(name)
            a_v, b_v = Vector(a), Vector(b)
            if (b_v - a_v).length < 1e-4:
                b_v = a_v + Vector((0.0, -0.02, 0.0))
            bone.head, bone.tail = a_v, b_v
            if prev:
                bone.parent = data.edit_bones[prev]
            segments[name] = (bone.head.copy(), bone.tail.copy())
            prev = name

    chain(["root"], [(0, 0, 0), (0, 0.05, 0)])
    hip, waist, chest_z, neck_z, crown_z = card["spine"]
    chest_mid = waist + (chest_z - waist) * 0.65
    chain(
        ["hips", "spine1", "spine2", "chest", "neck", "head"],
        [
            (0, 0, hip),
            (0, 0, waist),
            (0, 0, chest_mid),
            (0, 0, chest_z),
            (0, -0.018, neck_z),
            (0, -0.030, neck_z + 0.032),
            (0, -0.035, crown_z),
        ],
        "root",
    )

    # Multi-segment tail chain (`sec_tail_0`, `sec_tail_1`, [`sec_tail_2`])
    tail_pts = _find_tail_chain_points(card, objects)
    tail_names = [f"sec_tail_{i}" for i in range(len(tail_pts) - 1)]
    chain(tail_names, tail_pts, "hips")

    # Limbs + ball-pivoted toe_L/R
    for side, sign in (("L", 1), ("R", -1)):
        arm_pts = [Vector(p) for p in card["arm_" + side]] if ("arm_" + side) in card else [Vector((sign * x, y, z)) for x, y, z in card["arm"]]
        chain(["upperarm_" + side, "forearm_" + side, "hand_" + side], [*arm_pts, arm_pts[-1] + Vector((0, -0.042, -0.015))], "chest")

        leg_pts = [Vector(p) for p in card["leg_" + side]] if ("leg_" + side) in card else [Vector((sign * x, y, z)) for x, y, z in card["leg"]]
        foot_objs = [o for o in objects if o.get("weight_chain") == "foot_" + side]
        fb = _mesh_bounds(foot_objs)
        ankle = leg_pts[-1]
        if fb and (fb[3] - fb[2]) > 0.04:
            min_y, max_y, min_z = fb[2], fb[3], fb[4]
            ball_y = min(ankle.y - 0.025, min_y + 0.38 * (max_y - min_y))
            ball = Vector((ankle.x, ball_y, min_z + 0.024))
            toe_tip = Vector((ankle.x, min_y - 0.006, min_z + 0.014))
        else:
            ball = ankle + Vector((0.0, -0.081, -0.024))
            toe_tip = ball + Vector((0.0, -0.065, -0.012))
        chain(["thigh_" + side, "shin_" + side, "foot_" + side, "toe_" + side], [*leg_pts, ball, toe_tip], "hips")

    # Secondary chains for loose clothing hems & rear ribbons/bows
    cloth_objs = [
        o for o in objects
        if o.get("weight_chain") == "torso" and GARMENT_SEC_PAT.search(o.name.split(".")[0])
    ]
    cb = _mesh_bounds(cloth_objs)
    if cb and (cb[5] - cb[4]) > 0.10 and cb[4] < chest_z * 0.90:
        min_z_c, max_z_c = cb[4], cb[5]
        mid_z_c = 0.55 * max_z_c + 0.45 * min_z_c
        cy_c = cb[6].y
        cx_c = 0.0 if abs(cb[6].x) < 0.08 else cb[6].x
        # Parent lower aprons/coats (extending below hip + 0.14) to "hips" so they move with hips/belly instead of counter-twisting with chest
        if min_z_c < hip + 0.14:
            par_c = "hips"
            z_top_c = min(max_z_c, waist + 0.06)
        else:
            par_c = "chest" if max_z_c > waist + 0.05 else "spine1"
            z_top_c = max(min_z_c + 0.08, mid_z_c)
        z_mid_b = 0.5 * (z_top_c + min_z_c)
        chain(
            ["sec_cloth_0", "sec_cloth_1"],
            [(cx_c, cy_c, z_top_c), (cx_c, cy_c * 1.04, z_mid_b), (cx_c, cy_c * 1.08, min_z_c)],
            par_c,
        )

    # Secondary ear/tuft chains for characters with long ears / owl crown tufts
    if card["slug"] in LONG_EAR_SLUGS:
        for side, sign in (("L", 1), ("R", -1)):
            ear_objs = [
                o for o in objects
                if o.get("weight_chain") == "head"
                and any(k in o.name.lower() for k in ("ear", "tuft"))
                and "lining" not in o.name.lower()
                and "hollow" not in o.name.lower()
                and ((sum(v.co.x for v in o.data.vertices) / max(1, len(o.data.vertices))) * sign > 0.02)
            ]
            # Also match paired lining overlapping the same side
            all_side_ear = [
                o for o in objects
                if o.get("weight_chain") == "head"
                and any(k in o.name.lower() for k in ("ear", "tuft"))
                and ((sum(v.co.x for v in o.data.vertices) / max(1, len(o.data.vertices))) * sign > 0.02)
            ]
            eb = _mesh_bounds(ear_objs or all_side_ear)
            if eb:
                pts_e = [v.co for o in (ear_objs or all_side_ear) for v in o.data.vertices]
                # Root closest to skull center, tip farthest from head center
                hc = Vector((0.0, -0.04, neck_z + 0.25))
                p_root = min(pts_e, key=lambda p: (p - hc).length_squared)
                p_tip = max(pts_e, key=lambda p: (p - p_root).length_squared)
                if (p_tip - p_root).length > 0.08:
                    chain([f"sec_ear_{side}_0"], [p_root, p_tip], "head")

    # Face-system secondary bones: crest/tuft, glasses, whiskers, antennae (all children of head)
    def _pts(objs):
        return [v.co for o in objs for v in o.data.vertices]

    head_objs = [o for o in objects if o.get("weight_chain") == "head"]
    hc = Vector((0.0, -0.04, neck_z + 0.25))
    crest = [o for o in head_objs if CREST_PAT.search(o.name.split(".")[0]) and not (card["slug"] in LONG_EAR_SLUGS and "tuft" in o.name.lower())]
    if crest:
        pts_c = _pts(crest)
        p_root = min(pts_c, key=lambda p: (p - hc).length_squared)
        p_tip = max(pts_c, key=lambda p: (p - p_root).length_squared)
        if (p_tip - p_root).length > 0.03:
            chain(["sec_crest_0"], [p_root, p_tip], "head")
    glasses = [o for o in head_objs if GLASSES_PAT.search(o.name.split(".")[0])]
    if glasses:
        gb = _mesh_bounds(glasses)
        g0 = Vector((gb[6].x, gb[2], gb[6].z))
        chain(["sec_glasses"], [g0, g0 + Vector((0.0, 0.0, 0.04))], "head")
    for side, sign in (("L", 1), ("R", -1)):
        for pat, bname in ((WHISKER_PAT, f"sec_whisker_{side}"), (ANTENNA_PAT, f"sec_antenna_{side}")):
            objs_s = [o for o in head_objs if pat.search(o.name.split(".")[0])
                      and (sum(v.co.x for v in o.data.vertices) / max(1, len(o.data.vertices))) * sign > 0.005]
            if objs_s:
                pts_s = _pts(objs_s)
                p_root = min(pts_s, key=lambda p: abs(p.x))
                p_tip = max(pts_s, key=lambda p: (p - p_root).length_squared)
                if (p_tip - p_root).length > 0.02:
                    chain([bname], [p_root, p_tip], "head")

    # Preserve exact socket bones & extraBones (Umber wing_L/R, Xyla wing_top/bot_L/R)
    for socket in card["sockets"]:
        pt = Vector(socket["position"])
        chain(["socket_" + socket["name"]], [pt, pt + Vector((0, 0, 0.035))], socket["bone"])
    for extra in card.get("extraBones", ()):
        chain([extra["name"]], [Vector(extra["head"]), Vector(extra["tail"])], extra["parent"])

    bpy.ops.object.mode_set(mode="OBJECT")
    if "sec_cloth_0" in segments:
        # Smoothly flare lower front hems of aprons/skirts outward (-Y) so torso belly & striding thighs never clip
        hip_z_c = float(card["spine"][0]) + 0.14
        for o in objects:
            if o.get("weight_chain") == "torso" and GARMENT_SEC_PAT.search(o.name.split(".")[0]):
                zs = [v.co.z for v in o.data.vertices]
                ys = [v.co.y for v in o.data.vertices]
                if not zs or min(ys) >= -0.06:
                    continue
                z_bot = min(zs)
                span = max(0.08, hip_z_c - z_bot)
                changed = False
                for v in o.data.vertices:
                    if v.co.z < hip_z_c and v.co.y < -0.02:
                        drop = max(0.0, min(1.0, (hip_z_c - v.co.z) / span))
                        front = max(0.0, min(1.0, (-v.co.y - 0.02) / 0.18))
                        flare = 0.020 * (drop * drop) * front
                        if flare > 1e-4:
                            v.co.y -= flare
                            changed = True
                if changed:
                    o.data.update()
                    prepare_enhanced([o])

    return arm, segments


def _chain_weights(obj, chain, segments):
    """Smooth projection weighting along a multi-bone chain."""
    groups = {n: (obj.vertex_groups.get(n) or obj.vertex_groups.new(name=n)) for n in chain}
    if len(chain) == 1:
        groups[chain[0]].add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
        return
    starts = [0.0]
    vectors = []
    for n in chain:
        a, b = segments[n]
        d = b - a
        ln = max(1e-6, d.length)
        vectors.append((a, d, ln))
        starts.append(starts[-1] + ln)
    centers = [(a + b) * 0.5 for a, b in zip(starts, starts[1:])]
    for v in obj.data.vertices:
        cands = []
        for i, (a, d, ln) in enumerate(vectors):
            u = max(0.0, min(1.0, (v.co - a).dot(d) / max(1e-8, d.length_squared)))
            cands.append(((a + d * u - v.co).length_squared, starts[i] + u * ln))
        t = min(cands)[1]
        i = next((k for k, c in enumerate(centers) if c >= t), len(centers) - 1)
        if i == 0 or t >= centers[-1]:
            groups[chain[i]].add([v.index], 1.0, "REPLACE")
        else:
            u = (t - centers[i - 1]) / max(1e-6, centers[i] - centers[i - 1])
            u = u * u * (3.0 - 2.0 * u)
            groups[chain[i - 1]].add([v.index], 1.0 - u, "REPLACE")
            groups[chain[i]].add([v.index], u, "REPLACE")


def _smooth_weights(obj, passes=2, factor=0.40):
    """Topology-aware Laplacian weight smoothing capped at 4 groups per vertex, normalized to 1.0."""
    verts = obj.data.vertices
    n_verts = len(verts)
    if n_verts == 0 or len(obj.vertex_groups) <= 1:
        return
    nbrs = [[] for _ in range(n_verts)]
    for e in obj.data.edges:
        a, b = e.vertices
        nbrs[a].append(b)
        nbrs[b].append(a)
    cur = [{g.group: g.weight for g in v.groups if g.weight > 1e-6} for v in verts]
    for _ in range(passes):
        nxt = []
        for i, w in enumerate(cur):
            if not nbrs[i]:
                nxt.append(dict(w))
                continue
            avg = {}
            for nb in nbrs[i]:
                for gi, val in cur[nb].items():
                    avg[gi] = avg.get(gi, 0.0) + val / len(nbrs[i])
            blended = {gi: w.get(gi, 0.0) * (1.0 - factor) + avg.get(gi, 0.0) * factor for gi in set(w) | set(avg)}
            top4 = sorted(blended.items(), key=lambda kv: -kv[1])[:4]
            s = sum(val for _, val in top4)
            nxt.append({gi: val / s for gi, val in top4} if s > 1e-8 else dict(w))
        cur = nxt
    for vg in obj.vertex_groups:
        vg.remove(list(range(n_verts)))
    idx_to_vg = {vg.index: vg for vg in obj.vertex_groups}
    for i, w in enumerate(cur):
        for gi, val in w.items():
            if val > 1e-5:
                idx_to_vg[gi].add([i], val, "REPLACE")


def weight_enhanced(obj, chain_role: str, card, segments):
    """Assign smooth multi-bone weights matching body joints, ball-pivoted toes, and secondary chains."""
    oname = obj.name.split(".")[0]

    # Loose clothing secondary transfer
    if chain_role == "torso" and "sec_cloth_0" in segments and GARMENT_SEC_PAT.search(oname):
        c0_a, _ = segments["sec_cloth_0"]
        _, c1_b = segments["sec_cloth_1"]
        z_top = c0_a.z
        z_bot = c1_b.z
        if z_top - z_bot > 0.04 and min(v.co.z for v in obj.data.vertices) < z_top:
            g_torso = ["hips", "spine1", "spine2", "chest"]
            _chain_weights(obj, g_torso, segments)
            g_s0 = obj.vertex_groups.new(name="sec_cloth_0")
            g_s1 = obj.vertex_groups.new(name="sec_cloth_1")
            g_th_l = obj.vertex_groups.get("thigh_L") or obj.vertex_groups.new(name="thigh_L")
            g_th_r = obj.vertex_groups.get("thigh_R") or obj.vertex_groups.new(name="thigh_R")
            hip_z_lim = float(card["spine"][0]) + 0.12
            z_mid = 0.5 * (z_top + z_bot)
            for v in obj.data.vertices:
                if v.co.z >= z_top:
                    continue
                t = max(0.0, min(1.0, (z_top - v.co.z) / max(1e-5, z_top - z_bot)))
                t_sm = t * t * (3.0 - 2.0 * t)
                cloth_w = min(0.84, t_sm * 0.88)
                thigh_w = 0.0
                if v.co.z < hip_z_lim and abs(v.co.x) > 0.025 and v.co.y < 0.02:
                    drop = max(0.0, min(1.0, (hip_z_lim - v.co.z) / max(0.08, hip_z_lim - z_bot)))
                    lat = max(0.0, min(1.0, (abs(v.co.x) - 0.025) / 0.12))
                    thigh_w = 0.62 * drop * lat
                take = min(0.90, cloth_w + thigh_w)
                for vg in obj.vertex_groups:
                    if vg.name not in ("sec_cloth_0", "sec_cloth_1", "thigh_L", "thigh_R"):
                        try:
                            cur_w = vg.weight(v.index)
                        except RuntimeError:
                            cur_w = 0.0
                        if cur_w > 0:
                            vg.add([v.index], cur_w * (1.0 - take), "REPLACE")
                u_c = max(0.0, min(1.0, (z_mid - v.co.z) / max(1e-5, z_mid - z_bot)))
                eff_cloth = take - thigh_w
                g_s0.add([v.index], eff_cloth * (1.0 - u_c), "ADD")
                g_s1.add([v.index], eff_cloth * u_c, "ADD")
                if thigh_w > 1e-4:
                    (g_th_l if v.co.x >= 0.0 else g_th_r).add([v.index], thigh_w, "ADD")
            _smooth_weights(obj, passes=2, factor=0.35)
            return

    if chain_role == "torso":
        _chain_weights(obj, ["hips", "spine1", "spine2", "chest"], segments)
        _smooth_weights(obj, passes=2, factor=0.35)
        return

    if chain_role == "socket_main":
        _chain_weights(obj, ["socket_" + card["sockets"][0]["name"]], segments)
        return

    if chain_role.startswith("arm_"):
        s = chain_role[-2:]
        _chain_weights(obj, ["chest", "upperarm" + s, "forearm" + s], segments)
        # Keep chest anchor tight ONLY near torso shoulder port
        sh_pt = segments["upperarm" + s][0]
        el_pt = segments["upperarm" + s][1]
        arm_dir = (el_pt - sh_pt).normalized()
        arm_len = max(1e-4, (el_pt - sh_pt).length)
        vg_ch = obj.vertex_groups["chest"]
        vg_ua = obj.vertex_groups["upperarm" + s]
        vg_fa = obj.vertex_groups["forearm" + s]
        for v in obj.data.vertices:
            proj = (v.co - sh_pt).dot(arm_dir) / arm_len
            if proj >= 0.25:
                try:
                    w_ch = vg_ch.weight(v.index)
                except RuntimeError:
                    w_ch = 0.0
                if w_ch > 0.0:
                    vg_ch.remove([v.index])
                    vg_ua.add([v.index], w_ch, "ADD")
        _smooth_weights(obj, passes=2, factor=0.35)
        return

    if chain_role.startswith("leg_"):
        s = chain_role[-2:]
        _chain_weights(obj, ["hips", "thigh" + s, "shin" + s], segments)
        hip_pt = segments["thigh" + s][0]
        vg_hp = obj.vertex_groups["hips"]
        vg_th = obj.vertex_groups["thigh" + s]
        for v in obj.data.vertices:
            if v.co.z < hip_pt.z - 0.04:
                try:
                    w_hp = vg_hp.weight(v.index)
                except RuntimeError:
                    w_hp = 0.0
                if w_hp > 0.0:
                    vg_hp.remove([v.index])
                    vg_th.add([v.index], w_hp, "ADD")
        _smooth_weights(obj, passes=2, factor=0.35)
        return

    if chain_role.startswith("foot_"):
        s = chain_role[-2:]
        ball_pt = segments["toe" + s][0]
        tip_pt = segments["toe" + s][1]
        fwd_len = max(0.03, ball_pt.y - tip_pt.y)
        vg_f = obj.vertex_groups.new(name="foot" + s)
        vg_t = obj.vertex_groups.new(name="toe" + s)
        band = max(0.025, fwd_len * 0.45)
        for v in obj.data.vertices:
            # Recall -Y is forward: v.co.y < ball_pt.y means ahead of ball pivot toward toes
            t = max(0.0, min(1.0, (ball_pt.y + band * 0.3 - v.co.y) / band))
            wt = t * t * (3.0 - 2.0 * t)
            if 1.0 - wt > 1e-5:
                vg_f.add([v.index], 1.0 - wt, "REPLACE")
            if wt > 1e-5:
                vg_t.add([v.index], wt, "REPLACE")
        _smooth_weights(obj, passes=1, factor=0.30)
        return

    if chain_role == "tail":
        tail_chain = [n for n in ("sec_tail_0", "sec_tail_1", "sec_tail_2") if n in segments]
        _chain_weights(obj, tail_chain, segments)
        _smooth_weights(obj, passes=2, factor=0.35)
        return

    if chain_role == "head":
        mid_s = sum((v.co for v in obj.data.vertices), Vector()) / max(1, len(obj.data.vertices))
        side_s = "L" if mid_s.x >= 0 else "R"
        target, rigid = None, False
        if GLASSES_PAT.search(oname) and "sec_glasses" in segments:
            target, rigid = "sec_glasses", True
        elif WHISKER_PAT.search(oname) and f"sec_whisker_{side_s}" in segments:
            target = f"sec_whisker_{side_s}"
        elif ANTENNA_PAT.search(oname) and f"sec_antenna_{side_s}" in segments:
            target = f"sec_antenna_{side_s}"
        elif CREST_PAT.search(oname) and "sec_crest_0" in segments:
            target = "sec_crest_0"
        if target:
            vg_t = obj.vertex_groups.new(name=target)
            if rigid:
                vg_t.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
                return
            a, b = segments[target]
            d = b - a
            ln2 = max(1e-6, d.length_squared)
            vg_h = obj.vertex_groups.new(name="head")
            for v in obj.data.vertices:
                u = max(0.0, min(1.0, (v.co - a).dot(d) / ln2))
                w_e = 0.0 if u <= 0.10 else min(1.0, (u - 0.10) / 0.55)
                w_e = w_e * w_e * (3.0 - 2.0 * w_e)
                if 1.0 - w_e > 1e-5:
                    vg_h.add([v.index], 1.0 - w_e, "REPLACE")
                if w_e > 1e-5:
                    vg_t.add([v.index], w_e, "REPLACE")
            _smooth_weights(obj, passes=1, factor=0.30)
            return

    if chain_role == "head" and any(k in oname.lower() for k in ("ear", "tuft")):
        mid = sum((v.co for v in obj.data.vertices), Vector()) / max(1, len(obj.data.vertices))
        eb_name = "sec_ear_L_0" if mid.x >= 0 else "sec_ear_R_0"
        if eb_name in segments:
            a, b = segments[eb_name]
            d = b - a
            ln2 = max(1e-6, d.length_squared)
            vg_h = obj.vertex_groups.new(name="head")
            vg_e = obj.vertex_groups.new(name=eb_name)
            for v in obj.data.vertices:
                u = max(0.0, min(1.0, (v.co - a).dot(d) / ln2))
                w_e = max(0.0, min(0.85, (u - 0.15) / 0.65)) * 0.85
                w_e = w_e * w_e * (3.0 - 2.0 * w_e) if u > 0.15 else 0.0
                if 1.0 - w_e > 1e-5:
                    vg_h.add([v.index], 1.0 - w_e, "REPLACE")
                if w_e > 1e-5:
                    vg_e.add([v.index], w_e, "REPLACE")
            _smooth_weights(obj, passes=1, factor=0.30)
            return

    # Single-bone rigid fallback (head / hand_L / hand_R / extra wing bones)
    _chain_weights(obj, [chain_role], segments)


def _sample_surround_material(eye_center: Vector, head_candidates):
    """Find exact surrounding head/disc/mask material via ray-cast right behind eye center."""
    deps = bpy.context.evaluated_depsgraph_get()
    for off in ((0.0, 0.0, 0.0), (0.04, 0.0, 0.05), (-0.04, 0.0, 0.05)):
        origin = Vector((eye_center.x + off[0], eye_center.y - 0.35, eye_center.z + off[2]))
        direction = Vector((0.0, 1.0, 0.0))
        best = None
        for ho in head_candidates:
            mw = ho.matrix_world
            inv = mw.inverted()
            ok, loc, _nor, fidx = ho.ray_cast(inv @ origin, (inv.to_3x3() @ direction).normalized(), depsgraph=deps)
            if ok and ho.data.materials:
                d = (mw @ loc - origin).length
                if best is None or d < best[0]:
                    mi = ho.data.polygons[fidx].material_index if 0 <= fidx < len(ho.data.polygons) else 0
                    mat = ho.data.materials[min(mi, len(ho.data.materials) - 1)]
                    best = (d, mat)
        if best is not None:
            return best[1]
    return head_candidates[0].data.materials[0] if head_candidates and head_candidates[0].data.materials else None


def _build_curved_eyelid(side: str, ec: Vector, r_xyz: tuple[float, float, float], lid_mat, is_upper: bool, flat_override=None, arc=False, slug=""):
    """Create thin contoured manifold quad eyelid shell hugging the eye sphere without square protrusion."""
    rx, ry, rz = r_xyz
    # Hug the eye contour tightly (~3%) across full width so closed lids seal corners cleanly behind spectacles
    rx_eff = rx * 1.035
    # Never shallower than the eye itself (deep amphibian/insect eyes poked through the old 0.82*rx cap)
    ry_eff = max(ry * 1.045, rx * 0.38)
    # Shallow disc eyes (Odo) sit in a patch: closed lids must lie nearly flush or they read as raised tufts
    flat = 0.74 if ry_eff < 0.75 * rx else 1.0
    if flat_override is not None:
        flat = flat_override
    rz_eff = rz * 1.035
    n_az, n_el = 14, 6
    az_span = math.radians(88)

    inner_sign = 1.0 if side == "L" else -1.0  # u_az = -1 is the nose side of the left eye

    def shell_grid(theta_back_deg, theta_lead_deg, scale_y_tuck=1.0, y_shift=0.0, lip_tuck=0.0, lead_tilt_deg=0.0, lead_arc_deg=0.0, r_mul=1.0):
        th_b0 = math.radians(theta_back_deg)
        th_l0 = math.radians(theta_lead_deg)
        pts = []
        for layer_idx in (0, 1):  # inner & outer skin of thin eyelid shell (~3-4% radial thickness)
            layer = []
            for j in range(n_el):
                vt = j / (n_el - 1)
                row = []
                for i in range(n_az):
                    u_az = -1.0 + 2.0 * (i / (n_az - 1))
                    # lead_tilt > 0 lowers the nose-side corner of an upper lid
                    th_l = th_l0 + math.radians(lead_tilt_deg) * u_az * inner_sign + math.radians(lead_arc_deg) * (1.0 - u_az * u_az)
                    th = th_b0 * (1.0 - vt) + th_l * vt
                    # Taper thickness cleanly into eye corners
                    corner_taper = max(0.18, math.cos(u_az * math.pi * 0.46))
                    # thin lid, thickness fades to ~15% at both edges -> a soft rounded lip line, never a straight cut/wedge
                    edge_taper = 0.15 + 0.85 * math.sin(math.pi * vt) ** 0.6
                    r_scale = r_mul * (1.006 + (0.020 * corner_taper * edge_taper if layer_idx == 1 else 0.0))
                    # Back part of the shell sinks just inside the eye so it never pokes through the skin/patch
                    # around a half-buried eye (Odo's cream patches, Vesper's big lids) -> only the lip over the
                    # visible eye shows.
                    t_b = min(1.0, vt / 0.45)
                    r_scale *= 0.93 + 0.07 * (t_b * t_b * (3.0 - 2.0 * t_b))
                    az = u_az * az_span * (0.86 + 0.14 * math.cos(th))
                    x = rx_eff * r_scale * math.cos(th) * math.sin(az)
                    y_lip = lip_tuck if (j == n_el - 1 and layer_idx == 1) else 0.0
                    y = -ry_eff * r_scale * scale_y_tuck * math.cos(th) * math.cos(az) + y_shift + y_lip
                    z = rz_eff * r_scale * math.sin(th)
                    row.append(ec + Vector((x, y, z)))
                layer.append(row)
            pts.append(layer)
        return pts

    extra = []
    if is_upper:
        # Basis sits close to the eye (0.75 depth) so stacked lid keys (Blink + LidAngle / LowerLidUp) stay near the
        # eye surface instead of ballooning into domes; back edge stays high (84-86 deg) so no rim shows.
        pts_basis = shell_grid(82.0, 62.0, scale_y_tuck=0.75, y_shift=ry_eff * 0.10)
        if arc:
            # ARC lids: rest lid rides ON the eye surface at the very top (hidden by the brow/skin line) and the
            # halfway pose is its own key, so each linear morph segment spans ~40 deg and never dips into the eye.
            pts_basis = shell_grid(88.0, 80.0, scale_y_tuck=1.0, y_shift=0.0)
        pts_squint = shell_grid(84.0, 26.0, scale_y_tuck=1.00, y_shift=0.0, lip_tuck=-0.0012)
        pts_closed = shell_grid(86.0, -6.0, scale_y_tuck=0.54 * flat, y_shift=-0.001, lip_tuck=-0.0015, lead_arc_deg=-3.0)
        # Contract: UpperLidAngle (+ stern: nose corner down). A hidden lid cannot be extrapolated into
        # the opposite tilt, so the sad/worried side (outer corner down) is its own key, UpperLidSad.
        extra = [(f"UpperLidAngle_{side}", shell_grid(84.0, 50.0, 1.0, 0.0, -0.0010, lead_tilt_deg=24.0)),
                 (f"UpperLidSad_{side}", shell_grid(84.0, 50.0, 1.0, 0.0, -0.0010, lead_tilt_deg=-24.0)),
                 # Contract: HappyClose = the classic "^" joy eye. Seam arcs UP (centre +14 deg, corners -20 deg).
                 (f"HappyClose_{side}", shell_grid(86.0, -22.0, 0.50 * flat, -0.001, -0.0015, lead_arc_deg=40.0))]
        if arc:
            if slug in HALF_ALMOND:
                c = HALF_ALMOND[slug]
                half = shell_grid(87.0, c, scale_y_tuck=1.0, y_shift=0.0, lead_arc_deg=37.0 - c, r_mul=1.03)
            else:
                half = shell_grid(87.0, HALF_UP.get(slug, 37.0), scale_y_tuck=1.0, y_shift=0.0, lead_arc_deg=-1.5)
            extra += [(f"Blink_Half_{side}", half), ("Blink_Half", half),
                      (f"HappyClose_Half_{side}", shell_grid(87.0, 29.0, 1.0, 0.0, 0.0, lead_arc_deg=20.0))]
    else:
        pts_basis = shell_grid(-82.0, -62.0, scale_y_tuck=0.75, y_shift=ry_eff * 0.10)
        if arc:
            pts_basis = shell_grid(-88.0, -80.0, scale_y_tuck=1.0, y_shift=0.0, r_mul=0.975)
        pts_squint = shell_grid(-84.0, -26.0, scale_y_tuck=1.00, y_shift=0.0)
        pts_closed = shell_grid(-86.0, 3.0, scale_y_tuck=0.50 * flat, y_shift=-0.0005, r_mul=0.975)
        # Contract: lower lid pushes up (smile cheek squish / suspicion).
        extra = [(f"LowerLidUp_{side}", shell_grid(-84.0, -26.0, 1.0, 0.0, 0.0, lead_arc_deg=12.0)),  # smile arc, not a flat edge
                 # Lower lid rides up under the arched upper lid (3 deg overlap) -> one soft crescent, no slab
                 (f"HappyClose_{side}", shell_grid(-86.0, -26.0, 0.46 * flat, -0.0005, 0.0, lead_arc_deg=40.0, r_mul=0.975))]
        if arc:
            if slug in HALF_ALMOND:
                c = HALF_ALMOND[slug]
                half = shell_grid(-87.0, -c, scale_y_tuck=1.0, y_shift=0.0, lead_arc_deg=-(38.0 - c), r_mul=1.0)
            else:
                half = shell_grid(-87.0, HALF_LOW.get(slug, -38.0), scale_y_tuck=1.0, y_shift=0.0, r_mul=0.975)
            extra += [(f"Blink_Half_{side}", half), ("Blink_Half", half),
                      (f"HappyClose_Half_{side}", shell_grid(-87.0, -53.0, 1.0, 0.0, 0.0, lead_arc_deg=20.0, r_mul=0.975))]

    bm = bmesh.new()
    in_b = [[bm.verts.new(p) for p in row] for row in pts_basis[0]]
    out_b = [[bm.verts.new(p) for p in row] for row in pts_basis[1]]
    for j in range(n_el - 1):
        for i in range(n_az - 1):
            bm.faces.new((out_b[j][i], out_b[j][i + 1], out_b[j + 1][i + 1], out_b[j + 1][i])).smooth = True
            bm.faces.new((in_b[j][i], in_b[j + 1][i], in_b[j + 1][i + 1], in_b[j][i + 1])).smooth = True
    for i in range(n_az - 1):
        for j, flip in ((0, True), (n_el - 1, False)):
            q = (out_b[j][i], in_b[j][i], in_b[j][i + 1], out_b[j][i + 1])
            bm.faces.new(tuple(reversed(q)) if flip else q).smooth = True
    for j in range(n_el - 1):
        for i, flip in ((0, False), (n_az - 1, True)):
            q = (out_b[j][i], out_b[j + 1][i], in_b[j + 1][i], in_b[j][i])
            bm.faces.new(tuple(reversed(q)) if flip else q).smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    name = f"Eyelid_{'Upper' if is_upper else 'Lower'}_{side}"
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if lid_mat:
        me.materials.append(lid_mat)
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    obj["weight_chain"] = "head"
    obj["face_role"] = name

    def apply_grid(kb, grid):
        idx = 0
        for layer in grid:
            for row in layer:
                for pt in row:
                    kb.data[idx].co = pt
                    idx += 1

    obj.shape_key_add(name="Basis")
    for kname, grid in ((f"Blink_{side}", pts_closed), ("Blink", pts_closed), (f"Squint_{side}", pts_squint), *extra):
        kb = obj.shape_key_add(name=kname, from_mix=False)
        apply_grid(kb, grid)
        kb.value = 0.0
    return obj


def _make_inner_mouth_mesh(name, center, radii, mat_or_hex):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=8, radius=1.0)
    for v in bm.verts:
        v.co = Vector((center.x + v.co.x * radii[0], center.y + v.co.y * radii[1], center.z + v.co.z * radii[2]))
    for f in bm.faces:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    if isinstance(mat_or_hex, str):
        m = bpy.data.materials.get(f"mouth_{name}_{mat_or_hex}")
        if m is None:
            m = bpy.data.materials.new(f"mouth_{name}_{mat_or_hex}")
            col = (*shapes.srgb(mat_or_hex), 1.0)
            m.diffuse_color = col
            m.use_nodes = True
            bsdf = m.node_tree.nodes.get("Principled BSDF")
            bsdf.inputs["Base Color"].default_value = col
            bsdf.inputs["Roughness"].default_value = 0.45
        mat = m
    else:
        mat = mat_or_hex
    me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    obj["weight_chain"] = "head"
    obj["face_role"] = name
    return obj


def _bvh_local(objs):
    from mathutils.bvhtree import BVHTree
    verts, polys = [], []
    for o in objs:
        base = len(verts)
        verts.extend(v.co.copy() for v in o.data.vertices)
        polys.extend([base + i for i in p.vertices] for p in o.data.polygons)
    return BVHTree.FromPolygons(verts, polys) if polys else None


def _seat_inner_mouth(inner, objects):
    """Push tongue/teeth straight back (+Y) until they no longer cut through the muzzle/beak/head shell at rest."""
    skip = ("Eye_", "Glint_", "Eyelid_", "Brow_", "Mouth aperture")
    shell = [o for o in objects if o.get("weight_chain") == "head" and o not in inner
             and not (o.get("face_role", "") or "").startswith(skip) and o.name.split(".")[0] not in ("Tongue", "Front teeth")
             and not GLASSES_PAT.search(o.name)]
    tree = _bvh_local(shell)
    if tree is None:
        return
    for o in inner:
        for _step in range(24):
            t = _bvh_local([o])
            if not tree.overlap(t):
                break
            for v in o.data.vertices:
                v.co.y += 0.0015
        o["seated_back_m"] = round(0.0015 * _step, 4)


def build_enhanced_face(card, objects, arm, segments):
    """Upgrade authored facial objects with full 30+ hero morphs, spherical eye aim, integrated eyelids & inner mouth."""
    slug = card["slug"]
    head_candidates = [o for o in objects if o.get("weight_chain") == "head" and HEAD_RAY_PAT.match(o.name.split(".")[0])]
    if not head_candidates:
        head_candidates = [o for o in objects if o.get("weight_chain") == "head"]

    eye_data = {}
    for side in ("L", "R"):
        eo = next((o for o in objects if o.get("face_role") == f"Eye_{side}"), None)
        if eo:
            xs = [v.co.x for v in eo.data.vertices]
            ys = [v.co.y for v in eo.data.vertices]
            zs = [v.co.z for v in eo.data.vertices]
            ec = Vector(((min(xs) + max(xs)) * 0.5, (min(ys) + max(ys)) * 0.5, (min(zs) + max(zs)) * 0.5))
            r_xyz = (max(0.015, (max(xs) - min(xs)) * 0.5), max(0.010, (max(ys) - min(ys)) * 0.5), max(0.015, (max(zs) - min(zs)) * 0.5))
            eye_data[side] = (ec, r_xyz)

    # Create integrated curved eyelids for each eye + Tongue & Front teeth
    extra_face_objs = []
    for side, (ec, r_xyz) in eye_data.items():
        lid_mat = _sample_surround_material(ec, head_candidates)
        if slug in LID_MAT_OBJ:
            mo = next((o for o in objects if o.name.split(".")[0] == LID_MAT_OBJ[slug] and o.data.materials), None)
            if mo:
                lid_mat = mo.data.materials[0]
        extra_face_objs.append(_build_curved_eyelid(side, ec, r_xyz, lid_mat, is_upper=True, flat_override=LID_FLAT.get(slug), arc=slug in ARC_LIDS, slug=slug))
        extra_face_objs.append(_build_curved_eyelid(side, ec, r_xyz, lid_mat, is_upper=False, flat_override=LID_FLAT.get(slug), arc=slug in ARC_LIDS, slug=slug))

    # Grab exact mouth aperture center, width & front-skin clearance via ray-cast
    mouth_obj = next((o for o in objects if o.get("face_role") == "Mouth aperture"), None)
    mc = Vector()
    mw = 0.05
    mouth_skin_y = 0.0
    if mouth_obj:
        mxs = [v.co.x for v in mouth_obj.data.vertices]
        mys = [v.co.y for v in mouth_obj.data.vertices]
        mzs = [v.co.z for v in mouth_obj.data.vertices]
        mc = Vector(((min(mxs) + max(mxs)) * 0.5, (min(mys) + max(mys)) * 0.5, (min(mzs) + max(mzs)) * 0.5))
        mw = max(0.025, (max(mxs) - min(mxs)) * 0.5)
        # Ray-cast from in front of mouth slightly below center to find any overhanging snout/muzzle skin
        deps_m = bpy.context.evaluated_depsgraph_get()
        muzzle_objs = [o for o in objects if o.get("weight_chain") == "head" and re.search(r"(muzzle|snout|jaw|chin|face|head|beak|bill|body)", o.name, re.I)] or head_candidates
        hit_y_best = mc.y
        for z_probe in (mc.z, mc.z - mw * 0.20):
            orig_m = Vector((mc.x, mc.y - 0.30, z_probe))
            for ho in muzzle_objs:
                mw_m = ho.matrix_world
                inv_m = mw_m.inverted()
                ok, loc, _nor, _fi = ho.ray_cast(inv_m @ orig_m, (inv_m.to_3x3() @ Vector((0.0, 1.0, 0.0))).normalized(), depsgraph=deps_m)
                if ok:
                    hy = (mw_m @ loc).y
                    # Stay local to lower muzzle front slope while ignoring distant nose tips (> 6.5 cm)
                    if hy < hit_y_best and (mc.y - hy) < 0.065:
                        hit_y_best = hy
        mouth_skin_y = hit_y_best
        tg = _make_inner_mouth_mesh("Tongue", Vector((mc.x, mc.y + 0.015, mc.z)), (mw * 0.40, 0.0045, mw * 0.015), "C46D74")
        extra_face_objs.append(tg)
        if slug not in NO_TEETH_SLUGS:
            teeth_mat = shapes.colors[1] if len(shapes.colors) > 1 else "F2E9DA"
            th = _make_inner_mouth_mesh("Front teeth", Vector((mc.x, mc.y + 0.013, mc.z)), (mw * 0.46, 0.0040, mw * 0.014), teeth_mat)
            extra_face_objs.append(th)

    if mouth_obj:
        _seat_inner_mouth([o for o in extra_face_objs if o.name.split(".")[0] in ("Tongue", "Front teeth")], objects)
    if slug in GAPE and GAPE[slug].get("hinge"):
        bk = next((o for o in objects if o.name.split(".")[0] == GAPE[slug]["upper"]), None)
        if bk is not None and not bk.data.shape_keys:
            bk["_beak_low"] = _split_beak(bk, GAPE[slug]["knots"])
    if slug in GAPE:
        gape = _build_beak_gape(dict(GAPE[slug], _hw=GAPE_HW.get(slug, 0.72), _taper=GAPE_TAPER.get(slug, 0.0), _fill=GAPE_FILL.get(slug, 0.0), _edge=GAPE_EDGE.get(slug, 0.0)), objects, mouth_obj.data.materials[0] if (mouth_obj and mouth_obj.data.materials) else None)
        if gape:
            extra_face_objs.append(gape)

    # Apply prepare_enhanced (`_SMOOTHNORMAL`) on newly added eyelid/tongue/teeth meshes BEFORE attaching!
    if extra_face_objs:
        prepare_enhanced(extra_face_objs)
        for no in extra_face_objs:
            no.vertex_groups.new(name="head").add(list(range(len(no.data.vertices))), 1.0, "REPLACE")
            no.parent = arm
            no.modifiers.new("Town skin", "ARMATURE").object = arm
        objects.extend(extra_face_objs)

    def set_morph(obj_m, kname, fn):
        if obj_m.data.shape_keys and kname in obj_m.data.shape_keys.key_blocks:
            kb = obj_m.data.shape_keys.key_blocks[kname]
            for v, p in zip(obj_m.data.vertices, kb.data):
                p.co = Vector(fn(v.co))
            return kb
        return morph(obj_m, kname, fn)

    # Mouth must read from the front at phone size: full JawOpen at least ~half the eye height (Lottie's wide mouth already does -> gain 1).
    mouth_gain = 1.0
    if mouth_obj:
        mzs0 = [v.co.z for v in mouth_obj.data.vertices]
        hz0 = max(1e-4, 0.5 * (max(mzs0) - min(mzs0)))
        eye_h = 2.0 * max((r[2] for _c, r in eye_data.values()), default=0.05)
        mouth_gain = max(1.0, min(5.0, MOUTH_TARGET.get(slug, 0.5) * eye_h / (2.0 * hz0 * 0.45 / 0.052)))
        print("MOUTH GAIN", slug, round(mouth_gain, 3), "hz0", round(hz0, 4), "eye_h", round(eye_h, 4), flush=True)

    # Add full hero morphs across all authored + added facial meshes
    has_lower_jaw = any(
        o.get("face_role") == "Lower jaw"
        or "lower bill" in o.name.lower()
        or "lower beak" in o.name.lower()
        or "lower mandible" in o.name.lower()
        or o.name.split(".")[0].lower() in ("chin", "lower lip")
        for o in objects
    )
    has_sculpted_teeth = any("front tooth" in o.name.lower() for o in objects)
    for obj in objects:
        label = obj.get("face_role", "") or obj.name.split(".")[0]
        xs = [v.co.x for v in obj.data.vertices]
        zs = [v.co.z for v in obj.data.vertices]
        ys = [v.co.y for v in obj.data.vertices]
        center = Vector(((min(xs) + max(xs)) * 0.5, (min(ys) + max(ys)) * 0.5, (min(zs) + max(zs)) * 0.5)) if xs else Vector()

        if label.startswith(("Eye_", "Glint_")):
            side = label[-1]
            ec, _r_xyz = eye_data.get(side, (Vector((center.x, center.y, card["eyeZ"])), (0.045, 0.027, 0.060)))

            # Gently tuck only protruding front cornea inward (+Y) during Blink so curved eyelids wrap cleanly
            def _tuck(v, ec=ec):
                dy = max(0.0, ec.y - v.y)
                if slug in DEEP_TUCK:
                    k = DEEP_TUCK[slug]
                    if slug in ("kip", "mossback"):  # round-6 values, already QA-passed
                        return (ec.x + (v.x - ec.x) * 0.92, v.y + 1.0 * dy, ec.z + (v.z - ec.z) * 0.88)
                    return (ec.x + (v.x - ec.x) * k, ec.y + (v.y + dy - ec.y) * k, ec.z + (v.z - ec.z) * k)
                return (v.x, v.y + 0.85 * dy, ec.z + (v.z - ec.z) * 0.97)

            if label.startswith("Glint_"):
                # The glint floats just in front of the eye: on a closed eye it must sink fully inside the eyeball,
                # otherwise it pokes through the flatter closed lids as a pale smear (Vesper Big Joy).
                def _tuck(v, ec=ec):
                    return tuple(ec + (v - ec) * 0.25)
            set_morph(obj, f"Blink_{side}", _tuck)
            set_morph(obj, "Blink", _tuck)
            set_morph(obj, f"HappyClose_{side}", _tuck)
            if slug in ARC_LIDS:
                k_half = 0.50 if label.startswith("Glint_") else 0.80
                _half = lambda v, ec=ec, k=k_half: tuple(ec + (v - ec) * k)
                for hk in (f"Blink_Half_{side}", "Blink_Half", f"HappyClose_Half_{side}"):
                    set_morph(obj, hk, _half)

            def _rot_eye(v, rx, rz, ec=ec):
                q = Euler((rx, 0.0, rz), "XYZ").to_matrix()
                return ec + q @ (v - ec)

            set_morph(obj, "GazeX", lambda v, ec=ec: _rot_eye(v, 0.0, -0.22, ec)).slider_min = -1.0
            set_morph(obj, "GazeY", lambda v, ec=ec: _rot_eye(v, -0.18, 0.0, ec)).slider_min = -1.0
            set_morph(obj, "EyeSize", lambda v, ec=ec: ec + (v - ec) * 1.18).slider_min = -1.0

        elif "heavy lid" in obj.name.lower():
            side = "L" if center.x >= 0.0 else "R"
            hb = HEAVY_LID.get(slug, {}).get("Blink", (-0.005, -0.016))
            set_morph(obj, f"Blink_{side}", lambda v, hb=hb: (v.x, v.y + hb[0], v.z + hb[1]))
            set_morph(obj, "Blink", lambda v, hb=hb: (v.x, v.y + hb[0], v.z + hb[1]))
            set_morph(obj, f"Squint_{side}", lambda v: (v.x, v.y - 0.003, v.z - 0.009))
            set_morph(obj, f"HappyClose_{side}", lambda v: (v.x, v.y + 0.002, v.z - 0.010))
            if slug in ARC_LIDS:
                for hk in (f"Blink_Half_{side}", "Blink_Half"):
                    set_morph(obj, hk, lambda v, hh=HEAVY_LID.get(slug, {}).get("Half", (-0.0025, -0.008)): (v.x, v.y + hh[0], v.z + hh[1]))
                set_morph(obj, f"HappyClose_Half_{side}", lambda v: (v.x, v.y + 0.001, v.z - 0.005))

        elif label.startswith("Brow_"):
            side = label[-1]
            set_morph(obj, f"BrowRaise_{side}", lambda v: (v.x, v.y, v.z + 0.032)).slider_min = -1.0
            sign_b = 1.0 if side == "L" else -1.0
            set_morph(obj, f"BrowTilt_{side}", lambda v, c=center, sb=sign_b: (v.x, v.y, v.z + (v.x - c.x) * 0.42 * sb)).slider_min = -1.0
            for key, dy, tilt in (("Concern", 0.006, -0.23), ("Anger", -0.009, 0.30), ("Curiosity", 0.016, 0.12)):
                sb_c = 1.0 if center.x >= 0 else -1.0
                set_morph(obj, key, lambda v, c=center, dy=dy, tilt=tilt, sb_c=sb_c: (v.x, v.y, v.z + dy + (v.x - c.x) * tilt * sb_c))

        elif label == "Mouth aperture" and mouth_obj:
            gain = mouth_gain
            obj["mouth_gain"] = round(gain, 3)
            hz_top = max(v.co.z for v in obj.data.vertices) - mc.z
            shapes_tbl = dict(VISEMES, JawOpen=(1.0, 0.45, 0.0), Smile=(1.18, 0.06, 0.0), Frown=(0.85, 0.16, 0.0), Surprise=(0.65, 0.65, 0.0))
            front_clear = 0.0 if (has_lower_jaw or has_sculpted_teeth) else max(0.0, mc.y - mouth_skin_y)
            for key, (width, aperture, push) in shapes_tbl.items():
                def _reshape(v, gain=gain, mc=mc, mw=mw, fc=front_clear, hlj=has_lower_jaw, hst=has_sculpted_teeth, width=width, aperture=aperture, push=push, key=key):
                    dx = v.x - mc.x
                    dz = v.z - mc.z
                    curve = 0.18 if key == "Smile" else (-0.12 if key == "Frown" else 0.0)
                    open_t = min(1.0, aperture * 3.2)
                    if hlj:
                        y_fwd = 0.002 * open_t + MOUTH_FWD.get(slug, 0.0) * open_t
                        z_slope = 0.0
                    elif hst:
                        y_fwd = 0.003 * open_t
                        z_slope = -0.012 * open_t
                    else:
                        y_fwd = max(0.052 * push, aperture * 0.016) + fc * 0.68 * open_t
                        z_slope = -fc * 0.44 * open_t if fc > 0.020 else 0.0
                    if slug in ANCHOR_TOP:
                        # top edge (upper lip) stays; the opening grows downward only, no forward bulge
                        top = mc.z + hz_top
                        z_shift = (MOUTH_TOP_Z[slug] - top) * open_t if slug in MOUTH_TOP_Z else 0.0
                        widen = 1.0 + (MOUTH_WIDEN.get(slug, 1.0) - 1.0) * open_t
                        x_new = mc.x + dx * width * widen
                        hw_c, drop_c = MOUTH_CURVE.get(slug, (1.0, 0.0))
                        z_curve = drop_c * ((x_new - mc.x) / hw_c) ** 2 * open_t
                        return (
                            x_new,
                            v.y - min(y_fwd, 0.003 * open_t) + MOUTH_BACK.get(slug, 0.0) * open_t,
                            top - (top - v.z) * max(1.0, aperture * gain / 0.052) + (dx / mw) ** 2 * mw * curve + z_curve + z_shift,
                        )
                    return (
                        mc.x + dx * width,
                        v.y - y_fwd,
                        mc.z + dz * aperture * gain / 0.052 - 0.011 * aperture * gain + z_slope + (dx / mw) ** 2 * mw * curve,
                    )
                set_morph(obj, key, _reshape)
            for s_lbl, s_sgn in (("L", 1.0), ("R", -1.0)):
                set_morph(obj, f"Corner_{s_lbl}", lambda v, mc=mc, mw=mw, sg=s_sgn: (
                    v.x, v.y, v.z + max(0.0, (v.x - mc.x) / mw * sg) ** 1.4 * mw * 0.30
                )).slider_min = -1.0
            set_morph(obj, "Width", lambda v, mc=mc: (mc.x + (v.x - mc.x) * 1.24, v.y, v.z)).slider_min = -1.0
            if SPECIES.get(slug) == "bird" and not has_lower_jaw:
                # Beak gape at rest is a hairline tucked under the beak, not a dark crease; keys keep their full open.
                basis = obj.data.shape_keys.key_blocks[0]
                for v, b in zip(obj.data.vertices, basis.data):
                    v.co = Vector((v.co.x, v.co.y + 0.003, mc.z + (v.co.z - mc.z) * 0.30))
                    b.co = v.co.copy()

        elif slug in LINE_PARTS and obj.name.split(".")[0] == "Mouth line":
            # the frown line itself parts: verts below the tube's centreline drop, most at the middle, none at corners
            # smooth centreline z(x) = c0 + c2*x^2 (least squares) -> no sawtooth from per-bin mids
            pts_l = [(v.co.x - center.x, v.co.z) for v in obj.data.vertices]
            n_l = len(pts_l); sx2 = sum(x * x for x, _ in pts_l); sx4 = sum(x ** 4 for x, _ in pts_l)
            sz = sum(z for _, z in pts_l); sx2z = sum(x * x * z for x, z in pts_l)
            det = n_l * sx4 - sx2 * sx2
            c2 = (n_l * sx2z - sx2 * sz) / det if abs(det) > 1e-12 else 0.0
            c0 = (sz - c2 * sx2) / n_l
            mid_z = lambda x, c0=c0, c2=c2: c0 + c2 * (x - center.x) ** 2
            hw_l = 0.5 * (max(xs) - min(xs))
            tbl = dict(VISEMES, JawOpen=(1.0, 0.45, 0.0), Surprise=(0.65, 0.65, 0.0))
            for key, (_w, ap, _p) in tbl.items():
                if key in ("MBP",):
                    continue
                d = LINE_PARTS[slug] * min(1.0, ap / 0.45)
                set_morph(obj, key, lambda v, d=d: (v.x, v.y, v.z - (d * max(0.0, 1.0 - (abs(v.x - center.x) / (hw_l * 0.92)) ** 2) if v.z < mid_z(v.x) else 0.0)))

        elif label in ("Front teeth", "Tongue") and mouth_obj:
            kname = "Teeth" if label == "Front teeth" else "Tongue"
            front_clear = 0.0 if has_lower_jaw else max(0.0, mc.y - mouth_skin_y)
            z_slope = (-0.012 if has_sculpted_teeth else (-front_clear * 0.44 if front_clear > 0.020 else 0.0))
            dz_off = mw * (0.14 if label == "Front teeth" else -0.14) + z_slope
            # Keep tongue tucked cleanly inside beak gaps when explicit lower bill/beak opens
            if has_lower_jaw:
                dy_pull = -0.016
            elif has_sculpted_teeth:
                dy_pull = -0.018
            else:
                dy_pull = -(0.030 if label == "Front teeth" else 0.0325) - front_clear * 0.72
            set_morph(obj, kname, lambda v, mc=mc, dz_off=dz_off, dy_pull=dy_pull: (v.x, v.y + dy_pull, mc.z + (v.z - mc.z) * 3.8 + dz_off))
            for vk in ("AA", "Surprise"):
                set_morph(obj, vk, lambda v, mc=mc, dz_off=dz_off, dy_pull=dy_pull: (v.x, v.y + dy_pull * 1.05, mc.z + (v.z - mc.z) * 3.4 + dz_off * 0.85))
            if label == "Front teeth":
                for vk in ("EE", "FV"):
                    set_morph(obj, vk, lambda v, mc=mc, dz_off=dz_off, dy_pull=dy_pull: (v.x, v.y + dy_pull * 0.95, mc.z + (v.z - mc.z) * 3.0 + dz_off * 0.7))
            else:
                for vk in ("OH", "L", "TH"):
                    set_morph(obj, vk, lambda v, mc=mc, dz_off=dz_off, dy_pull=dy_pull: (v.x, v.y + dy_pull * 0.98, mc.z + (v.z - mc.z) * 3.0 + dz_off * 0.75))

        elif label == "Beak gape":
            gcfg = GAPE[slug]
            bottom = set(obj["gape_bottom"])
            if gcfg.get("hinge"):
                hinge = Vector(gcfg["knots"][0])
                table = {k: (lambda v, a=a * HINGE_SCALE.get(slug, 1.0), h=hinge: _hinge_rot(v, h, a)) for k, a in BEAK_HINGE.items()}
            else:
                low = next((o for o in objects if o.name.split(".")[0] == gcfg["lower"]), None)
                by = max(v.co.y for v in low.data.vertices) if low else 0.0
                sc_j = JAW_SHEAR_SCALE.get(slug, 1.0)
                xm = max(abs(v.co.x) for v in low.data.vertices) if low else 1.0
                hold = LOWER_SIDE_HOLD.get(slug, 0.0)
                table = {k: (lambda v, by=by, am=am * sc_j, xm=xm, hold=hold: Vector((v.x, v.y, v.z - max(0.0, by - v.y) * am * (1.0 - hold * min(1.0, abs(v.x) / xm) ** 2)))) for k, am in LOWER_JAW_SHEAR.items()}
            for kname, fn in table.items():
                kb = set_morph(obj, kname, lambda v: v)
                for i, (v, p) in enumerate(zip(obj.data.vertices, kb.data)):
                    p.co = fn(v.co) if i in bottom else v.co.copy()

        elif slug in GAPE and GAPE[slug].get("hinge") and obj.name.split(".")[0] == GAPE[slug]["upper"]:
            gk = [Vector(k) for k in GAPE[slug]["knots"]]
            hinge = gk[0]
            wts = obj["_beak_low"]
            for kname, ang in ((k, a * HINGE_SCALE.get(slug, 1.0)) for k, a in BEAK_HINGE.items()):
                kb = set_morph(obj, kname, lambda v: v)
                for v, p, w in zip(obj.data.vertices, kb.data, wts):
                    p.co = _hinge_rot(v.co, hinge, ang * w) if w > 1e-3 else v.co.copy()

        elif label == "Lower jaw" or "lower bill" in obj.name.lower() or "lower beak" in obj.name.lower() or "lower mandible" in obj.name.lower() or obj.name.split(".")[0].lower() in ("chin", "lower lip"):
            back_y = max(ys) if ys else -0.2
            xm_l = max(1e-4, max(abs(x) for x in xs)) if xs else 1.0
            hold_l = LOWER_SIDE_HOLD.get(slug, 0.0)
            for kname, amount in ((k, a * JAW_SHEAR_SCALE.get(slug, 1.0)) for k, a in LOWER_JAW_SHEAR.items()):
                set_morph(obj, kname, lambda v, by=back_y, am=amount, xm=xm_l, hd=hold_l: (v.x, v.y, v.z - max(0.0, by - v.y) * am * (1.0 - hd * min(1.0, abs(v.x) / xm) ** 2)))

        elif mouth_obj and not has_lower_jaw and slug not in GAPE and any(k in obj.name.split(".")[0].lower() for k in ("muzzle", "whisker pad", "beak", "bill", "head")):
            # Soft localized lower-jaw / chin hinge for characters without a separate lower-jaw mesh
            z_top = mc.z + mw * 0.12
            z_bot = mc.z - mw * 2.2
            y_back = mc.y + mw * 2.8
            x_half = mw * 2.2
            oname_l = obj.name.split(".")[0].lower()
            is_muzzle = any(k in oname_l for k in ("muzzle", "beak", "bill"))
            # Check if any vertex actually lies in the lower-chin zone
            has_chin_v = any(
                v.co.z < z_top and v.co.z > z_bot and v.co.y < y_back and abs(v.co.x - mc.x) < x_half
                for v in obj.data.vertices
            )
            if has_chin_v:
                for kname, drop in {"JawOpen": 0.028, "AA": 0.032, "OH": 0.020, "Surprise": 0.035, "Smile": 0.004}.items():
                    def _chin_drop(v, zt=z_top, zb=z_bot - mw * (mouth_gain - 1.0), yb=y_back, xh=x_half, m_x=mc.x, d=drop * min(2.0, mouth_gain)):
                        if v.z >= zt or v.z <= zb or v.y >= yb or abs(v.x - m_x) >= xh:
                            return (v.x, v.y, v.z)
                        wz = math.sin(max(0.0, min(1.0, (zt - v.z) / max(1e-4, zt - zb))) * math.pi * 0.5)
                        if v.z < (zt + zb) * 0.5:
                            wz *= max(0.0, (v.z - zb) / max(1e-4, (zt + zb) * 0.5 - zb))
                        wy = max(0.0, min(1.0, (yb - v.y) / max(1e-4, yb - mc.y + 0.03)))
                        wx = max(0.0, 1.0 - (abs(v.x - m_x) / xh) ** 2)
                        return (v.x, v.y, v.z - d * wz * wy * wx)
                    set_morph(obj, kname, _chin_drop)
            if is_muzzle and any(k in oname_l for k in ("muzzle", "whisker pad")):
                c_m = center
                set_morph(obj, "CheekPuff", lambda v, c_m=c_m: c_m + (v - c_m) * 1.10)

    add_contract_morphs(card, objects, eye_data, mouth_obj, mc, mw, head_candidates)
    for o in objects:
        for prop in ("_beak_low", "gape_bottom"):
            if prop in o.keys():
                del o[prop]
    for o in objects:
        nm = o.name.split(".")[0]
        if nm == "Tongue" and slug in HIDE_TONGUE:
            _collapse_into(o, Vector(HIDE_TONGUE[slug]))
        if nm == "Mouth aperture" and slug in HIDE_APERTURE:
            _collapse_into(o, Vector(HIDE_APERTURE[slug]))
    if slug in GAPE:
        hide_at = Vector(GAPE[slug]["knots"][0]) + Vector((0.0, -0.01, 0.0))
        for o in objects:
            if o.name.split(".")[0] in ("Mouth aperture", "Tongue", "Front teeth"):
                _collapse_into(o, hide_at)


def _falloff(d, radius):
    """Smooth 1 -> 0 bump over [0, radius]."""
    if d >= radius:
        return 0.0
    t = 1.0 - (d / radius) ** 2
    return t * t


def add_contract_morphs(card, objects, eye_data, mouth_obj, mc, mw, head_candidates):
    """FACE_SYSTEM_BRIEF contract morphs (beyond the eyelid keys built with the lids).

    Brows: BrowPinch, BrowSquash_L/R. Eyes: LidWide_L/R. Mammal+bird: CheekLift_L/R. Mammal: NoseScrunch.
    Bird: BeakCorner_L/R. Amphibian/reptile: ThroatPuff. All: ChinTuck. Every displacement is scaled by the
    character's own eye radius so small kids and tall elders read the same on a phone.
    """
    slug = card["slug"]
    species = SPECIES.get(slug, "mammal")
    eye_r = max((max(r[0], r[2]) for _c, r in eye_data.values()), default=0.05)
    inner_names = ("Front teeth", "Tongue", "Mouth aperture")
    is_eye = lambda o: (o.get("face_role", "") or "").startswith(("Eye_", "Glint_", "Eyelid_"))

    def add(obj, name, fn, signed=False):
        if not obj.data.shape_keys:
            obj.shape_key_add(name="Basis")
        kb = obj.shape_key_add(name=name, from_mix=False)
        moved = False
        for v, p in zip(obj.data.vertices, kb.data):
            co = Vector(fn(v.co))
            moved = moved or (co - v.co).length > 1e-6
            p.co = co
        kb.value = 0.0
        if signed:
            kb.slider_min = -1.0
        if not moved:
            obj.shape_key_remove(kb)
            if len(obj.data.shape_keys.key_blocks) == 1:
                obj.shape_key_clear()
            return False
        return True

    # Head-sized helpers
    hb = _mesh_bounds(head_candidates) if head_candidates else None
    head_h = (hb[5] - hb[4]) if hb else 8 * eye_r
    head_w = (hb[1] - hb[0]) if hb else 8 * eye_r
    skin = [o for o in objects if o.get("weight_chain") == "head" and not is_eye(o)
            and (o.get("face_role", "") or o.name.split(".")[0]) not in inner_names
            and not GLASSES_PAT.search(o.name)]

    # Eyes: LidWide = eye opens taller (upper lid pulled up past neutral reads as a taller eye + glint)
    for o in objects:
        role = o.get("face_role", "") or ""
        if role.startswith(("Eye_", "Glint_")):
            side = role[-1]
            ec, _r = eye_data.get(side, (None, None))
            if ec is None:
                continue
            if role.startswith("Glint_"):
                # glint rides the eye but must not climb past the eye top onto the head skin (Vesper startle smear)
                add(o, f"LidWide_{side}", lambda v, ec=ec: (v.x, v.y - 0.004 * eye_r / 0.05, v.z + 0.03 * eye_r))
            else:
                add(o, f"LidWide_{side}", lambda v, ec=ec: (ec.x + (v.x - ec.x) * 1.04, v.y - 0.004 * eye_r / 0.05, ec.z + (v.z - ec.z) * 1.13 + 0.06 * eye_r))

    # Brows
    for o in objects:
        role = o.get("face_role", "") or ""
        if not role.startswith("Brow_"):
            continue
        side = role[-1]
        xs = [v.co.x for v in o.data.vertices]
        cx = 0.5 * (min(xs) + max(xs))
        hw = max(1e-3, 0.5 * (max(xs) - min(xs)))
        out = 1.0 if cx >= 0 else -1.0

        def u_of(v, cx=cx, hw=hw, out=out):
            return max(-1.0, min(1.0, (v.x - cx) / hw * out))  # -1 nose end, +1 outer end

        def pinch(v, u_of=u_of, hw=hw, out=out):
            w = ((1.0 - u_of(v)) * 0.5) ** 1.5
            return (v.x - out * 0.34 * hw * w, v.y - 0.10 * eye_r * w, v.z - 0.22 * eye_r * w)

        def squash(v, u_of=u_of, hw=hw):
            u = u_of(v)
            return (v.x, v.y, v.z + 0.30 * hw * (1.0 - u * u) - 0.06 * hw)

        add(o, "BrowPinch", pinch)
        add(o, f"BrowSquash_{side}", squash, signed=True)

    # Cheeks (mammals, birds): soft rise below each eye, fading before the eye itself
    if species in ("mammal", "bird"):
        for side, (ec, r) in eye_data.items():
            rx, _ry, rz = r
            cp = Vector((ec.x * 1.06, ec.y + 0.15 * rz, ec.z - 1.45 * rz))
            radius = 1.9 * max(rx, rz)

            def lift(v, cp=cp, radius=radius, ec=ec, rz=rz):
                if v.y > ec.y + 2.5 * rz:
                    return (v.x, v.y, v.z)
                w = _falloff((v - cp).length, radius)
                w *= max(0.0, min(1.0, (ec.z - 0.55 * rz - v.z) / (0.6 * rz)))
                # never lift skin over the eye: cap the rise at the eye's lower edge
                dz = min(0.38 * rz * w, max(0.0, (ec.z - 0.80 * rz) - v.z))
                return (v.x + (v.x - cp.x) * 0.06 * w, v.y - 0.10 * rz * w, v.z + dz)

            # eye patches / masks stay flat on the face (Odo's cream patches grew into lid tufts)
            for o in [o for o in skin if not re.search(r"patch|mask", o.name, re.I)]:
                add(o, f"CheekLift_{side}", lift)

    # Nose scrunch (mammals): nose rises and widens, the muzzle bridge bunches up behind it
    if species == "mammal":
        noses = [o for o in objects if re.search(r"nose|snout tip|nostril", o.name, re.I) and o.get("weight_chain") == "head"]
        if noses:
            nb = _mesh_bounds(noses)
            nc = nb[6]
            for o in noses:
                add(o, "NoseScrunch", lambda v, nc=nc: (nc.x + (v.x - nc.x) * 1.10, v.y + 0.04 * eye_r, nc.z + (v.z - nc.z) * 0.86 + 0.30 * eye_r))
            for o in skin:
                if o in noses:
                    continue
                add(o, "NoseScrunch", lambda v, nc=nc: (v.x, v.y, v.z + 0.16 * eye_r * _falloff((v - nc).length, 3.2 * eye_r) * (1.0 if v.z > nc.z - 0.2 * eye_r else 0.0)))

    # Beak corners (birds): gape corners squash/stretch up (+) or down (-)
    if species == "bird" and mouth_obj:
        for side, sg in (("L", 1.0), ("R", -1.0)):
            cpt = Vector((mc.x + sg * mw, mc.y, mc.z))

            def corner(v, cpt=cpt, sg=sg):
                w = _falloff((v - cpt).length, 1.1 * mw)
                w *= 1.0 if (v.x - mc.x) * sg > 0 else 0.0
                return (v.x + sg * 0.10 * mw * w, v.y, v.z + 0.45 * mw * w)

            for o in skin:  # not the gape itself: its corners crossed into an X under the beak
                add(o, f"BeakCorner_{side}", corner, signed=True)

    # Throat puff (amphibians / reptiles): the throat under the mouth balloons forward and down
    if species == "amphibian" and mouth_obj:
        tc = Vector((mc.x, mc.y + 0.30 * head_h, mc.z - 0.28 * head_h))
        rad = Vector((0.42 * head_w, 0.42 * head_h, 0.26 * head_h))
        puff = 0.10 * head_h
        throat_objs = [o for o in objects if not is_eye(o) and (o.get("face_role", "") or o.name.split(".")[0]) not in inner_names
                       and o.get("weight_chain") in ("head", "torso")]

        def swell(v):
            d = Vector(((v.x - tc.x) / rad.x, (v.y - tc.y) / rad.y, (v.z - tc.z) / rad.z))
            if v.z > mc.z - 0.02 * head_h or v.y > tc.y + 0.2 * rad.y:
                return (v.x, v.y, v.z)
            w = _falloff(d.length, 1.0)
            n = Vector((v.x - tc.x, v.y - tc.y - 0.6 * rad.y, (v.z - tc.z) * 0.6))
            n = n.normalized() if n.length > 1e-6 else Vector((0, -1, 0))
            return tuple(v + n * puff * w)

        for o in throat_objs:
            add(o, "ThroatPuff", swell)

    # Chin tuck (all): head mass under the mouth squashes back and up toward the neck
    if mouth_obj:
        chin_c = Vector((mc.x, mc.y + 0.25 * head_h, mc.z - 0.20 * head_h))

        def tuck(v):
            if v.z > mc.z:
                return (v.x, v.y, v.z)
            w = _falloff((v - chin_c).length, 0.45 * head_h)
            return (v.x, v.y + 0.05 * head_h * w, v.z + 0.03 * head_h * w)

        for o in skin:
            add(o, "ChinTuck", tuck)
