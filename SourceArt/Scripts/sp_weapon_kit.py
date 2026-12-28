"""Strikepoint: the tools that sp_weapons.py builds guns with.

Metres. +X forward, +Y left, +Z up, origin at the top of the pistol grip. Side views are
outlines that get a thickness, so a shape is changed by moving its points.
Vertex colour: red marks edges that rub bare, green darkens tight corners.
"""
import math

import bpy  # first: the pip package makes bmesh available
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

# Slot name -> preview colour, roughness, metallic, glow. Unreal gets materials with the same names.
MATERIALS = {
    "MI_GunMetal": ((0.035, 0.037, 0.040), 0.38, 0.9, 0),
    "MI_GunPolymer": ((0.022, 0.023, 0.025), 0.62, 0.0, 0),
    "MI_GunRubber": ((0.012, 0.012, 0.013), 0.85, 0.0, 0),
    "MI_GunTan": ((0.215, 0.150, 0.080), 0.55, 0.0, 0),
    "MI_GunGreen": ((0.085, 0.090, 0.040), 0.55, 0.0, 0),
    "MI_GunGlass": ((0.02, 0.05, 0.06), 0.05, 0.0, 0),
    "MI_GunLens": ((0.010, 0.018, 0.026), 0.04, 0.0, 0),
    "MI_GunReticle": ((1.0, 0.05, 0.02), 1.0, 0.0, 8),
    "MI_GunShell": ((0.45, 0.02, 0.015), 0.5, 0.0, 0),
    "MI_GunBrass": ((0.60, 0.38, 0.12), 0.3, 1.0, 0),
}


def material(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    color, roughness, metallic, glow = MATERIALS[name]
    result = bpy.data.materials.new(name)
    result.use_nodes = True
    result.diffuse_color = (*color, 1)
    shader = result.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    if glow:
        shader.inputs["Emission Color"].default_value = (*color, 1)
        shader.inputs["Emission Strength"].default_value = glow
    return result


class Part:
    """One moving part: shapes are added to it, then it becomes one object."""

    def __init__(self, name, pivot=(0, 0, 0)):
        self.name = name
        self.pivot = Vector(pivot)
        self.mesh = bmesh.new()
        self.edge = self.mesh.faces.layers.int.new("edge")      # 1 on the narrow faces along edges
        self.slots = []

    def _paint(self, before, slot):
        if slot not in self.slots:
            self.slots.append(slot)
        for face in self.mesh.faces:
            if face not in before:
                face.material_index = self.slots.index(slot)

    def outline(self, points, width, slot, bevel=0.0015, y=0.0):
        """A side view (x, z) given a thickness across Y."""
        before = set(self.mesh.faces)
        verts = [self.mesh.verts.new((x, y - width / 2, z)) for x, z in points]
        face = self.mesh.faces.new(verts)
        side = bmesh.ops.extrude_face_region(self.mesh, geom=[face])
        moved = [item for item in side["geom"] if isinstance(item, bmesh.types.BMVert)]
        bmesh.ops.translate(self.mesh, verts=moved, vec=(0, width, 0))
        fresh = [f for f in self.mesh.faces if f not in before]
        bmesh.ops.recalc_face_normals(self.mesh, faces=fresh)
        if bevel:
            edges = {e for f in fresh for e in f.edges if e.calc_face_angle(0) > math.radians(25)}
            made = bmesh.ops.bevel(self.mesh, geom=list(edges), offset=bevel, segments=2, profile=0.7,
                                   affect="EDGES", clamp_overlap=True)
            for item in made["faces"]:
                item[self.edge] = 1
        self._paint(before, slot)

    def box(self, x, z, width, slot, bevel=0.0012, y=0.0):
        """x and z are (from, to)."""
        self.outline([(x[0], z[0]), (x[1], z[0]), (x[1], z[1]), (x[0], z[1])], width, slot, bevel, y)

    def tube(self, rings, z, slot, sides=28, y=0.0):
        """A turned shape along X. rings: (x, radius), front ring last."""
        before = set(self.mesh.faces)
        circles = []
        for x, radius in rings:
            circles.append([self.mesh.verts.new((x, y + radius * math.cos(a), z + radius * math.sin(a)))
                            for a in (2 * math.pi * i / sides for i in range(sides))])
        for one, two in zip(circles, circles[1:]):
            for i in range(sides):
                j = (i + 1) % sides
                self.mesh.faces.new((one[i], one[j], two[j], two[i]))
        self.mesh.faces.new(circles[0])
        self.mesh.faces.new(circles[-1])
        fresh = [f for f in self.mesh.faces if f not in before]
        bmesh.ops.recalc_face_normals(self.mesh, faces=fresh)
        self._paint(before, slot)

    def pin(self, x, z, radius, width, slot, y=0.0, sides=16):
        """A cylinder across Y."""
        before = set(self.mesh.faces)
        turn = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.pi / 2, 4, "X")
        bmesh.ops.create_cone(self.mesh, cap_ends=True, segments=sides, radius1=radius, radius2=radius,
                              depth=width, matrix=turn)
        self._paint(before, slot)

    def rail(self, x_from, x_to, z, slot, width=0.021):
        """Picatinny rail on top: 10 mm pitch."""
        self.box((x_from, x_to), (z, z + 0.004), width * 0.75, slot, 0.0004)
        x = x_from + 0.001
        while x + 0.005 <= x_to:
            self.box((x, x + 0.005), (z + 0.004, z + 0.0085), width, slot, 0.0005)
            x += 0.010

    def build(self, collection):
        mesh = self.mesh
        bmesh.ops.translate(mesh, verts=mesh.verts, vec=-self.pivot)
        bmesh.ops.dissolve_degenerate(mesh, dist=1e-6, edges=mesh.edges)
        shade = corner_shade(mesh)
        layer = mesh.loops.layers.uv.new("UVMap")
        wear = mesh.loops.layers.color.new("Wear")
        for face in mesh.faces:                     # box projection, 1 UV = 25 cm
            axis = max(range(3), key=lambda i: abs(face.normal[i]))
            u, v = [i for i in range(3) if i != axis]
            face.smooth = True
            for loop in face.loops:
                loop[layer].uv = (loop.vert.co[u] * 4, loop.vert.co[v] * 4)
                loop[wear] = (face[self.edge], shade[loop.vert.index], 0, 1)
        data = bpy.data.meshes.new(self.name)
        for slot in self.slots:
            data.materials.append(material(slot))
        mesh.to_mesh(data)
        mesh.free()
        data.set_sharp_from_angle(angle=math.radians(40))
        obj = bpy.data.objects.new(self.name, data)
        obj.location = self.pivot
        collection.objects.link(obj)
        obj.modifiers.new("Weighted", "WEIGHTED_NORMAL").keep_sharp = True


