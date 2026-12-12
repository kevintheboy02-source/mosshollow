"""Mosshollow_3D v2 -> v3 edits (client notes 2026-12-07): quilt drape, seated pillow, book + vase decoration,
Willow head pose + warm smile. Run on a COPY of v2:
  blender -b v2.blend -P blender_v3_edits.py -- out_v3.blend [render.png] [percent] [face|book|full] [samples] [stage]
stage: "face" = only Willow pose/expression (fast iteration), "all" = everything (default).
"""
import bpy, sys, math, bmesh
from mathutils import Vector, Matrix, Euler, Color

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[0]
RENDER = argv[1] if len(argv) > 1 else None
PCT = int(argv[2]) if len(argv) > 2 else 50
REGION = argv[3] if len(argv) > 3 else "full"
SAMPLES = int(argv[4]) if len(argv) > 4 else 128
STAGE = argv[5] if len(argv) > 5 else "all"
TEXDIR = OUT.rsplit("\\", 1)[0] if "\\" in OUT else OUT.rsplit("/", 1)[0]

sc = bpy.context.scene
OB = bpy.data.objects
F = 333.5 / math.tan(math.radians(12))

def hexc(h):
    c = Color()
    c.r, c.g, c.b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    c = c.from_srgb_to_scene_linear()
    return (c.r, c.g, c.b, 1.0)

def wbounds(o):
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return (Vector((min(b.x for b in bb), min(b.y for b in bb), min(b.z for b in bb))),
            Vector((max(b.x for b in bb), max(b.y for b in bb), max(b.z for b in bb))))

