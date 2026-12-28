"""Strikepoint, Map 03: the detailed shapes of the Cargo Ship. Used by sp_m03_cargo_ship.py.

Every function returns a Build, in metres, with the module's origin at the world origin.
What players bump into is not here: the simple hulls beside the layout decide that.
"""
import bisect
import math
import os
import random

import bmesh
import bpy

TAU = math.tau
CONTAINER = (6.06, 2.44, 2.59)
TOP = CONTAINER[2] * 2                  # balcony and helipad height
FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Content", "Strikepoint", "UI", "Fonts", "Rajdhani-Bold.ttf")


# ------------------------------------------------------------------ mesh helper
class Build:
    def __init__(self):
        self.verts, self.faces, self.mats, self.names = [], [], [], []

    def put(self, verts, faces, mat):
        if mat not in self.names:
            self.names.append(mat)
        base = len(self.verts)
        self.verts += verts
        self.faces += [tuple(base + i for i in face) for face in faces]
        self.mats += [self.names.index(mat)] * len(faces)

    def box(self, x, y, z, mat):
        v = [(a, b, c) for c in z for b in y for a in x]
        self.put(v, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], mat)

    def block(self, c, s, mat):
        self.box(*[(c[i] - s[i] / 2, c[i] + s[i] / 2) for i in range(3)], mat)

    def prism(self, outline, low, high, mat):
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1]))
        pts = outline if area > 0 else outline[::-1]
        n = len(pts)
        self.put([(x, y, low) for x, y in pts] + [(x, y, high) for x, y in pts],
                 [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], mat)

    def tube(self, p, q, r, mat, n=8, r2=None):
        r2 = r if r2 is None else r2
        d = [q[i] - p[i] for i in range(3)]
        size = math.sqrt(sum(c * c for c in d))
        d = [c / size for c in d]
        up = (0, 0, 1) if abs(d[2]) < 0.9 else (1, 0, 0)
        u = [d[1] * up[2] - d[2] * up[1], d[2] * up[0] - d[0] * up[2], d[0] * up[1] - d[1] * up[0]]
        size = math.sqrt(sum(c * c for c in u))
        u = [c / size for c in u]
        w = [d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0]]
        ring = lambda c, rad: [tuple(c[k] + rad * (math.cos(TAU * i / n) * u[k] + math.sin(TAU * i / n) * w[k]) for k in range(3)) for i in range(n)]
        self.put(ring(p, r) + ring(q, r2),
                 [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(range(n))[::-1], tuple(range(n, 2 * n))], mat)

    def path(self, points, r, mat, n=6):
        for a, b in zip(points, points[1:]):
            self.tube(a, b, r, mat, n)

    def ball(self, c, r, mat, squash=1.0, n=16):
        rows = n // 2
        v = [(c[0] + r * math.sin(math.pi * j / rows) * math.cos(TAU * i / n), c[1] + r * math.sin(math.pi * j / rows) * math.sin(TAU * i / n),
              c[2] + r * squash * math.cos(math.pi * j / rows)) for j in range(rows + 1) for i in range(n)]
        self.put(v, [(j * n + i, (j + 1) * n + i, (j + 1) * n + (i + 1) % n, j * n + (i + 1) % n) for j in range(rows) for i in range(n)], mat)

    def ladder(self, x, y, z0, z1, mat="Yellow", along="y"):
        side = (0, 0.22) if along == "y" else (0.22, 0)
        for s in (-1, 1):
            self.tube((x + s * side[0], y + s * side[1], z0), (x + s * side[0], y + s * side[1], z1), 0.025, mat, 6)
        for i in range(int((z1 - z0) / 0.3)):
            z = z0 + 0.2 + i * 0.3
            self.tube((x - side[0], y - side[1], z), (x + side[0], y + side[1], z), 0.015, mat, 5)

    def rail(self, points, mat="Yellow", height=1.1, gap=1.6):
        """Tube handrail with posts along a line of points."""
        for a, b in zip(points, points[1:]):
            size = math.dist(a, b)
            for z, r in ((height, 0.032), (height * 0.68, 0.02), (height * 0.36, 0.02)):
                self.tube((a[0], a[1], a[2] + z), (b[0], b[1], b[2] + z), r, mat, 8)
            count = max(1, round(size / gap))
            for i in range(count + 1):
                p = [a[k] + (b[k] - a[k]) * i / count for k in range(3)]
                self.tube(p, (p[0], p[1], p[2] + height), 0.03, mat, 8)
                self.block((p[0], p[1], p[2] + 0.01), (0.14, 0.14, 0.02), mat)


def flat_text(text, size):
    """The faces of a line of text, lying flat and centred."""
    curve = bpy.data.curves.new("Text", "FONT")
    curve.body, curve.size, curve.resolution_u = text, size, 3
    curve.align_x, curve.align_y = "CENTER", "CENTER"
    curve.font = bpy.data.fonts.load(FONT, check_existing=True)
    obj = bpy.data.objects.new("Text", curve)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    data = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(obj)
    return data


# ------------------------------------------------------------------ modules
def wave(start, end, pitch=0.278, depth=0.026):
    """Corrugated sheet profile: (position, depth) pairs."""
    pts, x = [], start
    while x < end - 1e-4:
        for f, d in ((0, 0), (0.26, 0), (0.50, depth), (0.76, depth)):
            if x + f * pitch < end:
                pts.append((x + f * pitch, d))
        x += pitch
    return pts + [(end, 0)]


SIDE = wave(-CONTAINER[0] / 2 + 0.16, CONTAINER[0] / 2 - 0.16)


