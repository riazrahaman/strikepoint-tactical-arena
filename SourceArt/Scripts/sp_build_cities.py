"""Strikepoint: imports Abandoned City and Normal City and builds their levels.

Run after sp_import_art.py, in the same way as sp_build_project.py. Safe to run again.
The FBX files and layouts come from the two .blend files, by sp_export.py.
"""
import glob
import json
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import sp_city_materials  # noqa: E402

ROOT = "/Game/Strikepoint"
SKY = f"{ROOT}/Maps/M03_CargoShip/Meshes/SM_M03_Sky"
TAG = "SP_City"
SMALL_ENDS = 7000.0                     # cm. Small things are not drawn farther away.
# name of the .blend's folder: level, data asset, what the light is like
CITIES = {
    "M01": {"name": "M01_AbandonedCity", "sound": "S_Wind_Loop", "text": "Ruined streets, a factory, a canal and a fallen highway",
            "sun": (-34, 128), "bright": 5.5, "warm": unreal.LinearColor(1.0, 0.93, 0.84), "fog": 0.022, "fade": 0.86, "exposure": 0.25, "land": "Soil"},
    "M02": {"name": "M02_NormalCity", "sound": "S_City_Loop", "text": "A plaza, a parking garage, a museum and a monorail station",
            "sun": (-48, 142), "bright": 9.0, "warm": unreal.LinearColor(1.0, 0.97, 0.92), "fog": 0.006, "fade": 0.98, "exposure": 0.1, "land": "Road"},
}
assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()


def import_file(path, folder, options=None):
    task = unreal.AssetImportTask()
    for key, value in {"filename": os.path.abspath(path), "destination_path": folder, "automated": True, "replace_existing": True, "save": True}.items():
        task.set_editor_property(key, value)
    if options:
        task.set_editor_property("options", options)
    tools.import_asset_tasks([task])
    name = os.path.splitext(os.path.basename(path))[0]
    asset = unreal.load_asset(f"{folder}/{name}")
    if asset is None:
        raise RuntimeError(f"{path} did not import as {folder}/{name}")
    return asset


def import_meshes(code, folder, palette):
    editor = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    options = unreal.FbxImportUI()
    for key, value in {"import_mesh": True, "import_as_skeletal": False, "import_materials": False, "import_textures": False}.items():
        options.set_editor_property(key, value)
    data = options.static_mesh_import_data
    data.set_editor_property("combine_meshes", True)
    data.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    data.set_editor_property("auto_generate_collision", True)       # off would skip the UCX_ shapes too
    meshes = {}
    paths = sorted(glob.glob(os.path.join(HERE, "..", code, "Export", "*.fbx")))
    if not paths:
        raise RuntimeError(f"Run sp_export.py on the .blend in SourceArt/{code} first")
    for path in paths:
        mesh = import_file(path, folder, options)
        name = mesh.get_name()
        if editor.get_convex_collision_count(mesh) + editor.get_simple_collision_count(mesh) <= 0:
            raise RuntimeError(f"{name} was not imported with its collision")
        for index, slot in enumerate(mesh.get_editor_property("static_materials")):
            slot_name = str(slot.get_editor_property("material_slot_name"))
            if slot_name not in palette:
                raise RuntimeError(f"{name} has the unknown material slot {slot_name}")
            mesh.set_material(index, palette[slot_name])
        if mesh.get_num_triangles(0) > 1500 and not name.endswith(("Road", "Blocks", "Canal")):
            plants = any(part in name for part in ("Tree", "Weeds", "Planter"))
            steps = ((1.0, 1.0), (0.6, 0.12)) if plants else ((1.0, 1.0), (0.45, 0.30), (0.15, 0.08))
            levels = unreal.StaticMeshReductionOptions()
            levels.set_editor_property("auto_compute_lod_screen_size", False)
            levels.set_editor_property("reduction_settings", [unreal.StaticMeshReductionSettings(percent_triangles=share, screen_size=size) for share, size in steps])
            editor.set_lods(mesh, levels)
        assets.save_loaded_asset(mesh)
        meshes[name] = mesh
    unreal.log(f"Strikepoint: imported {len(meshes)} pieces for {code}.")
    return meshes


