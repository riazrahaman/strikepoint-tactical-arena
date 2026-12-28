"""Render the website's weapon pictures from SourceArt/Weapons/Weapons.blend.

Run from the repository root, with Blender's Python module and Pillow installed:
    python docs/tools/render_weapons.py
"""
import os
import tempfile

import bpy
from mathutils import Vector
from PIL import Image

bpy.ops.wm.open_mainfile(filepath=os.path.abspath("SourceArt/Weapons/Weapons.blend"))
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 96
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

GUNS = {"SK_W01_M4A1": "m4a1", "SK_W06_Shotgun": "shotgun"}
meshes = {name: [o for o in bpy.data.collections[name].all_objects if o.type == "MESH"] for name in GUNS}
bpy.context.view_layer.update()

area((0.3, -0.5, 1.3), (1.6, 0.35), 26, (1.0, 0.86, 0.68), (0.15, 0, 0.03))
area((-1.2, -0.9, 0.3), (0.4, 1.0), 9, (0.55, 0.82, 1.0), (0.1, 0, 0.03))
area((0.4, 1.0, 0.7), (1.6, 0.3), 22, (0.6, 0.85, 1.0), (0.15, 0, 0.05))

for name, slug in GUNS.items():
    for other, objects in meshes.items():
        for obj in objects:
            obj.hide_render = other != name
    corners = [o.matrix_world @ Vector(c) for o in meshes[name] for c in o.bound_box]
    low = Vector(min(c[i] for c in corners) for i in range(3))
    high = Vector(max(c[i] for c in corners) for i in range(3))
    center = (low + high) / 2
    camera.location = center + Vector((0.55, -2.35, 0.42))
    aim(camera, center)
    path = os.path.join(tempfile.gettempdir(), slug + ".png")
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    picture = Image.open(path)
    picture.crop(picture.getbbox()).save(f"docs/assets/{slug}.webp", quality=88, method=6)