def painted_on(b, text, size, center, height, side):
    """Paints text onto the corrugated side of a container, centred at x = center."""
    data = flat_text(text, size)
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    for x, _ in SIDE:
        cut = (x - center) * -side
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(cut, 0, 0), plane_no=(1, 0, 0))
    xs, ds = zip(*SIDE)
    for v in bm.verts:
        x = center - side * v.co.x
        k = max(0, min(bisect.bisect_right(xs, x) - 1, len(xs) - 2))
        f = (x - xs[k]) / (xs[k + 1] - xs[k])
        v.co.z = 0.005 - (ds[k] + (ds[k + 1] - ds[k]) * f)
    bm.verts.index_update()
    b.put([(center - side * v.co.x, side * (1.198 + v.co.z), height + v.co.y) for v in bm.verts],
          [[v.index for v in f.verts] for f in bm.faces], "Mark")
    bm.free()
    bpy.data.meshes.remove(data)


LOGOS = (("STRIKEPOINT", 0.86), ("VORTEX", 1.15), ("FIRST STRIKE", 0.78), ("", 0))


def container(index):
    """Eight of them: four colours, each with two sets of lettering."""
    mat = f"Box{'ABCD'[index % 4]}"
    L, W, H = CONTAINER
    b = Build()
    x0, x1, y0, y1 = -L / 2, L / 2, -W / 2, W / 2
    for x in (x0, x1 - 0.16):
        for y in (y0, y1 - 0.16):
            b.box((x, x + 0.16), (y, y + 0.16), (0, H), mat)
            for z in (0, H - 0.12):
                b.box((x - 0.006, x + 0.184), (y - 0.006, y + 0.166), (z, z + 0.12), "Steel")
    for y in (y0 + 0.01, y1 - 0.09):
        b.box((x0 + 0.16, x1 - 0.16), (y, y + 0.08), (0.02, 0.18), mat)
        b.box((x0 + 0.16, x1 - 0.16), (y, y + 0.08), (H - 0.10, H - 0.01), mat)
    for x in (x0 + 0.01, x1 - 0.09):
        b.box((x, x + 0.08), (y0 + 0.16, y1 - 0.16), (0.02, 0.18), mat)
        b.box((x, x + 0.08), (y0 + 0.16, y1 - 0.16), (H - 0.13, H - 0.01), mat)

    side = wave(x0 + 0.16, x1 - 0.16)
    n = len(side)
    for sign in (-1, 1):
        v = [(x, sign * (W / 2 - 0.022 - d), z) for z in (0.17, H - 0.09) for x, d in side]
        b.put(v, [(i, i + 1, n + i + 1, n + i) if sign < 0 else (i + 1, i, n + i, n + i + 1) for i in range(n - 1)], mat)
    roof = wave(x0 + 0.09, x1 - 0.09, 0.42, 0.022)
    n = len(roof)
    b.put([(x, y, H - 0.022 - d) for y in (y0 + 0.08, y1 - 0.08) for x, d in roof], [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], mat)
    end = wave(y0 + 0.16, y1 - 0.16)
    n = len(end)
    b.put([(x0 + 0.022 + d, y, z) for z in (0.17, H - 0.12) for y, d in end], [(i + 1, i, n + i, n + i + 1) for i in range(n - 1)], mat)
    # Doors with lock rods
    for s in (-1, 1):
        y = (0.012, W / 2 - 0.165) if s > 0 else (-W / 2 + 0.165, -0.012)
        b.box((x1 - 0.07, x1 - 0.035), y, (0.19, H - 0.14), mat)
        for k in range(3):
            z = 0.32 + k * 0.72
            b.box((x1 - 0.036, x1 - 0.022), (y[0] + 0.07, y[1] - 0.07), (z, z + 0.52), mat)
        for f in (0.26, 0.74):
            yy = y[0] + (y[1] - y[0]) * f
            b.tube((x1 + 0.002, yy, 0.12), (x1 + 0.002, yy, H - 0.08), 0.017, "Steel", 8)
            for z in (0.3, 1.2, 2.2):
                b.block((x1 - 0.006, yy, z), (0.05, 0.10, 0.07), "Steel")
            b.block((x1 + 0.022, yy + 0.13, 1.08), (0.02, 0.32, 0.035), "Steel")
    rng = random.Random(index)
    code = f"STKU {rng.randint(100000, 999999)} {rng.randint(0, 9)}"
    logo, size = LOGOS[(index + index // 4) % 4]
    for s in (-1, 1):
        painted_on(b, code, 0.24, 1.95 * s, 2.28, s)
        if logo:
            painted_on(b, logo, size, 0.0, 1.35, s)
    return b


def rail_module():
    b = Build()
    b.rail([(-2, 0, 0), (2, 0, 0)], "Yellow", 1.1, 2.0)
    b.box((-2, 2), (-0.012, 0.012), (0, 0.12), "Yellow")
    return b


def stairs(run, rise, width=1.3, landing=1.4):
    b = Build()
    count = round(rise / 0.235)
    for i in range(count):
        x, z = run * i / count, rise * (i + 1) / count
        b.box((x, x + run / count + 0.03), (-width / 2 + 0.05, width / 2 - 0.05), (z - 0.045, z), "Steel")
        b.box((x, x + 0.03), (-width / 2 + 0.05, width / 2 - 0.05), (z - 0.05, z + 0.003), "Yellow")
    for s in (-1, 1):
        y = s * width / 2
        b.put([(0, y - 0.03, -0.0), (0.32, y - 0.03, 0), (run, y - 0.03, rise - 0.26), (run, y - 0.03, rise), (0, y - 0.03, 0.06),
               (0, y + 0.03, -0.0), (0.32, y + 0.03, 0), (run, y + 0.03, rise - 0.26), (run, y + 0.03, rise), (0, y + 0.03, 0.06)],
              [(0, 1, 2, 3, 4), (9, 8, 7, 6, 5), (0, 5, 6, 1), (1, 6, 7, 2), (2, 7, 8, 3), (3, 8, 9, 4), (4, 9, 5, 0)], "Yellow")
        b.tube((0.05, y, 0.98), (run, y, rise + 1.0), 0.026, "Yellow")
        b.tube((0.05, y, 0.52), (run, y, rise + 0.54), 0.018, "Yellow")
        for i in range(int(run / 1.05) + 1):
            x = 0.05 + i * (run - 0.05) / int(run / 1.05)
            b.tube((x, y, rise * x / run), (x, y, rise * x / run + 1.0), 0.024, "Yellow")
        for x in (run + 0.08, run + landing - 0.06):
            b.tube((x, y * 0.92, 0), (x, y * 0.92, rise), 0.05, "Yellow")
        b.tube((run + 0.08, y * 0.92, 0.1), (run + landing - 0.06, y * 0.92, rise - 0.2), 0.022, "Yellow")
    b.box((run, run + landing), (-width / 2, width / 2), (rise - 0.09, rise), "Steel")
    b.box((run, run + landing), (-width / 2 - 0.01, width / 2 + 0.01), (rise - 0.16, rise - 0.05), "Yellow")
    return b


def crate():
    b = Build()
    b.box((-0.45, 0.45), (-0.45, 0.45), (0.12, 0.83), "Wood")
    for i in range(5):
        z = 0.12 + i * 0.145
        for s in (-1, 1):
            b.box((-0.47, 0.47), (s * 0.465 - 0.012, s * 0.465 + 0.012), (z + 0.006, z + 0.137), "Wood")
            b.box((s * 0.465 - 0.012, s * 0.465 + 0.012), (-0.47, 0.47), (z + 0.006, z + 0.137), "Wood")
        b.box((-0.48, 0.48), (-0.48 + i * 0.194, -0.48 + i * 0.194 + 0.184), (0.825, 0.85), "Wood")
    for x in (-0.43, 0.43):
        for s in (-1, 1):
            b.box((x - 0.05, x + 0.05), (s * 0.487 - 0.012, s * 0.487 + 0.012), (0.12, 0.83), "Wood")
            b.box((s * 0.487 - 0.012, s * 0.487 + 0.012), (x - 0.05, x + 0.05), (0.12, 0.83), "Wood")
        b.box((x - 0.06, x + 0.06), (-0.48, 0.48), (0, 0.12), "Wood")
    return b


def crane():
    b = Build()
    b.tube((0, 0, 0), (0, 0, 0.5), 1.55, "Yellow", 40, 1.3)
    b.tube((0, 0, 0.5), (0, 0, 13.2), 1.18, "Yellow", 40)
    for z in (4.6, 9.0):
        b.tube((0, 0, z), (0, 0, z + 0.14), 1.27, "Yellow", 40)
    b.tube((0, 0, 13.2), (0, 0, 13.65), 1.2, "Yellow", 40, 1.6)
    b.tube((0, 0, 13.65), (0, 0, 14.0), 1.62, "Steel", 40)
    b.ladder(0, -1.4, 0.3, 13.4)
    for z in range(3, 13, 1):
        ring = [(0.45 * math.cos(t), -1.42 - 0.62 * math.sin(t), z) for t in [math.pi * i / 8 for i in range(9)]]
        b.path(ring, 0.015, "Yellow", 5)
    # Machinery house
    b.box((-2.0, 1.7), (-1.45, 1.45), (14.0, 16.5), "Yellow")
    b.box((-2.05, 1.75), (-1.5, 1.5), (16.5, 16.62), "Yellow")
    for i in range(7):
        b.box((-1.7, -0.5), (-1.49, -1.45), (14.5 + i * 0.2, 14.58 + i * 0.2), "Black")
        b.box((-1.7, -0.5), (1.45, 1.49), (14.5 + i * 0.2, 14.58 + i * 0.2), "Black")
    b.box((-0.1, 0.65), (-1.48, -1.45), (14.1, 16.0), "Yellow")
    b.rail([(-2, -1.4, 16.62), (-2, 1.4, 16.62), (0.4, 1.4, 16.62)], "Yellow", 0.95, 1.2)
    # Operator cab, glass on three sides
    b.box((1.75, 3.1), (-1.95, -0.62), (13.9, 14.05), "Yellow")
    b.box((1.75, 3.1), (-1.95, -0.62), (15.9, 16.05), "Yellow")
    b.box((1.82, 3.0), (-1.86, -0.72), (14.05, 15.9), "Glass")
    for x in (1.8, 3.05):
        for y in (-1.9, -0.67):
            b.block((x, y, 14.97), (0.08, 0.08, 1.9), "Yellow")
    # Twin-chord lattice jib
    chords = [(-0.45, 14.65), (0.45, 14.65), (-0.45, 15.55), (0.45, 15.55)]
    for y, z in chords:
        b.box((1.7, 17.0), (y - 0.075, y + 0.075), (z - 0.075, z + 0.075), "Yellow")
    steps = 14
    for i in range(steps):
        x, x2 = 1.7 + 15.3 * i / steps, 1.7 + 15.3 * (i + 1) / steps
        lo, hi = (14.65, 15.55) if i % 2 else (15.55, 14.65)
        for y in (-0.45, 0.45):
            b.tube((x, y, lo), (x2, y, hi), 0.042, "Yellow")
        for z in (14.65, 15.55):
            b.tube((x, -0.45 if i % 2 else 0.45, z), (x2, 0.45 if i % 2 else -0.45, z), 0.032, "Yellow")
    b.box((16.7, 17.2), (-0.6, 0.6), (14.5, 15.75), "Yellow")
    b.tube((16.9, -0.35, 15.9), (16.9, 0.35, 15.9), 0.32, "Steel", 20)
    # Mast and stays
    for y in (-1.0, 1.0):
        b.tube((-0.4, y, 16.6), (-1.0, y * 0.35, 20.2), 0.12, "Yellow", 10)
        b.tube((-1.9, y, 16.6), (-1.0, y * 0.35, 20.2), 0.09, "Yellow", 10)
        b.tube((-1.0, y * 0.4, 20.1), (16.6, y * 0.4, 15.8), 0.022, "Cable", 6)
        b.tube((-1.0, y * 0.4, 20.1), (9.5, y * 0.4, 15.65), 0.022, "Cable", 6)
    b.block((-1.0, 0, 20.2), (0.5, 1.0, 0.35), "Yellow")
    # Hook block
    for x in (16.28, 16.52):
        for y in (-0.12, 0.12):
            b.tube((x, y, 11.8), (x, y, 14.7), 0.014, "Cable", 5)
    b.block((16.4, 0, 11.6), (0.5, 0.34, 0.62), "Yellow")
    b.block((16.4, 0, 11.6), (0.52, 0.36, 0.14), "Black")
    b.path([(16.4 + 0.2 * math.sin(t), 0, 11.0 - 0.2 * math.cos(t)) for t in [-0.2 + i * 0.5 for i in range(9)]], 0.05, "Steel", 8)
    b.tube((16.4, 0, 11.0), (16.4, 0, 11.35), 0.05, "Steel")
    return b


def bridge_base():
    b = Build()
    h = TOP
    for x in ((-6, -5.7), (5.7, 6)):
        for y in ((-9, -4.8), (-3.2, 3.2), (4.8, 9)):
            b.box(x, y, (0, h - 0.3), "White")
        for y in ((-4.8, -3.2), (3.2, 4.8)):
            b.box(x, y, (2.4, h - 0.3), "White")
    for y in ((-9, -8.7), (8.7, 9)):
        b.box((-5.7, -0.8), y, (0, h - 0.3), "White")
        b.box((0.8, 5.7), y, (0, h - 0.3), "White")
        b.box((-0.8, 0.8), y, (2.4, h - 0.3), "White")
    b.box((-0.15, 0.15), (-5.5, 5.5), (0, h - 0.3), "Grey")
    b.box((-6, 6), (-9, 9), (h - 0.3, h), "Deck")
    b.box((-6.05, 6.05), (-9.05, 9.05), (h - 0.26, h - 0.06), "White")
    b.box((-6.02, 6.02), (-9.02, 9.02), (0, 0.22), "Grey")
    for s in (-1, 1):                       # door frames, portholes, pipes, lamps
        for y in (-4, 4):
            for dy in (-0.84, 0.84):
                b.block((s * 6.0, y + dy, 1.2), (0.12, 0.1, 2.4), "Grey")
            b.block((s * 6.0, y, 2.45), (0.12, 1.78, 0.1), "Grey")
            b.block((s * 6.08, y, 2.75), (0.2, 0.34, 0.14), "Black")
        for y in (-7.6, -6.2, -2.0, -0.7, 0.7, 2.0, 6.2, 7.6):
            for z in (3.75,):
                b.tube((s * 5.98, y, z), (s * 6.05, y, z), 0.27, "Steel", 24)
                b.tube((s * 6.0, y, z), (s * 6.06, y, z), 0.20, "Glass", 24)
        for x in (-4.6, -3.0, 3.0, 4.6):
            for z in (1.6, 3.75):
                b.tube((x, s * 8.98, z), (x, s * 9.05, z), 0.27, "Steel", 24)
                b.tube((x, s * 9.0, z), (x, s * 9.06, z), 0.20, "Glass", 24)
        for x in (-5.4, -5.15, 5.4):
            b.tube((x, s * 9.08, 0), (x, s * 9.08, h - 0.3), 0.05, "White", 10)
        b.tube((1.4, s * 9.03, 1.5), (1.4, s * 9.10, 1.5), 0.36, "Orange", 24)
        b.tube((1.4, s * 9.04, 1.5), (1.4, s * 9.11, 1.5), 0.20, "White", 24)
        b.block((2.1, s * 9.1, 1.1), (0.55, 0.22, 0.8), "Red")
    # Balcony rails leave the stair and helipad openings free
    b.rail([(5.9, -8.9, h), (5.9, 8.9, h)], "White")
    b.rail([(-3.0, 8.9, h), (-1.1 + 7, 8.9, h)], "White")
    b.rail([(-5.9, -8.9, h), (3.0, -8.9, h)], "White")
    b.rail([(-5.9, 1.7, h), (-5.9, 8.9, h)], "White")
    b.rail([(-5.9, -8.9, h), (-5.9, -1.7, h)], "White")
    return b


def bridge_tower():
    b = Build()
    b.box((-3.5, 3.5), (-6, 6), (0, 9), "White")
    for floor in range(3):                 # three accommodation decks
        z = floor * 3.0
        b.box((-3.62, 3.62), (-6.12, 6.12), (z + 2.86, z + 3.0), "White")
        for s in (-1, 1):
            for i in range(7):
                y = -4.8 + i * 1.6
                b.block((s * 3.5, y, z + 1.65), (0.08, 0.86, 0.98), "Steel")
                b.block((s * 3.52, y, z + 1.65), (0.08, 0.70, 0.82), "Glass")
            for x in (-2.2, 0.0, 2.2):
                b.block((x, s * 6.0, z + 1.65), (0.86, 0.08, 0.98), "Steel")
                b.block((x, s * 6.02, z + 1.65), (0.70, 0.08, 0.82), "Glass")
    for x, y in ((3.6, 5.6), (3.6, -5.6), (-3.6, 5.6)):
        b.tube((x, y, 0), (x, y, 9), 0.06, "White", 10)
    # Wheelhouse with a raked window band and open wings
    b.box((-1.5, 3.8), (-11, 11), (9.0, 9.25), "White")
    b.box((-1.5, 3.9), (-7.0, 7.0), (9.25, 10.05), "White")
    b.put([(-1.4, -6.8, 10.05), (3.7, -6.8, 10.05), (4.15, -6.95, 11.35), (-1.4, -6.95, 11.35),
           (-1.4, 6.8, 10.05), (3.7, 6.8, 10.05), (4.15, 6.95, 11.35), (-1.4, 6.95, 11.35)],
          [(0, 1, 2, 3), (7, 6, 5, 4), (1, 5, 6, 2), (4, 0, 3, 7)], "Glass")
    for i in range(12):
        y = -6.85 + i * 13.7 / 11
        b.tube((3.75, y, 10.0), (4.2, y * 1.015, 11.4), 0.055, "White", 6)
    for s in (-1, 1):
        for x in (-1.3, 0.3, 1.9):
            b.tube((x, s * 6.85, 10.0), (x + 0.12, s * 7.0, 11.4), 0.055, "White", 6)
    b.box((-1.8, 4.5), (-7.4, 7.4), (11.35, 11.62), "White")
    for s in (-1, 1):
        b.box((3.68, 3.8), (min(s * 7, s * 11), max(s * 7, s * 11)), (9.25, 10.35), "White")
        b.box((-1.5, -1.38), (min(s * 7, s * 11), max(s * 7, s * 11)), (9.25, 10.35), "White")
        b.box((-1.5, 3.8), (min(s * 10.9, s * 11), max(s * 10.9, s * 11)), (9.25, 10.35), "White")
        for x in (-1.0, 3.2):
            b.tube((x, s * 6.0, 6.2), (x, s * 10.4, 9.0), 0.10, "White", 10)
        b.tube((3.2, s * 10.2, 10.35), (3.2, s * 10.2, 10.75), 0.05, "Grey", 8)
        b.tube((3.0, s * 10.2, 10.9), (3.5, s * 10.2, 10.9), 0.24, "Grey", 18)
        # Lifeboat on davits over the balcony
        b.ball((0.2, s * 7.6, 3.3), 0.95, "Orange", 1.0, 20)
        for v in range(len(b.verts) - 11 * 20, len(b.verts)):
            x, y, z = b.verts[v]
            b.verts[v] = (0.2 + (x - 0.2) * 2.6, y, z)
        b.box((-0.7, 0.9), (s * 7.6 - 0.45, s * 7.6 + 0.45), (4.05, 4.45), "Orange")
        b.box((-0.72, 0.92), (s * 7.6 - 0.47, s * 7.6 + 0.47), (4.15, 4.33), "Glass")
        for x in (-1.7, 2.1):
            b.path([(x, s * 6.1, 1.0), (x, s * 6.6, 4.9), (x, s * 7.6, 5.2)], 0.09, "White", 8)
            b.tube((x, s * 7.6, 5.2), (x, s * 7.6, 3.9), 0.02, "Cable", 5)
    b.rail([(4.4, -7.3, 11.62), (4.4, 7.3, 11.62), (-1.7, 7.3, 11.62)], "White", 1.0)
    b.rail([(4.4, -7.3, 11.62), (-1.7, -7.3, 11.62)], "White", 1.0)
    # Funnel
    b.prism([(-3.5, -1.8), (-1.9, -1.8), (-1.4, -1.0), (-1.4, 1.0), (-1.9, 1.8), (-3.5, 1.8)], 9, 14.5, "Funnel")
    b.prism([(-3.53, -1.83), (-1.88, -1.83), (-1.37, -1.02), (-1.37, 1.02), (-1.88, 1.83), (-3.53, 1.83)], 12.2, 13.1, "Mark")
    b.prism([(-3.53, -1.83), (-1.88, -1.83), (-1.37, -1.02), (-1.37, 1.02), (-1.88, 1.83), (-3.53, 1.83)], 14.2, 14.55, "Black")
    for y in (-0.9, 0, 0.9):
        b.tube((-2.5, y, 14.4), (-2.6, y, 15.5), 0.24, "Black", 16)
    # Radar mast, domes and aerials
    for y in (-0.5, 0.5):
        b.tube((1.6, y, 11.6), (1.3, y * 0.4, 18.2), 0.09, "White", 10)
    b.tube((0.1, 0, 11.6), (1.3, 0, 17.0), 0.08, "White", 10)
    for z in (13.4, 14.9, 16.4):
        b.box((0.7, 2.0), (-1.3, 1.3), (z, z + 0.06), "White")
    b.block((1.5, 0, 14.0), (0.4, 0.4, 0.5), "White")
    b.block((1.5, 0, 14.4), (0.22, 2.9, 0.26), "White")
    b.block((1.5, 0, 15.8), (0.18, 1.9, 0.22), "White")
    b.tube((1.3, 0, 18.0), (1.3, 0, 21.0), 0.03, "White", 6)
    for x, y, r in ((0.2, 5.4, 0.75), (0.2, -5.2, 0.55), (2.7, 3.3, 0.36)):
        b.tube((x, y, 11.6), (x, y, 12.4), 0.14, "White", 10)
        b.ball((x, y, 12.4 + r * 0.8), r, "White", 1.05, 24)
    for x, y, z in ((3.6, -6.4, 17), (-1.2, 6.6, 18), (3.4, 6.3, 16)):
        b.tube((x, y, 11.6), (x, y, z), 0.022, "White", 6)
    return b


def octagon(radius):
    corner = radius / math.cos(math.pi / 8)
    return [(corner * math.cos(math.pi / 8 + i * math.pi / 4), corner * math.sin(math.pi / 8 + i * math.pi / 4)) for i in range(8)]


def ring(b, r0, r1, z, mat, n=72):
    v = [(r * math.cos(TAU * i / n), r * math.sin(TAU * i / n), z) for r in (r0, r1) for i in range(n)]
    b.put(v, [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)], mat)


def helipad():
    b = Build()
    b.prism(octagon(7), TOP - 0.3, TOP, "Green")
    b.prism(octagon(7.02), TOP - 0.34, TOP - 0.08, "Grey")
    z = TOP + 0.006
    ring(b, 4.1, 4.5, z, "Line")
    ring(b, 6.35, 6.5, z, "Mark")
    for y in (-1.0, 1.0):
        b.put([(-1.6, y - 0.24, z), (1.6, y - 0.24, z), (1.6, y + 0.24, z), (-1.6, y + 0.24, z)], [(0, 1, 2, 3)], "Mark")
    b.put([(-0.24, -0.77, z), (0.24, -0.77, z), (0.24, 0.77, z), (-0.24, 0.77, z)], [(0, 1, 2, 3)], "Mark")
    pts = octagon(7)
    out = octagon(8.2)
    for i in range(8):
        p, q, r, s = pts[i], pts[(i + 1) % 8], out[i], out[(i + 1) % 8]
        if i == 7:
            continue                        # catwalk side
        b.tube((*r, TOP - 0.05), (*s, TOP - 0.05), 0.035, "Grey", 6)
        for k in range(13):
            f = k / 12
            b.tube((p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f, TOP - 0.22), (r[0] + (s[0] - r[0]) * f, r[1] + (s[1] - r[1]) * f, TOP - 0.05), 0.012, "Grey", 4)
        for k in range(1, 6):
            f = k / 6
            a = [p[j] + (r[j] - p[j]) * f for j in (0, 1)]
            c = [q[j] + (s[j] - q[j]) * f for j in (0, 1)]
            b.tube((*a, TOP - 0.22 + 0.17 * f), (*c, TOP - 0.22 + 0.17 * f), 0.01, "Grey", 4)
        b.ball((p[0] * 0.97, p[1] * 0.97, TOP + 0.05), 0.09, "Glass", 1, 10)
    b.box((7, 9), (-1.5, 1.5), (TOP - 0.3, TOP), "Deck")
    for s in (-1, 1):
        b.rail([(7.0, s * 1.45, TOP), (9.0, s * 1.45, TOP)], "White")
    for x in (-4, 4):
        for y in (-4, 4):
            b.tube((x, y, 0), (x, y, TOP - 0.3), 0.28, "Grey", 20)
            b.block((x, y, 0.04), (1.0, 1.0, 0.08), "Grey")
            for dx, dy in ((1, 0), (0, 1)):
                b.tube((x, y, 3.0), (x - math.copysign(2.0 * dx, x), y - math.copysign(2.0 * dy, y), TOP - 0.35), 0.09, "Grey", 10)
    for x in (-4, 0, 4):
        b.box((x - 0.12, x + 0.12), (-6, 6), (TOP - 0.62, TOP - 0.3), "Grey")
    return b


def breakwater():
    b = Build()
    for y in ((-9.5, -1.5), (1.5, 9.5)):
        b.box((-0.05, 0.05), y, (0, 2.6), "White")
        b.box((-0.12, 0.12), y, (2.54, 2.64), "White")
        for i in range(6):
            yy = y[0] + 0.4 + i * 1.44
            b.put([(-0.05, yy - 0.03, 2.5), (-1.0, yy - 0.03, 0), (-0.05, yy - 0.03, 0), (-0.05, yy + 0.03, 2.5), (-1.0, yy + 0.03, 0), (-0.05, yy + 0.03, 0)],
                  [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1)], "White")
    return b


