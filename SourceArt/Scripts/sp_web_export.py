"""Strikepoint: turns the .blend files into the files the browser version loads, in play/assets.

  python sp_web_export.py maps|operators|weapons|pictures ...      needs `pip install bpy pillow` and gltfpack (npm) on the PATH
Everything keeps its material names: play/src/looks.js knows what each one looks like. glTF is metres with Y up.
"""
import json
import math
import os
import subprocess
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "..", "..", "play", "assets")
WORK = os.path.join(os.environ.get("TMPDIR", "/tmp"), "strikepoint_web")
MAPS = {"M01": "M01/M01_AbandonedCity.blend", "M02": "M02/M02_NormalCity.blend", "M03": "M03/M03.blend"}
ONLY = os.environ.get("ONLY", "").split(",") if "ONLY" in os.environ else ()       # e.g. ONLY=M03
OWN_SHADER = ("SM_M03_Sea", "SM_M03_Sky")       # drawn by the game itself


def pack(name, *options):
    source, target = os.path.join(WORK, f"{name}.glb"), os.path.join(OUT, f"{name}.glb")
    subprocess.run(["gltfpack", "-i", source, "-o", target, "-cc", "-kn", "-km", "-kv", "-vtf", *options], check=True)
    print(f"[Strikepoint] {name}: {os.path.getsize(source) // 1024} KB -> {os.path.getsize(target) // 1024} KB")


def export(name, objects, **options):
    keep = bpy.data.scenes.new("Web")
    for obj in objects:
        keep.collection.objects.link(obj)
    bpy.context.window.scene = keep
    for obj in keep.objects:
        obj.hide_viewport = False
        obj.hide_set(False)
        obj.select_set(True)
    os.makedirs(WORK, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(WORK, f"{name}.glb"), export_format="GLB", use_selection=True, use_active_scene=True, export_yup=True,
                              export_materials="EXPORT", export_animations=False, export_image_format="NONE", **options)


def web(x, y, z):
    """Unreal centimetres, left-handed with Z up -> metres, right-handed with Y up."""
    return [round(x / 100, 3), round(z / 100, 3), round(y / 100, 3)]


def maps():
    for code, path in MAPS.items():
        if ONLY and code not in ONLY:
            continue
        bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "..", path))
        with open(os.path.join(HERE, "..", code, "Export", f"{code}_layout.json"), encoding="utf-8") as handle:
            layout = json.load(handle)
        shown, hulls = [], {}
        for collection in bpy.data.collections:
            if not collection.name.startswith("SM_") or collection.name in OWN_SHADER:
                continue
            hulls[collection.name] = [obj for obj in collection.objects if obj.name.startswith("UCX_")]
            obj = next(o for o in collection.objects if o.type == "MESH" and not o.name.startswith("UCX_"))
            obj.name = collection.name
            shown.append(obj)
        places, triangles = {}, []
        reach_x, reach_y = (s / 100 + 25 for s in layout["half_size"]) if "half_size" in layout else (90, 60)
        for item in layout["actors"]:
            x, y, z = (c / 100 for c in item["location"])
            place = Matrix.Translation((x, -y, z)) @ Matrix.Rotation(math.radians(-item["yaw"]), 4, "Z")
            places.setdefault(item["mesh"], []).append([*web(*item["location"]), round(math.radians(-item["yaw"]), 5)])
            if any(word in item["mesh"] for word in ("_Water", "_Weeds", "_Cables", "_TreeGrate")):
                continue
            for hull in hulls[item["mesh"]]:
                turned = place @ hull.matrix_world
                points = [turned @ v.co for v in hull.data.vertices]
                if max(p.z for p in points) < -30:          # the stand-in of things without a body
                    continue
                if min(p.x for p in points) > reach_x or max(p.x for p in points) < -reach_x or min(p.y for p in points) > reach_y or max(p.y for p in points) < -reach_y:
                    continue                                # the skyline
                middle = sum(points, Vector()) / len(points)
                for face in hull.data.polygons:
                    corners = [points[i] for i in face.vertices]
                    for b, c in zip(corners[1:], corners[2:]):
                        a = corners[0]
                        normal = (b - a).cross(c - a)
                        if normal.length < 1e-6:
                            continue
                        if normal.dot(a - middle) < 0:
                            b, c = c, b
                        triangles += [p for corner in (a, b, c) for p in (corner.x, corner.z, -corner.y)]
        water = [{"min": web(w["center"][0] - w["size"][0] / 2, w["center"][1] - w["size"][1] / 2, w["center"][2] - w["size"][2] / 2),
                  "max": web(w["center"][0] + w["size"][0] / 2, w["center"][1] + w["size"][1] / 2, w["center"][2] + w["size"][2] / 2)}
                 for w in layout.get("water", [layout["water_trigger"]] if "water_trigger" in layout else [])]
        with open(os.path.join(OUT, f"{code}.json"), "w", encoding="utf-8") as handle:
            json.dump({"places": places, "cutOff": layout.get("cut_off", []), "water": water, "halfSize": [s / 100 for s in layout["half_size"]] if "half_size" in layout else None,
                       "seaLevel": layout["sea_level"] / 100 if "sea_level" in layout else None,
                       "spawns": [[*web(s["location"][0], s["location"][1], s["location"][2] - 100), round(math.radians(-s["yaw"]), 4)] for s in layout["spawns"]]}, handle, separators=(",", ":"))
        np.round(np.array(triangles, np.float32) * 200).astype("<i2").tofile(os.path.join(OUT, f"{code}_solid.bin"))       # half centimetres
        print(f"[Strikepoint] {code}: {len(triangles) // 9} solid triangles")
        export(code, shown, export_normals=True, export_texcoords=True)
        pack(code, "-vp", "16", "-vn", "8")


