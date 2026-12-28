"""Strikepoint: shapes for the city maps: buildings that can be broken, wrecks, trees and street furniture.

Functions add to a Module (sp_map_kit.py), in metres, around the module's origin, standing on Z = 0.
"""
import math
import random

from mathutils import Euler, Matrix, Vector

TAU = math.tau


# ------------------------------------------------------------------ helpers
def turned(look, center, size, turn, mat):
    """A box turned by Euler angles in degrees."""
    m = Matrix.Translation(center) @ Euler([math.radians(a) for a in turn]).to_matrix().to_4x4()
    v = [tuple(m @ Vector((a * size[0] / 2, b * size[1] / 2, c * size[2] / 2))) for c in (-1, 1) for b in (-1, 1) for a in (-1, 1)]
    look.put(v, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], mat)


def chunk(look, center, size, rng, mat):
    """A broken piece of wall: a box with every corner pushed in."""
    m = Matrix.Translation(center) @ Euler([rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), rng.uniform(0, 6.3)]).to_matrix().to_4x4()
    v = [tuple(m @ Vector((a * size[0] / 2 * rng.uniform(0.55, 1), b * size[1] / 2 * rng.uniform(0.55, 1), c * size[2] / 2 * rng.uniform(0.6, 1))))
         for c in (-1, 1) for b in (-1, 1) for a in (-1, 1)]
    look.put(v, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], mat)


def loft(look, rings, mat, caps=True):
    n = len(rings[0])
    look.put([p for ring in rings for p in ring],
             [(r * n + i, r * n + (i + 1) % n, (r + 1) * n + (i + 1) % n, (r + 1) * n + i) for r in range(len(rings) - 1) for i in range(n)]
             + ([tuple(range(n))[::-1], tuple(range((len(rings) - 1) * n, len(rings) * n))] if caps else []), mat)