def principled(m):
    return next(n for n in m.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")

# =================================================================== 5. Willow: head tilt + bend toward the book, eyes down, warm smile
def willow():
    arm = OB["Willow_rig"]
    pb = arm.pose.bones
    def rot(name, x=0.0, y=0.0, z=0.0):
        b = pb[name]
        b.rotation_mode = "XYZ"
        b.rotation_euler = Euler((x, y, z), "XYZ")
    # bone axes (Blender bone local, Y along bone): X = nod, Y = turn, Z = tilt.
    # bend down from the chest/neck/head chain (reading posture), turn + tilt toward the open book (viewer right)
    NOD, TURN, TILT = [float(v) for v in (sys.argv[sys.argv.index("--pose") + 1].split(",") if "--pose" in sys.argv else ("0.3", "0.05", "0.22"))]
    rot("chest", NOD * 0.25, TURN * 0.2, TILT * 0.15)
    rot("neck", NOD * 0.45, TURN * 0.35, TILT * 0.35)
    rot("head", NOD * 0.75, TURN * 0.45, TILT * 0.6)

    def key(obname, k, v):
        o = OB[obname]
        kb = o.data.shape_keys.key_blocks if o.data.shape_keys else None
        if kb and k in kb:
            kb[k].value = v
            kb[k].slider_min = min(kb[k].slider_min, v)
            kb[k].slider_max = max(kb[k].slider_max, v)
    # eyes: open and soft, looking down at the pages (no sideways gaze, lids follow the gaze a little)
    for e, s in (("Eye", "R"), ("Eye001", "L")):
        key(e, "Blink_" + s, 0.12)
        key(e, "GazeX", 0.25)
        key(e, "GazeY", -1.0)
        key(e, "EyeSize", 0.05)
    # brows: relaxed, raised a touch, inner ends lifted (soft and happy, never frowning)
    for b, s in (("Brow", "R"), ("Brow001", "L")):
        key(b, "BrowRaise_" + s, 0.25)
        key(b, "BrowTilt_" + s, {"R": float(sys.argv[sys.argv.index("--browr") + 1]) if "--browr" in sys.argv else -0.35, "L": float(sys.argv[sys.argv.index("--browtilt") + 1]) if "--browtilt" in sys.argv else 0.35}[s])
    # wide gentle closed-mouth smile, corners clearly up, cheeks lifted
    key("Mouth_aperture", "Smile", 1.0)
    key("Mouth_aperture", "Corner_L", 1.4)
    key("Mouth_aperture", "Corner_R", 1.4)
    key("Mouth_aperture", "Width", 0.5)
    key("Mouth_aperture", "JawOpen", 0.0)
    key("Chin", "JawOpen", 0.0)
    key("Whisker_pad", "CheekPuff", 0.7)
    smile_line(arm)
    # every other face mesh carrying the same keys follows
    for o in OB:
        if o.type == "MESH" and o.parent == arm and o.data.shape_keys:
            kb = o.data.shape_keys.key_blocks
            for k, v in (("Smile", 1.15), ("Corner_L", 1.0), ("Corner_R", 1.0), ("CheekPuff", 0.55)):
                if k in kb and o.name not in ("Mouth_aperture", "Whisker_pad"):
                    kb[k].value = v

def smile_line(arm):
    """The drawing's smile: a dark ink line under the nose, wide, corners clearly up, small dip under the nose.
    Built on the posed muzzle (shrinkwrapped) and parented to the head bone."""
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    head = arm.pose.bones["head"]
    hm = arm.matrix_world @ head.matrix
    up = (hm.to_3x3() @ Vector((0, 1, 0))).normalized()
    nose = OB["Velvet_nose"].evaluated_get(deps)
    nv = [nose.matrix_world @ v.co for v in nose.data.vertices]
    ctr = sum(nv, Vector()) / len(nv)
    low = min(nv, key=lambda p: (p - ctr).dot(up))
    cam = sc.camera.matrix_world.translation
    fwd = (cam - ctr)
    fwd -= up * fwd.dot(up)
    fwd.normalize()
    side = up.cross(fwd).normalized()
    W = float(sys.argv[sys.argv.index("--smilew") + 1]) if "--smilew" in sys.argv else 0.19
    D = float(sys.argv[sys.argv.index("--smiled") + 1]) if "--smiled" in sys.argv else 0.065
    c = low - up * D + fwd * 0.05
    shape = [(-1.0, 0.30), (-0.78, 0.06), (-0.45, -0.10), (-0.14, -0.08), (0.0, 0.0), (0.14, -0.08), (0.45, -0.10), (0.78, 0.06), (1.0, 0.30)]
    cu = bpy.data.curves.new("Smile_line", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 0.0105
    cu.bevel_resolution = 3
    cu.use_fill_caps = True
    sp = cu.splines.new("NURBS")
    sp.points.add(len(shape) - 1)
    for p, (sx, sy) in zip(sp.points, shape):
        q = c + side * (sx * W) + up * (sy * W)
        p.co = (q.x, q.y, q.z, 1)
    sp.use_endpoint_u = True
    sp.order_u = 3
    ob = bpy.data.objects.new("Smile_line", cu)
    sc.collection.objects.link(ob)
    # taper: thin at the corners
    tp = bpy.data.curves.new("Smile_taper", "CURVE")
    ts = tp.splines.new("POLY")
    ts.points.add(4)
    for p, (x, y) in zip(ts.points, [(0, 0.25), (0.2, 0.9), (0.5, 1.0), (0.8, 0.9), (1, 0.25)]):
        p.co = (x, y, 0, 1)
    tob = bpy.data.objects.new("Smile_taper", tp)
    sc.collection.objects.link(tob)
    tob.hide_render = tob.hide_viewport = True
    cu.taper_object = tob
    sw = ob.modifiers.new("OnMuzzle", "SHRINKWRAP")
    sw.target = OB["Whisker_pad"]
    sw.wrap_method = "PROJECT"
    sw.use_negative_direction = True
    sw.use_positive_direction = True
    sw.use_project_x = sw.use_project_y = sw.use_project_z = False
    sw.wrap_mode = "OUTSIDE_SURFACE"
    sw.offset = 0.004
    # project along the view direction
    ob.rotation_mode = "QUATERNION"
    m = Matrix((side, up, fwd)).transposed().to_4x4()
    # curve points are already in world space; project along local Z = fwd
    ob.matrix_world = Matrix.Identity(4)
    sw.wrap_method = "NEAREST_SURFACEPOINT"
    mat = bpy.data.materials.new("Smile_ink")
    pr = principled(mat)
    pr.inputs["Base Color"].default_value = hexc("#1a0c07")
    pr.inputs["Roughness"].default_value = 0.6
    cu.materials.append(mat)
    # bake to a mesh, parented to the head bone so it follows any later head edit
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(deps))
    sm = bpy.data.objects.new("Smile_line", me)
    sc.collection.objects.link(sm)
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.objects.remove(tob, do_unlink=True)
    sm.name = "Smile_line"
    sm.parent = arm
    sm.parent_type = "BONE"
    sm.parent_bone = "head"
    sm.matrix_world = Matrix.Identity(4)
    bpy.ops.object.select_all(action="DESELECT")
    print("V3 smile at", tuple(round(v, 3) for v in c))

# =================================================================== 2. pillow: on the seat, leaning into the back + left-arm corner, squashed
def find_seat():
    best = None
    for o in OB:
        if o.type != "MESH":
            continue
        lo, hi = wbounds(o)
        if -1.78 < hi.z < -1.6 and hi.x - lo.x > 2.0 and hi.y - lo.y > 1.0:
            if best is None or hi.x - lo.x > best[0]:
                best = (hi.x - lo.x, o, hi.z)
    return best

def three_to_blender_rot(ex, ey, ez):
    r3 = Euler((ex, ey, ez), "XYZ").to_matrix().to_4x4()
    C = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))  # three (x,y,z) -> blender (x,-z,y)
    return C @ r3 @ C.inverted()

