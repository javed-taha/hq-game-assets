# hq-game-assets, branch `people-winter`

Winter clothing for the characters on the `main` and `people` branches: a padded jacket, gloves, headwear (a knitted toque with or without a pom-pom, a baseball cap, or ear muffs) and a scarf, added to each character's own model as extra parts that can be shown or hidden. Made entirely by `tools/winter.mjs` from the character models themselves, and the knitted-wool pictures in `winter/` by `tools/knit.py`; nothing here comes from any other source. `tools/build.py` rebuilds every model from `tools/winter.json`; `tools/hair_facing.mjs` turns hair triangles to face outward. See `manifest.json`.

Character models: [Microsoft Rocketbox Avatar Library](https://github.com/microsoft/Microsoft-Rocketbox), Copyright (c) 2020 Microsoft, MIT licence (see `LICENSES/Microsoft-Rocketbox-LICENSE.md`). Changes: converted from FBX to glTF binary, winter parts added, wrapped in PNG pictures.
