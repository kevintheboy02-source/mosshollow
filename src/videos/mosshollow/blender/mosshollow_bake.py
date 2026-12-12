"""Bake a shared UV atlas for a character or prop (1024), or a world kit (2048).
Input meshes must be in bind space with transforms applied. Outputs are RGB PNGs.
"""
import math
import shutil
from pathlib import Path
import bpy

def surface(name):
    name = name.lower()
    for kind, words in {
        # World kit surfaces (checked first; no character or prop part uses these words).
        "bark": ("bark",),
        "stained": ("plank", "deck", "walkway", "raft", "hull", "jetty", "tread"),
        "stone": ("stone", "pebble", "boulder"),
        "knit": ("shawl", "scarf", "cape", "cloth", "stitch", "fringe", "hood", "collar"),
        "metal": ("oil can", "spout", "carry handle", "brass", "kettle", "teapot"),
        "wood": ("paddle", "root", "plank", "log", "barrel", "timber", "wood", "toggle"),
        "paper": ("letter", "envelope", "paper", "charm", "wing", "lantern shade"),
        "moss": ("moss", "lichen", "stump"),
        "smooth": ("eye", "glint", "nose", "mouth", "spectacle", "seal", "brow")
    }.items():
        if any(w in name for w in words):
            return kind
    return "fur"

def paint(material, kind, ramp_id):
    """Node networks evaluated in object space by Cycles. No painted-in occlusion."""
    tree = material.node_tree
    nodes, link = tree.nodes, tree.links.new
    location = nodes.new("ShaderNodeNewGeometry")
    def math_node(op, a, b=0):
        n = nodes.new("ShaderNodeMath")
        n.operation = op
        for sock, val in zip(n.inputs,(a,b)):
            if isinstance(val,(int,float)): sock.default_value=val
            else: link(val,sock)
        return n.outputs[0]
    axis=nodes.new("ShaderNodeVectorMath")
    axis.operation="MULTIPLY"
    axis.inputs[1].default_value={"wood":(3,2,.22),"fur":(2.7,2.7,.7),
        "paper":(1,1,1),"knit":(1,1,1),"bark":(.5,2.2,2.2),"stained":(3,2,.22)}.get(kind,(1,1,1))
    link(location.outputs["Position"],axis.inputs[0])
    noise=nodes.new("ShaderNodeTexNoise")
    link(axis.outputs[0],noise.inputs["Vector"])
    noise.inputs["Scale"].default_value={"wood":25,"paper":135,"fur":110,"metal":58,"moss":40,
        "bark":14,"stained":22,"stone":9}.get(kind,90)
    noise.inputs["Detail"].default_value=2.8
    n=noise.outputs["Fac"]
    sep=nodes.new("ShaderNodeSeparateXYZ")
    link(location.outputs["Normal"],sep.inputs[0])
    z=sep.outputs["Z"]
    bands=math_node("ADD",math_node("GREATER_THAN",z,-.38),math_node("GREATER_THAN",z,.52))
    variation=math_node("ADD",.87,math_node("ADD",math_node("MULTIPLY",bands,.035),
                              math_node("MULTIPLY",n,{"smooth":.045,"bark":.30,"stone":.24}.get(kind,.18))))
    if kind=="stained":
        # Water-stained boards: darker within ~0.45 m above the pond line (z = -0.15).
        height=nodes.new("ShaderNodeSeparateXYZ")
        link(location.outputs["Position"],height.inputs[0])
        wet=math_node("MINIMUM",1,math_node("MAXIMUM",0,math_node("MULTIPLY",math_node("ADD",height.outputs["Z"],.15),2.2)))
        variation=math_node("MULTIPLY",variation,math_node("ADD",.74,math_node("MULTIPLY",wet,.26)))
    tint=nodes.new("ShaderNodeVectorMath")
    tint.operation="SCALE"
    tint.inputs[0].default_value=material.diffuse_color[:3]
    link(variation,tint.inputs["Scale"])
    base=tint.outputs[0]
    if kind in ("metal","moss","bark","stone"):
        stains=nodes.new("ShaderNodeMixRGB")
        link(math_node("MULTIPLY",math_node("GREATER_THAN",n,{"metal":.74,"bark":.66}.get(kind,.61)),.20 if kind=="metal" else .28),stains.inputs[0])
        link(base,stains.inputs[1])
        stains.inputs[2].default_value={"metal":(.24,.068,.025,1),"bark":(.30,.36,.22,1)}.get(kind,(.17,.25,.085,1))
        base=stains.outputs[0]
    ao=nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples=12
    ao.inputs["Distance"].default_value=.092
    wear=math_node("MULTIPLY",math_node("MAXIMUM",0,math_node("SUBTRACT",location.outputs["Pointiness"],.56)),6)
    rgb=nodes.new("ShaderNodeCombineColor")
    link(ao.outputs["AO"],rgb.inputs[0])
    link(wear,rgb.inputs[1])
    rgb.inputs[2].default_value=ramp_id
    normal=nodes.new("ShaderNodeCombineColor")
    normal.inputs[0].default_value=.5
    normal.inputs[1].default_value=.5
    normal.inputs[2].default_value=1
    if kind=="knit":
        pos=nodes.new("ShaderNodeSeparateXYZ")
        link(location.outputs["Position"],pos.inputs[0])
        # V-shaped wales, continuous across UV seams.
        wale=math_node("SINE",math_node("MULTIPLY",math_node("ADD",pos.outputs["X"],pos.outputs["Y"]),340))
        row=math_node("MULTIPLY",pos.outputs["Z"],440)
        stitch=math_node("SINE",math_node("ADD",row,math_node("MULTIPLY",math_node("ABSOLUTE",wale),2.4)))
        for i,wave in enumerate([wale,stitch]):
            link(math_node("ADD",.5,math_node("MULTIPLY",wave,.14)),normal.inputs[i])
    emit=nodes.new("ShaderNodeEmission")
    link(emit.outputs[0],nodes.get("Material Output").inputs["Surface"])
    target=nodes.new("ShaderNodeTexImage")
    return emit.inputs["Color"],target,{"albedo":base,"mask":rgb.outputs[0],"normal":normal.outputs[0]}

