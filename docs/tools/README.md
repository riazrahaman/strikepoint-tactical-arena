# Game website

GitHub Pages serves the `docs` folder as it is. There is no build step.

- `index.html`, `assets/site.css`, `assets/site.js`: the page. The download button finds the newest GitHub release that has a `.zip`, `.exe` or `.msi` file and links to it. No edit is needed for a new release.
- `tools/render_ship.py`: renders the pictures of the ship. `ship_model.py` builds a detailed ship on the game's own layout (`SourceArt/M03/Export/M03_layout.json`), and `sky.c` makes the clouds.
- `tools/render_weapons.py`: renders the six weapons from `SourceArt/Weapons/Weapons.blend`.

The pictures show the look the game is aiming for, so the page labels them as renders. Replace them with real screenshots when the game has them.
