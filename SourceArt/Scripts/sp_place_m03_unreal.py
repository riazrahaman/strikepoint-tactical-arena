"""Strikepoint: places the Cargo Ship level in the open Unreal level.

Run in the Unreal Editor (Python Editor Script Plugin on), after you have
  1. imported the SM_M03_*.fbx files into MESH_FOLDER
  2. opened the level L_M03_CargoShip
Running it again replaces only the actors it placed before (tag SP_M03).
"""
import json
import os

import unreal

MESH_FOLDER = "/Game/Strikepoint/Maps/M03_CargoShip/Meshes"
LEVEL_NAME = "L_M03_CargoShip"
LAYOUT_FILE = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()),
                           "SourceArt", "M03", "Export", "M03_layout.json")
TAG = "SP_M03"


def main():
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if world.get_name() != LEVEL_NAME:
        raise RuntimeError(f"Open {LEVEL_NAME} first. The open level is {world.get_name()}.")
    with open(LAYOUT_FILE, encoding="utf-8") as handle:
        layout = json.load(handle)

    names = sorted({item["mesh"] for item in layout["actors"]})
    meshes = {name: unreal.load_asset(f"{MESH_FOLDER}/{name}") for name in names}
    missing = [name for name, mesh in meshes.items() if mesh is None]
    if missing:
        raise RuntimeError(f"Import these into {MESH_FOLDER} first: {', '.join(missing)}")

    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for actor in actors.get_all_level_actors():
        if actor.actor_has_tag(TAG):
            actors.destroy_actor(actor)

    def finish(actor, label, folder):
        actor.set_actor_label(label)
        actor.set_folder_path(folder)
        actor.set_editor_property("tags", [TAG])

    for item in layout["actors"]:
        actor = actors.spawn_actor_from_object(
            meshes[item["mesh"]], unreal.Vector(*item["location"]), unreal.Rotator(yaw=item["yaw"]))
        finish(actor, item["label"], "Ship")

    for index, item in enumerate(layout["spawns"]):
        actor = actors.spawn_actor_from_class(
            unreal.PlayerStart, unreal.Vector(*item["location"]), unreal.Rotator(yaw=item["yaw"]))
        finish(actor, f"Spawn_{index + 1:02d}", "Spawns")

    for name, height in (("Sea", layout["sea_level"]), ("Sky", 0)):
        actor = actors.spawn_actor_from_object(unreal.load_asset(f"{MESH_FOLDER}/SM_M03_{name}"), unreal.Vector(0, 0, height))
        part = actor.static_mesh_component
        part.set_collision_profile_name("NoCollision")
        part.set_editor_property("cast_shadow", False)
        part.set_editor_property("can_ever_affect_navigation", False)
        finish(actor, f"{name}_Mesh", "Sea")

    water = layout["water_trigger"]
    hazard = actors.spawn_actor_from_class(unreal.SPWaterHazard, unreal.Vector(*water["center"]))
    hazard.set_editor_property("size", unreal.Vector(*water["size"]))
    finish(hazard, "Sea_WaterHazard", "Sea")

    # Volumes placed from code start as a 2 m cube, so scale = size / 200.
    nav = layout["nav_bounds"]
    bounds = actors.spawn_actor_from_class(unreal.NavMeshBoundsVolume, unreal.Vector(*nav["center"]))
    bounds.set_actor_scale3d(unreal.Vector(*[side / 200 for side in nav["size"]]))
    finish(bounds, "NavBounds", "Ship")
    _, extent = bounds.get_actor_bounds(False)
    if extent.x < nav["size"][0] * 0.4:
        unreal.log_warning("Strikepoint: the navigation volume is empty. Delete it and add one by hand: "
                           f"centre {nav['center']}, size {nav['size']} cm.")
    unreal.log(f"Strikepoint: placed {len(layout['actors'])} pieces and {len(layout['spawns'])} spawns.")


if __name__ == "__main__":
    main()
