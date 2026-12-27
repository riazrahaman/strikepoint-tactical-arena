"""Bake the Cargo Ship blockout for the website.

Reads SourceArt/M03/M03.blend, joins the level into one mesh, bakes sun and sky
light into a lightmap, and writes docs/assets/ship.glb and docs/assets/ship-light.webp.

Run from the repository root, with Blender's Python module and Pillow installed:
    python docs/tools/bake_ship.py
"""
import math
import os

import bpy
import numpy as np
from PIL import Image

SIZE = 2048
SAMPLES = 96
RANGE = 2.5  # brightest light value the 8-bit lightmap can hold; ship.js multiplies it back
OUT = os.path.abspath("docs/assets")

bpy.ops.wm.open_mainfile(filepath=os.path.abspath("SourceArt/M03/M03.blend"))
source = [o for o in bpy.data.collections["M03_Layout"].all_objects]
bpy.context.view_layer.update()

scene = bpy.data.scenes.new("Web")
bpy.context.window.scene = scene


def add_mesh(obj, matrix):
    if obj.type != "MESH" or obj.name.startswith("UCX_"):
        return
    copy = bpy.data.objects.new("part", obj.data.copy())
    copy.matrix_world = matrix
    scene.collection.objects.link(copy)


for obj in source:
    if obj.instance_type == "COLLECTION" and obj.instance_collection:
        for child in obj.instance_collection.all_objects:
            add_mesh(child, obj.matrix_world @ child.matrix_world)
    else:
        add_mesh(obj, obj.matrix_world.copy())

parts = list(scene.collection.objects)
for part in parts:
    part.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
ship = bpy.context.view_layer.objects.active
ship.name = "Ship"
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

while ship.data.uv_layers:
    ship.data.uv_layers.remove(ship.data.uv_layers[0])
ship.data.uv_layers.new(name="Light")
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(50), island_margin=0.0015)
bpy.ops.object.mode_set(mode="OBJECT")

xs = [v.co for v in ship.data.vertices]
print("SHIP", len(ship.data.polygons), [(min(c[i] for c in xs), max(c[i] for c in xs)) for i in range(3)])

# Low warm sun off the port bow, under a cold overcast sky. ship.js uses the same direction.
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy = 4.2
sun.data.color = (1.0, 0.72, 0.46)
sun.data.angle = math.radians(2.5)
direction = np.array([0.62, 0.70, 0.36])
from mathutils import Vector  # noqa: E402  (needs bpy loaded first)
sun.rotation_euler = Vector(direction).to_track_quat("Z", "Y").to_euler()
scene.collection.objects.link(sun)

world = bpy.data.worlds.new("Sky")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.42, 0.60, 0.74, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.75

image = bpy.data.images.new("Light", SIZE, SIZE, float_buffer=True)
for slot in ship.material_slots:
    material = slot.material
    material.use_nodes = True
    node = material.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = image
    material.node_tree.nodes.active = node

scene.render.engine = "CYCLES"
scene.cycles.samples = SAMPLES
scene.cycles.max_bounces = 3
scene.render.bake.margin = 6
bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"})

pixels = np.empty(SIZE * SIZE * 4, dtype=np.float32)
image.pixels.foreach_get(pixels)
light = np.clip(pixels.reshape(SIZE, SIZE, 4)[::-1, :, :3] / RANGE, 0, 1)
encoded = np.where(light <= 0.0031308, light * 12.92, 1.055 * light ** (1 / 2.4) - 0.055)
Image.fromarray((encoded * 255 + 0.5).astype(np.uint8)).save(
    os.path.join(OUT, "ship-light.webp"), quality=84, method=6)

for slot in ship.material_slots:
    color = tuple(slot.material.diffuse_color)
    slot.material.node_tree.nodes.clear()
    nodes = slot.material.node_tree.nodes
    shader = nodes.new("ShaderNodeBsdfPrincipled")
    shader.inputs["Base Color"].default_value = color
    output = nodes.new("ShaderNodeOutputMaterial")
    slot.material.node_tree.links.new(shader.outputs[0], output.inputs[0])

bpy.ops.object.select_all(action="DESELECT")
ship.select_set(True)
bpy.ops.export_scene.gltf(
    filepath=os.path.join(OUT, "ship.glb"), use_selection=True, use_active_scene=True,
    export_animations=False, export_yup=True)