def shade(objects, samples=48, reach=0.35):
    """Soft shadows in creases, baked into the points of the meshes."""
    scene = bpy.data.scenes.new("Bake")
    bpy.context.window.scene = scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    world = scene.world = bpy.data.worlds.new("Bake")
    world.light_settings.distance = reach
    for obj in objects:
        scene.collection.objects.link(obj)
        obj.hide_render = False
    for obj in objects:
        for other in objects:
            other.select_set(other == obj)
        bpy.context.view_layer.objects.active = obj
        layer = obj.data.color_attributes.new("Shade", "BYTE_COLOR", "POINT")
        obj.data.color_attributes.active_color = layer
        obj.data.color_attributes.render_color_index = len(obj.data.color_attributes) - 1
        bpy.ops.object.bake(type="AO", target="VERTEX_COLORS")


def operators():
    from sp_operator_list import OPERATORS
    for name in OPERATORS:
        bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "..", "Operators", "Operators.blend"))
        body = bpy.data.objects[f"SK_{name}"]
        rig = body.find_armature()
        for other in OPERATORS:
            if other != name:
                bpy.data.objects.remove(bpy.data.objects[f"SK_{other}"])
        shade([body])
        export(name, [body, rig], export_normals=True, export_texcoords=True, export_skins=True, export_def_bones=False, export_vertex_color="ACTIVE", export_all_vertex_colors=False)
        pack(name, "-vp", "16", "-vn", "10", "-si", "0.62", "-slb")
        os.replace(os.path.join(OUT, f"{name}.glb"), os.path.join(OUT, f"{name}_near.glb"))
        pack(name, "-vp", "14", "-vn", "8", "-si", "0.2", "-slb")
        os.replace(os.path.join(OUT, f"{name}.glb"), os.path.join(OUT, f"{name}_far.glb"))


def weapons():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "..", "Weapons", "Weapons.blend"))
    objects, sockets = [], {}
    for collection in bpy.data.collections:
        if not collection.name.startswith("SK_W"):
            continue
        parts = [o for o in collection.objects if o.type == "MESH"]
        for part in parts:
            objects.append(part)
        sockets[collection.name[3:]] = {o.name.split(".")[0][7:]: [round(c, 4) for c in (o.matrix_world.translation.x, o.matrix_world.translation.z, -o.matrix_world.translation.y)]
                                        for o in collection.objects if o.type == "EMPTY"}
    shade(objects, reach=0.05)
    export("weapons", objects, export_normals=True, export_texcoords=True, export_vertex_color="ACTIVE", export_all_vertex_colors=False)
    pack("weapons", "-vp", "16", "-vn", "8", "-si", "0.5")
    with open(os.path.join(OUT, "weapons.json"), "w", encoding="utf-8") as handle:
        json.dump(sockets, handle, separators=(",", ":"))


