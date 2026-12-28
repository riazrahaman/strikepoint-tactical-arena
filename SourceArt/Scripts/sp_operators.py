"""Strikepoint: builds the six operators on the game's skeleton and exports them.

  python SourceArt/Scripts/sp_operators.py [OP01_Assault ...]      needs `pip install bpy` and the assets named in sp_human.py
Run sp_cloth.py first: it makes the folds of the uniforms. Writes SourceArt/Operators/Export/SK_<name>.fbx with three lower levels of detail, and Operators.blend.

People come from sp_human.py. They are moved onto the skeleton in skeleton_pose.txt, so the game's
animations fit. Metres, facing -Y, left hand at +X, feet at Z = 0.
"""
import math
import os
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sp_human as human  # noqa: E402
from sp_operator_list import OPERATORS  # noqa: E402

FOLDER = os.path.join(HERE, "..", "Operators")
CLOTH = os.path.join(FOLDER, "Cloth")
FLIP = np.diag([1.0, -1.0, 1.0])
TORSO = ("pelvis", "spine_01", "spine_02", "spine_03", "clavicle_l", "clavicle_r", "neck_01")


# ------------------------------------------------------------------ skeleton
def read_skeleton():
    """Bone name: (parent, position, 3x3 axes), in the scene's space."""
    bones = {}
    with open(os.path.join(FOLDER, "skeleton_pose.txt"), encoding="utf-8") as handle:
        for line in handle:
            if line.startswith("#"):
                continue
            name, parent, *numbers = line.split()
            x, y, z, qx, qy, qz, qw = map(float, numbers)
            axes = FLIP @ np.array(Quaternion((qw, qx, qy, qz)).normalized().to_matrix()) @ FLIP
            bones[name] = (parent, np.array([x, -y, z]) / 100, axes)
    return bones


SKELETON = read_skeleton()
SPOT = {name: bone[1] for name, bone in SKELETON.items()}
BONES = list(SKELETON)


def turn_between(a, side_a, b, side_b):
    """The rotation that takes direction a to b, and side_a as near as possible to side_b."""
    def frame(main, side):
        main = main / np.linalg.norm(main)
        side = side - main * (side @ main)
        side = side / np.linalg.norm(side)
        return np.stack([main, side, np.cross(main, side)], 1)
    return frame(b, side_b) @ frame(a, side_a).T


class Fit:
    """Moves a MakeHuman body onto the skeleton, limb by limb."""

    def __init__(self, person):
        self.names = person.bones
        joint = {name: ends[0] for name, ends in person.joints().items()}
        self.moves = {}
        rows = [("thigh_l", "thigh_l"), ("spine_02", "spine_02"), ("upperarm_l", "upperarm_l"), ("neck_01", "neck_01"), ("head", "head")]
        source = np.array([joint[a] for a, _ in rows])
        target = np.array([SPOT[b] for _, b in rows])
        # The middle of the back is not a landmark, so keep it on a straight line
        share = (source[1] - source[0])[2] / (source[2] - source[0])[2]
        target[1] = [0, SPOT["spine_02"][1], target[0][2] + share * (target[2][2] - target[0][2])]
        widths = np.array([target[0][0] / source[0][0], (target[0][0] / source[0][0] + target[2][0] / source[2][0]) / 2, target[2][0] / source[2][0], 1, 1])
        levels = source[:, 2]

        def torso(p):
            z = np.interp(p[:, 2], levels, target[:, 2])
            z += np.minimum(p[:, 2] - levels[0], 0) + np.maximum(p[:, 2] - levels[-1], 0)
            return np.stack([p[:, 0] * np.interp(p[:, 2], levels, widths), p[:, 1] + np.interp(p[:, 2], levels, target[:, 1] - source[:, 1]), z], 1)

        for name in TORSO:
            self.moves[name] = torso
        self.moves["head"] = lambda p: p - joint["head"] + SPOT["head"]
        for s in "lr":
            palm = joint[f"index_01_{s}"] - joint[f"pinky_01_{s}"], SPOT[f"index_01_{s}"] - SPOT[f"pinky_01_{s}"]
            knee = np.array([0, -1.0, 0]), np.array([0, -1.0, 0])
            self.limb(joint, f"thigh_{s}", f"calf_{s}", knee)
            self.limb(joint, f"calf_{s}", f"foot_{s}", knee)
            elbow = tuple(np.cross(j[f"lowerarm_{s}"] - j[f"upperarm_{s}"], j[f"hand_{s}"] - j[f"lowerarm_{s}"]) for j in (joint, SPOT))
            self.limb(joint, f"upperarm_{s}", f"lowerarm_{s}", elbow)
            self.limb(joint, f"lowerarm_{s}", f"hand_{s}", elbow)
            self.limb(joint, f"hand_{s}", f"middle_01_{s}", palm, False)
            for finger in ("thumb", "index", "middle", "ring", "pinky"):
                for number in (1, 2):
                    self.limb(joint, f"{finger}_0{number}_{s}", f"{finger}_0{number + 1}_{s}", palm)
                last = self.moves[f"{finger}_02_{s}"]
                self.moves[f"{finger}_03_{s}"] = last
            ankle, goal = joint[f"foot_{s}"], SPOT[f"foot_{s}"]
            tall = goal[2] / (ankle[2] + 0.024)         # boots reach 24 mm below the bare sole
            self.moves[f"foot_{s}"] = self.moves[f"ball_{s}"] = lambda p, a=ankle, g=goal, k=tall: (p - a) * [1, 1, k] + g

    def limb(self, joint, start, end, side, stretch=True):
        a, b = joint[start], joint[end]
        c, d = SPOT[start], SPOT[end]
        turn = turn_between(b - a, side[0], d - c, side[1])
        along = (d - c) / np.linalg.norm(d - c)
        longer = np.linalg.norm(d - c) / np.linalg.norm(b - a) if stretch else 1.0

        def move(p):
            q = (p - a) @ turn.T
            return q + np.outer(q @ along, along) * (longer - 1) + c

        self.moves[start] = move

    def points(self, points, weights):
        out = np.zeros_like(points)
        for index, name in enumerate(self.names):
            used = weights[:, index] > 1e-5
            if used.any():
                out[used] += self.moves[name](points[used]) * weights[used, index][:, None]
        return out

    def weights(self, points, weights):
        """The same weights spread over the skeleton's extra spine and twist bones."""
        out = np.zeros((len(points), len(BONES)))

        def spread(amount, names, places, value):
            """Shares amount between bones that sit in a row at the given places."""
            spot = np.interp(value, places, np.arange(len(places)))
            low = np.minimum(np.floor(spot).astype(int), len(places) - 1)
            part = spot - low
            for i, name in enumerate(names):
                out[:, BONES.index(name)] += amount * (np.where(low == i, 1 - part, 0) + np.where(low == i - 1, part, 0))

        table = {name: weights[:, i] for i, name in enumerate(self.names)}
        spine = ["pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05"]
        trunk = sum(table.pop(n) for n in ("pelvis", "spine_01", "spine_02", "spine_03"))
        spread(trunk, spine, [0.93, 1.02, 1.09, 1.17, 1.29, 1.44], points[:, 2])
        spread(table.pop("neck_01"), ["neck_01", "neck_02"], [1.545, 1.60], points[:, 2])
        for s in "lr":
            for start, end, twists in (("upperarm", "lowerarm", (1, 2)), ("lowerarm", "hand", (2, 1)), ("thigh", "calf", (1, 2)), ("calf", "foot", (2, 1))):
                a, b = SPOT[f"{start}_{s}"], SPOT[f"{end}_{s}"]
                along = (points - a) @ (b - a) / ((b - a) @ (b - a))
                spread(table.pop(f"{start}_{s}"), [f"{start}_{s}"] + [f"{start}_twist_0{t}_{s}" for t in twists], [0.12, 0.45, 0.8], along)
        for name, amount in table.items():
            out[:, BONES.index(name)] += amount
        return out / np.maximum(out.sum(1, keepdims=True), 1e-9)


