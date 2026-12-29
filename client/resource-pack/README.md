# SCP: Am I Alive? resource pack

Original art for Minecraft 26.4.1 (resource pack format 104) in the launcher's "Foundation Control"
palette. Everything is drawn by the code here; there are no game files and no third-party assets.

## Build

Python 3.10 or newer and numpy:

```sh
python3 -m pip install -r client/resource-pack/requirements.txt
python3 client/resource-pack/build.py                 # writes client/resource-pack/dist
python3 client/resource-pack/build.py --out <folder>
python3 client/resource-pack/build.py --check         # dist is valid and matches the sources
python3 -m unittest discover -s client/resource-pack/tests
```

The build takes a few seconds and validates what it wrote. It produces:

- `SCP-Resource-Pack.zip`
- `SCP-Resource-Pack.json`: `version`, `file`, `size`, `sha256`

Both belong in `resources/scp-pack/` beside the client. The zip also works by itself in the
`resourcepacks` folder. The same machine always builds the same bytes; another zlib version may
compress differently, so always ship the zip and manifest from one build.

## What is inside

| Part | Source |
|---|---|
| Facility blocks: concretes, panels, metalwork, doors, lamps, glass, signage | `scp_pack/blocks.py` |
| Buttons, fields, sliders, tabs, toasts, tooltips, list icons | `scp_pack/gui.py` |
| Inventory, machine, trade, recipe book and advancement screens | `scp_pack/containers.py` |
| Hotbar, vitals, crosshair, boss bars, locator | `scp_pack/hud.py` |
| 5x7 typeface: ASCII, Russian, punctuation | `scp_pack/font.py` |
| Project mark, title, loading art | `scp_pack/branding.py` |
| Title backdrop, interface sounds, splash lines | `art/` |

The game prints container titles in a fixed dark grey, so dark panels carry a light name plate
behind them. Glazed terracotta is the decoration set: stripes (yellow, orange, red), vent (gray),
fan (light gray), cable tray (black), server rack (light blue), circuits (lime), pipes (blue),
medical cross (pink), arrows (cyan, green, purple, magenta), crate (brown), tiles (white).

## Changing it

- New release: raise `version` in `pack.json`, build, commit `dist/`.
- Block textures changed: `tools/render_panorama.py` redraws the title backdrop from them.
- Sounds: `tools/render_sounds.py` (needs ffmpeg).
- New game version: update `pack.json`, then `tools/update_reference.py <client.jar>` (needs Pillow).
  It refreshes the sizes the validator uses and fails if any texture equals the game's own.
- `tools/render_previews.py <folder>` draws preview images.
