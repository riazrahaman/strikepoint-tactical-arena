"""Strikepoint, Map 01: Abandoned City. Builds every module and the layout.

Run inside Blender with SourceArt/M01/M01_AbandonedCity.blend open:
  python SourceArt/Scripts/sp_blender.py SourceArt/M01/M01_AbandonedCity.blend sp_m01_abandoned_city.py
Metres. X is north, Y is west, the main street runs along X. The arena is 120 x 100.
"""
import math
import os
import random
import sys

try:
    HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:                       # run from Blender's text editor
    import bpy
    HERE = os.path.join(os.path.dirname(bpy.data.filepath), "..", "..", "Scripts")
sys.path.insert(0, HERE)
import sp_city_model as city                                    # noqa: E402
from sp_city_model import Side, chunk, loft                     # noqa: E402
from sp_city_surfaces import COLORS                             # noqa: E402
from sp_map_kit import Map                                      # noqa: E402

TAU = math.tau
X, Y = 60, 50                           # half size of the arena
CANAL = (-60, -12, -50, -28)
WATER = -2.6
DECK = 6.6                              # elevated highway
RAILS = 8.4                             # railway viaduct

CONCRETE = {"kind": "piers", "wall": "ConcreteDark", "trim": "Concrete", "glass": "DirtyGlass", "bar": "Rusted"}
FLATS = {"kind": "punched", "wall": "Concrete", "trim": "ConcreteDark", "glass": "DirtyGlass", "bar": "Rusted", "shop": True}
DECO = {"kind": "punched", "wall": "Plaster", "trim": "Concrete", "glass": "DirtyGlass", "bar": "Rusted", "shop": True}
BRICK = {"kind": "punched", "wall": "Brick", "trim": "Concrete", "glass": "DirtyGlass", "bar": "Rusted", "shop": True}
BROWN = {"kind": "piers", "wall": "BrickBrown", "trim": "BrickBrown", "glass": "DirtyGlass", "bar": "Rusted"}
OFFICE = {"kind": "ribbon", "wall": "Plaster", "trim": "ConcreteDark", "glass": "DirtyGlass", "bar": "Rusted"}


def corner_gone(i0, j0, size, depth, floors):
    """Cells missing around the corner (i0, j0): more of them higher up."""
    def gone(i, j, k):
        return abs(i - i0) + abs(j - j0) < size * (k - (floors - depth) + 1) / depth
    return gone


def grow(module, nx, ny, floors, seed, amount=9, bay=3.6, h=3.4):
    rng = random.Random(seed)
    a, b = nx * bay / 2, ny * bay / 2
    for corner, out, size in (((-a, -b, 0), (0, -1), 2 * a), ((a, -b, 0), (1, 0), 2 * b), ((a, b, 0), (0, 1), 2 * a), ((-a, b, 0), (-1, 0), 2 * b)):
        city.ivy(module, Side(corner, out), size, 4, floors * h * 0.8, rng, amount)


# ------------------------------------------------------------------ the ground
def ground(world):
    road = world.module("Road")
    road.box((-X - 40, X + 40), (-8, 8), (-1, 0), "Road")
    road.box((8, 20), (8, Y + 30), (-1, 0), "Road")
    road.box((8, 20), (-Y - 30, -8), (-1, 0), "Road")
    for k in range(-14, 15):
        x = k * 7.0
        if not 6 < x < 21:
            road.look.box((x, x + 2.6), (-0.08, 0.08), (0, 0.006), "RoadLine")
    for y in list(range(-46, -12, 7)) + list(range(12, 48, 7)):
        road.look.box((13.92, 14.08), (y, y + 2.6), (0, 0.006), "RoadLine")
    for x in (5.0, 21.2):                               # what is left of the crossings
        for k in range(-7, 8, 2):
            if k not in (-3, 5):
                road.look.box((x, x + 1.9), (k - 0.3, k + 0.3), (0, 0.006), "RoadLine")
    world.place("Road")

    # x, y, surface: 15 cm above the road, with a kerb where a road runs past
    blocks = world.module("Blocks")
    for x, y, mat in (((-X, 7.7), (8.3, 12.5), "Pavement"), ((-X, -39.3), (12.5, Y), "Pavement"), ((-39.3, -18.7), (32.6, Y), "Soil"), ((-18.7, 7.7), (12.5, Y), "Pavement"),
                      ((-X, 7.7), (-12.5, -8.3), "Pavement"), ((-X, -11.7), (-28, -12.5), "Pavement"), ((-11.7, 7.7), (-Y, -12.5), "Earth"),
                      ((20.3, X), (8.3, 12.5), "Pavement"), ((20.3, X), (12.5, Y), "Soil"), ((20.3, X), (-12.5, -8.3), "Pavement"), ((20.3, X), (-Y, -12.5), "Soil")):
        blocks.box(x, y, (-1, 0.15), mat)
    for x, y in (((-X, 8), (8, 8.3)), ((20, X), (8, 8.3)), ((-X, 8), (-8.3, -8)), ((20, X), (-8.3, -8)),
                 ((7.7, 8), (8.3, Y)), ((20, 20.3), (8.3, Y)), ((7.7, 8), (-Y, -8.3)), ((20, 20.3), (-Y, -8.3))):
        blocks.box(x, y, (-1, 0.17), "Kerb")
    far = 95
    blocks.box((-far, -X), (-28, -8), (-1, 0.1), "Pavement")
    for x, y in (((-far, 8), (Y, Y + 45)), ((20, far), (Y, Y + 45)), ((-far, -X), (8, Y)), ((X, far), (8, Y)), ((X, far), (-Y, -8)), ((20, far), (-Y - 45, -Y)), ((-12, 8), (-Y - 45, -Y))):
        blocks.box(x, y, (-1, 0.1), "Soil")
    world.place("Blocks")

    # the crater in the empty lot, 20.6 x 20.1 m
    lot = world.module("Crater")
    n, half = 16, (10.3, 10.05)
    rng = random.Random(5)
    def square(a):
        c, s = math.cos(a), math.sin(a)
        t = min(half[0] / max(abs(c), 1e-6), half[1] / max(abs(s), 1e-6))
        return c * t, s * t
    # angles that include the corners, so the border stays straight
    corner = math.atan2(half[1], half[0])
    angles = sorted([TAU * k / n for k in range(n)] + [corner, math.pi - corner, math.pi + corner, TAU - corner])
    n = len(angles)
    rings = [[(*square(a), 0.15) for a in angles]]
    for r, z in ((5.6, 0.18), (4.7, 0.75), (3.9, 0.25), (2.2, -0.75), (0.9, -0.95)):
        rings.append([(math.cos(a) * r * rng.uniform(0.93, 1.07), math.sin(a) * r * rng.uniform(0.93, 1.07), z) for a in angles])
    for r, (outer, inner) in enumerate(zip(rings, rings[1:])):
        lot.look.put(outer + inner, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], "Soil" if r == 0 else "Earth")
        for i in range(n):
            quad = [outer[i], outer[(i + 1) % n], inner[(i + 1) % n], inner[i]]
            for top in (quad[:3], [quad[0], quad[2], quad[3]]):         # triangles, so that every piece is convex
                low = [(p[0], p[1], -1.6) for p in top]
                lot.pieces.append((low + top, [(2, 1, 0), (3, 4, 5)] + [(k, (k + 1) % 3, 3 + (k + 1) % 3, 3 + k) for k in range(3)]))
    lot.look.put(rings[-1], [tuple(range(n))], "Earth")
    lot.hull([(math.cos(TAU * i / 10), math.sin(TAU * i / 10)) for i in range(10)], -1.6, -0.95)
    for _ in range(60):
        a, r = rng.uniform(0, TAU), rng.gauss(4.8, 1.0)
        size = rng.uniform(0.15, 0.8)
        chunk(lot.look, (math.cos(a) * r, math.sin(a) * r, 0.5 if 4 < r < 5.6 else 0.2), (size * 1.2, size, size * 0.6), rng, rng.choice(("Rubble", "ConcreteDark", "Earth")))
    pipe = lot.look
    pipe.tube((-3.6, 1.0, -0.3), (-1.4, 0.7, -0.45), 0.28, "Rusted", 14)
    pipe.tube((-1.42, 0.7, -0.45), (-1.38, 0.69, -0.45), 0.25, "Dark", 14)
    world.place("Crater", -29, 22.55)


