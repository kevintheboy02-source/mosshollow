"""Enhanced 2048x2048 Cycles PBR+Toon material baker for Mosshollow Town characters.

Classifies every character part and garment/prop material into 14 distinct stylized
surface families while strictly preserving each model's approved turnaround Base Color
and Emission properties. Outputs sRGB `albedo.png` (and `emissive.png` when needed),
plus Linear `mr.png` (R=SSS, G=Roughness, B=Metallic), `normal.png`, and `mask.png`
(R=AO, G=Pointiness wear, B=Toon ramp threshold).
"""
from __future__ import annotations

import math
import shutil
from pathlib import Path

import bpy

AMPHIBIAN_SLUGS = {"lottie", "thistle", "vesper", "wick"}
AVIAN_SLUGS = {"ottilie_hush", "rook", "ivy", "kip", "heron", "zinnia"}

SURFACE_CONFIG = {
    "emissive":       dict(rough=0.26, metal=0.00, sss=0.00, bump=0.02, nscale=45.0,  var=0.05, ramp=0.33, emit=True),
    "glass":          dict(rough=0.08, metal=0.00, sss=0.00, bump=0.00, nscale=12.0,  var=0.04, ramp=1.00),
    "metal":          dict(rough=0.30, metal=0.78, sss=0.00, bump=0.04, nscale=60.0,  var=0.08, ramp=1.00),
    "ceramic":        dict(rough=0.22, metal=0.00, sss=0.06, bump=0.01, nscale=35.0,  var=0.04, ramp=0.66),
    "eye_gloss":      dict(rough=0.12, metal=0.00, sss=0.00, bump=0.00, nscale=12.0,  var=0.03, ramp=0.00),
    "oilskin":        dict(rough=0.34, metal=0.00, sss=0.00, bump=0.05, nscale=95.0,  var=0.08, ramp=0.66),
    "leather":        dict(rough=0.54, metal=0.00, sss=0.00, bump=0.12, nscale=88.0,  var=0.12, ramp=0.66),
    "wood":           dict(rough=0.56, metal=0.00, sss=0.00, bump=0.11, nscale=26.0,  var=0.14, ramp=0.66),
    "knit":           dict(rough=0.90, metal=0.00, sss=0.00, bump=0.15, nscale=260.0, var=0.10, ramp=0.33),
    "fabric":         dict(rough=0.86, metal=0.00, sss=0.00, bump=0.12, nscale=220.0, var=0.10, ramp=0.33),
    "paper":          dict(rough=0.80, metal=0.00, sss=0.00, bump=0.06, nscale=150.0, var=0.08, ramp=0.66),
    "beak_claw":      dict(rough=0.42, metal=0.00, sss=0.12, bump=0.03, nscale=90.0,  var=0.06, ramp=0.66),
    "amphibian_skin": dict(rough=0.60, metal=0.00, sss=0.34, bump=0.04, nscale=125.0, var=0.08, ramp=0.00),
    "feather":        dict(rough=0.84, metal=0.00, sss=0.00, bump=0.09, nscale=135.0, var=0.11, ramp=0.00),
    "fur":            dict(rough=0.85, metal=0.00, sss=0.00, bump=0.09, nscale=120.0, var=0.12, ramp=0.00),
}


