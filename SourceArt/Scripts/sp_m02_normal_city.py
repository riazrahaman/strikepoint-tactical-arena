"""Strikepoint, Map 02: Normal City. Builds every module and the layout.

  python SourceArt/Scripts/sp_blender.py SourceArt/M02/M02_NormalCity.blend sp_m02_normal_city.py
Metres. X is north, Y is west. The arena is 120 x 100 around a plaza, with a ring of streets.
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
from sp_city_model import Side, loft                            # noqa: E402
from sp_city_surfaces import COLORS                             # noqa: E402
from sp_map_kit import Map                                      # noqa: E402

TAU = math.tau
X, Y = 60, 50                           # half size of the arena
SX, SY, HALF = 32, 26, 6                # middle of the ring streets, half their width
STORY = 4.0                             # height of a garage floor, and of the footbridge
TRACK = 7.0                             # top of the monorail beam

SHOPS = ["AwningTeal", "AwningRed"]
GLASS = {"kind": "curtain", "wall": "GlassBlue", "trim": "Panel", "glass": "GlassBlue", "bar": "Frame", "band": "GlassDark"}
DARK = {"kind": "curtain", "wall": "GlassDark", "trim": "Panel", "glass": "GlassDark", "bar": "Chrome"}
OFFICE = {"kind": "ribbon", "wall": "Panel", "trim": "CleanConcrete", "glass": "GlassBlue", "bar": "Frame", "shop": True}
STONE = {"kind": "punched", "wall": "Stone", "trim": "CleanConcrete", "glass": "GlassDark", "bar": "Frame", "shop": True, "awning": SHOPS}
BRICK = {"kind": "punched", "wall": "CleanBrick", "trim": "Stone", "glass": "GlassDark", "bar": "PaintWhite", "shop": True, "awning": SHOPS}
FLATS = {"kind": "punched", "wall": "CleanBrown", "trim": "CleanConcrete", "glass": "GlassDark", "bar": "PaintWhite", "shop": True, "awning": ["AwningTeal"]}
PIERS = {"kind": "piers", "wall": "CleanGrey", "trim": "Stone", "glass": "GlassDark", "bar": "Frame"}


# ------------------------------------------------------------------ the ground
def ground(world):
    road = world.module("Road")
    far = 130
    road.box((-far, far), (-far, far), (-1, 0), "CityRoad")
    paint = lambda x, y, mat: road.look.box(x, y, (0, 0.006), mat)
    spans = lambda c: ((-far, -c - HALF - 3.2), (-c + HALF + 3.2, c - HALF - 3.2), (c + HALF + 3.2, far))
    for s in (-1, 1):
        for a, b in spans(SX):
            for d in (-0.16, 0.16):
                paint((a, b), (s * SY + d - 0.05, s * SY + d + 0.05), "YellowLine")
            for d in (-3.0, 3.0):
                for k in range(int((b - a) / 6)):
                    paint((a + 1.5 + k * 6, a + 4.0 + k * 6), (s * SY + d - 0.05, s * SY + d + 0.05), "CityLine")
        for a, b in spans(SY):
            for d in (-0.16, 0.16):
                paint((s * SX + d - 0.05, s * SX + d + 0.05), (a, b), "YellowLine")
            for d in (-3.0, 3.0):
                for k in range(int((b - a) / 6)):
                    paint((s * SX + d - 0.05, s * SX + d + 0.05), (a + 1.5 + k * 6, a + 4.0 + k * 6), "CityLine")
        for t in (-1, 1):                               # crossings on the four sides of every junction
            cx, cy = s * SX, t * SY
            for k in range(8):
                o = -HALF + 0.75 + k * 1.5
                for d in (-1, 1):
                    paint(sorted((cx + d * (HALF + 0.3), cx + d * (HALF + 2.5))), (cy + o - 0.35, cy + o + 0.35), "CityLine")
                    paint((cx + o - 0.35, cx + o + 0.35), sorted((cy + d * (HALF + 0.3), cy + d * (HALF + 2.5))), "CityLine")
    for x, y, r in ((-20, 24, 0.42), (12, -27.5, 0.42), (30, 9, 0.42), (-33.5, -8, 0.42)):
        road.look.tube((x, y, 0), (x, y, 0.012), r, "Frame", 20)
    world.place("Road")

    blocks = world.module("Blocks")
    xs = ((-far, -SX - HALF), (-SX + HALF, SX - HALF), (SX + HALF, far))
    ys = ((-far, -SY - HALF), (-SY + HALF, SY - HALF), (SY + HALF, far))
    cut = 1.8                                           # the corners of the pavement
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            shape = lambda d: [(x[0] + d + cut, y[0] + d), (x[1] - d - cut, y[0] + d), (x[1] - d, y[0] + d + cut), (x[1] - d, y[1] - d - cut),
                               (x[1] - d - cut, y[1] - d), (x[0] + d + cut, y[1] - d), (x[0] + d, y[1] - d - cut), (x[0] + d, y[0] + d + cut)]
            blocks.look.prism(shape(0), -0.5, 0.14, "CityKerb")
            blocks.prism(shape(0.3), -1, 0.15, "RedPaving" if (i, j) == (1, 1) else "CityPaving")
    # the park in the southern block
    lawns = [((-58, -50.4), (-18, -1.5)), ((-58, -50.4), (1.5, 18)), ((-47.6, -40), (-18, -1.5)), ((-47.6, -40), (1.5, 18))]
    for x, y in lawns:
        blocks.box(x, y, (0.1, 0.27), "Lawn")
        for a, b in (((x[0] - 0.12, x[1] + 0.12), (y[0] - 0.12, y[0])), ((x[0] - 0.12, x[1] + 0.12), (y[1], y[1] + 0.12)), ((x[0] - 0.12, x[0]), y), ((x[1], x[1] + 0.12), y)):
            blocks.look.box(a, b, (0.1, 0.31), "CityKerb")
    for x, y in (((-24.5, -9), (-18.5, -17.2)), ((14, 24), (-18.5, -17.2))):
        blocks.box(x, y, (0.1, 0.27), "Lawn")
    world.place("Blocks")


def fountain(world):
    m = world.module("Fountain", 0.02)
    n = 24
    ring = lambda r, z: [(math.cos(TAU * i / n) * r, math.sin(TAU * i / n) * r, z) for i in range(n)]
    loft(m.look, [ring(4.6, 0), ring(4.6, 0.55), ring(4.75, 0.6), ring(4.75, 0.72), ring(4.0, 0.72), ring(4.0, 0.2)], "Stone", caps=False)
    m.look.put(ring(4.02, 0.50), [tuple(range(n))], "Pool")
    loft(m.look, [ring(0.9, 0.2), ring(0.55, 0.8), ring(0.45, 1.3), ring(1.9, 1.7), ring(2.0, 1.85), ring(1.75, 1.85), ring(1.6, 1.72)], "Stone", caps=False)
    m.look.put(ring(1.72, 1.79), [tuple(range(n))], "Pool")
    loft(m.look, [ring(0.45, 1.7), ring(0.28, 2.3), ring(0.95, 2.6), ring(1.0, 2.7), ring(0.8, 2.7)], "Stone", caps=False)
    m.look.put(ring(0.9, 2.66), [tuple(range(n))], "Pool")
    m.look.ball((0, 0, 2.95), 0.28, "Stone")
    edge = [(math.cos(TAU * i / 12) * 4.7, math.sin(TAU * i / 12) * 4.7) for i in range(12)]
    m.hull(edge, 0, 0.72)
    m.hull([(x * 0.4, y * 0.4) for x, y in edge], 0.7, 2.7)
    world.place("Fountain", 0, 0, 0.15)


# ------------------------------------------------------------------ places to go into
def garage(world):
    m = world.module("Garage")
    style = {"wall": "CleanConcrete", "trim": "CleanConcrete", "bar": "Frame"}
    def sides(side, cell, floor):
        if floor == 0:
            return "open" if (side, cell) in (("S", 1), ("S", 4), ("W", 1), ("E", 1)) else "low"
        return "open" if (side, cell, floor) == ("S", 5, 1) else "low"
    city.frame_house(m, 6, 3, 3, 5.2, STORY, style, stairs=[(0, 1, 0, False), (4, 1, 1, True), (1, 1, 2, False)], sides=sides, ruined=False, stump=False)
    a, b = 15.6, 7.8
    look = m.look
    for k in range(1, 4):                               # a band of steel mesh on every floor
        z = k * STORY
        for s in (-1, 1):
            look.box((-a - 0.24, a + 0.24), sorted((s * (b + 0.12), s * (b + 0.26))), (z - 0.32, z + 0.05), "Panel")
            look.box(sorted((s * (a + 0.12), s * (a + 0.26))), (-b, b), (z - 0.32, z + 0.05), "Panel")
    z = 3 * STORY
    for p, q in (((-a, -b), (a, -b)), ((-a, b), (a, b)), ((-a, -b), (-a, b)), ((a, -b), (a, b))):
        city.wall(m, p, q, 1.0, 0.24, "CleanConcrete", z=z)
    for k in range(3):
        for x in [-12.5 + 2.6 * t for t in range(11)]:
            look.box((x - 0.05, x + 0.05), (3.0, 7.4), (k * STORY + 0.002, k * STORY + 0.008), "CityLine")
    look.box((-a + 1.2, -a + 5.6), (-b - 0.30, -b - 0.22), (2.9, 3.6), "PaintBlue")
    world.place("Garage", 0, 41.4, 0.15)

    bridge = world.module("Skybridge")                  # along Y, its far end at the origin
    look, w, long = bridge.look, 1.5, 17.0
    bridge.box((-w, w), (-long, 0), (-0.3, 0), "CleanGrey")
    for s in (-1, 1):
        look.box(sorted((s * w, s * (w + 0.12))), (-long, 0), (-0.55, 0.12), "Frame")
        bridge.hull_box(sorted((s * w, s * (w + 0.1))), (-long, 0), (0, 1.15))
        look.box(sorted((s * (w + 0.02), s * (w + 0.05))), (-long, 0), (0.12, 1.15), "GlassBlue")
        look.box(sorted((s * w, s * (w + 0.08))), (-long, 0), (1.15, 1.22), "Chrome")
        for k in range(8):
            y = -long + 0.1 + k * (long - 0.2) / 7
            look.tube((s * (w + 0.05), y, 0), (s * (w + 0.05), y, 2.7), 0.045, "Frame", 8)
            if s > 0:
                look.path([(s * (w + 0.05), y, 2.7), (0, y, 3.05), (-s * (w + 0.05), y, 2.7)], 0.045, "Frame", 8)
    look.put([(-w - 0.3, -long, 2.72), (0, -long, 3.10), (w + 0.3, -long, 2.72), (-w - 0.3, 0, 2.72), (0, 0, 3.10), (w + 0.3, 0, 2.72)],
             [(0, 1, 4, 3), (1, 2, 5, 4), (3, 4, 1, 0), (4, 5, 2, 1)], "GlassBlue")
    for s in (-1, 1):
        bridge.look.tube((s * 1.1, -long + 0.7, -STORY), (s * 1.1, -long + 0.7, -0.3), 0.18, "CleanConcrete", 14)
        bridge.hull_box((s * 1.1 - 0.15, s * 1.1 + 0.15), (-long + 0.55, -long + 0.85), (-STORY, -0.3))
    world.place("Skybridge", 13, 33.6, STORY + 0.15)
    stair = world.module("BridgeStair")
    city.steps(stair, 7.5, STORY, 2.8, "CleanConcrete", rail="Chrome")
    world.place("BridgeStair", 13, 33.6 - long - 7.5, 0.15, 90)


def museum(world):
    m = world.module("Museum")
    look = m.look
    a, b, base, h = 17.0, 7.0, 1.2, 8.6                 # the front looks to +Y
    m.box((-a, a), (-b, b), (-0.1, base), "Stone")
    door = lambda c: (c - 1.3, c + 1.3, 0, 3.6)
    pane = lambda c: (c - 0.8, c + 0.8, 1.3, 5.0)
    front = 3.6
    city.wall(m, (-a + 0.6, front), (a - 0.6, front), h, 0.5, "Stone", [pane(3.2), pane(7.6), door(12.4), door(16.4), door(20.4), pane(25.2), pane(29.6)], z=base)
    city.wall(m, (-a + 0.6, -b + 0.4), (a - 0.6, -b + 0.4), h, 0.5, "Stone", [pane(5), pane(11), pane(21.8), pane(27.8)], z=base)
    for s in (-1, 1):
        city.wall(m, (s * (a - 0.6), -b + 0.65), (s * (a - 0.6), front - 0.25), h, 0.5, "Stone", [(3.8, 6.2, 0, 3.2)], z=base)
    for k in range(8):                                  # the colonnade
        x = -a + 1.6 + k * (2 * a - 3.2) / 7
        look.box((x - 0.62, x + 0.62), (b - 1.55, b - 0.31), (base, base + 0.3), "Stone")
        look.tube((x, b - 0.93, base + 0.3), (x, b - 0.93, base + h - 0.5), 0.50, "Stone", 20, 0.42)
        look.box((x - 0.58, x + 0.58), (b - 1.51, b - 0.35), (base + h - 0.5, base + h), "Stone")
        m.hull_box((x - 0.45, x + 0.45), (b - 1.38, b - 0.48), (base, base + h))
    top = base + h
    m.box((-a - 0.2, a + 0.2), (front - 0.3, b + 0.2), (top, top + 1.1), "Stone")
    m.box((-a - 0.2, a + 0.2), (-b - 0.2, -b + 2.6), (top, top + 1.1), "Stone")
    for s in (-1, 1):
        m.box(sorted((s * (a + 0.2), s * (a - 5.0))), (-b + 2.6, front - 0.3), (top, top + 1.1), "Stone")
    for y in (-b - 0.45, b + 0.2):
        look.box((-a - 0.45, a + 0.45), (y, y + 0.25), (top + 0.85, top + 1.2), "CleanConcrete")
    for x in (-a - 0.45, a + 0.2):
        look.box((x, x + 0.25), (-b - 0.45, b + 0.45), (top + 0.85, top + 1.2), "CleanConcrete")
    look.put([(-6.5, b + 0.1, top + 1.1), (6.5, b + 0.1, top + 1.1), (0, b + 0.1, top + 3.2), (-6.5, front, top + 1.1), (6.5, front, top + 1.1), (0, front, top + 3.2)],
             [(1, 0, 2), (3, 4, 5), (0, 3, 5, 2), (4, 1, 2, 5)], "Stone")
    # the skylight
    c = a - 5.0
    look.put([(-c, -b + 2.6, top + 1.1), (c, -b + 2.6, top + 1.1), (c, front - 0.3, top + 1.1), (-c, front - 0.3, top + 1.1), (-c + 1.5, -1.8, top + 2.6), (c - 1.5, -1.8, top + 2.6)],
             [(0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4), (4, 5, 1, 0), (5, 4, 3, 2), (5, 2, 1), (4, 0, 3)], "GlassBlue")
    for k in range(9):
        x = -c + 1.5 + k * (2 * c - 3) / 8
        for y in (-b + 2.6, front - 0.3):
            look.tube((x, y, top + 1.12), (x, -1.8, top + 2.62), 0.05, "Frame", 6)
    # inside: plinths, benches of stone, a round desk
    for x, y in ((-11, -1.6), (-5.5, -3.4), (5.5, -3.4), (11, -1.6), (-5.5, 0.6), (5.5, 0.6)):
        m.box((x - 0.7, x + 0.7), (y - 0.7, y + 0.7), (base, base + 1.1), "CleanConcrete")
    for x, y in ((-5.5, -3.4), (5.5, 0.6), (11, -1.6)):
        look.tube((x, y, base + 1.1), (x, y, base + 2.0), 0.16, "Chrome", 12, 0.34)
        look.ball((x, y, base + 2.35), 0.42, "Chrome", 1.1)
    for x, y in ((-11, -1.6), (5.5, -3.4), (-5.5, 0.6)):
        look.tube((x, y, base + 1.1), (x, y, base + 1.35), 0.34, "Stone", 14, 0.12)
        look.tube((x, y, base + 1.35), (x, y, base + 1.8), 0.12, "Stone", 14, 0.40)
        look.tube((x, y, base + 1.8), (x, y, base + 2.2), 0.40, "Stone", 14, 0.18)
    m.look.tube((0, -1.8, base), (0, -1.8, base + 1.05), 1.6, "Timber", 20)
    m.look.tube((0, -1.8, base + 1.05), (0, -1.8, base + 1.12), 1.72, "CleanGrey", 20)
    m.hull([(math.cos(TAU * i / 10) * 1.65, -1.8 + math.sin(TAU * i / 10) * 1.65) for i in range(10)], base, base + 1.1)
    world.place("Museum", 0, -42.2, 0.15)
    front_steps = world.module("MuseumSteps")
    city.steps(front_steps, 2.5, base, 22, "Stone")
    world.place("MuseumSteps", 0, -42.2 + b + 2.5, 0.15, -90)
    side = world.module("MuseumSideSteps")
    city.steps(side, 2.5, base, 3.2, "Stone")
    world.place("MuseumSideSteps", -17 - 2.5, -44, 0.15, 0)
    world.place("MuseumSideSteps", 17 + 2.5, -44, 0.15, 180)


def station(world):
    beam = world.module("Beam")
    beam.look.box((-0.42, 0.42), (-7.5, 7.5), (TRACK - 1.5, TRACK), "CleanConcrete")
    beam.look.box((-0.5, 0.5), (-7.5, 7.5), (TRACK - 0.12, TRACK), "CleanConcrete")
    beam.hull_box((-0.5, 0.5), (-7.5, 7.5), (TRACK - 1.5, TRACK))
    pylon = world.module("Pylon", 0.02)
    pylon.box((-0.5, 0.5), (-0.8, 0.8), (0, TRACK - 2.1), "CleanConcrete")
    pylon.look.prism([(-0.5, -0.8), (0.5, -0.8), (0.5, 0.8), (-0.5, 0.8)], TRACK - 2.1, TRACK - 1.5, "CleanConcrete")
    pylon.look.box((-0.95, 0.95), (-0.7, 0.7), (TRACK - 1.95, TRACK - 1.5), "CleanConcrete")
    for k in range(-8, 9):
        world.place("Beam", 40.2, k * 15)
    for y in (-112, -98, -84, -70, -56, -40, -17, 0, 17, 40, 56, 70, 84, 98, 112):
        world.place("Pylon", 40.2, y, 0.1)
    train = world.module("Monorail")
    look = train.look
    z = TRACK
    body = lambda y, k: [(x * k, y, z + v) for x, v in ((-1.25, -0.9), (1.25, -0.9), (1.35, 0.2), (1.3, 1.5), (1.0, 2.35), (-1.0, 2.35), (-1.3, 1.5), (-1.35, 0.2))][::-1]
    for c in (-8.6, 0, 8.6):
        nose = 0.62
        rings = [body(c - 4.15, nose if c < 0 else 0.96), body(c - (3.2 if c < 0 else 4.0), 1), body(c + (3.2 if c > 0 else 4.0), 1), body(c + 4.15, nose if c > 0 else 0.96)]
        loft(look, rings, "PaintWhite")
        for s in (-1, 1):
            look.box(sorted((s * 1.28, s * 1.345)), (c - 3.1, c + 3.1), (z + 0.75, z + 1.55), "GlassDark")
            look.box(sorted((s * 1.30, s * 1.365)), (c - 3.2, c + 3.2), (z + 0.12, z + 0.38), "AwningTeal")
            for y in (c - 1.5, c + 1.5):
                look.box(sorted((s * 1.28, s * 1.36)), (y - 0.55, y + 0.55), (z - 0.05, z + 1.75), "GlassDark")
    for s in (-1, 1):
        look.box((-0.72, 0.72), sorted((s * 12.35, s * 12.72)), (z + 0.6, z + 1.6), "GlassDark")
        look.tube((0, s * 4.0, z + 0.7), (0, s * 4.7, z + 0.7), 1.05, "PaintDark", 12)
    train.hull_box((-1.35, 1.35), (-12.7, 12.7), (z - 0.9, z + 2.35))
    world.place("Monorail", 40.2, 1.0)

    m = world.module("Station")
    floor = TRACK - 0.1
    x0, x1 = 41.75 - 40.2, 45.9 - 40.2
    m.box((x0, x1), (-8, 8), (floor - 0.35, floor), "CleanConcrete")
    m.look.box((x0, x0 + 0.35), (-8, 8), (floor, floor + 0.008), "YellowLine")
    m.look.rail([(x1 - 0.05, -8, floor), (x1 - 0.05, 8, floor)], "Chrome")
    m.hull_box((x1 - 0.1, x1), (-8, 8), (floor, floor + 1.1))
    for y in (-6.5, 0, 6.5):
        m.box((x1 - 1.6, x1 - 1.1), (y - 0.25, y + 0.25), (0, floor + 3.0), "Panel")
        m.look.tube((x1 - 1.35, y, floor + 3.0), (x0 - 0.8, y, floor + 3.7), 0.07, "Frame", 8)
        m.look.tube((x1 - 1.35, y, floor + 3.0), (x1 + 0.4, y, floor + 3.3), 0.07, "Frame", 8)
    m.look.put([(x0 - 1.0, -9, floor + 3.8), (x1 + 0.6, -9, floor + 3.35), (x1 + 0.6, 9, floor + 3.35), (x0 - 1.0, 9, floor + 3.8)], [(0, 1, 2, 3), (3, 2, 1, 0)], "GlassBlue")
    for k in range(7):
        m.look.tube((x0 - 1.0, -9 + 3 * k, floor + 3.82), (x1 + 0.6, -9 + 3 * k, floor + 3.37), 0.05, "Frame", 6)
    m.box((x1 - 1.0, x1 - 0.4), (1.6, 5.0), (floor, floor + 1.0), "Panel")
    m.box((x1 - 1.0, x1 - 0.4), (-5.0, -1.6), (floor, floor + 1.0), "Panel")
    world.place("Station", 40.2, 0, 0.15)
    up = world.module("StationStair")
    city.steps(up, 11.5, floor, 2.2, "CleanConcrete", rail="Chrome")
    world.place("StationStair", 44.3, 19.5, 0.15, -90)
    world.place("StationStair", 44.3, -19.5, 0.15, 90)


def cafe(world):
    """The low glass building at the edge of the plaza, open on two sides."""
    m = world.module("Cafe")
    a, b, h = 5.0, 3.6, 3.5
    m.box((-a - 0.8, a + 0.8), (-b - 0.8, b + 0.8), (h, h + 0.35), "Panel")
    for x in (-a, 0, a):
        for y in (-b, b):
            m.box((x - 0.12, x + 0.12), (y - 0.12, y + 0.12), (0, h), "Frame")
    m.box((-a, a), (-b - 0.1, -b + 0.1), (0, h), "CleanBrick")
    for x in ((-a, -1.4), (1.4, a)):
        m.box(x, (b - 0.03, b + 0.03), (0, h), "GlassBlue")
    m.box((-a - 0.03, -a + 0.03), (-b, 0.8), (0, h), "GlassBlue")
    m.box((a - 0.03, a + 0.03), (-b, 0.8), (0, h), "GlassBlue")
    m.box((-3.4, 3.4), (-1.6, -0.9), (0, 1.1), "Timber")
    m.look.box((-3.5, 3.5), (-1.7, -0.8), (1.1, 1.16), "CleanGrey")
    m.look.box((-4, 4), (-b + 0.1, -b + 0.45), (1.2, 1.25), "Timber")
    m.look.box((-4, 4), (-b + 0.1, -b + 0.45), (1.8, 1.85), "Timber")
    m.look.box((-2.2, 2.2), (b + 0.82, b + 0.9), (h - 0.05, h + 0.55), "AwningTeal")
    world.place("Cafe", -17.5, -11.5, 0.15)
    metro = world.module("Metro")                       # the glass entrance, closed off
    m = metro
    m.box((-3.2, 3.2), (-1.6, 1.6), (0, 0.5), "Stone")
    metro.hull_box((-3.2, 3.2), (-1.6, 1.6), (0.5, 3.0))
    look = m.look
    for s in (-1, 1):
        look.box((-3.1, 3.1), sorted((s * 1.48, s * 1.52)), (0.5, 2.4), "GlassBlue")
    n = 10
    arch = [(1.55 * math.cos(math.pi * t / n), 2.4 + 0.9 * math.sin(math.pi * t / n)) for t in range(n + 1)]
    look.put([(x, y, z) for x in (-3.1, 3.1) for y, z in arch], [(t, t + 1, n + 2 + t, n + 1 + t) for t in range(n)] + [(n + 1 + t, n + 2 + t, t + 1, t) for t in range(n)], "GlassBlue")
    for x in (-3.1, -1.55, 0, 1.55, 3.1):
        look.path([(x, 1.55, 0.5)] + [(x, y, z) for y, z in arch] + [(x, -1.55, 0.5)], 0.05, "Frame", 6)
    look.box((3.08, 3.14), (-1.4, 1.4), (0.5, 2.5), "GlassDark")
    look.box((3.1, 3.2), (-1.4, 1.4), (2.5, 2.9), "PaintBlue")
    world.place("Metro", -11, 11, 0.15, 25)


# ------------------------------------------------------------------ the rest
def buildings(world):
    plans = {"TowerBlue": (3, 5, 19, GLASS), "TowerDark": (4, 4, 23, DARK), "Office": (5, 4, 7, OFFICE), "Stone": (5, 4, 6, STONE), "Brick": (5, 4, 4, BRICK), "Flats": (5, 4, 8, FLATS), "Piers": (4, 4, 14, PIERS)}
    for seed, (name, (nx, ny, floors, style)) in enumerate(plans.items()):
        m = world.module(name)
        tall = city.building(m, nx, ny, floors, style, state="whole", seed=seed + 40)
        if name.startswith("Tower"):
            m.look.tube((0, 0, tall + 2), (0, 0, tall + 11), 0.12, "Chrome", 8, 0.03)
    # cheap ones for the skyline: large panels only
    for name, floors, style, nx, ny in (("FarGlass", 9, GLASS, 3, 3), ("FarStone", 6, PIERS, 3, 4), ("FarDark", 13, DARK, 3, 3)):
        city.building(world.module(name), nx, ny, floors, style, state="whole", seed=9, bay=8, h=7, ground=7, roof_things=False)
    for name, x, y, yaw in (("TowerBlue", 53.5, 10.2, 0), ("TowerBlue", 53.5, -10.2, 180), ("Stone", 49.6, 41.6, 0), ("Office", 49.6, -41.6, 0), ("Brick", -49.6, 41.6, 180), ("Flats", -49.6, -41.6, 0),
                            ("TowerDark", 72, 0, 0), ("Piers", 74, 42, 0), ("Office", 76, -42, 90), ("Flats", 76, 66, 90), ("TowerDark", 50, 68, 0), ("Piers", 50, -66, 0), ("Brick", 76, -66, 0),
                            ("Office", -72, 0, 90), ("Stone", -73, 41.6, 90), ("Piers", -73, -42, 0), ("Stone", -50, -66, 0), ("Office", -50, 66, 0), ("Brick", -74, 66, 90), ("Flats", -76, -66, 90),
                            ("Flats", -14, 64, 0), ("Office", 12, 66, 0), ("Stone", -12, -63, 180), ("TowerDark", 12, -66, 0)):
        world.place(name, x, y, 0.15, yaw)
    rng = random.Random(4)
    for k in range(26):
        a = TAU * k / 26 + rng.uniform(-0.06, 0.06)
        r = rng.uniform(112, 160) if k % 2 else rng.uniform(165, 215)
        x, y = math.cos(a) * r, math.sin(a) * r
        if min(abs(abs(x) - SX), abs(abs(y) - SY)) < 18 and r < 165:
            r += 55
            x, y = math.cos(a) * r, math.sin(a) * r
        world.place(rng.choice(("FarGlass", "FarStone", "FarStone", "FarDark")), x, y, -rng.uniform(0, 14), rng.choice((0, 90, 180)))


def street(world):
    rng = random.Random(6)
    for k, (kind, paint) in enumerate((("sedan", "PaintWhite"), ("sedan", "PaintDark"), ("suv", "PaintSilver"), ("suv", "PaintBlue"), ("sedan", "PaintRed"), ("van", "PaintWhite"))):
        city.car(world.module(f"Car{k}"), kind, paint)
    parked = [(0, -18, 21.3, 0), (2, -8, 21.4, 180), (4, 6, 21.3, 0), (1, 20, 21.3, 180), (3, -14, 30.6, 0), (5, 8, 30.5, 180), (1, 21, -21.4, 0), (2, 3, -21.4, 0), (0, -22, -21.4, 180), (3, 14, -30.6, 180),
              (4, -36.6, 12, 90), (1, -36.6, -10, 90), (5, 27.3, 14, -90), (2, 27.3, -13, 90), (0, -27.3, 3, -90), (3, 36.7, -5, 90), (4, 45, 21.4, 0), (0, 52, -30.6, 180), (1, -52, 30.6, 180), (2, -50, -21.4, 0),
              (5, -33.6, 43, 88), (4, 33.8, -42, -90), (3, 30.4, 42, 92), (0, -30.2, -44, 90), (1, 80, 24.5, 0), (4, -82, -27.6, 0), (0, 34, 78, 90), (2, -30, -80, 90)]
    for k, x, y, yaw in parked:
        world.place(f"Car{k}", x, y, 0, yaw)
    for k, x, y, floor in ((1, -8.0, 46.5, 0), (2, 5.1, 46.4, 0), (4, 10.2, 46.5, 0), (0, -10.6, 46.4, 1), (5, 2.5, 46.3, 1), (3, 7.6, 46.5, 2), (1, -2.8, 46.4, 2), (0, 5.0, 46.5, 3), (2, -5.4, 46.4, 3), (4, 10.4, 36.6, 3), (3, -10, 36.6, 3)):
        world.place(f"Car{k}", x, y, 0.15 + floor * STORY, 90 if y > 40 else -90)
    city.bus(world.module("Bus"))
    city.bus(world.module("BusTeal"), "PaintSilver", "AwningTeal")
    world.place("Bus", -4, -28.6, 0, 0)
    world.place("BusTeal", -29.2, -14, 0, 90)
    world.place("Bus", 57.5, 27.5, 0, 82)               # these close the streets
    world.place("BusTeal", -57.5, -25, 0, 97)

    for k, (height, crown, seed) in enumerate(((6.4, 2.3, 11), (7.8, 2.8, 12), (5.2, 1.8, 13))):
        city.tree(world.module(f"Tree{k}"), height, seed, crown)
    spots = [(-24, 17.4, 0), (-15, 17.4, 2), (-5, 17.4, 0), (5, 17.4, 2), (23.6, 17.0, 0), (23.6, 6, 0), (23.6, -6, 2), (-23.6, 8, 0), (-24, -1, 2), (2, -17.8, 0), (10, -17.8, 2), (19, -17.8, 0), (-22, -17.9, 2),
             (-56, -15, 1), (-52, -9, 0), (-56.5, -4, 2), (-52.5, 4, 1), (-56, 11, 0), (-52, 16, 2), (-45, -15.5, 0), (-42, -8, 1), (-45.5, -4, 2), (-42, 5, 0), (-45, 12, 1), (-41.6, 16, 2),
             (22, -34, 0), (-22, -34, 0), (23, -46, 1), (-23.4, -47, 1), (21, 34, 2), (-20, 34, 2), (39.8, 34, 0), (39.8, -34, 0), (-39.8, 34, 0), (-39.8, -34, 0), (59, 34, 2), (-59, 34, 2), (59, -34, 2), (-59, -34, 2),
             (66, 34, 0), (66, -34, 1), (-66, 34, 1), (-66, -34, 0), (24, 56, 1), (-24, 56, 0), (24, -56, 1), (-24, -56, 0), (62, 12, 0), (62, -12, 2), (-63, 12, 0), (-63, -12, 2)]
    for x, y, k in spots:
        world.place(f"Tree{k}", x, y, 0.13, rng.uniform(-180, 180))
    pit = world.module("TreeGrate")
    pit.look.box((-0.75, 0.75), (-0.75, 0.75), (0, 0.012), "Frame")
    for x, y, k in spots:
        if not (-59 < x < -39.9 and abs(y) < 19) and abs(x) < 60 and abs(y) < 50:
            world.place("TreeGrate", x, y, 0.15)

    city.planter(world.module("Planter"))
    for x, y, yaw in ((-6.5, -6.5, 45), (6.5, 6.5, 45), (6.5, -6.5, -45), (-7.0, 5.4, -45), (12.5, 1.5, 90), (18.5, 9.5, 0), (17.5, -9, 0), (-13.5, 1.5, 90), (3, 13.2, 0), (4, -13, 0), (-21, 14, 90), (24, -13, 90),
                      (-17, -35.2, 0), (17, -35.2, 0), (-49, -9.7, 90), (-49, 9.7, 90), (47, 2.4, 90), (47, -2.4, 90), (41.5, 40, 90), (-41.0, -46, 90), (-41.0, 44, 90), (40.8, -44, 90)):
        world.place("Planter", x, y, 0.15, yaw)
    city.bench(world.module("Bench"))
    for x, y, yaw in ((0, 6.6, 0), (0, -6.6, 180), (-6.8, 0, 90), (6.8, 0, -90), (-49, -4.5, 90), (-49, 4.5, 90), (-49, 15, 90), (-49, -15, 90), (15, 14.6, 0), (20, 0, -90)):
        world.place("Bench", x, y, 0.15, yaw)
    city.parasol(world.module("Parasol0"), "AwningRed")
    city.parasol(world.module("Parasol1"), "PaintWhite")
    for k, (x, y) in enumerate(((-21, -4.5), (-17, -3.8), (-13.2, -5.2), (-10, -9.0), (-10.2, -13.4), (13, -12.5), (17, -13.6), (21, -12.4))):
        world.place(f"Parasol{k % 2}", x, y, 0.15, 25 * k)

    city.traffic_light(world.module("Signal"))
    for s in (-1, 1):
        for t in (-1, 1):
            cx, cy = s * SX, t * SY
            world.place("Signal", cx - HALF - 0.9, cy - HALF - 0.9, 0.15, 0)
            world.place("Signal", cx + HALF + 0.9, cy + HALF + 0.9, 0.15, 180)
            world.place("Signal", cx + HALF + 0.9, cy - HALF - 0.9, 0.15, 90)
            world.place("Signal", cx - HALF - 0.9, cy + HALF + 0.9, 0.15, -90)
    city.street_lamp(world.module("Lamp"))
    for x in (-54, -44, -20, -9, 2, 20, 44, 54):
        world.place("Lamp", x, SY + HALF + 0.7, 0.15, -90)
        world.place("Lamp", x + 1.5, -SY - HALF - 0.7, 0.15, 90)
    for y in (-14, -3, 12, 40, -42):
        world.place("Lamp", -SX - HALF - 0.7, y, 0.15, 0)
        world.place("Lamp", SX - HALF - 0.7, y + 2, 0.15, 0)
    city.shelter(world.module("Shelter"), roof="AwningTeal")
    world.place("Shelter", 6, 19.0, 0.15, 180)
    world.place("Shelter", -24.9, -9, 0.15, -90)
    kiosk = world.module("Kiosk", 0.015)
    kiosk.box((-1.5, 1.5), (-1.1, 1.1), (0, 2.6), "Panel")
    kiosk.look.box((-1.9, 1.9), (-1.6, 1.4), (2.6, 2.8), "AwningTeal")
    kiosk.look.box((-1.2, 1.2), (-1.13, -1.09), (1.05, 2.25), "GlassDark")
    kiosk.look.box((-1.3, 1.3), (-1.4, -1.09), (0.95, 1.03), "Timber")
    kiosk.look.box((-1.2, 1.2), (-1.62, -1.58), (2.35, 2.95), "SignOrange")
    for x, y, yaw in ((22, 11.5, -90), (19, 3.4, -80), (-40.9, 0, -90)):
        world.place("Kiosk", x, y, 0.15, yaw)
    bin_ = world.module("Bin")
    bin_.look.tube((0, 0, 0), (0, 0, 0.95), 0.28, "Frame", 14)
    bin_.look.tube((0, 0, 0.95), (0, 0, 1.05), 0.31, "Chrome", 14, 0.2)
    bin_.hull_box((-0.24, 0.24), (-0.24, 0.24), (0, 1))
    hydrant = world.module("Hydrant")
    hydrant.look.tube((0, 0, 0), (0, 0, 0.6), 0.12, "PaintRed", 12)
    hydrant.look.ball((0, 0, 0.6), 0.14, "PaintRed")
    hydrant.look.tube((-0.22, 0, 0.42), (0.22, 0, 0.42), 0.055, "PaintRed", 10)
    hydrant.look.tube((0, 0, 0), (0, 0, 0.05), 0.18, "PaintRed", 12)
    hydrant.hull_box((-0.14, 0.14), (-0.14, 0.14), (0, 0.7))
    for x, y in ((-12, 18.6), (15, 18.6), (24.8, 1), (-5, -18.8), (-39, 7), (38.9, 18), (12, -33), (-15, 33)):
        world.place("Bin", x, y, 0.15)
    for x, y in ((-24.8, 12), (9, -19), (-39, -17), (39, -34), (-9, 33)):
        world.place("Hydrant", x, y, 0.15)

    city.barrier(world.module("RoadBlock", 0.015), "CleanConcrete")     # road works at the ends of the streets
    works = world.module("WorksFence", 0.01)
    for x in (-0.9, 0.9):
        works.look.box((x - 0.04, x + 0.04), (-0.3, 0.3), (0, 0.06), "Frame")
        works.look.box((x - 0.03, x + 0.03), (-0.03, 0.03), (0, 1.15), "Frame")
    for k in range(6):
        works.look.box((-1.1 + k * 0.3667, -1.1 + (k + 1) * 0.3667), (-0.045, -0.015), (0.75, 1.05), "SignOrange" if k % 2 else "PaintWhite")
        works.look.box((-1.1 + k * 0.3667, -1.1 + (k + 1) * 0.3667), (-0.045, -0.015), (0.3, 0.5), "PaintWhite" if k % 2 else "SignOrange")
    works.hull_box((-1.1, 1.1), (-0.06, 0.06), (0, 1.15))
    for s in (-1, 1):
        for t in (-1, 1):
            for k in range(4):
                world.place("RoadBlock", s * 60.6, t * SY - 4.6 + k * 3.05, 0, 90)
                world.place("RoadBlock", s * SX - 4.6 + k * 3.05, t * 50.6, 0, 0)
            for k in range(3):
                world.place("WorksFence", s * 59.2, t * SY - 3 + 3 * k, 0, 90 * s)
                world.place("WorksFence", s * SX - 3 + 3 * k, t * 49.2, 0, 90 + 90 * t)
    for x, y, yaw in ((-22, 26.2, 90), (17, 26, 90), (-9, -25.6, 80), (24, -26, 90), (-32, 17, 0), (32.4, 7, 5), (-32, -4, 0), (32, -18, 0)):
        world.place("RoadBlock", x, y, 0, yaw)


SPAWNS = [(-56, 26, 0, 0), (56, -26, 0, 180), (32, 46.5, 0, -90), (-32, -47, 0, 90), (-49, 0, 0.15, 0), (47.0, 19, 0.15, 180), (9.5, 3, 0.15, 180), (-22, 2, 0.15, 0), (0, 36, 0.15, -90), (-3, -39.6, 1.35, 90), (12, -9.5, 0.15, 90),
          (-24, -40, 0.15, 90), (23, -39, 0.15, 90), (-5, 43, STORY + 0.15, -90), (41.5, -28.5, 0, 180), (-41, 29.5, 0, 0)]


def main():
    world = Map("M02", COLORS)
    ground(world)
    fountain(world)
    garage(world)
    museum(world)
    station(world)
    cafe(world)
    buildings(world)
    street(world)
    for name, module in world.modules.items():
        module.small = name in ("Bench", "Bin", "Hydrant", "TreeGrate", "Parasol0", "Parasol1", "WorksFence")
    world.finish(SPAWNS, ((0, 0, 6), (2 * X + 4, 2 * Y + 4, 20)), {"half_size": [X * 100, Y * 100], "water": []})


main()