def pillow(seat_top):
    p, pipe = OB["Mesh_271"], OB["Mesh_272"]
    # undo the three.js lean baked into the meshes so the cushion is upright in its own frame
    un = three_to_blender_rot(-0.3, 0.62, 0.2).inverted()
    for o in (p, pipe):
        o.data.transform(un)
        o.data.update()
    # squash where it presses into the seat and backrest
    p.scale = (1.06, 0.94, 0.9)
    # lean: top back into the backrest, top toward the left arm, front turned toward Willow
    p.rotation_mode = "XYZ"
    p.rotation_euler = (math.radians(-24), math.radians(-12), math.radians(-22))
    bpy.context.view_layer.update()
    lo, hi = wbounds(p)
    back_front = wbounds(OB["Mesh_263"])[0].y  # backrest front face
    left_arm_inner = 0.02
    dx = (left_arm_inner + 0.02) - lo.x
    dy = (back_front + 0.04) - hi.y
    dz = (seat_top - 0.04) - lo.z
    p.location += Vector((dx, dy, dz))
    print("V3 pillow", tuple(round(v, 3) for v in p.location), "seat_top", seat_top)

# =================================================================== 1. quilt: cloth-sim drape over the right arm and onto the seat
def quilt(seat):
    front, back = OB["Mesh_316"], OB["Mesh_317"]
    mf, mb = front.data.materials[0], back.data.materials[0]
    W0, H0 = 1.54, 2.02  # original quilt size (keeps the patchwork squares the same size)
    LX, LY = 3.8, 1.6
    nx, ny = 120, 60
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=nx, y_subdivisions=ny, size=1)
    q = bpy.context.active_object
    q.name = "Quilt_draped"
    q.scale = (LX, LY, 1)
    bpy.ops.object.transform_apply(scale=True)
    # UVs: patchwork density as before
    uv = q.data.uv_layers.active.data
    for loop in q.data.loops:
        co = q.data.vertices[loop.vertex_index].co
        uv[loop.index].uv = ((co.y + LY / 2) / W0, (co.x + LX / 2) / H0)
    # start flat just above the arm roll top, spanning seat side -> outside, front edge over the roll cap
    roll_top = -0.173
    q.location = (3.55, 0.36, roll_top + 0.06)
    q.rotation_euler = (0, math.radians(-4), math.radians(3))
    q.data.materials.append(mf)
    q.data.materials.append(mb)
    cl = q.modifiers.new("Cloth", "CLOTH")
    s = cl.settings
    s.quality = 8
    s.mass = 0.6
    s.tension_stiffness = s.compression_stiffness = 12
    s.shear_stiffness = 6
    s.bending_stiffness = 1.2
    s.air_damping = 2.0
    cl.collision_settings.distance_min = 0.012
    cl.collision_settings.use_self_collision = True
    cl.collision_settings.self_distance_min = 0.008
    colliders = ["Mesh_268", "Mesh_269", "Mesh_269_soft", "Mesh_270", "Mesh_263"] + ([seat.name] if seat else [])
    for n in colliders:
        c = OB[n].modifiers.new("Collision", "COLLISION")
        OB[n].collision.thickness_outer = 0.012
        OB[n].collision.cloth_friction = 12
    sc.frame_start = 1
    for f in range(1, 71):
        sc.frame_set(f)
    deps = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(q.evaluated_get(deps))
    q.modifiers.clear()
    old = q.data
    q.data = me
    bpy.data.meshes.remove(old)
    sc.frame_set(1)
    for n in colliders:
        OB[n].modifiers.remove(OB[n].modifiers["Collision"])
    sol = q.modifiers.new("Thickness", "SOLIDIFY")
    sol.thickness = 0.022
    sol.offset = -1
    sol.material_offset = 1
    sol.material_offset_rim = 1
    q.modifiers.new("Soft", "SUBSURF").levels = 1
    bpy.ops.object.shade_smooth()
    # retire the stiff board
    for o in (back, front):
        bpy.data.objects.remove(o, do_unlink=True)
    print("V3 quilt", tuple(round(v, 3) for v in wbounds(q)[0]), tuple(round(v, 3) for v in wbounds(q)[1]))

