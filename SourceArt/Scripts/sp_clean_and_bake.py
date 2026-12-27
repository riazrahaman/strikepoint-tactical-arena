"""Strikepoint: turns a sculpt or a Sculta model into a game mesh with baked textures.

  1. Reads the high-poly source: IMPORT_FILE, or the selected meshes if that is empty
  2. Builds a low-poly copy at TARGET_TRIANGLES
  3. Unwraps it and bakes normal, ambient occlusion, colour and roughness
  4. Puts it in a collection called NAME, ready for sp_export.py

Textures go to Export/ beside the .blend. The source is kept, hidden, in NAME_high.
"""
import math
import os

import bmesh
import bpy
from mathutils.bvhtree import BVHTree

# ---------------------------------------------------------------- settings
NAME = "SM_M03_CraneCab"
IMPORT_FILE = ""                        # e.g. "//Sculta/crane_cab.glb"; // = beside the .blend
KIND = "HARD"                           # "HARD" keeps edges, "ORGANIC" remeshes first
TARGET_TRIANGLES = 8000
TEXTURE_SIZE = 2048
METALLIC = 0.0                          # 1.0 for bare metal, 0.0 for paint, cloth and skin
VOXEL_SIZE = 0.0                        # ORGANIC only, metres; 0 picks 1/200 of the size
SHARP_ANGLE = 35                        # degrees; steeper edges stay hard
BAKE_DISTANCE = 0.0                     # metres; 0 picks 1/50 of the size


def evaluated_mesh(obj):
    graph = bpy.context.evaluated_depsgraph_get()
    return bpy.data.meshes.new_from_object(obj.evaluated_get(graph), preserve_all_data_layers=True, depsgraph=graph)


def replace_mesh(obj, mesh):
    old = obj.data
    obj.modifiers.clear()
    obj.data = mesh
    if old.users == 0:
        bpy.data.meshes.remove(old)


def triangles(mesh):
    return sum(len(p.vertices) - 2 for p in mesh.polygons)


def select_only(*objects):
    for obj in bpy.context.view_layer.objects:
        obj.select_set(obj in objects)
    bpy.context.view_layer.objects.active = objects[-1]