def canal(world):
    x0, x1, y0, y1 = CANAL
    bank = world.module("Canal")
    bank.box((x0 - 35, x1), (y1 - 0.8, y1), (-6, 0.17), "ConcreteDark")
    bank.box((x1 - 0.8, x1), (y0 - 45, y1), (-6, 0.17), "ConcreteDark")
    bank.box((x0, x1 - 0.8), (y0, y1 - 0.8), (-6.5, -6), "Earth")
    rng = random.Random(3)
    for k in range(12):                                 # fenders, bollards and slime line
        x = x0 + 2 + k * 3.9
        bank.look.box((x - 0.15, x + 0.15), (y1 - 1.0, y1 - 0.8), (-3.4, -0.2), "Timber")
        if k % 2 == 0:
            bank.look.tube((x + 1.6, y1 - 0.4, 0.17), (x + 1.6, y1 - 0.4, 0.55), 0.16, "Rusted", 12)
            bank.look.tube((x + 1.6, y1 - 0.4, 0.55), (x + 1.6, y1 - 0.4, 0.66), 0.24, "Rusted", 12)
    bank.look.ladder(-20, y1 - 0.88, -3.5, 0.2, "Rusted", "x")
    for _ in range(14):
        chunk(bank.look, (rng.uniform(x0 + 3, x1 - 2), y1 - rng.uniform(1, 2.4), WATER - 0.1), (1.3, 1.1, 0.8), rng, "Rubble")
    world.place("Canal")
    water = world.module("Water")
    water.look.put([(x0 - 35, y0 - 45, WATER), (x1, y0 - 45, WATER), (x1, y1, WATER), (x0 - 35, y1, WATER)], [(0, 1, 2, 3)], "Water")
    world.place("Water")

    barge = world.module("Barge")
    line = [(-9.5, 1.5), (-9.0, 2.35), (5.5, 2.5), (8.0, 1.7), (9.8, 0.25)]
    plan = lambda k, z: [(x, -y * k, z) for x, y in line] + [(x, y * k, z) for x, y in line[::-1]]
    loft(barge.look, [plan(0.75, -1.4), plan(0.97, -0.3), plan(1.0, 1.0)], "Rusted", caps=False)
    deck = plan(1.0, 1.0)
    inside = [(-6, -1.7), (5, -1.7), (5, 1.7), (-6, 1.7)]
    for x, y in (((-9.5, -6), (-1.5, 1.5)), ((-9, 5.5), (-2.4, -1.7)), ((-9, 5.5), (1.7, 2.4)), ((5, 8), (-1.7, 1.7))):
        barge.box(x, y, (0.86, 1.0), "Rusted")
    barge.look.put([deck[3], deck[4], deck[5], deck[6]], [(0, 1, 2, 3)], "Rusted")
    barge.hull([(8, -1.7), (9.7, 0), (8, 1.7)], 0.5, 1.0)
    barge.look.put([(x, y, z) for z in (-0.2, 1.0) for x, y in inside], [(0, 1, 2, 3), (1, 0, 4, 5), (2, 1, 5, 6), (3, 2, 6, 7), (0, 3, 7, 4)], "Rusted")
    barge.hull_box((-6, 5), (-1.7, 1.7), (-0.5, -0.2))
    barge.hull_box((-9.2, 7.5), (-2.4, -1.7), (-1, 1))
    barge.hull_box((-9.2, 7.5), (1.7, 2.4), (-1, 1))
    barge.box((-8.9, -6.6), (-1.2, 1.2), (1.0, 3.1), "OldPaint")
    barge.look.box((-9.1, -6.4), (-1.4, 1.4), (3.1, 3.22), "Rusted")
    for y in (-0.7, 0.1):
        barge.look.box((-6.61, -6.58), (y, y + 0.6), (1.9, 2.7), "Dark")
    for s in (-1, 1):
        barge.look.box((-8.4, -7.1), sorted((s * 1.2, s * 1.215)), (1.9, 2.7), "Dark")
        barge.look.rail([(5.6, s * 2.35, 1.0), (7.8, s * 1.7, 1.0), (9.2, s * 0.5, 1.0)], "Rusted", 0.8, 1.3)
    for _ in range(26):
        chunk(barge.look, (rng.uniform(-5, 4), rng.uniform(-1.3, 1.3), 0.0), (0.9, 0.8, 0.6), rng, rng.choice(("Rubble", "Rusted", "Earth")))
    world.place("Barge", -27, -32.3, WATER + 0.55, 6)
    world.place("Barge", -46, -39, WATER + 0.25, -24)

    crane = world.module("Crane")
    look = crane.look
    for s in (-1, 1):
        look.prism([(-2.4, s * 1.75 - 0.35), (2.4, s * 1.75 - 0.35), (2.4, s * 1.75 + 0.35), (-2.4, s * 1.75 + 0.35)], 0.1, 0.95, "Rusted")
        for k in range(12):
            look.box((-2.42 + k * 0.4, -2.2 + k * 0.4), (s * 1.75 - 0.40, s * 1.75 + 0.40), (0.05, 1.0), "Rusted")
    look.box((-1.4, 1.4), (-1.5, 1.5), (0.45, 0.95), "Rusted")
    look.tube((0, 0, 0.95), (0, 0, 1.25), 1.0, "Rusted", 20)
    look.box((-2.9, 1.3), (-1.45, 1.45), (1.25, 1.5), "OldYellow")
    look.box((-2.9, 0.1), (-1.4, 0.55), (1.5, 2.95), "OldYellow")
    look.box((-3.3, -2.9), (-1.4, 1.4), (1.3, 2.6), "Rusted")
    look.box((-0.2, 1.4), (0.6, 1.45), (1.5, 3.2), "OldYellow")
    look.box((1.4, 1.42), (0.7, 1.35), (2.2, 3.05), "Dark")
    look.box((0.1, 1.2), (1.45, 1.47), (2.2, 3.05), "Dark")
    foot, tip = (1.2, 0, 1.6), (11.5, 0, 11.0)
    at = lambda t, y, z: (foot[0] + (tip[0] - foot[0]) * t - z * 0.67, y, foot[2] + (tip[2] - foot[2]) * t + z * 0.74)
    wide = lambda t: 0.45 * min(1, 0.45 + 3 * t, 0.45 + 3 * (1 - t))
    n = 14
    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        look.path([at(t / n, a * wide(t / n), b * wide(t / n)) for t in range(n + 1)], 0.05, "OldYellow", 6)
    for t in range(n):
        for a, b, c, d in ((-1, -1, 1, -1), (1, -1, 1, 1), (1, 1, -1, 1), (-1, 1, -1, -1)):
            look.tube(at(t / n, a * wide(t / n), b * wide(t / n)), at((t + 1) / n, c * wide((t + 1) / n), d * wide((t + 1) / n)), 0.026, "OldYellow", 4)
    for y in (-0.3, 0.3):
        look.tube((-2.6, y, 2.95), (-1.5, y, 5.6), 0.05, "OldYellow", 6)
        look.tube((-1.5, y, 5.6), (tip[0], y * 0.5, tip[2]), 0.018, "Rusted", 4)
    look.tube((tip[0] + 0.1, 0, tip[2]), (tip[0] + 0.1, 0, 4.2), 0.018, "Rusted", 4)
    look.block((tip[0] + 0.1, 0, 4.0), (0.3, 0.2, 0.5), "Rusted")
    look.path([(tip[0] + 0.1, 0, 3.75), (tip[0] + 0.32, 0, 3.5), (tip[0] + 0.1, 0, 3.3), (tip[0] - 0.12, 0, 3.45)], 0.05, "Rusted", 6)
    crane.hull_box((-2.5, 2.5), (-2.15, 2.15), (0, 1.25))
    crane.hull_box((-3.3, 1.4), (-1.45, 1.45), (1.25, 3.1))
    world.place("Crane", -18, -22.5, 0.15, 215)


