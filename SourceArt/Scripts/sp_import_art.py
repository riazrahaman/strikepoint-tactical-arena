"""Strikepoint: imports weapons, sounds, materials and menu pictures, and links them to the data assets.

Run after sp_build_project.py, in the same way. Safe to run again.
"""
import glob
import os

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(HERE, "..")
ROOT = "/Game/Strikepoint"
MASTERS = f"{ROOT}/Materials/Masters"
assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
nodes = unreal.MaterialEditingLibrary

# name: colour, roughness, metallic, glow
MATERIALS = {
    "MI_GunMetal": ((0.035, 0.037, 0.040), 0.38, 0.9, 0),
    "MI_GunPolymer": ((0.022, 0.023, 0.025), 0.62, 0.0, 0),
    "MI_GunRubber": ((0.012, 0.012, 0.013), 0.85, 0.0, 0),
    "MI_GunReticle": ((1.0, 0.012, 0.006), 1.0, 0.0, 1.6),
    "MI_GunShell": ((0.45, 0.02, 0.015), 0.5, 0.0, 0),
    "MI_GunBrass": ((0.60, 0.38, 0.12), 0.3, 1.0, 0),
    "MI_Glove": ((0.20, 0.13, 0.07), 0.85, 0.0, 0),
    "MI_Sleeve": ((0.10, 0.105, 0.06), 0.9, 0.0, 0),
    "M_M03_BoxA": ((0.33, 0.055, 0.04), 0.6, 0.0, 0),
    "M_M03_BoxB": ((0.04, 0.115, 0.27), 0.6, 0.0, 0),
    "M_M03_BoxC": ((0.055, 0.21, 0.185), 0.6, 0.0, 0),
    "M_M03_BoxD": ((0.45, 0.20, 0.045), 0.6, 0.0, 0),
    "M_M03_Crate": ((0.33, 0.22, 0.11), 0.8, 0.0, 0),
    "M_M03_Deck": ((0.16, 0.175, 0.17), 0.7, 0.0, 0),
    "M_M03_Funnel": ((0.03, 0.10, 0.25), 0.5, 0.0, 0),
    "M_M03_Grey": ((0.35, 0.36, 0.37), 0.55, 0.0, 0),
    "M_M03_Hull": ((0.03, 0.07, 0.15), 0.5, 0.0, 0),
    "M_M03_HullRed": ((0.25, 0.04, 0.03), 0.6, 0.0, 0),
    "M_M03_PadGreen": ((0.08, 0.22, 0.13), 0.7, 0.0, 0),
    "M_M03_White": ((0.68, 0.68, 0.65), 0.5, 0.0, 0),
    "M_M03_Yellow": ((0.62, 0.36, 0.04), 0.5, 0.0, 0),
}


def import_file(path, folder, options=None):
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", os.path.abspath(path))
    task.set_editor_property("destination_path", folder)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
    if options:
        task.set_editor_property("options", options)
    tools.import_asset_tasks([task])
    name = os.path.splitext(os.path.basename(path))[0]
    asset = unreal.load_asset(f"{folder}/{name}")
    if asset is None:
        raise RuntimeError(f"{path} did not import as {folder}/{name}")
    return asset


def node(material, kind, x, y, **values):
    result = nodes.create_material_expression(material, kind, x, y)
    for key, value in values.items():
        result.set_editor_property(key, value)
    return result


