"""Creates the Strikepoint folders and the MVP data assets.

Run inside the Unreal Editor after the C++ classes compile. Needs the
"Python Editor Script Plugin". Safe to run again: existing assets are left alone.
"""
import unreal

ROOT = "/Game/Strikepoint"

FOLDERS = [
    "Core", "Input",
    "Data/Operators", "Data/Weapons", "Data/Maps", "Data/Rules",
    "Characters/Shared/Rig", "Characters/Shared/Anims", "Characters/OP01_Assault",
    "Weapons/Shared", "Weapons/W01_M4A1", "Weapons/W02_DMR762", "Weapons/W03_MP9C",
    "Weapons/W04_LMG249", "Weapons/W05_Sniper338", "Weapons/W06_Shotgun",
    "Maps/M03_CargoShip/Meshes", "Maps/M03_CargoShip/Materials", "Maps/Lobby",
    "AI", "Hazards",
    "FX/Weapons", "FX/Impacts", "FX/Water",
    "Audio/Weapons", "Audio/Impacts", "Audio/Movement", "Audio/Ambient",
    "Audio/UI", "Audio/Music", "Audio/Mix",
    "UI/Menu", "UI/HUD", "UI/Shared",
    "Materials/Masters", "Materials/Functions",
]


def set_all(target, values):
    for key, value in values.items():
        target.set_editor_property(key, value)


def create(name, folder, asset_class, values, structs=None):
    path = f"{ROOT}/{folder}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        unreal.log(f"Strikepoint: kept existing {path}")
        return

    factory = unreal.DataAssetFactory()
    factory.set_editor_property("data_asset_class", asset_class)
    asset = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name, f"{ROOT}/{folder}", asset_class, factory)
    if asset is None:
        raise RuntimeError(f"Could not create {path}")

    set_all(asset, values)
    for key, fields in (structs or {}).items():
        struct = asset.get_editor_property(key)
        set_all(struct, fields)
        asset.set_editor_property(key, struct)

    unreal.EditorAssetLibrary.save_asset(path)
    unreal.log(f"Strikepoint: created {path}")


for folder in FOLDERS:
    unreal.EditorAssetLibrary.make_directory(f"{ROOT}/{folder}")

create("DA_W01_M4A1", "Data/Weapons", unreal.SPWeaponData, {
    "display_name": "M4A1 Tactical Carbine",
    "sort_order": 1,
    "slot": unreal.SPWeaponSlot.PRIMARY,
    "fire_mode": unreal.SPFireMode.FULL_AUTO,
    "rounds_per_minute": 750.0,
    "reload_style": unreal.SPReloadStyle.MAGAZINE,
    "magazine_size": 30,
    "reserve_ammo": 120,
    "reload_time": 2.2,
    "noise_radius": 2500.0,
}, {
    "damage": {"base_damage": 28.0, "headshot_multiplier": 1.5, "pellets_per_shot": 1,
               "falloff_start": 3000.0, "falloff_end": 7000.0, "min_damage_scale": 0.7},
    "handling": {"hip_spread": 2.0, "aim_spread": 0.1, "recoil_pitch": 0.45, "recoil_yaw": 0.2,
                 "aim_fov": 65.0, "aim_time": 0.22},
})

create("DA_W02_DMR762", "Data/Weapons", unreal.SPWeaponData, {
    "display_name": "DMR-762 Recon Rifle",
    "sort_order": 2,
    "slot": unreal.SPWeaponSlot.PRIMARY,
    "fire_mode": unreal.SPFireMode.SEMI_AUTO,
    "rounds_per_minute": 280.0,
    "reload_style": unreal.SPReloadStyle.MAGAZINE,
    "magazine_size": 20,
    "reserve_ammo": 80,
    "reload_time": 2.6,
    "noise_radius": 3000.0,
}, {
    "damage": {"base_damage": 52.0, "headshot_multiplier": 1.9, "pellets_per_shot": 1,
               "falloff_start": 5000.0, "falloff_end": 9000.0, "min_damage_scale": 0.8},
    "handling": {"hip_spread": 3.0, "aim_spread": 0.05, "recoil_pitch": 1.1, "recoil_yaw": 0.3,
                 "aim_fov": 42.0, "aim_time": 0.3},
})

