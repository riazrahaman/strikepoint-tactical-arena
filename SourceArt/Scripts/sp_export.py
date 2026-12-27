"""Strikepoint: checks and exports every asset in the .blend as Unreal-ready FBX.

One collection = one asset, named SM_... (static) or SK_... (skeletal). Put in it:
  - the mesh parts, with the asset's origin at the world origin
  - UCX_<asset>_00, _01 ...   convex collision (static only)
  - SOCKET_Muzzle ...         empties marking attach points (.001 endings are fine)
  - an armature               characters only

Weapons need no armature. Name the parts W01_Body, W01_Magazine, W01_Bolt and so on:
each part becomes a bone that turns around that part's origin. Body becomes Root.
Sockets on SK_ assets are exported as bones, because Unreal reads SOCKET_ empties
for static meshes only. Attach to them by name in the same way.

Your objects are not changed: the script exports temporary copies. FBX files go to
Export/ beside the .blend. Directions: weapons point to +X, characters face -Y.
"""
import math
import os

import bmesh
import bpy
from mathutils import Matrix

# ---------------------------------------------------------------- settings
ONLY = []                               # e.g. ["SK_W01_M4A1"]; empty = everything
# Share of the full triangle count kept at LOD1, LOD2, LOD3. First matching prefix wins.
# Static meshes get none: Nanite handles them.
LOD_RATIOS = {
    "SK_OP": (0.50, 0.20, 0.067),       # 60k -> 30k, 12k, 4k
    "SK_W": (0.343, 0.143, 0.043),      # 35k in your hands -> 12k, 5k, 1.5k on others
}
TRIANGLE_BUDGET = {"SK_OP": 60000, "SK_W": 35000, "SM_M03_Container": 3000,
                   "SM_M03_DeckCrane": 40000, "SM_M03_Bridge": 80000}
MAX_INFLUENCES = 8

CM = Matrix.Scale(100.0, 4)             # Unreal works in centimetres
TEMP = "__sp_export"


def by_prefix(table, name, default):
    return next((value for prefix, value in table.items() if name.startswith(prefix)), default)


def triangle_count(mesh):
    return sum(len(p.vertices) - 2 for p in mesh.polygons)


def in_cm(matrix):
    """Same place and rotation in centimetres, without scale."""
    return Matrix.LocRotScale(CM @ matrix.translation, matrix.to_quaternion(), None)


# ---------------------------------------------------------------- copies
def bake_copy(source, temp, name):
    """A plain mesh copy: modifiers and transforms applied, centimetres, triangulated."""
    probe = source.copy()
    temp.objects.link(probe)
    for modifier in list(probe.modifiers):
        if modifier.type == "ARMATURE":
            probe.modifiers.remove(modifier)
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(probe.evaluated_get(graph), preserve_all_data_layers=True, depsgraph=graph)
    matrix = CM @ probe.matrix_world
    bpy.data.objects.remove(probe)

    mesh.transform(matrix)
    if matrix.determinant() < 0:        # mirrored objects would come out inside out
        mesh.flip_normals()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bm.to_mesh(mesh)
    bm.free()
    if mesh.uv_layers:
        mesh.uv_layers.active.name = "UVMap"
    obj = bpy.data.objects.new(name, mesh)
    temp.objects.link(obj)
    return obj


def join(objects, name):
    first = objects[0]
    if len(objects) > 1:
        with bpy.context.temp_override(active_object=first, object=first,
                                       selected_objects=objects, selected_editable_objects=objects):
            bpy.ops.object.join()
    first.name = name
    first.data.name = name
    return first


def part_bone(part_name):
    tail = part_name.split(".")[0].rsplit("_", 1)[-1]
    return "Root" if tail == "Body" else tail