class Side:
    """Maps a wall's own (along, up, out) to the module."""

    def __init__(self, corner, out):
        self.c, self.n = corner, out
        self.t = (-out[1], out[0])                      # along x up = out

    def __call__(self, u, v, d=0.0):
        return (self.c[0] + self.t[0] * u + self.n[0] * d, self.c[1] + self.t[1] * u + self.n[1] * d, self.c[2] + v)

    def quad(self, look, u, v, d, mat):
        look.put([self(u[0], v[0], d), self(u[1], v[0], d), self(u[1], v[1], d), self(u[0], v[1], d)], [(0, 1, 2, 3)], mat)

    def box(self, look, u, v, d, mat):
        """Without the face that touches the wall."""
        p = [self(a, b, c) for c in d for b in v for a in u]
        look.put(p, [(4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], mat)

    def hole(self, look, w, h, u, v, deep, wall, pane, reveal=None):
        """A wall of w x h with one opening that is closed by a pane at the given depth."""
        (u0, u1), (v0, v1) = u, v
        for a, b in (((0, u0), (0, h)), ((u1, w), (0, h)), ((u0, u1), (0, v0)), ((u0, u1), (v1, h))):
            if a[1] - a[0] > 1e-4 and b[1] - b[0] > 1e-4:
                self.quad(look, a, b, 0, wall)
        reveal = reveal or wall
        i = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        for a, b in zip(i, i[1:] + i[:1]):
            look.put([self(*b, 0), self(*a, 0), self(*a, -deep), self(*b, -deep)], [(3, 2, 1, 0)], reveal)
        if pane:
            self.quad(look, u, v, -deep, pane)

    def bars(self, look, u, v, d, upright, level, mat, wide=0.06):
        for k in range(1, upright):
            x = u[0] + (u[1] - u[0]) * k / upright
            self.quad(look, (x - wide / 2, x + wide / 2), v, d, mat)
        for k in range(1, level):
            z = v[0] + (v[1] - v[0]) * k / level
            self.quad(look, u, (z - wide / 2, z + wide / 2), d + 0.005, mat)


# ------------------------------------------------------------------ fronts: one bay of one floor
def front(style, look, s, w, h, floor, rng, state):
    """state: 'whole', 'old' (some panes gone) or 'blown' (nothing left in the opening)."""
    wall, trim, glass, bar = style["wall"], style["trim"], style["glass"], style["bar"]
    if state != "whole" and (state == "blown" or rng.random() < 0.45):
        glass = "Dark"
    bars = state == "whole" or (state == "old" and rng.random() < 0.7)
    kind = style["kind"]
    if floor == 0 and style.get("shop"):
        s.hole(look, w, h, (0.25, w - 0.25), (0.45, h - 0.9), 0.35, trim, glass)
        if bars:
            s.bars(look, (0.25, w - 0.25), (0.45, h - 0.9), -0.33, 3, 1, bar, 0.09)
        s.box(look, (0, w), (h - 0.35, h - 0.08), (0, 0.18), trim)
        if style.get("awning") and rng.random() < 0.75:
            cloth = rng.choice(style["awning"])
            a = [s(0.15, h - 0.95, 0.05), s(w - 0.15, h - 0.95, 0.05), s(w - 0.15, h - 1.5, 1.25), s(0.15, h - 1.5, 1.25), s(w - 0.15, h - 1.72, 1.25), s(0.15, h - 1.72, 1.25)]
            look.put(a + [(p[0], p[1], p[2] - 0.015) for p in a], [(0, 3, 2, 1), (3, 5, 4, 2), (6, 7, 8, 9), (9, 8, 10, 11)], cloth)
        return
    if kind == "punched":                               # single windows in a solid wall
        u, v = (w * 0.24, w * 0.76), (h * 0.26, h * 0.80)
        s.hole(look, w, h, u, v, 0.24, wall, glass)
        if bars:
            s.bars(look, u, v, -0.22, 2, 2, bar)
        s.box(look, (u[0] - 0.12, u[1] + 0.12), (v[0] - 0.14, v[0]), (0, 0.10), trim)
        s.box(look, (u[0] - 0.12, u[1] + 0.12), (v[1], v[1] + 0.20), (0, 0.05), trim)
    elif kind == "piers":                               # upright ribs with a panel under each window
        u, v = (0.42, w - 0.42), (h * 0.30, h * 0.92)
        s.hole(look, w, h, u, v, 0.30, wall, glass)
        if bars:
            s.bars(look, u, v, -0.28, 3, 2, bar)
        s.box(look, (-0.24, 0.24), (0, h), (0, 0.26), trim)
        s.box(look, (u[0] + 0.1, u[1] - 0.1), (h * 0.06, h * 0.24), (0, 0.05), trim)
    elif kind == "ribbon":                              # long bands of glass
        v = (h * 0.34, h * 0.86)
        s.hole(look, w, h, (0, w), v, 0.16, wall, glass)
        s.bars(look, (0, w), v, -0.13, 3, 1, bar, 0.08)
        s.box(look, (0, w), (v[0] - 0.06, v[0]), (0, 0.06), trim)
    elif kind == "curtain":                             # all glass
        s.quad(look, (0, w), (0, h), 0, glass)
        s.quad(look, (0, w), (0, h * 0.20), 0.012, style.get("band", glass))
        for x in (0, w / 2):
            s.box(look, (x - 0.035, x + 0.035), (0, h), (0, 0.11), bar)
        s.box(look, (0, w), (h * 0.20, h * 0.20 + 0.05), (0, 0.06), bar)


def crumble(look, style, x, y, z, bay, tall, outer, edge, rng):
    """The last storey beside a collapse: a floor full of debris and broken pieces of wall."""
    look.put([(x, y, z), (x + bay, y, z), (x + bay, y + bay, z), (x, y + bay, z)], [(0, 1, 2, 3)], "Rubble")
    corners = {(1, 0): (x + bay, y), (0, 1): (x + bay, y + bay), (-1, 0): (x, y + bay), (0, -1): (x, y)}
    for d in outer:
        s = Side((*corners[d], z), d)
        rise = rng.uniform(0.25, 1.0)
        n = 9
        for t in range(n):
            rise = min(1.0, max(0.05, rise + rng.uniform(-0.32, 0.32)))
            top = tall * rise
            if 1 < t < n - 2 and rng.random() < 0.75:
                top = min(top, tall * 0.27)             # the window was here
            s.box(look, (bay * t / n, bay * (t + 1) / n), (0, top), (-0.32, 0), style["wall"])
            p = [s(u, v, d2) for v in (0, top) for d2, u in ((-0.32, bay * t / n), (-0.32, bay * (t + 1) / n))]
            look.put(p, [(1, 0, 2, 3)], "Inside")
    for d in edge:
        s = Side((*corners[d], z), d)
        n = 9
        reach = [rng.uniform(0.0, 1.3) for _ in range(n)]
        shard = [s(0, -0.28), s(bay, -0.28)] + [s(bay * (1 - t / (n - 1)), -0.28 - 0.25 * reach[t], reach[t]) for t in range(n)]
        m = len(shard)
        look.put(shard + [(p[0], p[1], p[2] + 0.28) for p in shard], [tuple(range(m))[::-1], tuple(range(m, 2 * m))] + [(a, (a + 1) % m, m + (a + 1) % m, m + a) for a in range(m)], "Rubble")
        for t in range(6):
            u = bay * (0.08 + 0.16 * t)
            look.tube(s(u, -0.14, 0.1), s(u + rng.uniform(-0.3, 0.3), -0.2 - rng.uniform(0, 0.8), rng.uniform(0.9, 2.0)), 0.014, "Rusted", 4)
    for _ in range(9):
        size = rng.uniform(0.2, 1.2)
        chunk(look, (x + rng.random() * bay, y + rng.random() * bay, z + size * 0.15), (size * 1.3, size, size * 0.5), rng, rng.choice(("Rubble", "Rubble", style["wall"])))


def building(m, nx, ny, floors, style, gone=(), state="old", bay=3.6, h=3.4, ground=4.3, seed=1, solid=True, roof_things=True):
    """A block of nx x ny bays. gone: function(i, j, k) that says which cells are missing, or nothing."""
    rng = random.Random(seed)
    look = m.look
    missing = gone if callable(gone) else (lambda i, j, k: False)
    cells = {(i, j, k) for i in range(nx) for j in range(ny) for k in range(floors) if not missing(i, j, k)}
    cells = {c for c in cells if all((c[0], c[1], k) in cells for k in range(c[2]))}       # nothing floats
    x0, y0 = -nx * bay / 2, -ny * bay / 2
    level = lambda k: 0.0 if k == 0 else ground + (k - 1) * h
    broken = bool(gone)
    beside = ((1, 0), (-1, 0), (0, 1), (0, -1))
    crumbled = {(i, j, k) for i, j, k in cells if k and (i, j, k + 1) not in cells
                and any(0 <= i + a < nx and 0 <= j + b < ny and (i + a, j + b, k) not in cells for a, b in beside) or broken and k and (i, j, k + 1) not in cells and k < floors - 1}
    for i, j, k in sorted(cells):
        z, tall = level(k), (ground if k == 0 else h)
        if (i, j, k) in crumbled:
            crumble(look, style, x0 + i * bay, y0 + j * bay, z, bay, tall, [d for d in beside if not (0 <= i + d[0] < nx and 0 <= j + d[1] < ny)],
                    [d for d in beside if 0 <= i + d[0] < nx and 0 <= j + d[1] < ny and (i + d[0], j + d[1], k) not in cells], rng)
            continue
        around = {(1, 0): (x0 + (i + 1) * bay, y0 + j * bay), (0, 1): (x0 + (i + 1) * bay, y0 + (j + 1) * bay),
                  (-1, 0): (x0 + i * bay, y0 + (j + 1) * bay), (0, -1): (x0 + i * bay, y0 + j * bay)}
        top = (i, j, k + 1) not in cells
        for (dx, dy), corner in around.items():
            s = Side((*corner, z), (dx, dy))
            if (i + dx, j + dy, k) in cells and (i + dx, j + dy, k) not in crumbled:
                continue
            outer = not (0 <= i + dx < nx and 0 <= j + dy < ny)
            if outer:
                hurt = broken and (top or any((i + a, j + b, k) not in cells and 0 <= i + a < nx and 0 <= j + b < ny for a, b in beside))
                front(style, look, s, bay, tall, k, rng, "blown" if hurt else state)
                if top and not broken or top and k == floors - 1:
                    s.box(look, (-0.12, bay + 0.12), (tall - 0.10, tall + 0.18), (-0.02, 0.24), style["trim"])
                    s.box(look, (0, bay), (tall, tall + 0.8), (-0.30, 0.0), style["wall"])
                    inner = Side((*s(bay, 0, -0.30)[:2], z), (-dx, -dy))
                    inner.quad(look, (0, bay), (tall, tall + 0.8), 0, style["wall"])
            else:                                       # cut open
                s.quad(look, (0, bay), (0, tall), -0.5 - rng.random() * 0.4, "Inside")
                for u in (0.0, bay):
                    s.box(look, (u - 0.2, u + 0.2), (0, tall), (-0.5, 0.0), "ConcreteDark")
                reach = [rng.uniform(0.1, 1.5) for _ in range(5)]
                for low in ((tall - 0.28,) if not top else ()) + ((0.0,) if k else ()):
                    shard = [s(0, low), s(bay, low)] + [s(bay * (1 - t / 4), low, reach[t]) for t in range(5)]
                    look.put(shard + [(p[0], p[1], p[2] + 0.26) for p in shard],
                             [tuple(range(7))[::-1], tuple(range(7, 14))] + [(a, (a + 1) % 7, 7 + (a + 1) % 7, 7 + a) for a in range(7)], "Rubble")
                    for t in range(4):
                        u = bay * (0.15 + 0.23 * t)
                        look.tube(s(u, low + 0.13, 0.2), s(u + rng.uniform(-0.2, 0.2), low + 0.13 - rng.uniform(0, 0.5), reach[t] + rng.uniform(0.3, 1.0)), 0.014, "Rusted", 4)
        if top:
            a, b = (x0 + i * bay, x0 + (i + 1) * bay), (y0 + j * bay, y0 + (j + 1) * bay)
            zz = z + tall
            look.put([(a[0], b[0], zz), (a[1], b[0], zz), (a[1], b[1], zz), (a[0], b[1], zz)], [(0, 1, 2, 3)], "Roof" if state != "whole" else style.get("roof", "CleanGrey"))
            if broken and k < floors - 1:
                for _ in range(5):
                    size = rng.uniform(0.3, 1.3)
                    chunk(look, (rng.uniform(*a), rng.uniform(*b), zz + size * 0.15), (size, size * 0.8, size * 0.5), rng, "Rubble")
                if rng.random() < 0.6:                  # a stump of the wall above
                    s = Side((a[0], b[0], zz), (0, -1))
                    s.box(look, (0, bay * rng.uniform(0.3, 0.8)), (0, rng.uniform(0.6, 2.2)), (-0.3, 0), style["wall"])
    height = level(floors)
    if roof_things and (nx // 2, ny // 2, floors - 1) in cells:
        x, y = x0 + (nx // 2 + 0.5) * bay, y0 + (ny // 2 + 0.5) * bay
        look.box((x - 1.6, x + 1.6), (y - 1.4, y + 1.4), (height, height + 2.6), style["trim"])
        look.box((x - 1.75, x + 1.75), (y - 1.55, y + 1.55), (height + 2.6, height + 2.75), style["trim"])
        for k in range(2):
            look.box((x + 2.2 + k * 1.5, x + 3.3 + k * 1.5), (y - 0.9, y + 0.4), (height + 0.1, height + 1.0), style["bar"])
    if solid:
        m.hull_box((x0, -x0), (y0, -y0), (0, height))
    return height


def ivy(m, s, w, low, high, rng, amount=5):
    """Hanging leaves on a wall. s: Side."""
    for _ in range(amount):
        middle, top, spread = rng.uniform(0, w), rng.uniform(low, high), rng.uniform(1.2, 3.6)
        for _ in range(rng.randint(6, 12)):
            wide = rng.uniform(0.9, 2.1)
            u = min(max(rng.gauss(middle, spread * 0.6) - wide / 2, 0), max(w - wide, 0))
            v = top - abs(u + wide / 2 - middle) * rng.uniform(0.2, 1.2) + rng.uniform(-0.3, 0.6)
            long, d = wide * rng.uniform(0.9, 1.9), rng.uniform(0.05, 0.22)
            m.card([s(u, v - long, d + 0.04), s(u + wide, v - long, d + 0.04), s(u + wide, v, d), s(u, v, d)], 3, rng.random() < 0.5)


# ------------------------------------------------------------------ plants and rubble
def tree(m, height=7.0, seed=1, crown=2.6, leaves=130):
    rng = random.Random(seed)
    look = m.look
    fork = height * 0.36
    bend = (rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3))
    top = (bend[0], bend[1], fork)
    look.tube((0, 0, -0.2), (bend[0] * 0.4, bend[1] * 0.4, fork * 0.5), 0.21, "Bark", 9, 0.16)
    look.tube((bend[0] * 0.4, bend[1] * 0.4, fork * 0.5), top, 0.16, "Bark", 9, 0.13)
    ends = []
    for k in range(7):
        a = TAU * k / 7 + rng.uniform(-0.3, 0.3)
        reach, up = crown * rng.uniform(0.45, 0.8), rng.uniform(0.25, 0.85) * (height - fork)
        mid = (top[0] + math.cos(a) * reach * 0.5, top[1] + math.sin(a) * reach * 0.5, fork + up * 0.6)
        end = (top[0] + math.cos(a) * reach, top[1] + math.sin(a) * reach, fork + up)
        look.tube(top, mid, 0.085, "Bark", 6, 0.055)
        look.tube(mid, end, 0.055, "Bark", 5, 0.02)
        ends += [mid, end]
    middle = Vector((top[0], top[1], fork + (height - fork) * 0.52))
    for k in range(leaves):
        z = 1 - 2 * (k + 0.5) / leaves
        a = k * 2.39996
        flat = math.sqrt(1 - z * z)
        out = Vector((math.cos(a) * flat, math.sin(a) * flat, z))
        far = rng.uniform(0.45, 1.0)
        spot = middle + Vector((out.x * crown, out.y * crown, out.z * (height - fork) * 0.56)) * far
        size = rng.uniform(0.55, 1.05) * crown / 2.6
        face = (out + Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.2, 1.2))) * 0.6).normalized()
        side = face.cross(Vector((0, 0, 1)))
        side = (side if side.length > 0.1 else Vector((1, 0, 0))).normalized()
        up = side.cross(face)
        spin = rng.uniform(0, TAU)
        side, up = side * math.cos(spin) + up * math.sin(spin), up * math.cos(spin) - side * math.sin(spin)
        m.card([tuple(spot + side * a * size + up * b * size) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], rng.randrange(2))
    m.hull_box((-0.2, 0.2), (-0.2, 0.2), (0, fork))