def winch():
    b = Build()
    b.box((-1.0, 1.0), (-1.4, 1.4), (0, 0.22), "Grey")
    b.tube((0, -1.25, 0.85), (0, 1.25, 0.85), 0.13, "Steel", 16)
    b.tube((0, -0.5, 0.85), (0, 0.65, 0.85), 0.42, "Rope", 32)
    for i in range(12):
        y = -0.45 + i * 0.096
        b.tube((0, y, 0.85), (0, y + 0.07, 0.85), 0.455, "Rope", 28)
    for y in (-0.6, 0.7):
        b.tube((0, y, 0.85), (0, y + 0.06, 0.85), 0.68, "Grey", 32)
    b.box((-0.5, 0.5), (0.85, 1.3), (0.2, 1.35), "Grey")
    b.tube((0.45, 1.05, 0.6), (1.0, 1.05, 0.6), 0.2, "Grey", 16)
    b.box((-0.32, 0.32), (-0.98, -0.78), (0.2, 1.1), "Grey")
    b.tube((0, -1.4, 0.85), (0, -1.05, 0.85), 0.24, "Steel", 20, 0.17)
    b.tube((-0.7, 0.75, 0.2), (-0.7, 0.75, 1.3), 0.03, "Steel", 6)
    return b


def foremast():
    b = Build()
    b.tube((0, 0, 0), (0, 0, 7.5), 0.36, "White", 28, 0.27)
    b.tube((0, 0, 7.5), (0, 0, 12), 0.18, "White", 20, 0.10)
    b.tube((0, 0, 7.4), (0, 0, 7.5), 0.75, "White", 24)
    b.rail([(0.7 * math.cos(TAU * i / 8), 0.7 * math.sin(TAU * i / 8), 7.5) for i in range(9)], "White", 0.9, 0.6)
    b.tube((0, -1.6, 9.1), (0, 1.6, 9.1), 0.06, "White", 10)
    b.ladder(-0.42, 0, 0.2, 7.4, "White")
    for z in (8.4, 9.4, 11.0):
        b.tube((0.12, 0, z), (0.42, 0, z), 0.04, "White", 6)
        b.tube((0.42, 0, z - 0.12), (0.42, 0, z + 0.14), 0.11, "Black", 12)
    for s in (-1, 1):
        b.tube((0, s * 1.5, 9.1), (-3.5, s * 3.2, 0.1), 0.014, "Cable", 5)
        b.block((0, s * 1.5, 8.9), (0.3, 0.3, 0.3), "Black")
    return b