def gather_source():
    if IMPORT_FILE:
        path = bpy.path.abspath(IMPORT_FILE)
        before = set(bpy.data.objects)
        extension = os.path.splitext(path)[1].lower()
        if extension in {".glb", ".gltf"}:
            bpy.ops.import_scene.gltf(filepath=path)
        elif extension == ".obj":
            bpy.ops.wm.obj_import(filepath=path)
        else:
            raise RuntimeError("Use a .glb, .gltf or .obj file.")
        found = [o for o in bpy.data.objects if o not in before]
    else:
        found = list(bpy.context.selected_objects)
    meshes = [o for o in found if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("Select the high-poly meshes, or set IMPORT_FILE.")
    return meshes


def make_collection(name):
    old = bpy.data.collections.get(name)
    if old and old.objects:
        raise RuntimeError(f"{name} already has objects in it. Rename or delete that collection first.")
    collection = old or bpy.data.collections.new(name)
    if collection.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(collection)
    return collection


def build_low(sources, collection):
    """One joined copy in world space, cleaned and reduced."""
    combined = bmesh.new()
    for source in sources:
        mesh = evaluated_mesh(source)
        mesh.transform(source.matrix_world)
        if source.matrix_world.determinant() < 0:
            mesh.flip_normals()
        combined.from_mesh(mesh)
        bpy.data.meshes.remove(mesh)

    bmesh.ops.remove_doubles(combined, verts=combined.verts, dist=0.0001)
    bmesh.ops.dissolve_degenerate(combined, edges=combined.edges, dist=0.00001)
    bmesh.ops.delete(combined, geom=[v for v in combined.verts if not v.link_faces], context="VERTS")
    bmesh.ops.recalc_face_normals(combined, faces=combined.faces)
    open_edges = sum(1 for e in combined.edges if len(e.link_faces) != 2)
    mesh = bpy.data.meshes.new(NAME)
    combined.to_mesh(mesh)
    combined.free()

    low = bpy.data.objects.new(NAME, mesh)
    collection.objects.link(low)
    size = max(low.dimensions) or 1.0

    if KIND == "ORGANIC":
        remesh = low.modifiers.new("Remesh", "REMESH")
        remesh.mode = "VOXEL"
        remesh.voxel_size = VOXEL_SIZE or size / 200
        bpy.context.view_layer.update()
        replace_mesh(low, evaluated_mesh(low))
    elif KIND == "HARD":
        flat = low.modifiers.new("Flat", "DECIMATE")
        flat.decimate_type = "DISSOLVE"         # merges coplanar faces, shape unchanged
        flat.angle_limit = math.radians(1)
        low.modifiers.new("Triangulate", "TRIANGULATE")
        bpy.context.view_layer.update()
        replace_mesh(low, evaluated_mesh(low))
    else:
        raise RuntimeError('KIND must be "HARD" or "ORGANIC".')

    count = triangles(low.data)
    if count > TARGET_TRIANGLES:
        reduce = low.modifiers.new("Reduce", "DECIMATE")
        reduce.ratio = TARGET_TRIANGLES / count
        reduce.use_collapse_triangulate = True
        bpy.context.view_layer.update()
        replace_mesh(low, evaluated_mesh(low))
    low.data.name = NAME
    return low, size, open_edges


def unwrap(low):
    low.data.shade_smooth()
    low.data.set_sharp_from_angle(angle=math.radians(SHARP_ANGLE))
    while low.data.uv_layers:
        low.data.uv_layers.remove(low.data.uv_layers[0])
    low.data.uv_layers.new(name="UVMap")
    select_only(low)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=8 / TEXTURE_SIZE)
    # A hard edge needs a UV split, otherwise the normal map shows a line there.
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.seams_from_islands(mark_seams=True, mark_sharp=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    if KIND == "HARD":
        # Big faces win the shading, so flat panels stay flat next to bevels.
        weighted = low.modifiers.new("Weighted", "WEIGHTED_NORMAL")
        weighted.keep_sharp = True
        bpy.context.view_layer.update()
        replace_mesh(low, evaluated_mesh(low))
        low.data.name = NAME


def pixels_per_cm(low):
    layer = low.data.uv_layers.active.data
    uv_area = 0.0
    for poly in low.data.polygons:
        points = [layer[i].uv for i in poly.loop_indices]
        uv_area += abs(sum(a.x * b.y - b.x * a.y for a, b in zip(points, points[1:] + points[:1]))) / 2
    area_cm = sum(p.area for p in low.data.polygons) * 10000
    return math.sqrt(uv_area * TEXTURE_SIZE ** 2 / area_cm)


def largest_gap(low, sources):
    """How far the low mesh strays from the source, in metres."""
    gap = 0.0
    trees = []
    for source in sources:
        mesh = evaluated_mesh(source)
        mesh.transform(source.matrix_world)
        trees.append(BVHTree.FromPolygons([v.co for v in mesh.vertices], [tuple(p.vertices) for p in mesh.polygons]))
        bpy.data.meshes.remove(mesh)
    for vertex in low.data.vertices:
        gap = max(gap, min(tree.find_nearest(vertex.co)[3] for tree in trees))
    return gap


def bake(low, sources, distance, folder):
    scene = bpy.context.scene
    bpy.ops.preferences.addon_enable(module="cycles")
    old_engine = scene.render.engine
    scene.render.engine = "CYCLES"
    old_samples = scene.cycles.samples

    mat = bpy.data.materials.new(f"M_{NAME.split('_', 1)[1]}")
    if not mat.node_tree:
        mat.use_nodes = True
    low.data.materials.clear()
    low.data.materials.append(mat)
    nodes = mat.node_tree.nodes
    target = nodes.new("ShaderNodeTexImage")
    nodes.active = target

    # Metal bakes as black in a colour pass, so switch it off on the source for a moment.
    metal = []
    for source in sources:
        for slot in source.material_slots:
            for node in (slot.material.node_tree.nodes if slot.material and slot.material.node_tree else ()):
                if node.type == "BSDF_PRINCIPLED" and not node.inputs["Metallic"].is_linked:
                    metal.append((node.inputs["Metallic"], node.inputs["Metallic"].default_value))
                    node.inputs["Metallic"].default_value = 0.0

    def run(kind, samples, color=False, **options):
        image = bpy.data.images.new(f"{NAME}_{kind}", TEXTURE_SIZE, TEXTURE_SIZE, alpha=False)
        image.colorspace_settings.name = "sRGB" if color else "Non-Color"
        target.image = image
        scene.cycles.samples = samples
        select_only(*sources, low)
        bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=distance,
                            max_ray_distance=distance * 2, margin=8, **options)
        return image

    def save(image, suffix):
        path = os.path.join(folder, f"T_{NAME.split('_', 1)[1]}_{suffix}.png")
        image.filepath_raw = path
        image.file_format = "PNG"
        image.save()
        print(f"[Strikepoint] {path}")

    try:
        # Unreal reads normal maps with green pointing down.
        save(run("NORMAL", 16, normal_space="TANGENT", normal_g="NEG_Y"), "N")
        save(run("DIFFUSE", 4, color=True, pass_filter={"COLOR"}), "BC")
        occlusion = run("AO", 64)
        roughness = run("ROUGHNESS", 4)

        import numpy
        size = TEXTURE_SIZE * TEXTURE_SIZE * 4
        ao, rough = numpy.empty(size, "f"), numpy.empty(size, "f")
        occlusion.pixels.foreach_get(ao)
        roughness.pixels.foreach_get(rough)
        packed = numpy.ones(size, "f")
        packed[0::4], packed[1::4], packed[2::4] = ao[0::4], rough[0::4], METALLIC
        orm = bpy.data.images.new(f"{NAME}_ORM", TEXTURE_SIZE, TEXTURE_SIZE, alpha=False)
        orm.colorspace_settings.name = "Non-Color"
        orm.pixels.foreach_set(packed)
        save(orm, "ORM")
    finally:
        for socket, value in metal:
            socket.default_value = value
        nodes.remove(target)
        scene.cycles.samples = old_samples
        scene.render.engine = old_engine