def make_material(name, color, roughness, metallic, glow):
    path = f"{MASTERS}/{name}"
    if assets.does_asset_exist(path):
        return unreal.load_asset(path)
    material = tools.create_asset(name, MASTERS, unreal.Material, unreal.MaterialFactoryNew())
    material.set_editor_property("used_with_skeletal_mesh", True)
    tint = node(material, unreal.MaterialExpressionConstant3Vector, -400, 0, constant=unreal.LinearColor(*color))
    nodes.connect_material_property(tint, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = node(material, unreal.MaterialExpressionConstant, -400, 200, r=roughness)
    nodes.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    metal = node(material, unreal.MaterialExpressionConstant, -400, 300, r=metallic)
    nodes.connect_material_property(metal, "", unreal.MaterialProperty.MP_METALLIC)
    if glow:
        power = node(material, unreal.MaterialExpressionMultiply, -200, 100, const_b=float(glow))
        nodes.connect_material_expressions(tint, "", power, "A")
        nodes.connect_material_property(power, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    nodes.recompile_material(material)
    assets.save_asset(path)
    return material


def make_glass():
    path = f"{MASTERS}/MI_GunGlass"
    if assets.does_asset_exist(path):
        return unreal.load_asset(path)
    material = tools.create_asset("MI_GunGlass", MASTERS, unreal.Material, unreal.MaterialFactoryNew())
    material.set_editor_property("used_with_skeletal_mesh", True)
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    tint = node(material, unreal.MaterialExpressionConstant3Vector, -400, 0, constant=unreal.LinearColor(0.02, 0.06, 0.07))
    nodes.connect_material_property(tint, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    clear = node(material, unreal.MaterialExpressionConstant, -400, 200, r=0.10)
    nodes.connect_material_property(clear, "", unreal.MaterialProperty.MP_OPACITY)
    nodes.recompile_material(material)
    assets.save_asset(path)
    return material


def paint_skeletal(mesh, palette):
    slots = mesh.get_editor_property("materials")
    painted = []
    for slot in slots:
        name = str(slot.get_editor_property("material_slot_name"))
        if name not in palette:
            unreal.log_warning(f"Strikepoint: {mesh.get_name()} has the unknown material slot {name}")
        else:
            slot.set_editor_property("material_interface", palette[name])
        painted.append(slot)
    mesh.set_editor_property("materials", painted)
    assets.save_loaded_asset(mesh)


def paint_static(mesh, palette):
    for index, slot in enumerate(mesh.get_editor_property("static_materials")):
        name = str(slot.get_editor_property("material_slot_name"))
        if name in palette:
            mesh.set_material(index, palette[name])
        else:
            unreal.log_warning(f"Strikepoint: {mesh.get_name()} has the unknown material slot {name}")
    assets.save_loaded_asset(mesh)


def import_weapon(name, folder, palette):
    options = unreal.FbxImportUI()
    options.set_editor_property("import_mesh", True)
    options.set_editor_property("import_as_skeletal", True)
    options.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
    options.set_editor_property("import_materials", False)
    options.set_editor_property("import_textures", False)
    options.set_editor_property("import_animations", False)
    options.set_editor_property("create_physics_asset", False)
    mesh = import_file(os.path.join(ART, "Weapons", "Export", f"{name}.fbx"), folder, options)
    lods = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    for level in (1, 2, 3):
        path = os.path.abspath(os.path.join(ART, "Weapons", "Export", f"{name}_LOD{level}.fbx"))
        if lods.import_lod(mesh, level, path) < 0:
            unreal.log_warning(f"Strikepoint: {name} did not get LOD{level}")
    paint_skeletal(mesh, palette)
    return mesh


def import_arms(name, folder, palette):
    options = unreal.FbxImportUI()
    options.set_editor_property("import_mesh", True)
    options.set_editor_property("import_as_skeletal", False)
    options.set_editor_property("import_materials", False)
    options.set_editor_property("import_textures", False)
    options.static_mesh_import_data.set_editor_property("combine_meshes", True)
    options.static_mesh_import_data.set_editor_property("auto_generate_collision", False)
    mesh = import_file(os.path.join(ART, "Weapons", "Export", f"{name}.fbx"), folder, options)
    paint_static(mesh, palette)
    return mesh


def link(path, **values):
    asset = unreal.load_asset(path)
    for key, value in values.items():
        asset.set_editor_property(key, value)
    assets.save_loaded_asset(asset)


def make_map(name, title, short, order):
    """A map that the menu lists as still being built."""
    path = f"{ROOT}/Data/Maps/{name}"
    if not assets.does_asset_exist(path):
        factory = unreal.DataAssetFactory()
        factory.set_editor_property("data_asset_class", unreal.SPMapData)
        tools.create_asset(name, f"{ROOT}/Data/Maps", unreal.SPMapData, factory)
    link(path, display_name=title, short_name=short, sort_order=order)


def main():
    palette = {name: make_material(name, *values) for name, values in MATERIALS.items()}
    palette["MI_GunGlass"] = make_glass()

    for path in assets.list_assets(f"{ROOT}/Maps/M03_CargoShip/Meshes", recursive=False):
        mesh = unreal.load_asset(path)
        if isinstance(mesh, unreal.StaticMesh):
            paint_static(mesh, palette)

    carbine = import_weapon("SK_W01_M4A1", f"{ROOT}/Weapons/W01_M4A1", palette)
    shotgun = import_weapon("SK_W06_Shotgun", f"{ROOT}/Weapons/W06_Shotgun", palette)

    carbine_arms = import_arms("SM_W01_Arms", f"{ROOT}/Weapons/W01_M4A1", palette)
    shotgun_arms = import_arms("SM_W06_Arms", f"{ROOT}/Weapons/W06_Shotgun", palette)

    sounds = {}
    for path in sorted(glob.glob(os.path.join(ART, "Audio", "*.wav"))):
        sound = import_file(path, f"{ROOT}/Audio")
        if "Loop" in sound.get_name():
            sound.set_editor_property("looping", True)
            assets.save_loaded_asset(sound)
        sounds[sound.get_name()] = sound

    picture = import_file(os.path.join(ART, "UI", "T_Map_CargoShip.png"), f"{ROOT}/UI/Menu")
    picture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
    picture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
    assets.save_loaded_asset(picture)

    link(f"{ROOT}/Data/Weapons/DA_W01_M4A1", mesh=carbine, first_person_arms=carbine_arms, fire_sound=sounds["S_Fire_M4A1"], empty_sound=sounds["S_Empty"])
    link(f"{ROOT}/Data/Weapons/DA_W06_Shotgun", mesh=shotgun, first_person_arms=shotgun_arms, fire_sound=sounds["S_Fire_Shotgun"], empty_sound=sounds["S_Empty"])
    link(f"{ROOT}/Data/Maps/DA_M03_CargoShip", thumbnail=picture, ambient_loop=sounds["S_Sea_Loop"],
         short_name="Cargo Ship", description="Tight container lanes, open rails, water all around")
    make_map("DA_M01_AbandonedCity", "Abandoned City", "Abandoned City", 2)
    make_map("DA_M02_NormalCity", "Normal City", "Normal City", 3)
    unreal.log("Strikepoint: ART FINISHED")


main()
