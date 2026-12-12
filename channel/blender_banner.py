"""Build mosshollow_banner.blend from the three.js banner scene GLB (exported by render.mjs --glb).
Toon shading (Diffuse -> Shader to RGB -> constant ramp, warm shadow tint), inverted-hull ink, lamp/window lighting,
bloom + golden grade in the compositor. Run:
  blender -b --factory-startup -P blender_banner.py -- scene.glb out.blend [test.png] [scale%]
"""
import bpy, sys, math
from mathutils import Color

argv = sys.argv[sys.argv.index("--") + 1:]
GLB, BLEND = argv[0], argv[1]
TEST = argv[2] if len(argv) > 2 else None
SCALE = int(argv[3]) if len(argv) > 3 else 100

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
scene = bpy.context.scene
scene.name = "MossHollow Banner"

def hexc(h, a=1.0):
    c = Color()
    c.r, c.g, c.b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    c = c.from_srgb_to_scene_linear()
    return (c.r, c.g, c.b, a)

# ------------------------------------------------------------------ camera (same framing as the drawing)
cam = bpy.data.objects["BannerCam"]
scene.camera = cam
cam.data.sensor_fit = "VERTICAL"
cam.data.angle_y = math.radians(24)
cam.data.clip_start, cam.data.clip_end = 0.1, 60
scene.render.resolution_x, scene.render.resolution_y = 2000, 667
scene.render.resolution_percentage = 100

# ------------------------------------------------------------------ toon materials
INK = bpy.data.materials.new("Ink")
INK.use_nodes = True
nt = INK.node_tree
nt.nodes.clear()
e = nt.nodes.new("ShaderNodeEmission")
e.inputs["Color"].default_value = hexc("#1d0f08")
o = nt.nodes.new("ShaderNodeOutputMaterial")
nt.links.new(e.outputs[0], o.inputs[0])
INK.use_backface_culling = True

def src_socket(nt, sock):
    return sock.links[0].from_socket if sock.is_linked else None