def weeds(m, seed, reach=1.6, count=9, size=0.9):
    rng = random.Random(seed)
    for _ in range(count):
        x, y = rng.gauss(0, reach * 0.5), rng.gauss(0, reach * 0.5)
        a, big = rng.uniform(0, TAU), size * rng.uniform(0.6, 1.25)
        dx, dy = math.cos(a) * big * 0.6, math.sin(a) * big * 0.6
        lean = rng.uniform(-0.15, 0.15)
        m.card([(x - dx, y - dy, -0.05), (x + dx, y + dy, -0.05), (x + dx - dy * lean, y + dy + dx * lean, big), (x - dx - dy * lean, y - dy + dx * lean, big)], 2, rng.random() < 0.5)


def rubble(m, reach, high, seed, count=46, mat="Rubble", solid=True):
    """A heap: a low mound with broken pieces on it."""
    rng = random.Random(seed)
    n = 14
    rings = []
    for t, share in ((1.0, 0.0), (0.8, 0.22), (0.5, 0.62), (0.2, 0.95)):
        rings.append([(math.cos(TAU * i / n) * reach * t * rng.uniform(0.85, 1.1), math.sin(TAU * i / n) * reach * t * rng.uniform(0.85, 1.1), high * share * rng.uniform(0.8, 1.1) - 0.05) for i in range(n)])
    loft(m.look, rings, "Earth" if mat == "Rubble" else mat)
    for _ in range(count):
        a, t = rng.uniform(0, TAU), rng.random() ** 0.7
        size = rng.uniform(0.18, 0.95) * (1.2 - 0.5 * t)
        chunk(m.look, (math.cos(a) * reach * t, math.sin(a) * reach * t, high * max(0.0, 1 - t ** 1.3) + size * 0.12), (size * 1.3, size, size * 0.55), rng, rng.choice((mat, mat, "ConcreteDark" if mat == "Rubble" else mat)))
    for _ in range(count // 6):
        a = rng.uniform(0, TAU)
        p = (math.cos(a) * reach * 0.4, math.sin(a) * reach * 0.4, high * 0.6)
        m.look.tube(p, (p[0] + rng.uniform(-1, 1), p[1] + rng.uniform(-1, 1), p[2] + rng.uniform(0.3, 1.1)), 0.016, "Rusted", 4)
    if solid:
        ring = lambda t: [(math.cos(TAU * i / 8) * reach * t, math.sin(TAU * i / 8) * reach * t) for i in range(8)]
        low, up = ring(0.95), ring(0.25)
        m.pieces.append(([(x, y, 0) for x, y in low] + [(x, y, high) for x, y in up],
                         [tuple(range(8))[::-1], tuple(range(8, 16))] + [(i, (i + 1) % 8, 8 + (i + 1) % 8, 8 + i) for i in range(8)]))


# ------------------------------------------------------------------ vehicles, nose towards +X
CAR = {     # stations: x, half width, underside, waist, then the cabin: rear foot, rear roof, front roof, front foot, roof height
    "sedan": (((-2.28, 0.70, 0.42, 0.78), (-2.18, 0.82, 0.30, 0.93), (-1.70, 0.88, 0.22, 0.98), (-0.9, 0.90, 0.20, 0.97), (0.3, 0.90, 0.20, 0.95), (1.05, 0.89, 0.20, 0.93),
               (1.65, 0.87, 0.22, 0.86), (2.12, 0.80, 0.28, 0.74), (2.28, 0.66, 0.38, 0.60)), (-1.85, -1.15, 0.25, 1.05, 1.46)),
    "suv": (((-2.25, 0.78, 0.45, 0.90), (-2.18, 0.88, 0.36, 1.08), (-1.6, 0.93, 0.28, 1.13), (-0.8, 0.94, 0.26, 1.13), (0.3, 0.94, 0.26, 1.12), (1.05, 0.93, 0.26, 1.10),
             (1.65, 0.92, 0.28, 1.04), (2.12, 0.86, 0.34, 0.90), (2.26, 0.74, 0.44, 0.74)), (-2.10, -1.85, 0.45, 1.10, 1.76)),
    "van": (((-2.75, 0.92, 0.40, 1.10), (-2.70, 0.98, 0.34, 1.18), (-1.6, 1.0, 0.28, 1.20), (-0.4, 1.0, 0.26, 1.20), (0.8, 1.0, 0.26, 1.18), (1.5, 0.99, 0.26, 1.14),
             (2.0, 0.97, 0.28, 1.06), (2.5, 0.90, 0.34, 0.94), (2.66, 0.78, 0.44, 0.78)), (-2.72, -2.68, 0.95, 1.75, 2.25)),
}


def car(m, kind="sedan", paint="PaintWhite", wreck=False, seed=1):
    rng = random.Random(seed)
    look = m.look
    stations, (rear, rear_top, front_top, front_foot, roof) = CAR[kind]
    glass, tyre, rim = ("Dark", "Rubber", "Rusted") if wreck else ("GlassDark", "CleanRubber", "Chrome")
    rings = []
    fine = 4
    for t in range((len(stations) - 1) * fine + 1):     # a smooth curve through the stations
        i, f = divmod(t, fine)
        f /= fine
        p = [stations[min(max(i + o, 0), len(stations) - 1)] for o in (-1, 0, 1, 2)]
        x, half, low, waist = (0.5 * (2 * p[1][c] + (p[2][c] - p[0][c]) * f + (2 * p[0][c] - 5 * p[1][c] + 4 * p[2][c] - p[3][c]) * f * f
                                      + (3 * p[1][c] - p[0][c] - 3 * p[2][c] + p[3][c]) * f ** 3) for c in range(4))
        d = waist - low
        profile = [(0.0, low), (half * 0.80, low), (half * 0.93, low + d * 0.06), (half * 0.975, low + d * 0.18), (half, low + d * 0.42), (half * 0.998, low + d * 0.60), (half * 0.985, low + d * 0.76),
                   (half * 0.955, low + d * 0.90), (half * 0.90, waist - 0.005), (half * 0.80, waist + 0.02), (half * 0.45, waist + 0.045), (0.0, waist + 0.055)]
        ring = [(x, -y, z) for y, z in profile] + [(x, y, z) for y, z in profile[-2:0:-1]]
        if wreck:
            ring = [(q[0], q[1] * (1 + 0.012 * math.sin(7 * x + 3 * seed)), q[2] - 0.03 * abs(math.sin(4.1 * x + seed)) * (q[2] > waist - 0.05)) for q in ring]
        rings.append(ring)
    loft(look, rings, paint)
    waist = stations[3][3]
    foot, top = stations[3][1] * 0.90, stations[3][1] * 0.70
    if wreck:
        roof -= 0.06
    low = [(rear, -foot, waist), (front_foot, -foot, waist), (front_foot, foot, waist), (rear, foot, waist)]
    up = [(rear_top, -top, roof - 0.05), (front_top, -top, roof - 0.05), (front_top, top, roof - 0.05), (rear_top, top, roof - 0.05)]
    middle = [tuple((a[c] + b[c]) / 2 + (0.045 * math.copysign(1, a[1]) if c == 1 else 0.05 if c == 0 and a[0] > 0 else 0) for c in range(3)) for a, b in zip(low, up)]
    for a, b in ((low, middle), (middle, up)):
        look.put(a + b, [(0, 1, 5, 4), (2, 3, 7, 6)], glass if kind != "van" else paint)
        look.put(a + b, [(1, 2, 6, 5), (3, 0, 4, 7)], glass)
        for p, q in zip(a, b):
            look.tube(p, q, 0.05, paint, 8)
    lid = lambda grow, z: [(rear_top - grow, -top - grow, z), ((rear_top + front_top) / 2, -top - grow - 0.015, z + 0.02), (front_top + grow, -top - grow, z), (front_top + grow + 0.03, 0, z + 0.015),
                           (front_top + grow, top + grow, z), ((rear_top + front_top) / 2, top + grow + 0.015, z + 0.02), (rear_top - grow, top + grow, z), (rear_top - grow - 0.03, 0, z + 0.015)]
    loft(look, [lid(0.0, roof - 0.09), lid(0.045, roof - 0.055), lid(0.0, roof - 0.015), lid(-0.14, roof + 0.015), lid(-0.32, roof + 0.03)], paint)
    for s in (-1, 1):
        for t in (0.42, 0.45) if kind != "van" else ():
            x = rear + (front_foot - rear) * t
            look.tube((x, s * (foot + 0.005), waist), (rear_top + (front_top - rear_top) * t, s * (top + 0.005), roof - 0.03), 0.035, paint, 5)
        if kind == "van":
            half = (waist + roof - 0.05) / 2            # the side bulges in the middle, so the pane has two parts
            pane = [(1.56, 0.62, foot + 0.018, waist + 0.05), (1.20, 0.62, (foot + top) / 2 + 0.057, half), (1.00, 0.62, (foot + 2.2 * top) / 3.2 + 0.034, half + (roof - half) * 0.60)]
            for (x0, x1, y0, z0), (x2, x3, y1, z1) in zip(pane, pane[1:]):
                look.put([(x0, s * y0, z0), (x1, s * y0, z0), (x3, s * y1, z1), (x2, s * y1, z1)], [(0, 1, 2, 3) if s > 0 else (3, 2, 1, 0)], glass)
        wide = stations[3][1]
        axle = (stations[2][0] + 0.18, stations[6][0] - 0.22)
        for x in axle:
            gone = wreck and rng.random() < 0.3
            arch = [(x + 0.43 * math.cos(math.pi * t / 10), s * (wide - 0.002), 0.36 + 0.43 * math.sin(math.pi * t / 10)) for t in range(11)]
            look.path(arch, 0.026, paint, 6)
            look.tube((x, s * (wide - 0.24), 0.36), (x, s * (wide + 0.006), 0.36), 0.42, "Dark" if wreck else "CleanRubber", 20)
            if not gone:
                look.tube((x, s * (wide - 0.22), 0.33), (x, s * (wide + 0.022), 0.33), 0.33, tyre, 20)
                look.tube((x, s * (wide - 0.05), 0.33), (x, s * (wide + 0.032), 0.33), 0.215, rim, 12, 0.19)
        if not wreck:
            nose, tail = stations[-1], stations[0]
            look.block((nose[0] - 0.07, s * nose[1] * 0.80, nose[3] - 0.03), (0.16, 0.36, 0.13), "PaintDark")
            for lens, size in ((0.70, 0.050), (0.90, 0.044)):       # two lamps in a dark housing on each side
                look.tube((nose[0] - 0.02, s * nose[1] * lens, nose[3] - 0.03), (nose[0] + 0.018, s * nose[1] * lens, nose[3] - 0.03), size + 0.010, "Chrome", 14)
                look.tube((nose[0] - 0.01, s * nose[1] * lens, nose[3] - 0.03), (nose[0] + 0.024, s * nose[1] * lens, nose[3] - 0.03), size, "LampGlass", 14, size * 0.7)
            look.block((nose[0] - 0.09, s * nose[1] * 0.99, nose[3] - 0.03), (0.10, 0.05, 0.08), "SignalAmber")
            look.block((tail[0] + 0.02, s * tail[1] * 0.92, tail[3] + 0.02), (0.10, 0.26, 0.13), "SignalRed")
            look.block((tail[0] + 0.03, s * tail[1] * 0.60, tail[3] + 0.02), (0.08, 0.12, 0.11), "LampGlass")
            look.tube((front_foot - 0.15, s * (foot - 0.02), waist + 0.05), (front_foot - 0.13, s * (wide + 0.05), waist + 0.09), 0.018, "PaintDark", 6)
            look.tube((front_foot - 0.19, s * (wide + 0.09), waist + 0.10), (front_foot - 0.06, s * (wide + 0.08), waist + 0.10), 0.070, paint, 10, 0.035)
            look.tube((front_foot - 0.200, s * (wide + 0.09), waist + 0.10), (front_foot - 0.188, s * (wide + 0.09), waist + 0.10), 0.060, "Chrome", 10)
        for x in (-0.86, 0.10, 1.02) if kind != "van" else (0.72, 1.62):
            look.box((x - 0.006, x + 0.006), sorted((s * (wide - 0.03), s * (wide + 0.003))), (0.36, waist - 0.12), "Dark")
        for x in (-0.62, 0.34) if kind != "van" else (0.9,):
            look.box((x - 0.10, x + 0.10), sorted((s * (wide - 0.02), s * (wide + 0.022))), (waist - 0.17, waist - 0.135), paint if wreck else "Chrome")
    front, back = stations[-1][0], stations[0][0]
    look.block((front - 0.02, 0, 0.45), (0.12, 1.25, 0.16), "Dark" if wreck else "PaintDark")
    look.block((front - 0.10, 0, 0.62), (0.20, 0.72, 0.09), "Dark" if wreck else "PaintDark")
    look.block((back + 0.03, 0, 0.62), (0.08, 0.52, 0.12), "Dark" if wreck else "PaintWhite")
    if not wreck:
        nose = stations[-1]
        for k in range(4):                              # grille, plate, a lip along the bumper, wipers
            look.block((front - 0.005, 0, 0.60 + 0.030 * k), (0.03, 0.66, 0.010), "Chrome")
        look.block((front + 0.045, 0, 0.45), (0.012, 0.50, 0.105), "PaintWhite")
        look.path([(front - 0.42, -nose[1] * 1.04, 0.36), (front - 0.10, -nose[1] * 0.92, 0.35), (front + 0.03, -nose[1] * 0.5, 0.35), (front + 0.05, 0, 0.35), (front + 0.03, nose[1] * 0.5, 0.35),
                   (front - 0.10, nose[1] * 0.92, 0.35), (front - 0.42, nose[1] * 1.04, 0.36)], 0.035, "PaintDark", 6)
        for y in (-0.45, 0.10):
            look.tube((front_foot + 0.03, y, waist + 0.03), (front_foot - 0.10, y + 0.42, waist + 0.10), 0.010, "Dark", 5)
    if wreck:
        for s in (-1, 1):
            look.block((front - 0.12, s * stations[-1][1] * 0.80, stations[-1][3] - 0.02), (0.22, 0.32, 0.12), "Dark")
    wide = stations[3][1]
    m.hull_box((back, front), (-wide, wide), (0.1, waist))
    m.hull_box((rear * 0.9, front_foot * 0.8), (-foot, foot), (waist, roof - 0.05))


def bus(m, paint="PaintWhite", band="PaintBlue", glass="GlassDark", rim="Chrome", length=11.0):
    look = m.look
    a, w, low, top = length / 2, 1.25, 0.35, 3.05
    round_box = lambda x, k: [(x, -w * k, low), (x, w * k, low), (x, w * k, top - 0.25), (x, (w - 0.18) * k, top), (x, -(w - 0.18) * k, top), (x, -w * k, top - 0.25)]
    loft(look, [round_box(-a, 0.94), round_box(-a + 0.2, 1), round_box(a - 0.35, 1), round_box(a, 0.93)], paint)
    for s in (-1, 1):
        n = 7
        for k in range(n):
            x0 = -a + 0.7 + k * (length - 1.5) / n
            look.box((x0 + 0.06, x0 + (length - 1.5) / n - 0.06), sorted((s * w, s * (w + 0.015))), (1.35, 2.45), glass)
        look.box((-a + 0.3, a - 0.45), sorted((s * w, s * (w + 0.012))), (0.72, 1.02), band)
        for x in (-a + 2.6, a - 2.4):
            look.tube((x, s * (w - 0.3), 0.50), (x, s * (w + 0.008), 0.50), 0.60, "PaintDark", 20)
            look.tube((x, s * (w - 0.3), 0.48), (x, s * (w + 0.022), 0.48), 0.48, "CleanRubber", 20)
            look.tube((x, s * (w - 0.1), 0.48), (x, s * (w + 0.034), 0.48), 0.27, rim, 12)
    look.box((a - 0.03, a + 0.02), (-1.02, 1.02), (1.15, 2.55), glass)
    look.box((a - 0.03, a + 0.03), (-0.75, 0.75), (2.62, 2.86), "SignOrange")
    look.box((-a - 0.01, -a + 0.03), (-0.95, 0.95), (1.5, 2.4), glass)
    m.hull_box((-a, a), (-w, w), (0.1, top))


def tank(m):
    """A burnt-out armoured vehicle."""
    look = m.look
    hull = [(-3.1, 0.55), (-3.0, 1.25), (1.9, 1.25), (3.2, 0.85), (2.7, 0.45), (-2.7, 0.45)]
    loft(look, [[(x, y, z) for x, z in hull[::-1]] for y in (-1.05, 1.05)], "OldGreen")
    for s in (-1, 1):
        track = [(-3.05, 0.60), (-2.6, 0.06), (2.35, 0.06), (3.0, 0.62), (2.7, 0.98), (-2.8, 0.98)]
        look.put([(x, s * 1.62, z) for x, z in track] + [(x, s * 1.06, z) for x, z in track],
                 [tuple(range(6)) if s < 0 else tuple(range(6))[::-1]] + [(i, 6 + i, 6 + (i + 1) % 6, (i + 1) % 6) if s < 0 else (i, (i + 1) % 6, 6 + (i + 1) % 6, 6 + i) for i in range(6)], "Rusted")
        for k in range(6):
            x = -2.35 + k * 0.92
            look.tube((x, s * 1.55, 0.42), (x, s * 1.68, 0.42), 0.36, "OldGreen", 16)
            look.tube((x, s * 1.6, 0.42), (x, s * 1.72, 0.42), 0.12, "Rusted", 10)
        look.box((-3.0, 2.6), sorted((s * 1.02, s * 1.70)), (1.02, 1.10), "OldGreen")
    turret = lambda z, k: [(1.35 * k, -0.55 * k, z), (1.35 * k, 0.55 * k, z), (0.4, 1.05 * k, z), (-1.6 * k, 0.95 * k, z), (-1.6 * k, -0.95 * k, z), (0.4, -1.05 * k, z)]
    loft(look, [turret(1.25, 1.0), turret(1.55, 1.05), turret(1.98, 0.72)], "OldGreen")
    look.tube((1.0, 0, 1.62), (4.3, 0.25, 1.50), 0.085, "Rusted", 12, 0.07)
    look.tube((4.1, 0.235, 1.507), (4.45, 0.262, 1.495), 0.12, "Rusted", 12)
    look.tube((-0.4, 0.35, 1.9), (-0.4, 0.35, 2.12), 0.32, "Rusted", 14)
    m.hull_box((-3.1, 3.1), (-1.65, 1.65), (0, 1.2))
    m.hull_box((-1.6, 1.4), (-1.0, 1.0), (1.2, 2.0))


# ------------------------------------------------------------------ street furniture
def barrier(m, mat="Concrete", length=3.0):
    """Concrete road barrier along X, chest high when crouched."""
    shape = [(-0.30, 0), (0.30, 0), (0.30, 0.10), (0.16, 0.34), (0.10, 0.90), (-0.10, 0.90), (-0.16, 0.34), (-0.30, 0.10)]
    a = length / 2
    loft(m.look, [[(x, y, z) for y, z in shape] for x in (-a, a)], mat)
    m.hull_box((-a, a), (-0.28, 0.28), (0, 0.9))


def street_lamp(m, mat="Frame", lamp="LampGlass", reach=1.9, broken=False):
    look = m.look
    look.tube((0, 0, 0), (0, 0, 0.5), 0.13, mat, 12, 0.10)
    look.tube((0, 0, 0.5), (0, 0, 7.4), 0.085, mat, 10, 0.055)
    if broken:
        look.tube((0, 0, 7.4), (0.9, 0, 6.7), 0.045, mat, 8)
    else:
        look.path([(0, 0, 7.4), (0.5, 0, 7.75), (reach, 0, 7.85)], 0.045, mat, 8)
        look.block((reach + 0.25, 0, 7.83), (0.75, 0.24, 0.10), mat)
        look.block((reach + 0.28, 0, 7.775), (0.55, 0.18, 0.02), lamp)
    m.hull_box((-0.12, 0.12), (-0.12, 0.12), (0, 7))


def steps(m, run, rise, wide, mat, rail=None, at=(0, 0, 0), back=False):
    """Stairs from `at` along +X, or -X with back. Players walk on a smooth ramp."""
    count = max(2, round(rise / 0.18))
    ox, oy, oz = at
    way = -1 if back else 1
    for k in range(count):
        x = sorted((ox + way * run * k / count, ox + way * (run * (k + 1) / count + (0.02 if k < count - 1 else 0))))
        m.look.box(x, (oy - wide / 2, oy + wide / 2), (oz + max(0, rise * (k + 1) / count - 0.42), oz + rise * (k + 1) / count), mat)
    far, a, b = ox + way * run, oy + way * wide / 2, oy - way * wide / 2
    m.pieces.append(([(ox, a, oz), (far, a, oz), (far, a, oz + rise), (ox, b, oz), (far, b, oz), (far, b, oz + rise)],
                     [(0, 2, 1), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)]))
    if rail:
        for s in (-1, 1):
            m.look.rail([(ox + way * 0.1, oy + s * (wide / 2 - 0.05), oz + 0.1), (far, oy + s * (wide / 2 - 0.05), oz + rise)], rail)


