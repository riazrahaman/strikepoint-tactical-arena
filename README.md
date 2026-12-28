# Strikepoint: Tactical Arena

Third-person arena shooter for Windows, made with Unreal Engine 5.9. Free-for-all against bots on a cargo ship at sea. Falling overboard means a respawn.

**Status:** in development. There is no download yet. It will appear under Releases.

## Build it

You need Unreal Engine 5.9, Visual Studio 2026 with the C++ game workload, and Git LFS.

1. Clone this repository.
2. Right-click `Strikepoint.uproject` and choose to generate project files, then build `StrikepointEditor` (Win64, Development).
3. Make the operators' meshes from their Blender file: `blender -b SourceArt/Operators/Operators.blend --python SourceArt/Scripts/sp_export.py`.
4. Run `SourceArt/Scripts/sp_build_project.py`, then `sp_import_art.py`, as described at the top of the first file. They import the ship, weapons, operators and sounds and build the level.
4. For visible characters, copy the Mannequin folder (and `Variant_Shooter/Anims`) from Unreal's First Person template into `Content`. Epic's sample content is not included here.
5. Open the project and press Play.

## Layout

- `Source/Strikepoint`: game rules, weapons, bots, water hazard and HUD in C++
- `SourceArt`: Blender files, exported meshes and the scripts that build the Unreal content
- `Config`: project settings

## Controls

WASD to move, mouse to look, left button to fire, right button to aim, R to reload, 1 and 2 or Q to switch weapon, Shift to sprint, Ctrl or C to crouch, Space to jump, Tab for the scoreboard.

## Credits

The operators' bodies, faces, uniforms and hair are based on [MakeHuman](http://www.makehumancommunity.org/) assets, released as CC0.
