# hq-game-assets, branch `people-winter`

Winter clothing for the characters on the `main` and `people` branches: a padded jacket, gloves, headwear (a knitted toque with or without a pom-pom, a baseball cap, or ear muffs) and a scarf, added to each character's own model as extra parts that can be shown or hidden. Made entirely by `tools/winter.mjs` from the character models themselves, and the knitted-wool pictures in `winter/` by `tools/knit.py`; nothing here comes from any other source. `tools/build.py` rebuilds every model from `tools/winter.json`; `tools/hair_facing.mjs` turns hair triangles to face outward. See `manifest.json`.

Character models: [Microsoft Rocketbox Avatar Library](https://github.com/microsoft/Microsoft-Rocketbox), Copyright (c) 2020 Microsoft, MIT licence (see `LICENSES/Microsoft-Rocketbox-LICENSE.md`). Changes: converted from FBX to glTF binary, winter parts added, wrapped in PNG pictures.

## Version 4: scarves that lie on the jacket

Every scarf was rebuilt by `tools/winter.mjs`. Each point of the scarf is now set just outside the surface under it (the jacket where one is worn, otherwise the body), found by slicing that surface's triangles, and it carries that surface's own bone weights. So the scarf rests on the collar and shoulders, its hanging end follows the chest across its width, and the jacket cannot come through it when the character moves. It is a skinned part on the character's skeleton, like the jacket; it is no longer fixed to the neck and spine bones. Hats, ear muffs, jackets and gloves keep their shapes.