def frame_house(m, nx, ny, floors, bay, h, style, stairs, holes=(), sides=None, seed=1, stump=True, ruined=True):
    """A building that players can enter: columns, floors, stairs and what is left of the walls.

    stairs: (cell x, cell y, floor, back). holes: (cell x, cell y, floor) without a slab, floor 1 is the first above ground.
    sides(side, cell, floor) -> 'open', 'low', 'window', 'door' or 'solid'; side is one of 'S N E W'.
    """
    rng = random.Random(seed)
    x0, y0 = -nx * bay / 2, -ny * bay / 2
    slab, column = 0.3, 0.45
    wide = 2.0
    cut = {(i, j, k + 1) for i, j, k, _ in stairs}
    for k in range(1, floors + 1):
        z = k * h
        for i in range(nx):
            for j in range(ny):
                if (i, j, k) in holes:
                    if ruined:
                        for _ in range(4):              # bent bars at the edge of the hole
                            x, y = x0 + (i + rng.random()) * bay, y0 + j * bay
                            m.look.tube((x, y, z - 0.15), (x + rng.uniform(-0.2, 0.2), y + rng.uniform(0.4, 1.2), z - rng.uniform(0.3, 1.0)), 0.014, "Rusted", 4)
                    continue
                a, b = x0 + i * bay, y0 + j * bay
                m.box((a, a + bay), (b + (wide + 0.1 if (i, j, k) in cut else 0), b + bay), (z - slab, z), style["trim"])
    for i, j, k, back in stairs:
        a, b = x0 + i * bay, y0 + j * bay + wide / 2 + 0.05
        steps(m, bay, h, wide - 0.1, style["trim"], at=(a + (bay if back else 0), b, k * h), back=back)
        m.look.rail([(a, b + wide / 2 + 0.05, (k + 1) * h), (a + bay, b + wide / 2 + 0.05, (k + 1) * h)], style["bar"])
    for k in range(floors + (1 if stump else 0)):
        for i in range(nx + 1):
            for j in range(ny + 1):
                x, y = x0 + i * bay, y0 + j * bay
                top = (k + 1) * h - slab if k < floors else k * h + rng.uniform(0.3, 1.8)
                m.box((x - column / 2, x + column / 2), (y - column / 2, y + column / 2), (k * h, top), style["trim"])
    pick = sides or (lambda side, cell, floor: rng.choice(("open", "low", "window", "window")))
    for k in range(floors):
        for side, count in (("S", nx), ("N", nx), ("E", ny), ("W", ny)):
            for c in range(count):
                kind = pick(side, c, k)
                if kind == "open":
                    continue
                if side in "SN":
                    y = y0 if side == "S" else -y0
                    p, q = (x0 + c * bay + column / 2, y), (x0 + (c + 1) * bay - column / 2, y)
                else:
                    x = x0 if side == "W" else -x0
                    p, q = (x, y0 + c * bay + column / 2), (x, y0 + (c + 1) * bay - column / 2)
                size = bay - column
                tall = h - slab
                gaps = {"window": [(size * 0.12, size * 0.44, 1.0, tall - 0.45), (size * 0.56, size * 0.88, 1.0, tall - 0.45)],
                        "door": [(size * 0.28, size * 0.72, 0.0, 2.5)]}.get(kind, [])
                wall(m, p, q, 1.0 if kind == "low" else tall, 0.24, style["wall"], gaps, z=k * h, jagged=rng if kind == "low" and ruined else None)


