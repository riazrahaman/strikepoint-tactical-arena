"""Strikepoint: what the scripts of the city maps share. Metres, X forward, Y left, Z up.

A Map holds modules (one mesh each) and the places where they stand. A Module has a look (Build, from
sp_m03_model.py) and simple convex pieces for what players and bullets hit.
"""
import json
import math
import os

import bmesh
import bpy
from mathutils import Matrix, Vector

from sp_m03_model import Build


class Module:
    def __init__(self, name, bevel=0.0):
        self.name, self.bevel = name, bevel
        self.look = Build()
        self.pieces = []                # (vertices, faces)
        self.cards = []                 # flat leaf pictures: corners, uv rectangle
        self.small = False              # not drawn far away

    # ---- both seen and solid
    def box(self, x, y, z, mat):
        self.look.box(x, y, z, mat)
        self.hull_box(x, y, z)

    def prism(self, outline, low, high, mat):
        self.look.prism(outline, low, high, mat)
        self.hull(outline, low, high)

    def slope(self, x, y, z, mat, thick=0.3):
        """A slab that rises from z[0] at x[0] to z[1] at x[1]."""
        a, b = (x[0], z[0]), (x[1], z[1])
        side = [a, b, (b[0], b[1] - thick), (a[0], a[1] - thick)]
        n = 4
        verts = [(p[0], y[1], p[1]) for p in side] + [(p[0], y[0], p[1]) for p in side]
        faces = [(3, 2, 1, 0), (4, 5, 6, 7)] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        if (x[1] - x[0]) < 0:
            faces = [f[::-1] for f in faces]
        self.look.put(verts, faces, mat)
        self.pieces.append((verts, faces))

    # ---- only solid
    def hull(self, outline, low, high):
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1]))
        points = outline if area > 0 else outline[::-1]
        n = len(points)
        self.pieces.append(([(x, y, low) for x, y in points] + [(x, y, high) for x, y in points],
                            [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]))

    def hull_box(self, x, y, z):
        x, y = sorted(x), sorted(y)
        self.hull([(x[0], y[0]), (x[1], y[0]), (x[1], y[1]), (x[0], y[1])], min(z), max(z))

    # ---- plants
    def card(self, corners, picture, flip=False):
        """picture: 0 and 1 branches, 2 grass, 3 ivy. corners: lower left, lower right, upper right, upper left."""
        u, v = (picture % 2) * 0.5, 0.5 - (picture // 2) * 0.5
        spots = [(u, v), (u + 0.5, v), (u + 0.5, v + 0.5), (u, v + 0.5)]
        if flip:
            spots = [spots[1], spots[0], spots[3], spots[2]]
        self.cards.append((corners, spots))


def flat_uv(mesh, first_card, spots):
    """Metres along each face's main axis, except on the leaf cards."""
    layer = mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        if poly.index >= first_card:
            for loop, spot in zip(poly.loop_indices, spots[poly.index - first_card]):
                layer.data[loop].uv = spot
            continue
        nx, ny, nz = poly.normal
        flat = math.hypot(nx, ny)
        for loop in poly.loop_indices:
            co = mesh.vertices[mesh.loops[loop].vertex_index].co
            if abs(nz) > 0.75:
                layer.data[loop].uv = (co.x, co.y)
            elif abs(nx) > 0.9239 or abs(ny) > 0.9239 or flat < 1e-6:
                layer.data[loop].uv = (co.y if abs(nx) > abs(ny) else co.x, co.z)
            else:                                       # slanted in plan: measure along the wall
                layer.data[loop].uv = ((co.y * nx - co.x * ny) / flat, co.z)


def face_outwards(bm):
    """Turns closed parts that were modelled inside out."""
    bm.faces.ensure_lookup_table()
    seen = set()
    for first in bm.faces:
        if first in seen:
            continue
        part, stack, closed = [], [first], True
        seen.add(first)
        while stack:
            face = stack.pop()
            part.append(face)
            for edge in face.edges:
                closed = closed and len(edge.link_faces) == 2
                for other in edge.link_faces:
                    if other not in seen:
                        seen.add(other)
                        stack.append(other)
        if closed:
            middle = part[0].verts[0].co
            volume = 0.0
            for face in part:
                a = face.verts[0].co - middle
                for one, two in zip(face.verts[1:], face.verts[2:]):
                    volume += a.dot((one.co - middle).cross(two.co - middle))
            if volume < 0:
                bmesh.ops.reverse_faces(bm, faces=part)


class Map:
    def __init__(self, code, colors):
        self.code, self.colors = code, colors
        self.prefix = f"SM_{code}_"
        self.modules, self.places = {}, []

    def module(self, name, bevel=0.0):
        made = self.modules[name] = Module(name, bevel)
        return made

    def place(self, name, x=0.0, y=0.0, z=0.0, yaw=0.0):
        assert name in self.modules, name
        self.places.append((name, x, y, z, yaw))

    def check(self, spawns):
        """Every player start must stand on something and have room for a player."""
        solid = []
        for name, x, y, z, yaw in self.places:
            turn = Matrix.Translation(Vector((x, y, z))) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
            for verts, faces in self.modules[name].pieces:
                points = [turn @ Vector(v) for v in verts]
                middle = sum(points, Vector()) / len(points)
                planes = []
                for face in faces:
                    a, b, c = (points[i] for i in face[:3])
                    normal = (b - a).cross(c - a)
                    if normal.length < 1e-9:
                        continue
                    normal.normalize()
                    planes.append((normal, normal.dot(a)) if normal.dot(middle - a) < 0 else (-normal, -normal.dot(a)))
                solid.append((name, planes))
        inside = lambda p, slack: [name for name, planes in solid if all(n.dot(p) - d < slack for n, d in planes)]
        for x, y, z, _ in spawns:
            for up in (0.4, 1.0, 1.7):
                hit = inside(Vector((x, y, z + up)), 0.3)
                if hit:
                    raise RuntimeError(f"The player start at {x}, {y} is inside {sorted(set(hit))}.")
            if not inside(Vector((x, y, z - 0.05)), 0.02):
                raise RuntimeError(f"There is no floor under the player start at {x}, {y}, {z}.")

    # ---- into Blender
    def material(self, name):
        full = f"M_City_{name}"
        mat = bpy.data.materials.get(full) or bpy.data.materials.new(full)
        mat.diffuse_color = (*self.colors[name], 1.0)
        return mat

    def mesh(self, module):
        look = module.look
        spots = [spot for _, spot in module.cards]
        mesh = bpy.data.meshes.new(self.prefix + module.name)
        mesh.from_pydata(look.verts, [], look.faces)
        for mat in look.names:
            mesh.materials.append(self.material(mat))
        mesh.polygons.foreach_set("material_index", look.mats)
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=1e-5)
        face_outwards(bm)
        if module.bevel:
            bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
            edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(50)]
            bmesh.ops.bevel(bm, geom=edges, offset=module.bevel, segments=1, affect="EDGES", profile=0.5, clamp_overlap=True)
        first = len(bm.faces)
        if module.cards:
            mesh.materials.append(self.material("Plants"))
            slot = len(mesh.materials) - 1
            for corners, _ in module.cards:
                bm.faces.new([bm.verts.new(c) for c in corners]).material_index = slot
        bm.to_mesh(mesh)
        bm.free()
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
        mesh.set_sharp_from_angle(angle=math.radians(40))
        flat_uv(mesh, first, spots)
        return mesh

    def build(self, module):
        collection = bpy.data.collections.new(self.prefix + module.name)
        bpy.context.scene.collection.children.link(collection)
        mesh = self.mesh(module)
        collection.objects.link(bpy.data.objects.new(mesh.name, mesh))
        pieces = module.pieces
        if not pieces:                                  # an asset without a hull gets one from Unreal, so give it a tiny one far below
            module.hull_box((-0.1, 0.1), (-0.1, 0.1), (-60.2, -60))
        for index, (verts, faces) in enumerate(pieces):
            name = f"UCX_{collection.name}_{index:02d}"
            hull = bpy.data.meshes.new(name)
            hull.from_pydata(verts, [], faces)
            obj = bpy.data.objects.new(name, hull)
            obj.display_type, obj.hide_render = "WIRE", True
            collection.objects.link(obj)
        return mesh

    def finish(self, spawns, nav, extra=None):
        """Builds everything in the open .blend and writes the layout for Unreal beside it."""
        if not bpy.data.filepath:
            raise RuntimeError("Save the .blend first: the layout file is written beside it.")
        scene = bpy.context.scene
        scene.unit_settings.system, scene.unit_settings.scale_length = "METRIC", 1.0
        for collection in [c for c in bpy.data.collections if c.name.startswith((self.prefix, f"{self.code}_Layout"))]:
            for obj in list(collection.objects):
                data = obj.data
                bpy.data.objects.remove(obj)
                if data and data.users == 0:
                    bpy.data.meshes.remove(data)
            bpy.data.collections.remove(collection)
        used = {name for name, *_ in self.places}
        unused = set(self.modules) - used
        if unused:
            raise RuntimeError(f"Never placed: {sorted(unused)}")
        self.check(spawns)
        meshes = {name: self.build(module) for name, module in self.modules.items()}
        layout = bpy.data.collections.new(f"{self.code}_Layout")
        scene.collection.children.link(layout)
        actors = []
        for index, (name, x, y, z, yaw) in enumerate(self.places):
            obj = bpy.data.objects.new(f"{self.code}_{index:03d}_{name}", meshes[name])
            obj.matrix_world = Matrix.Translation(Vector((x, y, z))) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
            layout.objects.link(obj)
            actors.append({"mesh": self.prefix + name, "label": obj.name, **to_unreal(x, y, z, yaw)})
        for child in bpy.context.view_layer.layer_collection.children:
            if child.name.startswith(self.prefix):
                child.exclude = True
        center, size = nav
        data = {"actors": actors, "cut_off": sorted({self.prefix + name for name, m in self.modules.items() if m.small}), "spawns": [to_unreal(x, y, z + 1.0, yaw) for x, y, z, yaw in spawns],
                "nav_bounds": {"center": to_unreal(*center, 0)["location"], "size": [round(s * 100) for s in size]}, **(extra or {})}
        folder = os.path.join(os.path.dirname(bpy.data.filepath), "Export")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, f"{self.code}_layout.json"), "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=1)
        total = sum(sum(len(p.vertices) - 2 for p in meshes[name].polygons) for name, *_ in self.places)
        print(f"[Strikepoint] {self.code}: {len(meshes)} modules, {len(actors)} pieces, {total} triangles in view at once")


def to_unreal(x, y, z, yaw):
    """Metres, right-handed -> centimetres, left-handed."""
    return {"location": [round(x * 100, 2), round(-y * 100, 2), round(z * 100, 2)], "yaw": round((-yaw + 180) % 360 - 180, 3)}
