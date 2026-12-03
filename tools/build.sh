#!/usr/bin/env bash
# Rebuilds the library from a local copy of the Microsoft Rocketbox library.
# Needs: node (npm install fbx2gltf @gltf-transform/core @gltf-transform/functions @gltf-transform/extensions),
#        python3 with Pillow.
# Usage: RB=/path/to/Microsoft-Rocketbox/Assets tools/build.sh
# Run from the top of the repository. Clip originals (.glb) are kept in $CLIPS, outside the repository:
# only their PNG-wrapped copies are published, to stay under the 50 MB limit of the content network.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
RB="${RB:?Set RB to the Assets folder of a Microsoft Rocketbox checkout}"
BIN="${FBX2GLTF:-$HERE/node_modules/fbx2gltf/bin/Linux/FBX2glTF}"
OUT="${OUT:-$HERE/..}"; TMP="${TMP:-$(mktemp -d)}"; CLIPS="${CLIPS:-$TMP/clips}"
mkdir -p "$OUT/characters" "$OUT/animations" "$TMP" "$CLIPS"

# Characters to convert: "<folder under Avatars>". Add lines here to grow the cast.
CHARACTERS="
Professions/Business_Male_01 Professions/Business_Male_02 Professions/Business_Male_03
Professions/Business_Female_01 Professions/Business_Female_02 Professions/Business_Female_03
Professions/Security_Male_01
Adults/Male_Adult_01 Adults/Male_Adult_02 Adults/Female_Adult_01 Adults/Female_Adult_02
"
for p in $CHARACTERS; do
  id=$(basename "$p" | tr 'A-Z' 'a-z'); mkdir -p "$OUT/characters/$id"
  "$BIN" --binary --input "$RB/Avatars/$p/Export/$(basename "$p").fbx" --output "$TMP/$id" >/dev/null 2>&1
  node "$HERE/proc.mjs" char "$TMP/$id.glb" "$OUT/characters/$id/$id.glb" >/dev/null
  python3 -I "$HERE/tex.py" "$RB/Avatars/$p/Textures" "$OUT/characters/$id"
done

# Animations: every .fbx present under the Animations folders of the checkout (check out only the clips you want).
find "$RB/Animations" -name "*.fbx" | sort | while read -r f; do
  n=$(basename "$f" .max.fbx); "$BIN" --binary --input "$f" --output "$TMP/a_$n" >/dev/null 2>&1
  node "$HERE/proc.mjs" anim "$TMP/a_$n.glb" "$CLIPS/$n.glb" >/dev/null
done

# Surface pictures: photographed CC0 sets from Poly Haven and ambientCG (needs network access to both).
# Without that access, use the plainer stand-ins instead: (cd "$OUT" && python3 "$HERE/surfaces.py")
(cd "$OUT" && python3 "$HERE/surfaces_photo.py" "$TMP/surface-downloads")

# Vehicles: needs CarConcept.glb from the Khronos glTF Sample Assets (see CREDITS.md) at $CAR.
if [ -n "${CAR:-}" ]; then node "$HERE/vehicle.mjs" "$CAR" "$TMP/car" && (cd "$OUT" && python3 "$HERE/vehicle_pictures.py" "$TMP/car"); fi

# Engine libraries (three.js, cannon-es): fetched from npm through jsDelivr and wrapped as pictures.
(cd "$OUT" && python3 "$HERE/engine.py")

# PNG-wrapped copies, the list of files, and the wrapped list.
python3 -I "$HERE/pack_png.py" "$OUT"/characters/*/*.glb "$CLIPS"/*.glb
mv "$CLIPS"/*.glb.png "$OUT/animations/"
node "$HERE/info.mjs" "$OUT"/characters/*/*.glb "$CLIPS"/*.glb | grep '^{' > "$TMP/info.jsonl"
(cd "$OUT" && python3 "$HERE/manifest.py" "$TMP/info.jsonl" && python3 -I "$HERE/pack_png.py" manifest.json)
echo "Done."