# ------------------------------------------------------------------ hull
def outline(t, count=90):
    """Port half of the hull, stern to bow, at depth t (0 = deck, 1 = waterline)."""
    end, start = 60.0 - 5.5 * t, 36.0 - 20.0 * t
    p, q = 2.6 - 0.5 * t, 1.6 - 0.42 * t
    width = 13.0 - 0.35 * t * t
    pts = []
    for i in range(24):
        x = -55.0 + (start + 55.0) * i / 24
        squeeze = 1 - 0.10 * t * max(0, (-40 - x) / 15) ** 2
        pts.append((x, width * squeeze))
    for i in range(count + 1):
        f = math.sin(math.pi / 2 * i / count)
        pts.append((start + (end - start) * f, width * max(1 - f ** p, 0.0) ** (1 / q)))
    return pts


def ship_name(b):
    for text, size, spots in (("STRIKEPOINT", 7.4, [("side", -1), ("side", 1)]), ("STRIKEPOINT", 1.4, [("stern", 0)])):
        data = flat_text(text, size)
        for place, s in spots:
            if place == "side":
                verts = [(-4 - s * v.co.x, s * 13.04, -4.6 + v.co.y) for v in data.vertices]
            else:
                verts = [(-55.04, -v.co.x, -2.4 + v.co.y) for v in data.vertices]
            b.put(verts, [tuple(p.vertices) for p in data.polygons], "Mark")
        bpy.data.meshes.remove(data)