# ------------------------------------------------------------------ things to walk through
def factory(world):
    m = world.module("Factory")
    rng = random.Random(12)
    a, b, h = 8.5, 14.5, 7.6                            # half length, half depth, height of the walls
    tall = lambda size, every=3.4: [(c - 0.85, c + 0.85, 1.9, 5.9) for c in [every * (k + 0.5) + (size - every * int(size / every)) / 2 for k in range(int(size / every))]]
    def with_door(gaps, which, wide=2.6):
        c = (gaps[which][0] + gaps[which][1]) / 2
        return gaps[:which] + [(c - wide / 2, c + wide / 2, 0, 3.2)] + gaps[which + 1:]
    city.wall(m, (-a, -b), (a, -b), h, 0.5, "Brick", with_door(tall(2 * a), 1), jagged=rng)
    city.wall(m, (-a, b), (a, b), h, 0.5, "Brick", with_door(tall(2 * a), 2, 3.4), jagged=rng)
    gaps = tall(2 * b)
    city.wall(m, (-a, -b), (-a, b), h * 0.8, 0.5, "Brick", with_door(with_door(gaps, 2), 6), jagged=rng)
    city.wall(m, (a, -b), (a, b), h, 0.5, "Brick", with_door(gaps, 4, 3.0), jagged=rng)
    for s in (-1, 1):                                   # piers, sills and lintels outside
        for k in range(9):
            y = -b + k * 2 * b / 8
            m.look.box(sorted((s * (a + 0.25), s * (a + 0.45))), (y - 0.3, y + 0.3), (0, h * (0.78 if s < 0 else 0.98)), "Brick")
        for g in tall(2 * b):
            for z in (1.78, 5.9):
                m.look.box(sorted((s * (a + 0.24), s * (a + 0.36))), (-b + g[0] - 0.15, -b + g[1] + 0.15), (z, z + 0.14), "Concrete")
        for g in tall(2 * a):
            for z in (1.78, 5.9):
                m.look.box((-a + g[0] - 0.15, -a + g[1] + 0.15), sorted((s * (b + 0.24), s * (b + 0.36))), (z, z + 0.14), "Concrete")
    for k in range(7):                                  # steel columns and what is left of the roof
        y = -b + 2.1 + k * 4.1
        for x in (-a + 0.5, 0, a - 0.5):
            m.box((x - 0.13, x + 0.13), (y - 0.13, y + 0.13), (0, 7.2), "Rusted")
        if k == 3:
            m.look.tube((-a + 0.5, y, 7.2), (-1.2, y + 0.9, 0.4), 0.10, "Rusted", 6)
            continue
        m.look.box((-a + 0.4, a - 0.4), (y - 0.08, y + 0.08), (7.0, 7.2), "Rusted")
        m.look.tube((-a + 0.4, y, 7.2), (0, y, 9.2), 0.07, "Rusted", 6)
        m.look.tube((a - 0.4, y, 7.2), (0, y, 9.2), 0.07, "Rusted", 6)
        for x in (-6, -4, -2, 0, 2, 4, 6):
            m.look.tube((x, y, 7.1), (x * 0.75, y, 9.2 - abs(x * 0.75) * 0.247), 0.035, "Rusted", 5)
        if k not in (2, 3, 6):
            for s in (-1, 1):
                for x in (1.0, 3.2, 5.4, 7.6):
                    z = 9.25 - x * 0.247
                    m.look.tube((s * x, y, z), (s * x, y + 4.1, z), 0.05, "Rusted", 5)
                for p in range(6):
                    if rng.random() < 0.62:
                        y1, x1, reach = y + p * 0.68, rng.uniform(0.0, 3.0), rng.uniform(2, 5.2)
                        x2 = min(8.4, x1 + reach)
                        m.look.put([(s * x1, y1, 9.33 - x1 * 0.247), (s * x2, y1, 9.33 - x2 * 0.247), (s * x2, y1 + 0.7, 9.33 - x2 * 0.247), (s * x1, y1 + 0.7, 9.33 - x1 * 0.247)], [(0, 1, 2, 3), (3, 2, 1, 0)], "Rusted")
    # a gallery along the east wall with one staircase
    m.box((-a + 0.25, a - 0.25), (-b + 0.25, -b + 3.1), (3.3, 3.45), "Rusted")
    m.look.rail([(-a + 3.4, -b + 3.05, 3.45), (a - 0.3, -b + 3.05, 3.45)], "Rusted")
    city.steps(m, 5.0, 3.45, 1.4, "Rusted", at=(a - 0.6, -b + 3.85, 0), back=True)
    m.box((-a + 0.25, a - 5.6), (-b + 3.1, -b + 4.6), (3.3, 3.45), "Rusted")
    # machines
    for x, y, turn in ((-3.6, 2.0, 0), (3.4, -3.0, 0), (3.6, 8.0, 0), (-4.0, -5.6, 0)):
        m.box((x - 1.5, x + 1.5), (y - 0.8, y + 0.8), (0, 1.1), "OldGreen")
        m.box((x - 1.3, x - 0.3), (y - 0.7, y + 0.7), (1.1, 1.9), "OldGreen")
        m.look.tube((x + 0.7, y - 0.95, 1.2), (x + 0.7, y + 0.95, 1.2), 0.42, "Rusted", 16)
        m.look.tube((x - 0.8, y - 0.76, 1.5), (x - 0.8, y - 0.70, 1.5), 0.28, "Rusted", 14)
    m.look.tube((-6.6, 10.8, 0), (-6.6, 10.8, 3.6), 1.15, "OldPaint", 22)
    m.look.tube((-6.6, 10.8, 3.6), (-6.6, 10.8, 4.0), 1.15, "Rusted", 22, 0.3)
    m.hull_box((-7.5, -5.7), (9.9, 11.7), (0, 3.6))
    for _ in range(90):
        size = rng.uniform(0.15, 0.7)
        chunk(m.look, (rng.uniform(-a + 1, a - 1), rng.uniform(-b + 4, b - 1), size * 0.1), (size * 1.3, size, size * 0.5), rng, rng.choice(("Rubble", "Brick", "Brick", "Rusted")))
    world.place("Factory", -1.6, -30, 0.15)
    stack = world.module("Chimney")
    stack.look.box((-1.3, 1.3), (-1.3, 1.3), (0, 3), "Brick")
    stack.look.tube((0, 0, 3), (0, 0, 17), 1.05, "Brick", 18, 0.72)
    stack.look.tube((0, 0, 16.4), (0, 0, 16.9), 0.86, "Concrete", 18)
    stack.hull_box((-1.3, 1.3), (-1.3, 1.3), (0, 17))
    for y in (-42.5, -38, -21):
        world.place("Chimney", -11.0, y, 0.15)


