"""Render original Batch 1 concept blockouts and their card palettes."""
import json
import math
from pathlib import Path
import struct
import sys
import zlib

import bpy
from mathutils import Vector


CAST = Path(__file__).resolve().parents[1] / "out/mosshollow_town/cast"


def oval(name, xyz, radii, tilt=0):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, location=xyz)
    obj = bpy.context.object
    obj.name = name
    obj.scale = radii
    obj.rotation_euler.y = math.radians(tilt)
    return obj


def shaft(name, start, end, radius, tip_radius=None):
    a, b = Vector(start), Vector(end)
    bpy.ops.mesh.primitive_cone_add(
        vertices=16, radius1=radius, radius2=radius if tip_radius is None else tip_radius,
        depth=(b - a).length, location=(a + b) / 2,
    )
    obj = bpy.context.object
    obj.name = name
    obj.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
    return obj


def wedge(name, vertices):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], [(0, 2, 1), (0, 3, 2), (0, 1, 3), (1, 2, 3)])
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)


def nana_clover():
    oval("Low rounded body", (0, 0, .40), (.36, .19, .285))
    oval("Head", (0, -.035, .73), (.256, .18, .172), -6)
    oval("Badger muzzle", (-.011, -.221, .685), (.187, .158, .082))
    oval("Apron front", (0, -.13, .37), (.268, .104, .242))
    oval("Bow", (-.31, .10, .414), (.088, .047, .034), 24)
    for side in (-1, 1):
        oval("Rounded ear", (side * .201, -.014, .857), (.049, .040, .052), side * 20)
        oval("Low foot", (side * .134, -.058, .069), (.107, .139, .069))
        oval("Short sleeve", (side * .291, -.055, .465), (.09, .098, .12), side * 29)
    oval("Rolling paw", (.278, -.17, .41), (.078, .078, .075))
    shaft("Rolling pin barrel", (.292, -.19, .353), (.50, -.19, .412), .042)
    shaft("Rolling pin axle", (.253, -.19, .342), (.543, -.19, .424), .019)


def ottilie_hush():
    oval("Upright egg body", (0, .015, .477), (.246, .179, .366))
    oval("Rounded crown", (0, -.035, .784), (.273, .193, .209))
    oval("Broad facial disc", (0, -.175, .778), (.286, .068, .196))
    oval("Hooked beak", (0, -.24, .704), (.039, .073, .055), -8)
    for side in (-1, 1):
        oval("Folded wing", (side * .199, -.006, .452), (.075, .134, .241), side * 14)
        shaft("Short feathered shin", (side * .096, -.025, .196), (side * .102, -.05, .044), .046, .033)
        oval("Low talons", (side * .102, -.052, .042), (.088, .131, .042))
    shaft("Rolled chart", (.286, -.073, .237), (.359, -.073, .69), .043)
    shaft("Scroll end curl", (.36, -.099, .631), (.373, -.099, .706), .044)
    shaft("Wing grip", (.228, -.065, .437), (.310, -.07, .459), .037)


def barnaby():
    oval("Pear abdomen", (0, .011, .368), (.294, .212, .281))
    oval("Shoulders", (0, -.004, .575), (.229, .161, .181))
    oval("High head", (0, -.051, .767), (.226, .176, .185), -5)
    oval("Belt pouch", (-.27, -.045, .391), (.078, .093, .114), -9)
    oval("Paddle tail", (-.09, .367, .169), (.157, .39, .062), 8)
    for side in (-1, 1):
        oval("Round ear nub", (side * .153, -.005, .937), (.055, .041, .056))
        oval("Muzzle lobe", (side * .066, -.207, .704), (.087, .092, .067))
        oval("Foot", (side * .139, -.102, .063), (.114, .152, .063))
        oval("Working arm", (side * .226, -.078, .465), (.092, .09, .16), side * -17)
    oval("Adze paw", (.286, -.169, .398), (.077, .09, .075))
    shaft("Adze handle", (.267, -.166, .327), (.465, -.268, .655), .019)
    shaft("Low offset adze head", (.411, -.271, .672), (.518, -.256, .634), .041, .028)