def hull():
    b = Build()
    levels = [0, 0.03, 0.06, 0.2, 0.35, 0.5, 0.62, 0.74, 0.82, 0.86, 0.861, 0.9, 1.0, 1.3]
    rows = [outline(min(t, 1.0)) for t in levels]
    n = len(rows[0])
    for s in (-1, 1):
        for j in range(len(levels) - 1):
            mat = "Hull" if levels[j] < 0.859 else "Mark" if levels[j] < 0.8605 else "Red"
            z0, z1 = -10 * levels[j], -10 * levels[j + 1]
            v = [(x, s * y, z0) for x, y in rows[j]] + [(x, s * y, z1) for x, y in rows[j + 1]]
            b.put(v, [(i, n + i, n + i + 1, i + 1) if s < 0 else (i + 1, n + i + 1, n + i, i) for i in range(n - 1)], mat)
    for j in range(len(levels) - 1):       # transom
        z0, z1, y0, y1 = -10 * levels[j], -10 * levels[j + 1], rows[j][0][1], rows[j + 1][0][1]
        b.put([(-55, -y0, z0), (-55, y0, z0), (-55, y1, z1), (-55, -y1, z1)], [(0, 1, 2, 3)], "Hull" if levels[j] < 0.859 else "Red")
    top = outline(0)
    full = [(x, y) for x, y in top] + [(x, -y) for x, y in top[::-1][1:]]
    b.put([(x, y, 0) for x, y in full], [tuple(range(len(full)))[::-1]], "Deck")
    # Fender strake along the side, bulwark around the bow
    for s in (-1, 1):
        for i in range(n - 1):
            (x0, y0), (x1, y1) = top[i], top[i + 1]
            b.put([(x0, s * y0, 0.03), (x1, s * y1, 0.03), (x1, s * (y1 + 0.07), 0.03), (x0, s * (y0 + 0.07), 0.03),
                   (x0, s * y0, -0.28), (x1, s * y1, -0.28), (x1, s * (y1 + 0.07), -0.28), (x0, s * (y0 + 0.07), -0.28)],
                  [(0, 1, 2, 3), (7, 6, 5, 4), (3, 2, 6, 7)] if s > 0 else [(3, 2, 1, 0), (4, 5, 6, 7), (7, 6, 2, 3)], "Hull")
            if x0 > 44:
                lift = 1.35 * min((x0 - 44) / 2.5, 1), 1.35 * min((x1 - 44) / 2.5, 1)
                k = 0.035
                b.put([(x0, s * y0, 0), (x1, s * y1, 0), (x1 + lift[1] * k, s * y1 * 1.02, lift[1]), (x0 + lift[0] * k, s * y0 * 1.02, lift[0]),
                       (x0 - 0.05, s * (y0 - 0.06), 0), (x1 - 0.05, s * (y1 - 0.06), 0), (x1 - 0.05, s * (y1 * 1.02 - 0.06), lift[1]), (x0 - 0.05, s * (y0 * 1.02 - 0.06), lift[0])],
                      [(0, 1, 2, 3), (7, 6, 5, 4), (3, 2, 6, 7)] if s < 0 else [(3, 2, 1, 0), (4, 5, 6, 7), (7, 6, 2, 3)], "Hull")
                b.tube((x0, s * y0 * 1.02, lift[0]), (x1, s * y1 * 1.02, lift[1]), 0.06, "White", 8)
    # Anchors in their pockets
    for s in (-1, 1):
        x, y = 50.6, 8.95
        b.tube((x, s * (y - 0.6), -3.1), (x + 0.10, s * (y + 0.42), -3.25), 0.55, "Black", 20)
        b.tube((x + 0.1, s * (y + 0.30), -3.0), (x - 0.1, s * (y - 0.12), -5.0), 0.13, "Black", 10)
        b.path([(x - 0.85, s * (y - 0.02), -4.1), (x - 0.4, s * (y - 0.12), -5.0), (x + 0.25, s * (y - 0.12), -5.0), (x + 0.75, s * (y - 0.1), -4.1)], 0.17, "Black", 8)
    ship_name(b)
    return b