def ruin(world):
    """The open concrete frame at the corner of the two streets: three floors, two ways up."""
    m = world.module("Ruin")
    style = {"wall": "Plaster", "trim": "Concrete", "bar": "Rusted"}
    fixed = {("E", 0, 0): "door", ("E", 2, 0): "door", ("N", 1, 0): "door", ("W", 1, 0): "door", ("S", 2, 0): "door"}
    rng = random.Random(31)
    def sides(side, cell, floor):
        # E is the side with the largest y in the building's own frame
        return fixed.get((side, cell, floor)) or rng.choice(("window", "window", "low", "open") if floor else ("window", "low", "window"))
    city.frame_house(m, 4, 3, 3, 5.2, 3.5, style, stairs=[(0, 0, 0, False), (2, 1, 1, True), (0, 0, 2, False)],
                     holes={(3, 2, 2), (3, 2, 3), (2, 2, 3), (3, 1, 3), (1, 1, 1)}, sides=sides, seed=31)
    look = m.look
    for x, y, z in ((8.0, 5.2, 0), (0, 0, 0), (7.4, 4.4, 3.5)):
        for _ in range(26):
            size = rng.uniform(0.2, 1.0)
            chunk(look, (x + rng.gauss(0, 1.1), y + rng.gauss(0, 1.1), z + rng.uniform(0, 0.45)), (size * 1.3, size, size * 0.5), rng, "Rubble")
    for k, x, y in ((1, -7, 3), (1, 4, -5), (2, -3, 5), (2, 5, -4), (0, 5, -5), (0, -6, 4)):
        z = k * 3.5
        m.box((x - 0.9, x + 0.9), (y - 0.4, y + 0.4), (z, z + 1.05), rng.choice(("OldGreen", "OldPaint", "Timber")))
    city.ivy(m, Side((-10.4, 7.8 + 0.14, 0), (0, 1)), 20.8, 3.3, 3.3, rng, 8)      # from the edge of the first floor: higher up there are holes in the walls
    city.ivy(m, Side((10.4 + 0.14, -7.8, 0), (1, 0)), 15.6, 3.3, 3.3, rng, 6)
    world.place("Ruin", -6.5, 22.6, 0.15)