def classify_surface(obj_name: str, mat, slug: str) -> tuple[str, float]:
    """Classify a surface into one of 14 distinct material classes + optional SSS override."""
    n = obj_name.split(".")[0].lower()
    mn = (mat.name if mat else "").lower()

    emit_str = 0.0
    if mat and mat.use_nodes:
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf and "Emission Strength" in bsdf.inputs:
            emit_str = float(bsdf.inputs["Emission Strength"].default_value or 0.0)

    # 1. Emissives (explicitly emissive materials or actual glowing flame/bulb geometry)
    if emit_str > 0.05 or any(w in n for w in ("glowing glass", "glass highlight", "hot glass", "flame", "lantern spark")):
        return "emissive", 0.0

    # 2. Glass
    if any(w in n for w in ("goggle lens", "lamp lens", "barometer dial", "watch face", "clock face", "lens")):
        return "glass", 0.0

    # 3. Metal
    if "rolling pin" not in n and any(w in n for w in (
        "brass", "gold", "steel", "iron", "buckle", "spectacle", "rivet", "wrench",
        "adze blade", "shovel blade", "spade blade", "bell", "clasp", "chain link", "button",
        "badge enamel", "watch badge", "barometer case", "goggle rim", "goggle bridge", "sequin",
        "stamp mount", "lamp bezel", "lamp guard", "lamp bracket", "tin bucket", "tin ", "pin", "hook", "wire", "tongs", "tong pivot",
        "brooch",
    )) or "watch badge" in n:
        return "metal", 0.0

    # 4. Ceramic / Wax
    if any(w in n for w in ("teacup", "cup rim", "cup band", "cup handle", "cup foot", "saucer", "mug", "mortar", "pot", "jar", "candle body", "candle drip")):
        return "ceramic", 0.22 if "candle" in n else 0.06

    # 5. Glossy Eyes, Glints, Noses, Seals
    if "eye patch" not in n and (
        any(w in n for w in ("eye", "glint", "pupil", "nose", "nostril", "wax seal", "seal"))
        and "eyelid" not in n and "heavy lid" not in n and "eye bulge" not in n and "eye dome" not in n
    ):
        return "eye_gloss", 0.0

    # 6. Waterproof Oilskin
    if any(w in n for w in ("oilskin", "slicker", "rain hat")) or ("boot" in n and slug in ("ivy", "thistle")):
        return "oilskin", 0.0

    # 7. Leather
    if any(w in n for w in ("leather", "belt", "pouch", "satchel", "holster", "goggle strap", "cap band", "saddle")) or (
        "strap" in n and "apron" not in n and "bib" not in n and "overall" not in n
    ):
        return "leather", 0.0

    # 8. Wood & Botanical Stems / Antlers / Baskets
    if "paddle tail" not in n and any(w in n for w in (
        "wood", "rolling pin", "stick", "staff", "cane", "rod ", "rod handle", "handle", "shaft",
        "gavel", "basket", "tray", "acorn", "pencil", "rule", "antler", "twig", "stem",
        "boat", "plank", "paddle", "bark",
    )):
        return "wood", 0.0

    # 9. Knitwear & Stitched Trim
    if "wrench collar" not in n and any(w in n for w in (
        "shawl", "scarf", "knit", "stitch", "fringe", "wrap", "collar", "bow", "tassel", "cuff", "trouser cuff",
    )):
        return "knit", 0.0

    # 10. Woven Fabrics & Garments
    if any(w in n for w in (
        "apron", "cape", "vest", "waistcoat", "overall", "bib", "smock", "sash", "bandana",
        "ribbon", "pocket", "placket", "hem", "sleeve", "cap ", "cap crown", "visor", "tie",
        "rag", "cloth", "skirt", "petal", "waistband", "rosette", "tunic", "straps", "strap",
        "hood", "jacket", "tailcoat", "coat hem", "coat collar",
    )) or (slug in ("heron", "odo") and n.endswith("coat") and "fur" not in n):
        return "fabric", 0.0
    if "lining" in n and "ear" not in n:
        return "fabric", 0.0

    # 11. Paper / Wing Membrane / Parchment
    if any(w in n for w in (
        "paper", "chart", "scroll", "note", "envelope", "letter", "sail", "map", "book",
        "wing spar", "wing vein", "wing cloak", "wing leading", "wing finger", "wing membrane",
    )):
        return "paper", 0.0

    # 12. Beak / Bill / Claw / Talon / Shell / Tooth / Quill
    if any(w in n for w in (
        "beak", "bill", "claw", "talon", "hoof", "nail", "tooth", "teeth", "tongue",
        "shell", "scute", "quill", "mouthpiece",
    )):
        if "tongue" in n:
            return "amphibian_skin", 0.36
        return "beak_claw", 0.12

    # 13. Amphibian Skin
    if slug in AMPHIBIAN_SLUGS:
        return "amphibian_skin", 0.34

    # Soft SSS accent on mammalian inner ears, muzzles, cheeks, eyelids
    # Eyelids get NO extra SSS: they must shade exactly like the face around the eye (Rook lids read lighter with it)
    sss_soft = 0.24 if any(w in n for w in ("ear lining", "muzzle", "cheek", "chin", "snout")) and "eyelid" not in n else 0.0
    # Wait: keep leather/nose handled above; brown/peach muzzles get gentle warm SSS!
    if slug in AVIAN_SLUGS:
        return "feather", sss_soft
    return "fur", sss_soft


