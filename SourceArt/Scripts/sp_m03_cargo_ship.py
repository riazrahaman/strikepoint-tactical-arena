"""Strikepoint, Map 03: builds the Cargo Ship in Blender.

Run in an empty, saved .blend, then run sp_export.py:
  python SourceArt/Scripts/sp_blender.py SourceArt/M03/M03.blend sp_m03_cargo_ship.py sp_export.py
Running it again replaces everything it made before. This file decides the layout and
what players bump into. sp_m03_model.py has the shapes that they see.

It makes:
  - one collection per module (SM_M03_...), each with its UCX_ collision
  - a collection M03_Layout with the assembled ship
  - Export/M03_layout.json beside the .blend, read by sp_place_m03_unreal.py

Metres. Bow is +X, deck surface is Z = 0, sea level is Z = -10.
"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sp_m03_model as model  # noqa: E402

# ---------------------------------------------------------------- settings
HALF_WIDTH = 13.0
SEA_LEVEL = -10.0
CONTAINER = (6.06, 2.44, 2.59)          # 20 ft: length, width, height
BLOCK_GAP = 3.2                         # cross lane between container blocks
FIRST_BLOCK_X = -11.4
INNER_Y, OUTER_Y = 3.92, 6.36           # centres of the two container columns per side

# Stack heights per block, stern to bow, as (inner column, outer column).
# Starboard uses the same list backwards, so neither side has the better climb.
PORT_STACKS = [(2, 1), (3, 2), (1, 1), (2, 1), (3, 2), (1, 1)]

# Rail segments left out, counted from the stern. These are the places to fall in.
PORT_RAIL_GAPS = {4, 10, 15, 20}
STARBOARD_RAIL_GAPS = {2, 8, 13, 18}

# x, y, and the yaw the player faces (degrees, 0 = towards the bow)
SPAWNS = [
    (46.0, 6.0, 180), (46.0, -6.0, 180),
    (30.27, 10.5, -90), (30.27, -10.5, 90),
    (11.75, 5.1, -90), (11.75, -5.1, 90),
    (-6.77, 10.5, -90), (-6.77, -10.5, 90),
    (-21.0, 3.0, 0), (-27.0, -3.0, 180),
    (-52.0, 10.5, 0), (-52.0, -10.5, 0),
]

# Only for looking at the ship in Blender. Unreal's materials are made by sp_import_art.py.
COLORS = {
    "Deck": (0.10, 0.11, 0.105), "Hull": (0.014, 0.036, 0.075), "Red": (0.21, 0.03, 0.022), "White": (0.66, 0.665, 0.64),
    "Yellow": (0.60, 0.295, 0.022), "Grey": (0.20, 0.215, 0.22), "Green": (0.032, 0.125, 0.07), "Funnel": (0.016, 0.055, 0.14),
    "Orange": (0.72, 0.115, 0.012), "Mark": (0.70, 0.70, 0.67), "Line": (0.62, 0.34, 0.03), "Wood": (0.28, 0.18, 0.10),
    "Steel": (0.21, 0.21, 0.205), "Black": (0.016, 0.017, 0.018), "Rope": (0.30, 0.24, 0.15), "Cable": (0.05, 0.05, 0.05),
    "Glass": (0.012, 0.022, 0.028), "Sea": (0.004, 0.028, 0.04), "Sky": (0.4, 0.5, 0.6),
    "BoxA": (0.29, 0.04, 0.026), "BoxB": (0.022, 0.085, 0.20), "BoxC": (0.04, 0.175, 0.165), "BoxD": (0.43, 0.135, 0.022),
}
LAYOUT = "M03_Layout"
PREFIX = "SM_M03_"


# ---------------------------------------------------------------- mesh building
def material(name):
    full = f"M_M03_{name}"
    mat = bpy.data.materials.get(full) or bpy.data.materials.new(full)
    color = (*COLORS[name], 1.0)
    mat.diffuse_color = color
    if not mat.node_tree:
        mat.use_nodes = True
    shader = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Roughness"].default_value = 0.8
    return mat


class Module:
    """The simple convex pieces that players and bullets hit. Each one becomes a UCX_ hull."""

    def __init__(self, name):
        self.name = PREFIX + name
        self.pieces = []                # (vertices, faces)

    def prism(self, outline, low, high, axis="Z"):
        """Extrudes a convex outline. axis Z: points are (x, y). axis Y: points are (x, z)."""
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1]))
        points = outline if area > 0 else outline[::-1]
        n = len(points)
        if axis == "Z":
            verts = [(x, y, low) for x, y in points] + [(x, y, high) for x, y in points]
        else:
            verts = [(x, high, z) for x, z in points] + [(x, low, z) for x, z in points]
        faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
        faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        self.pieces.append((verts, faces))

    def box(self, x, y, z):
        """Each argument is a (min, max) pair."""
        self.prism([(x[0], y[0]), (x[1], y[0]), (x[1], y[1]), (x[0], y[1])], z[0], z[1])

    def build(self, look, bevel):
        collection = bpy.data.collections.new(self.name)
        bpy.context.scene.collection.children.link(collection)
        mesh = visible_mesh(self.name, look, bevel)
        collection.objects.link(bpy.data.objects.new(self.name, mesh))

        for index, (piece_verts, piece_faces) in enumerate(self.pieces):
            hull_name = f"UCX_{self.name}_{index:02d}"
            hull = bpy.data.meshes.new(hull_name)
            hull.from_pydata(piece_verts, [], piece_faces)
            obj = bpy.data.objects.new(hull_name, hull)
            obj.display_type = "WIRE"
            obj.hide_render = True
            collection.objects.link(obj)
        return mesh


def visible_mesh(name, look, bevel):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(look.verts, [], look.faces)
    for mat in look.names:
        mesh.materials.append(material(mat))
    mesh.polygons.foreach_set("material_index", look.mats)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=1e-5)
    if bevel:
        edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(50)]
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=1, affect="EDGES", profile=0.5, clamp_overlap=True)
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.set_sharp_from_angle(angle=math.radians(50 if bevel else 35))
    box_uv(mesh)
    return mesh


def box_uv(mesh):
    """One UV tile per metre, projected along each face's main axis."""
    layer = mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        axis = max(range(3), key=lambda i: abs(poly.normal[i]))
        u, v = [i for i in range(3) if i != axis]
        for loop in poly.loop_indices:
            co = mesh.vertices[mesh.loops[loop].vertex_index].co
            layer.data[loop].uv = (co[u], co[v])


