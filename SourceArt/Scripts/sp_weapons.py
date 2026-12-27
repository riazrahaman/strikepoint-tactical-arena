"""Strikepoint: builds the M4A1 and the 12GA shotgun from scratch and saves Weapons.blend.

Run:  blender -b -P SourceArt/Scripts/sp_weapons.py     (or with the bpy package)
Then run sp_export.py on the saved file.

Metres. +X forward, +Z up, origin at the top of the pistol grip. Side views are outlines
that get a thickness, so a shape is changed by moving its points.
"""
import math
import os

import bpy  # first: the pip package makes bmesh available
import bmesh
from mathutils import Matrix, Vector

BLEND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Weapons", "Weapons.blend")

# Slot name -> preview colour, roughness, metallic, glow. Unreal gets materials with the same names.
MATERIALS = {
    "MI_GunMetal": ((0.035, 0.037, 0.040), 0.38, 0.9, 0),
    "MI_GunPolymer": ((0.022, 0.023, 0.025), 0.62, 0.0, 0),
    "MI_GunRubber": ((0.012, 0.012, 0.013), 0.85, 0.0, 0),
    "MI_GunGlass": ((0.02, 0.05, 0.06), 0.05, 0.0, 0),
    "MI_GunReticle": ((1.0, 0.05, 0.02), 1.0, 0.0, 8),
    "MI_GunShell": ((0.45, 0.02, 0.015), 0.5, 0.0, 0),
    "MI_Glove": ((0.20, 0.13, 0.07), 0.85, 0.0, 0),
    "MI_Sleeve": ((0.10, 0.105, 0.06), 0.9, 0.0, 0),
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
            bmesh.ops.bevel(self.mesh, geom=list(edges), offset=bevel, segments=2, profile=0.7,
                            affect="EDGES", clamp_overlap=True)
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
        layer = mesh.loops.layers.uv.new("UVMap")
        for face in mesh.faces:                     # box projection, 1 UV = 25 cm
            axis = max(range(3), key=lambda i: abs(face.normal[i]))
            u, v = [i for i in range(3) if i != axis]
            face.smooth = True
            for loop in face.loops:
                loop[layer].uv = (loop.vert.co[u] * 4, loop.vert.co[v] * 4)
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


# ---------------------------------------------------------------- M4A1
def m4a1():
    out = new_collection("SK_W01_M4A1")
    metal, polymer, rubber = "MI_GunMetal", "MI_GunPolymer", "MI_GunRubber"
    bore = 0.056

    body = Part("W01_Body")
    # Lower receiver with the magazine well in one outline, then the upper
    body.outline([(-0.030, 0.034), (-0.030, 0.020), (-0.012, 0.002), (0.046, 0.000), (0.092, 0.002),
                  (0.100, -0.036), (0.166, -0.030), (0.168, 0.034)], 0.026, metal, 0.002)
    body.outline([(-0.026, 0.034), (0.170, 0.034), (0.170, 0.078), (0.010, 0.080), (-0.026, 0.072)], 0.030, metal, 0.004)
    body.outline([(0.020, 0.044), (0.036, 0.044), (0.044, 0.062), (0.020, 0.062)], 0.010, metal, 0.001, y=-0.017)
    body.tube([(0.010, 0.006), (0.030, 0.0075), (0.036, 0.0075), (0.038, 0.005)], 0.056, metal, 16, y=-0.020)
    body.box((0.062, 0.128), (0.044, 0.066), 0.002, rubber, 0.0004, y=-0.0155)
    body.rail(-0.024, 0.168, 0.078, metal)
    for x, z in ((-0.018, 0.024), (0.160, 0.026), (0.050, 0.014), (0.028, 0.014)):
        body.pin(x, z, 0.0035, 0.030, metal)
    body.pin(0.112, 0.012, 0.006, 0.030, metal)
    # Grip and trigger guard
    body.outline([(-0.008, 0.004), (0.030, 0.003), (0.028, -0.018), (0.014, -0.050), (0.006, -0.094),
                  (-0.030, -0.092), (-0.028, -0.060), (-0.014, -0.022)], 0.026, polymer, 0.006)
    for i in range(6):
        z = -0.034 - i * 0.009
        body.box((-0.027 + i * -0.0004, 0.010 - i * 0.001), (z, z + 0.004), 0.0275, rubber, 0.0006)
    body.outline([(0.030, 0.002), (0.034, -0.026), (0.040, -0.030), (0.086, -0.030), (0.096, -0.026),
                  (0.096, -0.021), (0.084, -0.025), (0.042, -0.025), (0.038, -0.022), (0.035, 0.002)], 0.012, metal, 0.0008)
    # Barrel, gas block, muzzle device
    body.tube([(0.168, 0.009), (0.420, 0.009), (0.422, 0.0078), (0.528, 0.0078)], bore, metal)
    body.tube([(0.526, 0.0085), (0.530, 0.011), (0.570, 0.011), (0.574, 0.0095)], bore, metal)
    for side in (-1, 1):
        for x in (0.538, 0.549, 0.560):
            body.box((x, x + 0.006), (bore - 0.003, bore + 0.003), 0.001, rubber, 0, y=side * 0.0112)
    body.tube([(0.5735, 0.0055), (0.5746, 0.0055)], bore, rubber)
    # Quad-rail handguard
    body.outline([(0.170, bore - 0.024), (0.362, bore - 0.024), (0.362, bore + 0.022), (0.170, bore + 0.022)], 0.040, metal, 0.006)
    body.rail(0.172, 0.360, 0.078, metal)
    x = 0.178
    while x < 0.350:
        body.box((x, x + 0.006), (bore - 0.0315, bore - 0.023), 0.021, metal, 0.0005)
        for side in (-1, 1):
            body.box((x, x + 0.006), (bore - 0.0105, bore + 0.0105), 0.009, metal, 0.0005, y=side * 0.023)
        x += 0.011
    # Front sight tower
    body.box((0.374, 0.404), (bore - 0.013, bore + 0.013), 0.022, metal, 0.003)
    body.outline([(0.372, bore + 0.010), (0.406, bore + 0.010), (0.399, 0.114), (0.391, 0.114)], 0.007, metal, 0.001)
    for side in (-1, 1):
        body.outline([(0.389, 0.108), (0.401, 0.108), (0.403, 0.122), (0.388, 0.122)], 0.0025, metal, 0.0006, y=side * 0.006)
    body.pin(0.392, bore - 0.017, 0.005, 0.006, metal)
    # Folded rear sight
    body.box((-0.020, 0.012), (0.0865, 0.096), 0.022, metal, 0.002)
    # Buffer tube and stock
    body.tube([(-0.205, 0.0135), (-0.202, 0.0145), (-0.034, 0.0145)], bore, metal)
    body.tube([(-0.040, 0.019), (-0.032, 0.019)], bore, metal)
    body.outline([(-0.268, 0.070), (-0.250, 0.078), (-0.110, 0.077), (-0.094, 0.068), (-0.094, 0.044),
                  (-0.112, 0.034), (-0.140, 0.030), (-0.252, 0.036), (-0.268, 0.034)], 0.036, polymer, 0.006)
    body.outline([(-0.268, 0.050), (-0.244, 0.050), (-0.240, -0.052), (-0.262, -0.058)], 0.030, polymer, 0.005)
    body.outline([(-0.250, -0.030), (-0.250, -0.054), (-0.120, 0.022), (-0.104, 0.040), (-0.140, 0.040)], 0.020, polymer, 0.004)
    body.outline([(-0.279, 0.078), (-0.266, 0.079), (-0.258, -0.062), (-0.271, -0.066)], 0.034, rubber, 0.004)
    # Holographic sight: base, hood with an open window, glass, reticle
    body.box((0.034, 0.132), (0.0865, 0.104), 0.030, metal, 0.003)
    body.outline([(0.036, 0.102), (0.094, 0.102), (0.090, 0.121), (0.082, 0.126), (0.036, 0.116)], 0.032, metal, 0.004)
    for side in (-1, 1):
        body.outline([(0.090, 0.102), (0.132, 0.102), (0.128, 0.150), (0.100, 0.152), (0.090, 0.136)], 0.004, metal, 0.0012, y=side * 0.0205)
    body.box((0.100, 0.129), (0.148, 0.153), 0.045, metal, 0.0015)
    body.box((0.115, 0.117), (0.103, 0.149), 0.037, "MI_GunGlass", 0)
    body.pin(0.052, 0.108, 0.005, 0.036, rubber)
    body.pin(0.072, 0.110, 0.005, 0.036, rubber)
    body.tube([(0.1125, 0.0007), (0.1130, 0.0007)], 0.133, "MI_GunReticle", 12)
    body.build(out)

    magazine = Part("W01_Magazine", (0.132, 0, -0.020))
    left, right = [], []
    for i in range(9):                                  # gentle forward curve
        z = 0.000 - i * 0.0185
        bend = 0.045 * (i / 8) ** 2
        left.append((0.104 + bend, z + bend * 0.12))
        right.append((0.162 + bend, z + bend * 0.35))
    magazine.outline(left + right[::-1], 0.022, polymer, 0.002)
    for k in (0.3, 0.7):
        ribs = [(l[0] + (r[0] - l[0]) * (k - 0.03), l[1] + (r[1] - l[1]) * k) for l, r in zip(left[3:], right[3:])]
        ribs += [(l[0] + (r[0] - l[0]) * (k + 0.03), l[1] + (r[1] - l[1]) * k) for l, r in zip(left[3:], right[3:])][::-1]
        magazine.outline(ribs, 0.0242, polymer, 0.0006)
    end_l, end_r = left[-1], right[-1]
    magazine.outline([(end_l[0] - 0.003, end_l[1] + 0.004), (end_r[0] + 0.003, end_r[1] + 0.004),
                      (end_r[0] + 0.004, end_r[1] - 0.008), (end_l[0] - 0.002, end_l[1] - 0.008)], 0.026, polymer, 0.0015)
    magazine.build(out)

    trigger = Part("W01_Trigger", (0.058, 0, 0.002))
    trigger.outline([(0.054, 0.004), (0.062, 0.004), (0.060, -0.008), (0.063, -0.018), (0.059, -0.019), (0.054, -0.008)], 0.007, metal, 0.0008)
    trigger.build(out)

    charging = Part("W01_ChargingHandle", (-0.022, 0, 0.070))
    charging.box((-0.036, -0.022), (0.066, 0.074), 0.048, metal, 0.002)
    charging.build(out)

    socket(out, "Muzzle", (0.575, 0, bore))
    socket(out, "LeftHandIK", (0.270, 0, bore - 0.032))
    socket(out, "OpticMount", (0.080, 0, 0.0865))
    socket(out, "ShellEject", (0.095, -0.017, 0.055), -90)
    socket(out, "Sight", (0.112, 0, 0.133))


# ---------------------------------------------------------------- 12GA
def shotgun():
    out = new_collection("SK_W06_Shotgun")
    metal, polymer, rubber = "MI_GunMetal", "MI_GunPolymer", "MI_GunRubber"
    scale = 0.89 / 1447                                 # the sheet's right view: 1447 px for 89 cm

    def px(*points):
        return [((x - 480) * scale, (292 - y) * scale) for x, y in points]

    def at(x, y):
        return px((x, y))[0]

    bore = at(0, 203)[1]
    tube_z = at(0, 264)[1]

    body = Part("W06_Body")
    body.outline(px((436, 280), (452, 234), (548, 180), (893, 178), (893, 296), (840, 296), (800, 286), (560, 288)), 0.036, metal, 0.006)
    body.outline(px((628, 212), (706, 212), (706, 224), (628, 224)), 0.0375, rubber, 0.0005)
    body.rail(*[at(x, 0)[0] for x in (648, 888)], at(0, 176)[1], metal)
    body.outline(px((544, 184), (546, 146), (566, 132), (590, 138), (606, 156), (640, 156), (640, 184)), 0.022, metal, 0.002)
    body.pin(*at(571, 158), 0.004, 0.026, metal)
    # Grip and trigger guard
    body.outline(px((392, 288), (540, 288), (546, 330), (522, 352), (484, 470), (482, 498), (430, 500), (382, 482),
                    (424, 380), (418, 326), (388, 318)), 0.030, polymer, 0.006)
    for i in range(9):
        y = 366 + i * 13
        shift = i * -4.6
        body.outline(px((436 + shift, y), (508 + shift, y), (506 + shift, y + 6), (434 + shift, y + 6)), 0.0315, rubber, 0.0006)
    body.outline(px((544, 288), (548, 326), (572, 350), (620, 350), (668, 304), (690, 290), (672, 290), (616, 340),
                    (576, 340), (560, 322), (556, 288)), 0.014, metal, 0.0012)
    # Barrel over magazine tube, clamp, cap
    ends = [at(x, 0)[0] for x in (890, 1240, 1405, 1412, 1470, 1481)]
    body.tube([(ends[0], 0.0140), (ends[5], 0.0130)], bore, metal, 32)
    body.tube([(ends[5] - 0.0005, 0.0093), (ends[5] + 0.0004, 0.0093)], bore, rubber)
    body.tube([(ends[0], 0.0150), (ends[2], 0.0150)], tube_z, metal, 32)
    body.tube([(ends[2], 0.0170), (ends[3], 0.0185), (ends[4], 0.0185), (ends[5], 0.0160)], tube_z, metal, 24)
    body.outline(px((1282, 184), (1298, 184), (1300, 312), (1286, 312)), 0.016, metal, 0.002)
    body.outline(px((1390, 178), (1396, 140), (1406, 134), (1428, 134), (1440, 148), (1452, 178)), 0.012, metal, 0.0015)
    # Fore-end with ribs and a lower rail
    body.outline(px((893, 222), (980, 216), (1100, 210), (1240, 218), (1252, 232), (1252, 298), (1238, 302), (893, 300)), 0.046, polymer, 0.009)
    for i in range(13):
        x = 972 + i * 21
        body.outline(px((x, 226), (x + 9, 226), (x + 9, 298), (x, 298)), 0.048, polymer, 0.002)
        body.outline(px((x, 298), (x + 10, 298), (x + 10, 314), (x, 314)), 0.021, metal, 0.0006)
    # Stock: two struts, butt, cheek rest
    body.outline(px((444, 246), (448, 282), (128, 362), (104, 332)), 0.024, metal, 0.005)
    body.outline(px((36, 232), (92, 232), (104, 330), (150, 356), (124, 430), (52, 460)), 0.034, polymer, 0.006)
    body.outline(px((30, 230), (52, 230), (66, 458), (50, 462)), 0.036, rubber, 0.004)
    body.outline(px((132, 224), (392, 194), (402, 208), (330, 262), (290, 302), (210, 320), (160, 300), (136, 270)), 0.040, polymer, 0.006)
    body.outline(px((92, 240), (134, 236), (134, 252), (92, 256)), 0.020, metal, 0.002)
    # Red dot sight
    body.outline(px((684, 172), (684, 118), (784, 118), (784, 172)), 0.028, metal, 0.003)
    sight_z = at(0, 91)[1]
    front, back = at(800, 0)[0], at(672, 0)[0]
    ring(body, back, front, sight_z, 0.0175, 0.0140, metal)
    body.tube([(front - 0.010, 0.0142), (front - 0.009, 0.0142)], sight_z, "MI_GunGlass", 32)
    body.tube([(front - 0.0125, 0.0007), (front - 0.0120, 0.0007)], sight_z, "MI_GunReticle", 12)
    body.pin(at(744, 0)[0], sight_z, 0.0085, 0.010, metal, y=-0.021)
    body.tube([(at(724, 0)[0] - 0.007, 0.0075), (at(724, 0)[0] + 0.007, 0.0075)], sight_z + 0.021, metal, 16)
    # Six spare shells on the left side
    body.box((at(700, 0)[0], at(872, 0)[0]), (at(0, 272)[1], at(0, 226)[1]), 0.004, polymer, 0.001, y=0.0195)
    for i in range(6):
        x = at(716 + i * 28, 0)[0]
        upright(body, x, 0.029, at(0, 276)[1], at(0, 196)[1], 0.0082, "MI_GunShell")
        upright(body, x, 0.029, at(0, 286)[1], at(0, 274)[1], 0.0086, "MI_GunBrass")
    body.build(out)

    bolt = Part("W06_Bolt", (*at(792, 0)[:1], 0, at(0, 208)[1]))
    bolt.outline(px((722, 192), (862, 192), (862, 224), (722, 224)), 0.0385, "MI_GunMetal", 0.003)
    bolt.outline(px((812, 212), (828, 212), (828, 264), (816, 268)), 0.006, metal, 0.001, y=-0.021)
    bolt.build(out)

    trigger = Part("W06_Trigger", (at(588, 0)[0], 0, at(0, 294)[1]))
    trigger.outline(px((578, 288), (598, 288), (592, 306), (600, 326), (590, 328), (578, 306)), 0.007, metal, 0.0008)
    trigger.build(out)

    socket(out, "Muzzle", (ends[5], 0, bore))
    socket(out, "LeftHandIK", (at(1080, 0)[0], 0, at(0, 306)[1]))
    socket(out, "OpticMount", (at(735, 0)[0], 0, at(0, 172)[1]))
    socket(out, "ShellEject", (at(792, 0)[0], -0.020, at(0, 208)[1]), -90)
    socket(out, "Sight", (front - 0.012, 0, sight_z))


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


def upright(part, x, y, z_from, z_to, radius, slot):
    before = set(part.mesh.faces)
    bmesh.ops.create_cone(part.mesh, cap_ends=True, segments=16, radius1=radius, radius2=radius,
                          depth=z_to - z_from, matrix=Matrix.Translation((x, y, (z_from + z_to) / 2)))
    part._paint(before, slot)


# ---------------------------------------------------------------- first-person hands
def limb(mesh, points, radii):
    """A chain of rounded segments. The remesh in soft_part melts them together."""
    points = [Vector(p) for p in points]
    for point, radius in zip(points, radii):
        bmesh.ops.create_icosphere(mesh, subdivisions=2, radius=radius, matrix=Matrix.Translation(point))
    for one, two, r1, r2 in zip(points, points[1:], radii, radii[1:]):
        way = two - one
        turn = way.to_track_quat("Z", "Y").to_matrix().to_4x4()
        bmesh.ops.create_cone(mesh, cap_ends=True, segments=16, radius1=r1, radius2=r2, depth=way.length,
                              matrix=Matrix.Translation((one + two) / 2) @ turn)


def soft_part(collection, name, slot, chains, voxel, triangles):
    mesh = bmesh.new()
    for points, radii in chains:
        limb(mesh, points, radii)
    data = bpy.data.meshes.new(name)
    mesh.to_mesh(data)
    mesh.free()
    draft = bpy.data.objects.new(f"{name}_draft", data)
    collection.objects.link(draft)
    remesh = draft.modifiers.new("Melt", "REMESH")
    remesh.mode, remesh.voxel_size = "VOXEL", voxel
    smooth = draft.modifiers.new("Smooth", "SMOOTH")
    smooth.factor, smooth.iterations = 0.5, 4
    bpy.context.view_layer.update()
    count = sum(len(p.vertices) - 2 for p in draft.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.polygons)
    draft.modifiers.new("Reduce", "DECIMATE").ratio = min(1.0, triangles / count)
    bpy.context.view_layer.update()
    result = bpy.data.meshes.new_from_object(draft.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(draft)
    result.materials.clear()
    result.materials.append(material(slot))
    layer = result.uv_layers.new(name="UVMap")
    for polygon in result.polygons:
        polygon.use_smooth = True
        u, v = [i for i in range(3) if i != max(range(3), key=lambda i: abs(polygon.normal[i]))]
        for loop in polygon.loop_indices:
            co = result.vertices[result.loops[loop].vertex_index].co
            layer.data[loop].uv = (co[u] * 4, co[v] * 4)
    collection.objects.link(bpy.data.objects.new(name, result))


def arms(name, grip_top, grip_bottom, trigger, guard):
    """grip points and trigger: (x, z). guard: (x of the left hand, bottom z, half width)."""
    out = new_collection(name)
    top, bottom = Vector((grip_top[0], 0, grip_top[1])), Vector((grip_bottom[0], 0, grip_bottom[1]))
    glove, sleeve = [], []

    # Right hand: palm behind the grip, three fingers around it, index on the trigger
    for side in (-0.018, -0.030):
        glove.append(([top + Vector((-0.026, side, 0.002)), bottom + Vector((-0.022, side, 0.010))], [0.016, 0.014]))
    for i in range(3):
        c = top.lerp(bottom, 0.18 + i * 0.32)
        glove.append(([c + Vector(p) for p in ((-0.018, -0.033, 0), (0.018, -0.033, 0), (0.033, -0.010, 0), (0.026, 0.019, 0), (0.006, 0.026, 0))],
                      [0.0115, 0.0105, 0.0100, 0.0095, 0.0085]))
    glove.append(([top + Vector((-0.016, -0.034, 0.004)), top + Vector((0.022, -0.030, 0.010)), Vector((trigger[0] + 0.004, -0.010, trigger[1]))],
                  [0.0115, 0.0100, 0.0085]))
    glove.append(([top + Vector(p) for p in ((-0.032, -0.012, 0.004), (-0.020, 0.018, 0.008), (0.018, 0.026, 0.002))], [0.015, 0.012, 0.0095]))
    wrist = top + Vector((-0.062, -0.034, -0.040))
    glove.append(([top + Vector((-0.032, -0.024, -0.010)), wrist], [0.020, 0.027]))
    elbow = top + Vector((-0.290, -0.130, -0.230))
    sleeve.append(([wrist.lerp(elbow, 0.03), wrist.lerp(elbow, 0.10), wrist.lerp(elbow, 0.55), elbow], [0.032, 0.036, 0.043, 0.052]))

    # Left hand: palm under the fore-end, fingers up the right side, thumb up the left
    x, low, half = guard
    for y in (-0.012, 0.004, 0.018):
        glove.append(([(x - 0.045, y, low - 0.015), (x + 0.040, y, low - 0.013)], [0.015, 0.014]))
    for i in range(4):
        at = x - 0.036 + i * 0.0245
        reach = (0.040, 0.046, 0.044, 0.036)[i]
        glove.append(([(at, -0.014, low - 0.014), (at + 0.002, -half - 0.010, low - 0.002), (at + 0.004, -half - 0.011, low + reach * 0.6),
                       (at + 0.004, -half - 0.004, low + reach)], [0.0120, 0.0110, 0.0100, 0.0085]))
    glove.append(([(x - 0.034, 0.016, low - 0.012), (x - 0.018, half + 0.010, low + 0.006), (x + 0.012, half + 0.010, low + 0.032)], [0.0155, 0.0120, 0.0095]))
    wrist = Vector((x - 0.085, 0.022, low - 0.034))
    glove.append(([(x - 0.042, 0.006, low - 0.017), wrist], [0.020, 0.027]))
    elbow = Vector((x - 0.330, 0.170, low - 0.270))
    sleeve.append(([wrist.lerp(elbow, 0.03), wrist.lerp(elbow, 0.10), wrist.lerp(elbow, 0.55), elbow], [0.032, 0.036, 0.043, 0.052]))

    soft_part(out, f"{name}_Gloves", "MI_Glove", glove, 0.0022, 9000)
    soft_part(out, f"{name}_Sleeves", "MI_Sleeve", sleeve, 0.005, 2000)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    m4a1()
    shotgun()
    arms("SM_W01_Arms", (0.010, -0.018), (-0.012, -0.082), (0.058, -0.010), (0.262, 0.0245, 0.0275))
    arms("SM_W06_Arms", (-0.004, -0.026), (-0.024, -0.100), (0.068, -0.012), (0.350, -0.0135, 0.0240))
    os.makedirs(os.path.dirname(BLEND), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(BLEND), compress=True)
    for collection in bpy.data.collections:
        print(collection.name, [o.name for o in collection.objects])


if __name__ == "__main__":
    main()