def main():
    if not bpy.data.filepath:
        raise RuntimeError("Save the .blend first: textures are written beside it.")
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    folder = os.path.join(os.path.dirname(bpy.data.filepath), "Export")
    os.makedirs(folder, exist_ok=True)

    collection = make_collection(NAME)
    sources = gather_source()
    bpy.context.view_layer.update()
    low, size, open_edges = build_low(sources, collection)
    unwrap(low)
    distance = BAKE_DISTANCE or size / 50
    gap = largest_gap(low, sources)
    bake(low, sources, distance, folder)

    high = make_collection(f"{NAME}_high".removeprefix("SM_").removeprefix("SK_"))
    for source in sources:
        for old in list(source.users_collection):
            old.objects.unlink(source)
        high.objects.link(source)
    high.hide_viewport = high.hide_render = True

    print(f"[Strikepoint] {NAME}: {sum(triangles(s.data) for s in sources)} -> {triangles(low.data)} triangles, "
          f"{pixels_per_cm(low):.1f} pixels per cm, strays up to {gap * 1000:.1f} mm from the source")
    if gap > distance:
        print("[Strikepoint] CHECK: that is more than the bake distance. Raise TARGET_TRIANGLES or BAKE_DISTANCE.")
    if open_edges and KIND == "ORGANIC":
        print(f"[Strikepoint] CHECK: the source has {open_edges} open or shared edges. Voxel remesh can lose thin parts.")


main()