def deck_details():
    b = Build()
    for s in (-1, 1):
        for y, r in ((12.45, 0.07), (12.25, 0.05)):     # fire main and cable pipe
            b.tube((-30, s * y, 0.22), (39, s * y, 0.22), r, "Red" if r > 0.06 else "Grey", 24)
        for x in range(-30, 40, 3):
            b.box((x - 0.05, x + 0.05), (s * 12.35 - 0.22, s * 12.35 + 0.22), (0, 0.17), "Grey")
        for x in (-51, -47, -31.5, 38.6, 47.6):         # bollards
            y = 11.3 if x < 40 else 8.0
            b.box((x - 0.75, x + 0.75), (s * y - 0.32, s * y + 0.32), (0, 0.06), "Black")
            for dx in (-0.42, 0.42):
                b.tube((x + dx, s * y, 0), (x + dx, s * y, 0.72), 0.19, "Black", 18)
                b.tube((x + dx, s * y, 0.72), (x + dx, s * y, 0.79), 0.25, "Black", 18)
        for x in (-13.5, 5.0, 14.2, 32.7):              # mushroom vents
            b.tube((x, s * 2.3, 0), (x, s * 2.3, 0.85), 0.2, "White", 18)
            b.tube((x, s * 2.3, 0.85), (x, s * 2.3, 1.1), 0.38, "White", 20, 0.2)
    return b