def weapon_armature(parts, sockets, worlds, temp):
    """Root, one bone per moving part and one per socket. Bone X points along the weapon."""
    data = bpy.data.armatures.new("Armature")
    rig = bpy.data.objects.new("Armature", data)
    temp.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        def bone(name, matrix, parent):
            item = data.edit_bones.new(name)
            item.head, item.tail = (0, 0, 0), (0, 5, 0)
            item.matrix = matrix
            item.parent = parent
            return item

        root = bone("Root", Matrix.Identity(4), None)
        bones = {"Root": root}
        for part in parts:
            name = part_bone(part.name)
            if name not in bones:
                bones[name] = bone(name, Matrix.Translation(CM @ worlds[part].translation), root)
        for socket in sockets:
            name = socket.name.split(".")[0].removeprefix("SOCKET_")
            if name in bones:
                raise ValueError(f"socket {name} has the same name as a part")
            place = in_cm(worlds[socket])
            holder = bones.get(part_bone(socket.parent.name), root) if socket.parent else root
            bones[name] = bone(name, place, holder)
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def character_armature(source, world, temp):
    rig = source.copy()
    rig.data = source.data.copy()
    rig.animation_data_clear()
    rig.name = "Armature"               # Unreal drops a node with this name, so no extra root bone
    temp.objects.link(rig)
    rig.data.pose_position = "REST"
    rig.data.transform(CM @ world)
    rig.parent = None
    rig.matrix_world = Matrix.Identity(4)
    return rig


# ---------------------------------------------------------------- checks
def problems(name, body, hulls, rig):
    mesh = body.data
    found = []
    if not mesh.uv_layers:
        found.append("no UV map")
    budget = by_prefix(TRIANGLE_BUDGET, name, None)
    if budget and triangle_count(mesh) > budget:
        found.append(f"{triangle_count(mesh)} triangles, budget is {budget}")
    flat = sum(1 for p in mesh.polygons if p.area < 1e-6)
    if flat:
        found.append(f"{flat} faces with no area")
    if mesh.vertices and max(max(abs(c) for c in v.co) for v in mesh.vertices) > 50000:
        found.append("larger than 500 m: check the unit scale")

    for hull in hulls:
        if not is_convex(hull.data):
            found.append(f"{hull.name} is not a closed convex shape")

    if rig:
        bones = {b.name for b in rig.data.bones}
        groups = {g.index for g in body.vertex_groups if g.name in bones}
        counts = [sum(1 for g in v.groups if g.group in groups and g.weight > 0) for v in mesh.vertices]
        if counts and min(counts) == 0:
            found.append(f"{counts.count(0)} vertices follow no bone")
        if counts and max(counts) > MAX_INFLUENCES:
            found.append(f"a vertex follows {max(counts)} bones, limit is {MAX_INFLUENCES}")
    return found


def is_convex(mesh, tolerance=0.1):
    """Closed, and no vertex sits more than a millimetre in front of any face."""
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    closed = bool(bm.faces) and all(len(e.link_faces) == 2 for e in bm.edges)
    flat = all((v.co - f.verts[0].co).dot(f.normal) <= tolerance for f in bm.faces for v in bm.verts)
    bm.free()
    return closed and flat


# ---------------------------------------------------------------- export
def write_fbx(path):
    bpy.ops.export_scene.fbx(
        filepath=path, collection=TEMP, object_types={"MESH", "ARMATURE", "EMPTY"},
        axis_forward="Y", axis_up="Z",          # Blender's own axes, so no rotation is baked in
        global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
        use_mesh_modifiers=False, mesh_smooth_type="FACE", use_tspace=True,
        add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X",
        bake_anim=False, path_mode="STRIP")


