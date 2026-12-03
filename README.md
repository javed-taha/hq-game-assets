# hq-game-assets

Open-licence 3D characters, animations and pictures, converted to web formats (glTF binary and WebP) so a browser game can load them.

## What is here

- `characters/<id>/` : one rigged character per folder: the model as a PNG-wrapped glTF binary file (no embedded pictures; see below), and its pictures (`.webp`) in three sizes (1,024 pixels in the folder, full detail in `2k/`, small in `512/`).
- `animations/` : motion clips that play on every character, as PNG-wrapped files (see below).
- `surfaces/` : tileable detail pictures for ground, walls and floors (asphalt, paving, grass, floor tiles, carpet, wood and so on), made from photographed CC0 surface sets by `tools/surfaces_photo.py`. Each is meant to be multiplied with a base colour. `tools/surfaces.py` makes plainer stand-ins without any source art.
- `vehicles/<id>/` : vehicles in three levels of detail, as PNG-wrapped glTF binary files with separate nodes for the doors, wheels and steering wheel, plus their pictures. `manifest.json` gives the pivots, seat positions, materials and paint colours. `tools/vehicle.mjs` and `tools/vehicle_pictures.py` made them.
- `engine/` : open-source JavaScript libraries (the three.js drawing engine and the cannon-es physics engine), unchanged from their npm packages, each wrapped as one PNG picture so a page that may only load pictures can still get them. The source inside each picture is byte for byte what npm publishes (the manifest carries a checksum per file); `tools/engine.py` fetches and wraps them again, and their licences are in `LICENSES/`.
- `manifest.json` and `manifest.json.png` : the list of characters and clips, with sizes, checksums, which pictures belong to which part, and how fast each walk and run travels.
- `viewer/` : small pages for checking by eye. Characters: https://javed-taha.github.io/hq-game-assets/viewer/ (pick a character, an animation, a picture size and a look at the top left). Vehicles: https://javed-taha.github.io/hq-game-assets/viewer/vehicle.html (pick the level of detail, paint and view; buttons open the doors, steer and roll the wheels).
- `tools/` : the scripts that produced these files.
- `CREDITS.md`, `LICENSES/` : where the art comes from and its licence terms.

## How a character is put together

Each mesh in a model has a material whose name ends in the part it belongs to: `body`, `head`, `opacity` (hair cards and eyelashes), and on some characters `equipment` or `glasses`. A part's pictures are `<part>_color`, `<part>_normal` and `<part>_rough`. Parts listed under `alpha_parts` in the manifest are see-through, and their colour picture carries the transparency. `manifest.json` explains the rest in its `notes`.

## Rules for this repository

Three kinds of file belong here: third-party art under an open licence, together with its licence and credit; pictures made by the scripts in `tools/`; and third-party open-source libraries, unchanged, together with their licence. No application code (nothing written for a particular game or product), no company names, logos, data or documents, and no passwords, keys or tokens.

## Loading the files from a web page

Every file is also served by the jsDelivr content network, which sends the headers a browser needs to use pictures in WebGL:

    https://cdn.jsdelivr.net/gh/javed-taha/hq-game-assets@<commit>/<path>

Put the full 40-character commit id in place of `<commit>` rather than `main`, so a page keeps getting exactly the files it was tested with. A commit id never changes; `main` does.

jsDelivr refuses GitHub repositories larger than 50 MB. GitHub itself serves the same files, with the same headers, and has no such limit:

    https://raw.githubusercontent.com/javed-taha/hq-game-assets/<commit>/<path>

A page should try one and fall back to the other, and check each file against the checksum in the manifest.

## Rebuilding

`tools/build.sh` converts the source files again from a local copy of the Microsoft Rocketbox library and rebuilds the list of files. The header of that script lists what it needs.

## For pages that may load pictures but not data files

Some pages run under a rule that lets them load pictures from other sites but not fetch data. For those, the list of files also exists as a `.png` copy that holds the same bytes (`manifest.json.png`), and models, vehicles and animation clips exist only in that form (`<name>.glb.png`), to keep the library under the 50 MB limit of the content network. `tools/pack_png.py` explains the layout in its header. A page loads the PNG as a picture with cross-origin access switched on, draws it to a canvas, reads the pixels, and has the original file. `manifest.json.png` must be rebuilt whenever `manifest.json` changes.
