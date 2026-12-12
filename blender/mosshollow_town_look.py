"""Low-resolution look review. Each build starts with a fresh, unrigged scene."""
import math
import bpy
from mathutils import Vector
import mosshollow_chars as shapes
from mosshollow_town_support import authored_look

def bounds(objects):
    bpy.context.view_layer.update()
    deps=bpy.context.evaluated_depsgraph_get()
    points=[]
    triangles=0
    for original in objects:
        m=original.evaluated_get(deps)
        points.extend(m.matrix_world @ v.co for v in m.data.vertices)
        m.data.calc_loop_triangles()
        triangles+=len(m.data.loop_triangles)
    return ([min(p[i] for p in points) for i in range(3)],
            [max(p[i] for p in points) for i in range(3)],triangles)

def preview(name,folder):
    bpy.ops.wm.read_factory_settings(use_empty=False)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    spec,objects=authored_look(name)
    lo,hi,tris=bounds(objects)
    excluded=spec.get('heightExcludedChains', ())
    figure=[o for o in objects if o.get('weight_chain') not in excluded]
    flo,fhi,_=bounds(figure)
    height=fhi[2]-flo[2]
    head=next(o for o in objects if o.name==spec.get("headObject","Head"))
    body=next(o for o in objects if o.name==spec.get("bodyObject","Baker coat"))
    a,b,_=bounds([head])
    c,d,_=bounds([body])
    scale=spec["willowHeightMetres"]*spec["heightRelativeToWillow"]/height
    print("LOOK MEASURES", tris, "triangles; height", height*scale, "head fraction",
          (b[2]-a[2])/height, "head/body width",(b[0]-a[0])/(d[0]-c[0]),
          "hip fraction",(spec["spine"][0]-lo[2])/height,"foot radius",spec.get("footRadius",.123)*scale,flush=True)
    # Shape exceptions (e.g. a stilt-legged heron or a long-necked goose) declare their
    # own ranges in SPEC; they are printed on the review sheet.
    lo_head,hi_head=spec.get("headFractionRange",(.30,.36))
    assert 10000<=tris<=16000 and lo_head<=(b[2]-a[2])/height<=hi_head
    lo_ratio,hi_ratio=spec.get("headBodyRange",(1.1,1.3))
    lo_hip,hi_hip=spec.get("hipRange",(.17,.22))
    assert lo_ratio<=(b[0]-a[0])/(d[0]-c[0])<=hi_ratio and lo_hip<=(spec["spine"][0]-lo[2])/height<=hi_hip
    assert not any(o.type=="ARMATURE" or o.animation_data for o in bpy.context.scene.objects)
    folder.mkdir(parents=True,exist_ok=True)
    import json
    (folder/"look.json").write_text(json.dumps({"slug":name,"title":spec.get("title",name),
        "subtitle":spec.get("subtitle",""),"silLabel":spec.get("silLabel",name),"triangles":tris,
        "heightMetres":height*scale,"headFraction":(b[2]-a[2])/height,
        "headBodyWidth":(b[0]-a[0])/(d[0]-c[0]),"hipFraction":(spec["spine"][0]-lo[2])/height,
        "footRadius":spec.get("footRadius",.123)*scale},indent=1),encoding="utf-8")
    previous=shapes.CAST
    try:
        shapes.CAST=folder
        shapes.render_cast(name,scale)
    finally:
        shapes.CAST=previous
    scene=bpy.context.scene
    cam=scene.camera
    target=Vector((.04,0,(hi[2]-lo[2])*scale*.5))
    # A turned profile shows the wedge muzzle and short brush simultaneously.
    angle=math.radians(spec.get("silhouetteAngle",60))
    cam.location=target+Vector((math.sin(angle),-math.cos(angle),.12))*7
    cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler()
    scene.render.filepath=str(folder/(name+"_silhouette_source.png"))
    bpy.ops.render.render(write_still=True)
    # Keep Nana, the Cycles settings and the three approval softboxes. Place
    # reference Willow on the same floor and frame both at one orthographic scale.
    before=set(bpy.context.scene.objects)
    shapes.colors=shapes.palette("Willow")
    shapes.willow()
    willow=list(set(bpy.context.scene.objects)-before)
    wlo,whi,_=bounds(willow)
    nlo,nhi,_=bounds(objects)
    flo,fhi,_=bounds(figure)
    assert abs((fhi[2]-flo[2])/(whi[2]-wlo[2])-spec["heightRelativeToWillow"])<.001
    for o in willow:
        o.location.x-=.69
        o.location.z-=wlo[2]
    for o in objects:
        o.location.x+=.66
        o.location.z-=nlo[2]
    scene=bpy.context.scene
    cam=scene.camera
    tallest=max(whi[2]-wlo[2],nhi[2]-nlo[2])
    focus=Vector((-.02,0,max(.92,tallest*.49)))
    cam.location=focus+Vector((0,-7,.70))
    cam.rotation_euler=(focus-cam.location).to_track_quat("-Z","Y").to_euler()
    scene.render.resolution_x=840
    scene.render.resolution_y=600
    cam.data.ortho_scale=max(2.98,tallest*1.12*840/600)
    scene.render.filepath=str(folder/"willow_lineup.png")
    bpy.ops.render.render(write_still=True)
    print("REFERENCE HEIGHT", whi[2]-wlo[2],flush=True)

