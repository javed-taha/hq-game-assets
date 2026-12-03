# hq-game-assets, branch `world`

World art for a browser game: photographed surfaces for winter ground and for building fronts and roofs, a photographed winter sky with its light measured, and winter trees grown by a script (bare elm, poplar and birch; spruce with snow).

This branch is separate from `main` (characters, motion clips, the 3D and physics engines, vehicles) so that each branch stays small enough for the jsDelivr content network, which refuses anything over 50 MB. The two branches share no files. A game pins each branch by its own commit.

## What is here

| Folder | Contents |
| --- | --- |
| `surfaces/` | Three pictures per surface (`_color`, `_normal`, `_rough`) and `surfaces.json` |
| `sky/` | One winter sky: the picture for the background, a small full-brightness copy for soft light and reflections, and `sky.json` with the sun's direction and the measured colours |
| `trees/` | Ten trees, each at three levels of detail, wrapped in PNG pictures; the twig, needle and snow pictures; `trees.json` |
| `tools/` | The scripts that made everything here from the published sources |
| `manifest.json`, `manifest.json.png` | The list of files with sizes and SHA-256 sums; the `.png` is the same list wrapped in a picture (see `tools/pack_png.py`) |

## How to use a surface

Multiply `<id>_color` with a base colour and divide that base colour by `mean_linear`, exactly as on `main`. New here: each surface carries `base_srgb`, the base colour to use when the game has none of its own. `tile_m` is the size of one repeat in metres, `[width, height]`.

## Rules for this repository

Only art published under an open licence, pictures made by the scripts here, and the scripts themselves. No application code, nothing from any employer, no names, links, data or screenshots.

## Rebuild

```
python3 tools/surfaces_photo.py <a work folder for downloads>
python3 tools/sky.py winter_clear <passendorf_snow_2k.hdr> <passendorf_snow tone-mapped .jpg> passendorf_snow && python3 tools/pack_png.py sky/winter_clear_env_512.hdr
python3 tools/trees.py && python3 tools/pack_png.py trees/*/*.glb
python3 tools/manifest.py && python3 tools/pack_png.py manifest.json
```

See `CREDITS.md` for sources and licences.
