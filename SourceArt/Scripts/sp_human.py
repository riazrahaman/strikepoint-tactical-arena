"""Strikepoint: people from the MakeHuman base mesh. Used by sp_operators.py.

Everything read here is CC0 (public domain): the base mesh, targets and weights from
github.com/makehumancommunity/mpfb2, and skins, eyes, hair and clothes from the MakeHuman system
assets. They are not in this repository. Set MH_DATA to mpfb2's src/mpfb/data folder and MH_ASSETS
to the unpacked system assets.

Positions come out in metres, facing -Y, left hand at +X, feet at Z = 0.
"""
import gzip
import json
import os

import numpy as np

DATA = os.environ.get("MH_DATA", "/tmp/mh/x/mpfb2-master/src/mpfb/data")
ASSETS = os.environ.get("MH_ASSETS", "/tmp/mh/sys")


def read_obj(path):
    """Vertices, UVs, and faces as (vertex indices, UV indices, group)."""
    points, uvs, faces, group = [], [], [], ""
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            word = line.split()
            if not word:
                continue
            if word[0] == "v":
                points.append([float(c) for c in word[1:4]])
            elif word[0] == "vt":
                uvs.append([float(c) for c in word[1:3]])
            elif word[0] == "g":
                group = word[1] if len(word) > 1 else ""
            elif word[0] == "f":
                corners = [c.split("/") for c in word[1:]]
                faces.append(([int(c[0]) - 1 for c in corners],
                              [int(c[1]) - 1 if len(c) > 1 and c[1] else 0 for c in corners], group))
    return np.array(points), np.array(uvs), faces


def to_scene(points):
    """MakeHuman's decimetres, Y up, to metres, Z up."""
    return np.stack([points[:, 0], -points[:, 2], points[:, 1]], 1) / 10


class Person:
    """macros: MakeHuman target file (below targets/, without ending): strength."""

    def __init__(self, targets):
        self.points, self.uvs, self.faces = read_obj(os.path.join(DATA, "3dobjs", "base.obj"))
        for name, strength in targets.items():
            self.add_target(name, strength)
        with open(os.path.join(DATA, "rigs", "standard", "weights.game_engine.json"), encoding="utf-8") as handle:
            table = json.load(handle)["weights"]
        self.bones = [bone for bone in table if table[bone]]
        self.weights = np.zeros((len(self.points), len(self.bones)))
        for index, bone in enumerate(self.bones):
            pairs = np.array(table[bone])
            self.weights[pairs[:, 0].astype(int), index] = pairs[:, 1]
        self.groups = {}
        for corners, _, group in self.faces:
            self.groups.setdefault(group, set()).update(corners)
        self.floor = self.points[sorted(self.groups["joint-ground"])][:, 1].mean()
        self.weights /= np.maximum(self.weights.sum(1, keepdims=True), 1e-9)

    def add_target(self, name, strength):
        with gzip.open(os.path.join(DATA, "targets", name + ".target.gz"), "rt") as handle:
            rows = np.array([[float(c) for c in line.split()] for line in handle if line.strip() and line[0] != "#"])
        if len(rows):
            self.points[rows[:, 0].astype(int)] += rows[:, 1:4] * strength

    def scene(self, points=None):
        points = (self.points if points is None else points).copy()
        points[:, 1] -= self.floor
        return to_scene(points)

    def joints(self):
        """Bone name: (head, tail), in the scene's metres."""
        with open(os.path.join(DATA, "rigs", "standard", "rig.game_engine.json"), encoding="utf-8") as handle:
            rig = json.load(handle)
        points = self.scene()

        def spot(end):
            if end["strategy"] == "CUBE":
                return points[sorted(self.groups[end["cube_name"]])].mean(0)
            if end["strategy"] == "VERTEX":
                return points[end["vertex_index"]]
            return points[end["vertex_indices"]].mean(0)

        return {name: (spot(bone["head"]), spot(bone["tail"])) for name, bone in rig.items() if "head" in bone}

    def wear(self, folder, name):
        """Fits a piece of clothing. Returns points, UVs, faces, weights."""
        base = os.path.join(ASSETS, folder, name)
        found = next(f for f in os.listdir(base) if f.endswith(".mhclo"))
        scale, rows, source, reading = np.ones(3), [], None, False
        with open(os.path.join(base, found), encoding="utf-8", errors="replace") as handle:
            for line in handle:
                word = line.split()
                if not word or word[0].startswith("#"):
                    continue
                if word[0] == "obj_file":
                    source = word[1]
                elif word[0] in ("x_scale", "y_scale", "z_scale"):
                    axis = "xyz".index(word[0][0])
                    one, two = self.points[int(word[1])], self.points[int(word[2])]
                    scale[axis] = abs(one[axis] - two[axis]) / float(word[3])
                elif word[0] == "verts":
                    reading = True
                elif reading:
                    try:
                        rows.append([float(c) for c in word])
                    except ValueError:
                        reading = not rows          # a few settings can stand before the rows
        corners = np.array([[r[0]] * 3 if len(r) == 1 else r[:3] for r in rows]).astype(int)
        share = np.array([[1, 0, 0] if len(r) == 1 else r[3:6] for r in rows])
        shift = np.array([[0, 0, 0] if len(r) < 9 else r[6:9] for r in rows]) * scale
        points = (self.points[corners] * share[:, :, None]).sum(1) + shift
        weights = np.maximum((self.weights[corners] * share[:, :, None]).sum(1), 0)
        weights /= np.maximum(weights.sum(1, keepdims=True), 1e-9)
        shape, uvs, faces = read_obj(os.path.join(base, source))
        if len(shape) != len(points):
            raise ValueError(f"{name}: {len(shape)} points, but {len(points)} rows")
        return self.scene(points), uvs, faces, weights


def build(gender, race, muscle=0.75, weight=0.5, extra=None):
    """An adult. muscle and weight run from 0 to 1, 0.5 is average."""
    parts = {f"macrodetails/{race}-{gender}-young": 1.0}
    m = {"averagemuscle": 1 - abs(muscle - 0.5) * 2, ("maxmuscle" if muscle > 0.5 else "minmuscle"): abs(muscle - 0.5) * 2}
    w = {"averageweight": 1 - abs(weight - 0.5) * 2, ("maxweight" if weight > 0.5 else "minweight"): abs(weight - 0.5) * 2}
    for a, one in m.items():
        for b, two in w.items():
            if one * two > 0:
                parts[f"macrodetails/universal-{gender}-young-{a}-{b}"] = one * two
    return Person({**parts, **(extra or {})})