def select(objects):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects: o.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]

def bake(name, objects, folder, size=1024):
    if size not in (1024,2048): raise ValueError("Expected 1024 or 2048 atlas")
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    select(objects)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(73),island_margin=.001)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True,margin=.0025,margin_method="FRACTION",shape_method="AABB")
    bpy.ops.object.mode_set(mode="OBJECT")
    proxy_parts=[]
    networks={}
    roles={"fur":0,"smooth":0,"knit":1,"paper":2,"wood":2,"moss":2,"metal":3,"bark":2,"stained":2,"stone":0}
    for o in objects:
        duplicate=o.copy()
        duplicate.data=o.data.copy()
        bpy.context.collection.objects.link(duplicate)
        proxy_parts.append(duplicate)
        o.hide_render=True
        kind=surface(o.name)
        for slot in duplicate.material_slots:
            key=(slot.material.name,kind)
            if key not in networks:
                m=slot.material.copy()
                networks[key]=(m,paint(m,kind,roles[kind]/3))
            slot.material=networks[key][0]
    select(proxy_parts)
    bpy.ops.object.join()
    proxy=bpy.context.object
    scene=bpy.context.scene
    scene.render.engine="CYCLES"
    scene.cycles.samples=4
    scene.render.bake.margin=8
    result={}
    for channel in ("albedo","mask","normal"):
        if shutil.disk_usage(folder).free<512*1024**2: raise OSError("Insufficient bake space")
        image=bpy.data.images.new(name+"_"+channel,size,size,alpha=False)
        image.colorspace_settings.name="sRGB" if channel=="albedo" else "Non-Color"
        if channel=="normal":
            # Neutral tangent-space background so mip levels never pull island edges toward (-1,-1,-1).
            image.generated_color=(.5,.5,1,1)
        for m,(emitter,target,channels) in networks.values():
            m.node_tree.links.new(channels[channel],emitter)
            target.image=image
            m.node_tree.nodes.active=target
        bpy.ops.object.bake(type="EMIT",use_clear=channel!="normal")
        image.filepath_raw=str(folder/(image.name+".png"))
        image.file_format="PNG"
        image.save()
        result[channel]=image
    bpy.data.objects.remove(proxy,do_unlink=True)
    for o in objects:
        o.hide_render=False
    for m in {slot.material for o in objects for slot in o.material_slots}:
        tree=m.node_tree
        shader=tree.nodes.get("Principled BSDF")
        tex=tree.nodes.new("ShaderNodeTexImage")
        tex.image=result["albedo"]
        tree.links.new(tex.outputs["Color"],shader.inputs["Base Color"])
        if shader.inputs["Emission Strength"].default_value:
            tree.links.new(tex.outputs["Color"],shader.inputs["Emission Color"])
        normal=tree.nodes.new("ShaderNodeNormalMap")
        nt=tree.nodes.new("ShaderNodeTexImage")
        nt.image=result["normal"]
        tree.links.new(nt.outputs["Color"],normal.inputs["Color"])
        tree.links.new(normal.outputs[0],shader.inputs["Normal"])
    return result