create("DA_W03_MP9C", "Data/Weapons", unreal.SPWeaponData, {
    "display_name": "MP9-C Submachine Gun",
    "sort_order": 3,
    "slot": unreal.SPWeaponSlot.SECONDARY,
    "fire_mode": unreal.SPFireMode.FULL_AUTO,
    "rounds_per_minute": 950.0,
    "reload_style": unreal.SPReloadStyle.MAGAZINE,
    "magazine_size": 30,
    "reserve_ammo": 120,
    "reload_time": 1.8,
    "noise_radius": 1800.0,
}, {
    "damage": {"base_damage": 20.0, "headshot_multiplier": 1.4, "pellets_per_shot": 1,
               "falloff_start": 1500.0, "falloff_end": 4000.0, "min_damage_scale": 0.5},
    "handling": {"hip_spread": 1.6, "aim_spread": 0.35, "recoil_pitch": 0.32, "recoil_yaw": 0.28,
                 "aim_fov": 72.0, "aim_time": 0.16},
})

create("DA_W04_LMG249", "Data/Weapons", unreal.SPWeaponData, {
    "display_name": "LMG-249 Heavy Support",
    "sort_order": 4,
    "slot": unreal.SPWeaponSlot.PRIMARY,
    "fire_mode": unreal.SPFireMode.FULL_AUTO,
    "rounds_per_minute": 800.0,
    "reload_style": unreal.SPReloadStyle.BELT,
    "magazine_size": 100,
    "reserve_ammo": 200,
    "reload_time": 5.0,
    "noise_radius": 6000.0,
}, {
    "damage": {"base_damage": 27.0, "headshot_multiplier": 1.4, "pellets_per_shot": 1,
               "falloff_start": 3500.0, "falloff_end": 8000.0, "min_damage_scale": 0.7},
    "handling": {"hip_spread": 3.2, "aim_spread": 0.3, "recoil_pitch": 0.5, "recoil_yaw": 0.35,
                 "aim_fov": 62.0, "aim_time": 0.38},
})

create("DA_W05_Sniper338", "Data/Weapons", unreal.SPWeaponData, {
    "display_name": ".338 Bolt-Action Sniper Rifle",
    "sort_order": 5,
    "slot": unreal.SPWeaponSlot.PRIMARY,
    "fire_mode": unreal.SPFireMode.MANUAL_CYCLE,
    "rounds_per_minute": 42.0,
    "reload_style": unreal.SPReloadStyle.MAGAZINE,
    "magazine_size": 5,
    "reserve_ammo": 30,
    "reload_time": 3.2,
    "noise_radius": 8000.0,
}, {
    "damage": {"base_damage": 110.0, "headshot_multiplier": 2.0, "pellets_per_shot": 1,
               "falloff_start": 9000.0, "falloff_end": 15000.0, "min_damage_scale": 0.9},
    "handling": {"hip_spread": 5.0, "aim_spread": 0.0, "recoil_pitch": 2.8, "recoil_yaw": 0.5,
                 "aim_fov": 20.0, "aim_time": 0.42},
})

create("DA_W06_Shotgun", "Data/Weapons", unreal.SPWeaponData, {
    "display_name": "12GA Breacher Shotgun",
    "sort_order": 6,
    "slot": unreal.SPWeaponSlot.SECONDARY,
    "fire_mode": unreal.SPFireMode.SEMI_AUTO,
    "rounds_per_minute": 150.0,
    "reload_style": unreal.SPReloadStyle.SHELL_BY_SHELL,
    "magazine_size": 7,
    "reserve_ammo": 28,
    "reload_time": 0.55,
    "noise_radius": 6000.0,
}, {
    "damage": {"base_damage": 14.0, "headshot_multiplier": 1.25, "pellets_per_shot": 8,
               "falloff_start": 800.0, "falloff_end": 2200.0, "min_damage_scale": 0.25},
    "handling": {"hip_spread": 3.5, "aim_spread": 2.5, "recoil_pitch": 2.2, "recoil_yaw": 0.6,
                 "aim_fov": 75.0, "aim_time": 0.25},
})

create("DA_OP01_Assault", "Data/Operators", unreal.SPOperatorData, {
    "display_name": "Operator 01",
    "role_name": "Assault",
    "sort_order": 1,
    "default_primary": unreal.PrimaryAssetId(unreal.PrimaryAssetType("SPWeapon"), "DA_W01_M4A1"),
    "default_secondary": unreal.PrimaryAssetId(unreal.PrimaryAssetType("SPWeapon"), "DA_W06_Shotgun"),
})

create("DA_M03_CargoShip", "Data/Maps", unreal.SPMapData, {
    "display_name": "Cargo Ship (Sea Arena)",
    "sort_order": 1,
    "max_players": 8,
    "has_water_hazard": True,
})

create("DA_Rules_FFA", "Data/Rules", unreal.SPMatchRules, {
    "display_name": "Deathmatch: Free-For-All",
    "sort_order": 1,
})

unreal.log("Strikepoint: setup finished. Set World on DA_M03_CargoShip once the level exists.")