# ------------------------------------------------------------------ one soldier
class Soldier:
    """Collects pieces: points, faces, UVs per corner, material and weights."""

    def __init__(self, name):
        self.name, self.look = name, OPERATORS[name]
        self.points, self.weights, self.faces, self.uvs, self.slots, self.mats = [], [], [], [], [], []
        self.count = 0
        self.smooth_angle = 40

    def add(self, points, faces, uvs, slot, weights):
        """faces: lists of point numbers. uvs: one list of (u, v) per face."""
        if slot not in self.slots:
            self.slots.append(slot)
        self.points.append(np.asarray(points, float))
        self.weights.append(weights)
        self.faces += [[i + self.count for i in face] for face in faces]
        self.uvs += uvs
        self.mats += [self.slots.index(slot)] * len(faces)
        self.count += len(points)

    # ---- people and clothes
    def dress(self):
        look = self.look
        self.person = person = human.build(look["gender"], look["race"], look["muscle"], look["weight"], look.get("shape"))
        self.fit = Fit(person)
        body = person.scene()
        inside = self.fit.points(body, person.weights)
        rig = self.fit.weights(inside, person.weights)
        self.body, self.body_rig = inside, rig
        part = lambda *names: rig[:, [BONES.index(n) for n in names]].sum(1)
        head = part("head", "neck_01", "neck_02")
        neck_low = SPOT["neck_01"][2] - 0.075
        throat = (inside[:, 2] > neck_low) & (np.abs(inside[:, 0]) < 0.085)
        fingers = sum(rig[:, i] for i, n in enumerate(BONES) if any(f in n for f in ("hand", "thumb", "index", "middle", "ring", "pinky")))
        chest = (inside[:, 2] > neck_low - 0.11) & (np.abs(inside[:, 0]) < 0.075) & (inside[:, 1] < SPOT["neck_01"][1])
        self.pick(lambda c: chest[c].all() and not throat[c].all(), "Strap")     # the vest under an open collar
        self.pick(lambda c: (head[c].min() > 0.4 or throat[c].all()) and fingers[c].max() < 0.1, "Skin")
        glove = inside.copy()
        glove += self.normals(inside, person.faces) * (0.0018 * np.clip(fingers * 3 - 0.3, 0, 1))[:, None]
        self.pick(lambda c: fingers[c].min() > 0.25, "Glove", glove, scale=1.7)
        if look.get("rolled_sleeves"):
            arm = part("lowerarm_l", "lowerarm_r", "lowerarm_twist_01_l", "lowerarm_twist_01_r", "lowerarm_twist_02_l", "lowerarm_twist_02_r")
            self.pick(lambda c: arm[c].min() > 0.5 and fingers[c].min() <= 0.25, "Skin")
        self.clothes("clothes", "male_casualsuit01", "Uniform", keep=self.sleeve if look.get("rolled_sleeves") else None, points=np.load(os.path.join(CLOTH, f"{self.name}.npz"))["points"])
        self.shell = (self.points[-1], [f for f in self.faces if min(f) >= self.count - len(self.points[-1])], self.weights[-1])
        self.clothes("clothes", "shoes03", "Boots", keep=lambda p: p[:, 2] < 0.17, push=0.003)
        self.clothes("eyes", "high-poly", "Eyes")
        self.clothes("eyebrows", *(("eyebrow010", "BrowsM") if look["gender"] == "male" else ("eyebrow001", "BrowsF")))
        self.clothes("eyelashes", "eyelashes01", "Lashes")
        self.make_surface()

    def sleeve(self, points):
        """Sleeves end below the elbow."""
        out = np.ones(len(points), bool)
        for s in "lr":
            a, b = SPOT[f"lowerarm_{s}"], SPOT[f"hand_{s}"]
            along = (points - a) @ (b - a) / ((b - a) @ (b - a))
            near = np.linalg.norm(points - a - np.outer(np.clip(along, 0, 1.3), b - a), axis=1) < 0.12
            out &= ~(near & (along > 0.16))
        return out

    @staticmethod
    def normals(points, faces):
        out = np.zeros_like(points)
        for corners, *_ in faces:
            n = np.cross(points[corners[1]] - points[corners[0]], points[corners[2]] - points[corners[0]])
            out[corners] += n
        return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)

    def pick(self, wanted, slot, points=None, scale=None):
        """Faces of the bare body that show."""
        points = self.body if points is None else points
        chosen = [(c, u) for c, u, group in self.person.faces if group == "body" and wanted(np.array(c))]
        used = sorted({i for c, _ in chosen for i in c})
        place = {old: new for new, old in enumerate(used)}
        self.add(points[used], [[place[i] for i in c] for c, _ in chosen],
                 [self.person.uvs[u] * (scale or 1) for _, u in chosen], slot, self.body_rig[used])

    def clothes(self, folder, name, slot, keep=None, push=0.0, points=None):
        """points: where the piece hangs, if sp_cloth.py has worked that out."""
        flat, uvs, faces, weights = self.person.wear(folder, name)
        moved = self.fit.points(flat, weights)
        rig = self.fit.weights(moved, weights)
        if push:
            moved = moved + self.normals(moved, faces) * push
        if points is not None:
            moved = points.astype(float)
        good = np.ones(len(moved), bool) if keep is None else keep(moved)
        chosen = [(c, u) for c, u, _ in faces if good[c].all()]
        used = sorted({i for c, _ in chosen for i in c})
        place = {old: new for new, old in enumerate(used)}
        self.add(moved[used], [[place[i] for i in c] for c, _ in chosen], [uvs[u] for _, u in chosen], slot, rig[used])

    # ---- surfaces that gear sits on
    def make_surface(self):
        points, faces, rig = self.shell
        start = self.count - 0
        start = min(min(f) for f in faces)
        trunk = [i for i, n in enumerate(BONES) if n.startswith(("spine", "pelvis", "neck", "clavicle"))]
        legs = [i for i, n in enumerate(BONES) if n.startswith(("thigh", "calf"))]
        local = [[i - start for i in f] for f in faces]
        on_trunk, on_legs = rig[:, trunk].sum(1), rig[:, legs].sum(1)
        self.trunk = BVHTree.FromPolygons(points.tolist(), [f for f in local if on_trunk[f].min() > 0.55])
        self.legs = {side: BVHTree.FromPolygons(points.tolist(), [f for f in local if on_legs[f].min() > 0.35 and (points[f, 0].mean() > 0) == (side == "l")]) for side in "lr"}
        self.near = KDTree(len(points))
        for i, p in enumerate(points):
            self.near.insert(p, i)
        self.near.balance()
        self.near_rig = rig.copy()
        arms = [i for i, n in enumerate(BONES) if n.startswith(("upperarm", "lowerarm", "clavicle"))]
        self.near_trunk = rig.copy()
        self.near_trunk[:, arms] = 0
        self.near_trunk /= np.maximum(self.near_trunk.sum(1, keepdims=True), 1e-6)

    def follow(self, points, table=None, count=10):
        """Weights of the cloth around each point."""
        table = self.near_trunk if table is None else table
        out = np.zeros((len(points), len(BONES)))
        for row, p in enumerate(points):
            found = self.near.find_n(p, count)
            for _, index, distance in found:
                out[row] += table[index] / (distance + 0.01)
        return out / np.maximum(out.sum(1, keepdims=True), 1e-9)

    def rigid(self, count, bone):
        out = np.zeros((count, len(BONES)))
        out[:, BONES.index(bone)] = 1
        return out

    def bind(self, points, how):
        if isinstance(how, np.ndarray):                 # weights worked out before
            return np.repeat(how, len(points), 0)
        if isinstance(how, str) and how in BONES:
            return self.rigid(len(points), how)
        if how == "one":                                # a stiff thing on soft cloth: all of it moves alike
            return np.repeat(self.follow(points.mean(0)[None], count=24), len(points), 0)
        return self.follow(points)

    def radius(self, tree, center, angle, z):
        """Distance from the vertical axis at center to the cloth. Angle 0 is the front, 90 the left side."""
        way = Vector((math.sin(angle), -math.cos(angle), 0))
        if tree is not self.trunk:                      # from inside a leg, so the other one is not in the way
            hit = tree.ray_cast(Vector((center[0], center[1], z)), way, 0.3)[0]
            return None if hit is None else (hit - Vector((center[0], center[1], z))).length
        start = Vector((center[0], center[1], z)) + way * 0.6
        hit = tree.ray_cast(start, -way, 0.6)[0]
        return None if hit is None else 0.6 - (hit - start).length

    def hug(self, angles, levels, tree=None, center=None):
        """Grid of distances to the cloth, without dips, so gear bridges hollows."""
        tree = tree or self.trunk
        center = center or (0, SPOT["spine_03"][1])
        grid = np.array([[self.radius(tree, center, a, z) or 0 for a in angles] for z in levels])
        grid[grid == 0] = np.median(grid[grid > 0])
        for _ in range(3):
            wide = np.pad(grid, 1, mode="edge")
            around = sum(np.roll(np.roll(wide, i, 0), j, 1) for i in (-1, 0, 1) for j in (-1, 0, 1))[1:-1, 1:-1] / 9
            grid = np.maximum(grid * 0.35 + around * 0.65, around)
        return grid

    def ring(self, angle, z):
        """Distance from the spine to the cloth of the torso, smoothed once for everything worn on it. In degrees."""
        if not hasattr(self, "rings"):
            self.ring_levels = np.linspace(1.06, 1.46, 33)
            grid = self.hug(np.radians(np.arange(-24, 384, 6)), self.ring_levels) + 0.005      # clear of the folds
            self.rings = grid[:, 4:65]
        column = (angle % 360) / 6
        row = np.interp(z, self.ring_levels, np.arange(33))
        r0, c0 = min(int(row), 31), min(int(column), 59)
        a, b = row - r0, column - c0
        g = self.rings
        return (g[r0, c0] * (1 - a) + g[r0 + 1, c0] * a) * (1 - b) + (g[r0, c0 + 1] * (1 - a) + g[r0 + 1, c0 + 1] * a) * b

    # ---- builders
    def sheet(self, grid, thick, slot, how="cloth", closed=False):
        """A plate from a grid of points [row][column] and its outward side, with rounded rims."""
        grid = np.asarray(grid, float)
        rows, cols, _ = grid.shape
        flat = grid.reshape(-1, 3)
        down = np.gradient(grid, axis=0)
        across = np.gradient(grid, axis=1)
        out = np.cross(across, down).reshape(-1, 3)
        out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)
        middle = flat.mean(0)
        if ((flat - np.array([0, 0.0, middle[2]])) * out)[:, :2].sum() < 0 and not closed:
            out = -out
        edge = np.zeros((rows, cols), bool)
        edge[0] = edge[-1] = True
        if not closed:
            edge[:, 0] = edge[:, -1] = True
        lift = np.where(edge, thick * 0.55, thick).reshape(-1, 1)
        points = np.concatenate([flat, flat + out * lift])
        n = rows * cols
        faces = []
        for r in range(rows - 1):
            for c in range(cols if closed else cols - 1):
                d = (c + 1) % cols
                a, b, e, f = r * cols + c, r * cols + d, (r + 1) * cols + d, (r + 1) * cols + c
                faces += [[n + a, n + b, n + e, n + f], [f, e, b, a]]
        for c in range(cols if closed else cols - 1):
            d = (c + 1) % cols
            for r in (0, rows - 1):
                faces.append([r * cols + c, r * cols + d, n + r * cols + d, n + r * cols + c])
        if not closed:
            for r in range(rows - 1):
                for c in (0, cols - 1):
                    faces.append([r * cols + c, (r + 1) * cols + c, n + (r + 1) * cols + c, n + r * cols + c])
        self.solid(points, faces, slot, how)

    def solid(self, points, faces, slot, how, bevel=0.0, round_head=False):
        """Adds a closed shape. Normals are put right and UVs are laid on in 60 cm squares."""
        bm = bmesh.new()
        verts = [bm.verts.new(p) for p in points]
        for face in faces:
            if len(set(face)) > 2:
                try:
                    bm.faces.new([verts[i] for i in face])
                except ValueError:
                    pass
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)
        if bevel:
            edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(40)]
            bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, profile=0.6, affect="EDGES", clamp_overlap=True)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.verts.index_update()
        found = np.array([v.co[:] for v in bm.verts])
        uvs = []
        for f in bm.faces:
            if round_head:                              # a map around the skull, whole at the back
                spots = [Vector(w.co) - Vector(self.crown) for w in f.verts]
                turns = [math.atan2(p.x, -p.y) for p in spots]
                turns = [t + math.tau if max(turns) - t > math.pi else t for t in turns]
                uvs.append([(t * 0.19, math.asin(max(-1, min(1, p.z / max(p.length, 1e-6)))) * 0.19) for t, p in zip(turns, spots)])
                continue
            axis = max(range(3), key=lambda i: abs(f.normal[i]))
            u, v = [i for i in range(3) if i != axis]
            uvs.append([(w.co[u] / 0.6, w.co[v] / 0.6) for w in f.verts])
        self.add(found, [[v.index for v in f.verts] for f in bm.faces], uvs, slot, self.bind(found, how))
        bm.free()

    def box(self, center, size, slot, how, turn=None, bevel=0.006, taper=1.0):
        """turn: 3x3 whose columns are the box's own right, outward and up."""
        turn = np.eye(3) if turn is None else np.asarray(turn)
        corners = [(x * (taper if z > 0 else 1), y, z) for z in (-0.5, 0.5) for y in (-0.5, 0.5) for x in (-0.5, 0.5)]
        points = np.array(corners) * size @ turn.T + center
        self.solid(points, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], slot, how, bevel)

    def tube(self, path, radius, slot, how, sides=10, squash=None):
        """A pipe along points. radius may be one number per point. squash: (direction, factor) makes a strap."""
        path = [np.asarray(p, float) for p in path]
        radius = np.broadcast_to(radius, len(path))
        rings, up = [], np.array([0.0, 0.0, 1.0])
        for i, p in enumerate(path):
            way = path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]
            way = way / np.linalg.norm(way)
            side = np.cross(way, up if abs(way @ up) < 0.92 else np.array([0.0, 1.0, 0.0]))
            side /= np.linalg.norm(side)
            other = np.cross(way, side)
            ring = np.array([side * math.cos(t) + other * math.sin(t) for t in np.arange(sides) * math.tau / sides]) * radius[i]
            if squash is not None:
                out = squash[0][i] if np.ndim(squash[0]) > 1 else np.asarray(squash[0], float)
                ring -= np.outer(ring @ out, out) * (1 - squash[1])
            rings.append(p + ring)
        points = np.concatenate(rings)
        n = len(path)
        faces = [[r * sides + c, r * sides + (c + 1) % sides, (r + 1) * sides + (c + 1) % sides, (r + 1) * sides + c] for r in range(n - 1) for c in range(sides)]
        faces += [list(range(sides)), list(range((n - 1) * sides, n * sides))]
        self.solid(points, faces, slot, how)

    # ---- things on the torso
    def spot(self, angle, z, tree=None, center=None):
        """Point on the cloth, and a frame there: right, outward, up."""
        a = math.radians(angle)
        center = center or (0, SPOT["spine_03"][1])
        r = self.ring(angle, z) if tree is None and center[1] == SPOT["spine_03"][1] and z > 1.06 else self.radius(tree or self.trunk, center, a, z) or 0.13
        out = np.array([math.sin(a), -math.cos(a), 0])
        return np.array([center[0], center[1], z]) + out * r, np.stack([np.cross(out, [0, 0, 1]), out, [0, 0, 1]], 1)

    def pouch(self, angle, z, size, slot="Gear", off=0.022, flap=True, tree=None, center=None, how="one"):
        """size: wide, deep, tall. off: thickness of the vest below it."""
        point, frame = self.spot(angle, z, tree, center)
        wide, deep, tall = size
        middle = point + frame[:, 1] * (off + deep / 2)
        self.box(middle, size, slot, how, frame, min(0.007, deep * 0.3), 0.96)
        if flap:
            self.box(middle + frame[:, 1] * 0.003 + frame[:, 2] * tall * 0.36, (wide * 1.04, deep * 1.06, tall * 0.32), slot, how, frame, 0.005)
            self.box(middle + frame[:, 1] * (deep / 2 + 0.004) + frame[:, 2] * tall * 0.10, (wide * 0.22, 0.004, tall * 0.34), "Strap", how, frame, 0.0012)
        return middle, frame

    def vest(self, heavy=False):
        light = "light_rig" in self.look["extras"]
        low, high = 1.10, 1.415
        thick = 0.030 if heavy else 0.022
        center = (0, SPOT["spine_03"][1])

        def wrap(from_angle, to_angle, z0, z1, off, thickness, slot, columns=13, rows=8, cut=0.0):
            middle = (from_angle + to_angle) / 2
            made = []
            for z in np.linspace(z1, z0, rows):
                narrow = 1 - cut * np.clip((z - low - 0.17) / (high - low - 0.17), 0, 1)
                row = []
                for angle in middle + (np.linspace(from_angle, to_angle, columns) - middle) * narrow:
                    size, a = self.ring(angle, z) + off, math.radians(angle)
                    row.append((center[0] + math.sin(a) * size, center[1] - math.cos(a) * size, z))
                made.append(row)
            self.sheet(made, thickness, slot)

        if not light:
            wrap(-52, 52, low, high, 0.004, thick, "Gear", 21, 15, 0.20)
            wrap(128, 232, low - 0.01, high + 0.02, 0.004, thick, "Gear", 21, 15, 0.16)
            for side in (1, -1):                        # cummerbund
                wrap(side * 48, side * 134, low + 0.005, low + 0.155, 0.003, 0.012, "Gear", 9, 5)
        else:
            wrap(-60, 60, low + 0.03, low + 0.20, 0.004, 0.012, "Gear")
            for side in (1, -1):
                wrap(side * 60, side * 180, low + 0.05, low + 0.12, 0.004, 0.009, "Gear", 11, 3)
        # Webbing rows on the plates
        rows = [low + 0.03 + i * 0.038 for i in range(8 if not light else 4)]
        for z in rows:
            for half in ((-44, 44), (136, 224)) if not light else ((-52, 52),):
                wrap(*half, z - 0.0125, z + 0.0125, 0.0045 + (thick if not light else 0.012), 0.0026, "Webbing", 21, 2, 0.19 if half[0] < 0 else 0.15)
        # Shoulder straps over the top
        for side in (1, -1):
            x = side * 0.088
            path, outs = [], []
            for angle in np.radians(np.linspace(-8, 188, 17)):
                way = Vector((0, -math.cos(angle), math.sin(angle)))
                start = Vector((x, center[1], 1.36))
                hit = self.trunk.ray_cast(start, way, 0.4)
                far = (hit[0] - start).length if hit[0] else 0.13
                path.append(start + way * (far + 0.012 + (0.010 if abs(math.cos(angle)) > 0.8 else 0)))
                outs.append(way)
            path = [path[0]] + [(path[i - 1] + path[i] * 2 + path[i + 1]) / 4 for i in range(1, 16)] + [path[-1]]
            self.tube(path, 0.029 if heavy else 0.025, "Gear", "cloth", 10, (np.array(outs), 0.36))
        return thick if not light else 0.012

    def torso_gear(self):
        look, extras = self.look, self.look["extras"]
        heavy = "shoulders" in extras
        off = self.vest(heavy) + 0.004
        z = 1.175
        for angle in (-30, 0, 30):                      # rifle magazines
            middle, frame = self.pouch(angle, z, (0.076, 0.036, 0.125), off=off, flap=False)
            self.box(middle + frame[:, 2] * 0.052, (0.062, 0.022, 0.050), "Plastic", "one", frame, 0.004)
            self.box(middle + frame[:, 1] * 0.0195 + frame[:, 2] * 0.03, (0.020, 0.003, 0.09), "Strap", "one", frame, 0.001)
        self.pouch(-66, 1.165, (0.085, 0.038, 0.115), off=0.014)
        self.pouch(66, 1.165, (0.085, 0.038, 0.115), off=0.014)
        middle, frame = self.pouch(-20, 1.330, (0.080, 0.026, 0.065), off=off)     # admin pouch and radio
        middle, frame = self.pouch(52, 1.320, (0.048, 0.034, 0.100), "Plastic", off=off * 0.8, flap=False)
        self.tube([middle + frame[:, 2] * 0.05, middle + frame[:, 2] * 0.10], 0.007, "Plastic", "one", 10)
        self.tube([middle + frame[:, 2] * 0.10, middle + frame[:, 2] * 0.20 + frame[:, 1] * 0.01], 0.0035, "Strap", "one", 8)
        if "cross" not in extras:
            self.pouch(16, 1.358, (0.075, 0.004, 0.030), "Strap", off=off, flap=False)
        if heavy:
            for side in (1, -1):
                bone = "l" if side > 0 else "r"
                a, b = SPOT[f"upperarm_{bone}"], SPOT[f"lowerarm_{bone}"]
                way = (b - a) / np.linalg.norm(b - a)
                out = np.cross([0, 1.0, 0], way) * side
                out = out if out[0] * side > 0 else -out
                front = np.cross(way, out)
                grid = []
                for t in np.linspace(-0.045, 0.165, 8):
                    row = []
                    for angle in np.radians(np.linspace(-75, 75, 11)):
                        size = 0.083 - abs(t - 0.05) * 0.08
                        row.append(a + way * t + (out * math.cos(angle) + front * math.sin(angle)) * size)
                    grid.append(row)
                self.sheet(self.outward(grid, a + way * 0.05), 0.014, "Gear", f"upperarm_{bone}")
                for t in (0.02, 0.07, 0.12):
                    row = [[a + way * (t + d) + (out * math.cos(g) + front * math.sin(g)) * 0.0975 for g in np.radians(np.linspace(-62, 62, 9))] for d in (-0.012, 0.012)]
                    self.sheet(self.outward(row, a + way * t), 0.002, "Strap", f"upperarm_{bone}")
        if "shells" in extras:
            for i in range(9):
                angle = -40 + i * 10
                point, frame = self.spot(angle, 1.272)
                base = point + frame[:, 1] * (off + 0.013)
                self.tube([base - frame[:, 2] * 0.004, base + frame[:, 2] * 0.052], 0.0100, "Shell", "one", 12)
                self.tube([base - frame[:, 2] * 0.014, base - frame[:, 2] * 0.003], 0.0106, "Brass", "one", 12)
                self.box(base + frame[:, 2] * 0.02, (0.026, 0.024, 0.022), "Strap", "one", frame, 0.003)
        if "cross" in extras:
            self.cross(16, 1.302, 0.056, off + 0.007)
            self.cross(180, 1.24, 0.10, off + 0.004, pack=True)
        # Belt with pouches
        levels = np.linspace(1.045, 0.995, 3)
        angles = np.radians(np.arange(0, 360, 12))
        hips = (0, SPOT["pelvis"][1])
        grid = self.hug(angles, levels, center=hips) + 0.004
        self.sheet([[(math.sin(a) * grid[r][c], hips[1] - math.cos(a) * grid[r][c], z) for c, a in enumerate(angles)] for r, z in enumerate(levels)],
                   0.007, "Strap", closed=True)
        self.pouch(0, 1.02, (0.052, 0.010, 0.042), "Plastic", off=0.010, flap=False, center=hips)
        for angle, size in ((-62, (0.085, 0.040, 0.105)), (62, (0.060, 0.036, 0.095)), (112, (0.105, 0.055, 0.115)), (-118, (0.085, 0.048, 0.120)), (180, (0.150, 0.050, 0.080))):
            self.pouch(angle, 0.990, size, off=0.010, center=hips)

    def outward(self, grid, center):
        """Turns a grid round if its outside faces the center."""
        g = np.asarray(grid, float)
        n = np.cross(np.gradient(g, axis=1), np.gradient(g, axis=0))
        self_side = ((g - center) * n).sum()
        g = g if self_side > 0 else g[:, ::-1]
        # sheet() decides by the spine, so mark the wanted side by order alone
        return g

    def cross(self, angle, z, size, off, pack=False):
        point, frame = self.pack_face if pack and hasattr(self, "pack_face") else self.spot(angle, z)
        off = 0.002 if pack and hasattr(self, "pack_face") else off
        base = point + frame[:, 1] * off
        self.box(base, (size, 0.003, size), "White", "one", frame, 0.001)
        for s in ((size * 0.72, 0.0045, size * 0.24), (size * 0.24, 0.0050, size * 0.72)):
            self.box(base + frame[:, 1] * 0.0012, s, "Red", "one", frame, 0.0006)

    def backpack(self):
        size = {"medium": (0.30, 0.135, 0.40), "large": (0.36, 0.19, 0.50), "radio": (0.25, 0.115, 0.34)}[self.look["pack"]]
        wide, deep, tall = size
        point, frame = self.spot(180, 1.26)
        middle = point + frame[:, 1] * (0.030 + deep / 2) + frame[:, 2] * 0.01
        rides = self.follow(middle[None], count=24)     # everything on the pack moves with it
        self.box(middle, size, "Gear", rides, frame, 0.034, 0.90)
        self.box(middle + frame[:, 1] * (deep / 2 + 0.018) - frame[:, 2] * tall * 0.16, (wide * 0.74, 0.050, tall * 0.44), "Gear", rides, frame, 0.018, 0.95)
        self.pack_face = (middle + frame[:, 1] * (deep / 2 + 0.043) - frame[:, 2] * tall * 0.14, frame)
        self.box(middle + frame[:, 2] * tall * 0.47, (wide * 0.92, deep * 1.03, tall * 0.13), "Gear", rides, frame, 0.022, 0.92)
        for side in (1, -1):
            self.box(middle + frame[:, 0] * side * (wide / 2 + 0.014) - frame[:, 2] * tall * 0.22, (0.050, deep * 0.72, tall * 0.42), "Gear", rides, frame, 0.014, 0.94)
            for part in (-0.06, 0.20):
                self.box(middle + frame[:, 0] * side * wide * 0.28 + frame[:, 2] * tall * part + frame[:, 1] * 0.002, (0.022, deep * 1.03, 0.004 + tall * 0.3), "Strap", rides, frame, 0.002)
        for i in range(3):
            self.box(middle + frame[:, 1] * (deep / 2 + 0.002) + frame[:, 2] * (tall * 0.12 + i * 0.035), (wide * 0.80, 0.006, 0.022), "Strap", rides, frame, 0.001)
        if self.look["pack"] == "radio":
            top = middle + frame[:, 2] * tall * 0.50
            self.box(top + frame[:, 2] * 0.035, (0.19, 0.075, 0.075), "Plastic", rides, frame, 0.006)
            for x in (-0.06, -0.02, 0.03):
                self.tube([top + frame[:, 0] * x + frame[:, 2] * 0.07, top + frame[:, 0] * x + frame[:, 2] * 0.088], 0.009, "Plastic", rides, 12)
        if self.look.get("antenna"):
            foot = middle + frame[:, 0] * wide * 0.33 + frame[:, 2] * tall * 0.5
            self.tube([foot - [0, 0, 0.05], foot + [0, 0, 0.06]], 0.0085, "Plastic", rides, 10)
            self.tube([foot + [0, 0, 0.06], foot + [0, 0.02, 0.24], foot + [0, 0.07, 0.44]], [0.0042, 0.0035, 0.0022], "Plastic", rides, 8)
        if self.look["pack"] == "large":
            roll = middle + frame[:, 2] * (tall * 0.5 + 0.075)
            self.tube([roll + frame[:, 0] * x for x in np.linspace(-0.20, 0.20, 7)], [0.052, 0.064, 0.066, 0.066, 0.066, 0.064, 0.052], "Uniform", rides, 18)
            for x in (-0.11, 0.11):
                self.tube([roll + frame[:, 0] * (x - 0.012), roll + frame[:, 0] * (x + 0.012)], 0.068, "Strap", rides, 18)
        if "tool" in self.look["extras"]:               # crowbar and bolt cutter handles
            base = middle - frame[:, 0] * (wide / 2 + 0.030) + frame[:, 1] * 0.01
            self.tube([base - frame[:, 2] * 0.20, base + frame[:, 2] * 0.27, base + frame[:, 2] * 0.31 + frame[:, 1] * 0.03, base + frame[:, 2] * 0.31 + frame[:, 1] * 0.06],
                      [0.010, 0.010, 0.011, 0.005], "Metal", rides, 8)
            self.tube([base - frame[:, 2] * 0.16 + frame[:, 1] * 0.03, base + frame[:, 2] * 0.12 + frame[:, 1] * 0.03], 0.012, "Shell", rides, 10)
            self.box(base + frame[:, 2] * 0.17 + frame[:, 1] * 0.03, (0.020, 0.045, 0.10), "Metal", rides, frame, 0.004)

    def cinch(self, s, center, low, high, depth, front=False):
        """Presses the cloth of a leg in under tight gear, so it does not come through when the knee bends."""
        points = self.shell[0]
        away = points[:, :2] - center
        far = np.linalg.norm(away, axis=1)
        inside = np.clip(np.minimum(points[:, 2] - low, high - points[:, 2]) / 0.012 + 1, 0, 1) * (far < 0.16) * (points[:, 0] * (1 if s == "l" else -1) > 0)
        if front:
            inside *= np.clip((-away[:, 1] / np.maximum(far, 1e-6) - 0.55) / 0.2, 0, 1)
        points[:, :2] -= away / np.maximum(far, 1e-6)[:, None] * (np.minimum(depth, far * 0.3) * inside)[:, None]

    def leg_gear(self):
        for side, s in ((1, "l"), (-1, "r")):           # knee pads
            knee = SPOT[f"calf_{s}"]
            center = (knee[0], knee[1])
            angles = np.radians(np.linspace(-58, 58, 11))
            levels = np.linspace(knee[2] + 0.080, knee[2] - 0.078, 9)
            grid = self.hug(angles, levels, self.legs[s], center)
            rows = []
            for r, z in enumerate(levels):
                bulge = 0.008 + 0.010 * math.cos((r / 8 - 0.5) * math.pi)
                squeeze = 1 - 0.30 * abs(r / 8 - 0.5) * 2
                rows.append([(center[0] + math.sin(a * squeeze) * (grid[r][c] + bulge), center[1] - math.cos(a * squeeze) * (grid[r][c] + bulge), z) for c, a in enumerate(angles)])
            self.sheet(self.about(rows, center), 0.009, "Hard", (self.rigid(1, f"calf_{s}") + self.rigid(1, f"thigh_{s}")) / 2)     # stays on the bent knee
            for z in (knee[2] + 0.055, knee[2] - 0.060):
                ring = np.radians(np.arange(0, 360, 20))
                size = self.hug(ring, [z + 0.012, z - 0.012], self.legs[s], center) + 0.003
                self.sheet([[(center[0] + math.sin(a) * size[r][c], center[1] - math.cos(a) * size[r][c], h) for c, a in enumerate(ring)] for r, h in enumerate((z + 0.012, z - 0.012))],
                           0.0035, "Strap", "cloth", closed=True)
                self.cinch(s, center, z - 0.012, z + 0.012, 0.011)
            self.cinch(s, center, knee[2] - 0.066, knee[2] + 0.068, 0.012, front=True)
            hip = SPOT[f"thigh_{s}"]
            z = hip[2] - 0.245
            center = (hip[0] + (knee[0] - hip[0]) * 0.55, hip[1])
            self.pouch(side * 82, z, (0.135, 0.022, 0.165), "Trousers", -0.004, False, self.legs[s], center, f"thigh_twist_02_{s}")
            middle, frame = self.spot(side * 82, z, self.legs[s], center)
            self.box(middle + frame[:, 1] * 0.011 + frame[:, 2] * 0.060, (0.142, 0.026, 0.052), "Trousers", f"thigh_twist_02_{s}", frame, 0.005)
        if "holster" in self.look["extras"]:
            s = "r"
            hip, knee = SPOT["thigh_r"], SPOT["calf_r"]
            z = hip[2] - 0.13
            center = (hip[0] + (knee[0] - hip[0]) * 0.35, hip[1])
            middle, frame = self.pouch(-90, z, (0.075, 0.034, 0.155), "Plastic", 0.008, False, self.legs[s], center, "thigh_twist_01_r")
            self.box(middle + frame[:, 2] * 0.095 + frame[:, 0] * 0.018, (0.040, 0.026, 0.085), "Plastic", "thigh_twist_01_r", frame, 0.005)
            for h in (z + 0.035, z - 0.045):
                ring = np.radians(np.arange(0, 360, 20))
                size = self.hug(ring, [h + 0.014, h - 0.014], self.legs[s], center) + 0.003
                self.sheet([[(center[0] + math.sin(a) * size[r][c], center[1] - math.cos(a) * size[r][c], k) for c, a in enumerate(ring)] for r, k in enumerate((h + 0.014, h - 0.014))],
                           0.0035, "Strap", "thigh_twist_01_r", closed=True)

    @staticmethod
    def about(rows, center):
        return rows

    # ---- things on the head
    def measure_head(self):
        rig = self.body_rig[:, BONES.index("head")]
        used = np.array(sorted(self.person.groups["body"]))
        skull = self.body[used][rig[used] > 0.9]
        top = skull[:, 2].max()
        crown = skull[skull[:, 2] > top - 0.11]
        self.crown = np.array([0, (crown[:, 1].min() + crown[:, 1].max()) / 2, top - 0.105])
        self.half = np.array([np.abs(crown[:, 0]).max(), (crown[:, 1].max() - crown[:, 1].min()) / 2, 0.105])
        self.eyes = self.fit.points(self.person.scene()[sorted(self.person.groups["helper-l-eye"])], self.person.weights[sorted(self.person.groups["helper-l-eye"])]).mean(0)
        front = skull[(np.abs(skull[:, 0]) < 0.01) & (skull[:, 2] < self.eyes[2] - 0.05)]
        self.chin = front[np.argmin(front[:, 2] + np.abs(front[:, 1] - front[:, 1].min()) * 0.4)]
        self.face = front[:, 1].min()

    square = 1.0                                        # below 1 a dome gets a flatter top and steeper sides

    def dome(self, azimuth, elevation, gap):
        """Point above the skull. azimuth 0 is the front, 90 the left ear."""
        a, e = math.radians(azimuth), math.radians(elevation)
        size = self.half + gap
        out, up = abs(math.cos(e)) ** self.square, math.copysign(abs(math.sin(e)) ** self.square, e)
        return self.crown + size * [out * math.sin(a), -out * math.cos(a), up]

    def patch(self, azimuths, elevations, gap, thick, slot, columns=13, rows=6):
        grid = [[self.dome(a, e, gap) for a in np.linspace(*azimuths, columns)] for e in np.linspace(elevations[1], elevations[0], rows)]
        self.sheet(self.up_grid(grid), thick, slot, "head")

    def up_grid(self, grid):
        return grid

    def shell_hat(self, edge, gap, thick, slot, rows=11, columns=40):
        """A dome from its lower edge to the top. edge: azimuth -> elevation in degrees."""
        points, faces = [], []
        for layer in (0, thick):
            for c in range(columns):
                a = 360 * c / columns
                low = edge(a if a <= 180 else a - 360)
                for r in range(rows):
                    points.append(self.dome(a, low + (89 - low) * (r / (rows - 1)) ** 0.9, gap + layer))
        n = rows * columns
        for c in range(columns):
            d = (c + 1) % columns
            for r in range(rows - 1):
                a, b, e, f = c * rows + r, d * rows + r, d * rows + r + 1, c * rows + r + 1
                faces += [[n + a, n + b, n + e, n + f], [f, e, b, a]]
            faces.append([c * rows, d * rows, n + d * rows, n + c * rows])
        faces += [[n + c * rows + rows - 1 for c in range(columns)], [c * rows + rows - 1 for c in range(columns)][::-1]]
        self.solid(np.array(points), faces, slot, "head", round_head=True)

    def helmet(self):
        extras = self.look["extras"]
        gap = 0.017

        def edge(a):
            a = abs(a)
            return float(np.interp(a, [0, 38, 62, 84, 108, 135, 180], [9, 8, 13, 17, 8, -16, -22]))

        self.shell_hat(edge, gap, 0.009, "Hard")
        self.shell_hat(lambda a: edge(a) - 3, 0.006, 0.010, "Strap", 6)
        rim = [self.dome(a, edge(a if a <= 180 else a - 360), gap + 0.0055) for a in range(0, 361, 9)]
        self.tube(rim, 0.0058, "Strap", "head", 8)
        for side in (1, -1):                            # rails above the ears
            self.patch((side * 64, side * 122), (23, 31), gap + 0.009, 0.007, "Plastic", 9, 3)
            for a in (72, 90, 108):
                p = self.dome(side * a, 27, gap + 0.018)
                self.box(p, (0.012, 0.010, 0.016), "Plastic", "head", None, 0.002)
            self.patch((side * 28, side * 58), (38, 62), gap + 0.009, 0.0018, "Strap", 5, 5)
            # Chin strap: two bands that meet at the jaw
            jaw = np.array([side * self.half[0] * 0.80, self.eyes[1] + 0.055, self.chin[2] + 0.035])
            under = self.chin + [side * 0.018, 0.012, -0.014]
            for a in (58, 118):
                start = self.dome(side * a, edge(a) + 2, 0.010)
                self.tube([start, (start + jaw) / 2 + [side * 0.006, 0, 0], jaw], 0.0072, "Strap", "head", 8, (np.array([side, 0, 0.0]), 0.25))
            self.tube([jaw, (jaw + under) / 2 + [side * 0.010, -0.004, -0.006], under, self.chin + [0, 0.004, -0.013]], 0.0072, "Strap", "head", 8,
                      (np.array([side * 0.4, 0, 0.91]), 0.3))
        mount = self.dome(0, 28, gap + 0.012)
        tilt = np.array([[1, 0, 0], [0, -0.88, 0.47], [0, 0.47, 0.88]])
        self.box(mount, (0.050, 0.012, 0.058), "Plastic", "head", np.stack([[1, 0, 0], [0, -0.88, 0.47], [0, 0.47, 0.88]], 1), 0.003)
        if "nvg" in extras:
            arm = mount + [0, -0.020, 0.030]
            self.box(arm, (0.030, 0.040, 0.026), "Plastic", "head", tilt.T, 0.004)
            for side in (1, -1):
                base = mount + [side * 0.034, -0.030, 0.052]
                way = np.array([0, -0.50, 0.866])
                self.tube([base - way * 0.030, base - way * 0.026, base + way * 0.022, base + way * 0.024, base + way * 0.058], [0.015, 0.018, 0.018, 0.021, 0.021], "Plastic", "head", 18)
                self.tube([base + way * 0.0575, base + way * 0.0590], 0.0175, "Lens", "head", 18)
            self.box(mount + [0, -0.034, 0.056], (0.070, 0.022, 0.018), "Plastic", "head", tilt.T, 0.004)
        if "goggles" in extras:
            self.patch((-46, 46), (17, 43), gap + 0.012, 0.014, "Plastic", 15, 7)
            self.patch((-41, 41), (20, 40), gap + 0.024, 0.0060, "Lens", 15, 6)
            for side in (1, -1):
                self.patch((side * 46, side * 175), (22, 30), gap + 0.010, 0.0030, "Strap", 15, 3)
        if "visor" in extras:
            self.patch((-62, 62), (26, 66), gap + 0.030, 0.0050, "Lens", 19, 9)
            self.patch((-64, 64), (22, 27), gap + 0.028, 0.0090, "Plastic", 19, 3)
            for side in (1, -1):
                self.tube([self.dome(side * 74, 25, gap + 0.008), self.dome(side * 74, 25, gap + 0.034)], 0.017, "Plastic", "head", 16)
                self.patch((side * 60, side * 78), (24, 34), gap + 0.026, 0.0060, "Plastic", 4, 3)

    def hat(self):
        cap = self.look["head"] == "cap"
        gap = 0.007
        self.square = 0.90 if cap else 0.66
        front = 13 if cap else 10
        back = -8 if cap else -4
        edge = lambda a: float(np.interp(abs(a), [0, 60, 110, 180], [front, front - 3, 2, back]))
        self.shell_hat(edge, gap, 0.003, "Hard", 11)
        grid = []
        if cap:                                         # a curved peak
            for r, reach in enumerate(np.linspace(0.0, 0.072, 6)):
                row = []
                for a in np.linspace(-56, 56, 15):
                    p = self.dome(a, front - 1, gap + 0.002)
                    out = math.cos(math.radians(a) * 1.60)
                    row.append(p + [math.sin(math.radians(a)) * reach * 0.16, -reach * max(out, 0) ** 0.7, -0.12 * reach - 0.016 * (a / 56) ** 2 * (r / 5) - reach * reach * 1.6])
                grid.append(row)
            self.sheet(grid[::-1], 0.0035, "Hard", "head")
            self.tube([self.dome(0, 88.5, gap), self.dome(0, 88.5, gap + 0.004)], 0.006, "Hard", "head", 12)
        else:                                           # boonie: soft brim all round, with a band
            for r, reach in enumerate(np.linspace(0.0, 0.062, 6)):
                row = []
                for a in np.arange(0, 360, 9):
                    signed = a if a <= 180 else a - 360
                    p = self.dome(a, edge(signed), gap + 0.001)
                    t = math.radians(a)
                    wave = 0.006 * math.sin(3 * t + 0.6) + 0.004 * math.sin(5 * t)
                    row.append(p + [math.sin(t) * reach, -math.cos(t) * reach, -reach * 0.28 + wave * r / 5])
                grid.append(row)
            self.sheet(grid[::-1], 0.0035, "Hard", "head", closed=True)
            band = [[self.dome(a, edge(a if a <= 180 else a - 360) + e, gap + 0.003) for a in np.arange(0, 360, 9)] for e in (13, 7)]
            self.sheet(band, 0.003, "Strap", "head", closed=True)

    def headset(self):
        for side in (1, -1):
            ear = np.array([side * (self.half[0] + 0.004), self.eyes[1] + 0.088, self.eyes[2] - 0.012])
            out = np.array([side, 0, 0.0])
            self.tube([ear - out * 0.012, ear - out * 0.002, ear + out * 0.004, ear + out * 0.020, ear + out * 0.026], [0.036, 0.038, 0.033, 0.033, 0.027], "Plastic", "head", 22)
            self.tube([ear + out * 0.004 + [0, 0, 0.03], self.dome(side * 92, 26, 0.024)], 0.0045, "Metal", "head", 8)
        ear = np.array([self.half[0] + 0.016, self.eyes[1] + 0.070, self.eyes[2] - 0.030])
        mouth = np.array([0.030, self.face - 0.012, self.eyes[2] - 0.078])
        self.tube([ear, (ear * 0.62 + mouth * 0.38) + [0.012, 0, -0.012], (ear * 0.25 + mouth * 0.75) + [0.010, -0.006, -0.006], mouth], 0.0026, "Plastic", "head", 8)
        self.tube([mouth + [0.007, 0.002, 0], mouth - [0.007, 0.002, 0]], 0.0070, "Strap", "head", 10)

    def eyewear(self):
        grid = []
        wide = self.half[0] + 0.004
        for z in np.linspace(0.021, -0.023, 6):
            row = []
            for a in np.linspace(-74, 74, 19):
                t = math.radians(a)
                nose = 0.012 * math.exp(-(a / 9) ** 2) * (1 if z < 0 else 0)
                row.append((math.sin(t) * wide, self.eyes[1] + 0.070 - math.cos(t) * 0.098 , self.eyes[2] + z + nose))
            grid.append(row)
        self.sheet(grid, 0.0022, "Lens", "head")
        self.tube([np.array(p) + [0, -0.001, 0.001] for p in grid[0]], 0.0028, "Plastic", "head", 8)

    def scarf(self):
        neck = SPOT["neck_01"]
        for level, (z, size, fat) in enumerate(((-0.008, 0.086, 0.026), (0.020, 0.078, 0.024), (0.045, 0.070, 0.020))):
            path = []
            for i in range(25):
                t = math.tau * i / 24 + math.pi
                path.append((math.sin(t) * size * 1.0, neck[1] - 0.012 - math.cos(t) * size * 1.02 - 0.010 * max(math.cos(t), 0),
                             neck[2] + z - 0.024 * max(math.cos(t), 0) + 0.006 * math.sin(3 * t + level * 2)))
            self.tube(path, [fat * (1 + 0.12 * math.sin(i * 1.7 + level)) for i in range(25)], "Scarf", "neck_01", 12)

    def braid(self):
        hat_edge = self.crown[2] + (0.02 if self.look["head"] == "helmet" else -0.010)      # a soft hat sits closer to the head
        keep = lambda p: (p[:, 2] < hat_edge) & ((p[:, 1] > self.eyes[1] + 0.094) | (p[:, 2] < self.chin[2]))
        self.clothes("hair", "braid01", "Hair", keep=keep)

    def build(self):
        self.dress()
        self.measure_head()
        self.backpack()
        self.torso_gear()
        self.leg_gear()
        if self.look["head"] == "helmet":
            self.helmet()
        else:
            self.hat()
        for extra, make in (("headset", self.headset), ("eyewear", self.eyewear), ("scarf", self.scarf)):
            if extra in self.look["extras"]:
                make()
        if self.look.get("braid"):
            self.braid()
        return self.mesh()

    def mesh(self):
        data = bpy.data.meshes.new(f"SK_{self.name}")
        points = np.concatenate(self.points)
        data.from_pydata(points.tolist(), [], self.faces)
        for slot in self.slots:
            name = f"MI_Op_{slot}"
            data.materials.append(bpy.data.materials.get(name) or bpy.data.materials.new(name))
        data.polygons.foreach_set("material_index", self.mats)
        data.polygons.foreach_set("use_smooth", [True] * len(data.polygons))
        layer = data.uv_layers.new(name="UVMap")
        layer.data.foreach_set("uv", np.concatenate([np.asarray(u, float).ravel() for u in self.uvs]))
        data.set_sharp_from_angle(angle=math.radians(48))
        weights = np.concatenate(self.weights)
        obj = bpy.data.objects.new(data.name, data)
        groups = [obj.vertex_groups.new(name=b) for b in BONES]
        strongest = np.sort(weights, 1)[:, -4][:, None]
        weights = np.where(weights >= np.maximum(strongest, 0.01), weights, 0)
        weights /= weights.sum(1, keepdims=True)
        for index, group in enumerate(groups):
            for value in np.unique(np.round(weights[:, index], 3)):
                if value > 0:
                    group.add(np.nonzero(np.round(weights[:, index], 3) == value)[0].tolist(), float(value), "REPLACE")
        return obj


def armature():
    data = bpy.data.armatures.new("Armature")
    rig = bpy.data.objects.new("Armature", data)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name, (parent, place, axes) in SKELETON.items():
        bone = data.edit_bones.new(name)
        bone.head, bone.tail = (0, 0, 0), (0, 0.05, 0)
        bone.matrix = Matrix.Translation(Vector(place)) @ Matrix(axes.tolist()).to_4x4()
        if parent in data.edit_bones:
            bone.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig = armature()
    for name in sys.argv[1:] or OPERATORS:
        collection = bpy.data.collections.new(f"SK_{name}")
        bpy.context.scene.collection.children.link(collection)
        obj = Soldier(name).build()
        collection.objects.link(obj)
        collection.objects.link(rig)
        obj.parent = rig
        obj.modifiers.new("Armature", "ARMATURE").object = rig
        print(f"[Strikepoint] {name}: {sum(len(p.vertices) - 2 for p in obj.data.polygons)} triangles, {[m.name for m in obj.data.materials]}")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(os.path.join(FOLDER, "Operators.blend")), compress=True)


if __name__ == "__main__":
    main()