def rook():
    oval("Narrow forward body", (0, .01, .522), (.178, .148, .266), 8)
    oval("Cinder crown", (.019, -.073, .827), (.143, .147, .147), -11)
    wedge("Long ridged beak", [(-.088, -.132, .82), (.106, -.138, .83),
                             (.014, -.165, .91), (-.04, -.47, .765)])
    for side in (-1, 1):
        oval("Tucked wing", (side * .125, .021, .507), (.066, .155, .18), side * 12)
        shaft("Bare shin", (side * .091, .015, .327), (side * .119, -.025, .046), .022, .016)
        for toe in (-1, 1):
            shaft("Splayed toe", (side * .119, -.021, .029),
                  (side * .119 + toe * .052, -.133, .014), .018, .01)
    for x in (-.062, 0, .062):
        wedge("Tapered feather", [(x - .071, .086, .435), (x + .069, .087, .426),
                                 (x, .195, .482), (x, .426, .25)])
    shaft("Pole shaft", (.28, -.12, .051), (.373, -.12, .929), .019)
    shaft("Wick hook", (.373, -.12, .927), (.449, -.12, .963), .021)
    shaft("Hook tip", (.449, -.12, .963), (.459, -.12, .915), .019, .011)
    shaft("Wing grip", (.146, -.078, .515), (.334, -.12, .55), .032)


def render_blockout(build, card, output):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    build()
    bpy.context.view_layer.update()

    # Use the same camera scale for all four so their heights are comparable.
    meshes = list(bpy.context.scene.objects)
    height = max((obj.matrix_world @ Vector(corner)).z
                 for obj in meshes for corner in obj.bound_box)
    scale = card["heightRelativeToWillow"] / height
    for obj in meshes:
        obj.location *= scale
        obj.scale *= scale

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = 540
    scene.render.resolution_y = 960
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = False
    scene.render.dither_intensity = 0
    scene.world.color = (.90, .85, .76)
    scene.view_settings.view_transform = "Standard"
    scene.display.render_aa = "16"
    shading = scene.display.shading
    shading.background_type = "WORLD"
    shading.light = "FLAT"
    shading.color_type = "SINGLE"
    shading.single_color = (0, 0, 0)
    shading.show_shadows = False
    shading.show_cavity = False
    shading.show_object_outline = False

    bpy.ops.object.camera_add()
    camera = bpy.context.object
    scene.camera = camera
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 1.94
    focus = Vector((.018, 0, .62))
    angle = math.radians({"nana_clover": 30, "barnaby": 35, "rook": 37}.get(card["slug"], 23))
    direction = Vector((math.sin(angle), -math.cos(angle), .12)).normalized()
    camera.location = focus + 4 * direction
    camera.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(output)
    bpy.ops.render.render(write_still=True)


def write_swatch(palette, output):
    colors = [bytes.fromhex(hex_code.removeprefix("#")) for hex_code in palette.values()]
    row = b"\x00" + b"".join(color * 96 for color in colors)

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data)))

    metadata = struct.pack(">IIBBBBB", len(colors) * 96, 72, 8, 2, 0, 0, 0)
    output.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", metadata)
                       + chunk(b"IDAT", zlib.compress(row * 72)) + chunk(b"IEND", b""))


def main():
    builders = {"nana_clover": nana_clover, "ottilie_hush": ottilie_hush,
                "barnaby": barnaby, "rook": rook}
    names = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for name in names or builders:
        build = builders[name]
        folder = CAST / name
        card = json.loads((folder / "card.json").read_text(encoding="utf-8-sig"))
        render_blockout(build, card, folder / card["preview"])
        write_swatch(card["palette"], folder / card["swatch"])


if __name__ == "__main__":
    main()

