"""Strikepoint: renders a city map with materials close to the ones in Unreal, to check it before importing.

  python sp_city_pictures.py <map.blend> <out folder> [view ...]      needs `pip install bpy`
"""
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from sp_city_surfaces import DEFAULTS, SURFACES         # noqa: E402

TEXTURES = os.path.join(HERE, "..", "Textures", "City")
VIEWS = {   # eye, target, lens
    "M01": {"front": ((-92, 0, 50), (0, 0, 2), 34), "back": ((92, 6, 50), (0, 0, 2), 34), "canal": ((-78, -52, 34), (-8, -14, 2), 32), "street": ((-46, -5.5, 1.9), (10, 1, 4.5), 24),
            "ruin": ((-8, 20, 5.4), (4, 27, 4.6), 18), "factory": ((-5.5, -17.5, 2.0), (1, -40, 3.5), 20), "deck": ((14, -30, 8.4), (14, 30, 5), 24), "crater": ((-40, 11, 3.4), (-24, 28, 1), 24)},
    "M02": {"front": ((-92, 0, 50), (0, 0, 2), 34), "back": ((40, 0, 34), (-8, 0, 0), 24), "right": ((0, -52, 40), (2, 0, 2), 24), "left": ((-2, 52, 40), (0, 0, 2), 24), "plaza": ((-19, 8, 1.9), (6, -3, 5), 22),
            "garage": ((13, 8, 2.0), (3, 34, 5), 22), "station": ((30, -17, 2.0), (45, 8, 6), 22), "museum": ((-10, -21, 2.0), (3, -40, 4), 22), "street": ((-50, -20, 1.9), (0, -24, 5), 22)},
}


def picture(nodes, name, color=False):
    node = nodes.new("ShaderNodeTexImage")
    node.image = bpy.data.images.load(os.path.join(TEXTURES, name), check_existing=True)
    if not color:
        node.image.colorspace_settings.name = "Non-Color"
    return node