def place(code, meshes, palette):
    with open(os.path.join(HERE, "..", code, "Export", f"{code}_layout.json"), encoding="utf-8") as handle:
        layout = json.load(handle)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for actor in actors.get_all_level_actors():
        if actor.actor_has_tag(TAG):
            actors.destroy_actor(actor)

    def finish(actor, label, folder):
        actor.set_actor_label(label)
        actor.set_folder_path(folder)
        actor.set_editor_property("tags", [TAG])
        return actor

    small = set(layout["cut_off"])
    for item in layout["actors"]:
        name = item["mesh"]
        actor = finish(actors.spawn_actor_from_object(meshes[name], unreal.Vector(*item["location"]), unreal.Rotator(yaw=item["yaw"])), item["label"], "City")
        part = actor.static_mesh_component
        if name in small:
            part.set_editor_property("ld_max_draw_distance", SMALL_ENDS)
        if name.endswith("_Water") or "_Weeds" in name or name.endswith("_Cables"):
            part.set_collision_profile_name("NoCollision")
            part.set_editor_property("can_ever_affect_navigation", False)
            part.set_editor_property("cast_shadow", False)

    for index, item in enumerate(layout["spawns"]):
        finish(actors.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(*item["location"]), unreal.Rotator(yaw=item["yaw"])), f"Spawn_{index + 1:02d}", "Spawns")

    sky = finish(actors.spawn_actor_from_object(unreal.load_asset(SKY), unreal.Vector(0, 0, 0)), "Sky_Mesh", "Light").static_mesh_component
    sky.set_collision_profile_name("NoCollision")
    sky.set_editor_property("cast_shadow", False)
    sky.set_editor_property("can_ever_affect_navigation", False)

    # Land as far as you can see. The sky is black below the horizon, which only the sea hides on the ship. It lies under the canal.
    land = finish(actors.spawn_actor_from_object(unreal.load_asset("/Engine/BasicShapes/Plane"), unreal.Vector(0, 0, -700)), "Far_Land", "Light")
    land.set_actor_scale3d(unreal.Vector(18000, 18000, 1))
    land = land.static_mesh_component
    land.set_material(0, palette[f"M_City_{CITIES[code]['land']}"])
    land.set_collision_profile_name("NoCollision")
    land.set_editor_property("cast_shadow", False)
    land.set_editor_property("can_ever_affect_navigation", False)

    # Walls nobody sees, at the edge of the arena. Bullets pass.
    x, y = layout["half_size"]
    cube = unreal.load_asset("/Engine/BasicShapes/Cube")
    for label, center, size in (("North", (x + 100, 0), (200, 2 * y + 400)), ("South", (-x - 100, 0), (200, 2 * y + 400)), ("West", (0, -y - 100), (2 * x + 400, 200)), ("East", (0, y + 100), (2 * x + 400, 200))):
        actor = finish(actors.spawn_actor_from_object(cube, unreal.Vector(*center, 2000)), f"Edge_{label}", "Edge")
        actor.set_actor_scale3d(unreal.Vector(size[0] / 100, size[1] / 100, 60))
        actor.set_actor_hidden_in_game(True)
        actor.static_mesh_component.set_collision_profile_name("InvisibleWall")
        actor.static_mesh_component.set_editor_property("cast_shadow", False)

    for index, water in enumerate(layout["water"]):
        hazard = finish(actors.spawn_actor_from_class(unreal.SPWaterHazard, unreal.Vector(*water["center"])), f"WaterHazard_{index}", "City")
        hazard.set_editor_property("size", unreal.Vector(*water["size"]))

    nav = layout["nav_bounds"]                          # a volume made from code starts as a 2 m cube
    bounds = finish(actors.spawn_actor_from_class(unreal.NavMeshBoundsVolume, unreal.Vector(*nav["center"])), "NavBounds", "City")
    bounds.set_actor_scale3d(unreal.Vector(*[side / 200 for side in nav["size"]]))
    unreal.log(f"Strikepoint: placed {len(layout['actors'])} pieces and {len(layout['spawns'])} spawns.")
    return layout