def highway(world):
    wide = 5.0
    span = world.module("HighwaySpan")
    def deck(m, y0, y1, broken=None):
        look = m.look
        m.box((-wide, wide), (y0, y1), (DECK - 0.35, DECK), "Road")
        for x in (-3.4, 0, 3.4):
            look.box((x - 0.4, x + 0.4), (y0, y1), (DECK - 1.15, DECK - 0.35), "Concrete")
        for s in (-1, 1):
            m.box(sorted((s * wide, s * (wide - 0.3))), (y0, y1), (DECK, DECK + 0.95), "Concrete")
            look.box(sorted((s * wide, s * (wide + 0.12))), (y0, y1), (DECK - 0.55, DECK + 0.12), "ConcreteDark")
        look.box((-0.07, 0.07), (y0 + 1, y0 + 4), (DECK, DECK + 0.006), "RoadLine")
        if broken:
            rng = random.Random(9)
            y = y1 if broken > 0 else y0
            for _ in range(24):
                x = rng.uniform(-wide, wide)
                size = rng.uniform(0.4, 1.2)
                chunk(look, (x, y, DECK - 0.35 + rng.uniform(-0.4, 0.1)), (size, size, size * 0.5), rng, "Rubble")
                look.tube((x, y, DECK - 0.2), (x + rng.uniform(-0.4, 0.4), y + broken * rng.uniform(0.7, 1.9), DECK - rng.uniform(0.3, 1.4)), 0.02, "Rusted", 4)
    deck(span, -6, 6)
    pier = world.module("HighwayPier", 0.02)
    pier.box((-4.6, 4.6), (-0.8, 0.8), (DECK - 2.1, DECK - 1.15), "Concrete")
    for x in (-3.0, 3.0):
        pier.look.tube((x, 0, 0), (x, 0, DECK - 2.1), 0.62, "Concrete", 18)
        pier.hull_box((x - 0.55, x + 0.55), (-0.55, 0.55), (0, DECK - 2.1))
    end = world.module("HighwayEnd")
    deck(end, -6, 6, 1)
    ramp = world.module("HighwayRamp")                  # the fallen span, foot at the origin, up along +X
    run = 18.5
    ramp.slope((0, run), (-wide, wide), (0.02, DECK - 0.02), "Road", 0.45)
    for s in (-1, 1):
        ramp.slope((0.6, run), sorted((s * wide, s * (wide - 0.3))), (0.9, DECK + 0.75), "Concrete", 0.75)
    for x in (-3.4, 0, 3.4):
        ramp.look.put([(1.5, x - 0.4, 0.1), (run, x - 0.4, DECK - 0.4), (run, x - 0.4, DECK - 1.1), (3.6, x - 0.4, 0.1), (1.5, x + 0.4, 0.1), (run, x + 0.4, DECK - 0.4), (run, x + 0.4, DECK - 1.1), (3.6, x + 0.4, 0.1)],
                      [(3, 2, 1, 0), (4, 5, 6, 7), (2, 3, 7, 6), (1, 2, 6, 5)], "Concrete")
    rng = random.Random(8)
    for _ in range(40):
        size = rng.uniform(0.3, 1.1)
        t = rng.choice((0.0, 0.0, 1.0))
        y = rng.choice((-1, 1)) * rng.uniform(3.4, 5.4)
        chunk(ramp.look, (t * (run - 0.5) + rng.uniform(-1.2, 0.6), y, t * (DECK - 0.6) + 0.15), (size * 1.2, size, size * 0.6), rng, "Rubble")
    for y in (-6, -18, -30, -42, -54, -66):
        world.place("HighwaySpan" if y != -6 else "HighwayEnd", 14, y, 0, 0)
    world.place("HighwaySpan", 14, 6)
    for y in (12, -12, -24, -36, -48, -60):
        world.place("HighwayPier", 14, y)
    world.place("HighwayRamp", 14, 12 + run, 0, -90)
    world.place("HighwayEnd", 14, 52, 0, 180)
    world.place("HighwaySpan", 14, 64)
    for y in (48, 58):
        world.place("HighwayPier", 14, y)