def surface(mat, name):
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    out, bsdf = nodes.new("ShaderNodeOutputMaterial"), nodes.new("ShaderNodeBsdfPrincipled")
    links.new(bsdf.outputs[0], out.inputs[0])
    uv = nodes.new("ShaderNodeUVMap")
    if name == "Plants":
        leaf = picture(nodes, "T_Plants_D.png", True)
        links.new(uv.outputs[0], leaf.inputs[0])
        dull = nodes.new("ShaderNodeHueSaturation")
        dull.inputs["Saturation"].default_value, dull.inputs["Value"].default_value = 0.8, 0.85
        links.new(leaf.outputs[0], dull.inputs["Color"])
        links.new(dull.outputs[0], bsdf.inputs["Base Color"])
        links.new(leaf.outputs[1], bsdf.inputs["Alpha"])
        bsdf.inputs["Roughness"].default_value = 0.8
        return
    if name in ("Water", "Pool"):
        bsdf.inputs["Base Color"].default_value = (0.012, 0.035, 0.034, 1) if name == "Water" else (0.06, 0.20, 0.23, 1)
        bsdf.inputs["Roughness"].default_value = 0.06
        noise, bump = nodes.new("ShaderNodeTexNoise"), nodes.new("ShaderNodeBump")
        noise.inputs["Scale"].default_value = 1.2
        noise.inputs["Detail"].default_value = 6
        place = nodes.new("ShaderNodeNewGeometry")
        links.new(place.outputs["Position"], noise.inputs["Vector"])
        links.new(noise.outputs[0], bump.inputs["Height"])
        bump.inputs["Strength"].default_value = 0.12
        links.new(bump.outputs[0], bsdf.inputs["Normal"])
        return
    family, tile, a, b, line, changes = SURFACES[name]
    look = DEFAULTS | changes

    def math_node(op, x, y):
        node = nodes.new("ShaderNodeMath")
        node.operation, node.use_clamp = op, True
        for slot, value in enumerate((x, y)):
            if isinstance(value, (int, float)):
                node.inputs[slot].default_value = value
            else:
                links.new(value, node.inputs[slot])
        return node.outputs[0]

    def mix(share, x, y):
        node = nodes.new("ShaderNodeMix")
        node.data_type = "RGBA"
        for slot, value in ((node.inputs[0], share), (node.inputs[6], x), (node.inputs[7], y)):
            if isinstance(value, (int, float)):
                slot.default_value = value
            elif isinstance(value, tuple):
                slot.default_value = (*value, 1)
            else:
                links.new(value, slot)
        return node.outputs[2]
    scale = nodes.new("ShaderNodeVectorMath")
    scale.operation = "SCALE"
    scale.inputs["Scale"].default_value = 1 / tile
    links.new(uv.outputs[0], scale.inputs[0])
    mask, normal = picture(nodes, f"T_{family}_M.png"), picture(nodes, f"T_{family}_N.png")
    links.new(scale.outputs[0], mask.inputs[0])
    links.new(scale.outputs[0], normal.inputs[0])
    split = nodes.new("ShaderNodeSeparateColor")
    links.new(mask.outputs[0], split.inputs[0])
    place, noise = nodes.new("ShaderNodeNewGeometry"), nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.17
    noise.inputs["Detail"].default_value = 5
    links.new(place.outputs["Position"], noise.inputs["Vector"])
    patch = math_node("MULTIPLY", math_node("SUBTRACT", noise.outputs[0], 0.45), 5.0)
    color = mix(split.outputs[1], a, b)
    color = mix(math_node("MULTIPLY", split.outputs[0], look["Lines"]), color, line)
    if look["Rust"]:
        color = mix(math_node("MULTIPLY", math_node("ADD", math_node("MULTIPLY", patch, 0.7), split.outputs[0]), look["Rust"]), color, (0.13, 0.052, 0.022))
    grime = math_node("MULTIPLY", math_node("ADD", math_node("MULTIPLY", split.outputs[2], 0.7), math_node("MULTIPLY", patch, 0.45)), look["Dirt"] * 0.8)
    color = mix(grime, color, tuple(c * 0.28 for c in a))
    if look["Moss"]:
        up = nodes.new("ShaderNodeSeparateXYZ")
        links.new(place.outputs["Normal"], up.inputs[0])
        moss = math_node("MULTIPLY", math_node("MULTIPLY", math_node("MULTIPLY", math_node("SUBTRACT", up.outputs[2], 0.4), 2.5), patch), math_node("ADD", split.outputs[1], 0.25))
        color = mix(math_node("MULTIPLY", moss, look["Moss"]), color, (0.062, 0.082, 0.022))
    links.new(color, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = look["Rough"]
    bsdf.inputs["Metallic"].default_value = look["Metal"]
    if look["Bump"]:
        turn = nodes.new("ShaderNodeNormalMap")
        turn.inputs["Strength"].default_value = look["Bump"]
        links.new(normal.outputs[0], turn.inputs["Color"])
        links.new(turn.outputs[0], bsdf.inputs["Normal"])


def main():
    blend, folder, *wanted = sys.argv[1:]
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(blend))
    code = os.path.basename(blend)[:3]
    scene = bpy.context.scene
    for mat in bpy.data.materials:
        if mat.name.startswith("M_City_"):
            surface(mat, mat.name[7:])
    scene.render.engine = "CYCLES"
    scene.cycles.samples, scene.cycles.use_denoising = 24, True
    scene.cycles.max_bounces, scene.cycles.diffuse_bounces, scene.cycles.transparent_max_bounces = 6, 5, 12
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    world = scene.world = bpy.data.worlds.new("Sky")
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    back = nodes["Background"]
    back.inputs[0].default_value = (0.62, 0.68, 0.74, 1) if code == "M01" else (0.42, 0.62, 0.90, 1)
    back.inputs[1].default_value = 1.15 if code == "M01" else 0.95
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy, sun.data.angle, sun.data.color = (2.6, 0.06, (1.0, 0.93, 0.82)) if code == "M01" else (3.6, 0.01, (1.0, 0.95, 0.87))
    sun.rotation_euler = (math.radians(48), 0, math.radians(-38))
    scene.collection.objects.link(sun)
    camera = scene.camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    camera.data.clip_end = 600
    scene.collection.objects.link(camera)
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.35
    for name in wanted or VIEWS[code]:
        eye, target, lens = VIEWS[code][name]
        camera.location, camera.data.lens = eye, lens
        camera.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
        scene.render.image_settings.file_format = "JPEG"
        scene.render.image_settings.quality = 92
        scene.render.filepath = os.path.join(os.path.abspath(folder), f"{code}_{name}.jpg")
        bpy.ops.render.render(write_still=True)


main()