def pictures():
    """Textures and menu art, small enough for a phone."""
    import ast

    from PIL import Image
    from sp_city_surfaces import DEFAULTS, SURFACES
    from sp_operator_list import CARRIES, OPERATORS, ROLES, SKINS, SWATCHES
    jobs = []
    textures = os.path.join(HERE, "..", "Textures")
    for name in ("Concrete", "Brick", "Asphalt", "Paving", "Soil", "Bark"):
        jobs += [(f"City/T_{name}_M", 1024, 82), (f"City/T_{name}_N", 512, 86)]
    jobs += [("City/T_Plants_D", 1024, 82), ("T_Paint_M", 1024, 84), ("T_Paint_N", 512, 86), ("T_Deck_M", 1024, 82), ("T_Deck_N", 1024, 84), ("T_Wood_M", 512, 82), ("T_Wood_N", 512, 84),
             ("T_Sky_M", 1024, 86), ("T_Water_N", 512, 88)]
    folder = os.path.join(textures, "Operators")
    for file in sorted(os.listdir(folder)):
        size = 512 if "Cloth" in file or "Eyes" in file or "Brows" in file or "Lashes" in file else 1024
        jobs.append((f"Operators/{file[:-4]}", size, 86 if "Skin" in file else 82))
    for path, size, quality in jobs:
        image = Image.open(os.path.join(textures, f"{path}.png"))
        image = image.convert("RGBA" if image.mode == "RGBA" else "RGB")
        image.resize((size, size), Image.LANCZOS).save(os.path.join(OUT, "textures", f"{os.path.basename(path)}.webp"), quality=quality, method=6, exact=True)
    ui = os.path.join(HERE, "..", "UI")
    for file in sorted(os.listdir(ui)):
        image = Image.open(os.path.join(ui, file))
        if "Hero" in file:
            image = image.resize((840, 960), Image.LANCZOS)
        elif "Backdrop" in file:
            image = image.resize((1920, 1080), Image.LANCZOS)
        image.save(os.path.join(OUT, "ui", f"{file[:-4]}.webp"), quality=86, method=6)

    tree = ast.parse(open(os.path.join(HERE, "sp_ship_materials.py"), encoding="utf-8").read())
    ship = {node.targets[0].id: ast.literal_eval(node.value) for node in tree.body
            if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in ("DEFAULTS", "SURFACES", "TEXTURES")}
    data = {"city": {name: {"texture": row[0], "Tile": row[1], "A": row[2], "B": row[3], "Line": row[4], **DEFAULTS, **row[5]} for name, row in SURFACES.items()},
            "ship": {name: {"texture": ship["TEXTURES"].get(name, "T_Paint")[2:], "Paint": color, **ship["DEFAULTS"], **changes} for name, (color, changes) in ship["SURFACES"].items()},
            "operators": {name: {"title": ROLES[name][0], "role": ROLES[name][1], "primary": ROLES[name][2], "secondary": ROLES[name][3], "woman": look["gender"] == "female", "eyes": look["eyes"], "hair": look["hair_color"],
                                 "skins": [{"name": s[0], "shirt": s[1], "trousers": s[2], "gear": s[3], "hard": s[4]} for s in SKINS[name]]} for name, look in OPERATORS.items()},
            "swatches": SWATCHES}
    with open(os.path.join(OUT, "looks.json"), "w", encoding="utf-8") as handle:
        json.dump(data, handle, separators=(",", ":"))


if __name__ == "__main__":
    for folder in ("textures", "ui"):
        os.makedirs(os.path.join(OUT, folder), exist_ok=True)
    for task in sys.argv[1:] or ("maps", "operators", "weapons", "pictures"):
        {"maps": maps, "operators": operators, "weapons": weapons, "pictures": pictures}[task]()
