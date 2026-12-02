#!/usr/bin/env bash
# Rebuilds characters/ and animations/ from a local copy of the Microsoft Rocketbox library.
# Needs: node (npm install fbx2gltf @gltf-transform/core @gltf-transform/functions @gltf-transform/extensions),
#        python3 with Pillow.
# Usage: RB=/path/to/Microsoft-Rocketbox/Assets tools/build.sh
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
RB="${RB:?Set RB to the Assets folder of a Microsoft Rocketbox checkout}"
BIN="${FBX2GLTF:-$HERE/node_modules/fbx2gltf/bin/Linux/FBX2glTF}"
OUT="${OUT:-$HERE/..}"; TMP="${TMP:-$(mktemp -d)}"; mkdir -p "$OUT/characters" "$OUT/animations" "$TMP"
: > "$TMP/info.jsonl"
# Characters to convert: "<folder under Avatars>". Add lines here to grow the cast.
for p in Professions/Business_Male_01 Professions/Business_Female_01 Adults/Male_Adult_01 Adults/Female_Adult_01; do
  id=$(basename "$p" | tr 'A-Z' 'a-z'); mkdir -p "$OUT/characters/$id"
  "$BIN" --binary --input "$RB/Avatars/$p/Export/$(basename "$p").fbx" --output "$TMP/$id" >/dev/null 2>&1
  node "$HERE/proc.mjs" char "$TMP/$id.glb" "$OUT/characters/$id/$id.glb" >> "$TMP/info.jsonl"
  python3 -I "$HERE/tex.py" "$RB/Avatars/$p/Textures" "$OUT/characters/$id"
done
# Animations: every .fbx found under the Animations folders that were checked out.
find "$RB/Animations" -name "*.fbx" | sort | while read -r f; do
  n=$(basename "$f" .max.fbx); "$BIN" --binary --input "$f" --output "$TMP/a_$n" >/dev/null 2>&1
  node "$HERE/proc.mjs" anim "$TMP/a_$n.glb" "$OUT/animations/$n.glb" >> "$TMP/info.jsonl"
done
# PNG-wrapped copies, for pages that may load pictures but not data files. Rebuild manifest.json first, then wrap it too.
python3 -I "$HERE/pack_png.py" "$OUT"/characters/*/*.glb "$OUT"/animations/*.glb
echo "Done. Conversion log: $TMP/info.jsonl. Now update manifest.json, then run: python3 tools/pack_png.py manifest.json"
