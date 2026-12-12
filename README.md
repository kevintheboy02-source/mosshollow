# Mosshollow

3D characters and world for Mosshollow: the 4 heroes (Willow, Tansy, Elder Bramble, Pip), the 22 Mosshollow Town characters, and the town itself.

## Get started

1. Install [Git LFS](https://git-lfs.com), then run `git lfs install` once. The models and images are stored with LFS.
2. Clone the repo. If `.glb` files are only about 130 bytes, run `git lfs pull`.
3. To look at a model, open any `.glb` in Blender (File > Import > glTF).

## What is where

| Folder | Contents |
|---|---|
| `public/mosshollow_town/chars` | 22 finished town characters, plus Tansy and the meadow mouse |
| `public/mosshollow_town/world` | Town buildings, pond, docks, terrain |
| `public/mosshollow` | Hero characters, forest world, props, food, textures |
| `blender/` | Python scripts that build the town. One file per character: `mosshollow_town_<name>.py` |
| `src/videos/mosshollow/blender` | Shared Blender helpers plus the heroes, forest world, props and food |
| `src/videos/*/*.ts` | three.js code: world, materials, rigs, walk cycles, faces |
| `out/mosshollow_town/cast/<name>` | Design notes, turnaround and rig file for each character |
| `channel/` | Channel banner scene |
| `docs/`, `out/mosshollow_town/*.md` | Style guide, plans, feet and face specs, build log |

The folder names `src/videos` and `out` are kept because the Blender scripts depend on them.

## Build a character

Needs Blender 5.3 and Windows PowerShell. From the repo folder:

```powershell
$env:BLENDER = "C:\path\to\blender.exe"
& ./scripts/town_look.ps1 -Slugs @("barnaby")          # preview renders (also needs Python with Pillow)
& ./scripts/town_publish_cast.ps1 -Slugs @("barnaby")  # rig, bake, export the .glb
node scripts/town_tex_check.mjs                        # should report 0 issues
```

To change a character, edit `blender/mosshollow_town_<name>.py`, preview it, then publish only that character. Feet live in `mosshollow_town_feet_v3.py`; face shapes live in `mosshollow_town_enhance.py`.

## Check the code

```powershell
npm install
npm run typecheck
```

`staticFile()` in `src/videos/assets.ts` turns a path into a URL under `public/`.

## Not included

Video compositions and render setup, voices and audio, and other video projects. Some older notes in `docs/` and `out/` mention those files or paths on the original PC.

## Working together

- Pull before you start, and tell each other which character or building you are editing. Models cannot be merged.
- Make a branch per change and open a pull request.