def toonify(m):
    nt = m.node_tree
    p = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)
    if p is None:  # unlit glows (bulb, lit windows) stay as imported
        return
    ramp_kind = m.get("ramp", 170)
    out = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial")
    base_s, base_v = src_socket(nt, p.inputs["Base Color"]), tuple(p.inputs["Base Color"].default_value)
    em_s, em_v = src_socket(nt, p.inputs["Emission Color"]), tuple(p.inputs["Emission Color"].default_value)
    em_k = p.inputs["Emission Strength"].default_value
    alpha_s, alpha_v = src_socket(nt, p.inputs["Alpha"]), p.inputs["Alpha"].default_value
    N = nt.nodes.new
    L = nt.links.new
    diff = N("ShaderNodeBsdfDiffuse")
    diff.inputs["Color"].default_value = (1, 1, 1, 1)
    s2r = N("ShaderNodeShaderToRGB")
    L(diff.outputs[0], s2r.inputs[0])
    bw = N("ShaderNodeRGBToBW")
    L(s2r.outputs["Color"], bw.inputs[0])
    ramp = N("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    # fur (0) gets soft bands, fabric/wood crisp
    cr.interpolation = "EASE" if ramp_kind == 0 else "CONSTANT"
    cr.elements[0].position, cr.elements[0].color = 0.0, hexc("#5c3c2c")
    cr.elements[1].position, cr.elements[1].color = 0.25, hexc("#c09a76")
    el = cr.elements.new(0.5)
    el.color = hexc("#fff3df")
    if ramp_kind == 255:
        el2 = cr.elements.new(0.9)
        el2.color = (1.6, 1.5, 1.35, 1)
    L(bw.outputs[0], ramp.inputs[0])
    # coloured light (cool window, amber lamp) bleeds through a little
    tint = N("ShaderNodeMix")
    tint.data_type = "RGBA"
    tint.blend_type = "MULTIPLY"
    tint.inputs["Factor"].default_value = 0.35
    L(ramp.outputs["Color"], tint.inputs["A"])
    L(s2r.outputs["Color"], tint.inputs["B"])
    lit = N("ShaderNodeMix")
    lit.data_type = "RGBA"
    lit.blend_type = "MULTIPLY"
    lit.inputs["Factor"].default_value = 1.0
    if base_s:
        L(base_s, lit.inputs["A"])
    else:
        lit.inputs["A"].default_value = base_v
    L(tint.outputs["Result"], lit.inputs["B"])
    emis = N("ShaderNodeEmission")
    L(lit.outputs["Result"], emis.inputs["Color"])
    shader = emis.outputs[0]
    if em_k > 0 and (em_s or max(em_v[:3]) > 0):
        glow = N("ShaderNodeEmission")
        if em_s:
            L(em_s, glow.inputs["Color"])
        else:
            glow.inputs["Color"].default_value = em_v
        glow.inputs["Strength"].default_value = em_k
        add = N("ShaderNodeAddShader")
        L(shader, add.inputs[0])
        L(glow.outputs[0], add.inputs[1])
        shader = add.outputs[0]
    if alpha_s or alpha_v < 0.999:
        tr = N("ShaderNodeBsdfTransparent")
        mix = N("ShaderNodeMixShader")
        if alpha_s:
            L(alpha_s, mix.inputs["Fac"])
        else:
            mix.inputs["Fac"].default_value = alpha_v
        L(tr.outputs[0], mix.inputs[1])
        L(shader, mix.inputs[2])
        shader = mix.outputs[0]
    L(shader, out.inputs["Surface"])
    nt.nodes.remove(p)
    # tidy layout
    for i, n in enumerate([diff, s2r, bw, ramp, tint, lit, emis]):
        n.location = (-1400 + i * 200, -500)

for m in list(bpy.data.materials):
    if m.node_tree and m is not INK:
        toonify(m)

# ------------------------------------------------------------------ ink: inverted hull (Solidify, flipped, black, backface culled)
cam_loc = cam.matrix_world.translation
for ob in bpy.data.objects:
    if ob.type != "MESH" or ob.get("noInk") or max(ob.dimensions) > 9:
        continue
    if not ob.data.materials:
        continue
    d = (ob.matrix_world.translation - cam_loc).length
    sc = max(ob.matrix_world.to_scale()) or 1
    w = 0.0085 * min(1.25, max(0.85, d / 8)) * (1.6 if ob.find_armature() else 1.0)
    ob.data.materials.append(INK)
    mod = ob.modifiers.new("Ink", "SOLIDIFY")
    mod.thickness = -w / sc
    mod.offset = 1
    mod.use_flip_normals = True
    mod.use_rim = False
    mod.material_offset = len(ob.data.materials) - 1
    mod.use_quality_normals = True

# ------------------------------------------------------------------ lights (positions from the GLB; strengths retuned for EEVEE)
def light(name, new_name, color, energy, radius=0.1):
    ob = bpy.data.objects[name]
    ob.name = ob.data.name = new_name
    ob.data.color = hexc(color)[:3]
    ob.data.energy = energy
    if ob.data.type == "POINT":
        ob.data.shadow_soft_size = radius
    else:
        ob.data.angle = math.radians(radius)
    ob.data.use_shadow = True
    return ob

light("Point", "Lamp Key", "#ffd590", 220, 0.15)
light("Point.001", "Jar Lantern", "#ffa850", 18, 0.05)
light("Point.002", "Town Glow", "#8fb0ff", 25, 0.3)
light("Sun", "Front Fill", "#ffdca6", 1.6, 8)
light("Sun.001", "Window Rim", "#7f9cff", 0.9, 6)

world = bpy.data.worlds.new("Hollow Ambient")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = hexc("#ffe2b4")
bg.inputs["Strength"].default_value = 0.45

# ------------------------------------------------------------------ render + grade
scene.render.engine = "BLENDER_EEVEE"
ee = scene.eevee
for attr, val in (("taa_render_samples", 64), ("use_shadows", True), ("use_raytracing", False)):
    if hasattr(ee, attr):
        setattr(ee, attr, val)
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.view_settings.exposure = 0.3
scene.render.film_transparent = False
scene.render.image_settings.file_format = "PNG"

def compositor():
    tree = bpy.data.node_groups.new("Banner Grade", "CompositorNodeTree")
    scene.compositing_node_group = tree
    N, L = tree.nodes.new, tree.links.new
    rl = N("CompositorNodeRLayers")
    glare = N("CompositorNodeGlare")
    for attr, val in (("glare_type", "BLOOM"), ("quality", "HIGH")):
        try:
            setattr(glare, attr, val)
        except Exception:
            pass
    for key, val in (("Threshold", 0.9), ("Strength", 0.35), ("Size", 0.6)):
        if key in glare.inputs:
            glare.inputs[key].default_value = val
    bal = N("CompositorNodeColorBalance")
    for key, val in (("Gain", (1.04, 1.0, 0.9, 1)), ("Lift", (1.0, 0.99, 0.96, 1))):
        try:
            bal.inputs[key].default_value = val
        except Exception:
            pass
    outn = tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    go = N("NodeGroupOutput")
    L(rl.outputs["Image"], glare.inputs["Image"])
    L(glare.outputs["Image"], bal.inputs["Image"])
    L(bal.outputs["Image"], go.inputs[0])

try:
    compositor()
except Exception as ex:
    print("BANNER compositor skipped:", ex)

# ------------------------------------------------------------------ tidy + save (textures packed: one self-contained file)
for c in bpy.data.collections:
    c.name = c.name
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
print("BANNER saved", BLEND)
if TEST:
    scene.render.resolution_percentage = SCALE
    scene.render.filepath = TEST
    bpy.ops.render.render(write_still=True)
    print("BANNER rendered", TEST)
