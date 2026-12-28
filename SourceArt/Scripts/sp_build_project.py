"""Strikepoint: builds every asset and level the game needs from the files in SourceArt.

Run once after the C++ compiles, with the editor closed:
  UnrealEditor.exe "<path>/Strikepoint.uproject" -ExecutePythonScript="<path>/SourceArt/Scripts/sp_build_project.py"
The editor closes by itself when done. The pythonscript commandlet cannot place actors. Use forward slashes in <path>.
Safe to run again. Data assets are kept, meshes are imported again, the level is placed again.
"""
import glob
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import sp_place_m03_unreal as place  # noqa: E402

ROOT = "/Game/Strikepoint"
LEVEL = f"{ROOT}/Maps/M03_CargoShip/L_M03_CargoShip"
MASTERS = f"{ROOT}/Materials/Masters"
assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
nodes = unreal.MaterialEditingLibrary


def import_meshes():
    tasks = []
    for path in sorted(glob.glob(os.path.join(HERE, "..", "M03", "Export", "*.fbx"))):
        options = unreal.FbxImportUI()
        options.set_editor_property("import_mesh", True)
        options.set_editor_property("import_as_skeletal", False)
        options.set_editor_property("import_materials", False)
        options.set_editor_property("import_textures", False)
        options.static_mesh_import_data.set_editor_property("combine_meshes", True)
        options.static_mesh_import_data.set_editor_property(
            "normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)     # smooth pipes, sharp edges
        # The UCX_ boxes in the FBX are the collision. Off would skip those too, and
        # Unreal generates its own only for a file without any.
        options.static_mesh_import_data.set_editor_property("auto_generate_collision", True)
        task = unreal.AssetImportTask()
        task.set_editor_property("filename", os.path.abspath(path))
        task.set_editor_property("destination_path", place.MESH_FOLDER)
        task.set_editor_property("options", options)
        task.set_editor_property("automated", True)
        task.set_editor_property("replace_existing", True)
        task.set_editor_property("save", True)
        tasks.append(task)
    tools.import_asset_tasks(tasks)
    collision = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    for task in tasks:
        name = os.path.splitext(os.path.basename(task.get_editor_property("filename")))[0]
        mesh = unreal.load_asset(f"{place.MESH_FOLDER}/{name}")
        if mesh is None or collision.get_convex_collision_count(mesh) + collision.get_simple_collision_count(mesh) <= 0:
            raise RuntimeError(f"{name} was not imported with its collision")
        if any(part in name for part in ("Container", "Crate", "Winch", "Rail", "Crane", "Bridge", "Stairs")):
            levels = unreal.StaticMeshReductionOptions()
            levels.set_editor_property("auto_compute_lod_screen_size", False)
            levels.set_editor_property("reduction_settings", [
                unreal.StaticMeshReductionSettings(percent_triangles=share, screen_size=size)
                for share, size in ((1.0, 1.0), (0.4, 0.22), (0.12, 0.07))])
            collision.set_lods(mesh, levels)
            assets.save_loaded_asset(mesh)
    unreal.log(f"Strikepoint: imported {len(tasks)} ship pieces.")


def make_material(name, color, roughness, metallic=0.0, glow=0.0):
    path = f"{MASTERS}/{name}"
    if assets.does_asset_exist(path):
        return unreal.load_asset(path)
    material = tools.create_asset(name, MASTERS, unreal.Material, unreal.MaterialFactoryNew())
    tint = nodes.create_material_expression(material, unreal.MaterialExpressionConstant3Vector, -400, 0)
    tint.set_editor_property("constant", unreal.LinearColor(*color))
    if glow:
        material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        power = nodes.create_material_expression(material, unreal.MaterialExpressionMultiply, -200, 0)
        power.set_editor_property("const_b", glow)
        nodes.connect_material_expressions(tint, "", power, "A")
        nodes.connect_material_property(power, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    else:
        nodes.connect_material_property(tint, "", unreal.MaterialProperty.MP_BASE_COLOR)
        for value, target, y in ((roughness, unreal.MaterialProperty.MP_ROUGHNESS, 200),
                                 (metallic, unreal.MaterialProperty.MP_METALLIC, 300)):
            constant = nodes.create_material_expression(material, unreal.MaterialExpressionConstant, -400, y)
            constant.set_editor_property("r", value)
            nodes.connect_material_property(constant, "", target)
    nodes.recompile_material(material)
    assets.save_asset(path)
    return material


def open_level():
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if assets.does_asset_exist(LEVEL):
        levels.load_level(LEVEL)
    else:
        levels.new_level(LEVEL)
    return levels


def light_level():
    """Late afternoon at sea with broken cloud. Cheap enough for an integrated GPU."""
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    def spawn(actor_class, label, rotation=None):
        actor = actors.spawn_actor_from_class(actor_class, unreal.Vector(0, 0, 3000), rotation or unreal.Rotator())
        actor.set_actor_label(label)
        actor.set_folder_path("Light")
        actor.set_editor_property("tags", [place.TAG])       # so the next run replaces it
        return actor

    sun = spawn(unreal.DirectionalLight, "Sun", unreal.Rotator(pitch=-27, yaw=62)).light_component
    sun.set_mobility(unreal.ComponentMobility.MOVABLE)
    sun.set_editor_property("intensity", 8.0)
    sun.set_editor_property("light_source_angle", 0.8)
    sun.set_editor_property("atmosphere_sun_light", True)
    spawn(unreal.SkyAtmosphere, "Sky")
    haze = spawn(unreal.ExponentialHeightFog, "SeaHaze").component
    haze.set_editor_property("fog_density", 0.008)
    haze.set_editor_property("fog_height_falloff", 0.05)
    haze.set_editor_property("fog_cutoff_distance", 900000.0)    # the sky ball has its own haze
    sky = spawn(unreal.SkyLight, "SkyLight").light_component
    sky.set_mobility(unreal.ComponentMobility.MOVABLE)
    sky.set_editor_property("real_time_capture", True)

    lens = spawn(unreal.PostProcessVolume, "Lens")
    lens.set_editor_property("unbound", True)
    look = lens.get_editor_property("settings")
    for name, value in {
        "auto_exposure_min_brightness": 0.6, "auto_exposure_max_brightness": 1.6, "auto_exposure_bias": 0.2,
        "bloom_intensity": 0.35, "vignette_intensity": 0.3, "film_slope": 0.92, "film_toe": 0.58,
        "ambient_occlusion_intensity": 0.7, "ambient_occlusion_radius": 120.0,
        "color_saturation": unreal.Vector4(0.94, 0.94, 0.94, 1.0),
    }.items():
        look.set_editor_property(f"override_{name}", True)
        look.set_editor_property(name, value)
    lens.set_editor_property("settings", look)


def build_navigation():
    """Bots walk on navigation data saved in the level. The game does not build it."""
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    unreal.SystemLibrary.execute_console_command(world, "RebuildNavigation")
    starts = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.PlayerStart)
    off = [start.get_actor_label() for start in starts if unreal.NavigationSystemV1.project_point_to_navigation(
        world, start.get_actor_location(), None, None, unreal.Vector(100, 100, 250)) is None]
    if off:
        raise RuntimeError(f"No navigation at {', '.join(off)}")
    unreal.log(f"Strikepoint: navigation reaches all {len(starts)} spawns.")


def main():
    exec(compile(open(os.path.join(HERE, "sp_setup_project.py"), encoding="utf-8").read(),
                 "sp_setup_project.py", "exec"), {"__name__": "sp_setup_project"})
    import_meshes()
    make_material("M_Tracer", (1.0, 0.62, 0.25), 1.0, glow=12.0)

    # For this run only: otherwise a freshly opened level refuses to build navigation for a while.
    unreal.get_default_object(unreal.NavigationSystemV1).set_editor_property(
        "wait_for_async_loading_before_building_navigation_automatically", False)
    levels = open_level()
    place.main()                    # also clears what an earlier run placed, lights included
    light_level()
    build_navigation()
    levels.save_current_level()

    data = unreal.load_asset(f"{ROOT}/Data/Maps/DA_M03_CargoShip")
    data.set_editor_property("world", unreal.load_asset(LEVEL))
    assets.save_loaded_asset(data)
    unreal.log("Strikepoint: BUILD FINISHED")


main()
