"""Publish a working Blender rig and a self-contained mask-textured glTF skin."""
import json
import struct
from pathlib import Path
import bpy
from mosshollow_bake import bake,select
from mosshollow_rig import prepare,attach

def embed_mask(glb,mask):
    # glTF's occlusion slot samples R. Retain the complete RGB PNG for our toon shader.
    raw=glb.read_bytes()
    jlen=struct.unpack_from("<I",raw,12)[0]
    doc=json.loads(raw[20:20+jlen])
    blob=bytearray(raw[28+jlen:])
    png=mask.read_bytes()
    view=len(doc["bufferViews"])
    doc["bufferViews"].append({"buffer":0,"byteOffset":len(blob),"byteLength":len(png)})
    blob.extend(png)
    blob.extend(b"\0"*(-len(blob)%4))
    doc["buffers"][0]["byteLength"]=len(blob)
    image=len(doc["images"])
    doc["images"].append({"bufferView":view,"mimeType":"image/png","name":mask.stem})
    idx=len(doc["textures"])
    doc["textures"].append({"source":image,"sampler":doc["textures"][0].get("sampler",0)})
    for m in doc["materials"]:
        m["occlusionTexture"]={"index":idx,"texCoord":0}
    j=json.dumps(doc,separators=(",",":")).encode()
    j+=b" "*(-len(j)%4)
    length=28+len(j)+len(blob)
    glb.write_bytes(struct.pack("<4sIIII",b"glTF",2,length,len(j),0x4E4F534A)+j+
                    struct.pack("<II",len(blob),0x004E4942)+blob)

def publish(name,scale,project):
    objects=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    prepare(objects)
    texdir=project/"public/mosshollow/textures"/name
    maps=bake(name,objects,texdir)
    arm=attach(name,objects,scale)
    native=project/"out/mosshollow/cast/rigs"
    native.mkdir(exist_ok=True,parents=True)
    maps["mask"].use_fake_user=True
    for image in maps.values(): image.pack()
    bpy.data.orphans_purge(do_recursive=True)
    bpy.context.preferences.filepaths.save_version=0
    select([arm,*objects])
    bpy.context.view_layer.objects.active=arm
    bpy.ops.wm.save_as_mainfile(filepath=str(native/(name+".blend")),check_existing=False)
    dest=project/"public/mosshollow/chars"/(name+".glb")
    temp=dest.with_name(name+".building.glb")
    bpy.ops.export_scene.gltf(filepath=str(temp),export_format="GLB",use_selection=True,
        export_skins=True,export_morph=True,export_morph_normal=False,export_attributes=True,
        export_animations=False,export_extras=True,export_yup=True,export_rest_position_armature=True)
    embed_mask(temp,texdir/(name+"_mask.png"))
    if temp.stat().st_size>=15_000_000: raise ValueError("GLB exceeds budget: "+name)
    temp.replace(dest)
    print("RIG PUBLISHED",name,dest.stat().st_size,flush=True)