def octagon(radius):
    """radius is measured to the flat sides."""
    corner = radius / math.cos(math.pi / 8)
    return [(corner * math.cos(math.pi / 8 + i * math.pi / 4),
             corner * math.sin(math.pi / 8 + i * math.pi / 4)) for i in range(8)]


# ---------------------------------------------------------------- modules
def stairs(module, run, rise, width=1.3, landing=1.4):
    """A smooth ramp along +X under the steps, with a landing at the top."""
    module.prism([(0, 0), (run, 0), (run, rise)], -width / 2, width / 2, axis="Y")
    module.box((run, run + landing), (-width / 2, width / 2), (0, rise))


def bow_outline(count):
    """The pointed end of the deck, port side, from the straight part to the tip."""
    return model.outline(0, count)[24:]


def build_modules():
    length, width, height = CONTAINER
    meshes = {}
    looks = model.modules()

    def add(module):
        meshes[module.name] = module.build(*looks[module.name.removeprefix(PREFIX)])

    m = Module("Hull")
    start = bow_outline(12)[0][0]
    side = bow_outline(12)
    bow = side + [(x, -y) for x, y in side[::-1][1:]]
    m.box((-55, start), (-HALF_WIDTH, HALF_WIDTH), (-0.6, 0))
    m.prism(bow, -0.6, 0)
    m.box((-55, start), (-HALF_WIDTH, HALF_WIDTH), (-13, -0.6))
    m.prism(bow, -13, -0.6)
    edge = [p for p in bow_outline(24) if p[0] > 45]
    for (x0, y0), (x1, y1) in zip(edge, edge[1:]):      # bulwark
        for s in (1, -1):
            size = math.hypot(x1 - x0, y1 - y0)
            nx, ny = (y0 - y1) / size * 0.2, (x1 - x0) / size * 0.2
            m.prism([(x0, s * y0), (x1, s * y1), (x1 - nx, s * (y1 - ny)), (x0 - nx, s * (y0 - ny))], 0, 1.35)
    add(m)

    m = Module("DeckDetails")
    for s in (-1, 1):
        for x in (-51, -47, -31.5, 38.6, 47.6):
            y = s * (11.3 if x < 40 else 8.0)
            m.box((x - 0.67, x + 0.67), (y - 0.25, y + 0.25), (0, 0.79))
        for x in (-13.5, 5.0, 14.2, 32.7):
            m.box((x - 0.34, x + 0.34), (s * 2.3 - 0.34, s * 2.3 + 0.34), (0, 1.1))
    add(m)

    for letter in "ABCDEFGH":
        m = Module(f"Container20_{letter}")
        m.box((-length / 2, length / 2), (-width / 2, width / 2), (0, height))
        add(m)

    m = Module("Crate")
    m.box((-0.5, 0.5), (-0.5, 0.5), (0, 0.85))
    add(m)

    m = Module("StairsLow")
    stairs(m, 3.2, height)
    add(m)

    m = Module("StairsHigh")
    stairs(m, 6.4, height * 2)
    add(m)

    m = Module("Rail4m")
    for x in (-1.96, 0, 1.96):
        m.box((x - 0.04, x + 0.04), (-0.04, 0.04), (0, 1.1))
    m.box((-2, 2), (-0.04, 0.04), (1.02, 1.1))
    m.box((-2, 2), (-0.03, 0.03), (0.52, 0.58))
    add(m)

    m = Module("DeckCrane")
    m.prism(octagon(1.2), 0, 14)
    m.box((-1.6, 2.0), (-1.5, 1.5), (14, 17))
    m.box((2.0, 17.0), (-0.5, 0.5), (14.6, 15.6))
    m.box((16.2, 16.6), (-0.1, 0.1), (11, 14.6))
    add(m)

    top = height * 2                    # balcony and helipad share this level
    m = Module("BridgeBase")            # hollow ground floor, balcony on its roof
    for x in ((-6, -5.7), (5.7, 6)):    # end walls, two doors each
        for y in ((-9, -4.8), (-3.2, 3.2), (4.8, 9)):
            m.box(x, y, (0, top - 0.3))
        for y in ((-4.8, -3.2), (3.2, 4.8)):
            m.box(x, y, (2.4, top - 0.3))
    for y in ((-9, -8.7), (8.7, 9)):    # side walls, one door each
        m.box((-5.7, -0.8), y, (0, top - 0.3))
        m.box((0.8, 5.7), y, (0, top - 0.3))
        m.box((-0.8, 0.8), y, (2.4, top - 0.3))
    m.box((-0.15, 0.15), (-5.5, 5.5), (0, top - 0.3))
    m.box((-6, 6), (-9, 9), (top - 0.3, top))
    add(m)

    m = Module("BridgeTower")
    m.box((-3.5, 3.5), (-6, 6), (0, 9))
    m.box((-1.5, 3.9), (-7, 7), (9, 11.6))
    m.box((-1.5, 3.8), (-11, 11), (9, 10.35))
    m.box((-3.5, -1.5), (-1.8, 1.8), (9, 14.5))
    add(m)

    m = Module("Helipad")
    m.prism(octagon(7), top - 0.3, top)
    m.box((7, 9), (-1.5, 1.5), (top - 0.3, top))    # catwalk to the bridge balcony
    for x in (-4, 4):
        for y in (-4, 4):
            m.box((x - 0.3, x + 0.3), (y - 0.3, y + 0.3), (0, top - 0.3))
    add(m)

    m = Module("Breakwater")            # openings at both ends and in the middle
    for y in ((-9.5, -1.5), (1.5, 9.5)):
        m.box((-0.15, 0.15), y, (0, 2.6))
    add(m)

    m = Module("Winch")
    m.box((-1.0, 1.0), (-1.4, 1.4), (0, 0.3))
    m.box((-0.6, 0.6), (-1.1, 1.1), (0.3, 1.4))
    add(m)

    m = Module("Foremast")
    m.prism(octagon(0.35), 0, 12)
    m.box((-0.15, 0.15), (-1.6, 1.6), (9, 9.2))
    add(m)

    for name in ("Sea", "Sky"):         # touched by nothing, but an asset without a hull gets one from Unreal
        m = Module(name)
        m.box((-1, 1), (-1, 1), (-61, -60))
        add(m)
    return meshes


