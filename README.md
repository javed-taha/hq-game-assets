# hq-game-assets

Open-licence 3D characters, animations and pictures, converted to web formats (glTF binary and WebP) so a browser game can load them.

## What is here

- `characters/<id>/` : one rigged character per folder: the model (`.glb`, no embedded pictures) and its pictures (`.webp`).
- `animations/` : motion clips that fit every character's skeleton.
- `manifest.json` : the list of characters and animations, with sizes and which picture goes with which material.
- `viewer/` : a small page for checking how a character looks and moves. Live copy: https://javed-taha.github.io/hq-game-assets/viewer/ (pick a character and an animation at the top left).
- `tools/` : the scripts that produced these files.
- `CREDITS.md`, `LICENSES/` : where the art comes from and its licence terms.

## Rules for this repository

Only third-party art under an open licence belongs here, together with its licence and credit. No application code, no company names, logos, data or documents, and no passwords, keys or tokens.

## Loading the files from a web page

Every file is also served by the jsDelivr content network, which sends the headers a browser needs to use pictures in WebGL:

    https://cdn.jsdelivr.net/gh/javed-taha/hq-game-assets@<commit>/<path>

Put the full 40-character commit id in place of `<commit>` rather than `main`, so a page keeps getting exactly the files it was tested with. A commit id never changes; `main` does.

## Rebuilding

`tools/build.sh` converts the source files again from a local copy of the Microsoft Rocketbox library. The header of that script lists what it needs.

## For pages that may load pictures but not data files

Some pages run under a rule that lets them load pictures from other sites but not fetch data. For those, every model and animation, and the list of files itself, also exists as a `.png` copy that holds the same bytes (`manifest.json.png`, `<model>.glb.png`, `<animation>.glb.png`). `tools/pack_png.py` explains the layout in its header. A page loads the PNG as a picture with cross-origin access switched on, draws it to a canvas, reads the pixels, and has the original file. `manifest.json.png` must be rebuilt whenever `manifest.json` changes.
