# hq-game-assets, branch `vehicles`

Everyday vehicles for a browser game, made by the scripts in `tools/`: a crew-cab pickup truck, a sport utility vehicle, a four-door sedan, a station wagon and a flatbed tow truck. Generic designs: no maker's shapes, names or badges.

This branch is separate from `main` (characters, motion clips, the 3D and physics engines, the concept car), from `world` and from the `people` branches, so that each stays small enough for the jsDelivr content network, which refuses anything over 50 MB. A game pins each branch by its own commit.

## What is here

| Folder | Contents |
| --- | --- |
| `vehicles/<id>/` | The vehicle at three levels of detail, each a glTF file wrapped in a PNG picture, and `ao.webp`, its baked shading |
| `vehicles/common/` | The two palette strips shared by all vehicles here: colour, and roughness with metalness |
| `tools/` | The scripts that made everything here |
| `manifest.json`, `manifest.json.png` | The list: sizes, SHA-256 sums, node names, seat and handle positions, starting values for physics, materials, paint colours. The `.png` is the same list wrapped in a picture (see `tools/pack_png.py`) |

## How the vehicles are put together

The same way as the concept car on `main`, so one loader and one driving model serve all of them.

- Units are metres, Y is up, the vehicle faces +Z, the tyres rest on y = 0 and the origin is on the ground midway between the axles.
- Named nodes: `body`, `door_l`, `door_r`, `steering` with `steering_spin` under it, and `wheel_fl`, `wheel_fr`, `wheel_rl`, `wheel_rr`, each with `<wheel>_spin` (and `<wheel>_caliper` on the cars). Every named node carries its mesh on a child called `<name>_mesh`.
- Materials are built by name: `palette` (one strip of plain colours, picked with the first UV set), `paint1`, `paint2`, `glass`, `headlight`, `brakelight`, `signallight`, and `beacon` on the tow truck. `ao.webp` goes on the second UV set of every material.
- Level 0 is for the vehicle being driven or seen from a few metres. Level 1 has no cabin, opaque glass and one mesh per wheel. Level 2 is one mesh.
- Left-hand drive. The front doors open; the rear doors are drawn shut.

## Rules for this repository

Only art published under an open licence, models and pictures made by the scripts here, and the scripts themselves. No application code, nothing from any employer, no names, links, data or screenshots.

## Rebuild

Needs Blender as a Python library (`pip install bpy`), `numpy`, `scipy`, `shapely`, `pillow`, and Node.js with `@gltf-transform/core`, `@gltf-transform/extensions` and `@gltf-transform/functions`.

```
python tools/truck.py pack
python tools/car.py suv pack
python tools/car.py sedan pack
python tools/flatbed.py pack
for v in pickup suv sedan tow_flatbed; do for l in 0 1 2; do
  node tools/veh_finish.mjs work/dist/$v/${v}_lod$l.raw.glb work/dist/$v/${v}_lod$l.glb > work/dist/$v/lod$l.report.txt
done; done
python3 tools/assemble.py && python3 tools/pack_png.py manifest.json
```

To look at a vehicle before packing it: `python tools/car.py sedan look front34,rear34,side` writes renders to `work/look/`. To check an exported file the way a game will build it: `python tools/check_glb.py <file.glb> <ao.png> vehicles/common/palette_color.png <out.jpg> front34`.

See `CREDITS.md` for sources and licences.

## Motorcycles (manifest version 2)

