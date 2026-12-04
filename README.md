# hq-game-assets, branch `animals`

Animals for a browser game, made by the scripts in `tools/`: a dog, a cat, a white winter hare, a red squirrel and a black-billed magpie. Each has a skeleton and its own motion clips.

This branch is separate from the others (`main`, `world`, `vehicles` and the `people` branches) so that each stays small enough for the jsDelivr content network. A game pins each branch by its own commit.

## What is here

| Folder | Contents |
| --- | --- |
| `animals/<id>/<id>.glb.png` | The animal: one glTF file holding the skinned mesh, the skeleton and every motion clip, wrapped in a PNG picture (see `tools/pack_png.py`) |
| `tools/` | The scripts that made everything here |
| `manifest.json`, `manifest.json.png` | The list: size, triangles, bones, a collider, and for every clip its length, its walking speed and the lowest point the body reaches |

## How to use an animal

- Unwrap the PNG, hand the bytes to a glTF loader. The clips are the file's animations: `idle`, `walk`, `run`, `sit` and so on.
- The coat is vertex colour (`COLOR_0`). One material per animal: vertex colours on, roughness 0.9. There are no pictures.
- Units are metres, Y is up, the animal faces +Z and its feet rest on y = 0.
- Clips are made on the spot. Move the animal forward at the clip's `speed_m_s` and its feet do not slide.
- In every clip the feet were placed on the ground by inverse kinematics and the result checked frame by frame: `lowest_point_m` is never below zero. Put the origin on the ground and nothing goes under it.

## Rules for this repository

Only art published under an open licence, models made by the scripts here, and the scripts themselves. No application code, nothing from any employer, no names, links, data or screenshots.

## Rebuild

Needs Blender as a Python library (`pip install bpy`), `numpy`, `scipy`, `pillow`, and Node.js with the `@gltf-transform` packages.

```
for a in dog cat hare squirrel magpie; do
  python tools/zoo.py $a pack
  node tools/animal_finish.mjs work/dist/animals/$a/$a.raw.glb work/dist/animals/$a/$a.glb | tail -1 > work/dist/animals/$a/report.txt
done
python3 tools/assemble.py && python3 tools/pack_png.py manifest.json
```

`python tools/zoo.py <id> look` renders a sheet of poses to `work/look/`. `python tools/check_animal.py <file.glb> <clip> <frame> <out.jpg>` re-opens an exported file part-way through a clip.

See `CREDITS.md`.

Version 2 (3 December 2026): every clip is now checked the way a game plays it, at every instant and with blending between frames, and corrected so that no part of an animal is ever below the floor (`tools/floor_fix.mjs`, applied by `tools/apply_floor_fix.py`). In version 1 the fast runs dipped below the floor between frames (the hare by 12 cm).