# =================================================================== 3. book: rounded gold-banded spine, page lines + curve, corner wear
def book():
    hinge = OB["Node_389"].matrix_world.translation.copy()
    grp = OB["Node_394"]
    M = grp.matrix_world.to_3x3().normalized()
    axes = [M.col[i] for i in range(3)]
    up = max(axes, key=lambda a: abs(a.z))
    up = up if up.z > 0 else -up
    cover = OB["Mesh_326"]
    H = max(cover.dimensions)
    cam = sc.camera.matrix_world.translation
    toward = (cam - hinge)
    toward -= up * toward.dot(up)
    toward.normalize()
    # spine: a rounded half-tube facing the viewer, with gold bands
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.055, depth=H * 0.985, end_fill_type="NOTHING")
    sp = bpy.context.active_object
    sp.name = "Book_spine"
    sp.matrix_world = Matrix.Translation(hinge + toward * 0.005) @ up.to_track_quat("Z", "Y").to_matrix().to_4x4()
    sp.scale = (1.0, 0.75, 1.0)
    bpy.ops.object.shade_smooth()
    m = bpy.data.materials.new("Book_spine_gold_bands")
    nt = m.node_tree
    pr = principled(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    # bands at 8%, 12%, 45%, 55%, 88%, 92% of the height (pairs top + bottom, one wide band in the middle)
    bands = [(0.06, 0.09), (0.11, 0.125), (0.47, 0.53), (0.875, 0.89), (0.91, 0.94)]
    acc = None
    for a, b in bands:
        gt = nt.nodes.new("ShaderNodeMath"); gt.operation = "GREATER_THAN"; gt.inputs[1].default_value = a
        lt = nt.nodes.new("ShaderNodeMath"); lt.operation = "LESS_THAN"; lt.inputs[1].default_value = b
        nt.links.new(sep.outputs["Z"], gt.inputs[0]); nt.links.new(sep.outputs["Z"], lt.inputs[0])
        mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"
        nt.links.new(gt.outputs[0], mul.inputs[0]); nt.links.new(lt.outputs[0], mul.inputs[1])
        if acc is None:
            acc = mul
        else:
            mx = nt.nodes.new("ShaderNodeMath"); mx.operation = "MAXIMUM"
            nt.links.new(acc.outputs[0], mx.inputs[0]); nt.links.new(mul.outputs[0], mx.inputs[1]); acc = mx
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
    mix.inputs["A"].default_value = hexc("#1f5f5a")
    mix.inputs["B"].default_value = hexc("#d9b25a")
    nt.links.new(acc.outputs[0], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], pr.inputs["Base Color"])
    met = nt.nodes.new("ShaderNodeMath"); met.operation = "MULTIPLY"; met.inputs[1].default_value = 0.85
    nt.links.new(acc.outputs[0], met.inputs[0]); nt.links.new(met.outputs[0], pr.inputs["Metallic"])
    rg = nt.nodes.new("ShaderNodeMapRange")
    rg.inputs["To Min"].default_value, rg.inputs["To Max"].default_value = 0.55, 0.3
    nt.links.new(acc.outputs[0], rg.inputs["Value"]); nt.links.new(rg.outputs[0], pr.inputs["Roughness"])
    sp.data.materials.append(m)
    sp.parent = grp
    sp.matrix_parent_inverse = grp.matrix_world.inverted()

    # covers: worn, softened corners and edges (faded teal / cardboard showing through)
    for n in ("Mesh_326", "Mesh_329"):
        mat = OB[n].data.materials[0]
        nt = mat.node_tree
        pr = principled(mat)
        base = pr.inputs["Base Color"].links[0].from_socket if pr.inputs["Base Color"].is_linked else None
        if base is None:
            continue
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["UV"], sep.inputs[0])
        def edge(sock):
            inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1
            nt.links.new(sock, inv.inputs[1])
            mn = nt.nodes.new("ShaderNodeMath"); mn.operation = "MINIMUM"
            nt.links.new(sock, mn.inputs[0]); nt.links.new(inv.outputs[0], mn.inputs[1])
            return mn.outputs[0]
        cx = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(edge(sep.outputs["X"]), cx.inputs["X"]); nt.links.new(edge(sep.outputs["Y"]), cx.inputs["Y"])
        ln = nt.nodes.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"
        nt.links.new(cx.outputs[0], ln.inputs[0])
        noise = nt.nodes.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 60; noise.inputs["Detail"].default_value = 6
        add = nt.nodes.new("ShaderNodeMath"); add.operation = "MULTIPLY_ADD"
        nt.links.new(noise.outputs["Fac"], add.inputs[0]); add.inputs[1].default_value = 0.05; add.inputs[2].default_value = -0.025
        dd = nt.nodes.new("ShaderNodeMath"); dd.operation = "ADD"
        nt.links.new(ln.outputs["Value"], dd.inputs[0]); nt.links.new(add.outputs[0], dd.inputs[1])
        rng = nt.nodes.new("ShaderNodeMapRange")
        rng.inputs["From Min"].default_value, rng.inputs["From Max"].default_value = 0.025, 0.075
        rng.inputs["To Min"].default_value, rng.inputs["To Max"].default_value = 0.85, 0.0
        nt.links.new(dd.outputs[0], rng.inputs["Value"])
        mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"
        nt.links.new(base, mx.inputs["A"])
        mx.inputs["B"].default_value = hexc("#8fae9c")
        nt.links.new(rng.outputs[0], mx.inputs["Factor"])
        nt.links.new(mx.outputs["Result"], pr.inputs["Base Color"])
    # page block + page sheets: fine page lines and a gentle curve toward the gutter
    for n in ("Mesh_327", "Mesh_330", "Mesh_328", "Mesh_331"):
        o = OB[n]
        mat = o.data.materials[0]
        nt = mat.node_tree
        pr = principled(mat)
        base = pr.inputs["Base Color"].links[0].from_socket if pr.inputs["Base Color"].is_linked else None
        wave = nt.nodes.new("ShaderNodeTexWave")
        wave.wave_type = "BANDS"
        wave.bands_direction = "Y" if n in ("Mesh_327", "Mesh_330") else "X"
        wave.inputs["Scale"].default_value = 160
        wave.inputs["Distortion"].default_value = 1.5
        wave.inputs["Detail"].default_value = 2
        rng = nt.nodes.new("ShaderNodeMapRange")
        rng.inputs["To Min"].default_value, rng.inputs["To Max"].default_value = 0.0, 0.16
        nt.links.new(wave.outputs["Fac"], rng.inputs["Value"])
        mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"
        if base:
            nt.links.new(base, mx.inputs["A"])
        else:
            mx.inputs["A"].default_value = hexc("#f1e4c6")
        mx.inputs["B"].default_value = hexc("#b79f78")
        nt.links.new(rng.outputs[0], mx.inputs["Factor"])
        nt.links.new(mx.outputs["Result"], pr.inputs["Base Color"])
        if n in ("Mesh_327", "Mesh_330"):
            # pages bow up out of the gutter
            loc_up = o.matrix_world.inverted().to_3x3() @ up
            ax = "Y" if abs(loc_up.y) >= max(abs(loc_up.x), abs(loc_up.z)) else ("X" if abs(loc_up.x) > abs(loc_up.z) else "Z")
            sd = o.modifiers.new("PageCurve", "SIMPLE_DEFORM")
            sd.deform_method = "BEND"
            sd.deform_axis = ax
            sd.angle = math.radians(14 if n == "Mesh_327" else -14)
            o.modifiers.move(len(o.modifiers) - 1, 0)
    print("V3 book spine", tuple(round(v, 3) for v in sp.matrix_world.translation), "H", round(H, 3))