def railway(world):
    span = world.module("RailSpan")
    look = span.look
    a = 7.5
    for s in (-1, 1):
        look.box(sorted((s * 2.2, s * 2.5)), (-a, a), (RAILS - 1.7, RAILS - 0.1), "Rusted")
        for k in range(11):
            y = -a + 0.2 + k * 1.46
            look.box(sorted((s * 2.5, s * 2.62)), (y - 0.06, y + 0.06), (RAILS - 1.7, RAILS - 0.1), "Rusted")
        for z in (RAILS - 1.75, RAILS - 0.12):
            look.box(sorted((s * 2.1, s * 2.68)), (-a, a), (z, z + 0.08), "Rusted")
        look.rail([(s * 2.6, -a, RAILS), (s * 2.6, a, RAILS)], "Rusted", 1.0, 2.5)
        look.box((s * 0.72 - 0.04, s * 0.72 + 0.04), (-a, a), (RAILS + 0.14, RAILS + 0.30), "Rusted")
    for k in range(20):
        look.box((-1.5, 1.5), (-a + k * 0.75 + 0.1, -a + k * 0.75 + 0.36), (RAILS, RAILS + 0.14), "Timber")
    look.box((-2.2, 2.2), (-a, a), (RAILS - 0.25, RAILS), "ConcreteDark")
    span.hull_box((-2.6, 2.6), (-a, a), (RAILS - 1.7, RAILS))
    pier = world.module("RailPier")
    for s in (-1, 1):
        pier.look.tube((s * 1.9, 0, RAILS - 1.75), (s * 2.7, 0, 0), 0.26, "Rusted", 8)
    for t in range(3):
        z0, z1 = 0.3 + t * 2.1, 0.3 + (t + 1) * 2.1
        for s in (-1, 1):
            pier.look.tube((s * (2.7 - z0 * 0.12), 0, z0), (-s * (2.7 - z1 * 0.12), 0, z1), 0.07, "Rusted", 6)
    pier.look.box((-2.6, 2.6), (-0.3, 0.3), (RAILS - 2.05, RAILS - 1.75), "Rusted")
    pier.box((-3.4, 3.4), (-0.8, 0.8), (0, 0.8), "Concrete")
    pier.hull_box((-2.9, 2.9), (-0.25, 0.25), (0.8, RAILS - 1.75))
    car = world.module("TrainCar")
    look = car.look
    body = [(-1.4, 0.95), (1.4, 0.95), (1.45, 2.6), (1.25, 3.5), (0.6, 3.85), (-0.6, 3.85), (-1.25, 3.5), (-1.45, 2.6)]
    loft(look, [[(-x, y, z) for x, z in body] for y in (-6.6, 6.6)], "OldPaint")
    for s in (-1, 1):
        for k in range(9):
            y = -6.0 + k * 1.36
            door = k in (2, 6)
            look.box(sorted((s * 1.40, s * 1.475)), (y + 0.12, y + 1.14), (1.1 if door else 2.0, 3.0), "Dark" if door else "DirtyGlass")
        look.box(sorted((s * 1.40, s * 1.47)), (-6.6, 6.6), (1.55, 1.72), "Rusted")
    for y in (-4.6, 4.6):
        look.box((-1.0, 1.0), (y - 1.2, y + 1.2), (0.45, 0.95), "Rusted")
        for s in (-1, 1):
            for d in (-0.8, 0.8):
                look.tube((s * 0.68, y + d, 0.62), (s * 0.80, y + d, 0.62), 0.42, "Rusted", 14)
    look.box((-0.7, 0.7), (-6.65, -6.55), (1.1, 3.0), "Dark")
    look.box((-0.7, 0.7), (6.55, 6.65), (1.1, 3.0), "Dark")
    car.hull_box((-1.45, 1.45), (-6.6, 6.6), (0.3, 3.85))
    for k in range(-5, 6):
        world.place("RailSpan", 43.5, k * 15)
        if abs(k * 15 + 7.5) > 8:                       # not in the middle of the street
            world.place("RailPier", 43.5, k * 15 + 7.5)
    for y in (10.8, -10.8):
        world.place("RailPier", 43.5, y)
    for y in (6, 19.6, 33.2, -40):
        world.place("TrainCar", 43.5, y, RAILS + 0.02)


# ------------------------------------------------------------------ everything else
def buildings(world):
    plans = {"Tower": (4, 4, 11, CONCRETE, corner_gone(3, 0, 3.4, 4, 11), 1), "Flats": (4, 5, 9, FLATS, corner_gone(0, 0, 2.6, 3, 9), 2),
             "Deco": (5, 4, 6, DECO, corner_gone(4, 3, 2.4, 2, 6), 3), "BrickRuin": (4, 4, 5, BRICK, corner_gone(0, 3, 4.6, 4, 5), 4),
             "Brown": (3, 4, 8, BROWN, corner_gone(2, 0, 2.0, 2, 8), 5), "Office": (5, 3, 7, OFFICE, corner_gone(4, 0, 3.6, 4, 7), 6)}
    for name, (nx, ny, floors, style, gone, seed) in plans.items():
        m = world.module(name)
        # hulls: the footprint up to where the damage begins is enough for players on the ground
        city.building(m, nx, ny, floors, style, gone, "old", seed=seed)
        grow(m, nx, ny, floors, seed)
    for name, x, y, yaw in (("Tower", -49, 20.5, 0), ("Deco", -49, 41, 0), ("BrickRuin", -7, 42.2, 180), ("Flats", 31.4, 20.6, 0), ("Office", 31.0, 40, 90),
                            ("Brown", 54.0, 20.6, 0), ("Tower", 54, 40.5, 90), ("BrickRuin", 31.5, -20.8, 0), ("Tower", 31.5, -41, 180), ("Deco", 54, -22.2, 90), ("Flats", 54.2, -42, 0),
                            # beyond the arena
                            ("Flats", -75, 24, 0), ("Brown", -78, 47, 0), ("Office", -28, 62, 0), ("Tower", -48, 66, 0), ("Flats", -8, 65, 90), ("Deco", 34, 64, 0), ("Tower", 57, 65, 180),
                            ("Tower", 76, 22, 0), ("Flats", 76, 46, 180), ("Office", 77, -20, 90), ("Brown", 76, -42, 0), ("Flats", 34, -66, 90), ("BrickRuin", 56, -66, 0), ("Brown", -3, -62, 0),
                            ("BrickRuin", -76, -17, 90), ("Office", 92, 0, 90), ("Deco", -92, 0, 90)):
        world.place(name, x, y, 0.1, yaw)


