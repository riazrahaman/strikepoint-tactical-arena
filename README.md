# Strikepoint: Tactical Arena

Third-person arena shooter for Windows, made with Unreal Engine 5.9. Free-for-all against bots on three maps: an abandoned city, a modern downtown and a cargo ship at sea, where falling overboard means a respawn.

**Play it in the browser:** https://riazrahaman.github.io/strikepoint-tactical-arena/play/ (phone, tablet or computer, nothing to install)

**Status:** in development. The Windows version has no download yet. It will appear under Releases.

## Build it

You need Unreal Engine 5.9, Visual Studio 2026 with the C++ game workload, and Git LFS.

1. Clone this repository.
2. Right-click `Strikepoint.uproject` and choose to generate project files, then build `StrikepointEditor` (Win64, Development).
3. Copy the Mannequin folder (and `Variant_Shooter/Anims`) from Unreal's First Person template into `Content`. The operators use its skeleton and animations. Epic's sample content is not included here.
4. Make the meshes that are not in the repository from their Blender files: run `blender -b <file> --python SourceArt/Scripts/sp_export.py` for `SourceArt/Operators/Operators.blend`, `SourceArt/M01/M01_AbandonedCity.blend` and `SourceArt/M02/M02_NormalCity.blend`.
5. Run `SourceArt/Scripts/sp_build_project.py`, then `sp_import_art.py`, then `sp_build_cities.py`, as described at the top of the first file. They import the art and sounds and build the three levels.
6. Open the project and press Play.

## Layout

- `Source/Strikepoint`: game rules, weapons, bots, water hazard and HUD in C++
- `SourceArt`: Blender files, exported meshes and the scripts that build the Unreal content
- `Config`: project settings
- `play`: the browser version (three.js). `npm install && npm run build` makes `game.js`. `SourceArt/Scripts/sp_web_export.py` makes its models from the same Blender files, and `npm run maps` prepares the bots' paths and the light. Friends join by typing the four-letter code of the host, up to four players and no bots: the host's browser runs the match and the others connect to it directly (WebRTC). PeerJS's free public server introduces them, so there is no game server to run

## Controls

WASD to move, mouse to look, left button to fire, right button to aim, R to reload, 1 and 2 or Q to switch weapon, Shift to sprint, Ctrl or C to crouch, Space to jump, Tab for the scoreboard.

## Credits

The operators' bodies, faces, uniforms and hair are based on [MakeHuman](http://www.makehumancommunity.org/) assets, released as CC0.
