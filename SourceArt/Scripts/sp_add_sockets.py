"""Strikepoint: adds the four standard sockets to a weapon collection in Blender.

Click the weapon's collection in the Outliner, then run. Positions are estimates:
move each empty to its exact spot before you run sp_export.py. Existing sockets stay.
The weapon must point to +X, with its grip up along +Z. Red arrow (X) = forward.
"""
import math

import bpy
from mathutils import Euler, Vector


def world_points(objects):
    return [o.matrix_world @ v.co for o in objects for v in o.data.vertices]


def middle(points):
    return sum(points, Vector()) / len(points)


def main():
    collection = bpy.context.collection
    if not collection.name.startswith("SK_W"):
        raise RuntimeError("Click a weapon collection first. Its name starts with SK_W.")
    bpy.context.view_layer.update()
    parts = [o for o in collection.all_objects if o.type == "MESH" and not o.name.startswith("UCX_")]
    if not parts:
        raise RuntimeError(f"{collection.name} has no mesh parts.")

    def part(name):
        return next((o for o in parts if o.name.split(".")[0].endswith(f"_{name}")), None)

    points = world_points(parts)
    front = max(p.x for p in points)
    back = min(p.x for p in points)
    body = part("Body")
    body_points = world_points([body]) if body else points
    receiver = middle(body_points)

    bolt = part("Bolt") or part("ChargingHandle")
    right_side = min(p.y for p in body_points)
    eject = middle(world_points([bolt])) if bolt else receiver.copy()
    eject.y = right_side

    hand_x = back + (front - back) * 0.65
    near_hand = [p for p in body_points if abs(p.x - hand_x) < (front - back) * 0.1] or body_points
    places = {
        "Muzzle": (middle([p for p in points if p.x > front - 0.005]), 0),
        "LeftHandIK": (Vector((hand_x, 0, min(p.z for p in near_hand))), 0),
        "OpticMount": (Vector((receiver.x, 0, max(p.z for p in body_points))), 0),
        "ShellEject": (eject, -90),     # X points out of the weapon's right side
    }

    taken = {o.name.split(".")[0] for o in collection.all_objects}
    for name, (location, yaw) in places.items():
        if f"SOCKET_{name}" in taken:
            print(f"[Strikepoint] kept SOCKET_{name}")
            continue
        empty = bpy.data.objects.new(f"SOCKET_{name}", None)
        empty.empty_display_type = "ARROWS"
        empty.empty_display_size = 0.05
        empty.location = location
        empty.rotation_euler = Euler((0, 0, math.radians(yaw)))
        collection.objects.link(empty)
        print(f"[Strikepoint] added SOCKET_{name} at {tuple(round(c, 3) for c in location)}")


main()
