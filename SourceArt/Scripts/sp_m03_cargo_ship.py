"""Strikepoint, Map 03: builds the Cargo Ship greybox in Blender.

Run in an empty, saved .blend from the Scripting tab, then run sp_export.py.
Running it again replaces everything it made before.

It makes:
  - one collection per module (SM_M03_...), each with its UCX_ collision
  - a collection M03_Layout with the assembled ship
  - Export/M03_layout.json beside the .blend, read by sp_place_m03_unreal.py

Metres. Bow is +X, deck surface is Z = 0, sea level is Z = -10.
"""
import json
import math
import os

import bpy
from mathutils import Matrix, Vector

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

COLORS = {
    "Deck": (0.23, 0.25, 0.24), "Hull": (0.04, 0.09, 0.19), "HullRed": (0.30, 0.05, 0.04),
    "White": (0.75, 0.75, 0.72), "Yellow": (0.70, 0.42, 0.05), "Grey": (0.35, 0.36, 0.37),
    "PadGreen": (0.10, 0.28, 0.16), "Crate": (0.33, 0.22, 0.11), "Funnel": (0.03, 0.10, 0.25),
    "BoxA": (0.45, 0.07, 0.05), "BoxB": (0.05, 0.16, 0.38),
    "BoxC": (0.07, 0.30, 0.26), "BoxD": (0.62, 0.30, 0.06),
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
    """A mesh made only of convex pieces, so every piece is also a valid UCX_ hull."""

    def __init__(self, name):
        self.name = PREFIX + name
        self.pieces = []                # (vertices, faces, material name)

    def prism(self, outline, low, high, mat, axis="Z"):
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
        self.pieces.append((verts, faces, mat))

    def box(self, x, y, z, mat):
        """Each argument is a (min, max) pair."""
        self.prism([(x[0], y[0]), (x[1], y[0]), (x[1], y[1]), (x[0], y[1])], z[0], z[1], mat)

    def build(self):
        collection = bpy.data.collections.new(self.name)
        bpy.context.scene.collection.children.link(collection)

        verts, faces, slots, names = [], [], [], []
        for piece_verts, piece_faces, mat in self.pieces:
            if mat not in names:
                names.append(mat)
            offset = len(verts)
            verts += piece_verts
            faces += [tuple(i + offset for i in face) for face in piece_faces]
            slots += [names.index(mat)] * len(piece_faces)

        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(verts, [], faces)
        for name in names:
            mesh.materials.append(material(name))
        mesh.polygons.foreach_set("material_index", slots)
        box_uv(mesh)
        collection.objects.link(bpy.data.objects.new(self.name, mesh))

        for index, (piece_verts, piece_faces, _) in enumerate(self.pieces):
            hull_name = f"UCX_{self.name}_{index:02d}"
            hull = bpy.data.meshes.new(hull_name)
            hull.from_pydata(piece_verts, [], piece_faces)
            obj = bpy.data.objects.new(hull_name, hull)
            obj.display_type = "WIRE"
            obj.hide_render = True
            collection.objects.link(obj)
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
BOW = [(33, -13), (40, -13), (55, -4), (55, 4), (40, 13), (33, 13)]


def stairs(module, run, rise, width=1.3, landing=1.4):
    """A walkable ramp along +X, with a landing at the top. Final art replaces it with steps."""
    module.prism([(0, 0), (run, 0), (run, rise)], -width / 2, width / 2, "Yellow", axis="Y")
    module.box((run, run + landing), (-width / 2, width / 2), (0, rise), "Yellow")


def build_modules():
    length, width, height = CONTAINER
    meshes = {}

    def add(module):
        meshes[module.name] = module.build()

    m = Module("DeckSection")
    m.box((-11, 11), (-13, 13), (-0.6, 0), "Deck")
    add(m)

    m = Module("DeckBow")
    m.prism(BOW, -0.6, 0, "Deck")
    add(m)

    m = Module("HullSection")
    m.box((-11, 11), (-13, 13), (-9, -0.6), "Hull")
    m.box((-11, 11), (-13, 13), (-13, -9), "HullRed")
    add(m)

    m = Module("HullBow")
    m.prism(BOW, -9, -0.6, "Hull")
    m.prism(BOW, -13, -9, "HullRed")
    add(m)

    for letter in "ABCD":
        m = Module(f"Container20_{letter}")
        m.box((-length / 2, length / 2), (-width / 2, width / 2), (0, height), f"Box{letter}")
        add(m)

    m = Module("Crate")
    m.box((-0.5, 0.5), (-0.5, 0.5), (0, 0.85), "Crate")
    add(m)

    m = Module("StairsLow")
    stairs(m, 3.2, height)
    add(m)

    m = Module("StairsHigh")
    stairs(m, 6.4, height * 2)
    add(m)

    m = Module("Rail4m")
    for x in (-1.96, 0, 1.96):
        m.box((x - 0.04, x + 0.04), (-0.04, 0.04), (0, 1.1), "Yellow")
    m.box((-2, 2), (-0.04, 0.04), (1.02, 1.1), "Yellow")
    m.box((-2, 2), (-0.03, 0.03), (0.52, 0.58), "Yellow")
    add(m)

    m = Module("DeckCrane")
    m.prism(octagon(1.2), 0, 14, "Yellow")
    m.box((-1.6, 2.0), (-1.5, 1.5), (14, 17), "Yellow")
    m.box((2.0, 17.0), (-0.5, 0.5), (14.6, 15.6), "Yellow")
    m.box((16.2, 16.6), (-0.1, 0.1), (11, 14.6), "Grey")
    add(m)

    top = height * 2                    # balcony and helipad share this level
    m = Module("BridgeBase")            # hollow ground floor, balcony on its roof
    for x in ((-6, -5.7), (5.7, 6)):    # end walls, two doors each
        for y in ((-9, -4.8), (-3.2, 3.2), (4.8, 9)):
            m.box(x, y, (0, top - 0.3), "White")
        for y in ((-4.8, -3.2), (3.2, 4.8)):
            m.box(x, y, (2.4, top - 0.3), "White")
    for y in ((-9, -8.7), (8.7, 9)):    # side walls, one door each
        m.box((-5.7, -0.8), y, (0, top - 0.3), "White")
        m.box((0.8, 5.7), y, (0, top - 0.3), "White")
        m.box((-0.8, 0.8), y, (2.4, top - 0.3), "White")
    m.box((-0.15, 0.15), (-5.5, 5.5), (0, top - 0.3), "Grey")
    m.box((-6, 6), (-9, 9), (top - 0.3, top), "Deck")
    add(m)

    m = Module("BridgeTower")
    m.box((-3.5, 3.5), (-6, 6), (0, 9), "White")
    m.box((-1.5, 3.8), (-11, 11), (9, 12), "White")
    m.box((-3.5, -1.5), (-1.8, 1.8), (9, 14.5), "Funnel")
    add(m)

    m = Module("Helipad")
    m.prism(octagon(7), top - 0.3, top, "PadGreen")
    m.box((7, 9), (-1.5, 1.5), (top - 0.3, top), "Deck")    # catwalk to the bridge balcony
    for x in (-4, 4):
        for y in (-4, 4):
            m.box((x - 0.3, x + 0.3), (y - 0.3, y + 0.3), (0, top - 0.3), "Grey")
    add(m)

    m = Module("Breakwater")            # openings at both ends and in the middle
    for y in ((-9.5, -1.5), (1.5, 9.5)):
        m.box((-0.15, 0.15), y, (0, 2.6), "Grey")
    add(m)

    m = Module("Winch")
    m.box((-1.0, 1.0), (-1.4, 1.4), (0, 0.3), "Grey")
    m.box((-0.6, 0.6), (-1.1, 1.1), (0.3, 1.4), "Grey")
    add(m)

    m = Module("Foremast")
    m.prism(octagon(0.35), 0, 12, "White")
    m.box((-0.15, 0.15), (-1.6, 1.6), (9, 9.2), "White")
    add(m)
    return meshes


# ---------------------------------------------------------------- layout
def placements():
    """Yields (module, x, y, z, yaw in degrees)."""
    length, width, height = CONTAINER

    for x in (-44, -22, 0, 22):
        yield "DeckSection", x, 0, 0, 0
        yield "HullSection", x, 0, 0, 0
    yield "DeckBow", 0, 0, 0, 0
    yield "HullBow", 0, 0, 0, 0

    # Container blocks
    color = 0
    pitch = length + BLOCK_GAP
    for side, stacks in ((1, PORT_STACKS), (-1, PORT_STACKS[::-1])):
        for index, (inner, outer) in enumerate(stacks):
            x = FIRST_BLOCK_X + index * pitch
            for column_y, count in ((INNER_Y, inner), (OUTER_Y, outer)):
                for level in range(count):
                    color = (color * 5 + index + level + 1) % 4
                    yield f"Container20_{'ABCD'[color]}", x, side * column_y, level * height, 0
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
        yield "Container20_A", -49.5, side * 7.44, 0, 0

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
        for index in range(23):
            if index not in gaps:
                yield "Rail4m", -53 + index * 4, side * edge, 0, 0
        slope = math.atan2(-9, 15)
        for index in (0, 1, 3):         # segment 2 is a gap
            along = 2.2 + index * 4.2
            yield ("Rail4m", 40 + along * math.cos(slope),
                   side * (edge + along * math.sin(slope)), 0, side * math.degrees(slope))
        yield "Rail4m", 54.9, side * 2, 0, 90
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
        "nav_bounds": {"center": [0, 0, 400], "size": [11400, 3000, 1400]},
    }
    folder = os.path.join(os.path.dirname(bpy.data.filepath), "Export")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "M03_layout.json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=1)
    print(f"[Strikepoint] {len(meshes)} modules, {len(actors)} pieces placed. Layout: {path}")


main()