def _paint_nodes(material, kind: str, sss_override: float, flat_mask: bool = False):
    """Build Cycles emit evaluation graph for albedo, mr, normal, mask, and emissive."""
    tree = material.node_tree
    nodes, link = tree.nodes, tree.links.new
    bsdf = nodes.get("Principled BSDF")
    base_col = tuple(bsdf.inputs["Base Color"].default_value[:3]) if bsdf else tuple(material.diffuse_color[:3])
    emit_col = tuple(bsdf.inputs["Emission Color"].default_value[:3]) if (bsdf and "Emission Color" in bsdf.inputs) else base_col
    emit_str = float(bsdf.inputs["Emission Strength"].default_value or 0.0) if (bsdf and "Emission Strength" in bsdf.inputs) else 0.0

    cfg = SURFACE_CONFIG[kind]
    geom = nodes.new("ShaderNodeNewGeometry")

    def mnode(op, a, b=0.0):
        n = nodes.new("ShaderNodeMath")
        if op == "CLAMP":
            n.operation = "ADD"
            n.use_clamp = True
            b = 0.0
        else:
            n.operation = op
        for sock, val in zip(n.inputs, (a, b)):
            if isinstance(val, (int, float)):
                sock.default_value = val
            else:
                link(val, sock)
        return n.outputs[0]

    # Axis-scaled object-space coordinates for anisotropic grain/fur/wood/knit patterns
    axis = nodes.new("ShaderNodeVectorMath")
    axis.operation = "MULTIPLY"
    axis.inputs[1].default_value = (
        (2.8, 2.8, 0.45) if kind == "wood" else
        (2.4, 2.4, 0.78) if kind in ("fur", "feather") else
        (1.0, 1.0, 1.0)
    )
    link(geom.outputs["Position"], axis.inputs[0])

    noise = nodes.new("ShaderNodeTexNoise")
    link(axis.outputs[0], noise.inputs["Vector"])
    noise.inputs["Scale"].default_value = cfg["nscale"]
    noise.inputs["Detail"].default_value = 3.2
    nf = noise.outputs["Fac"]

    # Keep exact turnaround color locked: tight symmetric variation centered cleanly at 1.0
    var_amp = cfg["var"]
    variation = mnode("ADD", 1.0 - var_amp * 0.5, mnode("MULTIPLY", nf, var_amp))
    tint = nodes.new("ShaderNodeVectorMath")
    tint.operation = "SCALE"
    tint.inputs[0].default_value = base_col
    link(variation, tint.inputs["Scale"])
    albedo_out = tint.outputs[0]

    # MR channel: R = SSS, G = Roughness (+/- micro noise), B = Metallic
    sss_val = max(cfg["sss"], sss_override)
    mr_comb = nodes.new("ShaderNodeCombineColor")
    mr_comb.inputs[0].default_value = sss_val
    rough_mod = mnode("CLAMP", mnode("ADD", cfg["rough"], mnode("MULTIPLY", mnode("SUBTRACT", nf, 0.5), 0.07)))
    link(rough_mod, mr_comb.inputs[1])
    mr_comb.inputs[2].default_value = cfg["metal"]

    # Normal micro-bump continuous across seams (object-space derivatives)
    bump = cfg["bump"]
    norm_comb = nodes.new("ShaderNodeCombineColor")
    if kind in ("knit", "fabric"):
        pos = nodes.new("ShaderNodeSeparateXYZ")
        link(geom.outputs["Position"], pos.inputs[0])
        freq_x = 340.0 if kind == "knit" else 520.0
        freq_z = 440.0 if kind == "knit" else 520.0
        wale = mnode("SINE", mnode("MULTIPLY", mnode("ADD", pos.outputs["X"], pos.outputs["Y"]), freq_x))
        row_arg = mnode("MULTIPLY", pos.outputs["Z"], freq_z)
        if kind == "knit":
            row_arg = mnode("ADD", row_arg, mnode("MULTIPLY", mnode("ABSOLUTE", wale), 2.2))
        row = mnode("SINE", row_arg)
        link(mnode("ADD", 0.5, mnode("MULTIPLY", wale, bump)), norm_comb.inputs[0])
        link(mnode("ADD", 0.5, mnode("MULTIPLY", row, bump)), norm_comb.inputs[1])
    elif bump > 0.005:
        noise2 = nodes.new("ShaderNodeTexNoise")
        link(axis.outputs[0], noise2.inputs["Vector"])
        noise2.inputs["Scale"].default_value = cfg["nscale"] * 1.18
        noise2.inputs["Detail"].default_value = 2.0
        link(mnode("ADD", 0.5, mnode("MULTIPLY", mnode("SUBTRACT", nf, 0.5), bump * 1.35)), norm_comb.inputs[0])
        link(mnode("ADD", 0.5, mnode("MULTIPLY", mnode("SUBTRACT", noise2.outputs["Fac"], 0.5), bump * 1.35)), norm_comb.inputs[1])
    else:
        norm_comb.inputs[0].default_value = 0.5
        norm_comb.inputs[1].default_value = 0.5
    norm_comb.inputs[2].default_value = 1.0

    # Mask channel: R = AO, G = Pointiness wear, B = Toon ramp threshold
    ao = nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 12
    ao.inputs["Distance"].default_value = 0.095
    wear = mnode("MULTIPLY", mnode("CLAMP", mnode("SUBTRACT", geom.outputs["Pointiness"], 0.55)), 5.5)
    mask_comb = nodes.new("ShaderNodeCombineColor")
    if flat_mask:
        # Eyelid shells: at rest they sit tucked inside the skull, so baked AO/pointiness made closed lids read as
        # dark boxy slabs. Lids get no AO and no edge wear -> they shade exactly like the open face skin.
        mask_comb.inputs[0].default_value = 1.0
        mask_comb.inputs[1].default_value = 0.0
    else:
        link(ao.outputs["AO"], mask_comb.inputs[0])
        link(wear, mask_comb.inputs[1])
    mask_comb.inputs[2].default_value = cfg["ramp"]

    # Emissive output (zero unless material or part actually glows)
    em_vec = nodes.new("ShaderNodeVectorMath")
    em_vec.operation = "SCALE"
    if cfg.get("emit") or emit_str > 0.05:
        em_vec.inputs[0].default_value = emit_col
        em_vec.inputs["Scale"].default_value = max(1.0, emit_str)
    else:
        em_vec.inputs[0].default_value = (0.0, 0.0, 0.0)
        em_vec.inputs["Scale"].default_value = 0.0

    emit = nodes.new("ShaderNodeEmission")
    link(emit.outputs[0], nodes.get("Material Output").inputs["Surface"])
    target = nodes.new("ShaderNodeTexImage")
    return emit.inputs["Color"], target, {
        "albedo": albedo_out,
        "mr": mr_comb.outputs[0],
        "normal": norm_comb.outputs[0],
        "mask": mask_comb.outputs[0],
        "emissive": em_vec.outputs[0],
    }