def corner_shade(mesh, rays=20, reach=0.03):
    """How open the space above each point is: 0 in a tight corner, 1 on a free surface."""
    mesh.verts.index_update()
    mesh.normal_update()
    tree = BVHTree.FromBMesh(mesh)
    spread = []
    for i in range(rays):                               # even spread over a half ball
        up = math.sqrt((i + 0.5) / rays)
        turn, flat = i * 2.39996, math.sqrt(1 - up * up)
        spread.append(Vector((flat * math.cos(turn), flat * math.sin(turn), up)))
    result = []
    for vert in mesh.verts:
        turn = Vector((0, 0, 1)).rotation_difference(vert.normal) if vert.normal.length > 0.5 else None
        if not turn:
            result.append(1.0)
            continue
        start = vert.co + vert.normal * 0.0008
        blocked = 0.0
        for ray in spread:
            distance = tree.ray_cast(start, turn @ ray, reach)[3]
            blocked += 0 if distance is None else 1 - distance / reach
        result.append(1 - blocked / rays)
    return result


def socket(collection, name, location, yaw=0):
    empty = bpy.data.objects.new(f"SOCKET_{name}", None)
    empty.empty_display_size = 0.03
    empty.location = location
    empty.rotation_euler = (0, 0, math.radians(yaw))
    collection.objects.link(empty)


def new_collection(name):
    collection = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(collection)
    return collection


# ---------------------------------------------------------------- shared shapes
def ring(part, x_from, x_to, z, outer, inner, slot, sides=32):
    """An open pipe along X, so you can look through it."""
    before = set(part.mesh.faces)
    loops = []
    for x, radius in ((x_from, inner), (x_from, outer), (x_to, outer), (x_to, inner)):
        loops.append([part.mesh.verts.new((x, radius * math.cos(a), z + radius * math.sin(a)))
                      for a in (2 * math.pi * i / sides for i in range(sides))])
    for index in range(4):
        one, two = loops[index], loops[(index + 1) % 4]
        for i in range(sides):
            j = (i + 1) % sides
            part.mesh.faces.new((one[i], one[j], two[j], two[i]))
    bmesh.ops.recalc_face_normals(part.mesh, faces=[f for f in part.mesh.faces if f not in before])
    part._paint(before, slot)


def upright(part, x, y, z_from, z_to, radius, slot, sides=16):
    before = set(part.mesh.faces)
    bmesh.ops.create_cone(part.mesh, cap_ends=True, segments=sides, radius1=radius, radius2=radius,
                          depth=z_to - z_from, matrix=Matrix.Translation((x, y, (z_from + z_to) / 2)))
    part._paint(before, slot)