def light(mood):
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    def spawn(actor_class, label, rotation=None):
        actor = actors.spawn_actor_from_class(actor_class, unreal.Vector(0, 0, 3000), rotation or unreal.Rotator())
        actor.set_actor_label(label)
        actor.set_folder_path("Light")
        actor.set_editor_property("tags", [TAG])
        return actor

    pitch, yaw = mood["sun"]
    sun = spawn(unreal.DirectionalLight, "Sun", unreal.Rotator(pitch=pitch, yaw=yaw)).light_component
    sun.set_mobility(unreal.ComponentMobility.MOVABLE)
    sun.set_editor_property("intensity", mood["bright"])
    sun.set_light_color(mood["warm"])
    sun.set_editor_property("atmosphere_sun_light", True)
    sun.set_editor_property("dynamic_shadow_distance_movable_light", 9000.0)
    spawn(unreal.SkyAtmosphere, "Sky")
    haze = spawn(unreal.ExponentialHeightFog, "Haze").component
    haze.set_editor_property("fog_density", mood["fog"])
    haze.set_editor_property("fog_height_falloff", 0.08)
    haze.set_editor_property("fog_cutoff_distance", 900000.0)       # the sky ball has its own haze
    sky = spawn(unreal.SkyLight, "SkyLight").light_component
    sky.set_mobility(unreal.ComponentMobility.MOVABLE)
    sky.set_editor_property("real_time_capture", True)
    lens = spawn(unreal.PostProcessVolume, "Lens")
    lens.set_editor_property("unbound", True)
    look = lens.get_editor_property("settings")
    fade = mood["fade"]
    for name, value in {
        "auto_exposure_min_brightness": 0.5, "auto_exposure_max_brightness": 1.7, "auto_exposure_bias": mood["exposure"],
        "bloom_intensity": 0.3, "vignette_intensity": 0.3, "film_slope": 0.92, "film_toe": 0.58,
        "ambient_occlusion_intensity": 0.7, "ambient_occlusion_radius": 120.0, "color_saturation": unreal.Vector4(fade, fade, fade, 1.0),
    }.items():
        look.set_editor_property(f"override_{name}", True)
        look.set_editor_property(name, value)
    lens.set_editor_property("settings", look)


def build_navigation():
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    # RebuildNavigation does nothing in a new level, because that has no navigation mesh yet
    unreal.SystemLibrary.execute_console_command(world, "BUILDPATHS")
    starts = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.PlayerStart)
    reach = unreal.Vector(100, 100, 250)
    find = lambda actor: unreal.NavigationSystemV1.project_point_to_navigation(world, actor.get_actor_location(), None, None, reach)
    off = [start.get_actor_label() for start in starts if find(start) is None]
    if off:
        raise RuntimeError(f"No navigation at {', '.join(off)}")
    # Bots must be able to walk from the first start to every other one
    for start in starts[1:]:
        path = unreal.NavigationSystemV1.find_path_to_location_synchronously(world, find(starts[0]), find(start))
        if path is None or path.is_partial():
            unreal.log_warning(f"Strikepoint: no way for bots from {starts[0].get_actor_label()} to {start.get_actor_label()}")
    unreal.log(f"Strikepoint: navigation reaches all {len(starts)} spawns.")


def main():
    palette = sp_city_materials.make_all(import_file)
    unreal.get_default_object(unreal.NavigationSystemV1).set_editor_property("wait_for_async_loading_before_building_navigation_automatically", False)
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    for code, city in CITIES.items():
        name = city["name"]
        meshes = import_meshes(code, f"{ROOT}/Maps/{name}/Meshes", palette)
        level = f"{ROOT}/Maps/{name}/L_{name}"
        if assets.does_asset_exist(level):
            levels.load_level(level)
        else:
            levels.new_level(level)
        layout = place(code, meshes, palette)
        light(city)
        levels.save_current_level()
        levels.load_level(level)        # a new navigation volume only counts once the level has been loaded with it
        build_navigation()
        levels.save_current_level()
        data = unreal.load_asset(f"{ROOT}/Data/Maps/DA_{name}")
        for key, value in {"world": unreal.load_asset(level), "description": city["text"], "has_water_hazard": bool(layout["water"]),
                           "ambient_loop": unreal.load_asset(f"{ROOT}/Audio/{city['sound']}"), "footstep_sound": unreal.load_asset(f"{ROOT}/Audio/S_Footstep_Stone")}.items():
            data.set_editor_property(key, value)
        assets.save_loaded_asset(data)
    unreal.log("Strikepoint: CITIES FINISHED")


main()