`vehicles/superbike_1000/` and `vehicles/superbike_600/`: two supersport motorcycles of generic design (no maker's shapes, names or badges), made by `tools/bike.py` and listed by `tools/assemble_bikes.py` under `motorcycles` in `manifest.json`. Each has three levels of detail, baked shading, nodes for the stand, the fork (tilt and turn), the front and rear wheels and the swingarm, and a `rider` block with the seat, grips, pegs and riding postures. The four-wheeled entries are unchanged.

## Rider's helmet (manifest version 4)

`vehicles/helmet_race/`: a full-face race helmet for the motorcycle rider, made by `tools/helmet.py` and listed by `tools/assemble_helmet.py` under `helmets` in `manifest.json`. An original design in the style of current track helmets (long shell, pointed chin bar, wide dark visor, vents, centre fin, two-part rear spoiler); no maker's shapes, names, logos or graphics. Two levels of detail. The origin is the middle of the head between the ear openings; the entry's `fit` block says how to place and size it, and its `materials` block defines the new material `visor`. It takes the motorcycle's two paint colours.

```
python tools/helmet.py package
for l in 0 1; do node tools/veh_finish.mjs work/dist/helmet_race/helmet_race_lod$l.raw.glb work/dist/helmet_race/helmet_race_lod$l.glb > work/dist/helmet_race/lod$l.report.txt; done
python3 tools/assemble_helmet.py && python3 tools/pack_png.py manifest.json
```

## Build stages (manifest version 5)

`vehicles/build_stages/sedan_shell/` and `vehicles/build_stages/suv_shell/`: the welded body shell of each car with its doors hung (no glass, lamps, trim, cabin or wheels), for showing a car being built. Made by `tools/car.py <id> shell` and listed by `tools/assemble_stages.py` under `build_stages` in `manifest.json`. One mesh, one material (`paint1`), two levels of detail; the list says how to tint it for each stage and how the later stages use the finished vehicle.

```
python tools/car.py sedan shell
python tools/car.py suv shell
for v in sedan_shell suv_shell; do for l in 0 1; do node tools/veh_finish.mjs work/dist/$v/${v}_lod$l.raw.glb work/dist/$v/${v}_lod$l.glb > work/dist/$v/lod$l.report.txt; done; done
python3 tools/assemble_stages.py && python3 tools/pack_png.py manifest.json
```

To look at a stage before packing it: `python tools/car.py sedan stage biw front34` (or `painted`).


## Station wagon (manifest version 6)

`vehicles/wagon/`: a mid-size station wagon on the sedan's floor, front and wheels: the roof carries on to the tail and ends in a raked tailgate, with a third side window, roof rails and a flat load floor. A generic design like the others: no maker's shapes, names or badges. It is the last entry of `vehicles` in `manifest.json` and has the same shape as the sedan's entry (three levels of detail, the same node names, people block, physics hints, paint presets), plus a `load_space` block. `vehicles/build_stages/wagon_shell/` is its welded body shell, listed with the other two under `build_stages`. Every file that was in version 5 is unchanged, byte for byte.

```
python tools/car.py wagon pack
python tools/car.py wagon shell
for l in 0 1 2; do node tools/veh_finish.mjs work/dist/wagon/wagon_lod$l.raw.glb work/dist/wagon/wagon_lod$l.glb > work/dist/wagon/lod$l.report.txt; done
for l in 0 1; do node tools/veh_finish.mjs work/dist/wagon_shell/wagon_shell_lod$l.raw.glb work/dist/wagon_shell/wagon_shell_lod$l.glb > work/dist/wagon_shell/lod$l.report.txt; done
python3 tools/assemble.py && python3 tools/assemble_bikes.py && python3 tools/assemble_helmet.py && python3 tools/assemble_stages.py && python3 tools/pack_png.py manifest.json
```

The specification is `wagon()` in `tools/specs.py`, written as changes to the sedan's. `tools/core.py`'s `boolean` now runs a cut a second time with the solver's self-intersection handling when the first try loses the mesh; the wagon's door cuts need it, the other vehicles never reach it.

## Plant-floor pieces (manifest version 7)

`vehicles/plant_pieces/`: what stands on a car plant's floor before there is a body, for showing a car being built from the start.

- `blank_pallet`: flat steel blanks, stacked and strapped on a steel pallet with four corner posts (pallets stack on each other; `stack_pitch_m` in the manifest). One pallet stands for one car's worth of steel in front of the press.
- `panel_cart`: a rolling rack cart with one car's pressed outer panels standing in it (two front door skins, bonnet, roof, boot lid). The panels are cut from the sedan's own body shell, so they are the shapes the welded body is made of.
- `body_skid`: the steel skid a body rides on from welding to the marriage with the chassis (`body_rests_at_y` in the manifest).

One mesh and one material (the shared colour strip) each, with baked shading on the second UV set. Listed under `plant_pieces` in `manifest.json`. Every file that was in version 6 is unchanged, byte for byte.

```
python tools/plant.py look          # pictures in work/look/plant_*.jpg
python tools/plant.py pack
for f in blank_pallet:0 body_skid:0 panel_cart:0 panel_cart:1; do v=${f%%:*}; n=${f##*:}; node tools/veh_finish.mjs work/dist/$v/${v}_lod$n.raw.glb work/dist/$v/${v}_lod$n.glb > work/dist/$v/lod$n.report.txt; done
python3 tools/assemble_plant.py && python3 tools/pack_png.py manifest.json
```