def suppressor(part, x_from, x_to, z, radius, slot="MI_GunMetal"):
    part.tube([(x_from - 0.004, radius * 0.7), (x_from, radius * 0.93), (x_from + 0.020, radius * 0.93), (x_from + 0.021, radius),
               (x_to - 0.004, radius), (x_to, radius * 0.86)], z, slot, 32)
    for x in (x_from + 0.006, x_from + 0.012):
        part.tube([(x, radius * 0.99), (x + 0.0025, radius * 0.99)], z, slot, 12)
    part.tube([(x_to - 0.0004, 0.0055), (x_to + 0.0004, 0.0055)], z, "MI_GunRubber", 20)


def scope(part, back, front, z, tube, eye, bell, turret, mounts, floor):
    """back and front: ends. tube, eye, bell: radii. turret: x of the dials. mounts: x of the rings. floor: top of the rail."""
    metal, rubber = "MI_GunMetal", "MI_GunRubber"
    size = front - back
    part.tube([(back + 0.001, eye * 0.86), (back, eye * 0.95), (back + 0.003, eye), (back + size * 0.20, eye), (back + size * 0.215, eye * 0.92),
               (back + size * 0.26, tube), (front - size * 0.36, tube), (front - size * 0.17, bell), (front - 0.002, bell), (front, bell * 0.96),
               (front - 0.001, bell * 0.86)], z, metal, 36)
    part.tube([(back + size * 0.09, eye * 1.04), (back + size * 0.15, eye * 1.04)], z, rubber, 18)
    part.tube([(back - 0.0002, eye * 0.84), (back + 0.0002, eye * 0.84)], z, "MI_GunLens", 32)
    part.tube([(front - 0.0002, bell * 0.87), (front + 0.0002, bell * 0.87)], z, "MI_GunLens", 32)
    part.tube([(turret - 0.017, tube * 1.05), (turret - 0.014, tube * 1.25), (turret + 0.014, tube * 1.25), (turret + 0.017, tube * 1.05)], z, metal, 28)
    upright(part, turret, 0, z + tube, z + tube + 0.013, 0.0105, metal)
    upright(part, turret, 0, z + tube + 0.013, z + tube + 0.026, 0.0125, metal, 24)
    for side in (-1, 1):
        part.pin(turret, z, 0.0105, 0.014, metal, y=side * (tube + 0.007))
        part.pin(turret, z, 0.0125, 0.010, metal, y=side * (tube + 0.018), sides=24)
    for x in mounts:
        part.tube([(x - 0.009, tube * 1.22), (x + 0.009, tube * 1.22)], z, metal, 28)
        part.box((x - 0.009, x + 0.009), (floor, z - tube * 0.8), 0.020, metal, 0.0015)
        part.box((x - 0.011, x + 0.011), (floor - 0.004, floor + 0.007), 0.029, metal, 0.0015)
        part.pin(x, floor + 0.002, 0.0045, 0.036, metal)
        for y in (-1, 1):
            part.box((x - 0.007, x + 0.007), (z - 0.003, z + 0.003), 0.005, metal, 0.0008, y=y * tube * 1.27)


def dot_sight(part, x, floor, slot="MI_GunMetal", size=1.0):
    """A small open red dot sight, 45 mm long."""
    part.box((x, x + 0.045 * size), (floor, floor + 0.008), 0.027 * size, slot, 0.0015)
    top = floor + 0.036 * size
    for side in (-1, 1):
        part.outline([(x + 0.022 * size, floor + 0.007), (x + 0.044 * size, floor + 0.007), (x + 0.040 * size, top), (x + 0.028 * size, top)],
                     0.0025, slot, 0.0007, y=side * 0.0125 * size)
    part.box((x + 0.028 * size, x + 0.040 * size), (top - 0.001, top + 0.003), 0.0275 * size, slot, 0.0008)
    part.box((x + 0.033 * size, x + 0.0345 * size), (floor + 0.008, top - 0.001), 0.023 * size, "MI_GunGlass", 0)
    part.tube([(x + 0.0320 * size, 0.0006), (x + 0.0325 * size, 0.0006)], floor + 0.022 * size, "MI_GunReticle", 10)


def rail_box(part, x, floor, slot="MI_GunMetal"):
    """Laser and light box for a top rail, 62 mm long."""
    part.box((x, x + 0.062), (floor, floor + 0.024), 0.046, slot, 0.003)
    part.box((x + 0.006, x + 0.030), (floor + 0.0235, floor + 0.0265), 0.026, "MI_GunRubber", 0.001)
    for y, r in ((-0.013, 0.0062), (0.012, 0.0048)):
        part.tube([(x + 0.060, r), (x + 0.066, r), (x + 0.0665, r * 0.8)], floor + 0.013, slot, 20, y=y)
        part.tube([(x + 0.0664, r * 0.78), (x + 0.0668, r * 0.78)], floor + 0.013, "MI_GunLens", 16, y=y)