def street(world):
    rng = random.Random(77)
    for k, (kind, paint) in enumerate((("sedan", "Rusted"), ("suv", "Rusted"), ("sedan", "OldPaint"), ("van", "Rusted"), ("suv", "OldPaint"))):
        city.car(world.module(f"Wreck{k}"), kind, paint, True, k + 1)
    for name, x, y, yaw in (("Wreck0", -50, 3.4, 12), ("Wreck1", -37, -4.2, 160), ("Wreck2", -24, 4.8, 200), ("Wreck3", -8, -3.6, 28), ("Wreck4", 2, 4.2, 95), ("Wreck0", 24, -4.6, -30),
                            ("Wreck2", 32, 3.8, 172), ("Wreck1", 49, 3.6, 35), ("Wreck3", 53, -4.4, 184), ("Wreck4", 16.5, 41, 80), ("Wreck0", 11.4, -20, 97), ("Wreck2", 17, -36, 260),
                            ("Wreck1", -52, -13.8, 5), ("Wreck4", -36, 40, 50), ("Wreck3", 72, 3, 10), ("Wreck0", -72, -3, 170)):
        world.place(name, x, y, 0.15 if abs(y) > 8.3 and not 8 < x < 20 else 0, yaw)
    world.place("Wreck2", 12, -28, DECK, 80)
    world.place("Wreck4", 15.8, -12, DECK, 260)
    world.place("Wreck1", 12.6, 3, DECK, 110)
    city.tank(world.module("Tank"))
    for x, y, yaw in ((-15, 1.2, 25), (40, -2.4, 195)):
        world.place("Tank", x, y, 0, yaw)
    city.bus(world.module("BusWreck"), "OldPaint", "Rusted", "Dark", "Rusted")
    world.place("BusWreck", -30.5, 1.4, 0, 62)
    world.place("BusWreck", 14.5, 45.6, 0, 8)

    city.barrier(world.module("Barrier", 0.015))
    for x, y, yaw in ((-44, -2, 90), (-44, 1.4, 84), (-20, -5.6, 8), (-3, 0.6, 90), (-3, -6.0, 96), (27, 1.5, 88), (27, -1.8, 93), (36, 6, 5), (46, -1, 90), (46, 2.4, 100), (11, 22 + 12, 5), (17.4, -15, 85), (11, -9.5, 0), (17, 9.8, 4),
                      (-33, -17, 45), (-45, -20, 90), (-26, -24.5, 0)):
        world.place("Barrier", x, y, 0.15 if y < -8.3 and x < 8 else 0, yaw)
    for x, y, yaw in ((12, -20, 0), (16, -34, 90), (15.5, -5, 90), (12, -42, 0)):
        world.place("Barrier", x, y, DECK, yaw)

    for name, paint in (("Container0", "Rusted"), ("Container1", "OldPaint"), ("Container2", "OldGreen")):
        box = world.module(name, 0.012)
        box.box((-3.03, 3.03), (-1.22, 1.22), (0, 2.59), paint)
        for k in range(20):
            x = -2.85 + k * 0.3
            for s in (-1, 1):
                box.look.box((x - 0.07, x + 0.07), sorted((s * 1.22, s * 1.26)), (0.12, 2.45), paint)
        for y in (-0.8, -0.35, 0.35, 0.8):
            box.look.tube((3.07, y, 0.1), (3.07, y, 2.5), 0.025, "Rusted", 6)
    for k, (x, y, z, yaw) in enumerate(((-38, -15.5, 0.15, 0), (-32.5, -23.5, 0.15, 90), (-46, -25.2, 0.15, 4), (-24, -14.6, 0.15, 90), (-54.5, -20, 0.15, 90), (14, -48.4, DECK, 0), (10.8, -48.4, 0, 90), (17.4, -48.6, 0, 88))):
        world.place(f"Container{k % 3}", x, y, z, yaw)
    pallets = world.module("Crates", 0.012)
    for x, y, z, s in ((0, 0, 0, 1.15), (1.25, 0.1, 0, 1.15), (0.5, 0.05, 1.15, 1.0), (0.2, 1.3, 0, 1.1)):
        pallets.box((x - s / 2, x + s / 2), (y - s / 2, y + s / 2), (z, z + s), "Timber")
        for t in (-1, 1):
            pallets.look.box((x - s / 2 - 0.02, x + s / 2 + 0.02), (y + t * s * 0.38 - 0.06, y + t * s * 0.38 + 0.06), (z + 0.05, z + s + 0.02), "Timber")
    for x, y, yaw in ((-40.5, -24.6, 10), (-21, -10.6, 40), (-3, -21, 80), (-3.6, -38, 10), (3, 10.6, 0), (25, 10.4, 30), (50, -11, 15), (-58, 9.8, 0), (-14, 34, 20)):
        world.place("Crates", x, y, 0.15, yaw)

    for k, (reach, high, seed) in enumerate(((3.4, 1.3, 1), (2.2, 0.8, 2), (5.2, 2.6, 3))):
        city.rubble(world.module(f"Rubble{k}"), reach, high, seed, (46, 28, 80)[k])
    city.rubble(world.module("RubbleBrick"), 3.0, 1.15, 4, 50, "Brick")
    for kind, x, y, yaw in (("Rubble0", -38, 11.6, 0), ("Rubble1", -56, 6, 40), ("Rubble0", 21, 9, 80), ("Rubble1", 26, -7.6, 10), ("Rubble0", 39, 13, 120), ("Rubble1", 5.4, -9.6, 0), ("Rubble0", 13, 33.5, 30), ("Rubble1", 9.2, 9.5, 50),
                            ("RubbleBrick", 23.0, -12.0, 0), ("RubbleBrick", -14, -40 + 12.8, 70), ("RubbleBrick", 4.2, 33.6, 0), ("Rubble1", 57, 6.5, 0), ("Rubble1", -10, 9.4, 0), ("Rubble0", -41, 32, 20), ("Rubble1", 47.5, -11.5, 90),
                            ("Rubble2", 63.5, 0, 0), ("Rubble2", 62.5, 6.2, 60), ("Rubble2", 62.8, -6.4, 100), ("Rubble2", -63, 1, 30), ("Rubble2", -62.6, -6, 200), ("Rubble2", -62.8, 7, 80),
                            ("Rubble2", 11, 53.4, 0), ("Rubble2", 17, 52.8, 90), ("Rubble2", 14, -53.5, 10)):
        world.place(kind, x, y, 0 if kind == "Rubble2" else 0.02, yaw)

    for k, (height, crown, seed) in enumerate(((7.4, 2.7, 1), (5.6, 2.1, 2), (9.0, 3.2, 3))):
        city.tree(world.module(f"Tree{k}"), height, seed, crown)
    spots = [(-37, 36, 2), (-24, 37, 0), (-21, 45, 2), (-33, 46, 1), (-20.5, 14.5, 1), (-37.6, 15.6, 0), (-46.5, 10.4, 1), (-13, 10.3, 0), (23, 31, 1), (41, 31, 0), (48, 31.5, 2), (39.8, 10.8, 1), (24, -31, 0), (38.5, -31, 2), (47, -10.4, 0),
             (48, -33, 1), (28, 10.5, 1), (-5, -10.6, 1), (-58.2, 30.6, 2), (-39.8, 29.5, 0), (3, 34, 0), (58.8, 10.6, 0), (22, 47, 0), (40, 47, 2), (21.9, -48, 2),
             (-66, 14, 2), (66, 13, 2), (-68, -12, 0), (67, -12, 2), (-32, 54, 2), (-14, 54, 0), (24, 54, 2), (45, 54, 1), (24, -55, 0), (45, -55, 2), (5, -53, 2), (-8, -53, 0), (70, 33, 2), (-66, 36, 0)]
    for x, y, kind in spots:
        world.place(f"Tree{kind}", x, y, 0.1, rng.uniform(-180, 180))
    for k in range(4):
        city.weeds(world.module(f"Weeds{k}"), k + 20, (1.6, 1.1, 2.2, 0.8)[k], (9, 6, 14, 5)[k], (0.8, 0.55, 1.0, 0.45)[k])
    for _ in range(90):
        x, y = rng.uniform(-X, X), rng.uniform(-Y, Y)
        if x < -11 and y < -12:
            continue
        paved = abs(y) < 8 or 8 < x < 20
        if paved and rng.random() < 0.55 or abs(y) > 12.5 and not paved and 20.3 > x and not -39 < x < -19:
            continue
        world.place(f"Weeds{rng.choice((1, 3)) if paved else rng.randrange(4)}", x, y, 0 if paved else 0.15, rng.uniform(-180, 180))
    for x, y in ((-29.0 + 9, 13.3), (-37, 31), (-21, 31.5), (-31, 14), (-26, 40), (-30, 44), (-35, 42)):
        world.place("Weeds2", x, y, 0.13, rng.uniform(-180, 180))

    city.street_lamp(world.module("Lamp"), "Rusted", "Dark")
    city.street_lamp(world.module("LampBent"), "Rusted", "Dark", broken=True)
    for k, x in enumerate(range(-54, 60, 14)):
        if not 5 < x < 23:
            world.place("LampBent" if k % 3 == 1 else "Lamp", x, 8.9, 0.15, -90)
            world.place("LampBent" if k % 3 == 2 else "Lamp", x + 6, -8.9, 0.15, 90)
    line = world.module("Cables")
    for x in (-54, -26, 30, 58):
        for z in (6.6, 6.9):
            sag = [(x + 3 * t / 12, 8.9 - 17.8 * t / 12, z - 1.3 * (1 - (2 * t / 12 - 1) ** 2)) for t in range(13)]
            line.look.path(sag, 0.02, "Rubber", 4)
    world.place("Cables")