def wall(m, start, end, height, thick, mat, openings=(), z=0.0, jagged=None):
    """A straight wall along X or Y. openings: (from, to, bottom, top) along the wall. jagged: random source for a broken top."""
    (x0, y0), (x1, y1) = start, end
    along_x = abs(x1 - x0) > abs(y1 - y0)
    size = abs(x1 - x0) + abs(y1 - y0)

    def piece(a, b, low, high, solid=True):
        if b - a < 0.02 or high - low < 0.02:
            return
        if along_x:
            box = ((min(x0, x1) + a, min(x0, x1) + b), (y0 - thick / 2, y0 + thick / 2), (z + low, z + high))
        else:
            box = ((x0 - thick / 2, x0 + thick / 2), (min(y0, y1) + a, min(y0, y1) + b), (z + low, z + high))
        (m.box if solid else m.look.box)(*box, mat)

    here = 0.0
    for a, b, low, high in sorted(openings):
        piece(here, a, 0, height)
        piece(a, b, 0, low)
        piece(a, b, high, height)
        here = b
    piece(here, size, 0, height)
    if jagged:
        a = 0.0
        while a < size:
            b = min(size, a + jagged.uniform(0.25, 1.1))
            rise = jagged.random() ** 2 * 1.9
            piece(a, b, height - 0.01, height + rise, False)
            a = b


