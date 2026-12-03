# hq-game-assets, branch `people`

More characters for a browser game: office staff, plant and roadside workers, security, and people in everyday clothes. All are from the Microsoft Rocketbox Avatar Library (MIT licence), converted for the web exactly as the characters on `main` are.

This branch is separate from `main` so that each branch stays small enough for the jsDelivr content network, which refuses anything over 50 MB. A game pins each branch by its own commit. The motion clips are on `main` and play on every character here: the skeleton is the same.

| Folder | Contents |
| --- | --- |
| `characters/<id>/` | The model wrapped in a PNG picture, its 1,024-pixel pictures, and `512/` colour pictures for far characters |
| `tools/` | The conversion scripts (the same as on `main`) |
| `manifest.json`, `manifest.json.png` | The list of characters, in the same shape as on `main` |

Rules for this repository: only art published under an open licence, pictures made by the scripts here, and the scripts themselves. No application code, nothing from any employer, no names, links, data or screenshots.

See `CREDITS.md`.