SPAWNS = [(-57, 0, 0, 0), (-56, -11, 0.15, 0), (-34, 35, 0.15, -90), (-25, 40, 0.15, -90), (-3, 11.2, 0.15, 180), (-1.6, -24, 0.15, 90), (4.5, -47.5, 0.15, 90), (13, 38, 0, -90),
          (14, -42, 0, 90), (23, 11, 0.15, 0), (57, 1, 0, 180), (42, -16.6, 0.15, 90), (24, -31.5 - 2, 0.15, 90), (49, 31, 0.15, -90), (-22, -18, 0.15, 180), (14, -30, DECK, 90)]


def main():
    world = Map("M01", COLORS)
    ground(world)
    canal(world)
    factory(world)
    ruin(world)
    highway(world)
    railway(world)
    buildings(world)
    street(world)
    for name, module in world.modules.items():
        module.small = name.startswith(("Weeds", "Crates"))
    x0, x1, y0, y1 = CANAL
    world.finish(SPAWNS, ((0, 0, 4), (2 * X + 4, 2 * Y + 4, 18)),
                 {"half_size": [X * 100, Y * 100], "water": [{"center": [(x0 + x1) * 50, -(y0 + y1) * 50, (WATER - 1.8) * 100], "size": [(x1 - x0) * 100 + 400, (y1 - y0) * 100 + 400, 300]}]})


main()