def sea():
    """Rings that get wider with distance, so the waves are fine near the ship and cost little far out."""
    b = Build()
    count, radii = 128, [0.0]
    step = 1.2
    while radii[-1] < 9000:
        radii.append(radii[-1] + step)
        step *= 1.0 if radii[-1] < 70 else 1.09
    v = [(r * math.cos(TAU * i / count), r * math.sin(TAU * i / count), 0) for r in radii[1:] for i in range(count)]
    faces = [(j * count + i, (j + 1) * count + i, (j + 1) * count + (i + 1) % count, j * count + (i + 1) % count)
             for j in range(len(radii) - 2) for i in range(count)]
    b.put(v + [(0, 0, 0)], faces + [(len(v), i, (i + 1) % count) for i in range(count)], "Sea")
    return b


def sky():
    """The inside of a half ball, a little below the horizon."""
    b = Build()
    count, rows, radius = 48, 14, 9500.0
    v = [(radius * math.cos(a) * math.cos(TAU * i / count), radius * math.cos(a) * math.sin(TAU * i / count), radius * math.sin(a))
         for a in [-0.12 + (math.pi / 2 + 0.115) * j / rows for j in range(rows + 1)] for i in range(count)]
    b.put(v, [(j * count + (i + 1) % count, j * count + i, (j + 1) * count + i, (j + 1) * count + (i + 1) % count)
              for j in range(rows) for i in range(count)], "Sky")
    return b


def modules():
    """Detailed version of each level module: name -> (geometry, bevel width)."""
    builders = {f"Container20_{c}": (container(i), 0) for i, c in enumerate("ABCDEFGH")}
    builders |= {"Rail4m": (rail_module(), 0), "StairsLow": (stairs(3.2, CONTAINER[2]), 0), "StairsHigh": (stairs(6.4, TOP), 0),
                 "Crate": (crate(), 0.006), "DeckCrane": (crane(), 0), "BridgeBase": (bridge_base(), 0),
                 "BridgeTower": (bridge_tower(), 0), "Helipad": (helipad(), 0), "Breakwater": (breakwater(), 0.01),
                 "Winch": (winch(), 0.012), "Foremast": (foremast(), 0), "Hull": (hull(), 0), "DeckDetails": (deck_details(), 0),
                 "Sea": (sea(), 0), "Sky": (sky(), 0)}
    return builders
