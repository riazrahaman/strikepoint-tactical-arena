# Game website

GitHub Pages serves the `docs` folder as it is. There is no build step on the server.

- `index.html`, `assets/site.css`, `assets/site.js`: the page. The download button finds the newest GitHub release that has a `.zip`, `.exe` or `.msi` file and links to it. No edit is needed for a new release.
- `src/ship.js`: the 3D ship. After a change, run `npm install && npm run build` in `docs/src`. It writes `assets/ship.js`.
- `tools/bake_ship.py`, `tools/render_weapons.py`: rebuild the ship and weapon pictures from `SourceArt` when the models change.
