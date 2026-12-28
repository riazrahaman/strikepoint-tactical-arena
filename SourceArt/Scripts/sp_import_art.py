"""Strikepoint: imports weapons, operators, sounds, materials and menu pictures, and links them to the data assets.

Run after sp_build_project.py, in the same way. Safe to run again.
"""
import glob
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import sp_gun_materials  # noqa: E402
import sp_operator_materials  # noqa: E402
import sp_ship_materials  # noqa: E402
from sp_operator_list import OPERATORS, ROLES, SKINS, SWATCHES  # noqa: E402

ART = os.path.join(HERE, "..")
ROOT = "/Game/Strikepoint"
MASTERS = f"{ROOT}/Materials/Masters"
assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
nodes = unreal.MaterialEditingLibrary

GUNS = ("W01_M4A1", "W02_DMR762", "W03_MP9C", "W04_LMG249", "W05_Sniper338", "W06_Shotgun")

# Plain ones. The rest are in sp_gun_materials.py and sp_ship_materials.py. name: colour, roughness, metallic, glow
MATERIALS = {
    "MI_GunReticle": ((1.0, 0.012, 0.006), 1.0, 0.0, 1.6),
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


def import_skeletal(name, art_folder, folder, skeleton=None):
    """The mesh with its three lower levels of detail."""
    options = unreal.FbxImportUI()
    options.set_editor_property("import_mesh", True)
    options.set_editor_property("import_as_skeletal", True)
    options.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
    options.set_editor_property("import_materials", False)
    options.set_editor_property("import_textures", False)
    options.set_editor_property("import_animations", False)
    options.set_editor_property("create_physics_asset", False)
    options.skeletal_mesh_import_data.set_editor_property("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)
    if skeleton:
        options.set_editor_property("skeleton", skeleton)
    mesh = import_file(os.path.join(ART, art_folder, "Export", f"{name}.fbx"), folder, options)
    lods = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    for level in (1, 2, 3):
        path = os.path.abspath(os.path.join(ART, art_folder, "Export", f"{name}_LOD{level}.fbx"))
        if lods.import_lod(mesh, level, path) < 0:
            unreal.log_warning(f"Strikepoint: {name} did not get LOD{level}")
    return mesh


def import_weapon(name, folder, palette):
    mesh = import_skeletal(name, "Weapons", folder)
    paint_skeletal(mesh, palette)
    return mesh


def swatch(name):
    return unreal.LinearColor(*[(c / 255) ** 2.2 for c in SWATCHES[name]], 1.0)


def import_operators(pictures):
    """Bodies on the mannequin's skeleton, so its animations and its physics body fit."""
    manny = unreal.load_asset("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple")
    skeleton = manny.get_editor_property("skeleton")
    wardrobe = sp_operator_materials.Wardrobe(import_file)
    for order, name in enumerate(OPERATORS, start=1):
        mesh = import_skeletal(f"SK_{name}", "Operators", f"{ROOT}/Characters/{name}", skeleton)
        slots = [str(slot.get_editor_property("material_slot_name")) for slot in mesh.get_editor_property("materials")]
        paint_skeletal(mesh, {slot: wardrobe.get(name, 0, slot.removeprefix("MI_Op_")) for slot in slots})
        mesh.set_editor_property("physics_asset", manny.get_editor_property("physics_asset"))
        assets.save_loaded_asset(mesh)

        skins = []
        for index, (title, shirt, _, gear, _) in enumerate(SKINS[name]):
            skin = unreal.SPOperatorSkin()
            skin.set_editor_property("name", title)
            skin.set_editor_property("cloth_color", swatch(shirt))
            skin.set_editor_property("gear_color", swatch(gear))
            skin.set_editor_property("picture", pictures[f"T_Hero_{name}_{index}"])
            skin.set_editor_property("materials", {slot: wardrobe.get(name, index, slot.removeprefix("MI_Op_")) for slot in slots
                                                   if slot.removeprefix("MI_Op_") in sp_operator_materials.WORN})
            skins.append(skin)
        title, role, primary, secondary = ROLES[name]
        make_data(f"DA_{name}", "Data/Operators", unreal.SPOperatorData)
        weapon = unreal.PrimaryAssetType("SPWeapon")
        link(f"{ROOT}/Data/Operators/DA_{name}", display_name=title, role_name=role, sort_order=order, body_mesh=mesh, skins=skins,
             default_primary=unreal.PrimaryAssetId(weapon, f"DA_{primary}"), default_secondary=unreal.PrimaryAssetId(weapon, f"DA_{secondary}"))


def link(path, **values):
    asset = unreal.load_asset(path)
    for key, value in values.items():
        asset.set_editor_property(key, value)
    assets.save_loaded_asset(asset)


def make_data(name, folder, kind):
    if not assets.does_asset_exist(f"{ROOT}/{folder}/{name}"):
        factory = unreal.DataAssetFactory()
        factory.set_editor_property("data_asset_class", kind)
        tools.create_asset(name, f"{ROOT}/{folder}", kind, factory)


def make_map(name, title, short, order, picture):
    """A map that the menu lists as still being built."""
    make_data(name, "Data/Maps", unreal.SPMapData)
    link(f"{ROOT}/Data/Maps/{name}", display_name=title, short_name=short, sort_order=order, thumbnail=picture)


def main():
    palette = {name: make_material(name, *values) for name, values in MATERIALS.items()}
    palette["MI_GunGlass"] = make_glass()

    palette |= sp_ship_materials.make_all(import_file)

    for path in assets.list_assets(f"{ROOT}/Maps/M03_CargoShip/Meshes", recursive=False):
        mesh = unreal.load_asset(path)
        if isinstance(mesh, unreal.StaticMesh):
            paint_static(mesh, palette)

    palette |= sp_gun_materials.make_all(import_file)
    guns = {name: import_weapon(f"SK_{name}", f"{ROOT}/Weapons/{name}", palette) for name in GUNS}

    sounds = {}
    for path in sorted(glob.glob(os.path.join(ART, "Audio", "*.wav"))):
        sound = import_file(path, f"{ROOT}/Audio")
        if "Loop" in sound.get_name():
            sound.set_editor_property("looping", True)
            assets.save_loaded_asset(sound)
        sounds[sound.get_name()] = sound

    pictures = {}
    for path in sorted(glob.glob(os.path.join(ART, "UI", "T_*.png"))):
        picture = import_file(path, f"{ROOT}/UI/Menu")
        picture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
        # The heroes are large and there are many, so they get compressed. Buttons and text stay exact.
        exact = "_Hero_" not in picture.get_name()
        picture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON if exact else unreal.TextureCompressionSettings.TC_BC7)
        picture.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        assets.save_loaded_asset(picture)
        pictures[picture.get_name()] = picture

    for name, gun in guns.items():
        link(f"{ROOT}/Data/Weapons/DA_{name}", mesh=gun, fire_sound=sounds[f"S_Fire_{name[4:]}"], empty_sound=sounds["S_Empty"])
    link(f"{ROOT}/Data/Maps/DA_M03_CargoShip", thumbnail=pictures["T_Map_CargoShip"], ambient_loop=sounds["S_Sea_Loop"],
         short_name="Cargo Ship", description="Tight container lanes, open rails, water all around")
    make_map("DA_M01_AbandonedCity", "Abandoned City", "Abandoned City", 2, pictures["T_Map_AbandonedCity"])
    make_map("DA_M02_NormalCity", "Normal City", "Normal City", 3, pictures["T_Map_NormalCity"])
    import_operators(pictures)
    unreal.log("Strikepoint: ART FINISHED")


main()
