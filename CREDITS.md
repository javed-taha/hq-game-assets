# Credits and licences

Everything in `vehicles/` is made entirely by the scripts in `tools/`; nothing in it comes from another source. The shapes are generic and are not copies of any maker's vehicle; there are no badges, names or logos. These models and pictures are offered under CC0 1.0: use them for anything, no credit needed.

The scripts in `tools/` are offered under the MIT licence.

| Asset | Source | Licence | Notes |
| --- | --- | --- | --- |
| `vehicles/pickup/*` | `tools/truck.py` | CC0-1.0 | Body swept from cross-sections, panels cut and cladding added by script; shading baked with Blender's Cycles renderer |
| `vehicles/suv/*`, `vehicles/sedan/*` | `tools/car.py` with `tools/specs.py` | CC0-1.0 | As above |
| `vehicles/tow_flatbed/*` | `tools/flatbed.py` | CC0-1.0 | As above; no operator's markings |
| `vehicles/common/palette_*.png` | `tools/palette_pics.py` | CC0-1.0 | The first 21 colours match the palette of the concept car on `main` |

Software used to make them (not included here): Blender (GPL) as a Python library, glTF-Transform (MIT), NumPy, SciPy, Shapely and Pillow.

The two motorcycles (`vehicles/superbike_1000`, `vehicles/superbike_600`) were made in this repository by `tools/bike.py`: generic designs of their class, CC0-1.0, no credit needed. They copy no maker's shapes, names or badges.

The rider's helmet (`vehicles/helmet_race`) was made in this repository by `tools/helmet.py`: an original design, CC0-1.0, no credit needed. It copies no maker's shapes, names, logos or graphics.

The body shells (`vehicles/build_stages/`) were made in this repository by `tools/car.py`: the same generic designs as the sedan and the SUV here, CC0-1.0, no credit needed.

The station wagon (`vehicles/wagon`) and its body shell (`vehicles/build_stages/wagon_shell`) were made in this repository by `tools/car.py` with `tools/specs.py`: a generic design on the sedan's floor and front, CC0-1.0, no credit needed. It copies no maker's shapes, names or badges.

The plant-floor pieces (`vehicles/plant_pieces/`: steel blanks on a pallet, a rack cart of pressed panels, a body skid) were made in this repository by `tools/plant.py`: generic designs, CC0-1.0, no credit needed. They copy no maker's shapes, names or badges.