# ---------------------------------------------------------------- layout
def placements():
    """Yields (module, x, y, z, yaw in degrees)."""
    length, width, height = CONTAINER

    yield "Hull", 0, 0, 0, 0
    yield "DeckDetails", 0, 0, 0, 0

    # Container blocks
    color = count_so_far = 0
    pitch = length + BLOCK_GAP
    for side, stacks in ((1, PORT_STACKS), (-1, PORT_STACKS[::-1])):
        for index, (inner, outer) in enumerate(stacks):
            x = FIRST_BLOCK_X + index * pitch
            for column_y, count in ((INNER_Y, inner), (OUTER_Y, outer)):
                for level in range(count):
                    color = (color * 5 + index + level + 1) % 4
                    count_so_far += 1
                    letter = "ABCDEFGH"[color + 4 * (count_so_far // 2 % 2)]
                    yield f"Container20_{letter}", x, side * column_y, level * height, 180 * (count_so_far % 3 == 0)
            if (inner, outer) == (2, 1):
                # Deck to first level in the side lane, then first to second level on the roof.
                yield "StairsLow", x - 3.0, side * (OUTER_Y + width / 2 + 0.65), 0, 0
                yield "StairsLow", x + 3.0, side * (OUTER_Y - width / 2 + 0.65), height, 180

    # Cranes stand on the centreline, where cross lanes meet
    for index in (1, 3):
        yield "DeckCrane", FIRST_BLOCK_X + (index + 0.5) * pitch, 0, 0, 0

    # Superstructure and stern
    yield "BridgeBase", -24, 0, 0, 0
    yield "BridgeTower", -24, 0, height * 2, 0
    yield "StairsHigh", -28, 9.65, 0, 0
    yield "StairsHigh", -20, -9.65, 0, 180
    yield "Helipad", -39, 0, 0, 0
    yield "StairsHigh", -53.8, 0, 0, 0
    for side in (1, -1):
        yield "Container20_B", -49.5, side * 5.0, 0, 0
        yield "Container20_D", -49.5, side * 5.0, height, 0
        yield "Container20_E", -49.5, side * 7.44, 0, 0

    # Forecastle
    yield "Breakwater", 41, 0, 0, 0
    yield "Winch", 46, 3, 0, 0
    yield "Winch", 46, -3, 0, 0
    yield "Foremast", 50, 0, 0, 0

    # Cover that breaks the long side lanes. The double stack is chest-high plus.
    for x, y in ((-2.1, 10.2), (7.1, 11.2), (25.7, 10.2), (34.9, 11.2), (-36, 9.5), (52, 1.8)):
        for px, py in ((x, y), (x if x > 40 or x < -20 else 23.5 - x, -y)):
            yield "Crate", px, py, 0, 0
            yield "Crate", px + 1.02, py, 0, 0
            yield "Crate", px, py, 0.85, 0

    # Rails
    edge = HALF_WIDTH - 0.1
    for side, gaps in ((1, PORT_RAIL_GAPS), (-1, STARBOARD_RAIL_GAPS)):
        for index in range(23):         # up to x = 37, then a gap, then the bow
            if index not in gaps:
                yield "Rail4m", -53 + index * 4, side * edge, 0, 0
        yield "Rail4m", 43, side * 12.5, 0, side * -7
        for y in (2, 6, 10.9):
            yield "Rail4m", -54.9, side * y, 0, 90


def to_unreal(x, y, z, yaw):
    """Metres, right-handed -> centimetres, left-handed."""
    turned = (-yaw + 180) % 360 - 180
    return {"location": [round(x * 100, 2), round(-y * 100, 2), round(z * 100, 2)],
            "yaw": round(turned, 3)}


def clear_previous():
    old = [c for c in bpy.data.collections if c.name.startswith(PREFIX) or c.name == LAYOUT]
    for collection in old:
        for obj in list(collection.objects):
            data = obj.data
            bpy.data.objects.remove(obj)
            if data and data.users == 0:
                bpy.data.meshes.remove(data)
        bpy.data.collections.remove(collection)


def main():
    if not bpy.data.filepath:
        raise RuntimeError("Save the .blend first: the layout file is written beside it.")
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    clear_previous()
    meshes = build_modules()

    layout = bpy.data.collections.new(LAYOUT)
    scene.collection.children.link(layout)
    actors = []
    for index, (name, x, y, z, yaw) in enumerate(placements()):
        mesh_name = PREFIX + name
        obj = bpy.data.objects.new(f"M03_{index:03d}_{name}", meshes[mesh_name])
        obj.matrix_world = Matrix.Translation(Vector((x, y, z))) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
        layout.objects.link(obj)
        actors.append({"mesh": mesh_name, "label": obj.name, **to_unreal(x, y, z, yaw)})

    # Module sources sit on top of each other at the origin, so keep them out of the view.
    for child in bpy.context.view_layer.layer_collection.children:
        if child.name.startswith(PREFIX):
            child.exclude = True

    data = {
        "actors": actors,
        # Player starts sit at capsule centre height, just above the deck.
        "spawns": [to_unreal(x, y, 1.0, yaw) for x, y, yaw in SPAWNS],
        "sea_level": SEA_LEVEL * 100,
        "water_trigger": {"center": [0, 0, SEA_LEVEL * 100 - 500], "size": [60000, 60000, 1000]},
        "nav_bounds": {"center": [250, 0, 400], "size": [11900, 3000, 1400]},
    }
    folder = os.path.join(os.path.dirname(bpy.data.filepath), "Export")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "M03_layout.json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=1)
    print(f"[Strikepoint] {len(meshes)} modules, {len(actors)} pieces placed. Layout: {path}")


main()