def export_asset(collection, folder):
    name = collection.name
    skeletal = name.startswith("SK_")
    objects = sorted(collection.all_objects, key=lambda o: o.name)
    hulls = [o for o in objects if o.type == "MESH" and o.name.startswith("UCX_")]
    parts = [o for o in objects if o.type == "MESH" and not o.name.startswith("UCX_")]
    sockets = [o for o in objects if o.type == "EMPTY" and o.name.startswith("SOCKET_")]
    source_rig = next((o for o in objects if o.type == "ARMATURE"), None)
    if not parts:
        return [f"{name}: SKIPPED, no mesh"], False
    wrong = [h.name for h in hulls if not h.name.startswith(f"UCX_{name}_")]

    temp = bpy.data.collections.new(TEMP)
    bpy.context.scene.collection.children.link(temp)
    renamed = []
    lines = []
    try:
        # Exported names must be exact, so the originals step aside for a moment.
        for obj in [o for o in bpy.data.objects if o.name in {name, "Armature"} or o in hulls or o in sockets]:
            renamed.append((obj, obj.name))
        names = {obj: old for obj, old in renamed}
        original = {part: part.name for part in parts}

        # Collections hidden from the view keep stale matrices, so read them from linked copies.
        copies = {o: o.copy() for o in objects}
        for copy in copies.values():
            temp.objects.link(copy)
        bpy.context.view_layer.update()
        worlds = {source: copy.matrix_world.copy() for source, copy in copies.items()}
        for copy in copies.values():
            bpy.data.objects.remove(copy)

        # The rig is built while parts and sockets still have their real names.
        rig = None
        if skeletal and source_rig:
            rig = character_armature(source_rig, worlds[source_rig], temp)
        elif skeletal:
            rig = weapon_armature(parts, sockets, worlds, temp)

        baked = []
        for index, part in enumerate(parts):
            obj = bake_copy(part, temp, f"{TEMP}_{index}")
            if skeletal and not source_rig:
                obj.vertex_groups.clear()
                group = obj.vertex_groups.new(name=part_bone(original[part]))
                group.add(range(len(obj.data.vertices)), 1.0, "REPLACE")
            baked.append(obj)

        for index, (obj, _) in enumerate(renamed):
            obj.name = f"{TEMP}_src_{index}"
        if rig:
            rig.name = "Armature"
        body = join(baked, name)

        exported_hulls = []
        if not skeletal:
            for hull in hulls:
                copy = bake_copy(hull, temp, names[hull])
                copy.data.materials.clear()
                copy.parent = body
                exported_hulls.append(copy)
            for socket in sockets:
                empty = bpy.data.objects.new(names[socket].split(".")[0], None)
                empty.matrix_world = in_cm(worlds[socket])
                empty.parent = body
                temp.objects.link(empty)
        if rig:
            body.parent = rig
            body.modifiers.new("Armature", "ARMATURE").object = rig

        found = problems(name, body, exported_hulls, rig)
        found += [f"{h} does not match the asset name, Unreal will ignore it" for h in wrong]
        if not skeletal and not hulls:
            found.append("no UCX_ collision")

        write_fbx(os.path.join(folder, f"{name}.fbx"))
        counts = [triangle_count(body.data)]

        # Extra LODs carry the mesh and rig only.
        ratios = by_prefix(LOD_RATIOS, name, ())
        full = body.data
        for level, ratio in enumerate(ratios, start=1):
            for obj in list(temp.objects):
                if obj not in (body, rig):
                    bpy.data.objects.remove(obj)
            body.data = full.copy()
            decimate = body.modifiers.new("LOD", "DECIMATE")
            decimate.ratio = ratio
            decimate.use_collapse_triangulate = True
            if rig:
                rig_modifier = body.modifiers["Armature"]
                rig_modifier.show_viewport = False
            bpy.context.view_layer.update()
            graph = bpy.context.evaluated_depsgraph_get()
            reduced = bpy.data.meshes.new_from_object(body.evaluated_get(graph), preserve_all_data_layers=True, depsgraph=graph)
            body.modifiers.remove(decimate)
            if rig:
                rig_modifier.show_viewport = True
            body.data = reduced
            reduced.name = name
            write_fbx(os.path.join(folder, f"{name}_LOD{level}.fbx"))
            counts.append(triangle_count(reduced))
            body.data = full

        lines.append(f"{name}: {' / '.join(map(str, counts))} triangles, {len(exported_hulls)} collision, "
                     f"{len(sockets)} sockets")
        lines += [f"  CHECK {name}: {text}" for text in found]
        return lines, not found
    finally:
        for obj in list(temp.objects):
            bpy.data.objects.remove(obj)
        bpy.data.collections.remove(temp)
        for obj, old in renamed:
            obj.name = old


def main():
    if not bpy.data.filepath:
        raise RuntimeError("Save the .blend first: FBX files are written beside it.")
    folder = os.path.join(os.path.dirname(bpy.data.filepath), "Export")
    os.makedirs(folder, exist_ok=True)
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    assets = [c for c in bpy.data.collections if c.name.startswith(("SM_", "SK_")) and (not ONLY or c.name in ONLY)]
    units = bpy.context.scene.unit_settings
    old_scale = units.scale_length
    if not math.isclose(old_scale, 1.0, rel_tol=1e-4):
        raise RuntimeError("Set Scene Properties > Units > Unit Scale to 1 and model in metres.")
    clean = 0
    try:
        units.scale_length = 0.01       # copies are in centimetres, so tell the exporter
        for collection in sorted(assets, key=lambda c: c.name):
            lines, ok = export_asset(collection, folder)
            clean += ok
            print("\n".join("[Strikepoint] " + line for line in lines))
    finally:
        units.scale_length = old_scale
    print(f"[Strikepoint] {len(assets)} assets exported to {folder}, {clean} without warnings")


main()