# ------------------------------------------------------------------ a city that is looked after
def bench(m):
    for k in range(4):
        m.look.box((-0.9, 0.9), (-0.22 + k * 0.12, -0.13 + k * 0.12), (0.42, 0.46), "Timber")
    for k in range(3):
        m.look.box((-0.9, 0.9), (0.27 + k * 0.03, 0.30 + k * 0.03), (0.52 + k * 0.13, 0.62 + k * 0.13), "Timber")
    for x in (-0.7, 0.7):
        m.look.box((x - 0.03, x + 0.03), (-0.22, 0.26), (0.36, 0.42), "Frame")
        m.look.tube((x, -0.18, 0), (x, -0.18, 0.4), 0.03, "Frame", 6)
        m.look.tube((x, 0.24, 0), (x, 0.36, 0.9), 0.03, "Frame", 6)
    m.hull_box((-0.9, 0.9), (-0.25, 0.35), (0, 0.5))


def planter(m, length=3.2, wide=1.4, seed=1):
    """A stone box with a hedge: chest-high cover."""
    a, b = length / 2, wide / 2
    m.look.box((-a, a), (-b, b), (0, 0.6), "Stone")
    m.look.box((-a - 0.05, a + 0.05), (-b - 0.05, b + 0.05), (0.52, 0.62), "Stone")
    rng = random.Random(seed)
    for _ in range(int(length * 16)):
        x, y, z = rng.uniform(-a + 0.2, a - 0.2), rng.uniform(-b + 0.15, b - 0.15), rng.uniform(0.65, 1.15)
        t, s = rng.uniform(0, TAU), rng.uniform(0.25, 0.42)
        dx, dy = math.cos(t) * s, math.sin(t) * s
        tilt = rng.uniform(-0.25, 0.25)
        m.card([(x - dx, y - dy, z - s), (x + dx, y + dy, z - s), (x + dx - dy * tilt, y + dy + dx * tilt, z + s), (x - dx - dy * tilt, y - dy + dx * tilt, z + s)], rng.randrange(2))
    m.hull_box((-a, a), (-b, b), (0, 1.2))