def torch(part, x, z, y, slot="MI_GunMetal"):
    """A weapon light, 105 mm long."""
    part.tube([(x, 0.0095), (x + 0.004, 0.0105), (x + 0.062, 0.0105), (x + 0.074, 0.0145), (x + 0.103, 0.0145), (x + 0.105, 0.0135)], z, slot, 24, y=y)
    part.tube([(x + 0.1048, 0.012), (x + 0.1054, 0.012)], z, "MI_GunLens", 20, y=y)
    part.box((x + 0.022, x + 0.046), (z - 0.009, z + 0.009), abs(y) * 0.8, slot, 0.0015, y=y * 0.62)


def bipod(collection, body, weapon, x, z, length):
    """Folded forward. The legs are parts of their own, so they can swing down."""
    metal, rubber = "MI_GunMetal", "MI_GunRubber"
    body.box((x - 0.022, x + 0.018), (z + 0.004, z + 0.016), 0.030, metal, 0.002)
    body.outline([(x - 0.026, z + 0.006), (x + 0.012, z + 0.006), (x + 0.004, z - 0.013), (x - 0.016, z - 0.013)], 0.026, metal, 0.002)
    body.pin(x - 0.006, z - 0.003, 0.006, 0.050, metal)
    for name, side in (("BipodLeft", 1), ("BipodRight", -1)):
        y = side * 0.021
        leg = Part(f"{weapon}_{name}", (x, y, z - 0.004))
        leg.tube([(x - 0.008, 0.007), (x, 0.0085), (x + length * 0.52, 0.0085), (x + length * 0.53, 0.0062), (x + length * 0.88, 0.0062)], z - 0.004, metal, 18, y=y)
        leg.tube([(x + length * 0.49, 0.0100), (x + length * 0.55, 0.0100)], z - 0.004, metal, 12, y=y)
        leg.tube([(x + length * 0.86, 0.0075), (x + length * 0.88, 0.0105), (x + length * 0.93, 0.0115), (x + length * 0.985, 0.0095), (x + length, 0.006)],
                 z - 0.004, rubber, 18, y=y)
        leg.tube([(x + 0.006, 0.0022), (x + length * 0.42, 0.0022)], z + 0.007, metal, 8, y=y)
        leg.build(collection)


def grip(part, slot, x=0.0, z=0.004, lean=0.032, length=0.098, width=0.027):
    """A pistol grip with finger swell and side texture. x: its back edge at the top."""
    front = [(x + 0.040, z), (x + 0.037, z - 0.020), (x + 0.028, z - 0.040), (x + 0.028, z - 0.050), (x + 0.018, z - 0.068), (x + 0.044 - lean, z - length)]
    back = [(x - 0.002 - lean, z - length + 0.004), (x - 0.026, z - 0.066), (x - 0.012, z - 0.028), (x - 0.010, z - 0.010), (x - 0.014, z)]
    part.outline(front + back, width, slot, 0.006)
    for i in range(7):
        y = z - 0.030 - i * 0.008
        shift = x - 0.010 - i * 0.0032
        part.outline([(shift, y), (shift + 0.030, y), (shift + 0.029, y - 0.004), (shift - 0.001, y - 0.004)], width + 0.0012, "MI_GunRubber", 0.0006)


def guard(part, x_from, x_to, top, depth, slot="MI_GunMetal", width=0.012):
    """Trigger guard: a thin bow under the receiver."""
    t = 0.004
    part.outline([(x_from, top), (x_from + 0.004, top - depth + 0.005), (x_from + 0.011, top - depth), (x_to - 0.012, top - depth),
                  (x_to - 0.001, top - depth + 0.008), (x_to, top), (x_to - t, top), (x_to - t - 0.001, top - depth + 0.010), (x_to - 0.014, top - depth + t),
                  (x_from + 0.013, top - depth + t), (x_from + 0.008, top - depth + 0.008), (x_from + t, top)], width, slot, 0.0009)


def trigger(collection, weapon, x, z):
    part = Part(f"{weapon}_Trigger", (x, 0, z))
    part.outline([(x - 0.004, z + 0.003), (x + 0.004, z + 0.003), (x + 0.002, z - 0.009), (x + 0.005, z - 0.019), (x + 0.001, z - 0.020), (x - 0.004, z - 0.009)],
                 0.007, "MI_GunMetal", 0.0008)
    part.build(collection)