def _select(objects):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]


def bake_town(slug: str, objects, folder, size: int = 2048):
    """Smart-project uniform-texel UVs and bake 2048x2048 albedo/mr/normal/mask (+emissive) PNGs."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)

    # Clear prior UV layers and pack uniform-texel UVs with safe bake margin
    for o in objects:
        while len(o.data.uv_layers) > 0:
            o.data.uv_layers.remove(o.data.uv_layers[0])
        o.data.uv_layers.new(name="UVMap")

    _select(objects)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(75), island_margin=0.004)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, margin=0.006, margin_method="FRACTION", shape_method="AABB")
    bpy.ops.object.mode_set(mode="OBJECT")

    proxies = []
    networks = {}
    has_emissive = False
    for o in objects:
        dup = o.copy()
        dup.data = o.data.copy()
        if dup.data.shape_keys:
            dup.shape_key_clear()
        bpy.context.collection.objects.link(dup)
        proxies.append(dup)
        o.hide_render = True
        for slot in dup.material_slots:
            m_src = slot.material
            if m_src is None:
                continue
            kind, sss_ovr = classify_surface(o.name, m_src, slug)
            is_lid = (o.get("face_role", "") or o.name).startswith("Eyelid_")
            key = (m_src.name, kind, round(sss_ovr, 2), is_lid)
            if key not in networks:
                mc = m_src.copy()
                if SURFACE_CONFIG[kind].get("emit") or (
                    m_src.use_nodes and m_src.node_tree.nodes.get("Principled BSDF")
                    and float(m_src.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value or 0.0) > 0.05
                ):
                    has_emissive = True
                networks[key] = (mc, _paint_nodes(mc, kind, sss_ovr, flat_mask=is_lid))
            slot.material = networks[key][0]

    _select(proxies)
    bpy.ops.object.join()
    proxy = bpy.context.object

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 8
    scene.render.bake.margin = 5

    channels = ["albedo", "mr", "normal", "mask"] + (["emissive"] if has_emissive else [])
    result = {}
    for ch in channels:
        if shutil.disk_usage(folder).free < 512 * 1024 ** 2:
            raise OSError("Insufficient bake disk space")
        img = bpy.data.images.new(f"{slug}_{ch}", size, size, alpha=False)
        img.colorspace_settings.name = "sRGB" if ch in ("albedo", "emissive") else "Non-Color"
        if ch == "normal":
            img.generated_color = (0.5, 0.5, 1.0, 1.0)
        for m, (emit_in, target, ch_map) in networks.values():
            m.node_tree.links.new(ch_map[ch], emit_in)
            target.image = img
            m.node_tree.nodes.active = target
        bpy.ops.object.bake(type="EMIT", use_clear=(ch != "normal"))
        fp = folder / f"{slug}_{ch}.png"
        img.filepath_raw = str(fp)
        img.file_format = "PNG"
        img.save()
        result[ch] = img

    bpy.data.objects.remove(proxy, do_unlink=True)
    for o in objects:
        o.hide_render = False

    # Rewire every character material cleanly for glTF 2.0 export (albedo + MR + normal + optional emissive)
    for m in {slot.material for o in objects for slot in o.material_slots if slot.material}:
        tree = m.node_tree
        bsdf = tree.nodes.get("Principled BSDF")
        emit_str = float(bsdf.inputs["Emission Strength"].default_value or 0.0) if (bsdf and "Emission Strength" in bsdf.inputs) else 0.0
        for node in list(tree.nodes):
            if node.type not in ("BSDF_PRINCIPLED", "OUTPUT_MATERIAL"):
                tree.nodes.remove(node)

        tex_col = tree.nodes.new("ShaderNodeTexImage")
        tex_col.image = result["albedo"]
        tree.links.new(tex_col.outputs["Color"], bsdf.inputs["Base Color"])

        tex_mr = tree.nodes.new("ShaderNodeTexImage")
        tex_mr.image = result["mr"]
        sep = tree.nodes.new("ShaderNodeSeparateColor")
        sep.mode = "RGB"
        tree.links.new(tex_mr.outputs["Color"], sep.inputs["Color"])
        tree.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        tree.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

        tex_n = tree.nodes.new("ShaderNodeTexImage")
        tex_n.image = result["normal"]
        nmap = tree.nodes.new("ShaderNodeNormalMap")
        tree.links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
        tree.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

        if "emissive" in result and (emit_str > 0.05 or "hot glass" in m.name.lower() or "glass core" in m.name.lower()):
            tex_em = tree.nodes.new("ShaderNodeTexImage")
            tex_em.image = result["emissive"]
            tree.links.new(tex_em.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = 1.0
        else:
            bsdf.inputs["Emission Strength"].default_value = 0.0

    for img in result.values():
        img.use_fake_user = True
    return result