def parasol(m, cloth="AwningRed"):
    look = m.look
    look.tube((0, 0, 0), (0, 0, 2.6), 0.03, "Frame", 8)
    look.tube((0, 0, 0), (0, 0, 0.06), 0.28, "Frame", 14)
    look.tube((0, 0, 0.72), (0, 0, 0.76), 0.48, "PaintWhite", 20)
    n = 8
    ring = [(math.cos(TAU * i / n) * 1.45, math.sin(TAU * i / n) * 1.45) for i in range(n)]
    look.put([(0, 0, 2.7)] + [(x, y, 2.2) for x, y in ring] + [(x, y, 2.05) for x, y in ring],
             [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)] + [(1 + i, 9 + i, 9 + (i + 1) % n, 1 + (i + 1) % n) for i in range(n)]
             + [(0, 1 + (i + 1) % n, 1 + i) for i in range(n)], cloth)
    for k in range(3):
        a = TAU * k / 3
        x, y = math.cos(a) * 0.85, math.sin(a) * 0.85
        look.block((x, y, 0.45), (0.40, 0.40, 0.04), "Frame")
        look.block((x * 1.22, y * 1.22, 0.68), (0.36 * abs(math.sin(a)) + 0.05, 0.36 * abs(math.cos(a)) + 0.05, 0.42), "Frame")
        for u in (-0.17, 0.17):
            for v in (-0.17, 0.17):
                look.tube((x + u, y + v, 0), (x + u, y + v, 0.44), 0.014, "Frame", 5)
    m.hull_box((-0.45, 0.45), (-0.45, 0.45), (0, 0.76))


