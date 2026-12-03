# Credits

Characters and animations are third-party art under an open licence, converted for use on the web. The pictures in `surfaces/` are made from photographed surface sets published under CC0 by Poly Haven and ambientCG (see the table), by `tools/surfaces_photo.py`. `tools/surfaces.py` can make plainer stand-ins from arithmetic alone, with no source art.

| Asset | Source | Licence | Changes made |
| --- | --- | --- | --- |
| `characters/*` and `animations/*` | [Microsoft Rocketbox Avatar Library](https://github.com/microsoft/Microsoft-Rocketbox), Copyright (c) 2020 Microsoft | MIT (see `LICENSES/Microsoft-Rocketbox-LICENSE.md`) | Models converted from FBX to glTF binary; pictures converted from TGA to WebP in three sizes (2,048, 1,024 and 512 pixels); shine maps turned into roughness maps; animations converted to glTF binary and wrapped in PNG pictures |
| `surfaces/asphalt_*` | Poly Haven: `asphalt_02` (https://polyhaven.com/a/asphalt_02) | CC0 | Resized to 1,024 pixels; colour divided by its own average so it can be laid over another colour; converted to WebP |
| `surfaces/paving_*` | Poly Haven: `concrete_pavers` (https://polyhaven.com/a/concrete_pavers) | CC0 | Resized to 1,024 pixels; colour divided by its own average so it can be laid over another colour; converted to WebP |
| `surfaces/concrete_*` | Poly Haven: `brushed_concrete` (https://polyhaven.com/a/brushed_concrete) | CC0 | Resized to 1,024 pixels; colour divided by its own average so it can be laid over another colour; converted to WebP |
| `surfaces/grass_*` | ambientCG: `Grass005` (https://ambientcg.com/a/Grass005) | CC0 | Resized to 1,024 pixels; colour divided by its own average so it can be laid over another colour; converted to WebP |
| `surfaces/plaster_*` | Poly Haven: `painted_plaster_wall` (https://polyhaven.com/a/painted_plaster_wall) | CC0 | Resized to 1,024 pixels; colour divided by its own average so it can be laid over another colour; converted to WebP |
| `surfaces/tile_*` | Poly Haven: `marble_01` (https://polyhaven.com/a/marble_01) | CC0 | Resized to 1,024 pixels; colour divided by its own average so it can be laid over another colour; converted to WebP |
| `surfaces/carpet_*` | ambientCG: `Carpet012` (https://ambientcg.com/a/Carpet012) | CC0 | Resized to 1,024 pixels; colour divided by its own average so it can be laid over another colour; converted to WebP |
| `surfaces/wood_*` | Poly Haven: `wood_table_001` (https://polyhaven.com/a/wood_table_001) | CC0 | Resized to 1,024 pixels; colour divided by its own average so it can be laid over another colour; converted to WebP |
| `surfaces/metal_*` | ambientCG: `Metal009` (https://ambientcg.com/a/Metal009) | CC0 | Resized to 1,024 pixels; colour divided by its own average so it can be laid over another colour; converted to WebP |
| `surfaces/panel_*` | Poly Haven: `exterior_wall_cladding_03` (https://polyhaven.com/a/exterior_wall_cladding_03) | CC0 | Resized to 1,024 pixels; colour divided by its own average so it can be laid over another colour; converted to WebP |
| `surfaces/foliage_*` | ambientCG: `Moss002` (https://ambientcg.com/a/Moss002) | CC0 | Resized to 1,024 pixels; colour divided by its own average so it can be laid over another colour; converted to WebP |
| `surfaces/bark_*` | Poly Haven: `bark_brown_02` (https://polyhaven.com/a/bark_brown_02) | CC0 | Resized to 1,024 pixels; colour divided by its own average so it can be laid over another colour; converted to WebP |
| `engine/three-0.187.0.rows.json.png` | [three.js](https://threejs.org) 0.187.0, npm package `three`, Copyright three.js authors | MIT (see `LICENSES/three-0.187.0-LICENSE.txt`) | None to the source. Seven files gathered into one JSON list and wrapped in a PNG picture |
| `engine/cannon-es-0.20.0.rows.json.png` | [cannon-es](https://github.com/pmndrs/cannon-es) 0.20.0, npm package `cannon-es`, Copyright cannon.js authors | MIT (see `LICENSES/cannon-es-0.20.0-LICENSE.txt`) | None to the source. One file put into a JSON list and wrapped in a PNG picture |
