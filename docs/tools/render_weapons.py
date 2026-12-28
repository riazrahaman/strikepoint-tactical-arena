"""Render the website's weapon pictures from SourceArt/Weapons/Weapons.blend.

Run from the repository root, with Blender's Python module and Pillow installed:
    python docs/tools/render_weapons.py            # or name some: m4a1 dmr mp9 lmg sniper shotgun
"""
import os
import sys
import tempfile

import bpy
from mathutils import Vector
from PIL import Image

bpy.ops.wm.open_mainfile(filepath=os.path.abspath("SourceArt/Weapons/Weapons.blend"))
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 64
scene.cycles.use_denoising = True
scene.render.film_transparent = True
scene.render.resolution_x, scene.render.resolution_y = 1800, 760
scene.view_settings.view_transform = "AgX"
scene.view_settings.exposure = 0.9


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def area(location, size, energy, color, target):
    light = bpy.data.objects.new("Area", bpy.data.lights.new("Area", "AREA"))
    light.data.shape = "RECTANGLE"
    light.data.size, light.data.size_y = size
    light.data.energy = energy
    light.data.color = color
    light.location = location
    scene.collection.objects.link(light)
    aim(light, target)


camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
scene.collection.objects.link(camera)
scene.camera = camera
camera.data.lens = 85

world = bpy.data.worlds.new("Studio")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.35, 0.5, 0.62, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.35



def worn(name, color, roughness, metallic, grit, edge):
    """Gun finishes with a fine surface grain, smudges and rubbed edges."""
    material = bpy.data.materials.get(name)
    tree = material.node_tree
    nodes, link = tree.nodes, tree.links.new
    nodes.clear()
    add = lambda kind, **values: (n := nodes.new("ShaderNode" + kind), [n.inputs[k].__setattr__("default_value", v) for k, v in values.items()])[0]
    shader, out = add("BsdfPrincipled", Metallic=metallic), add("OutputMaterial")
    link(shader.outputs[0], out.inputs[0])
    where = add("TexCoord").outputs["Object"]
    grain, smudge, chips = add("TexNoise", Scale=2600.0, Detail=2.0), add("TexNoise", Scale=26.0, Detail=8.0, Roughness=0.7), add("TexNoise", Scale=190.0, Detail=6.0)
    for noise in (grain, smudge, chips):
        link(where, noise.inputs["Vector"])
    # Edges: where a rounded normal differs from the real one
    bevel, dot = add("Bevel", Radius=0.0011), nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    link(bevel.outputs[0], dot.inputs[0])
    link(add("NewGeometry").outputs["Normal"], dot.inputs[1])
    rub = nodes.new("ShaderNodeMapRange")
    link(dot.outputs["Value"], rub.inputs[0])
    for i, value in ((1, 0.985), (2, 0.86), (3, 0.0), (4, 1.0)):
        rub.inputs[i].default_value = value
    patch = nodes.new("ShaderNodeMapRange")
    link(chips.outputs[0], patch.inputs[0])
    patch.inputs[1].default_value, patch.inputs[2].default_value = 0.42, 0.62
    amount = nodes.new("ShaderNodeMath")
    amount.operation = "MULTIPLY"
    link(rub.outputs[0], amount.inputs[0])
    link(patch.outputs[0], amount.inputs[1])
    mix = nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    link(amount.outputs[0], mix.inputs[0])
    mix.inputs[6].default_value, mix.inputs[7].default_value = (*color, 1), (*edge, 1)
    link(mix.outputs[2], shader.inputs["Base Color"])
    rough = nodes.new("ShaderNodeMapRange")
    link(smudge.outputs[0], rough.inputs[0])
    for i, value in ((1, 0.3), (2, 0.7), (3, roughness - 0.10), (4, roughness + 0.12)):
        rough.inputs[i].default_value = value
    link(rough.outputs[0], shader.inputs["Roughness"])
    bump = add("Bump", Strength=grit, Distance=0.0004)
    link(grain.outputs[0], bump.inputs["Height"])
    link(bevel.outputs[0], bump.inputs["Normal"])
    link(bump.outputs[0], shader.inputs["Normal"])


worn("MI_GunMetal", (0.030, 0.031, 0.033), 0.36, 0.75, 0.10, (0.34, 0.33, 0.31))
worn("MI_GunPolymer", (0.017, 0.018, 0.019), 0.55, 0.0, 0.55, (0.060, 0.060, 0.058))
worn("MI_GunRubber", (0.012, 0.012, 0.012), 0.75, 0.0, 0.40, (0.030, 0.030, 0.030))

worn("MI_GunTan", (0.300, 0.205, 0.115), 0.52, 0.0, 0.30, (0.42, 0.36, 0.28))
worn("MI_GunGreen", (0.062, 0.072, 0.036), 0.55, 0.0, 0.30, (0.20, 0.20, 0.17))

GUNS = {"SK_W01_M4A1": "m4a1", "SK_W02_DMR762": "dmr", "SK_W03_MP9C": "mp9", "SK_W04_LMG249": "lmg",
        "SK_W05_Sniper338": "sniper", "SK_W06_Shotgun": "shotgun"}
if sys.argv[1:]:
    GUNS = {name: slug for name, slug in GUNS.items() if slug in sys.argv[1:]}
meshes = {name: [o for o in bpy.data.collections[name].all_objects if o.type == "MESH"] for name in GUNS}
bpy.context.view_layer.update()

area((0.3, -0.5, 1.3), (1.6, 0.35), 26, (1.0, 0.86, 0.68), (0.15, 0, 0.03))
area((-1.2, -0.9, 0.3), (0.4, 1.0), 9, (0.55, 0.82, 1.0), (0.1, 0, 0.03))
area((0.4, 1.0, 0.7), (1.6, 0.3), 22, (0.6, 0.85, 1.0), (0.15, 0, 0.05))

for name, slug in GUNS.items():
    for obj in scene.objects:           # the file also holds the first-person hands
        if obj.type == "MESH":
            obj.hide_render = obj not in meshes[name]
    corners = [o.matrix_world @ Vector(c) for o in meshes[name] for c in o.bound_box]
    low = Vector(min(c[i] for c in corners) for i in range(3))
    high = Vector(max(c[i] for c in corners) for i in range(3))
    center = (low + high) / 2
    camera.location = center + Vector((0.55, -2.35, 0.42)) * max(1, (high.x - low.x) / 0.89)
    aim(camera, center)
    path = os.path.join(tempfile.gettempdir(), slug + ".png")
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    picture = Image.open(path)
    picture.crop(picture.getbbox()).save(f"docs/assets/{slug}.webp", quality=88, method=6)