def traffic_light(m):
    look = m.look
    look.tube((0, 0, 0), (0, 0, 6.0), 0.10, "Frame", 10, 0.07)
    look.tube((0, 0, 5.7), (4.6, 0, 5.95), 0.055, "Frame", 8)
    for x, z, turn in ((4.4, 5.45, 1), (2.6, 5.35, 1), (0.22, 3.0, 1)):
        look.block((x, 0, z), (0.30, 0.22, 0.92), "PaintDark")
        for k, mat in enumerate(("SignalRed", "Dark", "Dark")):
            look.tube((x, -0.10, z + 0.28 - k * 0.28), (x, -0.125, z + 0.28 - k * 0.28), 0.10, mat, 12)
            look.box((x - 0.12, x + 0.12), (-0.26, -0.10), (z + 0.375 - k * 0.28, z + 0.39 - k * 0.28), "PaintDark")
    m.hull_box((-0.12, 0.12), (-0.12, 0.12), (0, 6))


def shelter(m, length=5.0, roof="Frame"):
    look, a = m.look, length / 2
    for x in (-a, 0, a):
        look.box((x - 0.05, x + 0.05), (0.7, 0.8), (0, 2.6), "Frame")
    look.box((-a - 0.2, a + 0.2), (-0.9, 0.95), (2.6, 2.72), roof)
    look.box((-a, a), (0.735, 0.765), (0.35, 2.45), "GlassBlue")
    look.box((-a + 0.3, a - 0.3), (0.2, 0.65), (0.45, 0.50), "Timber")
    look.box((-a - 0.06, -a + 0.06), (-0.6, 0.7), (0.4, 2.3), "PaintBlue")
    m.hull_box((-a, a), (0.68, 0.82), (0, 2.6))
    m.hull_box((-a - 0.08, -a + 0.08), (-0.6, 0.7), (0, 2.3))
    m.hull_box((-a - 0.2, a + 0.2), (-0.9, 0.95), (2.6, 2.72))