# =================================================================== 4. vase: cream glaze, hand-painted sprigs, neck + base bands
def vase():
    o = OB["Mesh_171"]
    img = bpy.data.images.load(TEXDIR + "/vase_painted.png")
    img.pack()
    m = bpy.data.materials.new("Vase_glazed_painted")
    nt = m.node_tree
    pr = principled(m)
    tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = img
    # check which way the lathe UV runs (v from base to rim or rim to base) and flip if needed
    me = o.data
    uvl = me.uv_layers.active.data
    pairs = [(me.vertices[l.vertex_index].co.z, uvl[l.index].uv.y) for l in list(me.loops)[::7]]
    n = len(pairs); mz = sum(p[0] for p in pairs) / n; mv = sum(p[1] for p in pairs) / n
    cov = sum((z - mz) * (v - mv) for z, v in pairs)
    if cov < 0:
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1, -1, 1)
        mp.inputs["Location"].default_value = (0, 1, 0)
        uvn = nt.nodes.new("ShaderNodeUVMap")
        nt.links.new(uvn.outputs[0], mp.inputs[0]); nt.links.new(mp.outputs[0], tex.inputs[0])
    nt.links.new(tex.outputs["Color"], pr.inputs["Base Color"])
    pr.inputs["Roughness"].default_value = 0.22
    pr.inputs["Coat Weight"].default_value = 0.55
    pr.inputs["Coat Roughness"].default_value = 0.08
    noise = nt.nodes.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 18
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.05
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs[0], pr.inputs["Normal"])
    o.data.materials[0] = m
    print("V3 vase uv-flip", cov < 0)

# =================================================================== run
if STAGE != "none":
    willow()
if STAGE == "all":
    s = find_seat()
    seat_top = s[2] if s else -1.722
    print("V3 seat", s and s[1].name, seat_top)
    pillow(seat_top)
    quilt(s[1] if s else None)
    book()
    vase()

for o in OB:  # keep the file tidy for whoever opens it
    pass
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
print("V3 saved", OUT)

if RENDER:
    r = sc.render
    r.resolution_percentage = PCT
    sc.cycles.samples = SAMPLES
    regions = {"avatar": (1080, 50, 1580, 550), "face": (1110, 20, 1640, 560), "book": (1180, 280, 1660, 660), "full": None,
               "pillow": (880, 250, 1400, 667), "quilt": (1450, 150, 2000, 667), "vase": (520, 380, 860, 640)}
    reg = regions.get(REGION)
    if reg:
        x0, y0, x1, y1 = reg
        r.use_border = True
        r.use_crop_to_border = True
        r.border_min_x, r.border_max_x = x0 / 2000, x1 / 2000
        r.border_min_y, r.border_max_y = 1 - y1 / 667, 1 - y0 / 667
    r.filepath = RENDER
    bpy.ops.render.render(write_still=True)
    print("V3 rendered", RENDER)
