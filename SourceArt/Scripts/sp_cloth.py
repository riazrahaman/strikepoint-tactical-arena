"""Strikepoint: lets the operators' uniforms hang on them like real cloth. Run before sp_operators.py.

  python SourceArt/Scripts/sp_cloth.py [OP01_Assault ...]      needs `pip install bpy` and the assets named in sp_human.py
The suit is cut a little closer, gets more cloth than it needs, and Blender's cloth solver lets it buckle over the body.
Writes the large folds as points (SourceArt/Operators/Cloth/<name>.npz) and all of them as T_<name>_Uniform_N.png.
About half a minute each. Run several at the same time, one name each.
"""
import os
import sys

import bpy
import numpy as np
from mathutils import Vector, noise
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sp_human as human  # noqa: E402
from sp_operators import CLOTH, SPOT, Fit, Soldier  # noqa: E402
from sp_operator_list import OPERATORS  # noqa: E402

SUIT = ("clothes", "male_casualsuit01")
EXTRA, FRAMES, SIZE = 0.10, 26, 1024                    # share of cloth to spare, steps, pixels


def tailor(points, body, faces):
    """Takes in what stands far off the body above the belt, and keeps the cloth outside the skin."""
    skin = BVHTree.FromPolygons(body.tolist(), faces)
    near = [skin.find_nearest(p) for p in points]
    spot, out = np.array([n[0] for n in near]), np.array([n[1] for n in near])
    far = ((points - spot) * out).sum(1)
    upper = np.clip((points[:, 2] - 1.10) / 0.1, 0, 1) * np.clip((1.49 - points[:, 2]) / 0.03, 0, 1)
    want = np.where(far > 0.012, 0.012 + (far - 0.012) * (1 - 0.55 * upper), far)
    return points + out * (np.maximum(want, 0.005) - far)[:, None]


def held(points):
    """How firmly each point stays: belt, collar, cuffs and boots do, the rest in patches so that folds spread."""
    patch = np.array([noise.noise(Vector(p * 9)) for p in points])
    grip = np.where(patch > 0.18, 0.10, 0.015)
    height = points[:, 2]
    grip[(np.abs(height - 1.045) < 0.02) & (np.abs(points[:, 0]) < 0.22)] = 1
    grip[height > 1.50] = 1
    grip[height < 0.16] = 0.9
    for side in "lr":
        elbow, wrist = SPOT[f"lowerarm_{side}"], SPOT[f"hand_{side}"]
        along = (points - elbow) @ (wrist - elbow) / ((wrist - elbow) @ (wrist - elbow))
        grip[(along > 0.90) & (np.linalg.norm(points - wrist, axis=1) < 0.2)] = 1
    return grip


def thing(name, points, faces):
    data = bpy.data.meshes.new(name)
    data.from_pydata(points.tolist(), [], faces)
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def positions(data):
    out = np.zeros(len(data.vertices) * 3)
    data.vertices.foreach_get("co", out)
    return out.reshape(-1, 3)


def hang(suit, body):
    """Runs the cloth solver on the suit, subdivided once."""
    body.modifiers.new("Collision", "COLLISION")
    body.collision.thickness_outer, body.collision.cloth_friction = 0.003, 20
    bpy.context.view_layer.objects.active = suit
    suit.modifiers.new("Finer", "SUBSURF").levels = 1
    bpy.ops.object.modifier_apply(modifier="Finer")
    grip = held(positions(suit.data)).round(3)
    uses = np.bincount([corner.edge_index for corner in suit.data.loops])
    for edge in suit.data.edges:                        # hems and the buttoned front keep their line
        if uses[edge.index] == 1:
            grip[list(edge.vertices)] = 1
    group = suit.vertex_groups.new(name="Held")
    for value in np.unique(grip):
        group.add(np.nonzero(grip == value)[0].tolist(), float(value), "REPLACE")
    cloth = suit.modifiers.new("Cloth", "CLOTH")
    rules = cloth.settings
    rules.quality, rules.mass = 6, 0.25
    rules.tension_stiffness = rules.compression_stiffness = 25
    rules.tension_damping = rules.compression_damping = 8
    rules.shear_stiffness, rules.bending_stiffness, rules.air_damping = 8, 0.1, 3
    rules.effector_weights.gravity = 0.15
    rules.vertex_group_mass, rules.pin_stiffness, rules.shrink_min = "Held", 2, -EXTRA
    cloth.collision_settings.collision_quality, cloth.collision_settings.distance_min = 2, 0.003
    cloth.point_cache.frame_end = FRAMES
    for frame in range(1, FRAMES + 1):
        bpy.context.scene.frame_set(frame)
    return positions(suit.evaluated_get(bpy.context.evaluated_depsgraph_get()).data)


def bake(name, points, faces, spots, fine):
    """The folds of the fine suit as a normal map on the coarse one. Green points down, as Unreal reads it."""
    coarse = thing("Coarse", points, faces)
    coarse.data.uv_layers.new(name="UVMap").data.foreach_set("uv", spots.ravel())
    for obj in (coarse, fine):
        obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
    fine.modifiers.new("Finer", "SUBSURF").render_levels = 1
    fine.modifiers[-1].levels = 1
    image = bpy.data.images.new("Folds", SIZE, SIZE, alpha=False, is_data=True)
    material = bpy.data.materials.new("Folds")
    material.use_nodes = True
    node = material.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = image
    material.node_tree.nodes.active = node
    coarse.data.materials.append(material)
    scene = bpy.context.scene
    scene.render.engine, scene.cycles.samples = "CYCLES", 4
    bpy.ops.object.select_all(action="DESELECT")
    fine.select_set(True)
    coarse.select_set(True)
    bpy.context.view_layer.objects.active = coarse
    bpy.ops.object.bake(type="NORMAL", use_selected_to_active=True, cage_extrusion=0.006, max_ray_distance=0.014, margin=8, normal_g="NEG_Y")
    image.filepath_raw = os.path.join(HERE, "..", "Textures", "Operators", f"T_{name}_Uniform_N.png")
    image.file_format = "PNG"
    image.save()


def dress(name):
    look = OPERATORS[name]
    person = human.build(look["gender"], look["race"], look["muscle"], look["weight"], look.get("shape"))
    fit = Fit(person)
    bare = fit.points(person.scene(), person.weights)
    skin = [corners for corners, _, group in person.faces if group == "body"]
    points, uvs, faces, weights = person.wear(*SUIT)
    corners = [c for c, _, _ in faces]
    points = tailor(fit.points(points, weights), bare, skin)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    suit, body = thing("Suit", points, corners), thing("Body", bare, skin)
    folds = hang(suit, body)
    large = folds[:len(points)]                         # subdividing keeps the first points in their order
    os.makedirs(CLOTH, exist_ok=True)
    np.savez_compressed(os.path.join(CLOTH, f"{name}.npz"), points=large.astype(np.float32))
    fine = thing("Fine", folds, [list(p.vertices) for p in suit.data.polygons])
    bpy.data.objects.remove(suit)
    bake(name, large, corners, np.array([uvs[i] for _, spots, _ in faces for i in spots]), fine)
    print(f"[Strikepoint] {name}: folds up to {np.linalg.norm(large - points, axis=1).max() * 100:.1f} cm")


if __name__ == "__main__":
    for wanted in sys.argv[1:] or OPERATORS:
        dress(wanted)
